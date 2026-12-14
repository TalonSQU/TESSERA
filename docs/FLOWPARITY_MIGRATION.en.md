# FlowParity — migration to TESSERA

[Русский — оригинал](FLOWPARITY_MIGRATION.md) | **English — translation**

## Active source

Canonical skill: [skills/flow-parity](../skills/flow-parity/README.en.md), version 0.0.1. Install pin is `refs/tags/flow-parity/v0.0.1` in TalonSQU/TESSERA, annotated tag object `00aeb8bb778e2f3742e1d96d12759c790debcec6`, commit `61c2da516e46e7491891212e6026e6bbc093d892`, skill tree `0bec17d764225ccda4acdfcbcf629fcf1b8dab0b`. This is an independently versioned adaptation, not a byte-identical upstream replacement. Never automatically overwrite an installation from another source or its lockfile. Use [UPDATE](../UPDATE.en.md) and the exact catalog for ordinary updates; stop for review on a source conflict. Public Release v0.1.1 does not contain FlowParity; use verified pins without claiming a new Release.

Source integration accepted: catalog 0.1.40, later 0.1.44 CI [49247822854](https://github.com/TalonSQU/TESSERA/actions/runs/49247822854) 8/8 SUCCESS. Actual offline CLI dogfood recorded in #183 and #203; model discovery/execution in the owner's working Codex remains NOT_VERIFIED. Owner decision 14 Dec 2026: no separate native environment or pilot required; test during normal TESSERA use. This is not a native PASS or authority to change the working profile.

## Historical source and preservation

- TalonSQU/FlowParity (historical separate repository, ID 1443159687), MIT; main `4dabbb1b865869e833ef3a4fcb28dd06fb3d94c5`, upstream annotated v0.0.1 object `312e56250344e65ed8382f41b052d028ac645407`; 42 tracked blobs, 3 main commits; 2 refs, 0 issues/PR/forks observed 14 Dec 2026. Old links are historical identifiers; availability after deletion is not guaranteed. License and origin in the [skill](../skills/flow-parity/references/PROVENANCE.en.md).
- Historical GitHub prerelease ID 431675094, tag v0.0.1, name FlowParity 0.0.1, created 2026-11-02T16:10:04Z, published 2026-11-02T16:10:10Z, not draft, not immutable, 0 attached assets. Description and metadata preserved in private preflight package (SHA-256 `6a7971f514b0de9c784f210e93e7a65cea773ed26af26ef074d6107eba068fad`); full Release body reobserved. Historical CI run 41485014848 SUCCESS at the source commit; other runs 41478341501 SUCCESS and 41477806966 FAILURE. Do not promise retention of deleted GitHub logs.
- Git backup OWNER_REPORTED 14 Dec 2026: GIT_RESTORE_VERIFIED, 75 reachable objects, 44273 bytes, bundle SHA-256 `3123aff1c469bafe3f50acb4b4ae8d76b535d1a0a7559546e3172f7c467c1ecd`. Before/after refs agree with separate GitHub observation. Bundle not supplied to the remote reviewer; independent restoration is not claimed. Do not publish private paths, archive or local logs.
- Wiki enabled in settings, content NOT_VERIFIED. Main repository mirror does not include wiki. GitHub Pages and Discussions disabled as observed. External consumers and old installations NOT_VERIFIED; public code search cannot prove absence of dependencies.

## Retirement

Owner chose deletion after integration rather than archival. Before deletion: accept this migration notice on verified main; retain the private bundle and release metadata, check for wiki/unaccounted LFS and old installations/consumers; preserve or migrate any found under an agreed plan. Do not change upstream after backup without a fresh mirror. Recheck ID and refs immediately before deletion. Owner uses standard GitHub UI, not this skill. Native testing during normal TESSERA use remains a separate observation, not a mandatory separate pilot. Do not claim deletion until confirmed.

[Issue #203](https://github.com/TalonSQU/TESSERA/issues/203) — current evidence and open conditions. [GitHub: backup](https://docs.github.com/en/repositories/archiving-a-github-repository/backing-up-a-repository), [delete](https://docs.github.com/en/repositories/creating-and-managing-repositories/deleting-a-repository).

## 14 Dec 2026 — completion

Owner reported deleting TalonSQU/FlowParity; authenticated GitHub API returns 404. Combined observation and owner report confirm retirement; #203 closed. Backup OWNER_REPORTED, external consumer inventory not exhaustive, actual native use NOT_VERIFIED. Do not automatically restore the separate repository or old pins.
