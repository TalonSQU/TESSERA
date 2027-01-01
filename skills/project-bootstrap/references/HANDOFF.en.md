# Project handoff check

[Русский — оригинал](HANDOFF.md) | [English — translation](HANDOFF.en.md)

`python -B scripts/check_handoff.py` accepts up to 256 KiB of JSON on stdin.
Provide `schema_version` 1, `source_commit` (full Git SHA), `version`
(for example `0.0.0`), a relative `entrypoint`, and `evidence` with two
records, `RUN` and `TEST`. Each record contains `kind`, the same
`source_commit`, integer `exit_code` 0, `sha256`, and nonempty `bytes_base64`
of command output. Each output is limited to 64 KiB. The hash is checked against
the decoded bytes.
Null SHAs and reused output bytes are rejected. Different bytes alone do not
prove that commands ran independently.

Exit 0 means SUPPLIED_HANDOFF_MATCH for the supplied data. Exit 2 reports
BLOCKED and a reason. The tool does not run the project or verify the entrypoint,
source authenticity or command execution. Production readiness remains false.
Provide commands, decisions, limitations and the next task separately. Keep
secrets out of command output.
