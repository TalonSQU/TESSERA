# Design Direction

[Русский — оригинал](README.md) | **English — translation**

Portable skill 0.0.8 for project-specific visual direction and implementation in the existing stack. [Instructions](SKILL.md) · [Contract](references/CONTRACT.en.md) · [Changelog](CHANGELOG.en.md).

[Visual polish](references/VISUAL_REVIEW.en.md) improves existing screens and checks supplied screenshot coverage and hashes. Quality assessment requires viewing the screens and testing journeys.

Minimal scope: two substantive alternatives, justified choice, declared exact snapshot and independent scope expectation; solid sRGB roles, themes and four fixed contrast pairs; deterministic CSS on stdout only. Python standard library, no network; color validator does not write files. [Asset Pack](references/ASSET_PACK.en.md) creates a new DRAFT ZIP of existing PNG files without overwrite; verification is read-only. Do not invent a GUI for CLI/library. Compose with Project Audit, FlowParity and Repository Workflow rather than replace them.

Dogfood: [bundled contract and expectation example](references/EXAMPLE.en.md) from a separate historical TESSERA 0.1.40 catalog web pilot, not an approved replacement UI. 36/36 focused Linux tests including bilingual example equality; 39 initial and 17 additional Chromium checks on separate R2 pilot, 16 actual color pairs; recorded FlowParity coverage 6/10 must-have journeys and full gate BLOCKED. Evidence Core 4 PASS_RECORDED / 4 NOT_VERIFIED. See #164/#183/#203. 0.0.1 accepted in 0.1.42 (CI 49236623455). For 0.0.2: 73/73 focused Linux tests, actual 34-PNG archive verified; FlowParity 4/7 and gate BLOCKED, Evidence Core 4 PASS_RECORDED / 3 NOT_VERIFIED. Full CI and independent tag for this candidate still required.

Does not establish originality, authorship, snapshot authenticity/freshness, authority, full WCAG/DTCG conformance, real UI quality, native acceptance or installation/auto-activation. No mandatory visual style, image generator, paid API or framework change. [MIT license](LICENSE.txt).

[Motion contract](references/MOTION_CONTRACT.en.md) — declarative review, runtime unverified.

[Interactive figures](references/FIGURES.en.md) — creation and limited import procedure.

For implementation status and next steps, consult the repository's Design Direction roadmap when available.

[Visual Toolkit](references/VISUAL_TOOLKIT.en.md) documents local review, briefs, textures and video.
