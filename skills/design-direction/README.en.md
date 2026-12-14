# Design Direction

[Русский — оригинал](README.md) | **English — translation**

Portable skill 0.0.1 for project-specific visual direction and implementation in the existing stack. [Instructions](SKILL.md) · [Contract](references/CONTRACT.en.md) · [Changelog](CHANGELOG.en.md).

Minimal scope: two substantive alternatives, justified choice, declared exact snapshot and independent scope expectation; solid sRGB roles, themes and four fixed contrast pairs; deterministic CSS on stdout only. Python standard library, no network or writes. Do not invent a GUI for CLI/library. Compose with Project Audit, FlowParity and Repository Workflow rather than replace them.

Dogfood: [fixture contract](tests/fixtures/contract.json) and [expectation](tests/fixtures/expect.json) from a separate historical TESSERA 0.1.40 catalog web pilot, not an approved replacement UI. 34/34 focused Linux tests after path adaptation; 39 initial and 17 additional Chromium checks on separate R2 pilot, 16 actual color pairs; recorded FlowParity coverage 6/10 must-have journeys and full gate BLOCKED. Evidence Core 4 PASS_RECORDED / 4 NOT_VERIFIED. See #164/#183/#203. Full CI and independent tag for this candidate still required.

Does not establish originality, authorship, snapshot authenticity/freshness, authority, full WCAG/DTCG conformance, real UI quality, native acceptance or installation/auto-activation. No mandatory visual style, image generator, paid API or framework change. [MIT license](LICENSE.txt).
