# Narrow design contract

[Русский — оригинал](CONTRACT.md) | **English — translation**

Schema version 1. [Bundled examples of contract and separate expectation](EXAMPLE.en.md). These are historical catalog 0.1.40 fixtures, not current project data.

- project: id, declared exact SHA-1/SHA-256 snapshot, LOCAL/GITHUB/HYBRID mode, WEB/DESKTOP/MOBILE/CLI/DOCS/MEDIA/NONE surface, purpose, audience, stack.
- directions: 2–8 concepts with id, composition, typography, color, form, motion, rationale, tradeoff. Unique text tuples cannot prove substantive originality; selected and decision record the choice.
- color_applicability, color_reason, required_themes, themes. APPLICABLE requires a nonempty exact theme set; NOT_APPLICABLE needs a reason and empty themes, independently justified. Identifiers are restricted ASCII; colors are #RRGGBB.
- Roles background, text, muted, accent, on-accent, focus. Text/background, muted/background and on-accent/accent ≥ 4.5:1; focus/background ≥ 3:1. Compare unrounded ratios. Other pairs/states/backgrounds/sizes/gradients/actual focus geometry need separate evaluation. Not full WCAG conformance.

Separate expectation: schema_version, project_id, snapshot, mode, surface, color_applicability, required_themes. Obtain from independently established scope, not from the checked JSON. Exact comparison except theme order. No expectation means NOT_SUPPLIED; a match means MATCH_RECORDED with expectation SHA-256 and authority: NOT_VERIFIED. Mismatch blocks both report and CSS. Simultaneous theme/declaration removal, SHA substitution or N/A override fail with unchanged expectation. Explicit N/A can be valid if the scope agrees.

Run from the skill folder, replacing the example paths with the saved files in your trusted workspace:

~~~console
python -B scripts/design_contract.py --contract contract.json --expect expect.json
python -B scripts/design_contract.py --contract contract.json --expect expect.json --css
~~~

Checkout only (tests are not shipped in the runtime package):

~~~console
python -B -m unittest discover -s tests -v
~~~

Exit 0: CONTRACT_VALIDATED or CSS on stdout; 2: invalid input or blocked CSS; 3: valid contract with failed color check. Without --expect even CSS is exploratory, not acceptance. Do not replace existing tokens without a separate decision. CLI does not write files, call the network or require external packages. Canonical SHA-256 does not authenticate source. originality, source_authenticity, runtime_acceptance stay NOT_VERIFIED; release_authorized stays false. Not DTCG, complex tokens, visual asset generation, native rendering or end-to-end acceptance.

Regular file input ≤ 256 KiB. Refuses final-component symlink/FIFO/directory/reparse; checks observed identity and metadata around the read. Not a path sandbox or atomic lock; trusted root and no concurrent writers are caller responsibilities. Windows/native and hostile-race evidence separate.

## Method and provenance

- [Agent Skills](https://agentskills.io/specification): portable format and optional local script.
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/), [WCAG-EM 2.0](https://www.w3.org/TR/2026/NOTE-wcag-em-2-20260723/): contrast, scope, sampling and complete processes; the latter is an informative Group Note, not additional requirements.
- [Playwright](https://playwright.dev/docs/best-practices): observable behavior, isolated tests, comparable environments; not a mandatory dependency.
- [DTCG](https://www.designtokens.org/tr/2025.10/format/): possible future adapter, no internal-format compliance claim.

Code and text were authored for TESSERA #164, without importing third-party SKILL.md or source files. AI-assisted implementation, NOT_STRICT_CLEANROOM; no exclusive authorship claim. Check rights/provenance of each project separately. Independent originality review, native GUI and production acceptance required when applicable. Evidence Core binds records to snapshots; FlowParity maps journeys; Design Asset Pack is separate future work #187.
