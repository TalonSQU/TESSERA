"""Offline draft metadata checks; never authorizes publication."""
from datetime import date

CHECKED = date(2026, 12, 18)
SOURCE = "https://core.telegram.org/bots/api"

def validate(platform, route, text, today, photo=None):
    if type(today) is not date or type(text) is not str:
        raise ValueError("invalid input")
    result = {"publication": "NOT_RUN", "file_verified": "NOT_VERIFIED",
              "native_preview": "NOT_VERIFIED", "errors": []}
    if platform != "telegram" or route not in ("sendMessage", "sendPhoto_multipart"):
        return dict(result, rules="NOT_VERIFIED")
    if not 0 <= (today - CHECKED).days <= 30:
        return dict(result, rules="STALE")
    errors = result["errors"]
    try:
        text.encode("utf-8")
    except UnicodeError:
        errors.append("invalid_unicode")
    limit = 4096 if route == "sendMessage" else 1024
    if len(text) > limit or (route == "sendMessage" and not text):
        errors.append("text_length")
    if route == "sendPhoto_multipart":
        if type(photo) is not dict or set(photo) != {"width", "height", "bytes"} or any(type(v) is not int or v <= 0 for v in photo.values()):
            errors.append("photo_metadata")
        else:
            w, h, n = photo["width"], photo["height"], photo["bytes"]
            if w+h > 10000 or max(w,h) > 20*min(w,h):
                errors.append("photo_dimensions")
            if n > 10000000:
                errors.append("conservative_byte_limit")
    elif photo is not None:
        errors.append("unexpected_photo")
    return dict(result, rules="FAIL" if errors else "DECLARED_LIMITS_PASS", source=SOURCE)


def validate_vk_wall(message, attachments, today):
    """Schema-only wall.post check; no access, length or media claims."""
    if type(today) is not date or type(message) is not str or type(attachments) is not list:
        raise ValueError("invalid input")
    result = {"publication": "NOT_RUN", "file_verified": "NOT_VERIFIED",
              "native_preview": "NOT_VERIFIED", "errors": [],
              "source": "https://github.com/VKCOM/vk-api-schema/blob/master/wall/methods.json",
              "source_blob": "cff8918997690bd073e0ad929d90c3c82be4abc4", "length": "NOT_VERIFIED", "permissions": "NOT_VERIFIED"}
    if not 0 <= (today - CHECKED).days <= 30:
        return dict(result, rules="STALE")
    if not message.strip() and not attachments:
        result["errors"].append("message_or_attachment_required")
    if any(type(x) is not str or not x.strip() for x in attachments):
        result["errors"].append("attachment_type")
    return dict(result, rules="FAIL" if result["errors"] else "DECLARED_SCHEMA_PASS")


def validate_telegram_story_photo(photo, today):
    """Bot API InputStoryContentPhoto metadata only; new multipart upload."""
    if type(today) is not date:
        raise ValueError("invalid input")
    result = {"publication": "NOT_RUN", "file_verified": "NOT_VERIFIED",
              "native_preview": "NOT_VERIFIED", "permissions": "NOT_VERIFIED",
              "source": SOURCE + "#inputstorycontentphoto", "errors": []}
    if not 0 <= (today - CHECKED).days <= 30:
        return dict(result, rules="STALE")
    errors = result["errors"]
    if type(photo) is not dict or set(photo) != {"width", "height", "bytes"} or any(type(v) is not int or v <= 0 for v in photo.values()):
        errors.append("photo_metadata")
    else:
        if (photo["width"], photo["height"]) != (1080, 1920):
            errors.append("photo_dimensions")
        if photo["bytes"] > 10000000:
            errors.append("conservative_byte_limit")
    return dict(result, rules="FAIL" if errors else "DECLARED_LIMITS_PASS")
