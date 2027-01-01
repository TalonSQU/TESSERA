# Publication Studio — PS01 decision candidate

[Русский — оригинал](PUBLICATION_STUDIO_COMPOSITION.md) | **English**

Snapshot: 40646e4bba8b4af4e5f08dd45b42a5caa8cb9fc3. Issue #228. Documentary proposal, not acceptance.

Start with optional composition, no new skill pin, publisher, scheduler, database or mandatory external API. VK and Telegram are first-class profiles.

Reuse Deep Research for claims, Design Direction for visual briefs, Project Audit for evidence, Integration Operations for separately authorized transport/reconciliation. Source-preserving real photos depend on #229. Add only a narrow editorial contract and surface-rule helper.

Brief: snapshot ID, purpose, audience, platform, surface, route, visibility, allowed claim IDs, source references and edit policy. Separate public and private audiences; revisions apply only to their scope. Unknown rules remain unknown.

Rule profile: platform, surface, route, rule ID, unit, boundary, source, checked date, evidence class and expiry. Distinguish official requirements, observed clients, recommended presets and unknowns. VK schema does not establish method access; Telegram Bot API is not manual UI.

Output: copy-ready text, claim IDs, media manifest and rule report. Separate structure, file verification, editorial review, platform preview, owner acceptance and publication. Publication defaults to NOT_RUN.

First slice: dated Telegram Bot API and VK wall/story rules (explicit UNKNOWN where unverified); text and photo metadata checks (not decoding proof); actual feed/story files and declared crop simulation, native preview separately; synthetic two-audience case and negative stale rule, scope mismatch, private claim, clipping and already-published fixtures.

Sources to recheck before implementation: https://core.telegram.org/bots/api ; https://github.com/VKCOM/vk-api-schema ; https://core.telegram.org/api/stories . Previously listed in #228; no fresh availability or currency claim. Independent editorial and native acceptance remain open.

## Prototype
Run `python -m unittest discover -s tests -p 'test_publication_*.py' -v` from the repository root. The review helper accepts supplied claim IDs, optional PNG bytes and explicit crop geometry. No native preview, semantic verification or publishing authority.

`rules.file_verified` belongs to the platform metadata check and remains `NOT_VERIFIED`. Separately, `media.png_structure=PASS` confirms only the bounded PNG structure, not native acceptance.

## Local image export

Create a separate feed or story image from an authorized local PNG with an
independently recorded SHA-256. No network or publication is involved.

```text
python -B tools/publication_image_export.py --source <source.png> --sha256 <sha256> --output <new.png> --platform vk --surface feed
```

Use `--platform telegram` for Telegram and `--surface story` for a story.
Repeat `--region left,top,right,bottom` to protect source-coordinate rectangles.
Export is blocked if the center crop clips any protected region. The local
recommended sizes are 1080×1080 and 1080×1920. Scaling uses nearest neighbor
and accepts the bounded RGB/RGBA PNG profile. The JSON reports geometry and
upscaling. Downsampling also blocks if the sampling grid entirely misses any
protected rectangle. A sampled pixel does not establish visual legibility.
Telegram story export also checks the existing rule's validity
window and blocks when it is stale.

The source is unchanged and existing output files are never overwritten.
Use a trusted directory without concurrent writers. Path checks do not defend
against hostile filesystem races. An interruption may leave a new partial file.
Structural validation does not establish rights, visual quality, text approval,
native preview or permission to publish. Review those separately.
