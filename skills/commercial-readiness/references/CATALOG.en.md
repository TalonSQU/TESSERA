# Catalog enrichment check

[Русский — оригинал](CATALOG.md) | [English](CATALOG.en.md)

Run `python scripts/catalog_enrichment.py --input <snapshot.json>` on a supplied snapshot. Establish the SKU and variant inventory independently of the attributes being checked. Specify the snapshot date and maximum source age in days. This example uses synthetic data.

```json
{"schema_version":1,"as_of":"2026-12-28","max_age_days":30,
 "expected":[{"sku":"A","variant":"red","attributes":["material"]}],
 "attributes":[{"sku":"A","variant":"red","attribute":"material","value":"cotton","unit":null,"source":"spec-1","observed_on":"2026-12-20","verification":"VERIFIED"}],
 "images":[{"sku":"A","variant":"red","asset_id":"img-1","sha256":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","rights":"VERIFIED","rights_source":"license-1"}]}
```

Each variant requires one image record. Identifiers are case-sensitive. Values and source references are strings of up to 256 characters or null. Attribute verification accepts VERIFIED, UNKNOWN, CONFLICT, and rights accepts VERIFIED, UNKNOWN, DENIED. Dates use YYYY-MM-DD. Image SHA-256 is lowercase hexadecimal or null. Duplicate records and future observations are rejected.

Exit 0 means COMPLETE_RECORDED, 1 means INCOMPLETE_RECORDED, and 2 means invalid input. Input is limited to 64 KiB. The report includes the input SHA-256 and coverage of declared attributes and images. The script does not check image bytes, source authenticity, or publication rights. Use Real Asset Composer to verify the source image and confirm rights separately. Keep unknown attributes unpublished.

The separation of product and offer fields follows the [Merchant Listing documentation](https://developers.google.com/search/docs/appearance/structured-data/merchant-listing). The check does not guarantee search display.
