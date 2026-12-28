# Revenue and contribution comparison

[Русский — оригинал](REVENUE.md) | [English](REVENUE.en.md)

Pass JSON to stdin of `python -B scripts/revenue_snapshot.py`. Use two comparable cohorts for one period and currency. Amounts are integer minor units. The example uses synthetic data.

```json
{"schema_version":1,"currency":"RUB","period":{"start":"2026-01-01","end":"2026-02-01"},
 "cohorts":{
   "baseline":{"orders":10,"gross_minor":10000,"refund_minor":1000,"variable_cost_minor":5000,"source":"synthetic-base"},
   "variant":{"orders":12,"gross_minor":12000,"refund_minor":1000,"variable_cost_minor":6000,"source":"synthetic-variant"}}}
```

The start is inclusive and the end exclusive. Gross means sales after discounts, excluding tax and shipping, before refunds. Attribute refunds to the same orders and compare cohorts with equal observation windows. Include corresponding variable costs and refund adjustments without double counting. Pass null for unknown costs.

Net sales equal gross less refunds. Contribution equals net sales less variable costs. Negative contribution is valid. Net sales per order is an exact fraction and is null for zero orders. Unknown contribution and its delta remain null. Exit 0 means calculation from declared data, 2 means invalid input. The limit is 64 KiB.

Differences depend on cohort size and mix. Check sources, comparability, costs and refunds. Causal claims require a separate experiment design. Use Customer Value Assessment for TCO and ROI. [Google Analytics](https://developers.google.com/analytics/devguides/collection/ga4/ecommerce) distinguishes purchases and refunds. This check does not verify accounting data or impact.
