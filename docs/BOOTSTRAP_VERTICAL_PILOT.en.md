# Bootstrap vertical pilot

[Русский — оригинал](BOOTSTRAP_VERTICAL_PILOT.md) | **English — translation**

For #163, `tests/test_bootstrap_vertical.py` uses a fixed synthetic artifact
owned by the repository. The existing create_plan validates the plan and
supplied byte fingerprint. The test writes only this artifact into a new
temporary directory, checks its bytes, runs Python in isolated mode and checks
the result. It also checks rejection of an existing target and a changed pinned
plan. The temporary directory is removed after the test.

The planner remains read-only. The test harness writes within its own temporary
area. This pilot creates no user project, publishes no data and does not verify
a real GitHub, hybrid or Windows scenario. Native acceptance, design, VITRA and
handoff to a real participant remain separate checks.
