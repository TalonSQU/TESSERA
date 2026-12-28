#!/usr/bin/env python3
"""Review a supplied Release Core report for a read-only preparation plan."""
import argparse
import hashlib
import json
import re
import sys

LIMIT = 262144
SHA = re.compile(r"[0-9a-f]{40}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]?)\.(?:0|[1-9][0-9]*)\Z")
REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*\Z")


def valid(value, pattern, limit):
    return type(value) is str and len(value) <= limit and pattern.fullmatch(value) is not None


def evaluate(data, *, handoff=None):
    problems = []

    def require(condition, code):
        if not condition and code not in problems:
            problems.append(code)

    if type(data) is not dict or set(data) != {"schema_version", "expected", "intent", "report", "milestone"}:
        return result(["INPUT_SCHEMA"])
    expected, intent, report, milestone = (data[k] for k in ("expected", "intent", "report", "milestone"))
    if any(type(x) is not dict for x in (expected, intent, report, milestone)):
        return result(["INPUT_SCHEMA"])
    require(type(data["schema_version"]) is int and data["schema_version"] == 1, "INPUT_SCHEMA")
    require(set(expected) == {"repository", "version", "commit", "tag_object", "ci_run_id"},
            "EXPECTATION_SCHEMA")
    repo, version = expected.get("repository"), expected.get("version")
    commit, tag, run = (expected.get(k) for k in ("commit", "tag_object", "ci_run_id"))
    require(valid(repo, REPO, 201) and ".." not in repo and valid(version, VERSION, 64)
            and valid(commit, SHA, 40) and valid(tag, SHA, 40) and tag != commit
            and commit != "0" * 40 and tag != "0" * 40 and type(run) is int and run > 0,
            "EXPECTATION_INVALID")
    milestone_tag = None
    if valid(version, VERSION, 64):
        major, minor, patch = map(int, version.split("."))
        if minor <= 99:
            if patch >= 99:
                milestone_tag = f"v{major}.{minor}.99"
            elif patch == 0 and minor > 0:
                milestone_tag = f"v{major}.{minor - 1}.99"
            elif patch == 0 and major > 0:
                milestone_tag = f"v{major - 1}.99.99"
    manual = intent.get("mode") == "manual-existing-tag"
    require(manual or milestone_tag is not None, "RELEASE_BEFORE_99")
    require(manual and milestone == {} or set(milestone) == {"tag", "commit", "tag_object", "local_status", "remote_status",
                               "ancestor_of_target"}
            and milestone.get("tag") == milestone_tag
            and valid(milestone.get("commit"), SHA, 40)
            and valid(milestone.get("tag_object"), SHA, 40)
            and milestone.get("commit") not in ("0" * 40, milestone.get("tag_object"))
            and milestone.get("tag_object") != "0" * 40
            and milestone.get("local_status") == "PASS" and milestone.get("remote_status") == "PASS"
            and milestone.get("ancestor_of_target") is True, "MILESTONE_EVIDENCE")
    if not manual and milestone_tag == "v" + str(version):
        require(milestone.get("commit") == commit and milestone.get("tag_object") == tag,
                "MILESTONE_TARGET")
    mode = intent.get("mode")
    keys = {"schema_version", "mode", "version", "prepare"}
    if mode in ("existing-tag", "manual-existing-tag"):
        keys |= {"commit", "tag_object", "ci_run_id"}
    require(set(intent) == keys and type(intent.get("schema_version")) is int
            and intent.get("schema_version") == (3 if manual else 2) and intent.get("prepare") is True
            and mode in ("current", "existing-tag", "manual-existing-tag") and intent.get("version") == version,
            "INTENT_INVALID")
    if mode in ("existing-tag", "manual-existing-tag"):
        require(intent.get("commit") == commit and intent.get("tag_object") == tag
                and type(intent.get("ci_run_id")) is int and intent.get("ci_run_id") == run,
                "INTENT_BINDING")
    require(type(report.get("schema_version")) is int and report.get("schema_version") == 1
            and report.get("requested_version") == version and report.get("requested_tag") == "v" + str(version)
            and report.get("target_commit_sha") == commit, "REPORT_TARGET")
    historical = report.get("is_historical_commit")
    require(type(historical) is bool and (mode != "current" or historical is False), "REPORT_HISTORY")
    require(report.get("local_tag_status") == "PASS" and report.get("remote_tag_status") == "PASS"
            and report.get("local_tag_object_sha") == tag and report.get("remote_tag_object_sha") == tag
            and report.get("local_tag_target_commit_sha") == commit, "TAG_EVIDENCE")
    require(report.get("ci_status") == "PASS" and type(report.get("ci_run_id")) is int
            and report.get("ci_run_id") == run and report.get("ci_repository") == repo
            and report.get("ci_observed_commit_sha") == commit, "CI_EVIDENCE")
    preflight = "NOT_CHECKED_HISTORICAL" if historical is True else "PASS"
    require(report.get("preflight_status") == preflight and report.get("problems") == []
            and report.get("stage") == "CI_AND_REMOTE_TAG_VERIFIED"
            and report.get("evidence_status") == "PASS", "REPORT_INCOMPLETE")
    if handoff is not None:
        require(type(handoff) is dict and set(handoff) == {"receipt", "expected_receipt"},
                "HANDOFF_SCHEMA")
        receipt = handoff.get("receipt") if type(handoff) is dict else None
        expected_receipt = handoff.get("expected_receipt") if type(handoff) is dict else None
        fields = {"schema_version", "repository", "version", "tag", "commit", "tag_object",
                  "controller", "ci", "control_ci", "preparation_run", "signing_run",
                  "artifact_id", "outer_sha256", "outer_bytes", "sha256", "bytes", "notes_sha256"}
        require(type(receipt) is dict and set(receipt) == fields, "HANDOFF_RECEIPT_SCHEMA")
        if type(receipt) is dict and set(receipt) == fields:
            require(type(receipt["schema_version"]) is int and receipt["schema_version"] == 1
                    and valid(receipt["controller"], SHA, 40) and receipt["controller"] != "0" * 40
                    and all(type(receipt[k]) is int and receipt[k] > 0 for k in
                            ("ci", "control_ci", "preparation_run", "signing_run", "artifact_id"))
                    and all(type(receipt[k]) is int and 0 < receipt[k] <= 64 * 1024 * 1024
                            for k in ("bytes", "outer_bytes"))
                    and all(valid(receipt[k], SHA256, 64) for k in
                            ("sha256", "outer_sha256", "notes_sha256")), "HANDOFF_RECEIPT_INVALID")
            require(receipt["repository"] == repo and receipt["version"] == version
                    and receipt["tag"] == "v" + str(version) and receipt["commit"] == commit
                    and receipt["tag_object"] == tag and type(receipt["ci"]) is int
                    and receipt["ci"] == run, "HANDOFF_TARGET_MISMATCH")
            require(type(expected_receipt) is dict and set(expected_receipt) == fields
                    and all(type(expected_receipt[k]) is type(receipt[k])
                            and expected_receipt[k] == receipt[k] for k in fields),
                    "HANDOFF_OBSERVATION_MISMATCH")
    output = result(problems)
    if handoff is not None and not problems:
        output["status"] = "OWNER_HANDOFF_RECORDED"
    return {**output, "manual_request_recorded": manual and not problems}


def result(problems):
    return {"status": "BLOCKED" if problems else "PREPARE_PLAN_RECORDED",
            "problems": problems, "publication_authorized": False,
            "source_authenticity": "NOT_VERIFIED", "execution": "NOT_RUN"}


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate key")
        obj[key] = value
    return obj


def invalid_constant(_):
    raise ValueError("invalid number")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-handoff", action="store_true", help="compare supplied preparation receipts")
    args = parser.parse_args()
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError("input limit")
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid_constant)
        if args.review_handoff:
            if type(data) is not dict or set(data) != {"plan", "receipt", "expected_receipt"}:
                raise ValueError("handoff schema")
            output = evaluate(data["plan"], handoff={k: data[k] for k in ("receipt", "expected_receipt")})
        else:
            output = evaluate(data)
        output["input_sha256"] = hashlib.sha256(raw).hexdigest()
    except (ValueError, UnicodeError, TypeError, RecursionError):
        output = result(["INPUT_INVALID"])
    print(json.dumps(output, sort_keys=True))
    return 2 if output["status"] == "BLOCKED" else 0


if __name__ == "__main__":
    sys.exit(main())
