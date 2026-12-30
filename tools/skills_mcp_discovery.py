#!/usr/bin/env python3
"""Check supplied MCP Skills capability declarations before a proposed read."""
import json
import sys

EXTENSION = "io.modelcontextprotocol/skills"
VERSION = "2026-07-28"
MAX_INPUT = 256 * 1024
METHODS = {"skills/list", "skills/get", "resources/read", "resources/directory/read"}


class DiscoveryError(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise DiscoveryError(reason)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_KEY")
        result[key] = value
    return result


def check(data):
    require(type(data) is dict and set(data) == {
        "protocol_version", "client_capabilities", "discover_result", "method"
    }, "INPUT_INVALID")
    require(data["protocol_version"] == VERSION, "VERSION_NOT_SUPPORTED")
    method = data["method"]
    require(type(method) is str and method in METHODS, "METHOD_NOT_SUPPORTED")
    client, result = data["client_capabilities"], data["discover_result"]
    require(type(client) is dict and type(result) is dict, "CAPABILITIES_INVALID")
    require(result.get("resultType") == "complete", "DISCOVERY_INCOMPLETE")
    versions = result.get("supportedVersions")
    require(type(versions) is list and 0 < len(versions) <= 32
            and all(type(v) is str for v in versions) and VERSION in versions,
            "VERSION_NOT_DECLARED")
    server = result.get("capabilities")
    require(type(server) is dict and type(server.get("resources")) is dict, "RESOURCES_NOT_DECLARED")
    for caps in (client, server):
        extensions = caps.get("extensions")
        require(type(extensions) is dict and type(extensions.get(EXTENSION)) is dict,
                "SKILLS_NOT_DECLARED")
        settings = extensions[EXTENSION]
        require("directoryRead" not in settings or type(settings["directoryRead"]) is bool,
                "DIRECTORY_SETTING_INVALID")
    if method == "resources/directory/read":
        require(server["extensions"][EXTENSION].get("directoryRead") is True,
                "DIRECTORY_NOT_DECLARED")
    return {"status": "DECLARATIONS_MATCH", "method": method,
            "server_behavior": "NOT_VERIFIED", "client_behavior": "NOT_VERIFIED",
            "authorization_granted": False}


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        require(len(raw) <= MAX_INPUT, "INPUT_LIMIT")
        result, code = check(json.loads(raw.decode("utf-8"), object_pairs_hook=unique)), 0
    except DiscoveryError as exc:
        result, code = {"status": "NOT_VERIFIED", "reason": str(exc),
                        "authorization_granted": False}, 2
    except (ValueError, UnicodeError, RecursionError, OSError):
        result, code = {"status": "NOT_VERIFIED", "reason": "INPUT_INVALID",
                        "authorization_granted": False}, 2
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main())
