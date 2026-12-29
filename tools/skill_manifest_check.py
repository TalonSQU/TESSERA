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


def validate_entry(entry):
    """Validate the bounded static subset of an MCP skill entry offline.

    This checks the declared manifest only. The caller must authenticate the
    server, compare fetched frontmatter, obtain consent and verify each read.
    """
    if not isinstance(entry, dict):
        raise ValueError("ENTRY_INVALID")
    uri, frontmatter, resources = (entry.get(k) for k in ("uri", "frontmatter", "resources"))
    if (not isinstance(uri, str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9+.-]*://[^/?#%\\]+(?:/[^/?#%\\]+)*/SKILL\.md", uri)
            or any(ord(c) < 33 for c in uri) or not isinstance(frontmatter, dict)
            or not isinstance(frontmatter.get("name"), str)
            or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", frontmatter["name"])
            or len(frontmatter["name"]) > 64
            or not isinstance(frontmatter.get("description"), str) or not frontmatter["description"].strip()):
        raise ValueError("ENTRY_INVALID")
    root = uri[:-len("/SKILL.md")]
    if any(part in ("", ".", "..") for part in root.split("://", 1)[1].split("/")):
        raise ValueError("URI_INVALID")
    if root.rsplit("/", 1)[-1] != frontmatter["name"]:
        raise ValueError("NAME_MISMATCH")
    if not isinstance(resources, list) or not 1 <= len(resources) <= 512:
        raise ValueError("RESOURCES_INVALID_OR_DYNAMIC")
    result, total = {}, 0
    for resource in resources:
        if not isinstance(resource, dict):
            raise ValueError("RESOURCE_INVALID")
        path, digest, size = (resource.get(k) for k in ("uri", "digest", "size"))
        if (not isinstance(path, str) or not path.startswith(root + "/")
                or any(c in path for c in "?#%\\") or any(ord(c) < 33 for c in path)
                or any(part in ("", ".", "..") for part in path[len(root) + 1:].split("/"))
                or path in result or not isinstance(digest, str)
                or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)
                or type(size) is not int or size < 0):
            raise ValueError("RESOURCE_INVALID")
        total += size
        if total > 16 * 1024 * 1024:
            raise ValueError("RESOURCE_LIMIT")
        result[path] = resource
    if uri not in result:
        raise ValueError("SKILL_RESOURCE_MISSING")
    return result
