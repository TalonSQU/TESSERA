# Commercial content pipeline check

[Русский — оригинал](PIPELINE.md)

From the skill directory run `python -B scripts/marketing_content_pipeline.py --input examples/marketing_pipeline.json`. The [example](../examples/marketing_pipeline.json) is synthetic.

Provide an independent list of items and expected claims, plus allowed reviewers, approvers and publishers. Record PREPARE, VERIFY, APPROVE and PUBLISH in UTC order for each item. Every event binds the same content SHA-256. VERIFY records claims, source IDs, source hashes and verdicts. The verification_sha256 field in APPROVE binds the full VERIFY record using SHA-256 of canonical JSON, including its actor and time. PUBLISH binds the full APPROVE record in the same way. Canonical JSON sorts keys and uses separators without spaces, preserving array order. Role lists may overlap and do not establish separation of duties. Check that separately when required.

Exit 0 means the supplied records agree, 1 means incomplete or conflicting records, and 2 means invalid input. Verify actual sources, authority and delivery separately. The script does not authenticate, authorize or execute publication. Use FlowParity for actual process transitions.
