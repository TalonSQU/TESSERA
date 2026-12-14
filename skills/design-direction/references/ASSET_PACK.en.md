# Design Asset Pack — narrow DRAFT profile

[Русский — оригинал](ASSET_PACK.md) | **English — translation**

Issue #187. Not a new design or evidence system: an optional local Design Direction helper for a verifiable archive of existing PNG files and a generated index. Only use within an authorized stable scope, with trusted parent directories and no concurrent writers. Does not create images, execute HTML, extract ZIP files, establish visual approval, rights, provenance, full coverage or release readiness. Does not impose a GUI on CLI/library projects. Keep other formats and masters separately using the project's existing tools; this profile is not a full handoff.

## Input and invocation

Record the scope separately before building: exact project, SHA-256 of a defined source snapshot, applicable state/theme IDs and pixel dimensions. External scope specifies inventory but does not authenticate the source. Example structure, synthetic 1×1 fixture only:

```json
{"schema_version":1,"project":"example","source_fingerprint":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","variants":[{"id":"one","category":"screen","theme":"dark","state":"default","width":1,"height":1}]}
```

Save scope.json and actual authorized PNG files in a separate images folder (`one.png` maps to ID one). Choose a new absent archive path. CLI from the installed skill root:

```text
python -B scripts/asset_pack.py build --scope scope.json --images images --archive new.zip
python -B scripts/asset_pack.py verify --scope scope.json --archive new.zip
```

For prior recorded identity, use `verify --expect-sha256` with an independently trusted lowercase 64-hex digest. Do not obtain the expected digest from the archive being checked. Without it: NOT_SUPPLIED; matching: MATCH_RECORDED, authority NOT_VERIFIED. Exit 0 means structural verification, 2 refusal. Always DRAFT; release_authorized false. Gallery is generated static HTML, visual review separate. No external downloads.

## Boundaries

Up to 64 variants, 16 MiB ZIP, 4 MiB/member, 256 KiB scope, 4096 pixels per axis and 4,194,304 pixels per variant, 32,000,000 total. Only noninterlaced RGB/RGBA 8-bit PNG without ancillary chunks; CRC, ordering, bounded inflated stream and filter checks. Not a universal PNG decoder or steganography defense. ZIP_STORED, fixed time and attributes, exact member set, canonical byte comparison; no arbitrary gallery. Do not automatically increase limits or modify archive during verification. Ordinary single-hardlink files and static ancestor/symlink/reparse checks; not a sandbox or defense against races, mount aliases, all NTFS features, power loss or a privileged adversary. Exclusive output is read back; interruption may leave a new partial file. Keep originals and prior archive, do not delete them. Evidence Core/FlowParity separately; structural PASS does not mean full readiness.

Sources: [PNG](https://www.w3.org/TR/2025/REC-png-3-20250624/), [zipfile](https://docs.python.org/3.13/library/zipfile.html), [Reparse Points](https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points). Local V2 pilot 36 tests; full CI and native acceptance of this change pending. Do not install in the working profile before acceptance.
