# Source workspace snapshot

[**Русский — оригинал**](SOURCES.md) | [English — translation](SOURCES.en.md)

Choose an existing private parent directory with appropriate access controls. On Windows, check inherited ACLs separately. Directory creation mode alone cannot guarantee privacy on every platform. Keep the parent and files stable during the operation.

From the skill directory run:

```text
python scripts/prepare_sources.py prepare --destination <new-directory> --expected-count 7 <photo1> <photo2> ...
python scripts/prepare_sources.py verify <snapshot-directory>
```

Only a new directory is created. Originals are read without modification. Copies have sequential names. The manifest records sizes, SHA-256, format, orientation and ICC hashes. Original photo bytes retain EXIF, GPS and other metadata. The snapshot is not anonymized. Failures leave partial files for review. Hashes do not authenticate photo origin.

For a separate format and source-DPI report run `python scripts/source_inventory.py --expected-count 7 --target-mm <width> <height> --min-dpi 300 <photo1> <photo2> ...`. The size applies to each photo. Store output only in a private location. Low DPI needs review.

Local synthetic tests cover integrity, changes, metadata and extra files. Real client data and access controls need separate verification. Script Git blob `f6762d3342cb3b215afc579f9d45fb18567a3fa8`, test blob `792d411c9b396b51f6e6533d2013f15d2ba92c75`.
