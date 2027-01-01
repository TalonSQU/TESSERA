# Security policy

[Русский — основной язык](SECURITY.md) | **English — translation**

## Supported versions

<!-- tessera:support:start -->
Source version: `0.3.15`. This does not establish a published Release or a support SLA. Use an exact verified tag and check the Release and artifact evidence separately. Production profile changes, automatic activation and enforcement require separate acceptance. Unknown Git context blocks operations. See [release boundaries](docs/RELEASE_0_1_0.en.md) for historical criteria.
<!-- tessera:support:end -->

## Reporting a vulnerability

If GitHub private vulnerability reporting is enabled, use **Security → Report a vulnerability**. Otherwise, do not publish exploit details, tokens, or personal data in public issues. Contact the repository owner through an appropriate private channel.

## Trust boundaries

- `SKILL.md` is a set of instructions, not an enforcement mechanism for agent actions.
- Do not automatically trust scripts or commands provided by unknown skills.
- Inspect files and permissions before installing, especially for skills that can perform Git operations or access the network.
- Calculating a version number does not prove that tests passed, a commit or tag was created, or a release is ready.
- Do not publish secrets, private logs, authentication files, or other projects' configurations.
