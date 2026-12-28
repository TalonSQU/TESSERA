# Commercial Readiness

[Русский — оригинал](../SKILL.md) | [English](SKILL.en.md)

## Purpose

Evaluate commercial readiness, marketing content pipeline evidence, sales funnel analytics, revenue optimization scenarios and business process automation plans. Use declared inputs and permissions. Do not execute actions or publish.

1. Define the store, market, currency, sales channel and authorized sources. Establish the snapshot and expected checks independently of the results.
2. Gather evidence for availability, product attributes, current prices, delivery, returns, contacts and order handoff. Mark unknowns separately.
3. For supplied JSON run `python scripts/check_readiness.py --input <snapshot.json>`. See [CHECK](CHECK.en.md). The check assesses declared evidence only.
4. Test the buyer journey and negative cases in an authorized test environment. Reuse Design Direction, Project Audit and Customer Value Assessment where applicable.
5. Report prioritized findings with evidence, consequence, fix and recheck. Never invent sales, prices or guarantees. Real payments and publication require separate permission.

For amount reconciliation use `scripts/pricing_integrity.py` with separate catalog and order snapshots. See [PRICING](PRICING.en.md) for the contract and limits. Matching amounts do not authenticate prices or authorize discounts.

For recorded checkout scenarios use `scripts/checkout_assurance.py` and [CHECKOUT](CHECKOUT.en.md). Specify the exact application revision. Reuse FlowParity and project tests for the full journey. Records do not prove execution.

For a synthetic journey example see [JOURNEY](JOURNEY.en.md). Validate the FlowParity contract and separately confirm execution in the application.

For declared conversion comparisons use `scripts/conversion_snapshot.py` and [CONVERSION](CONVERSION.en.md). Check cohort comparability and do not infer causality from rate differences.

For competitor observations, local search and commercial copy use [CLAIMS](CLAIMS.en.md) and the existing Deep Research citation map.

For catalog enrichment, compare attributes and image rights against an independent variant inventory with `scripts/catalog_enrichment.py`. See [CATALOG](CATALOG.en.md).

For commercial content preparation, check recorded stages with `scripts/marketing_content_pipeline.py` and [PIPELINE](PIPELINE.en.md). The check never publishes.

For declared cohort revenue and contribution use `scripts/revenue_snapshot.py` and [REVENUE](REVENUE.en.md). Check refunds, costs and comparability separately.

For multi-stage sales funnels use `scripts/sales_funnel.py` and [SALES_FUNNEL](SALES_FUNNEL.en.md). Check units, stage definitions, period and follow-up. Rate differences do not establish causal effects.

For revenue scenarios use `scripts/revenue_scenarios.py` and [REVENUE_SCENARIOS](REVENUE_SCENARIOS.en.md). Check demand and capacity constraints and unit-cost assumptions.

For commercial process automation, specify each step's input, owner, transition, output and failure. Check the links with FlowParity when available. For external integrations use Integration Operations and independent readback. Never automatically repeat a write after an uncertain response. If those skills are unavailable, check the same conditions with the project's tests.

For a preliminary check of a declared plan use `scripts/process_automation.py` and [PROCESS_AUTOMATION](PROCESS_AUTOMATION.en.md). The check does not execute actions or grant permission.
