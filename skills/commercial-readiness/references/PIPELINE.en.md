# Commercial content pipeline check

[Русский — оригинал](PIPELINE.md)

From the skill directory create the synthetic example with the command below. It writes UTF-8 without shell transcoding and refuses to overwrite an existing file.

```text
python -B -c "import subprocess,sys; data=subprocess.check_output([sys.executable,'-B','scripts/marketing_content_pipeline.py','--example']); f=open('marketing_pipeline.json','xb'); f.write(data); f.close()"
```

Then run `python -B scripts/marketing_content_pipeline.py --input marketing_pipeline.json`.

Provide an independent list of items and expected claims, plus allowed reviewers, approvers and publishers. Record PREPARE, VERIFY, APPROVE and PUBLISH in UTC order for each item. Every event binds the same content SHA-256. VERIFY records claims, source IDs, source hashes and verdicts. Its prepare_sha256 field binds the full PREPARE record in the same way, including actor and time. The verification_sha256 field in APPROVE binds the full VERIFY record using SHA-256 of canonical JSON, including its actor and time. PUBLISH binds the full APPROVE record in the same way. Canonical JSON sorts keys and uses separators without spaces, preserving array order. Role lists may overlap and do not establish separation of duties. Check that separately when required.

Exit 0 means the supplied records agree, 1 means incomplete or conflicting records, and 2 means invalid input. Verify actual sources, authority and delivery separately. The script does not authenticate, authorize or execute publication. Use FlowParity for actual process transitions. Input is limited to 65,536 bytes. The script checks file type and identity before and after reading, rejects a final-component symlink, and protects opening against replacement by a special file. These checks do not guarantee an atomic snapshot or trusted parent directories.

For the TESSERA self-check at base `90f5a9ba290d9a73524848c8432e98af095d1c53`, no approved commercial campaign records were supplied. The example checks a synthetic workflow only. Its input SHA-256 with LF line endings is `57b1683a03f5e425c8a2dda8450957072f3545459af494c683d44700402e7acf` and the result is COMPLETE_RECORDED. Actual publication remains NOT_VERIFIED. #183.
