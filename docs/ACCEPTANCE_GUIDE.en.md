# Acceptance with minimal owner involvement

[Русский — оригинал](ACCEPTANCE_GUIDE.md) | [English](ACCEPTANCE_GUIDE.en.md)

## Codex Desktop

1. The agent checks SHA, versions, CI, provenance and file state, then runs the isolated CLI probe. From a trusted checkout, `python -B tools/check_codex_discovery_pilot.py --codex <absolute-trusted-codex-exe> --tessera-self-test` checks discovery in a separate profile, reload and a new process. It creates a temporary repository and profile without changing the working profile. This does not establish Desktop acceptance.
2. The agent prepares a read-only plan and conflict list. `python -B tools/tessera.py update --all --scope codex-user --dry-run` reads profile metadata and contacts GitHub. Run it only for an authorized profile. `--apply` remains blocked until UP02 is accepted. Matching metadata does not establish unchanged files.
3. Once technically ready, the agent proposes an exact native test plan and backup. The owner authorizes changes to the specific profile and closes Desktop if needed. Test interruption, concurrency and rollback on separate copies first. Never experiment on the only working profile.
4. If the interface cannot be checked automatically, the owner opens a new Desktop session and confirms discovery of the exact skill version. First request `$repository-workflow` for a read-only branch check, then separately provide a suitable task without naming the skill. The agent records visible invocation traces and results. Explicit invocation and automatic selection are evaluated separately. Without a trace, activation remains NOT_VERIFIED. The owner can report the observation or share a screenshot without secrets.

Actual update, recovery and rollback checks require an accepted writer and separate write authorization. Until then #159 remains open. See [UP02](PROFILE_UPDATE_PRODUCTION.md) for boundaries.

## Visual quality and source material

The agent first checks technical properties, hashes, permitted operations and protected regions. For a verified Real Asset Composer result, prepare a local comparison packet.

```text
python -B tools/prepare_visual_review.py --source <photo> --policy <policy.json> --recipe <recipe.json> --edit-dir <verified-edit> --policy-sha256 <approved-policy-digest> --destination <new-private-directory>
```

Pillow is required. The command rechecks the result and creates `comparison.png` and `review.json` in a new directory. The comparison contains thumbnails and cannot replace full-resolution or color review. A technical PASS leaves visual evaluation NOT_VERIFIED. Do not send the packet to external services without permission.

The agent can assess composition and readability from an available image and state limitations. If the decision depends on taste or print output, the owner chooses “accept”, “revise” or “request a color proof” and can specify one change. Check size, profile and proof separately against the printer's requirements.

Synthetic images suffice for development and negative tests. They do not establish quality on real photographs. For a real pilot, the owner supplies an authorized file or accessible local path, intended use and restrictions. The agent does not search for personal photos or publish them. Without sources, the real pilot remains NOT_VERIFIED.
