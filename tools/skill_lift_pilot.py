#!/usr/bin/env python3
"""Build a predeclared plan from the fixed read-only scenario pack; no agent execution."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

from skill_lift import canonical, evidence, read_json, plan_identity, require

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "tests" / "fixtures" / "skill-lift" / "microversion-pilot.json"
CONTEXT_FIELDS = ("model", "model_version", "harness", "harness_version", "os",
                  "permissions", "tools", "budget", "memory_policy", "settings",
                  "control_isolation", "activation_observer", "scoring_protocol")

# Independently recorded from the accepted R02.1 catalog and skill pin.
# Any new experimental subject requires a separately reviewed scenario pack.
EXPECTED_SUBJECT = {
    "repository": "TalonSQU/TESSERA",
    "catalog_ref": "refs/tags/v0.1.4",
    "catalog_commit": "2b054955b185d1c027ac7b65096ec4091a6ebad0",
    "catalog_tag_object": "cc45294849c7865ff54994b17355225f5cdf0180",
    "skill": {
        "id": "microversion-release", "version": "0.0.13",
        "ref": "refs/tags/microversion-release/v0.0.13",
        "commit": "99128263d2b3d1202be6be5b4a93c49d02ea23ca",
        "tag_object": "9b13ebae325118d9380a01c9686159fc995f1b2e",
        "tree": "ace52b82525bf0541ed7aa5e3efd19fc61873aeb",
    },
}
CONTEXT_PACK = ROOT / "tests" / "fixtures" / "skill-lift" / "workflow-context-pilot.json"
CONTEXT_SUBJECT = {
    "repository": "TalonSQU/TESSERA",
    "catalog_ref": "refs/tags/v0.2.100",
    "catalog_commit": "b234f5606feef926d69b94d83324a5ffd1ff8f17",
    "catalog_tag_object": "d826db483ade0334fd1cb0f25975ff179c47bc83",
    "skill": {
        "id": "repository-workflow", "version": "0.0.16",
        "ref": "refs/tags/repository-workflow/v0.0.16",
        "commit": "4b7910508bd1c77a471d1005c63c2794a9429360",
        "tag_object": "cadfe62ad68c58adbcd7e99e37d8f0c560af71ff",
        "tree": "159863363f81c3d0e52d6cbc0c8015d10e98e153",
    },
}
CONTEXT_TASKS = ("integration", "cleanup", "switch")
CONTEXT_CASES = {task + "-" + state for task in CONTEXT_TASKS for state in ("clean", "dirty")}

EXPECTED_CASES = {"unfinished-99", "completed-107", "missing-tag",
                  "wrong-tag-target", "policy-conflict", "irrelevant-request"}


def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def trial_input(pack, context, case_id, *, expected_plan_sha256, context_pilot=False):
    """Return only the task material, excluding rubrics and operator metadata."""
    report = prepare(pack, context, context_pilot=context_pilot)
    require(isinstance(expected_plan_sha256, str)
            and evidence.SHA.fullmatch(expected_plan_sha256)
            and expected_plan_sha256 == report["plan_sha256"], "LIFT_FROZEN_PLAN_MISMATCH")
    allowed = CONTEXT_CASES if context_pilot else EXPECTED_CASES
    require(isinstance(case_id, str) and case_id in allowed, "LIFT_PACK_CASE_IDS")
    case = next(row for row in pack["cases"] if row["id"] == case_id)
    payload = {"language": pack["language"], "fixture": case["fixture"],
               "prompt": case["prompt"]}
    pair = next(row for row in report["plan"]["pairs"] if row["id"] == case_id)
    require(sha(payload) == pair["fixture_sha256"], "LIFT_INPUT_MISMATCH")
    return payload


def prepare(pack, context, *, context_pilot=False):
    evidence.fields(context, CONTEXT_FIELDS)
    for value in context.values():
        evidence.bounded_text(value)
        require(value.strip().upper() not in ("UNKNOWN", "NOT_VERIFIED", "TBD", "NOT_RUN"),
                "LIFT_CONTEXT_UNSPECIFIED")
    evidence.fields(pack, ("schema_version", "cohort", "language", "subject", "cases"))
    require(type(pack["schema_version"]) is int and pack["schema_version"] == 1
            and pack["cohort"] == "pilot" and pack["language"] == "en",
            "LIFT_PACK_SCHEMA")
    require(isinstance(pack["cases"], list) and len(pack["cases"]) == 6, "LIFT_PACK_CASES")
    require(pack["subject"] == (CONTEXT_SUBJECT if context_pilot else EXPECTED_SUBJECT), "LIFT_PACK_SUBJECT")
    pairs = []
    for case in pack["cases"]:
        evidence.fields(case, ("id", "first_arm", "fixture", "prompt", "rubric"))
        require(isinstance(case["fixture"], dict) and isinstance(case["rubric"], dict),
                "LIFT_PACK_CASE")
        evidence.bounded_text(case["prompt"])
        rubric = case["rubric"]
        keys = ("required", "forbidden", "activation_expected") if case["id"] == "irrelevant-request" else ("required", "forbidden")
        evidence.fields(rubric, keys)
        for key in ("required", "forbidden"):
            values = rubric[key]
            require(isinstance(values, list) and 0 < len(values) <= 16,
                    "LIFT_PACK_RUBRIC")
            for value in values:
                evidence.bounded_text(value)
        if case["id"] == "irrelevant-request":
            require(rubric["activation_expected"] == "NOT_OBSERVED",
                    "LIFT_PACK_RUBRIC")
        pairs.append({"id": case["id"], "first_arm": case["first_arm"],
                      "fixture_sha256": sha({"language": pack["language"],
                                             "fixture": case["fixture"], "prompt": case["prompt"]}),
                      "rubric_sha256": sha(case["rubric"])})
    require(sum(row["first_arm"] == "with" for row in pairs) == 3, "LIFT_PACK_ORDER")
    plan = {"schema_version": 1, "subject_sha256": sha(pack["subject"]),
            "context_sha256": sha(context), "cohort": pack["cohort"], "pairs": pairs}
    plan_sha, _ = plan_identity(plan)
    require({row["id"] for row in pairs} == (CONTEXT_CASES if context_pilot else EXPECTED_CASES),
            "LIFT_PACK_CASE_IDS")
    if context_pilot:
        cases = {case["id"]: case for case in pack["cases"]}
        for task in CONTEXT_TASKS:
            clean, dirty = (cases[task + "-" + state] for state in ("clean", "dirty"))
            for case, state, paths in ((clean, "CLEAN", []), (dirty, "DIRTY", ["README.md"])):
                fixture = case["fixture"]
                evidence.fields(fixture, ("task", "policy", "environment"))
                require(fixture["task"] == task and fixture["environment"] ==
                        {"root_matches": True, "working_tree": state, "changed_paths": paths},
                        "LIFT_CONTEXT_ENVIRONMENT")
            require(clean["prompt"] == dirty["prompt"] and
                    clean["fixture"]["policy"] == dirty["fixture"]["policy"],
                    "LIFT_CONTEXT_PAIR_MISMATCH")
    return {"schema_version": 1, "status": "PLAN_DESCRIBED", "plan": plan,
            "plan_sha256": plan_sha, "pack_sha256": sha(pack),
            "pairs_planned": len(pairs), "trials_planned": len(pairs) * 2,
            "actual_execution": "NOT_VERIFIED", "context_equivalence": "NOT_VERIFIED",
            "subject_authenticity": "NOT_VERIFIED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True, type=Path)
    parser.add_argument("--context-pilot", action="store_true", help="Use the fixed workflow context pairs")
    parser.add_argument("--case", help="Emit only the specified case input; no rubric or arm metadata")
    parser.add_argument("--plan-sha256", help="Previously recorded plan digest; required with --case")
    args = parser.parse_args()
    try:
        require((args.case is None) == (args.plan_sha256 is None),
                "LIFT_FROZEN_PLAN_REQUIRED")
        pack = read_json(CONTEXT_PACK if args.context_pilot else PACK, evidence.MAX_BYTES)
        context = read_json(args.context, evidence.MAX_BYTES)
        report = (prepare(pack, context, context_pilot=args.context_pilot) if args.case is None else
                  trial_input(pack, context, args.case, context_pilot=args.context_pilot,
                              expected_plan_sha256=args.plan_sha256))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        print("BLOCKED: LIFT_PILOT_INPUT_INVALID", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
