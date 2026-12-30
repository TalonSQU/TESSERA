# CI customer-value pilot

[Русский — оригинал](CUSTOMER_VALUE_PILOT.md) | **English — translation**

Scope is public TESSERA checks. The goal is to identify missing inputs for valuing automation. The [data](customer-value-pilot.json) contains GitHub Actions observations and a scenario with unknown financial and labor inputs.

| Main CI | Windows skill, s | History shards, s | Job span, s |
| --- | ---: | --- | ---: |
| [52644144891](https://github.com/TalonSQU/TESSERA/actions/runs/52644144891) | 247 | 492, 612, 644, 665 | 730 |
| [52648397132](https://github.com/TalonSQU/TESSERA/actions/runs/52648397132) | 272 | 389, 444, 487, 624 | 691 |
| [52654397768](https://github.com/TalonSQU/TESSERA/actions/runs/52654397768) | 270 | 380, 446, 456, 484 | 566 |

Fact — timestamps came from `started_at` and `completed_at` in the GitHub Actions jobs API. Span is the last completion minus the first start, excluding the initial queue. Each run had 15 of 15 successful jobs on attempt 1. These observations do not measure operator labor, costs or equivalent workloads. Revisions and history differ. The median span across three runs is 691 s. Human time savings and causal speedup remain unverified.

Extract the one-month illustrative scenario and run the calculator

```bash
python -c "import json; print(json.dumps(json.load(open('docs/customer-value-pilot.json', encoding='utf-8'))['scenario']))" | python -B skills/customer-value-assessment/scripts/calculate_value.py
```

RUB sets the model scale and no actual amounts are known. The expected result is INSUFFICIENT_DATA, financial=null, freed_minutes=null. This tests refusal to calculate from unknown inputs. A business decision needs a comparable manual end-to-end baseline, volume, quality and rework, actual expenses and a mechanism for realizing benefits. ROI and payback remain unknown. Client acceptance remains separate.
