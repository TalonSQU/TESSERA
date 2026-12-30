# Create-only file plan check

[Русский — оригинал](CREATE_PLAN.md) | **English — translation**

Optional `python -B scripts/create_plan.py` reads one UTF-8 JSON from stdin (up to 256 KiB), does not read the project's filesystem, create files, use the network or run commands. Input is a trusted supplied snapshot and plan, not a source of authority.

```json
{"schema_version":1,"mode":"NEW","snapshot_complete":true,"existing":[],"create":["README.md","src/app.py"]}
```

NEW requires an observed empty root before initialization; EXTENSION requires a separately authorized extension and complete observation of the scope. Include all existing files, directories, hidden/ignored entries and links using exact relative paths; existing entries are objects {"path":"src","kind":"dir"} with kind=file/dir/other. other means unknown type, link, junction, gitlink or opaque .git metadata (root .git is allowed only as other). Each existing entry's parent must be explicitly present as dir. Do not traverse links or .git. If the snapshot is incomplete or unsupported, BLOCKED; do not conceal paths to pass.

Only portable ASCII components [A-Za-z0-9._-] are supported, up to 64 components, 128 characters per component, 512 per path, 4096 existing entries and 256 planned files. Absolute and backslash paths, empty components, . and .., trailing dot, Windows device stems and .git in targets are rejected. Reject case-insensitive aliases, duplicate targets, existing target/descendant, file/other parent and conflicting planned file/descendant. An existing directory is allowed only as an exact parent. Refusal on Unicode or unsupported scope does not prove danger; use manual review without automatically widening scope.

Exit 0 NO_COLLISION_IN_SUPPLIED_SNAPSHOT means no identified collision in the supplied records. Exit 2 BLOCKED with a fixed reason and no names echoed. Always authorization_granted=false, live_state=NOT_VERIFIED, execution=NOT_RUN. snapshot_complete is a supplier assertion, not a verified fact; before writing independently recheck scope, rights, parents, contents and no-clobber operation. Do not transfer a result to a changed tree. Does not replace ScopeAnchor or existing audit/Git inspection.

Self-use: apply to the next authorized new TESSERA component; do not add automatic writes for the sake of testing. Test scenarios use temporary empty roots and fixed synthetic code; tests verify useful CLI output and safely escaped static HTML. They do not prove client activation, authority, concurrent filesystem safety or a complete web UI.

Compared [Copier](https://copier.readthedocs.io/en/stable/configuring/) and [Cookiecutter](https://cookiecutter.readthedocs.io/en/stable/advanced/hooks.html): templates can run tasks/hooks; for the minimal foundation choose an explicit plan check without a template engine. No speed superiority claimed without measurements.

## Compare the plan before handoff

A successful check returns `snapshot_sha256` and `plan_sha256`. The first
covers the mode and sorted path/type entries. The second also covers the
order of creation paths. Hashes use compact JSON with sorted keys and ASCII
escaping. Obtain a fresh authorized snapshot before handoff and pass the
previous hash to `python -B scripts/create_plan.py --expect-plan-sha256 <sha256>`.
A mismatch returns PLAN_CHANGED. The hashes exclude file contents and do not
authenticate the snapshot or authorize writes.

## Optional supplied artifact bytes

An optional `artifacts` object maps each exact create path to canonical base64
bytes. The set must match `create` exactly. Each decoded artifact is limited
to 64 KiB and the entire input remains limited to 256 KiB. When supplied,
the plan fingerprint also binds ordered paths, byte sizes and SHA-256 digests.
Changing or omitting the artifacts changes the plan fingerprint. Output does
not include contents. This verifies supplied bytes only, with no filesystem
comparison or authorization to write.

[Python base64](https://docs.python.org/3/library/base64.html) documents strict
alphabet validation with validate. The tool also re-encodes the bytes to
require one canonical representation.
