# Storage budget

[Русский — оригинал](STORAGE_BUDGET.md) | **English — translation**

Optional function `scripts/storage_budget.py:evaluate(inventory, budget_bytes)` compares a supplied PC01 schema_version=1 result with a positive integer byte budget. The budget applies only to observed logical bytes; GB = 10^9 bytes, GiB = 2^30. Do not sum overlapping scopes. OVER_BUDGET means observed bytes already exceed the budget even if PARTIAL; WITHIN_OBSERVED_SCOPE does not establish whole-project compliance; PARTIAL without excess yields UNKNOWN. Unknown size is not zero.

Measure Git, runtime, recovery, remote storage and free space/build peak separately. Do not infer physical savings from logical totals. Never delete based on this result. The function does not verify provenance, completeness or freshness. PC04 is a narrow first slice, not a retention executor.

`compare_growth(baseline, current, baseline_workload, current_workload, budget_bytes=None)` compares two PC01 observations for an explicitly identified workload. Include project scope and workload conditions in the identifier. Different identifiers or limits yield INCOMPARABLE, and PARTIAL yields UNKNOWN. OBSERVED results include logical byte and file count deltas by category. Investigate producers and causes separately. The budget applies to the current observation. Physical size and workload identity remain unverified. Size changes do not establish waste.

`review_retention(records, policies, now_seconds)` compares supplied completion times with explicit per-producer retention durations in seconds. Times use Unix seconds. Records contain object_id, producer, completed_at, active, protected, ownership_verified and recovery_verified. Active, protected and unexpired objects are retained. Expired objects receive REVIEW_EXPIRED only with supplied ownership and recovery confirmations. Unknown data yields REVIEW. The helper does not verify evidence or authorize deletion.
## Virtual disk dependency review

`python -B scripts/hyperv_dependencies.py` reads up to 4 MiB of JSON from stdin. Schema 1 contains `disks` (id, kind, parent), `consumers` (id, kind, parent, disks) and `coverage` with hosts, checkpoints, external_consumers, unregistered_configs and disks. IDs are local ASCII pseudonyms without paths. Disk kind is BASE, DIFFERENCING or UNKNOWN, and parent is an ID or null. Consumer kind is VM, CHECKPOINT, EXTERNAL or UNREGISTERED. A checkpoint parent identifies a VM or earlier checkpoint. Consumer disks are a list of IDs, with null for unknown membership. In coverage, true is the provider's claim of complete scope, while false/null means incomplete or unknown.

The review retains attached disks and all ancestors. With incomplete information, other disks receive UNKNOWN. Even a complete supplied graph assigns unreferenced disks REVIEW_UNREFERENCED. Cycles, duplicates and invalid records are rejected. Limits are 4096 disks, 4096 consumers and 65536 attachments. The result does not verify live inventory, external consumers, deletion authority or physical reclaimable bytes.

Check Hyper-V availability and permissions separately. [Get-VMHardDiskDrive](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vmharddiskdrive), [Get-VMSnapshot](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vmsnapshot) and [Get-VHD](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vhd) provide attachment, checkpoint and parent information. Account for unregistered configurations and external consumers. Access errors or incomplete inventories prevent conclusions about absent references. Checked 2026-12-29.

## Staging budget

`review_staging_budget(free_bytes, reserve_bytes, additional_peak_bytes)` compares observed free space with the reserve and estimated additional peak from the current point. Before staging, account for simultaneous archive, restored data, temporary files and recovery checks. During work, measure free space again and estimate only the remaining additional allocation. UNKNOWN and INSUFFICIENT require stopping before the next allocation. ESTIMATED_FIT remains an estimate. Sparse files, quotas and concurrent activity can change the actual peak. The function neither reserves space nor authorizes writes.

`space_observation(logical_bytes, allocated_bytes, free_before, free_after)` keeps logical and allocated bytes separate from the observed free-space delta. Unknown values remain null. The delta can be negative and does not establish causality. Reclaimable bytes remain unknown.

## Producer run markers

`scripts/producer_run.py create --root <directory> --owner <id> --producer <id>` creates a unique directory with owner.json, stdout.log and stderr.log. The `--disposable` option explicitly records owner intent. Use a selected private ordinary directory without concurrent path replacement. Redirect producer output into the new files without overwriting unrelated data.

After completion, the producer may call `complete` with the same root, owner, producer and `--run-id`. This creates completed.json without overwriting. Partial artifacts remain on failure. Markers are provider assertions. They do not prove process inactivity, ownership, recovery completeness or deletion authority. Check those facts and the retention policy separately. There is no automatic cleanup.
