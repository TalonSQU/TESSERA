#!/usr/bin/env python3
"""Read-only catalog adapter: cap new write streams in an advisory task plan."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "repository-workflow" / "scripts"))
from plan_tasks import HELD, MAX_BYTES, PlanError, path_scope, plan, plan_work, unique_pairs




MAX_CONTEXT_BYTES = 65536
MAX_CONTEXT_FILES = 64


def context_plan(data, result, context):
    """Project declared document references, never their contents or authority."""
    def require(condition, reason):
        if not condition:
            raise PlanError(reason)

    require(isinstance(context, dict) and set(context) == {"schema_version", "common", "streams"}
            and type(context["schema_version"]) is int and context["schema_version"] == 1,
            "CONTEXT_SCHEMA")
    routes = context["streams"]
    require(isinstance(routes, dict) and set(routes) == set(data["streams"]), "CONTEXT_STREAMS")
    seen = {}

    def paths(values):
        require(isinstance(values, list) and len(values) <= MAX_CONTEXT_FILES, "CONTEXT_LIMIT")
        local = set()
        for value in values:
            key = path_scope(value)
            require(key != "." and all(part != ".git" and not part.startswith(" ")
                    for part in key.split("/")) and not any(unicodedata.category(c).startswith("C")
                    for c in value), "CONTEXT_PATH")
            require(key not in local, "CONTEXT_DUPLICATE")
            require(key not in seen or seen[key] == value, "CONTEXT_PATH_ALIAS")
            local.add(key)
            seen[key] = value
        require(len(seen) <= MAX_CONTEXT_FILES, "CONTEXT_LIMIT")
        return list(values), local

    common, common_keys = paths(context["common"])
    require(bool(common), "CONTEXT_COMMON_REQUIRED")
    by_stream = {}
    for stream in data["streams"]:
        extra, keys = paths(routes[stream])
        require(not keys & common_keys, "CONTEXT_DUPLICATE")
        by_stream[stream] = extra
    return {"common": common,
            "selected": [{"id": row["id"], "stream": row["stream"],
                          "additional": by_stream[row["stream"]]} for row in result["selection"]],
            "status": "READ_PLAN_ONLY", "source_verified": False,
            "files_read": False, "execution_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--max-active", type=int, default=2)
    parser.add_argument("--context", type=Path, help="Optional declared project document routes (JSON)")
    args = parser.parse_args()
    try:
        with args.tasks.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise PlanError("PLAN_SIZE")
        data = json.loads(raw, object_pairs_hook=unique_pairs)
        result = plan_work(data, args.max_active)
        if args.context is not None:
            with args.context.open("rb") as source:
                raw_context = source.read(MAX_CONTEXT_BYTES + 1)
            if len(raw_context) > MAX_CONTEXT_BYTES:
                raise PlanError("CONTEXT_LIMIT")
            result["context_plan"] = context_plan(data, result,
                json.loads(raw_context, object_pairs_hook=unique_pairs))
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        print(str(exc) if isinstance(exc, PlanError) else "PLAN_INPUT_INVALID", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
