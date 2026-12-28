# Commercial claims and local search

[Русский — оригинал](CLAIMS.md)

For competitor comparisons define the market, date, equivalent products and terms. Record the public source, currency, delivery and limitations for each observation. Separate observations from hypotheses about success. Do not copy competitors' text or images.

For product copy list verifiable claims about price, availability, delivery and properties. Link each to a current source. Remove unsupported claims or send them for review. For local search verify the business name, address and hours with the owner. Markup must match visible content. Do not promise search display or ranking.

Reuse the Deep Research citation map for provenance and counterevidence. Independently check the full claim list and whether each source actually supports the claim. This example is synthetic.

```json
{
  "schema_version": 1,
  "as_of": "2026-12-28",
  "sources": [
    {
      "id": "s-catalog",
      "origin": "store",
      "locator": "synthetic:catalog",
      "access": "FULL",
      "observed_on": "2026-12-28"
    },
    {
      "id": "s-location",
      "origin": "store",
      "locator": "synthetic:location",
      "access": "PARTIAL",
      "observed_on": "2026-12-28"
    }
  ],
  "claims": [
    {
      "id": "price",
      "support": [
        "s-catalog"
      ],
      "counter": []
    },
    {
      "id": "delivery",
      "support": [],
      "counter": []
    },
    {
      "id": "location",
      "support": [
        "s-location"
      ],
      "counter": []
    }
  ]
}
```

Save the map and pass it to `skills/deep-research/scripts/citation_map.py` from the catalog root. The optional `--max-age-days` sets the chosen age limit. Only price has declared full support in this example. Delivery and location need verification. Map status does not establish truth.

Sources [Google LocalBusiness](https://developers.google.com/search/docs/appearance/structured-data/local-business), [structured data guidelines](https://developers.google.com/search/docs/appearance/structured-data/sd-policies), [helpful content](https://developers.google.com/search/docs/fundamentals/creating-helpful-content).
