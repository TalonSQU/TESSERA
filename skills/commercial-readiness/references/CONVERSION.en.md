# Conversion comparison

[Русский — оригинал](CONVERSION.md)

Compare two declared cohorts over one period and segment. Each stage counts distinct sessions or users reaching that stage in order. Cohorts must share definitions, selection rules, observation window and nested stages. Aggregate repeated events first. The script does not verify these assumptions.

Pass JSON on stdin from the skill directory

```json
{
  "schema_version": 1,
  "period": {"start": "2026-01-01", "end": "2026-02-01"},
  "unit": "SESSION",
  "segment": "synthetic",
  "stages": ["visit", "cart", "order"],
  "cohorts": {
    "baseline": {"counts": [100, 40, 10], "evidence_ref": "synthetic:baseline"},
    "variant": {"counts": [100, 50, 15], "evidence_ref": "synthetic:variant"}
  }
}
```

`python -B scripts/conversion_snapshot.py < snapshot.json`

The period includes start and excludes end. Units are SESSION and USER, with 2–12 unique stages and nonnegative integer counts up to 10¹². Counts must not increase. Overall rate uses the first stage, and step rate uses the preceding stage. Differences are percentage points computed before rounding. A zero denominator yields null. Exit 0 means calculation from declared data, and 2 means invalid input.

Check provenance, deduplication, comparability, missing data and traffic allocation. For experiments separately check assignment, sample ratio mismatch, sample size and uncertainty. A rate difference alone does not establish causality or profit. The script does not calculate significance or verify sources.

Sources [Google Analytics session definitions](https://support.google.com/analytics/answer/9191807) and [Microsoft Research on A/B data quality](https://www.microsoft.com/en-us/research/articles/data-quality-fundamental-building-blocks-for-trustworthy-a-b-testing-analysis/?lang=ja). The example is synthetic.
