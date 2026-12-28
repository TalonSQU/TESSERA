# Revenue optimization scenarios

[Русский — оригинал](REVENUE_SCENARIOS.md)

First identify the objective, decision owner, demand and capacity constraints. Use [revenue comparison](REVENUE.en.md) for actual sales and Customer Value Assessment for cash flow and payback. This calculation compares explicitly supplied scenarios for one period.

Pass JSON to stdin of `python -B scripts/revenue_scenarios.py` from the skill directory. All scenarios share a currency, unit and period `[start, end)`. `price_minor` is net price per unit after discounts and expected refunds, excluding tax and shipping. `variable_minor` is the corresponding variable cost per unit. `fixed_minor` is all relevant fixed cost for the scenario during the period. Avoid double counting. Use integer minor currency units.

For each scenario provide volume `units`, demand limit `demand_units`, capacity limit `capacity_units` and `source`. Use `null` for unknown values. Check sources and assumptions separately. The model does not estimate demand elasticity.

For sensitivity analysis supply several justified scenarios. Change one parameter at a time, then test combined adverse changes in price, volume and costs. Comparisons show consequences of the supplied conditions.

Net revenue is volume times price. Contribution is volume times the difference between price and variable cost. Operating result is contribution less fixed costs. Deltas use the baseline. `match_baseline_units` is the minimum whole volume needed to match the baseline operating result at the scenario's constant unit economics. Check `threshold_status` and `feasibility`. Nonpositive unit contribution may make the target unreachable. Unknown limits do not establish feasibility.

Exit 0 means calculation from declared inputs, including `PARTIAL_INPUTS`. Exit 2 means invalid input. Limits are 64 KiB, 1–16 scenarios, 10⁹ units and 10¹² minor currency units per input value. Results do not establish causality, actual demand or profit. Check demand, refunds, costs and causal effects in a separate pilot. Avoid automatically selecting a winner.

The synthetic example and negative cases are tested in `tests/test_revenue_scenarios.py`. Real sales and client activation require separate evidence.

```json
{
  "schema_version": 1,
  "currency": "RUB",
  "unit": "ORDER",
  "period": {
    "start": "2026-01-01",
    "end": "2026-02-01"
  },
  "baseline": {
    "id": "base",
    "units": 100,
    "price_minor": 1000,
    "variable_minor": 600,
    "fixed_minor": 5000,
    "demand_units": 120,
    "capacity_units": 150,
    "source": "synthetic-base"
  },
  "scenarios": [
    {
      "id": "price-test",
      "units": 90,
      "price_minor": 1200,
      "variable_minor": 600,
      "fixed_minor": 5000,
      "demand_units": 120,
      "capacity_units": 150,
      "source": "synthetic-test"
    }
  ]
}
```
