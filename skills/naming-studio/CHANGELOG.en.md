# Naming Studio changelog

[Русский — оригинал](CHANGELOG.md) | **English — translation**

## 0.0.3

- Added a repository catalog handoff test. Standalone runs skip it without a catalog.

## 0.0.2 — Added naming handoff reconciliation

- Bound the reported decision to the exact target and identifiers. Authority remains unverified. #182

## 0.0.1 — Added a naming foundation

- NS01–NS06: portable workflow and narrow checks of proposed portable IDs and normalized matches against a supplied snapshot. 10 prepared test methods. CI and actual client/legal acceptance pending. #182 #183.

- Targeted Linux fixture: 10/10 PASS, Python 3.13.5, 5.255 s; exact source/test Git blobs matched. Actual CLI against nine registered skills from CATALOG.json and README.md at exact main d4e30a4c5b01095bcf716c6fc543df94fd81f085: naming-studio exit 0, existing project-bootstrap exit 1 with matching ID and display name. Current catalog scope only, not external availability or write authorization. Windows, full CI, native and real branding NOT_VERIFIED.
