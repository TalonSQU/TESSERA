# TESSERA

The source repository includes an experimental [interactive SVG figures module](https://github.com/TalonSQU/TESSERA/tree/main/tools/interactive-figures).

[Русский — оригинал](README.md) | **English — translation**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/TalonSQU/TalonSQU/5a14d0c06cb521ee8b1f6b3025f6df5028301068/assets/projects/tessera-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/TalonSQU/TalonSQU/5a14d0c06cb521ee8b1f6b3025f6df5028301068/assets/projects/tessera-light.svg">
  <img src="https://raw.githubusercontent.com/TalonSQU/TalonSQU/5a14d0c06cb521ee8b1f6b3025f6df5028301068/assets/projects/tessera-dark.svg" alt="TESSERA — Agent Skills / Git / CI" width="100%">
</picture>

**A library of independent skills for AI agents.** Version projects, verify evidence, plan work and control repository growth. Portable [Agent Skills](https://agentskills.io/), Python standard library and Git; no mandatory paid API or orchestration service.

[Install](UPDATE.en.md) · [Catalog](CATALOG.json) · [Architecture](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/ARCHITECTURE.en.md) · [Support boundaries](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/RELEASE_0_1_0.en.md) · [Security](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/SECURITY.en.md)

### Install with Codex

Send Codex one of these requests with this repository link.

- “Install TESSERA globally” installs all skills and the router.
- “Install Project Audit and Project Cleanup globally” selects those skills and the router.
- “Install Repository Workflow in this project” targets the specified project.

Codex checks the catalog tag and selected skill versions. Matching installations
are skipped and conflicting files are preserved. Open a fresh Codex session
after installation. See the [installation guide](UPDATE.en.md#fresh-codex-installation)
for details and limitations.

**0.1.1 — [first verified public immutable Release](https://github.com/TalonSQU/TESSERA/releases/tag/v0.1.1).** Source version: [VERSION](VERSION). [GitHub Releases](https://github.com/TalonSQU/TESSERA/releases) — publication is established only by an immutable Release and verified attested ZIP. The 0.1.0 tag remains an unpublished historical candidate. Verified skill baseline: v0.0.133, main CI 48159272514, attempt 2 SUCCESS.

## 01 / Skill catalog

| Skill | Purpose | Catalog version and support |
| --- | --- | --- |
| [Capability Discovery](skills/capability-discovery/README.en.md) | External capability research, gap matrix and adoption evidence plan | 0.0.6 — candidate; actual external experiment unverified |
| [Customer Value Assessment](skills/customer-value-assessment/README.en.md) | Cash flow, TCO, ROI and evidence-based pilot | 0.0.5 — candidate; actual customer acceptance pending |
| [Commercial Readiness](skills/commercial-readiness/README.en.md) | Check commercial readiness and growth scenarios | 0.0.9 — candidate |
| [Deep Research](skills/deep-research/README.en.md) | Source research, claim mapping and conflicting evidence | 0.0.6 — candidate; actual research and native acceptance pending |
| [Design Direction](skills/design-direction/README.en.md) | Project-specific design, visual polish, color contract, PNG archive and local UI catalog and interactive figures | 0.0.19 — candidate; native and production unverified |
| [FlowParity](skills/flow-parity/README.en.md) | Functional parity, user journeys, evidence-linked acceptance | 0.0.2 — accepted into catalog; native discovery unverified |
| [Integration Operations](skills/integration-operations/README.en.md) | Integration reconciliation, narrow Telegram Bot API, Cloudflare deployment reads and Mutation Recovery | 0.0.3 — verified pin; live/native unverified |
| [Microversion Release](skills/microversion-release/README.en.md) | Microversions, mandatory annotated release tags, portable use across agents | 0.0.16 — milestone .99 and manual release request checks |
| [Naming Studio](skills/naming-studio/README.en.md) | Naming, technical identifiers and supplied-snapshot collision screening | 0.0.3 — candidate; external availability and native unverified |
| [Photo Collage Print](skills/photo-collage-print/README.en.md) | Original-photo collages, DPI, SHA-256 and offline export | 0.0.13 — candidate; visual and printer acceptance pending |
| [Project Audit](skills/project-audit/README.en.md) | Evidence-based audit, inventory, semantics and per-file coverage reconciliation | 0.0.32 — candidate; no automatic fixes |
| [Real Asset Composer](skills/real-asset-composer/README.en.md) | Crop, rotation and bounded RGB photo transformations with pixel verification | 0.0.5 — candidate; visual acceptance separate |
| [Repository Workflow](skills/repository-workflow/README.en.md) | Local Git and GitHub, independent tasks, CI, integration, technical debt and ScopeAnchor | 0.0.26 — candidate; portable continuation, task contract, origin and coverage diagnostics, gh and planning pilot |
| [Project Bootstrap](skills/project-bootstrap/README.en.md) | Requirements, create-only planning and a verifiable MVP | 0.0.5 — candidate; actual agent acceptance pending |
| [Project Cleanup](skills/project-cleanup/README.en.md) | Inventory, safe local/GitHub cleanup, growth control | 0.0.18 — candidate; inventory, REVIEW plan and recovery manifest comparison and root policy and growth, output path and retention comparison |

The table matches the current CATALOG.json; four historical pins are retained and FlowParity, Design Direction, Integration Operations, Deep Research, Project Bootstrap, Customer Value Assessment, Naming Studio and Capability Discovery are added. [FlowParity migration](https://github.com/TalonSQU/TESSERA/blob/main/docs/FLOWPARITY_MIGRATION.en.md): TESSERA is canonical, separate pilot replaced with normal owner use; source repository retired by the owner (owner report + API 404, #203 closed). Published Release v0.1.1 does not include the eight new skills. Microversion Release has documentation-only changes; Project Audit adds an optional semantic adapter. Client trials refer to the historical v0.0.133 baseline. Use new pins only after CI and annotated tags are verified. [Historical pins and SHAs](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/AGENT_PILOT.en.md).

## 02 / Quick start

1. Select skills from [CATALOG.json](CATALOG.json) at an exact verified tag; never use floating main.
2. After independent ZIP verification extract it into a fresh empty directory. Copy the **whole directory** of the selected skill to a supported project-local skill root (e.g. `.agents/skills` for Codex); never overwrite existing skills. [Installation and limitations](UPDATE.en.md). Do not use gh skill install in production profiles: even --dir writes a user lockfile.
3. Open a fresh compatible agent session and explicitly request the skill. Independently verify project scope and results. Codex CLI at 0.0.132 showed discovery of four skills and P01–P04; full automatic activation remains unverified.
4. Git operations and file writes require a trusted environment and separate owner authorization; stop on unknown Git context.

Standalone calculator example, no writes:

```bash
python skills/microversion-release/scripts/next_version.py 0.0.99 --mode work
python skills/microversion-release/scripts/next_version.py 0.0.100 --mode release
```

Results: `0.0.100` and `0.1.0`. Calculating a number does not prove a release.

Search the local catalog without installing anything or making network requests

```bash
python -B tools/catalog_index.py search "аудит проекта" --limit 3
python -B tools/catalog_index.py search "audit project architecture risks" --limit 3
python -B tools/catalog_index.py search project-audit --limit 1 --json
```

Search matches query words against skill names, descriptions and available English
translations. JSON includes
the catalog pin, local source version and matched words. Results help select a
skill and do not establish provenance or installation authority.
Explicitly negative clauses beginning with `не`, `do not`, `don't` or `not` and
separated by semicolons are excluded from search. `Не только` and `not only`
are retained. Other phrasing remains lexically ranked.

## 03 / First release boundaries

The 0.1.x line is a catalog of portable instructions and verifiable local helpers for trusted projects with manual oversight. NOT an enforcement system, sandbox, automatic update manager or universal agent. Guarded Run, Stop hooks, automatic activation, profile isolation, production update/rollback and actual cleanup remain experimental; do not enable them in production profiles. Claude Code/Hermes/Harness are not claimed as fully accepted. [Trial matrix](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/AGENT_PILOT.en.md) · [Release criteria](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/RELEASE_0_1_0.en.md).

## 04 / Evidence and verification

Linux/Python 3.13 and Windows/Python 3.14 are verified CI environments, not certification of every OS or client. For maintainers from a trusted checkout:

```bash
python tools/validate_skills.py
python tools/check_public_paths.py
python tools/check_translations.py
python tools/check_repository_version.py
python -m unittest discover -s tests -v
python tools/run_skill_tests.py
```

[Reproducible ZIP and attestation](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/TRUSTED_BUILD.en.md) · [Verify ZIP contents](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/CATALOG_VERIFICATION.en.md) · [CI and GitHub protection](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/GITHUB_SECURITY.en.md) · [Changelog](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/CHANGELOG.en.md).

Historical signed ZIP v0.0.21 was independently verified; evidence does not transfer to a new package. Raw Tier 1 policy does not pass: findings are not suppressed and limits are documented in the [security review](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/SKILLSPECTOR_REVIEW.en.md). Checks are not a guarantee of no vulnerabilities.

## 05 / Development and contribution

[Documentation](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/INDEX.en.md) · [Roadmap](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/docs/ROADMAP.en.md) · [Development rules](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/AGENTS.en.md) · [Contributing](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/CONTRIBUTING.en.md) · [Report a security issue](https://github.com/TalonSQU/TESSERA/blob/v0.1.1/SECURITY.en.md).

Catalog and skills have independent versions; annotated tags are created only after mandatory CI. Never move published tags. Russian is canonical, English translation synchronized.

MIT · [License](LICENSE) · [Developer profile](https://github.com/TalonSQU)
