#!/usr/bin/env python3
"""Verify integrity and coverage of supplied visual evidence, not visual quality."""
import argparse
import hashlib
import json
import ntpath
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import stat
import struct
import sys

LIMIT = 16 * 1024 * 1024
SEVERITIES = {"info", "minor", "major", "critical"}


class Invalid(ValueError):
    pass


class Missing(ValueError):
    pass


def reserved(part):
    checker = getattr(ntpath, "isreserved", None)
    return checker(part) if checker else PureWindowsPath(part).is_reserved()


def require(condition, message):
    if not condition:
        raise Invalid(message)


def direct(path):
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise Invalid("redirected path")


def artifact(root, name):
    require(isinstance(name, str) and name and "\\" not in name and ":" not in name
            and all(ord(c) >= 32 for c in name)
            and not PureWindowsPath(name).drive, "invalid artifact path")
    p = PurePosixPath(name)
    require(not p.is_absolute() and p.as_posix() == name
            and all(part not in (".", "..") and not part.endswith((".", " "))
                    and not reserved(part) for part in p.parts), "invalid artifact path")
    target = root.joinpath(*p.parts)
    direct(target)
    if not target.exists():
        raise Missing("artifact missing")
    require(target.is_file(), "artifact is not a file")
    return target


def bounded_bytes(path):
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    require(len(data) <= LIMIT, "file exceeds size limit")
    return data


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def invalid_constant(_):
    raise Invalid("invalid JSON constant")


def read_json(path):
    direct(path)
    if not path.exists():
        raise Missing("JSON input missing")
    require(path.is_file() and path.stat().st_size <= LIMIT, "invalid JSON file")
    try:
        return json.loads(bounded_bytes(path).decode("utf-8"), object_pairs_hook=unique_object,
                          parse_constant=invalid_constant)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise Invalid("invalid JSON") from exc


def check_strict_png(data):
    """Reuse the asset pack's bounded RGB/RGBA screenshot profile."""
    import asset_pack
    require(len(data) >= 33 and data.startswith(asset_pack.SIGNATURE), "invalid PNG signature")
    width, height = struct.unpack_from(">II", data, 16)
    require(width > 0 and height > 0 and width * height <= asset_pack.MAX_PIXELS,
            "PNG dimensions exceed strict profile")
    try:
        asset_pack.check_png(data, width, height)
    except asset_pack.PackError as exc:
        raise Invalid(str(exc)) from exc


def build_id(value):
    return (isinstance(value, str) and len(value) in (40, 64)
            and all(c in "0123456789abcdef" for c in value))


def check(scope, evidence, root, strict_png=False, require_build=False):
    require(isinstance(scope, dict) and type(scope.get("version")) is int
            and scope["version"] == 1, "invalid scope version")
    builds = scope.get("builds")
    if builds is None:
        if require_build:
            raise Missing("expected builds missing")
    else:
        require(isinstance(builds, dict) and set(builds) == {"before", "after"}
                and all(build_id(value) for value in builds.values()), "invalid expected builds")
    states = scope.get("states")
    require(isinstance(states, list) and states, "scope states required")
    expected = {}
    for state in states:
        require(isinstance(state, dict), "invalid state")
        key = state.get("id")
        viewport = state.get("viewport")
        require(isinstance(key, str) and key and key not in expected, "invalid or duplicate state id")
        require(isinstance(viewport, dict) and all(type(viewport.get(k)) is int and viewport[k] > 0
                for k in ("width", "height")), "invalid viewport")
        require(state.get("theme") in ("light", "dark", "system"), "invalid theme")
        expected[key] = (viewport, state["theme"])
    if evidence is None:
        raise Missing("evidence missing")
    require(isinstance(evidence, dict) and type(evidence.get("version")) is int
            and evidence["version"] == 1, "invalid evidence version")
    captures = evidence.get("captures")
    findings = evidence.get("findings")
    if captures is None or findings is None:
        raise Missing("captures or findings missing")
    require(isinstance(captures, list) and isinstance(findings, list), "invalid evidence lists")
    seen = set()
    for capture in captures:
        require(isinstance(capture, dict), "invalid capture")
        key = capture.get("state_id")
        require(isinstance(key, str) and key in expected and key not in seen, "unknown or duplicate capture")
        if "viewport" not in capture or "theme" not in capture:
            raise Missing("capture viewport or theme missing")
        viewport = capture["viewport"]
        require(isinstance(viewport, dict) and all(type(viewport.get(k)) is int
                for k in ("width", "height")), "invalid capture viewport")
        require((viewport, capture["theme"]) == expected[key], "capture state mismatch")
        seen.add(key)
        paths = []
        for phase in ("before", "after"):
            item = capture.get(phase)
            if item is None:
                raise Missing(phase + " evidence missing")
            require(isinstance(item, dict), "invalid artifact")
            if builds is not None:
                if "build_id" not in item:
                    raise Missing(phase + " build id missing")
                require(build_id(item["build_id"]) and item["build_id"] == builds[phase],
                        phase + " build id mismatch")
            elif "build_id" in item:
                raise Missing("expected builds missing")
            digest = item.get("sha256")
            require(isinstance(digest, str) and len(digest) == 64
                    and all(c in "0123456789abcdef" for c in digest), "invalid sha256")
            path = artifact(root, item.get("path"))
            paths.append(path)
            require(path.stat().st_size <= LIMIT, "artifact exceeds size limit")
            data = bounded_bytes(path)
            require(hashlib.sha256(data).hexdigest() == digest, "artifact hash mismatch")
            if strict_png:
                check_strict_png(data)
        require(not paths[0].samefile(paths[1]), "before and after must be distinct files")
    if seen != set(expected):
        raise Missing("capture coverage incomplete")
    for finding in findings:
        require(isinstance(finding, dict) and finding.get("state_id") in expected, "invalid finding state")
        require(finding.get("severity") in SEVERITIES, "invalid finding severity")
        for field in ("location", "summary"):
            require(isinstance(finding.get(field), str) and finding[field].strip(), "invalid finding " + field)
    result = {"status": "PASS", "states": len(seen), "findings": len(findings),
              "visual_quality": "NOT_VERIFIED"}
    result["build_identity"] = "DECLARED_MATCH" if builds is not None else "NOT_VERIFIED"
    if strict_png:
        result["png_profile"] = "BOUNDED_RGB_RGBA_VERIFIED"
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--strict-png", action="store_true",
                        help="also verify the bounded RGB/RGBA PNG profile used by asset_pack")
    parser.add_argument("--require-build", action="store_true",
                        help="require expected and per-artifact declared build identities")
    args = parser.parse_args(argv)
    try:
        scope_path = Path(os.path.abspath(args.scope))
        evidence_path = Path(os.path.abspath(args.evidence))
        result = check(read_json(scope_path), read_json(evidence_path), evidence_path.parent, args.strict_png, args.require_build)
        code = 0
    except Missing as exc:
        result, code = {"status": "NOT_VERIFIED", "reason": str(exc)}, 2
    except (Invalid, OSError, TypeError) as exc:
        result, code = {"status": "INVALID", "reason": str(exc)}, 1
    print(json.dumps(result, ensure_ascii=False))
    return code


if __name__ == "__main__":
    sys.exit(main())
