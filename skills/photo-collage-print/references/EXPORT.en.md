# Batch export

[**Русский — оригинал**](EXPORT.md) | [English — translation](EXPORT.en.md)

Create a JSON plan with layout paths relative to the plan directory.

```json
{
  "schema_version": 1,
  "jobs": [
    {"id": "first", "layout": "layout.json", "format": "png"},
    {"id": "second", "layout": "other.json", "format": "tiff"}
  ]
}
```

From the skill directory run `python scripts/batch_export.py build <plan.json> <new-directory>`. Up to 20 jobs support `png`, `jpg` and `tiff`. The destination must not exist. Add `--allow-crop` for approved cropping when layouts explicitly select `cover`.

Photo and background paths must be relative to the layout directory, without links or parent traversal. File publication requires a filesystem supporting hard links. Keep inputs and the destination unchanged during execution.

Each job is checked before and after rendering. The new directory contains images, reports and a version 1 `manifest.json` with SHA-256 hashes. Failed jobs leave completed and partial files for review. COMPLETE confirms technical checks, while visual and print acceptance remain NOT_VERIFIED. Reports may contain local paths, so keep the directory private.

To return to a saved version run `python scripts/batch_export.py restore <snapshot-directory> <new-directory>`. Restoration checks all artifact hashes and copies them into a new directory. Existing directories are never replaced. A failed restore leaves its partial directory. Hashes establish snapshot consistency without authenticating its origin.

The self-test creates temporary synthetic photos, exports and restores a snapshot. Tests cover tampering, partial results, crop consent and three formats. Script Git blob `6b5b324d615ab82b1cb17d1b5fba7113ea5905fe`, test blob `a314023d336f4a0717da049636e4ce7eeaba450f`. Windows Python 3.14 with Pillow passed 67 skill tests.
