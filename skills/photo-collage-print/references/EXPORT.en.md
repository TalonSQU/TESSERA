# Batch export

[**Русский — оригинал**](EXPORT.md) | [English — translation](EXPORT.en.md)

## Effective PDF geometry

For a local check, explicitly select a trusted Poppler `pdfinfo` executable by absolute path.
`python scripts/pdf_geometry.py <art.pdf> --pdfinfo <absolute-pdfinfo> --trim-mm 300 400 --bleed-mm 3`
The script reads the PDF without modifying it, binds the result to SHA-256 and checks effective MediaBox, CropBox, BleedBox and TrimBox for every page. It checks trim size, containment and minimum bleed with a 0.1 pt tolerance. Unrotated, unencrypted PDFs up to 32 MiB and 20 pages are supported. The process is limited to 20 seconds and 256 KiB of output per stream.

Poppler may supply defaults for missing boxes. `EFFECTIVE_GEOMETRY_PASS` confirms only the reported geometry. Explicit box entries, PDF/X, ICC, bleed content and physical proof remain `NOT_VERIFIED`. Print acceptance needs a separate qualified tool and the print service's requirements. Never run an untrusted executable.

## Print handoff verification

Save the JSON output of `export_cmyk_tiff.py` as `conversion.json`. The RGB preview must be the same full-bleed image used for conversion. Generate the technical manifest with `python scripts/print_handoff.py manifest <rgb.png> <print.tiff> <conversion.json>` and save stdout to a new UTF-8 file. Verification repeats the ICC conversion in memory and compares pixels, dimensions, DPI and SHA-256. It leaves inputs unchanged and does not establish printer-profile suitability or correct bleed content.

Run `python scripts/print_handoff.py verify <rgb.png> <print.tiff> <conversion.json> <manifest.json>` to recheck the manifest. Without external approval the result stays `NOT_VERIFIED` and the exit code is 1. After actual visual and print acceptance, supply a separate JSON file with `--attestation <approval.json>`. Include the SHA-256 of the exact manifest bytes and external evidence identifiers. For example

```json
{"schema_version":1,"manifest_sha256":"<sha256>","visual_qa":"APPROVED","print_qa":"APPROVED","visual_evidence":"review-17","print_evidence":"proof-42"}
```

Decisions may be `APPROVED`, `REJECTED` or `NOT_VERIFIED`. Use `null` for the evidence identifier when not verified. Identifiers contain up to 64 ASCII letters, digits, `_` or `-`. `USER_ATTESTED` records the supplied external decision without authenticating its evidence. `READY_FOR_HANDOFF` requires both approvals and the matching SHA. The command sends nothing to the print service.

## CMYK TIFF with a printer profile

For existing RGB PNG/TIFF artwork with an embedded RGB ICC profile and DPI, run
`python scripts/export_cmyk_tiff.py <art.png> <printer.icc> <new-print.tiff> --dpi 300`.
Supply the printer profile provided by the print service. The script requires a valid CMYK printer-class profile, converts a copy through Pillow/LittleCMS using relative colorimetric intent and verifies the output profile, pixels and DPI. The source and profile remain unchanged. The destination must not exist. Single-page, unrotated RGB PNG/TIFF inputs up to 50 million pixels are supported. Missing ICC or DPI blocks export.

Dimensions are preserved. Check bleed separately with the [trim preview](#bleed-geometry-and-trim-preview). Physical proofing and suitability of the profile for a particular print job remain `NOT_VERIFIED`. For the optional positive test, supply a real CMYK printer ICC path through `TESSERA_TEST_CMYK_ICC`. No profile is stored in the repository.

## Bleed geometry and trim preview

For an existing RGB PNG/TIFF with bleed, run
`python scripts/print_bleed.py <art.png> <new-trim.png> --trim-mm 300 400 --bleed-mm 3 --dpi 300`.
The script checks dimensions and DPI, extracts a central trim preview and preserves the ICC profile without conversion. Pixel rounding is applied separately to the trim size and each symmetrical bleed edge. The source must match that calculation and contain the specified DPI. Single-page, unrotated RGB PNG/TIFF inputs up to 50 million pixels are supported. The destination must not exist.

The script does not create missing bleed or verify edge content, color accuracy or a physical proof. The supplied full-bleed file remains the print artwork. `print_qa` stays `NOT_VERIFIED`. The report records an absent ICC profile.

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

The self-test creates temporary synthetic photos, exports and restores a snapshot. Tests cover tampering, partial results, crop consent and three formats. Script Git blob `819275297ce70c8813477dc0425012a2a0c205ce`, test blob `a314023d336f4a0717da049636e4ce7eeaba450f`. Windows Python 3.14 with Pillow passed 67 skill tests.
