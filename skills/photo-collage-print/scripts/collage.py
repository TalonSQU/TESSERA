#!/usr/bin/env python3
"""Offline deterministic photo collage; never regenerates faces or photos."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path
import color_management


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pixels(mm: float, dpi: int) -> int:
    return round(mm / 25.4 * dpi)


def publish_file(destination: Path, writer, overwrite: bool) -> None:
    """Stage in the destination directory and publish without writing through links."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(suffix=destination.suffix, dir=destination.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        writer(temporary)
        if overwrite:
            os.replace(temporary, destination)
        else:
            # Linking publishes the complete file without replacing an existing entry.
            os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def compose(config: dict, base: Path, output: Path, report: Path) -> dict:
    dpi = int(config.get("dpi", 300))
    if not 72 <= dpi <= 1200:
        raise ValueError("dpi outside supported range")
    size = [float(v) for v in config["size_mm"]]
    if len(size) != 2 or not all(10 <= v <= 2000 for v in size):
        raise ValueError("unsupported physical size")
    W, H = (pixels(v, dpi) for v in size)
    frames = config["frames"]
    if not frames:
        raise ValueError("no photo frames")
    sources = [(base / frame["image"]).resolve() for frame in frames]
    if len(set(sources)) != len(sources) and not config.get("allow_reuse", False):
        raise ValueError("duplicate photo without allow_reuse")
    background = (base / config["background"]).resolve() if "background" in config else None
    target = (color_management.load_config(config["color_management"], base)
              if "color_management" in config else None)
    blocked = set(sources)
    if background:
        blocked.add(background)
    if target:
        blocked.add(target["path"].resolve())
    if output.resolve() in blocked or report.resolve() in blocked or output.resolve() == report.resolve():
        raise ValueError("output/report path conflicts with an input")
    for destination in (output, report):
        if destination.is_symlink():
            raise ValueError("output/report must not be a symbolic link")
        if destination.exists() and any(destination.samefile(path) for path in blocked if path.exists()):
            raise ValueError("output/report aliases an input")
    if output.exists() and report.exists() and output.samefile(report):
        raise ValueError("output and report alias each other")
    if (output.exists() or report.exists()) and not config.get("overwrite", False):
        raise FileExistsError("output/report already exists")
    if output.suffix.lower() not in (".png", ".jpg", ".jpeg", ".tif", ".tiff"):
        raise ValueError("supported output formats: PNG/JPEG/TIFF")
    try:
        from PIL import Image, ImageOps
    except ImportError as exc:
        raise RuntimeError("Pillow is required for rendering") from exc
    if background:
        bg_hash = digest(background)
        with Image.open(background) as loaded:
            canvas = ImageOps.exif_transpose(loaded)
            canvas = (color_management.convert(canvas, target) if target else canvas.convert("RGB"))
            canvas = canvas.resize((W, H), Image.Resampling.LANCZOS)
    else:
        bg_hash = None
        color = config.get("background_color", "#ffffff")
        canvas = (color_management.solid((W, H), color, target) if target else
                  Image.new("RGB", (W, H), color))
    audit = []
    for frame, path in zip(frames, sources):
        if not path.is_file():
            raise FileNotFoundError(path)
        initial = digest(path)
        rect = [pixels(float(v), dpi) for v in frame["rect_mm"]]
        if len(rect) != 4:
            raise ValueError("rect_mm must have four numbers")
        x, y, w, h = rect
        if w <= 0 or h <= 0 or x < 0 or y < 0 or x + w > W or y + h > H:
            raise ValueError("photo frame outside canvas")
        mode = frame.get("fit", "contain")
        if mode not in ("contain", "cover"):
            raise ValueError("fit must be contain or cover")
        with Image.open(path) as loaded:
            photo = ImageOps.exif_transpose(loaded)
            photo = color_management.convert(photo, target) if target else photo.convert("RGB")
            source_size = list(photo.size)
            if mode == "contain":
                photo.thumbnail((w, h), Image.Resampling.LANCZOS)
                color = frame.get("matte", "#ffffff")
                tile = (color_management.solid((w, h), color, target) if target else
                        Image.new("RGB", (w, h), color))
                tile.paste(photo, ((w - photo.width) // 2, (h - photo.height) // 2))
            else:
                tile = ImageOps.fit(photo, (w, h), method=Image.Resampling.LANCZOS)
            canvas.paste(tile, (x, y))
        if digest(path) != initial:
            raise RuntimeError("source changed during rendering")
        audit.append({"file": str(path), "sha256": initial, "source_px": source_size,
                      "rect_px": rect, "fit": mode, "cropped": mode == "cover"})
    options = {"dpi": (dpi, dpi)}
    if target:
        options["icc_profile"] = target["raw"]
    if output.suffix.lower() in (".jpg", ".jpeg"):
        options["quality"] = 95
    overwrite = bool(config.get("overwrite", False))
    publish_file(output, lambda path: canvas.save(path, **options), overwrite)
    data = {"status": "RENDERED_NOT_VISUALLY_VERIFIED", "size_mm": size,
            "pixel_size": [W, H], "dpi": dpi, "photos": len(audit),
            "background_sha256": bg_hash, "output_sha256": digest(output),
            "sources": audit, "visual_qa": "NOT_VERIFIED", "print_qa": "NOT_VERIFIED"}
    if target:
        data["color_management"] = target["record"]
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    publish_file(report, lambda path: path.write_text(payload, encoding="utf-8"), overwrite)
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    if args.spec.resolve() in (args.output.resolve(), args.report.resolve()):
        parser.error("spec is not an output")
    config = json.loads(args.spec.read_text(encoding="utf-8"))
    data = compose(config, args.spec.resolve().parent, args.output, args.report)
    print(f"{data['status']}: {data['pixel_size']} / {data['photos']} photos")


if __name__ == "__main__":
    main()
