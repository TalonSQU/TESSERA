# Public observation pilot

[Русский — оригинал](PUBLIC_OBSERVATION_PILOT.md) | **English — translation**

The `public-observation-pilot.yml` workflow checks anonymous metadata and
exact-SHA reads for TESSERA on same-repository PRs changing the adapter or
workflow. Manual runs use main. Checkout does not persist credentials and no
token is passed to the adapter. The pilot does not inspect skill contents or
verify license, security or adoption authority.

On failure, inspect the fixed reason code in the job. Anonymous GitHub limits
can depend on the runner address. Respect reset/retry-after without bypassing
limits. Success applies to the observed SHA and time. Local tests use synthetic
responses and do not establish network access.
