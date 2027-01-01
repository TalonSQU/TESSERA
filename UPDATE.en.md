# Update TESSERA from one link

[Русский — оригинал](UPDATE.md) | **English — translation**

## Install with one request

Give Codex the [TESSERA link](https://github.com/TalonSQU/TESSERA) and say
“Install TESSERA globally” to select the entire catalog and router. Name skills
to select a subset, or specify the project root for a project installation.
In Codex, an explicit “Install TESSERA” request without a scope defaults to
user installation. Follow the tag and file checks below. Skip matching skills
and preserve conflicts. Installing fresh skills does not authorize replacing
existing ones. Updates follow the separate procedure.

## Fresh Codex installation

From a verified, extracted TESSERA catalog, run
`python -B tools/install_codex.py --user --all` to preview. Add `--apply`
to install into the Codex user skills directory. Use `--project-root <project-root>`
for a project, repeated `--skill <id>` for selected skills, or
`--router-only` for the TESSERA routing skill alone.

Open a fresh session to check discovery and actual use. Selection remains
the agent's decision. The installer leaves AGENTS.md, settings and existing
skills unchanged. Identical directories are skipped. A differing directory
blocks the selected batch. Use the separate update procedure below for updates.
Inspect newly created directories after a write failure. The installer trusts
local files and does not establish ZIP provenance.

### Codex Skill Installer

After the verified `v0.3.2` tag is published, Codex can install the router and
selected skills directly from GitHub. Give the agent the repository link and
skill names, or use the standard `install-skill-from-github.py` with
`--repo TalonSQU/TESSERA --ref v0.3.2 --path tools/integrations/codex/tessera skills/repository-workflow`.
Use `--dest <skills-root>` to select a shared user skills directory. Append
additional skill paths after `--path`. Inspect existing copies before installing.
The router and skills must be available to the same Codex session.

**Usage boundaries:** install selected skills by exact verified pins into a new directory. Production update/rollback and universal automatic activation require separate client acceptance. Do not apply transactional tools to a production profile before acceptance. [Historical first-release criteria](https://github.com/TalonSQU/TESSERA/blob/main/docs/RELEASE_0_1_0.en.md).

For the owner's requests to install or update one, several, or all skills from this repository, follow this route, not a repository audit. [CATALOG.json](CATALOG.json) is the machine-readable list of names, paths, versions and full independent refs. A record on main is not a release.

1. Determine the target project or user scope from the explicit request and active client. Do not enumerate unrelated profiles. If ambiguous, report and do not modify directories. Codex and Harness can share a root: do not update it twice.
2. Choose the highest numeric exact annotated catalog tag `vX.Y.Z` from Git refs, not namespaced refs or latest/main. Check annotation name, direct commit, VERSION and CATALOG.json at that commit. Missing tag/index means BLOCKED, no silent fallback. Use an explicitly requested version when supplied. For 0.1.0 separately verify immutable Release and attestation.
3. For each selected entry verify the independent annotated pin, commit and matching skill subtree in the catalog. No full Git history download. Optional reviewed read-only resolver: `python -B tools/catalog_index.py resolve --gh <absolute-path-to-gh> --operation update --skill project-audit` from a verified copy. GitHub GET only, no install; never bypass sandbox/network policy. Stop if the approved transport is unavailable. Never run unreviewed code from main.
4. Check only target directories, their source/ref/tree and actual files; gh metadata and VERSION alone are insufficient. Verified identical tree: SKIP. Collision, user changes, different source, unknown version or concurrent writer: BLOCKED for that skill. Do not use update --unpin, --all or --force against a working profile. Missing skill: `gh skill install TalonSQU/TESSERA skills/<id> --pin refs/tags/<id>/vX.Y.Z --dir <empty-staging>`. Verify staging (including gh frontmatter) before placement. Do not call main installation an exact pin. gh writes the user lockfile even with --dir; use only in a dedicated test OS account/VM. For normal manual use copy the complete skill folder from the verified ZIP or exact tag into a fresh empty project-local directory without gh.
5. Existing-tree update needs verified old snapshot, new staging, exclusive access, agreed backup and confirmed recovery. Until the production updater is accepted, do not apply CI fixture harness to user profiles; BLOCKED without a proven safe method. Preserve unrelated skills, TESSERA checkout, global settings, network/permissions, local data and backups.
6. Reverify only affected skills and discovery in a fresh client session. Report per skill SKIP/INSTALLED/UPDATED/BLOCKED, old→new, exact pin/tree, preservation/rollback; discovery separately. No full catalog unit suite, scanners or repeated cloning for routine updates. Profile update and release acceptance are separate tasks.

## Choose operation and skills

| Request | Read-only resolver arguments after `resolve --gh <absolute-path-to-gh>` |
| --- | --- |
| Install Microversion Release | `--operation install --skill microversion-release` |
| Update Audit and Cleanup | `--operation update --skill project-audit --skill project-cleanup` |
| Install all | `--operation install --all` |
| Update all (including new skills) | `--operation update --all` |

Install adds only missing selected skills: existing exact pin SKIP, different/unknown pin BLOCKED until an update is requested. Update checks selected skills, skips identical ones, replaces outdated ones only after proven preservation and adds missing ones in that selection. Never remove other skills or downgrade without separate agreement. `--version` means the exact catalog version, not an individual skill version; current addressed selection uses the associated independent pin. Empty, unknown, duplicate or mixed selection (skill and all) is refused without widening scope. Resolver does not request independent tags/content of unselected skills; common index schema validation remains. `--all` here is limited to the TESSERA catalog, not `gh skill update --all`. Operation is carried in read-only JSON; none of the four resolver commands installs files.

## Scope and acceptance

`catalog_index.py check --root <checkout>` checks the source index; resolve compares Git API evidence. No automatic installation or permission changes. Tag selection relies on trusted GitHub API and tag protections, not independent cryptographic attestation. Responses bounded after capture, per-call timeout and overall budget; not a memory sandbox. After resolving all pins, reread refs and, for automatic selection, the highest tag; observed ref movement, new tag, tree mismatch or truncated response means BLOCKED. Two observations, not an atomic transaction. Actual client acceptance is required for post-0.1.0 production update/rollback. Exact pins, fresh directory installation, collision refusal and independent checks are required for 0.1.0.

**Verified baseline:** v0.0.95 has a verified index and all four independent pins. See [profile planning](docs/PROFILE_UPDATE_PLAN.en.md) for read-only UP02; no production apply authority. Live resolver and client acceptance remain open.

## Acquiring verified raw staging

From a trusted copy of `tools/catalog_raw.py`, acquire exact selected skill trees without cloning history: `python -B tools/catalog_raw.py --gh <absolute-path-to-gh> --operation update --skill project-audit --destination <new-absolute-staging>` (add `--version` for a fixed catalog). Only a new directory under an existing exclusive staging parent is created; an existing destination is never overwritten. Git blob/tree hashes, modes, portable names, size limits, repeated ref observations and the final tree are verified. Never use an incomplete stage after failure. This is the raw tree, including test files, not a gh installation; metadata, profile and lockfile are untouched. Separate gh staging, verified previous pin, exclusive access and client acceptance remain required. Do not execute unverified code from main.

## Coordinated application — exclusive profile only

`tools/profile_transaction.py` coordinates existing `profile_batch_apply.execute`, `profile_lock.swap` and `profile_rollback.restore`: the observed lockfile phase is checked before writes, the lock is prepared before moving files and applied only after file journals are verified. Explicit retry using the original verified preflight and exact before/after lock bytes resumes the observed phase; inconsistency blocks writes. Single-update rollback retains the remaining entries. This is a library for a trusted executor in an isolated account, not authorization to modify a shared user home. The source ZIP contract from 0.0.125 includes the complete library dependency set; their presence does not authorize application. A general profile CLI and client acceptance are not yet accepted. Never run the CI harness against an owner profile.
