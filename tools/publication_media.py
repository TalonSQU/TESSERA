"""Publication PNG inspection using the existing Design Direction validator."""
import hashlib
import struct
from pathlib import Path
import importlib.util

def inspect_png(data):
    if type(data) is not bytes or not 33 <= len(data) <= 4 * 1024 * 1024:
        raise ValueError("invalid PNG byte count")
    path = Path(__file__).resolve().parents[1] / "skills/design-direction/scripts/asset_pack.py"
    spec = importlib.util.spec_from_file_location("publication_asset_pack", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Design Direction unavailable")
    pack = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pack)
    w, h = struct.unpack_from(">II", data, 16)
    if not (1 <= w <= 4096 and 1 <= h <= 4096 and w*h <= pack.MAX_PIXELS):
        raise ValueError("invalid PNG dimensions")
    pack.check_png(data, w, h)
    return {"width": w, "height": h, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "png_structure": "PASS", "visual_review": "NOT_VERIFIED",
            "publication": "NOT_RUN"}
