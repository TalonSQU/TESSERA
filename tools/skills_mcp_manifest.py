#!/usr/bin/env python3
"""Check one supplied Skills-over-MCP resource against its declared manifest."""
from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import json
import re
import sys
from urllib.parse import urlsplit

MAX_INPUT = 2 * 1024 * 1024
MAX_RESOURCE = 1024 * 1024
MAX_MANIFEST = 256
DIGEST = re.compile(r"sha256:([0-9a-f]{64})\Z")


class ContractError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise ContractError(reason)


def uri(value):
    """The pilot supports only simple skill:// paths without escaping."""
    if type(value) is not str or not 0 < len(value) <= 2048:
        return False
    try:
        parsed = urlsplit(value)
        parts = parsed.path.split("/")
        return (parsed.scheme == "skill" and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", parsed.netloc)
                and len(parsed.netloc) <= 64 and not parsed.query and not parsed.fragment
                and value == "skill://" + parsed.netloc + parsed.path
                and len(parts) >= 2 and parts[0] == ""
                and all(re.fullmatch(r"[A-Za-z0-9._-]+", part) and part not in (".", "..")
                        for part in parts[1:]))
    except ValueError:
        return False


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_KEY")
        result[key] = value
    return result


def check(data, expected_server, requested_uri, expected_manifest=None):
    require(type(data) is dict and set(data) == {"server_id", "skill_result", "read_result"},
            "INPUT_INVALID")
    require(type(expected_server) is str and 0 < len(expected_server) <= 512
            and data["server_id"] == expected_server, "SERVER_ID_MISMATCH")
    require(uri(requested_uri), "URI_INVALID")
    result, read = data["skill_result"], data["read_result"]
    require(type(result) is dict and result.get("resultType") == "complete"
            and type(result.get("skill")) is dict, "SKILL_RESULT_INVALID")
    skill = result["skill"]
    require(uri(skill.get("uri")) and type(skill.get("frontmatter")) is dict
            and type(skill["frontmatter"].get("name")) is str
            and type(skill["frontmatter"].get("description")) is str
            and 0 < len(skill["frontmatter"]["description"].strip()) <= 1024, "SKILL_INVALID")
    root = urlsplit(skill["uri"])
    require(root.path == "/SKILL.md" and skill["frontmatter"]["name"] == root.netloc,
            "SKILL_INVALID")
    manifest = skill.get("resources")
    require(manifest != "dynamic", "DYNAMIC_NOT_VERIFIED")
    require(type(manifest) is list and 0 < len(manifest) <= MAX_MANIFEST, "MANIFEST_INVALID")
    entries = {}
    for entry in manifest:
        require(type(entry) is dict and uri(entry.get("uri"))
                and type(entry.get("digest")) is str and DIGEST.fullmatch(entry["digest"])
                and type(entry.get("size")) is int and 0 <= entry["size"] <= MAX_RESOURCE,
                "MANIFEST_INVALID")
        require(urlsplit(entry["uri"]).netloc == root.netloc, "RESOURCE_OUTSIDE_SKILL")
        require(entry["uri"] not in entries, "MANIFEST_DUPLICATE_URI")
        entries[entry["uri"]] = entry
    require(skill["uri"] in entries and requested_uri in entries, "RESOURCE_NOT_DECLARED")
    manifest_subject = {"server_id": expected_server, "skill_uri": skill["uri"],
                        "frontmatter": skill["frontmatter"],
                        "resources": [entries[key] for key in sorted(entries)]}
    encoded = json.dumps(manifest_subject, sort_keys=True, ensure_ascii=True,
                         separators=(",", ":"), allow_nan=False).encode("ascii")
    manifest_sha256 = hashlib.sha256(encoded).hexdigest()
    if expected_manifest is not None:
        require(type(expected_manifest) is str and re.fullmatch(r"[0-9a-f]{64}", expected_manifest),
                "MANIFEST_PIN_INVALID")
        require(manifest_sha256 == expected_manifest, "MANIFEST_CHANGED")
    require(type(read) is dict and read.get("resultType") == "complete"
            and type(read.get("contents")) is list and len(read["contents"]) == 1
            and type(read["contents"][0]) is dict, "READ_RESULT_INVALID")
    content = read["contents"][0]
    require(content.get("uri") == requested_uri, "RESOURCE_URI_MISMATCH")
    require(("text" in content) != ("blob" in content), "CONTENT_INVALID")
    try:
        if "text" in content:
            require(type(content["text"]) is str, "CONTENT_INVALID")
            raw = content["text"].encode("utf-8")
        else:
            require(type(content["blob"]) is str, "CONTENT_INVALID")
            raw = base64.b64decode(content["blob"], validate=True)
    except (UnicodeError, binascii.Error, ValueError):
        raise ContractError("CONTENT_INVALID") from None
    entry = entries[requested_uri]
    require(len(raw) <= MAX_RESOURCE and len(raw) == entry["size"], "SIZE_MISMATCH")
    require("sha256:" + hashlib.sha256(raw).hexdigest() == entry["digest"], "DIGEST_MISMATCH")
    return {"status": "RESOURCE_INTEGRITY_MATCH", "resource_bytes": len(raw),
            "manifest_resources": len(entries), "server_identity": "DECLARED_MATCH",
            "manifest_sha256": manifest_sha256,
            "manifest_pin": "DECLARED_MATCH" if expected_manifest is not None else "NOT_PROVIDED",
            "source_authenticity": "NOT_VERIFIED", "activation": "NOT_VERIFIED",
            "authorization_granted": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-server-id", required=True,
                        help="Server identity from the trusted host connection")
    parser.add_argument("--resource-uri", required=True, help="Previously selected resource URI")
    parser.add_argument("--expected-manifest-sha256", help="Previously approved manifest fingerprint")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        require(len(raw) <= MAX_INPUT, "INPUT_LIMIT")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        result, code = check(data, args.expected_server_id, args.resource_uri, args.expected_manifest_sha256), 0
    except ContractError as exc:
        result, code = {"status": "NOT_VERIFIED", "reason": str(exc),
                        "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "NOT_VERIFIED", "reason": "INPUT_INVALID",
                        "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
