# Name shortlist screening

[Русский — оригинал](NAME_SCREEN.md) | **English — translation**

The helper reads one UTF-8 JSON document from stdin, up to 1 MiB. Command for trusted local input:

```bash
python -B scripts/screen_names.py < names.json
```

The object contains exactly five fields: schema_version (integer 1), snapshot_complete (Boolean), snapshot_ref (nonempty source string), reserved (up to 4096 observed rows), candidates (1–64 proposals). Each row contains only technical_id and display_name, nonempty printable strings without leading/trailing whitespace, up to 256 and 128 characters respectively. Exact duplicate observed rows block input; aliases remain. Supply observations of the chosen namespace including reserved variants. Never represent an unknown scope as empty; snapshot_complete is a supplier assertion, not proof.

Proposed IDs use one deliberately narrow portable profile: 1–64 ASCII characters, lowercase Latin letters and digits, hyphens only between groups, no Windows device names. It fits Agent Skills slugs but does not replace other platform rules. Existing IDs need not be valid under this profile. Comparison uses NFKC, casefold and NFKC again; display labels additionally collapse whitespace groups. This is limited comparison, not Unicode UTS #39 confusable skeleton, transliteration, phonetics or similarity screening. Do not apply to registry data without separate registry-specific normalization.

Per-candidate counts cover existing technical_id and display_name matches and separate matches against other candidates. Invalid ID, known match or incomplete snapshot → REVIEW_REQUIRED, exit 1. Exit 0 NO_COLLISION_IN_SUPPLIED_SNAPSHOT means only no such collision in the supplied complete snapshot. Exit 2 BLOCKED means invalid input, limits or duplicate observation. Output contains ordinal positions and aggregates, not raw names or evidence references. Always authorization_granted=false; authenticity, external availability, confusable screening, legal clearance and owner approval remain NOT_VERIFIED.

Sources: [Agent Skills specification](https://agentskills.io/specification), [Unicode UTS #39 revision 34](https://www.unicode.org/reports/tr39/tr39-34.html), [WIPO Global Brand Database](https://www.wipo.int/en/web/global-brand-database). WIPO also recommends relevant national/regional registers for public branding. The helper is not a new database, network search, automatic naming generator or registration tool. Negative tests and separate self-use on the catalog prepared; full CI and actual client acceptance pending. #182 #183.
