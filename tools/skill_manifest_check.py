"""Verify supplied MCP skill bytes against a retained manifest, offline."""
import hashlib
import re


def verify(server, uri, manifest, supplied):
    """Compare one requested resource with a retained manifest. No loading."""
    if not isinstance(server, str) or not server or not isinstance(uri, str):
        raise ValueError("IDENTITY_INVALID")
    if not isinstance(manifest, dict) or not isinstance(supplied, dict):
        raise ValueError("MANIFEST_INVALID")
    if supplied.get("server") != server or supplied.get("uri") != uri:
        raise ValueError("ORIGIN_MISMATCH")
    entry = manifest.get(uri)
    if not isinstance(entry, dict):
        raise ValueError("RESOURCE_NOT_APPROVED")
    digest, size, data = entry.get("digest"), entry.get("size"), supplied.get("bytes")
    if (not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
            or type(size) is not int or not 0 <= size <= 16 * 1024 * 1024
            or not isinstance(data, bytes)):
        raise ValueError("RESOURCE_INVALID")
    if len(data) != size or "sha256:" + hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("CONTENT_MISMATCH")
    return {"status": "BYTES_MATCH", "activation_authorized": False}
