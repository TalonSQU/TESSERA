# Storage budget

[Русский — оригинал](STORAGE_BUDGET.md) | **English — translation**

Optional function `scripts/storage_budget.py:evaluate(inventory, budget_bytes)` compares a supplied PC01 schema_version=1 result with a positive integer byte budget. The budget applies only to observed logical bytes; GB = 10^9 bytes, GiB = 2^30. Do not sum overlapping scopes. OVER_BUDGET means observed bytes already exceed the budget even if PARTIAL; WITHIN_OBSERVED_SCOPE does not establish whole-project compliance; PARTIAL without excess yields UNKNOWN. Unknown size is not zero.

Measure Git, runtime, recovery, remote storage and free space/build peak separately. Do not infer physical savings from logical totals. Never delete based on this result. The function does not verify provenance, completeness or freshness. PC04 is a narrow first slice, not a retention executor.
