# T12.02.02.02 — Gitleaks text snapshot review

[Русский — оригинал](GITLEAKS_REVIEW.md) | **English — translation**

Uses official [Gitleaks v8.30.1](https://github.com/gitleaks/gitleaks/releases/tag/v8.30.1), MIT. Linux amd64 archive is SHA-256 pinned using official GitHub Release metadata. Only the executable is extracted. No Gitleaks GitHub Action, paid services, AI APIs, Tier 2/3 or NVIDIA automatic installers.

## Scope and safeguards

- Snapshot of all Git-tracked working tree files (checkout in CI). Each nonempty UTF-8 file is supplied separately through stdin; empty files are counted separately. Symlinks, invalid paths, binary/non-UTF-8 files and exceeded limits block the check. Git history, untracked files, binary and nested archives are not scanned.
- [Upstream issue #2316](https://github.com/gitleaks/gitleaks/issues/2316) reports skipping text files with archive-like names. stdin does not pass filenames; the exact number of bytes read is verified for each file. Filename-dependent rules need separate investigation; built-in configuration and its content allowlists are used.
- Dedicated temporary directory without repository configuration or inherited keys; --ignore-gitleaks-allow, --redact=100, distinct exit code 10 for findings. No user baselines, exclusions or suppressions.
- JSON and stderr are captured in memory, not printed or published as artifacts. Verify version, exit codes, scanned byte count, absence of partial scans, valid JSON, redaction of Secret, snapshot immutability, positive and negative synthetic cases. Final report contains only aggregates by rule IDs and tests/other groups.
- The synthetic marker is not a real key and is constructed only in memory. Verify detection even with gitleaks:allow and absence of the marker in captured output. This does not prove detection of all secrets or protection of arbitrary report fields; environment isolation is not a network sandbox.
- Findings are advisory until manual review; execution failure or incomplete coverage blocks CI. NO_FINDINGS applies only to the declared scope and built-in rules.

## Execution and acceptance

`python tools/check_gitleaks_review.py --repo . --cli <path-to-gitleaks>`

GITLEAKS_REVIEW_EXECUTION_PASS confirms the execution contract, not absence of leaks. T12.02.02.02 is COMPLETE within declared scope: text snapshot, reachable UTF-8 blobs and five path rules. Full NVIDIA Tier 1 and T12 remain PARTIAL.

## Actual acceptance

[CI 45367459045](https://github.com/TalonSQU/TESSERA/actions/runs/45367459045) PASS: 428+19 tests, 144/144 tracked UTF-8 files, 998544 bytes, zero findings, positive/negative and redaction fixtures PASS; 65.29 s. Snapshot acceptance COMPLETE; history/path-specific rules NOT_VERIFIED; T12.02.02.02 remains PARTIAL.

First CI failed because the synthetic marker used digits outside the upstream AWS rule alphabet. Corrected the marker and added a regression test; no scanner rules disabled.

## Reachable Git history (0.0.30)

A second independent check, `python tools/check_gitleaks_history.py --repo . --cli <path-to-gitleaks>`, inventories all objects reachable from local refs and HEAD using Git with replacement objects disabled, rejects shallow repositories, checks distinct blob sizes and UTF-8, then scans each nonempty blob through stdin using a bounded worker pool. It validates the exact inventory before and after, counts bytes, and verifies a synthetic marker removed in a later commit is still detected. Binary and unsupported encoding block the check; reports remain aggregate-only. This is content scanning, not filename-specific rule validation, remote-unfetched refs, commit messages, unreachable objects or archived material. [CI 45368434188](https://github.com/TalonSQU/TESSERA/actions/runs/45368434188) PASS: 437+19 tests; 585/585 distinct UTF-8 blobs, 5431003 bytes, zero findings, removed-marker fixture PASS, 128.81 s. Findings advisory, execution failures block CI.

## Path-constrained rules

Upstream v8.30.1 contains five rules with explicit path predicates: PHP/Freemius, Terraform, Kubernetes YAML, NuGet config, PKCS#12 filenames. A separate review enumerates matching current paths and distinct (rule, blob) pairs from all reachable commit trees. For each candidate, scan under a canonical filename preserving the rule predicate; use exact byte coverage, only the intended rule, and a synthetic positive detection for each of the five rules. This deliberately avoids the archive-like filename bug, but does not reproduce every path-specific allowlist. No original file paths or raw findings are logged. No scan of unreachable objects or unfetched remote refs. [CI 45369335974](https://github.com/TalonSQU/TESSERA/actions/runs/45369335974) PASS: 443+19 tests; 598 distinct UTF-8 blobs, 5639755 bytes, zero findings; five synthetic rule fixtures PASS; 4 current YAML files and 28 historical rule/blob pairs across 37 commits, zero findings. T12.02.02.02 COMPLETE within declared scope.

## T12.03.10 — shared launch contract (candidate)

[CVE-2026-124039](https://github.com/CVEProject/cvelistV5/blob/main/cves/2026/124xxx/CVE-2026-124039.json), published 2026-11-06: Gitleaks through 8.30.1 creates report files with insufficiently restrictive permissions. In pinned [cmd/root.go](https://github.com/gitleaks/gitleaks/blob/83d9cd684c87d95d656c1458ef04895a7f1cbd8e/cmd/root.go#L470), '-' uses stdout rather than os.Create. All three wrappers already used stdout and redact=100. A shared function now fixes those options and explicit archive depth 0 (previous upstream default), with no arbitrary report arguments. Two argument-contract tests and two changed/extra-file tests. Live fixtures compare top-level temporary directory entries; each path scan checks the sole source file and unchanged bytes. Synthetic marker stdout/stderr check remains. This is bounded side-effect evidence, not syscall monitoring, proof of no external/transient writes, or a sandbox. Output limit is checked after capture, not a hard memory cap. Archive Identify precedes the depth check; disabled traversal does not prove all archive dependencies unreachable. STATIC_MITIGATION_PRESENT; live acceptance required. Official stable Gitleaks remains 8.30.1; master 5f6ec56cfa6f8c67648d863582c7ae2f206d5c1c updates some dependencies but retains Go 1.24.11, x/crypto 0.35.0, x/sys 0.30.0 and os.Create for report files. Do not replace stable with an unverified build.

[CI 45398390191](https://github.com/TalonSQU/TESSERA/actions/runs/45398390191) PASS: 518+29 tests, four regressions; 168 files (1267492 bytes), 738 blobs (8029168 bytes), 48 commits, 31 historical rule/blob pairs, zero findings; five path controls, marker redaction and unchanged top-level temporary directory PASS. T12.03.10 bounded acceptance PASS, no OS sandbox claim.

## TD04 — full history scan reliability (0.0.81 candidate)

Repeated `HISTORY_TIMEOUT`: PR #87 run 45667095081 (retry SUCCESS), PR #88 run 45672953421 (job 139412842832, first attempt FAIL before container parity). Main v0.0.80 run 45669705980: isolated scan 1359/1359 blobs, 20,537,348 bytes, 0 findings, host parity PASS, 286.87 s. Host review budget raised from 300 to 480 s (60%); retain 4 workers, 2048 blobs, 128 MiB, individual Git/scan timeouts 60/20 s and mandatory repeat inventory. Monotonic deadline checks before/after reading and scanning each blob, during aggregation and after final inventory: an overdue result is not accepted. This is a result-acceptance bound, not a guarantee of immediate termination of all subprocesses. Container deadline 540 s and job timeout 20 min unchanged; nominal host+container budgets 1020 s leave 180 s for other steps, in-job overhead and completion of already started operations. Do not reduce coverage, disable parity or accept a partial report. Five new deterministic regressions; live candidate CI required. Does not establish reliability at all future history sizes; further TD04 optimization remains separate.

## TD04 — batched Git-object reads (draft candidate)

Host review reads up to 32 objects / 4 MiB expected content in one git cat-file --batch call and checks exact headers, order, framing, size, OID, UTF-8 and end of stream. Scans remain individual, four workers, complete inventory/recheck and deadline. Container parity retains independent one-object reads. The post-capture limit is not a hard subprocess memory bound. Parser and actual batch Git prototype 10/10 Linux PASS; not the full candidate suite. New regressions cover SHA-256, reordering, corrupt headers/frames/bytes, binary/encoding, size/count and actual Git. Live CI, native Windows and full history-job measurement required; CI acceleration NOT_VERIFIED. No version assigned until the integration slot is free.

26 November 2026: repeated isolated check of the extracted batch-read and review block on Linux / Git 2.47.3 — 8/8 test methods PASS; actual disposable Git with two commits, 72 distinct blobs (70 initial, one empty, one changed), batched and single-object reads match 72/72, a synthetic scanner found a marker from the previous commit, altered final inventory rejected. This is not actual Gitleaks execution, the full suite or a scan of TESSERA repository files. Scenario added to candidate tests; full CI still required.

## TD04 — pre-integration reconciliation and remaining boundaries (26 November 2026)

Compared four changed paths against exact main v0.0.84 `df8116f35fdfe2ccb7ee4a4316053455c407d3e9`: 4/4 original v0.0.81 base Git blobs match main, so the candidate does not overwrite newer versions of these files. Assign version after current PR #92 acceptance and repeat comparison. Full suite and live Gitleaks still required. Snapshot SHA-256 covers the map of unique blob OIDs/sizes, not a complete ref snapshot: changed refs with unchanged blob sets are not necessarily detected; content coverage, not transactional history freeze. Separately evaluate hashing ordered refs/HEAD and two observations; never transfer PASS to different state or scanner/config. [Git cat-file](https://git-scm.com/docs/git-cat-file): --batch-command --buffer/flush support a persistent process and fewer flushes, but require independent deadline/EOF/memory protocol; retain simpler bounded batch for first release and measure actual CI. [GitHub Actions concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency): cancelling superseded PR runs may save minutes but must never cancel main/tag/build-attested runs or replace exact-head verification. Evaluate workflow-level PR-only group and cancel-in-progress separately with policy tests and workflow-write authorization; no workflow changes in this candidate. Retain historical completed runs as evidence.

## TD04 actual PR CI

45865200170 / history_checks 140066127965: GITLEAKS_HISTORY_CONTAINER_PASS, 1551/1551 unique blobs, 24116257 bytes, 0 empty, zero findings, frame_digest/blob_identity/host_parity/removed_marker_host_fixture/synthetic_previous_content PASS; container 323.1s, 7 batches. Not a host speed comparison to prior CI. PR #94 5/5 SUCCESS, merged into main 75f27ca40d90aa46c387c5c81d38f3ff064200c2; main CI/tags require verification. Path-specific, unreachable and unfetched remote refs outside proven scope. TD04 implementation PR acceptance PASS, end-to-end speed improvement NOT_VERIFIED.

## 2026-11-27 — TD04 candidate: batch container history reads

0.0.91 main CI 46006227100: isolated history parity PASS, 1626 distinct blobs, 25903170 bytes, zero findings, 7 batches, 436.68 s (540 s deadline). Do not carry PR 274.9 s over to main. In 0.0.92 source the container reads each object via a separate git cat-file; host already uses the checked bounded --batch parser. Independent synthetic Linux benchmark Git 2.47.3: 1024 distinct UTF-8 blobs × 4096 bytes = 4194304 logical bytes; three single reads 1.319/1.300/1.292 s, three batch passes 0.097/0.087/0.082 s, medians 1.300/0.087 s (~14.94× for reading only), 1024 vs 32 subprocess calls, exact ordered tuples and each object SHA matched, git status clean. Not a scanner/Docker/full CI benchmark. Candidate reuses the existing parser for chunks <=32 blobs/4 MiB within unchanged container frame <=256/16 MiB; preserves distinct-object coverage, UTF-8/length/OID, per-object scanner, deadline, digest/host parity, 2048/128 MiB caps and all required checks. Five regression methods (chunk coverage, refusal before Git, incomplete/reordered frames, deadline, actual Git). Full CI and Docker retest required. [Git cat-file](https://git-scm.com/docs/git-cat-file). Old planner-hardening head preserved as second parent; its code/test/config blobs match main, reconcile historical docs/occupancy before branch closure. No common version assigned.

## Increased history scan capacity (0.0.109)

PR #115 passed CI 46140694988 and was merged. Main verification and tag pending.

Increased history scan headroom: distinct blob cap 2048→2560 (+512, +25%). Last confirmed main 0.0.107 / CI 46140478377: 1845 blobs, 33412316 bytes, zero findings, container parity PASS in 388.13 s; old headroom 203. Retains 128 MiB total, 2 MiB per blob, 480/540 s host/container deadlines and 20-minute job limit. With adequate CPU affinity, available cgroup CPU quota and memory, at most two containers (2 CPUs/512 MiB each), otherwise one. At most two batches in flight; failure prevents the next window, results accepted only after full coverage and host parity. Host GOMAXPROCS=1; per-blob stdin retained. Five new tests; actual speed and resource reliability require CI. No checks or scan scope reduced.

## 8 December 2026 — exact binary/metadata advisory correlation

Main 92f8bb2412172e6f4c904259da6a34f604b36a48, [CI 48064800977](https://github.com/TalonSQU/TESSERA/actions/runs/48064800977), catalog job 147471890273, official Gitleaks v8.30.1 binary SHA-256 88f91962aa2f93ac6ab281d553b9e125f5197bbbce38f9f2437f7299c32e5509. Joined GO_BINARY_REVIEW_EXECUTION_PASS findings by exact ID with GO_DEPENDENCY_REVIEW_EXECUTION_PASS findings; all 73 binary IDs match exactly one component in the versioned metadata report. Metadata report has 117 distinct IDs (including aliases and toolchain records), 44 absent from the binary report; counts are identifiers, not deduplicated CVEs or exploitable functions.

| Component | Version | Metadata IDs | Matching binary IDs |
| --- | --- | ---: | ---: |
| `github.com/andybalholm/brotli` | `v1.1.2-0.20250424173009-453214e765f3` | 1 | 1 |
| `github.com/klauspost/compress` | `v1.17.11` | 3 | 2 |
| `github.com/nwaples/rardecode/v2` | `v2.1.0` | 2 | 1 |
| `github.com/ulikunitz/xz` | `v0.5.12` | 2 | 1 |
| `golang.org/x/crypto` | `v0.35.0` | 34 | 19 |
| `golang.org/x/sys` | `v0.30.0` | 1 | 0 |
| `golang.org/x/text` | `v0.22.0` | 2 | 2 |
| `stdlib` | `1.24.11` | 48 | 47 |
| `toolchain` | `1.24.11` | 24 | 0 |
| Total | — | 117 | 73 |

66/73 (90.4%) are stdlib and x/crypto IDs. Prioritize a verified supported Go toolchain and dependency upgrade candidate or separately reviewed source build; official release remains v8.30.1, so do not substitute a rebuilt binary without verified provenance and parity. Archive-related modules retain five matched IDs; the adapter disables archive expansion, uses a fixed local contract and restricted container, but archive identification and native paths are not proven unreachable. All 73 binary findings are MODULE_ONLY_FALLBACK (zero extracted symbols); call_reachability NOT_VERIFIED. The 44 metadata-only IDs are not declared resolved. No scanner finding is suppressed or reclassified. G09 PARTIAL.

## Post-release snapshot scan resilience (0.1.4 candidate)

PR #152, CI 48504001150, job 149005115036: host stdin scan stopped at GITLEAKS_TOTAL_TIMEOUT after 180 s. This is not a leak finding; other checks do not compensate for failure. Baseline main 0.1.3, CI 48385432494: 394 files, 3524164 bytes, 0 findings, host/container parity PASS. Host acceptance budget raised from 180 to 300 s (+120 s, +66.7%); GOMAXPROCS=1 as in the isolated content scanner. Check deadline after controls, before and after each file, before and after repeat inventory, and after leaving the temporary directory. Individual 20 s subprocess timeout, file count, byte coverage, scanner rules, redaction control, separate path check and mandatory Docker parity unchanged. Job timeout 20 min; nominal budgets host 300 + container 300 + path host 120 + path container 180 = 900 s, leaving 300 s for other steps and overhead (not a hard duration guarantee). Deadline boundary regression; actual acceleration and full acceptance require new CI. Never accept partial results.

## ER02/ER04 — history scaling: two independent shards (draft, #165)

Measured PR #174: 2499/2560 distinct reachable UTF-8 blobs (97.62%; 61 remaining), 52,936,102 bytes, isolated scan 494.4 s, 10 batches, zero findings, host parity PASS. Fetched-ref observation, not a constant object count. Two deterministic shards partition the full independently observed inventory by descending size/ascending OID and alternating assignment; count differs by at most 1, complete disjoint coverage. Proposed 5120 only in explicit shard mode, 2560 per shard; MAX_OBJECTS=20000, global MAX_TOTAL=128 MiB, per-file/batch/frame caps, 660 s host/840 s isolated, container resources, scanner version/digest and redaction unchanged. Default full scan stays at 2560 and remains active in CI.

Optional `--shard-index 0|1` in existing history host/container drivers. Each independently observes full inventory, binds exact HEAD, full/shard snapshot digest, total objects/bytes, verifies every selected blob as before and reobserves full inventory. Distinct shard receipt prefixes/scopes cannot count as full PASS. `check_gitleaks_history_shards.py` accepts exactly two trusted same-run reports, independently reobserves full inventory and expected HEAD, rejects mixed/missing/duplicate shards and schema/count/rule mismatches, sums findings without content disclosure. Not cryptographic authenticity of arbitrary JSON; receipt transport must be trusted exact CI. Advisory findings policy and explicitly uncovered scopes unchanged. 14 synthetic regressions including actual Git + mocked scanner, exact HEAD and repeated aggregate inventory, NOT_RUN. Before activation: pinned artifact transport or equivalent, two bounded runner jobs, independent aggregate gate, full live parity on one exact snapshot and elapsed/runner minutes/resource comparison. No current workflow change or achieved speedup claim. Do not interrupt #159.

### Temporary branch-only pilot

The history-shard-pilot workflow runs only on pushes to codex-history-shards (read-only experiment, not a required gate). Two independent bounded runner jobs perform host/Docker shards; only bounded ASCII JSON receipts ≤32 KiB travel through native outputs of the same run, not external storage or workflow-run lookup. Missing/corrupt outputs block. Third job repeats existing full host/Docker and compares full snapshot, exact totals and rule counts against aggregate. All three observe exact HEAD and independently obtain inventory; fetched-ref drift may safely block comparison. Scan-only metrics: baseline host+container, max/sum shard host+container; not end-to-end wall clock or runner minutes. Derive the latter separately from actual CI job durations. No change to validate.yml, publication or required gate. 17 synthetic regressions; pilot NOT_RUN until results observed. Do not merge temporary workflow into main as-is.

## ER02/ER04 — pilot acceptance and mandatory shard gate (draft)

2026-12-11: run 48862792612, exact commit 738adc3724a344501967808d7ea5948cce8c052f, full snapshot SHA-256 6918018860981ed50f5f98145839c2880b4d32ca4505d4d50476f4cc45e30984; 2528 blobs, 53 654 597 bytes, 10 batches, zero findings, baseline parity PASS; 57/57 tests per shard. Host+Docker baseline 944.39 s, max shard 478.59 s, sum 870.45 s, scan-only 1.973x; actual shard jobs 496/403 s vs comparison 956 s. Entire pilot is not faster than the full CI gate: independent baseline was required for evidence. Do not extrapolate scan-only metrics to whole CI.

Draft validate.yml: two history_shard jobs reuse tested pinned host/Docker steps and bounded same-run receipts; history_checks reobserves full inventory and exact HEAD, no repeated full baseline (standalone full tools retained). validate still requires all four groups to succeed; history_checks depends on both parts; missing/skipped/failed/mixed receipts fail closed. Temporary pilot workflow removed only from candidate tree. Guard compares exact job blocks, rejects skip/continue-on-error/permissions overrides; two additional regression methods. Scanner, coverage, caps, secret policy, native gates and release authority unchanged. New job layout NOT_RUN; do not activate on main until exact PR CI and accepted integration order. #165.

PR #177, run 48882867318: both shard jobs stopped at the old 28-minute budget test (aggregate is 5 minutes); catalog stopped at NODE24_ACTION_SET_CHANGED. Updated exact expected counts from 8/5 to 10 checkout / 7 setup-python after adding two jobs; SHA pins unchanged. Test checks both 28-minute shards individually with 180-second reserve and the 5-minute aggregate. Added negative test for duplicate approved action. Fix NOT_RUN until exact candidate CI.


### 0.1.22 — align full inventory for path rules

PR #179, initial head 159de4a, run 48944773106: Windows (both native exclusion tests), catalog, both shards and aggregate PASS; source_secret_checks 150537867954 BLOCKED HISTORY_LIMIT_EXCEEDED on host path rules after source host/Docker parity passed. Aggregate 150540980972 confirmed the same PR merge HEAD 10d6fa93c88bdf81262fc9b85481b1a8a97e6428: 2566 distinct blobs, 55008849 bytes, zero findings, host parity PASS. Path inventory still used default MAX_BLOBS=2560; production full cap SHARDED_MAX_BLOBS=5120. Correction: one shared path_history_inventory with explicit full cap for initial and repeated inventory on host and Docker parent, no sampling. Default single scan/shard cap, MAX_OBJECTS, MAX_TOTAL, MAX_FILE, path commit cap 1000, pair cap 2048, target/byte/time limits, five path rules, host/container parity and workflow gates unchanged. Three regression methods (2566 coverage vs default refusal, full cap+1 and pair cap refusal, shared wrapper); NOT_RUN at authoring. Exact new CI required.

### Frozen roots for parallel verification

For #176 a separate job freezes HEAD and all observed local refs after checking full inventory parity. It passes a bounded OID list and ref digest. Both shards and the aggregator independently traverse those roots and check HEAD, object availability, sizes and full inventory. Receipts bind the entire snapshot digest. Refs added later require their own run; missing objects block verification. The checksum does not authenticate arbitrary files, so the source must be a trusted output of the same CI run. Local Git fixtures cover ref changes, tampering, missing objects and wrong HEAD. GitHub job transfer and Docker still require CI.
