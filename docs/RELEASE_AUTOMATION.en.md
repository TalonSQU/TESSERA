# Semi-automatic TESSERA release

[Русский — оригинал](RELEASE_AUTOMATION.md) | **English — translation**

Owner decision 2026-12-09: automate preparation; owner performs publication. [Unified standard](RELEASE_AUTOMATION_STANDARD.en.md), #146. No GitHub App, new PAT or additional secrets. PR #150 closed unmerged. Public v0.1.1 remains intact; 0.1.3 is infrastructure work, not permission to publish a new release.

## Preparation

Ordinary requests require the verified `X.Y.99` tag under the [standard](RELEASE_AUTOMATION_STANDARD.en.md). For an explicit early manual owner request, use schema 3 with mode=manual-existing-tag, prepare=true and exact version, commit, tag_object and ci_run_id. Record the request in a protected PR. Schema 3 permits preparation only. The owner publishes with `--publish --confirm-tag <exact-tag>`. CI, signature and immutability checks remain required. Ordinary microversions do not change intent.

Only on explicit instruction change `.github/release-intent.json` in a protected PR. New requests use schema 2: mode current, version, prepare=true, schema_version=2; existing-tag additionally requires commit, tag_object, ci_run_id. Historical schema 1 intent is left unchanged but the new controller rejects it. New intent has no publication authorization field. Ordinary microversions do not change intent. Gate checks exact main CI, tag and source SHA. Sign uses actions:write to dispatch the exact tag signer. Prepare uses contents:read/actions:read/attestations:read, verifies independent LF Git archive rebuild, exact Actions Artifact outer ZIP ID/size/SHA-256 and inner catalog bytes, attestation and RU/EN notes. No draft, Release or deployment is created. Success prints RELEASE_PREPARED: JSON receipt (schema_version, repository, version, tag, controller, control_ci, commit, tag_object, ci, preparation_run, signing_run, artifact_id, outer_bytes/outer_sha256, bytes/sha256, notes_sha256). Save only the JSON object from the exact CI log outside the checkout. Not a secret, but AI independently checks it against GitHub. Existing immutable Release is verified only; mutable/draft/prerelease or unavailable API blocks.

## Owner action

AI prepares exact receipt, verifies CI and artifact, provides one command for the specific approved release. Owner uses trusted PowerShell, existing gh auth, Python 3.13+, trusted absolute gh and Git executables outside the project and synchronized clean main. Never share credentials, disable TLS or change network settings; if proxy is necessary use the existing approved process route. Disposable fixture acceptance and the next live release remain pending. Do not republish v0.1.1.

The `tools/release_automation.py owner` operator is read-only by default; --repo, --cli, --git-executable, --receipt. Unexpected inherited Git context blocks without reading values or changing the environment. Only with explicit owner approval add --publish --confirm-tag <exact tag>. Template from synchronized project root, not a publication instruction:

```powershell
python -I -B .\tools\release_automation.py owner --repo (Get-Location).Path --cli (Get-Command gh -CommandType Application).Source --git-executable (Get-Command git -CommandType Application).Source --receipt (Join-Path $env:TEMP 'approved-release-receipt.json') --publish --confirm-tag '<approved-tag>'
```

Controller checks authenticated owner ID via gh api user, exact clean main and origin, intent, CI and tag. Does not extract gh credentials or use CI/agent tokens. GET immutable settings via existing gh before draft and immediately before publish; refusal BLOCKED. Compare receipt against independent rebuild and downloaded artifact; create draft with --verify-tag, independently download and verify draft, check notes and ID, publish only verified draft ID. Repeat against existing immutable Release is read-only; existing draft blocks, no automatic write retry or deletion. After publication verify exact bytes, gh release verify/verify-asset, workflow attestation and immutable=true metadata; AI independently confirms public API. RELEASE_VERIFIED only on success. Historical manual contract: [Immutable Release](IMMUTABLE_RELEASE.en.md).

## Verified history

First public [immutable Release v0.1.1](https://github.com/TalonSQU/TESSERA/releases/tag/v0.1.1): release 475481924, asset 856208377, 774703 bytes, SHA-256 `a9cd3f67e01ea0535d59d027d8a0f140182094d7a06ac72f70a19a210cffa3f5`. Commit 99128263d2b3d1202be6be5b4a93c49d02ea23ca, CI 48300819216 PASS, signing 48303261794 PASS. Controller 48300819209: gate/sign PASS, publish FAIL IMMUTABILITY_SETTINGS_UNVERIFIED. Owner completed publication with existing gh authorization, no new PAT. Deployment 8409535123: operator success 24376596897; original Actions failure preserved. [Evidence #148](https://github.com/TalonSQU/TESSERA/issues/148). v0.1.0 remains historical unpublished candidate; never move it. New standard does not rewrite historical workflows or tags.

## Versioned CI verification (#165)

The controller reads VERSION from the exact target commit through the existing trusted Git path. Profile current (0.0.76–0.1.19) retains the previous full six-job set and verifies identities through Release Core; sharded (from 0.1.20) uses shared review_current_ci and run/jobs/run. Other historical profiles remain unsupported by the publication controller; the general Release Core report retains historical profiles. Missing shards or changed observations block preparation rather than downgrading the profile. No intent, publication, tag, ruleset or authority changes. See [RELEASE_CI](RELEASE_CI.en.md).

### Milestone rule self-check

For TESSERA catalog version 0.2.29 at `11a98f6ce9b332a50ea6d965d9c62409b9266d90`, required_milestone returned None. Ordinary public release preparation is blocked. Historical `v0.1.99` points to `1c93b29234dafb6a69a16b52d2f85e7aea411fea` and is an ancestor of that revision. This checks the rule against the project version. No manual release or publication was performed.
On 2026-12-28 a read-only controller check using the GitHub API through the network helper confirmed the annotation, local tag, VERSION and ancestry for that SHA. Publication was not started.

Before preparing a new current release, CI runs `python -B tools/check_release_notes.py`. Both notes must be in the Git tree, with matching version headings and valid relative links. Documents added after tagging do not change the tagged content.
