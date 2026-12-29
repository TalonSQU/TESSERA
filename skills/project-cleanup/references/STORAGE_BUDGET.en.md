# Storage budget

[Русский — оригинал](STORAGE_BUDGET.md) | **English — translation**

Optional function `scripts/storage_budget.py:evaluate(inventory, budget_bytes)` compares a supplied PC01 schema_version=1 result with a positive integer byte budget. The budget applies only to observed logical bytes; GB = 10^9 bytes, GiB = 2^30. Do not sum overlapping scopes. OVER_BUDGET means observed bytes already exceed the budget even if PARTIAL; WITHIN_OBSERVED_SCOPE does not establish whole-project compliance; PARTIAL without excess yields UNKNOWN. Unknown size is not zero.

Measure Git, runtime, recovery, remote storage and free space/build peak separately. Do not infer physical savings from logical totals. Never delete based on this result. The function does not verify provenance, completeness or freshness. PC04 is a narrow first slice, not a retention executor.

`compare_growth(baseline, current, baseline_workload, current_workload, budget_bytes=None)` compares two PC01 observations for an explicitly identified workload. Include project scope and workload conditions in the identifier. Different identifiers or limits yield INCOMPARABLE, and PARTIAL yields UNKNOWN. OBSERVED results include logical byte and file count deltas by category. Investigate producers and causes separately. The budget applies to the current observation. Physical size and workload identity remain unverified. Size changes do not establish waste.

`review_retention(records, policies, now_seconds)` compares supplied completion times with explicit per-producer retention durations in seconds. Times use Unix seconds. Records contain object_id, producer, completed_at, active, protected, ownership_verified and recovery_verified. Active, protected and unexpired objects are retained. Expired objects receive REVIEW_EXPIRED only with supplied ownership and recovery confirmations. Unknown data yields REVIEW. The helper does not verify evidence or authorize deletion.
