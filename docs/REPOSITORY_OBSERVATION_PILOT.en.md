# Two GitHub observation example

[Русский — оригинал](REPOSITORY_OBSERVATION_PILOT.md) | **English — translation**

On 31 December 2026 at 03:31 UTC, two consecutive reads of public TESSERA were made through the connected GitHub tool. Only fields required by `task_snapshot.scan` were retained, without issue bodies, participant names or tokens. Both observations identify main `dc90b5a69119aec152512233624afdbea451f3ac`. Each contains 23 open items and zero PRs. Counts apply to the observation time.

The [snapshots](../tests/fixtures/tessera-20261231-observations.json) are replayed by `tests/test_repository_observation_pilot.py`. LF-normalized file SHA-256 is `3223c7d6243c7338b0dad0a6740902605146fc8078833ca17d3f4070c62dc36b`. The test checks structure, matching projections and rejection of a changed head.

The route was the GitHub connector, not a native gh run of `github_observation.collect_cli`. Matching reads do not prove atomicity, authority or absence of later changes. Task assignments and the planning cycle are outside this example. Reobserve before acting.
