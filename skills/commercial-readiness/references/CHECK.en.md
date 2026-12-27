# Check contract

[Русский — оригинал](CHECK.md) | [English](CHECK.en.md)

Supply JSON with schema_version 1, snapshot and checks. Check keys are catalog, pricing, checkout, delivery, returns and contact. Each entry contains result (PASS, FAIL or UNKNOWN) and evidence (a reference to checked evidence without secrets).

Missing entries and empty evidence yield NOT_VERIFIED. Exit codes 0, 1 and 2 mean PASS_RECORDED, FAIL_RECORDED and NOT_VERIFIED or invalid input. The hash binds the result to input without authenticating evidence. Verify completeness and freshness independently.
