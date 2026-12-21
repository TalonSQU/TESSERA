#!/usr/bin/env python3
"""Local visual review utilities. No network calls or automatic installations."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

from visual_review import artifact, bounded_bytes, direct, read_json

MAX_HTML = 2 * 1024 * 1024
PNG = b'\x89PNG\r\n\x1a\n'


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Audit(HTMLParser):
    """Report source-level hints for human review, never computed visual verdicts."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.findings = []
        self.hidden = 0

    def add(self, rule, detail):
        self.findings.append({"line": self.getpos()[0], "rule": rule, "detail": detail})

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template"):
            self.hidden += 1
        if self.hidden:
            return
        attrs = dict(attrs)
        style = (attrs.get("style") or "").lower()
        classes = (attrs.get("class") or "").lower().split()
        values = " ".join(classes) + " " + style
        if re.search(r"(?:gradient|linear-gradient|radial-gradient)", values):
            self.add("decorative-gradient", "Check whether the gradient communicates meaning.")
        if re.search(r"(?:drop-shadow|box-shadow|shadow-|glow|neon)", values):
            self.add("depth-effect", "Check competing shadows and contrast.")
        if re.search(r"(?:animate-(?:pulse|bounce|ping)|infinite|parallax)", values):
            self.add("repeating-motion", "Check purpose and reduced-motion behavior.")
        if re.search(r"(?:text-transform\s*:\s*uppercase|\buppercase\b|\btracking-widest\b)", values):
            self.add("label-casing", "Check readability and locale conventions.")
        if tag == "img" and "alt" not in attrs:
            self.add("missing-alt", "Determine whether the image needs alternative text.")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template") and self.hidden:
            self.hidden -= 1

    def handle_data(self, data):
        if not self.hidden and any(0x1F300 <= ord(c) <= 0x1FAFF or ord(c) == 0x2728 for c in data):
            self.add("emoji-label", "Check whether decorative symbols replace meaningful labels.")


def audit(args):
    path = args.input.absolute()
    direct(path)
    require(path.is_file() and path.stat().st_size <= MAX_HTML, "HTML file missing or too large")
    parser = Audit()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.close()
    return {"scope": "static HTML hints", "findings": parser.findings,
            "rendered_quality": "NOT_VERIFIED",
            "limits": ["External CSS, runtime layout and interaction are not inspected.",
                       "Findings require contextual review."]}


def brief(args):
    fields = [args.product, args.audience, args.goal, args.subject]
    require(all(v.strip() and len(v) <= 500 for v in fields), "brief fields must be 1–500 characters")
    prompt = (f"Create a {args.surface} visual for {args.product}, intended for {args.audience}. "
              f"Support the goal: {args.goal}. Show {args.subject}. "
              "Use the approved brand palette and a clear focal point. Reserve calm space for text. "
              "Avoid embedded lettering, logos and watermarks. Specify lighting, composition and "
              "aspect ratio before generation. Verify rights and accessibility before use.")
    return {"product": args.product, "audience": args.audience, "goal": args.goal,
            "subject": args.subject, "surface": args.surface, "rights": args.rights,
            "prompt": prompt, "generation": "NOT_PERFORMED",
            "approval": "REQUIRED_BEFORE_EXTERNAL_OR_PAID_USE"}


def texture(args):
    for color in (args.ink, args.paper):
        require(bool(re.fullmatch(r"#[0-9a-fA-F]{6}", color)), "colors must be six-digit hex")
    matrix = read_json(args.input.absolute())
    require(isinstance(matrix, list) and 1 <= len(matrix) <= 128, "invalid row count")
    require(isinstance(matrix[0], list) and 1 <= len(matrix[0]) <= 128, "invalid column count")
    height, width = len(matrix), len(matrix[0])
    require(all(isinstance(row, list) and len(row) == width and
                all(type(v) is int and 0 <= v <= 255 for v in row) for row in matrix),
            "matrix must be rectangular integers from 0 to 255")
    ink = [int(args.ink[i:i+2], 16) for i in (1, 3, 5)]
    paper = [int(args.paper[i:i+2], 16) for i in (1, 3, 5)]
    if args.mode == "glyphs":
        ramp = " .:-=+*#%@"
        parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width*8} {height*12}">',
                 f'<rect width="{width*8}" height="{height*12}" fill="{args.paper}"/>',
                 f'<g fill="{args.ink}" font-family="monospace" font-size="12">']
        for y, row in enumerate(matrix):
            for x, value in enumerate(row):
                glyph = ramp[round((255-value) * (len(ramp)-1) / 255)]
                if glyph != " ":
                    parts.append(f'<text x="{x*8}" y="{y*12+10}">{glyph}</text>')
        return "".join(parts) + "</g></svg>"
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}">',
             f'<rect width="{width}" height="{height}" fill="{args.paper}"/>']
    for y, row in enumerate(matrix):
        for x, value in enumerate(row):
            strength = (255 - value) / 255
            if args.mode == "dots":
                parts.append(f'<circle cx="{x+.5}" cy="{y+.5}" r="{.49*strength:.4f}" fill="{args.ink}"/>')
            else:
                rgb = "#" + "".join(f"{round(p+(i-p)*strength):02x}" for i, p in zip(ink, paper))
                parts.append(f'<rect x="{x}" y="{y}" width="1" height="1" fill="{rgb}"/>')
    return "".join(parts) + "</svg>"


def frames_from(manifest):
    data = read_json(manifest)
    require(isinstance(data, dict) and data.get("version") == 1, "invalid manifest version")
    frames = data.get("frames")
    require(isinstance(frames, list) and 2 <= len(frames) <= 12, "provide 2–12 frames")
    result, dimensions, total = [], None, 0
    for frame in frames:
        require(isinstance(frame, dict), "invalid frame")
        path = artifact(manifest.parent, frame.get("path"))
        raw = bounded_bytes(path)
        total += len(raw)
        require(total <= 64 * 1024 * 1024, "frames exceed total size limit")
        require(isinstance(frame.get("sha256"), str) and
                hashlib.sha256(raw).hexdigest() == frame["sha256"], "frame hash mismatch")
        require(len(raw) >= 24 and raw[:8] == PNG and raw[12:16] == b"IHDR", "PNG header required")
        size = struct.unpack(">II", raw[16:24])
        require(all(2 <= n <= 4096 and n % 2 == 0 for n in size), "even dimensions up to 4096 required")
        if dimensions is None:
            dimensions = size
        require(size == dimensions, "all frames must have identical dimensions")
        result.append(raw)
    return result


def story(args):
    manifest = args.manifest.absolute()
    output = args.output.absolute()
    direct(output)
    require(output.suffix.lower() == ".mp4" and output.parent.is_dir() and not output.exists(),
            "output must be a new MP4 in an existing directory")
    frames = frames_from(manifest)
    encoder = args.encoder
    require(encoder.is_absolute(), "encoder must be an absolute trusted executable")
    direct(encoder)
    require(encoder.is_file(), "encoder unavailable")
    with tempfile.TemporaryDirectory(prefix="tessera-visual-") as temp:
        root = Path(temp)
        for i, raw in enumerate(frames):
            (root / f"frame-{i:03}.png").write_bytes(raw)
        video = root / "story.mp4"
        command = [str(encoder), "-n", "-loglevel", "error", "-framerate", f"1/{args.seconds}",
                   "-i", str(root / "frame-%03d.png"), "-vf", "fps=25,format=yuv420p",
                   "-c:v", "libx264", "-movflags", "+faststart", str(video)]
        completed = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, timeout=120, check=False)
        require(completed.returncode == 0 and video.is_file(), "encoder failed")
        require(0 < video.stat().st_size <= 256 * 1024 * 1024, "invalid output size")
        direct(output)
        with output.open("xb") as target, video.open("rb") as source:
            shutil.copyfileobj(source, target)
    return {"status": "CREATED", "frames": len(frames), "seconds": len(frames) * args.seconds,
            "transition": "cuts", "visual_quality": "NOT_VERIFIED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("audit")
    p.add_argument("input", type=Path)
    p = commands.add_parser("brief")
    for field in ("product", "audience", "goal", "subject"):
        p.add_argument("--" + field, required=True)
    p.add_argument("--rights", choices=("unknown", "owned", "licensed"), required=True)
    p.add_argument("--surface", choices=("hero", "dashboard", "empty-state"), default="hero")
    p = commands.add_parser("texture")
    p.add_argument("input", type=Path)
    p.add_argument("--mode", choices=("dots", "duotone", "glyphs"), required=True)
    p.add_argument("--ink", required=True)
    p.add_argument("--paper", required=True)
    p = commands.add_parser("story")
    p.add_argument("manifest", type=Path)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--encoder", type=Path, required=True)
    p.add_argument("--seconds", type=int, choices=(1, 2, 3), default=2)
    args = parser.parse_args()
    try:
        result = {"audit": audit, "brief": brief, "texture": texture, "story": story}[args.command](args)
        print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, OSError, TypeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"status": "NOT_VERIFIED", "reason": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
