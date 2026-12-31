# Monthly value model

[Русский — оригинал](VALUE_MODEL.md) | **English — translation**

One UTF-8 JSON document from stdin, ≤2 MiB:

```bash
python -B scripts/calculate_value.py < scenario.json
```

Exact fields: schema_version=1, currency (three uppercase ASCII letters, supplier verifies code/scale), minor_unit_exponent (0–4), cashflow_complete (boolean), opening_costs (list), months (1–120 consecutive months starting at 1). All money is integer minor units of one currency, never float; do not mix currencies. RUB exponent=2, 5000000 = 50000.00 RUB. Use exact integer arithmetic in downstream consumers as well, not IEEE-754 floats.

Every cash item: effect_id (1–64 ASCII letters/digits/_.-, starting with letter/digit), kind, amount_minor (0..10^15 or null), basis=MEASURED|ASSUMPTION|UNKNOWN, evidence_ref (1–256 printable characters). UNKNOWN requires null; other bases require a value. Use refs/IDs rather than private documents or secrets. Up to 64 items per list. Case-insensitive IDs are unique in opening and within each month across both benefits and costs; opening IDs cannot recur in months. IDs may repeat across months for recurring flows; different IDs/periods describing the same effect require semantic review. Empty lists with cashflow_complete=true explicitly assert no applicable entries, not missing data.

Benefit kinds: cash_saving, avoided_hiring, incremental_contribution, other_cash_benefit. Cost kinds: implementation, labor, license, infrastructure, data, training, quality, security, maintenance, other_cost. Cash effects must be incremental against the agreed baseline; adverse effects are costs. Never count revenue as contribution or monetize time without a supported mechanism; allocate capacity without double-counting. Opening is upfront costs only at time 0.

Each month: month, volume, affected, before_minutes, after_minutes, capacity_basis, capacity_evidence_ref, benefits, costs. Four capacity numbers are integers 0..10^9 or null; affected≤volume. UNKNOWN if any null. Before/after are full-cycle minutes per affected task including human review and rework, not model time alone. Freed minutes = affected × (before − after), may be negative. No automatic monetization. Unknown capacity makes aggregate capacity null; financial arithmetic is independent.

## Output

CALCULATED/exit 0 means an arithmetically complete supplied scenario, not verified benefit; INSUFFICIENT_DATA/exit 1 means unknown capacity and/or cash membership; BLOCKED/exit 2 means invalid input, including duplicate JSON keys. Unknown cash item or cashflow_complete=false makes financial summary and every monthly cash field null, not partial sums as TCO. assumption_present reflects declared assumptions. Always evidence_authenticity and overlap_review NOT_VERIFIED, decision_authorized=false. No raw evidence refs in output.

TCO = opening + sum monthly costs; cash benefit = sum benefits; net = benefit − TCO; ROI% = 100×net/TCO (exact numerator/denominator, null if TCO=0). cumulative_minor starts at minus opening. Payback_month is first nonnegative month-end after first observed negative balance (including time 0); sustained_payback_month is first after last deficit if final balance is nonnegative. NO_OBSERVED_DEFICIT does not mean demonstrated payback; NOT_REACHED means no crossing. Only month-end balances observed, not intramonth dates. Break-even benefits = TCO; shortfall = max(0,TCO−benefits); max break-even TCO = benefits if unchanged. Undiscounted scenario; NPV, tax, rates, minimum volume and cross-scenario optimization require separate models and are not implied by these thresholds.

Control: 12 months, 100 tasks/month, 480→60 min, 100 affected. 700 h/month, 8400 h in horizon. Only when the absence of cash benefits is established may benefits be set to zero regardless of minutes; lack of verification or unknown cash input is not zero. With 50000 RUB avoided costs/month, 120000 RUB upfront and 20000 RUB/month: 600000 RUB benefits, TCO=360000 RUB, net=240000 RUB, ROI=200/3%, payback month 4. Synthetic, not a forecast. Repeat the model with justified inputs; sources, sample, demand, quality and actual costs require pilot verification.

## Scenarios and volume

`compare_scenarios({name: document})` calculates up to 16 supplied scenarios with the same currency, scale and month count. For sensitivity, vary justified volume, price, quality, adoption and benefit realization inputs. Unknown values remain unknown.

`linear_break_even(fixed_cost_minor, benefit_per_unit_minor, cost_per_unit_minor)` computes the minimum integer volume covering fixed costs at a constant cash margin. Use one currency and period. With nonpositive margin and positive fixed costs the threshold is unreachable. Zero fixed costs give a zero balance at zero volume. Seasonality, stepped costs and demand constraints require separate monthly analysis.

## Basis

[HM Treasury Green Book 2026](https://www.gov.uk/government/publications/the-green-book--2/the-green-book-2026) — separate monetary/nonmonetary appraisal, baseline, scenarios and sensitivity; [GAO-20-195G](https://www.gao.gov/products/gao-20-195g) — transparent life-cycle cost estimates. Adapt principles, not government rates or mandates; do not equate social CBA with private ROI. Reviewed 2026-12-17. Existing Deep Research, Quality Card and Skill Lift support evidence, not cash-flow calculation. #139 #183.

## Comparing scenarios and break-even volume

Use `--compare-scenarios` with a JSON object mapping scenario names to monthly
documents. Currency, scale and horizon must match. Any incomplete scenario
returns exit 1. Invalid input returns exit 2.

Use `--linear-break-even` with
`{"schema_version":1,"currency":"RUB","minor_unit_exponent":2,"fixed_cost_minor":101,"benefit_per_unit_minor":30,"cost_per_unit_minor":10}`.
The example requires 6 units because the unit margin is 20 and the fixed cost
is 101. This undiscounted linear model assumes constant per-unit amounts.
Unknown inputs return exit 1. A nonpositive margin with positive fixed cost is
UNREACHABLE. Zero fixed cost is reached at zero units, with no promise of
positive margin at higher volume. The result grants no decision authority.


## Incremental contribution

The --incremental-contribution mode reads a separate JSON document with
schema_version=1, currency, minor_unit_exponent, period, unit, capacity, demand
and margin_per_unit_minor. The last three fields contain value, basis
(MEASURED, ASSUMPTION or UNKNOWN) and evidence_ref. Capacity and incremental
demand use the same unit and period. Units equal the smaller of capacity and
demand. Contribution equals units times unit margin after variable costs.
Negative margins retain their sign. Unknown inputs produce INSUFFICIENT_DATA.
The calculation does not post cash flows or verify demand. Check for double
counting when transferring results into a scenario.

## Solution price ceiling

For `--price-ceiling`, supply an object with `scenario` (the usual monthly
document) and `cost_effect_id` (the solution price ID, e.g. `setup`). Use
one cost kind and one ID for all payments for the solution. IDs are matched
case-insensitively. A missing cost, multiple cost kinds under this ID or
reuse as a benefit ID produces BLOCKED.

The model replaces all selected payments with one unknown total over the
horizon. Check the number of replaced rows in `price_entries`. Their amounts
may be UNKNOWN. Set `cashflow_complete=true` only with a complete cash flow
inventory. Incomplete inventories, other unknown amounts or unknown capacity
produce INSUFFICIENT_DATA. The assumption flag covers remaining inputs.

Holding benefits and other costs constant, `max_total_price_minor` equals
total benefits over the horizon minus `other_costs_minor`. Zero is valid.
A deficit even at zero price produces UNREACHABLE and a null ceiling.
In the control example the upfront implementation ceiling is 600000 − 240000 =
360000 RUB. Increasing the price by one kopeck produces a one-kopeck loss.
For recurring payments the ceiling covers the entire term. Check the payment
schedule and interim deficits separately in the original model.
