# Mutation Recovery — IO06a

[Русский — оригинал](MUTATION_RECOVERY.md) | **English — translation**

After an ambiguous external write retain the origin receipt, separately pinned canonical JSON SHA-256 (readback.fingerprint), original v2 expectation and write interval. This is not a raw file digest, signature, authenticity proof or write permission. Never derive the supposedly independent pin from a newly presented unverified receipt.

From the trusted skill directory:

```text
python -B scripts/mutation_recovery.py --expect expect.json --origin origin.json --observed later.json --window window.json --origin-sha256 <independently-retained-digest>
```

The first three files use the existing [bound readback v2 schema](READBACK.en.md). window contains only valid_from and valid_until in second-precision UTC. At most 64 KiB per file, ordinary files, trusted parents, no concurrent writers. Validate origin in the original interval. Later observation has a separate interval up to one hour, starting strictly after origin.as_of; may occur after original consent expires. Original expectation, outcome and attempted_at remain unchanged, attempt stays inside original interval; do not replay old observations as new ones. Preserve original conflict. Supplied recent timestamps do not prove authenticity or freshness. Never manufacture a missing receipt.

ambiguous/rejected after attempt: WRITE_MAY_HAVE_OCCURRED. acknowledged: ACKNOWLEDGED_RECORDED, not verified ACK. not-attempted: NO_DISPATCH_RECORDED, not proof of no dispatch. Previous or target match does not establish attribution or nonexecution (ABA/another writer). Any valid classification including TARGET_STATE_RECORDED_REVIEW exits 3; refusal exits 2. No ticket, network calls, writes, retries, rollback, authority or production approval. Not a substitute for IO04 durable claim/witness and recovery quarantine. Original write interval never extended. Authenticity, freshness, permissions, actual delivery and owner acceptance remain separate checks.

Repeated archive check: 38861 bytes SHA-256 ce39ee545fcb5e76021aa1132327fc7ab304138e2fad70f0c9d4d1502e7be53b; 145/145 Linux Python 3.13.5, 1.856 s, 115 retained + 30 new. Both provider profiles, expired original interval, changed pin, out-of-window attempt, conflict, repeat, CLI and negative controls. Windows/native/live/durable acceptance NOT_VERIFIED. #209 #183. Sources: [RFC 9110 §9.2.2](https://datatracker.ietf.org/doc/html/rfc9110#section-9.2.2), [AWS retries](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/).
