# Order amount reconciliation

[Русский — оригинал](PRICING.md) | [English](PRICING.en.md)

Run `python scripts/pricing_integrity.py --input <quote.json>`. Supply an independently obtained catalog snapshot and the quote under review in one JSON file. All amounts are integer minor units of one currency. For RUB, 1250 means 12.50 rubles. The script does not verify exchange rates, taxes, discount authorization or snapshot authenticity.

```json
{"schema_version":1,"currency":"RUB","catalog":{"A":1250,"B":300},"lines":[{"sku":"A","quantity":2,"unit_minor":1250},{"sku":"B","quantity":1,"unit_minor":300}],"discount_minor":100,"shipping_minor":200,"total_minor":2900}
```

The example total is 1250 × 2 + 300 − 100 + 200 = 2900. SKUs must be unique in the quote. Quantities range from 1 to 1000, with up to 1000 entries each in the catalog and quote. Input is limited to 64 KiB. Currency is checked for three uppercase letters. The data provider must verify the currency and its minor-unit scale. Supply discount and shipping explicitly.

Exit codes 0, 1 and 2 mean MATCH_RECORDED, MISMATCH_RECORDED and invalid input or read error. The report includes the input SHA-256. An unknown SKU prevents total calculation. Price authenticity and discount authorization remain NOT_VERIFIED. For live checkout, recalculate prices server-side from trusted data and verify payment separately. See [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Payment_Gateway_Integration_Cheat_Sheet.html).
