"""Compose offline checks without granting publication authority."""
from tools.publication_claim_scope import check
from tools.publication_preflight import validate, validate_vk_wall
from tools.publication_crop import simulate
from tools.publication_media import inspect_png

def review(scope, claims, permissions, text, today, attachments=None, photo=None, crop=None, png_bytes=None):
    media = None
    if png_bytes is not None:
        if photo is not None:
            raise ValueError("ambiguous photo source")
        media = inspect_png(png_bytes)
        photo = {k: media[k] for k in ("width", "height", "bytes")}
        if crop is not None and tuple(crop[:2]) != (media["width"], media["height"]):
            raise ValueError("crop source mismatch")
    privacy = check(scope, claims, permissions)
    _, platform, surface, _ = scope
    if platform == "vk" and surface == "wall" and photo is None:
        rules = validate_vk_wall(text, [] if attachments is None else attachments, today)
    elif platform == "telegram" and surface == "channel" and attachments is None:
        rules = validate(platform, "sendMessage" if photo is None else "sendPhoto_multipart", text, today, photo)
    else:
        rules = {"rules": "NOT_VERIFIED"}
    framing = None if crop is None else simulate(*crop)
    return {"privacy": privacy, "rules": rules, "framing": framing, "media": media,
            "handoff": "NOT_VERIFIED", "publication": "NOT_RUN"}
