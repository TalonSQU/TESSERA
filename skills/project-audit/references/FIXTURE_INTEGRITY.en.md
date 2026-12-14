# Test Fixture Integrity

[Русский — оригинал](FIXTURE_INTEGRITY.md) | **English — translation**

Optional Python helper from a trusted checkout, not a separate framework. Import scripts/fixture_integrity.py from the selected skill version. Pass baseline, cases, observe and keyword-only expected_baseline, expected_sha256 to verify_cases. baseline is a JSON tree; independently retained SHA-256 is produced by fingerprint (narrow canonical JSON, not JCS, a signature or raw file digest). Never derive the pin from a newly supplied unverified fixture. Strings, integers, bool, null, arrays and objects without aliases/cycles; limits 64 KiB, depth 24, 8192 nodes, 128 cases.

Each case has exactly id, path (keys or indices), replacement and reason. Replace one existing node, no no-op or duplicate; reason is a stable exact code. observe is a trusted pure local callback receiving a fresh tree and returning a tuple ('ACCEPTED' or 'REFUSED', exact code). Unexpected exceptions are not converted into refusals. Before the first mutation the positive baseline must match expected_baseline ('ACCEPTED', code); repeat baseline after every negative case. Callback mutation, baseline mutation, wrong reason, false acceptance or contaminated baseline fail the test. Do not pass untrusted executable code or real mutations.

CONTROLS_MATCH describes the supplied oracle only, 2n+1 calls for n negative cases. No automatic proof of derived-field independence, full branch/MC-DC coverage, sandboxing, authority or production readiness. Plan an explicit counterexample for related fields. If a preceding guard masks the target guard, fix the counterexample, not the guard. Arbitrary refusal is not proof of the intended protection.

Acceptance: 22/22 focused + 2/2 root cross-skill methods on Linux Python 3.13.5 against exact IO06a 0.0.3 source. Pilot 9 negative/10 positive calls, 8 reasons and two corrupted-baseline controls. Synthetic source-only fixture, no real provider data; no cross-skill runtime dependency. Do not transfer acceptance to arbitrary code or Windows without separate checks. See #165/#160/#209/#183.
