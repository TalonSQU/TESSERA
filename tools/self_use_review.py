"""Review declared self-use dispositions using the existing Evidence Core."""
import argparse
import base64
import binascii
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/project-audit/scripts"))
import evidence_core as core

DISPOSITIONS = {"USED", "NOT_APPLICABLE", "UNAVAILABLE", "UNSAFE"}
MAX_BUNDLE_BYTES = 12 * 1024 * 1024
MAX_ARTIFACT_BYTES = 1024 * 1024
MAX_CONTENT_BYTES = 8 * MAX_ARTIFACT_BYTES


def input_digest(data):
    raw = json.dumps(data, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")
    return hashlib.sha256(raw).hexdigest()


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
            "review_input_sha256": input_digest(data),
            "register_sha256": result["register_sha256"],
            "criteria": sorted(output, key=lambda x: x["id"]),
            "scope_completeness": "NOT_VERIFIED", "native_activation": "NOT_VERIFIED",
            "enforcement": "NOT_VERIFIED", "source_authenticity": "NOT_VERIFIED"}


def verify_artifacts(data, bundle, expected_review_sha256):
    """Check supplied bytes against a separately pinned review input without executing them."""
    core.require(isinstance(expected_review_sha256, str) and core.SHA.fullmatch(expected_review_sha256),
                 "SELF_USE_REVIEW_PIN_INVALID")
    result = review(data)
    core.require(result["review_input_sha256"] == expected_review_sha256, "SELF_USE_REVIEW_PIN_MISMATCH")
    register = core.evaluate(data["register"])
    criteria = {row["id"]: row for row in register["criteria"]}
    records = {row["id"]: row for row in data["register"]["evidence"]}
    expected = set()
    for row in result["criteria"]:
        if row["disposition"] != "USED":
            continue
        criterion = criteria[row["id"]]
        core.require(criterion["state"] == "PASS_RECORDED" and criterion["pass"], "SELF_USE_EVIDENCE_INCOMPLETE")
        core.require(not any(criterion[key] for key in ("fail", "stale", "unbound", "scope_mismatch", "indirect", "not_run")),
                     "SELF_USE_EVIDENCE_INCOMPLETE")
        for ident in criterion["pass"]:
            source = records[ident]["source"]
            core.require(source.startswith("sha256:") and core.SHA.fullmatch(source[7:]), "SELF_USE_SOURCE_DIGEST_REQUIRED")
            expected.add(source[7:])
    core.require(expected, "SELF_USE_EVIDENCE_INCOMPLETE")
    core.fields(bundle, ("schema_version", "contents"))
    core.require(type(bundle["schema_version"]) is int and bundle["schema_version"] == 1, "SELF_USE_BUNDLE_VERSION")
    contents = bundle["contents"]
    core.require(isinstance(contents, list) and len(contents) <= core.MAX_ROWS, "SELF_USE_BUNDLE_LIMIT")
    seen, total = set(), 0
    for row in contents:
        core.fields(row, ("sha256", "base64"))
        digest, encoded = row["sha256"], row["base64"]
        core.require(isinstance(digest, str) and digest in expected and digest not in seen,
                     "SELF_USE_ARTIFACT_UNEXPECTED")
        core.require(isinstance(encoded, str) and len(encoded) <= 4 * ((MAX_ARTIFACT_BYTES + 2) // 3),
                     "SELF_USE_BUNDLE_LIMIT")
        try:
            raw = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error):
            raise core.EvidenceError("SELF_USE_ARTIFACT_ENCODING") from None
        total += len(raw)
        core.require(len(raw) <= MAX_ARTIFACT_BYTES and total <= MAX_CONTENT_BYTES, "SELF_USE_BUNDLE_LIMIT")
        core.require(base64.b64encode(raw).decode("ascii") == encoded
                     and hashlib.sha256(raw).hexdigest() == digest, "SELF_USE_ARTIFACT_MISMATCH")
        seen.add(digest)
    core.require(seen == expected, "SELF_USE_ARTIFACT_MISSING")
    return {**result, "artifact_integrity": "BYTES_MATCH", "matched_artifacts": len(seen),
            "matched_bytes": total, "review_pin": "MATCH"}


def verify_scope(data, scope, expected_scope_sha256):
    """Measure recorded use against an explicitly supplied, separately pinned scope."""
    core.require(isinstance(expected_scope_sha256, str) and core.SHA.fullmatch(expected_scope_sha256),
                 "SELF_USE_SCOPE_PIN_INVALID")
    core.fields(scope, ("schema_version", "snapshot", "criteria"))
    core.require(type(scope["schema_version"]) is int and scope["schema_version"] == 1, "SELF_USE_SCOPE_VERSION")
    core.require(input_digest(scope) == expected_scope_sha256, "SELF_USE_SCOPE_PIN_MISMATCH")
    core.fields(scope["snapshot"], ("id", "fingerprint"))
    result = review(data)
    snapshot = data["register"]["snapshot"]
    core.require(scope["snapshot"] == {k: snapshot[k] for k in ("id", "fingerprint")}
                 and snapshot["fingerprint"] is not None, "SELF_USE_SCOPE_SNAPSHOT")
    declared = {row["id"]: row for row in result["criteria"]}
    rows = scope["criteria"]
    core.require(isinstance(rows, list) and 0 < len(rows) <= core.MAX_ROWS, "SELF_USE_SCOPE_LIMIT")
    seen, applicable, recorded = set(), 0, 0
    for row in rows:
        core.fields(row, ("id", "applicability"))
        ident = core.ident(row["id"])
        core.require(ident in declared and ident not in seen, "SELF_USE_SCOPE_COVERAGE")
        seen.add(ident)
        applicability = row["applicability"]
        core.require(applicability in ("APPLICABLE", "NOT_APPLICABLE"), "SELF_USE_SCOPE_APPLICABILITY")
        is_applicable = applicability == "APPLICABLE"
        core.require(is_applicable == (declared[ident]["disposition"] != "NOT_APPLICABLE"),
                     "SELF_USE_SCOPE_DISPOSITION")
        if is_applicable:
            applicable += 1
            recorded += declared[ident]["use_evidence"] == "PASS_RECORDED"
    core.require(seen == set(declared), "SELF_USE_SCOPE_COVERAGE")
    return {"scope_pin": "MATCH", "scope_authenticity": "NOT_VERIFIED",
            "scope_completeness": "NOT_VERIFIED", "recorded_coverage": {
                "recorded": recorded, "applicable": applicable,
                "ratio": recorded / applicable if applicable else None}}


def read_json(path, limit):
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    core.require(len(raw) <= limit, "SELF_USE_SIZE")
    return json.loads(raw, object_pairs_hook=core.unique_pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--artifact-bundle", type=Path)
    parser.add_argument("--expected-review-sha256")
    parser.add_argument("--scope-contract", type=Path)
    parser.add_argument("--expected-scope-sha256")
    args = parser.parse_args()
    if bool(args.artifact_bundle) != bool(args.expected_review_sha256):
        parser.error("--artifact-bundle and --expected-review-sha256 must be supplied together")
    if bool(args.scope_contract) != bool(args.expected_scope_sha256):
        parser.error("--scope-contract and --expected-scope-sha256 must be supplied together")
    try:
        data = read_json(args.input, core.MAX_BYTES)
        result = (verify_artifacts(data, read_json(args.artifact_bundle, MAX_BUNDLE_BYTES), args.expected_review_sha256)
                  if args.artifact_bundle else review(data))
        if args.scope_contract:
            result.update(verify_scope(data, read_json(args.scope_contract, core.MAX_BYTES), args.expected_scope_sha256))
    except (OSError, ValueError, TypeError, RecursionError) as exc:
        print(str(exc) if isinstance(exc, core.EvidenceError) else "SELF_USE_INPUT_INVALID", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
