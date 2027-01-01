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

## Bounded operations, schema 2

Schema 1 remains available unchanged. For schema 2, add
`color_space: "ASSUMED_SRGB"` to the policy, set `schema_version: 2`, and
explicitly authorize the required operations in `allowed_operations` from crop,
rotate, resize, exposure, and contrast. This assumes a color space for an
untagged source. No profile conversion is performed. Schema 2 rejects any
embedded ICC profile.
PNG gAMA/cHRM must match standard sRGB values when present. EXIF ColorSpace
must be absent or equal to 1. Unsupported color declarations are rejected.

```json
{"schema_version":2,"crop":[0,0,400,300],"rotate_cw":90,"resize":[150,200],"exposure_quarters":2,"contrast_percent":110}
```

The order is fixed. Crop and rotate first, then apply linear sRGB exposure in
quarter-EV steps from −1 to +1 EV, contrast around 127.5 in encoded channels
from 80 to 120 percent, then nearest-neighbor resize using pixel centers.
`resize` is null or two integers up to 8192 each and 4 million total pixels,
with exact aspect ratio preservation. Neutral exposure and contrast are 0 and
100. A nonempty `protected` rejects resize and non-neutral photometric
operations in schema 2. Crop and rotation retain the existing protected-region
checks.

Verification independently replays expected coordinates and channel values
and checks decoded pixels and the receipt. Nearest-neighbor sampling may
produce jagged edges. Image quality, rights, and authenticity require separate
review. Other RA02 operations are outside this slice.
The schema 2 receipt includes the render model and renderer revision.
