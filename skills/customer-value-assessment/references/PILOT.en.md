# Pilot results check

[Русский — оригинал](PILOT.md) | [English — translation](PILOT.en.md)

`python -B scripts/evaluate_pilot.py` reads up to 2 MiB of JSON from stdin.
Provide `schema_version: 1`, `plan` and `observations`. The plan requires
`workload`, `environment`, `baseline_revision`, `candidate_revision`,
`minimum_pairs`, `minimum_successful_pairs`, `max_error_rate` and `max_median_time_ratio`. The thresholds
are fractions `[numerator, denominator]`. Set thresholds and the minimum pair
count before the pilot.

Each observation contains a unique `case_id`, the same four scope fields, and
`baseline` and `candidate`. Each arm has positive integer `milliseconds` for the
full cycle and boolean `success` under the agreed criterion. The check compares
the candidate error rate and median paired candidate/baseline time ratio for
pairs successful in both arms. Different conditions or too few total or successful
pairs yield INCONCLUSIVE. GO means the supplied
thresholds were met, and NO_GO means at least one was exceeded. Exit codes 0, 1
and 2 mean GO, NO_GO/INCONCLUSIVE and invalid input respectively.
Failed pairs count towards the error rate, which counts `success=false` for the
candidate. They are excluded from timing. Set both minimums before the pilot.

At most 1000 pairs are accepted. The tool does not verify data authenticity,
representativeness, statistical confidence, monetary effect or adoption authority.
Review sampling and causality separately. Keep secrets out of identifiers.
