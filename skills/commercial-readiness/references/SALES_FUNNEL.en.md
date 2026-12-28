# Sales funnel analytics

[Русский — оригинал](SALES_FUNNEL.md)

Identify the decision, metric owner and authorized sources. Use Project Audit to check data provenance and completeness, and Customer Value Assessment to assess financial effects. A separate [conversion calculation](CONVERSION.en.md) covers sessions and users.

For two cohorts specify the unit `LEAD`, `OPPORTUNITY` or `ACCOUNT`, segment, cohort entry period `[start, end)`, equal follow-up duration `window_days` and attribution model. Each stage contains an ID, definition ID and count of unique units that reached preceding stages in order. Deduplicate repeated events first. Give a source for each cohort. Check follow-up completeness separately.

Run `python -B scripts/sales_funnel.py` from the skill directory and pass JSON through stdin. The synthetic example below has three stages. For a saved file in PowerShell, pass the bytes without re-encoding with `python -B -c "import subprocess,sys; f=open('snapshot.json','rb'); sys.exit(subprocess.call([sys.executable,'-B','scripts/sales_funnel.py'],stdin=f))"`.

Periods, units, segments, follow-up, attribution and ordered definitions must match. `NOT_COMPARABLE` contains no comparisons when they differ. Use `null` for an unknown count and the result is `INCOMPLETE`. Zero remains zero, and a rate with a zero denominator is `null`. Counts must be nonnegative and nonincreasing. Overall rates use the first stage, and step rates use the preceding stage. Percentage-point differences are calculated before rounding.

Exit 0 means the declared input was evaluated, including incomplete or incomparable data. Exit 2 means invalid format or values. Limits are 1 MiB, 2–12 stages, 10¹² units and 1–365 follow-up days. Sources and definitions are caller declarations. The script does not verify deduplication, group independence, statistical significance, causality or profit. Check assignment, missing data, sample size and uncertainty separately before claiming an effect.

Skill self-testing uses the synthetic example and negative tests in `tests/test_sales_funnel.py`. Real sales and client activation require separate evidence.

```json
{
  "schema_version": 1,
  "baseline": {
    "unit": "LEAD",
    "segment": "retail",
    "period": {
      "start": "2026-01-01",
      "end": "2026-02-01"
    },
    "window_days": 30,
    "attribution": "first-touch",
    "source": "synthetic-base",
    "stages": [
      {
        "id": "lead",
        "definition": "lead-created",
        "count": 100
      },
      {
        "id": "qualified",
        "definition": "sales-qualified",
        "count": 40
      },
      {
        "id": "won",
        "definition": "closed-won",
        "count": 10
      }
    ]
  },
  "variant": {
    "unit": "LEAD",
    "segment": "retail",
    "period": {
      "start": "2026-01-01",
      "end": "2026-02-01"
    },
    "window_days": 30,
    "attribution": "first-touch",
    "source": "synthetic-variant",
    "stages": [
      {
        "id": "lead",
        "definition": "lead-created",
        "count": 100
      },
      {
        "id": "qualified",
        "definition": "sales-qualified",
        "count": 50
      },
      {
        "id": "won",
        "definition": "closed-won",
        "count": 15
      }
    ]
  }
}
```
