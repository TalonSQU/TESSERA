# Project root policy

[Русский — оригинал](ROOT_POLICY.md) | **English — translation**

`scripts/root_policy.py:evaluate(entries, policy)` compares a supplied list of immediate root entries with project policy. Reuse existing inventory and independently check coverage, including hidden and ignored entries. PC01 private_top_level is bounded by group count and is not a complete root listing.

Policy is a dictionary keyed by exact entry name. Each row contains `class` and an `evidence` list of references. REQUIRED_ROOT and JUSTIFIED_ROOT retain verified tool requirements and usability needs, while PRIVATE retains private material. MOVE_CANDIDATE requires `consumers=VERIFIED` and a relative `destination`. REPRODUCIBLE requires producer evidence and `consumers=VERIFIED`. UNKNOWN, missing evidence and unknown consumers yield REVIEW. Move and reproducibility results remain review recommendations.

Example `evaluate(["go.mod"], {"go.mod": {"class": "REQUIRED_ROOT", "evidence": ["go module discovery"]}})`. Check nested modules, dynamic calls, CI, shortcuts and external consumers before deciding. Repeat after input changes. Preserve unique reports and update links and producer paths during any separately authorized move.

The helper does not read disk or verify evidence, completeness, freshness or recoverability. It rejects ambiguous names and stale policy keys. No result authorizes mutation.

`review_outputs(outputs, allowed)` compares supplied producer/path pairs with exact paths declared for each producer in project policy. Unknown paths, producers and collisions yield REVIEW. An explicitly justified root path may be included in policy. MATCH confirms only equality of supplied strings. Verify actual output, references and repeated workload separately. The helper performs no writes.
