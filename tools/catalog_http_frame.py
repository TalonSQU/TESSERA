"""Parse one bounded HTTP response from gh api --include."""
import re


def split_response(raw, max_body):
    if type(raw) is not bytes or type(max_body) is not int or max_body < 0:
        raise ValueError("HTTP_FRAME_INVALID")
    if len(raw) > max_body + 65536:
        raise ValueError("HTTP_FRAME_LIMIT")
    match = re.search(rb"\r?\n\r?\n", raw[:65536])
    if not match:
        raise ValueError("HTTP_FRAME_INVALID")
    header_block = raw[:match.start()]
    if b"\r" in header_block.replace(b"\r\n", b""):
        raise ValueError("HTTP_FRAME_INVALID")
    newline = b"\r\n" if b"\r\n" in header_block else b"\n"
    if (newline == b"\r\n" and (b"\n" in header_block.replace(b"\r\n", b"") or match.group() != b"\r\n\r\n")) or (newline == b"\n" and match.group() != b"\n\n"):
        raise ValueError("HTTP_FRAME_INVALID")
    lines = header_block.split(newline)
    status = re.fullmatch(rb"HTTP/(?:1\.[01]|2(?:\.0)?|3(?:\.0)?) ([2-5][0-9]{2})(?: [\x20-\x7e]*)?", lines[0]) if lines else None
    if not status or len(lines) > 129:
        raise ValueError("HTTP_FRAME_INVALID")
    headers = []
    for line in lines[1:]:
        name, sep, value = line.partition(b":")
        if (not sep or not re.fullmatch(rb"[A-Za-z0-9!#$%&'*+.^_`|~-]{1,128}", name)
                or any(c < 32 and c != 9 or c == 127 for c in value)):
            raise ValueError("HTTP_FRAME_INVALID")
        if name.lower() in (b"x-ratelimit-remaining", b"x-ratelimit-reset", b"retry-after"):
            headers.append((name.decode("ascii"), value.strip().decode("ascii", errors="replace")))
    body = raw[match.end():]
    if len(body) > max_body:
        raise ValueError("HTTP_FRAME_LIMIT")
    if re.match(rb"HTTP/(?:1\.[01]|2(?:\.0)?|3(?:\.0)?) [1-5][0-9]{2}(?: |\r?\n)", body):
        raise ValueError("HTTP_FRAME_INVALID")
    return int(status.group(1)), headers, body
