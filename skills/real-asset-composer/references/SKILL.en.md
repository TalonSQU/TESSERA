# Real Asset Composer

[**Русский — оригинал**](../SKILL.md) | [English — перевод](SKILL.en.md)

## Purpose

Edit an original photograph by cropping or rotating it while preserving pixels in protected regions. Verify the result against the authorized source and recipe.

1. Establish the authorized source, expected SHA-256, rights and an independent list of protected rectangles. Record permitted operations in the policy. User-declared provenance may need separate confirmation.
2. Get dimensions with `python scripts/edit_photo.py inspect --source <photo>`. Use pixel coordinates after EXIF orientation. Prepare a recipe with a crop and clockwise rotation. Protected regions must remain fully inside the crop.
3. Obtain the canonical policy hash from an independently approved source. From the skill directory run `python scripts/edit_photo.py build --source <photo> --policy <policy.json> --policy-sha256 <approved-hash> --recipe <recipe.json> --output-dir <new-directory>`. Use a private parent directory and available Pillow. Install dependencies only with permission.
4. Run `python scripts/edit_photo.py verify --source <photo> --policy <policy.json> --policy-sha256 <approved-hash> --recipe <recipe.json> --output-dir <directory>`. Verification compares every decoded pixel using independent coordinate mapping and checks metadata.
5. Deliver the PNG and receipt. Review visual quality and publication rights separately. Keep partial results for review after failure. Protect originals and private metadata.

The [contract](EDIT.en.md) describes inputs and limits. The pilot supports 8-bit RGB JPEG, non-interlaced PNG and WebP up to 4 million pixels and 64 MiB. Embedded RGB ICC is preserved only when policy permits it and needs privacy review. Further transformations need separate implementation and verification. A local receipt cannot authenticate the depicted content.
