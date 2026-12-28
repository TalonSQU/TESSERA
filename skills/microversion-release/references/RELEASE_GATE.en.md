# Public release preparation plan

[Русский — оригинал](RELEASE_GATE.md) | [English](RELEASE_GATE.en.md)

For an ordinary release, wait for the annotated `X.Y.99` tag. The next `X.(Y+1).0` requires the preceding `X.Y.99`; the next `(X+1).0.0` requires `X.99.99`. PATCH versions 1–98 do not open an ordinary release. Microversion tags follow project rules independently of public publication.

Pass JSON to stdin of `python -B scripts/release_gate.py`. Input contains schema_version=1, expected, intent, report and milestone. In expected, provide repository, version, commit, tag_object and ci_run_id from an independent trusted source. Report is Release Core JSON with verified local and remote tags and completed CI for the exact SHA. Milestone contains tag, commit, tag_object, local_status=PASS, remote_status=PASS and ancestor_of_target=true. Confirm annotation, VERSION, remote identity and ancestry through Git. A declaration alone cannot establish them.

Ordinary intent uses schema_version=2, mode=current or existing-tag, version and prepare=true. Existing-tag also requires commit, tag_object and ci_run_id. An explicit manual owner request uses schema_version=3, mode=manual-existing-tag and the same exact existing-tag fields. In this mode milestone may be an empty object. Record the request in a protected PR. It permits preparation only. Publication requires a separate owner command for the exact tag.

Exit 0 means PREPARE_PLAN_RECORDED and exit 2 means BLOCKED. The script checks consistency of supplied records. It does not authenticate sources or authority and runs no commands. Repeat Git/CI and artifact checks with the existing Release Core before handing off to the owner. The script never authorizes publication.

## Owner handoff review

Run `python -B scripts/release_gate.py --review-handoff` to review the handoff. Supply JSON with exactly `plan`, `receipt`, and `expected_receipt`. `plan` contains the ordinary input above. `receipt` follows the RELEASE_PREPARED receipt schema. Obtain `expected_receipt` independently from trusted checks of the exact tag, CI, build, attestation, and artifact bytes. Do not copy the receipt into the expectation to pass the check.

The gate checks the receipt schema, its binding to the plan, and every field against the independent record. Exit 0 means OWNER_HANDOFF_RECORDED and exit 2 means BLOCKED. Matching records do not establish authenticity, freshness, authority, or actual bytes. Repeat the normal checks before handing off to the owner. Publication remains a separate owner command for the exact tag. The script executes no commands and does not publish.

The synthetic TESSERA scenario and negative cases are in `tests/test_release_gate.py`. They exercise logic on supplied data. Verify client activation and an actual release separately.
