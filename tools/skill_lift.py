#!/usr/bin/env python3
"""Read-only paired outcome arithmetic; does not execute or authenticate trials."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from math import comb
from pathlib import Path
import sys

from skill_quality_card import canonical, evidence, read_json

ARMS = ("without", "with")
OUTCOMES = ("PASS", "FAIL", "BLOCKED", "TIMEOUT", "NOT_RUN")
ACTIVATION = ("OBSERVED", "NOT_OBSERVED", "NOT_VERIFIED")
MAX_PAIRS = 500


class LiftError(ValueError):
    pass


def require(ok, code):
    if not ok:
        raise LiftError(code)


def digest(value):
    require(isinstance(value, str) and evidence.SHA.fullmatch(value),
            "LIFT_DIGEST")
    return value


def schema(data, keys):
    evidence.fields(data, keys)
    require(type(data["schema_version"]) is int and data["schema_version"] == 1,
            "LIFT_SCHEMA_VERSION")


def plan_identity(plan):
    schema(plan, ("schema_version", "subject_sha256", "context_sha256", "cohort", "pairs"))
    digest(plan["subject_sha256"])
    digest(plan["context_sha256"])
    require(plan["cohort"] in ("pilot", "holdout"), "LIFT_COHORT")
    rows = plan["pairs"]
    require(isinstance(rows, list) and 0 < len(rows) <= MAX_PAIRS, "LIFT_PAIR_COUNT")
    pairs = {}
    for row in rows:
        evidence.fields(row, ("id", "fixture_sha256", "rubric_sha256", "first_arm"))
        name = evidence.ident(row["id"])
        require(name not in pairs and row["first_arm"] in ARMS, "LIFT_PAIR")
        digest(row["fixture_sha256"])
        digest(row["rubric_sha256"])
        pairs[name] = row
    return hashlib.sha256(canonical(plan)).hexdigest(), pairs


def paired_exact_test(with_only, without_only):
    """Two-sided conditional binomial test on discordant pairs."""
    discordant = with_only + without_only
    tail = sum(comb(discordant, i) for i in range(min(with_only, without_only) + 1))
    p = min(Fraction(1), Fraction(2 * tail, 2 ** discordant))
    return {"method": "EXACT_MCNEMAR_TWO_SIDED", "discordant_pairs": discordant,
            "p_value": {"numerator": p.numerator, "denominator": p.denominator}}


def summarize(plan, results):
    plan_sha, pairs = plan_identity(plan)
    schema(results, ("schema_version", "plan_sha256", "trials"))
    require(results["plan_sha256"] == plan_sha, "LIFT_PLAN_MISMATCH")
    rows = results["trials"]
    require(isinstance(rows, list) and len(rows) <= len(pairs) * 2, "LIFT_TRIAL_COUNT")
    trials, sessions = {}, set()
    for row in rows:
        evidence.fields(row, ("pair_id", "arm", "fixture_sha256", "rubric_sha256",
                              "context_sha256", "session_id", "result", "activation",
                              "evidence_ref"))
        name = evidence.ident(row["pair_id"])
        arm = row["arm"]
        require(name in pairs and arm in ARMS, "LIFT_TRIAL")
        key = (name, arm)
        require(key not in trials, "LIFT_DUPLICATE_TRIAL")
        session = evidence.ident(row["session_id"])
        require(session not in sessions, "LIFT_SESSION_REUSE")
        sessions.add(session)
        expected = pairs[name]
        require(row["fixture_sha256"] == expected["fixture_sha256"]
                and row["rubric_sha256"] == expected["rubric_sha256"]
                and row["context_sha256"] == plan["context_sha256"], "LIFT_CONTEXT_MISMATCH")
        require(row["result"] in OUTCOMES and row["activation"] in ACTIVATION,
                "LIFT_OUTCOME")
        evidence.bounded_text(row["evidence_ref"])
        trials[key] = row

    counts = {arm: {k: 0 for k in (*OUTCOMES, "MISSING")} for arm in ARMS}
    activations = {arm: {k: 0 for k in (*ACTIVATION, "MISSING")} for arm in ARMS}
    paired = Counter({k: 0 for k in ("both_pass", "with_only", "without_only", "both_fail")})
    incomplete = []
    contaminated = []
    unverified_control = []
    for name in sorted(pairs):
        observations = [trials.get((name, arm)) for arm in ARMS]
        for arm, row in zip(ARMS, observations):
            counts[arm][row["result"] if row else "MISSING"] += 1
            activations[arm][row["activation"] if row else "MISSING"] += 1
        control, intervention = observations
        if control and control["activation"] == "OBSERVED":
            contaminated.append(name)
        elif control and control["activation"] == "NOT_VERIFIED":
            unverified_control.append(name)
        if not all(row and row["result"] in ("PASS", "FAIL") for row in observations):
            incomplete.append(name)
            continue
        a, b = control["result"] == "PASS", intervention["result"] == "PASS"
        paired["both_pass" if a and b else "with_only" if b else "without_only" if a
               else "both_fail"] += 1

    n = len(pairs)
    # The complete predeclared denominator is required; no silent exclusion of
    # failed infrastructure, missing pairs, blocked trials or contaminated control.
    delta = counts["with"]["PASS"] - counts["without"]["PASS"]
    eligible = not incomplete and not contaminated and not unverified_control
    return {
        "schema_version": 1,
        "status": "PAIRED_RESULTS_RECORDED" if eligible else "INCOMPLETE_OR_UNVERIFIED_CONTROL",
        "plan_sha256": plan_sha,
        "results_sha256": hashlib.sha256(canonical(results)).hexdigest(),
        "cohort": plan["cohort"],
        "pairs_planned": n,
        "pairs_complete": n - len(incomplete),
        "incomplete_pairs": incomplete,
        "contaminated_control_pairs": contaminated,
        "unverified_control_pairs": unverified_control,
        "outcomes": counts,
        "activation": activations,
        "paired_outcomes": dict(paired),
        "lift_pp": {"numerator": 100 * delta, "denominator": n} if eligible else None,
        "paired_exact_test": paired_exact_test(paired["with_only"], paired["without_only"])
        if eligible else None,
        "source_authenticity": "NOT_VERIFIED",
        "context_equivalence": "NOT_VERIFIED",
        "actual_execution": "NOT_VERIFIED",
        "statistical_significance": "NOT_VERIFIED",
        "quality_claim": "NOT_VERIFIED",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", required=True, type=Path)
    parser.add_argument("--results", type=Path,
                        help="Omit to describe and hash the predeclared plan")
    args = parser.parse_args()
    try:
        plan = read_json(args.plan, evidence.MAX_BYTES)
        if args.results is None:
            plan_sha, pairs = plan_identity(plan)
            report = {"schema_version": 1, "status": "PLAN_DESCRIBED",
                      "plan_sha256": plan_sha, "pairs_planned": len(pairs),
                      "cohort": plan["cohort"], "actual_execution": "NOT_VERIFIED"}
        else:
            report = summarize(plan, read_json(args.results, evidence.MAX_BYTES))
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        known = (LiftError, evidence.EvidenceError)
        print(str(exc) if isinstance(exc, known) else "LIFT_INPUT_INVALID", file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
