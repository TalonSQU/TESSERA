#!/usr/bin/env python3
"""Draft: validate recorded design choices and a narrow solid sRGB color contract."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
from pathlib import Path
import re
import sys

MAX_BYTES = 256 * 1024
ID = re.compile(r"[a-z][a-z0-9-]{0,63}\Z")
HEX = re.compile(r"#[0-9a-fA-F]{6}\Z")
SNAPSHOT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})\Z")
AXES = ("composition", "typography", "color", "form", "motion")
ROLES = ("background", "text", "muted", "accent", "on-accent", "focus")
PAIRS = (("text", "background", 4.5), ("muted", "background", 4.5),
         ("on-accent", "accent", 4.5), ("focus", "background", 3.0))


class ContractError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise ContractError(code)


def fields(obj, keys):
    require(isinstance(obj, dict) and set(obj) == set(keys), "CONTRACT_FIELDS")


def ident(value):
    require(isinstance(value, str) and ID.fullmatch(value), "CONTRACT_ID")
    return value


def text(value):
    require(isinstance(value, str) and 0 < len(value.strip()) <= 1024 and len(value) <= 1024
            and all(ord(c) >= 32 and not 0xd800 <= ord(c) <= 0xdfff for c in value), "CONTRACT_TEXT")
    return value.strip()


def unique_pairs(rows):
    result = {}
    for key, value in rows:
        require(key not in result, "CONTRACT_DUPLICATE_KEY")
        result[key] = value
    return result


def luminance(color):
    require(isinstance(color, str) and HEX.fullmatch(color), "CONTRACT_COLOR")
    def linear(channel):
        value = int(channel, 16) / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    return sum(weight * linear(color[i:i + 2]) for weight, i in zip((0.2126, 0.7152, 0.0722), (1, 3, 5)))


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


def scope_expectation(expected, data):
    """Compare a separate caller-supplied scope; do not infer authority from it."""
    fields(expected, ("schema_version", "project_id", "snapshot", "mode", "surface",
                      "color_applicability", "required_themes"))
    require(type(expected["schema_version"]) is int and expected["schema_version"] == 1,
            "EXPECT_VERSION")
    ident(expected["project_id"])
    require(isinstance(expected["snapshot"], str) and SNAPSHOT.fullmatch(expected["snapshot"]),
            "EXPECT_SNAPSHOT")
    require(expected["mode"] in ("LOCAL", "GITHUB", "HYBRID"), "EXPECT_MODE")
    require(expected["surface"] in ("WEB", "DESKTOP", "MOBILE", "CLI", "DOCS", "MEDIA", "NONE"),
            "EXPECT_SURFACE")
    require(expected["color_applicability"] in ("APPLICABLE", "NOT_APPLICABLE"), "EXPECT_COLOR")
    required = expected["required_themes"]
    require(isinstance(required, list) and len(required) <= 8, "EXPECT_THEMES")
    names = [ident(x) for x in required]
    require(len(names) == len(set(names)) and
            bool(names) == (expected["color_applicability"] == "APPLICABLE"), "EXPECT_THEMES")
    project = data["project"]
    require(all(expected[k] == project[v] for k, v in
                (("project_id", "id"), ("snapshot", "snapshot"), ("mode", "mode"), ("surface", "surface")))
            and expected["color_applicability"] == data["color_applicability"]
            and set(names) == set(data["required_themes"]), "EXPECT_SCOPE_MISMATCH")
    canonical = json.dumps(expected, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                           allow_nan=False).encode("ascii")
    return {"status": "MATCH_RECORDED", "expectation_sha256": hashlib.sha256(canonical).hexdigest(),
            "authority": "NOT_VERIFIED"}


def evaluate(data, expected=None):
    fields(data, ("schema_version", "project", "directions", "selected", "decision",
                  "color_applicability", "color_reason", "required_themes", "themes"))
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "CONTRACT_VERSION")
    project = data["project"]
    fields(project, ("id", "snapshot", "mode", "surface", "purpose", "audience", "stack"))
    ident(project["id"])
    require(isinstance(project["snapshot"], str) and SNAPSHOT.fullmatch(project["snapshot"]), "CONTRACT_SNAPSHOT")
    require(project["mode"] in ("LOCAL", "GITHUB", "HYBRID"), "CONTRACT_MODE")
    require(project["surface"] in ("WEB", "DESKTOP", "MOBILE", "CLI", "DOCS", "MEDIA", "NONE"), "CONTRACT_SURFACE")
    for name in ("purpose", "audience", "stack"):
        text(project[name])
    directions = data["directions"]
    require(isinstance(directions, list) and 2 <= len(directions) <= 8, "CONTRACT_DIRECTIONS")
    ids, signatures = set(), set()
    for direction in directions:
        fields(direction, ("id", *AXES, "rationale", "tradeoff"))
        name = ident(direction["id"])
        signature = tuple(text(direction[axis]).casefold() for axis in AXES)
        require(name not in ids and signature not in signatures, "CONTRACT_DUPLICATE_DIRECTION")
        ids.add(name)
        signatures.add(signature)
        text(direction["rationale"])
        text(direction["tradeoff"])
    require(ident(data["selected"]) in ids, "CONTRACT_SELECTION")
    text(data["decision"])
    text(data["color_reason"])
    applicable = data["color_applicability"]
    require(applicable in ("APPLICABLE", "NOT_APPLICABLE"), "CONTRACT_APPLICABILITY")
    themes, required = data["themes"], data["required_themes"]
    require(isinstance(themes, dict) and isinstance(required, list) and len(themes) <= 8
            and len(required) <= 8, "CONTRACT_THEMES")
    needed = [ident(x) for x in required]
    require(len(needed) == len(set(needed)), "CONTRACT_THEMES")
    require(set(themes) == set(needed), "CONTRACT_THEME_COVERAGE")
    require(bool(themes) == (applicable == "APPLICABLE"), "CONTRACT_APPLICABILITY")
    results = []
    for theme in sorted(themes):
        ident(theme)
        fields(themes[theme], ROLES)
        for fg, bg, minimum in PAIRS:
            ratio = contrast(themes[theme][fg], themes[theme][bg])
            results.append({"theme": theme, "foreground": fg, "background": bg,
                            "ratio": ratio, "minimum": minimum, "status": "PASS" if ratio >= minimum else "FAIL"})
    scope = ({"status": "NOT_SUPPLIED", "expectation_sha256": None, "authority": "NOT_VERIFIED"}
             if expected is None else scope_expectation(expected, data))
    canonical = json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    return {"status": "BLOCKED" if any(x["status"] == "FAIL" for x in results) else "CONTRACT_VALIDATED",
            "contract_sha256": hashlib.sha256(canonical).hexdigest(), "snapshot": project["snapshot"],
            "selected": data["selected"], "color_scope": applicable, "pairs": results,
            "scope_expectation": scope,
            "originality": "NOT_VERIFIED", "source_authenticity": "NOT_VERIFIED",
            "runtime_acceptance": "NOT_VERIFIED", "release_authorized": False}


def css(data, expected=None):
    report = evaluate(data, expected)
    require(report["status"] == "CONTRACT_VALIDATED" and data["themes"], "CONTRACT_CSS_BLOCKED")
    return "\n".join('[data-theme="' + theme + '"] {\n' +
                     "".join(f"  --{role}: {data['themes'][theme][role].lower()};\n" for role in ROLES) + "}"
                     for theme in sorted(data["themes"])) + "\n"


def load(path):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and not
            getattr(before, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0),
            "CONTRACT_FILE_TYPE")
    require(before.st_size <= MAX_BYTES, "CONTRACT_SIZE")
    # O_NONBLOCK/O_NOFOLLOW protect the final component where supported. This
    # is bounded file input, not a filesystem sandbox or a portable path lease.
    flags = (os.O_RDONLY | getattr(os, "O_BINARY", 0) |
             getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_NOFOLLOW", 0))
    fd = os.open(path, flags)
    try:
        opened = os.fstat(fd)
        require(stat.S_ISREG(opened.st_mode) and os.path.samestat(before, opened), "CONTRACT_FILE_CHANGED")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(MAX_BYTES + 1)
        after = os.fstat(fd)
        current = path.lstat()
        require(os.path.samestat(after, current) and after.st_size == opened.st_size == len(raw)
                and after.st_mtime_ns == opened.st_mtime_ns and stat.S_ISREG(current.st_mode),
                "CONTRACT_FILE_CHANGED")
    finally:
        os.close(fd)
    require(len(raw) <= MAX_BYTES, "CONTRACT_SIZE")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ContractError("CONTRACT_NUMBER")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--css", action="store_true")
    parser.add_argument("--expect", type=Path, help="Separate caller-supplied project scope; not proof of authority")
    args = parser.parse_args()
    try:
        data = load(args.contract)
        expected = load(args.expect) if args.expect is not None else None
        if args.expect is not None:
            require(expected is not None, "EXPECT_FIELDS")
        if args.css:
            print(css(data, expected), end="")
            return 0
        report = evaluate(data, expected)
        print(json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2))
        return 0 if report["status"] == "CONTRACT_VALIDATED" else 3
    except (OSError, ValueError, TypeError, RecursionError, OverflowError) as exc:
        print("BLOCKED: " + (str(exc) if isinstance(exc, ContractError) else "CONTRACT_INPUT_INVALID"), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
