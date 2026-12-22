"""Review declared self-use dispositions using the existing Evidence Core."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/project-audit/scripts"))
import evidence_core as core

DISPOSITIONS = {"USED", "NOT_APPLICABLE", "UNAVAILABLE", "UNSAFE"}


def review(data):
    core.fields(data, ("register", "dispositions"))
    result = core.evaluate(data["register"])
    criteria = {row["id"]: row for row in result["criteria"]}
    rows = data["dispositions"]
    core.require(isinstance(rows, list) and len(rows) == len(criteria), "SELF_USE_COVERAGE")
    seen, output = set(), []
    for row in rows:
        core.fields(row, ("id", "disposition", "reason", "fallback", "next_step"))
        ident = core.ident(row["id"])
        core.require(ident in criteria and ident not in seen, "SELF_USE_COVERAGE")
        seen.add(ident)
        disposition = row["disposition"]
        core.require(isinstance(disposition, str) and disposition in DISPOSITIONS, "SELF_USE_DISPOSITION")
        core.bounded_text(row["reason"])
        core.bounded_text(row["next_step"])
        if disposition == "USED":
            core.require(row["fallback"] is None, "SELF_USE_FALLBACK")
        else:
            core.bounded_text(row["fallback"])
        state = criteria[ident]["state"]
        output.append({"id": ident, "disposition": disposition, "evidence_state": state,
                       "use_evidence": ("PASS_RECORDED" if disposition == "USED" and state == "PASS_RECORDED"
                                        else "NOT_VERIFIED")})
    core.require(seen == set(criteria), "SELF_USE_COVERAGE")
    return {"status": "DECLARATIONS_REVIEWED", "snapshot_id": result["snapshot_id"],
            "register_sha256": result["register_sha256"],
            "criteria": sorted(output, key=lambda x: x["id"]),
            "scope_completeness": "NOT_VERIFIED", "native_activation": "NOT_VERIFIED",
            "enforcement": "NOT_VERIFIED", "source_authenticity": "NOT_VERIFIED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    args = parser.parse_args()
    try:
        with args.input.open("rb") as stream:
            raw = stream.read(core.MAX_BYTES + 1)
        core.require(len(raw) <= core.MAX_BYTES, "SELF_USE_SIZE")
        result = review(json.loads(raw, object_pairs_hook=core.unique_pairs))
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        print(str(exc) if isinstance(exc, core.EvidenceError) else "SELF_USE_INPUT_INVALID", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
