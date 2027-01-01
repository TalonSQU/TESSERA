# T09.08 — trusted catalog build and GitHub attestation

Historical acceptance records below refer to their exact tags. Current publication procedure and later evidence are in [release automation](RELEASE_AUTOMATION.en.md).

## ZIP source bytes

The builder reads included files from Git blobs at the exact commit, so checkout line endings and filters do not change the ZIP. A clean working tree and the annotated tag check with `--require-tag` remain required. Local reproducibility does not establish signing or publication.

[Русский — оригинал](TRUSTED_BUILD.md) | **English — translation**

## What is actually distributed

TESSERA is a public Agent Skills catalog, **not an executable application**. T09.08 introduces a genuine source distribution: `TESSERA-catalog-vX.Y.Z.zip`, including runtime skill files, `LICENSE`, `README`, `VERSION`, and a deterministic `MANIFEST.json`. It is the **catalog** version, not a replacement for future independent per-skill versions (T16).

`tools/build_catalog_package.py` uses the Python standard library only. ZIP entries have deterministic timestamps, ordering, permissions, and file lists. The manifest contains byte lengths and SHA-256 hashes for all packaged files, the exact source commit SHA, and catalog version. Tests, caches, local paths, and transient data are excluded. Symlinks, unsafe paths, and missing required files are rejected.

This is a **real catalog build output**, so `release-checks.json` now declares a required build command instead of declaring builds inapplicable. Both existing test suites remain required.

## Real T09.10 incident and correction

On 24 November 2026, the user dispatched `build-attested-catalog.yml` at verified annotated `v0.0.19`. [GitHub Actions run #45347443989](https://github.com/TalonSQU/TESSERA/actions/runs/45347443989) ended `completed/failure`: exact commit and annotated tag checks passed and 333+19 tests succeeded, but packaging failed with `BLOCKED: PACKAGE_RUNTIME_FILE_INVALID`. Sigstore attestation and artifact upload were skipped; there were zero Actions Artifacts.

**Root cause:** tests in `skills/microversion-release/tests/` import Python modules from `skills/microversion-release/scripts/*.py`. By default, Python writes `scripts/__pycache__/*.pyc`. The ZIP builder correctly rejects anything other than ordinary `.py` files in runtime `scripts/`. Previous PR CI packaged **before running tests**, so it did not exercise the signing workflow's **test-then-package** order.

**Correction:** both signing and validation jobs now set `PYTHONDONTWRITEBYTECODE: '1'`, and CI performs a second reproducible ZIP build in `dist/post-tests` after unit tests. Static security checks enforce both controls; a negative test retains the strict rejection of generated `__pycache__`. OIDC privileges, immutable action SHA pins, tag/ancestry checks and allowlisting are unchanged.

**T09.10 — COMPLETE (24 November 2026):** at annotated tag `v0.0.21`, commit `0c83ae9ef119a0cfc9d07c83dbae91e5d026e407`, [signing run 45348928593](https://github.com/TalonSQU/TESSERA/actions/runs/45348928593) completed SUCCESS. [Attestation 71489191](https://github.com/TalonSQU/TESSERA/attestations/71489191), [Actions Artifact 14898798605](https://github.com/TalonSQU/TESSERA/actions/runs/45348928593/artifacts/14898798605). Independent download: 105849-byte ZIP, SHA-256 `55db489f0219739e9296fc941fa51fa58d23c3277878fe5e3a352642947eeb73`, all 17 manifest files verified. On Windows the owner independently confirmed the same SHA-256 and ran official `gh 2.105.0` `gh attestation verify`: `Verification succeeded!`, one attestation matched SLSA v1, exact repository, commit, tag, signer workflow, OIDC issuer and GitHub-hosted runner. The owner confirmation is based on supplied CLI output; ZIP and hash were verified separately. `SIGNED_ARTIFACT=PASS` **only for this v0.0.21 file**. [Issue #11](https://github.com/TalonSQU/TESSERA/issues/11) acceptance criteria have been met. No GitHub Release was created; integration of Actions Artifacts into Release Core, executable application verification and concurrent releases remain unfinished.

## Two distinct phases

1. **PR/CI**: execute tests, static signing-workflow checks, and a reproducible ZIP build, **without attestations, OIDC, or GitHub Release publication**. Failed CI blocks merging.
2. **After merge and an annotated release tag**: a separate `.github/workflows/build-attested-catalog.yml` is triggered **manually on the selected tag** using `workflow_dispatch`. It verifies VERSION, annotated tag object, exact commit and ancestry in `main`, reruns mandatory tests, builds the ZIP, generates a GitHub/Sigstore attestation, and uploads the actual package to GitHub Actions Artifacts.

All Actions use full commit SHAs. The signing workflow has **no `contents: write` permission**. Its job alone gets `id-token: write`, `attestations: write`, and `contents: read`. Pull Request checks never get signing permissions. No PAT or paid API is required.

## Updated pinned Actions

Both workflows use SHA-pinned `actions/checkout` v7.0.1 and `actions/setup-python` v7.1.0. The signing workflow additionally pins `actions/attest` v4.2.2 and `actions/upload-artifact` v7.0.2. All four declare Node.js 24. See the complete [pin inventory](GITHUB_SECURITY.en.md), enforced by `tools/check_actions_runtime.py`. This runtime upgrade does not create any attestation: the signing workflow still requires a deliberate dispatch on a verified annotated tag.

## Why dispatch is manual

The existing `validate.yml` creates tags after successful pushes to `main` with GitHub's normal `GITHUB_TOKEN`. GitHub does **not** trigger a second workflow on a push generated by `GITHUB_TOKEN`. Signing inside the `main` job would bind the attestation source ref to `refs/heads/main`, rather than the desired `refs/tags/vX.Y.Z`.

The safe sequence is a verified tag followed by separate `workflow_dispatch` **at that tag**. Future automation may be researched without PAT secrets or bypassing Rulesets.

## Safe CLI version for verification

Downloading an Actions Artifact and checking provenance requires `gh 2.102.0+`; older versions contained signer-workflow/source-ref matching bugs and unsafe symlink handling when downloading files. `core/release_provenance.py` now rejects outdated or unrecognized CLI versions. Check `gh --version` **before** manually downloading a ZIP; the ZIP inspector remains a separate offline integrity check. See [RELEASE_PROVENANCE](RELEASE_PROVENANCE.en.md).

## Commands

After the `main` CI and tag have both completed, and the exact tag contains the updated owner guard. Historical attestations retain their original signer identity; verify against the exact historical workflow, not an assumed renamed signer. Never move a tag to repair its workflow.

```bash
# Local build check only: no signature or publication.
python tools/build_catalog_package.py --repo . --output-dir dist --check-reproducible

# Start actual signing workflow at the verified annotated tag.
gh workflow run build-attested-catalog.yml --ref vX.Y.Z -R TalonSQU/TESSERA

# Once that workflow succeeds, obtain its Actions artifact.
gh run download <build-run-id> -R TalonSQU/TESSERA -n tessera-catalog-vX.Y.Z

# Independently verify the extracted ZIP's signed provenance.
gh attestation verify TESSERA-catalog-vX.Y.Z.zip \
  --repo TalonSQU/TESSERA \
  --source-ref refs/tags/vX.Y.Z \
  --source-digest <full-release-commit-sha> \
  --signer-workflow TalonSQU/TESSERA/.github/workflows/build-attested-catalog.yml \
  --deny-self-hosted-runners
```

Commands with `vX.Y.Z` are instructions to follow **after that tag is published**, not claims that the workflow already ran. Use actual run IDs and release SHAs. Never dispatch signing on a branch or an unrelated tag.

## Distinctions

- **GitHub Actions Artifact** is a workflow-run output with limited retention, **not a GitHub Release asset**.
- **GitHub attestation** signs the artifact provenance claim for specific bytes and workflow identity, **not TESSERA's final JSON evidence certificate**.
- A **signed catalog source ZIP** is a real distribution of Agent Skills, **not proof that programs consuming the skills work correctly**.
- The existing `core/release_provenance.py` T09.07 currently requires a published GitHub Release asset. It must not mistake the new Actions Artifact for one; connecting these delivery paths requires further work.

## Acceptance and limits

Unit tests cover deterministic packaging, manifest SHA-256, safe file inclusion, incorrect tags, dirty Git status, and static signing-workflow safety. GitHub CI independently runs the builder.

Live acceptance of v0.0.21 is complete: `SIGNED_ARTIFACT=PASS` for that exact ZIP. Each other version requires separate signing and verification; v0.0.22 records evidence, but is not itself attested. No GitHub Release is created here. Next tasks: decide on actual GitHub Release publication, integrate attestations into Release Core and coordinate concurrent releases.

Official references: [GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations), [`gh workflow run`](https://cli.github.com/manual/gh_workflow_run), [`gh attestation verify`](https://cli.github.com/manual/gh_attestation_verify).

## Update tools in the source ZIP (0.0.97 candidate)

Starting at 0.0.97 the ZIP contract requires CATALOG.json, both UPDATE and profile-plan documents, and the three read-only UP01/UP02 tools. Verification rejects missing/extra files and inconsistent catalog versions even with a recomputed manifest. Older ZIPs retain their legacy contract. The ZIP remains a runtime subset: skill tests are excluded, so it is not a raw Git tree or staging for skill_tree.py. Use verifier code from an independently trusted checkout, never execute code from an unverified ZIP. Attestation, live resolver, gh metadata, apply and rollback remain separate open tasks.
