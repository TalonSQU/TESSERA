# Evidence-linked acceptance and QA

[Русский — оригинал](ACCEPTANCE_AND_QA.md) | **English — translation**

Prefer the project's existing log and actual tests. Optional local CLI from the skill directory:

```console
python -B scripts/flow_parity.py init --out flow.json --name "Example"
python -B scripts/flow_parity.py validate flow.json --json
python -B scripts/flow_parity.py cases flow.json
python -B scripts/flow_parity.py report flow.json --json
python -B scripts/flow_parity.py gate flow.json --json
```

`init` creates only a new intentionally incomplete file in an existing controlled directory. The CLI has no network or application execution. `validate` checks structure and reciprocal links, `cases` emits ideas, `report` summarizes records, `gate` checks recorded must-haves, tests and manual attestations. Gate exit 0 does not authorize release; `release_authorized=false`, `execution=NOT_RUN`, `evidence_authenticity=NOT_VERIFIED` always. Use Project Audit Evidence Core to bind separate criteria to an exact snapshot if a proof register is needed; do not replace it with this JSON.

Schema_version 1: project, reference {label,basis}, sources, features, flows, tests, evidence, review. IDs SRC-/FEAT-/FLOW-/TEST-/EV- with 3–5 digits. Source: kind owned/authorized/public, locator, observed_on; authorized requires permission_note. Feature: title, priority must/should/could, status planned/partial/verified/blocked/out_of_scope, source_ids, evidence_ids; out_of_scope requires notes and is forbidden for must. Flow: title, steps, expected, feature_ids, test_ids. Test: flow_id, status not_run/passed/failed/blocked, evidence_ids. Evidence: kind test/manual/artifact, locator, summary. Review: approved_for_release boolean, security_review/license_review not_run/passed/failed. Verified and passed require links; a test and flow must reference each other. Every must must be verified, mapped to a flow and share an evidence ID with a passed test of that flow. This validates declared links, not file contents or individual claims.

Limit 1 MiB, depth 64, up to 1000 records per group and links per list. Duplicate keys, invalid references, dates and inconsistent links are refused. Exit 2 invalid input, 3 valid manifest with blocked recorded gate; report can return 0 when BLOCKED. Keep private manifest and output only within authorized scope. Creation does not overwrite and checks known symlink/reparse ancestors, but is not a sandbox, atomic transaction or defense against hostile races.

QA of local implementation: positive/negative outcomes, empty/invalid/long/Unicode inputs, repeated actions, connection loss, restricted access, restart persistence, supported OS and viewport, accessible roles. N/A requires a reason. S1 data loss/security, S2 core flow without workaround, S3 workaround exists, S4 cosmetic. Do not invent defects. Publication requires independent verification and authority.
