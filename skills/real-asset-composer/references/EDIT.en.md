# Editing contract

[**Русский — оригинал**](EDIT.md) | [English — перевод](EDIT.en.md)

Provide the policy separately from the recipe. The task owner establishes the expected hash and protected regions. Example structure:

```json
{
  "schema_version": 1,
  "source_sha256": "<64 hex characters>",
  "source_kind": "original",
  "authorized": true,
  "retain_icc": false,
  "coordinate_space": "EXIF_ORIENTED_PIXELS",
  "allowed_operations": ["crop", "rotate"],
  "protected": [[10, 20, 100, 120]]
}
```

```json
{"schema_version": 1, "crop": [0, 0, 200, 200], "rotate_cw": 90}
```

Hash the UTF-8 bytes of JSON with sorted keys, ASCII escaping and compact separators. Supply the approved digest separately through `--policy-sha256`. A digest from the same untrusted request does not establish authorization. Coordinates refer to the image after EXIF orientation. `inspect` reports its dimensions. Rectangles use `[left, top, right, bottom]` with exclusive right and bottom edges. Rotation supports 0, 90, 180 and 270 degrees. A full-frame crop needs no crop permission. `source_kind` accepts original, synthetic and unknown as declared classifications.

The PNG contains pixels and the original RGB ICC only with explicit `retain_icc: true`. ICC profiles may contain device identifiers and private tags. Review the profile before publication. EXIF and text metadata are omitted. Verification rejects extra files and unsupported PNG chunks. The receipt binds source and output bytes to canonical policy and recipe. Authenticity, rights and visual review remain separate.

Source PNGs with unknown critical chunks are rejected before decoding.

Use a stable private parent directory. Links and reparse points in paths, and files with multiple hard links, are rejected. Check inherited Windows ACLs separately. Protection against hostile concurrent directory replacement is not guaranteed.
