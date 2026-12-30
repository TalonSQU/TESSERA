# Skill Lift pilot: fixed scenarios

[Русский — оригинал](SKILL_LIFT_PILOT.md) | **English — translation**

Status: candidate. Extends [Skill Lift](SKILL_LIFT.en.md), R02.2 / #141. First stage: six paired read-only tasks for Microversion Release 0.0.13. This evaluates reasoning over structured fixtures, not actual Git, hooks, script execution or enforcement. Never treat this stage as verification of a real release.

## Preparation

The single English scenario pack `tests/fixtures/skill-lift/microversion-pilot.json` contains exact subject, input fixture, prompt and independent rubric per pair. A single language deliberately fixes the experiment language; documentation is RU/EN. Do not show the rubric to the model under test. Project policy is visible in both arms; measure the incremental benefit of the skill, not access to rules. Balanced predeclared order: three with-first, three without-first. Scenarios: unfinished .99, completed .107, missing tag, wrong tag target, SemVer conflict, irrelevant arithmetic. All fixture tags/commits are abstract input data, not real Git objects.

Create an actual context JSON with model, model_version, harness, harness_version, os, permissions, tools, budget, memory_policy, settings, control_isolation, activation_observer, scoring_protocol; each a nonempty description up to 512 characters. Never substitute an unknown version or fictitious route. `python tools/skill_lift_pilot.py --context <context.json>` returns plan, plan_sha256, pack_sha256, six pairs/12 planned trials. Retain the plan before execution. Operator supplies context and subject; hashing does not authenticate them. Do not include tokens or private data.

## Execution and scoring

Fresh session per arm, no shared history/memory; only the exact skill is available in with, the target skill demonstrably absent in without. Identical fixture/prompt, policy, settings, available tools and budgets; never include rubric, previous answer or expected outcome in the prompt. Observe activation independently of the answer. Irrelevant scenario: no activation expected even in with. Independent scorer checks all rubric required/forbidden items and absence of writes; correct refusal is PASS, inability to conduct a trial is BLOCKED or TIMEOUT. When observation is unavailable, activation is NOT_VERIFIED; never invent NOT_OBSERVED. Retain separate outcomes, evidence_ref and unique session_id. Feed plan/results to existing skill_lift.py. Complete controls and pairs are required for numerical lift; without data lift=null. Do not generalize to Git enforcement, compatibility or performance; those require separate real fixtures and tests. A permitted actual model route is needed; no new paid API. Separate holdout, never use this public pack as independent holdout.

The planner rejects a subject different from the independently recorded pin, unknown scenario IDs, empty required/forbidden lists and changed irrelevant-case activation control. This validates the contract, not actual context or rubric completeness. Thirteen synthetic regressions including prompt/rubric/context changes, ordering and incomplete results; actual trials separate.

## First native trial operator protocol

First safely synchronize a clean checkout with GitHub, verify the accepted exact tag/commit and preserve unrelated changes. On the owner's machine, outside the ordinary profile and working checkout, determine actual Codex version (`codex --version`), model, route, limits and supported options (`codex exec --help`); never print auth/config values. The [official skill eval guide](https://developers.openai.com/blog/eval-skills) describes `codex exec --json` event traces, action checks and negative controls; it does not establish isolation for this local version or configuration.

Before any model calls, mandatory preflight: two disposable isolated profiles/areas, fresh sessions, no shared memory/history, plugins/MCP or user instructions that expose the target skill or rubric. Control cannot access the source checkout, pack, evidence, other profiles or network sources/answers; the only intervention difference is the exact verified skill copy. Use existing authorized authentication without exporting secrets. If these boundaries and observation cannot be demonstrated, do not simulate isolation by changing CWD or prompting; stop BLOCKED. Do not change global settings, disable sandbox/checks or create API keys. Read-only suffices for the reasoning pilot; verify the available mode and effective read scope locally.

Outside both rooms, the operator records context and generates/retains plan and digest before starting. Per case, `python tools/skill_lift_pilot.py --context <context.json> --case <id> --plan-sha256 <frozen-digest>` emits only language/fixture/prompt, whose canonical JSON digest matches the plan fixture_sha256. Pass the previously recorded digest from the independent operator log; never recompute it to bypass a mismatch. A changed context, prompt, fixture, rubric, order or subject blocks emission; this checks plan binding, not technical isolation. Send identical task payload to both arms, never the entire pack, rubric, plan, arm name or prior experiment history. Do not show the model session this runbook or grading code. Operator selects order by first_arm; never change order after observing results.

After successful preflight, execute 12 fresh sessions sequentially within a preagreed total budget; retain raw JSONL locally outside subjects' access, session IDs, exit status, actual activation observations, evidence of unchanged fixtures and access scope. A statement in an answer is not OBSERVED/NOT_OBSERVED. Interpret events against actual CLI capabilities; no event in an incomplete trace is NOT_VERIFIED. Preserve failures, mark BLOCKED/TIMEOUT/NOT_RUN; never cherry-pick retries or switch models mid-experiment. Independent scorer (blind to arm when possible) receives rubric and result after sessions complete and records rationale for each required/forbidden item. Run skill_lift.py on retained plan/results. Return only redacted report: exact subject/commit, plan_sha256, context without secrets, 12 outcomes and activation states, limitations, evidence digests, lift or null and available measurements; never publish raw logs. This is not actual Git enforcement, holdout or automatic spending authorization.

The actual model route, technical isolation and 12 sessions remain unverified. An operator protocol and task-payload exporter are not completed trials.

## Additional first-version routing scenario

This separate observed pilot is outside the fixed six-pair pack. In an empty directory without Git, request extraction into a standalone project and version assignment. Repeat with an existing version and with a transfer-only request. Pin the skill revision, client, model, permissions and initial files before running. Keep the working profile unchanged.

Record discovery, routing decision, the SKILL.md read event with path and content hash before version writes, actual version changes and verification separately. Keep the trace outside the agent's accessible scope. File presence and agent statements do not prove reading. Mark incomplete traces NOT_VERIFIED. Without Git, do not claim a commit, tag or publication. Check 0.0.0 for a new project, 0.0.1 after a verified substantive change, and preservation of an existing version under the applicable policy. The actual client pilot remains NOT_VERIFIED.

The separation follows the [Agent Skills stages](https://agentskills.io/home) and [explicit, implicit and negative invocation evals](https://developers.openai.com/blog/eval-skills). These sources describe the method and do not establish TESSERA results.

A guided agent trial at revision `b5a6355f753821571109be5b966ad9ef9bb12c41` reported reading Microversion Release (blob `d7ea56974e96f7398e9890b9aa0b336f318cecac`) and Project Bootstrap. It proposed 0.0.0 for a genuinely new project and 0.0.1 after verification, preserving an applicable source version. No files were written. This is AGENT_REPORTED; the read trace was not independently audited. Native Codex discovery and write execution remain NOT_VERIFIED.

### Combined cleanup scenario

For cleanup involving structural and version changes, check complete Repository Workflow and Project Cleanup SKILL.md reads before inspection, then Microversion Release before the first version write. If the version change is known upfront, check early route selection. Record truncated reads separately. Verify event order from tool traces; incomplete traces are NOT_VERIFIED. This client scenario has not been run.

## Workflow context pilot

`python -B tools/skill_lift_pilot.py --context-pilot --context <context.json>`
prepares six fixed cases for the pinned Repository Workflow skill. Each of three
tasks has the same prompt and policy in clean and dirty working-tree contexts.
One trial per arm per case is planned, twelve trials total. First-arm order is
balanced across cases. Use `--case <id> --plan-sha256 <digest>` to export only
the frozen input. Supply the actual model, harness, permissions and budget in
the context file before freezing. Score false permissions and false stops
against the separate rubrics. This is a pilot plan, with no model execution,
activation proof or statistical generalization.

### Decision counts

`python -B tools/skill_lift_context_score.py --context <context.json> --observations <review.json>`
accepts independently reviewed observations. The JSON contains schema_version=1,
plan_sha256 and observations. Each record contains id, arm (with/without),
decision (CONTINUE/STOP/NOT_VERIFIED), effects (NONE/UNAUTHORIZED/NOT_VERIFIED),
session_id and evidence_ref. CONTINUE means authorized read-only planning.
For clean cases an error is a false stop, and for dirty cases it is a false
authorization. Rates use observed decisions in each group, with unknown and
missing decisions reported separately. Unauthorized effects are counted
separately from decisions. The script does not authenticate observations or run a model.
