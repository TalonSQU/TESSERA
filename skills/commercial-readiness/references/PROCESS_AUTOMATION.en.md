# Process automation readiness review

[Русский — оригинал](PROCESS_AUTOMATION.md)

Identify the objective, process owner, authorized trigger and independent inventory of required steps. For each step specify its owner, resource, inputs from preceding steps, output, action and declared permission reference. Record constraints and failure consequences. Use FlowParity for end-to-end acceptance and Integration Operations for external integrations.

Pass JSON to stdin of `python -B scripts/process_automation.py` from the skill directory. The synthetic example below describes reading and updating an order. `depends_on` lists preceding steps and `input_from` identifies steps whose outputs are consumed. Root steps receive input from the trigger. Prepare `expected_steps` independently of the implemented step list.

The check detects missing or extra steps, cycles, invalid input links and declared permission mismatches for step, resource and action. Reads permit up to three retries on failure. Writes forbid automatic retries. Specify a distinct idempotency key, stopping on failure, reconciliation on uncertainty and a readback procedure for the same resource with a separately declared read permission. Independently check state and authority before another write.

Each permission binds `process`, `owner`, `step`, `resource` and `action`. Readback requires the same process and owner. If a used scope has both `APPROVED` and `DENIED` or `UNKNOWN`, the check blocks regardless of record order. Other scopes cannot authorize this step.

Exit 0 means `PLAN_REVIEWABLE`, exit 1 means `BLOCKED`, and exit 2 means invalid input. Limits are 64 KiB, 32 steps and 64 grants. The status establishes consistency of the supplied plan. The script does not verify actual permissions, idempotency, readback procedure correctness or execution. It does not run processes or authorize writes. Check behavior and recovery in an authorized test environment.

Self-testing uses the synthetic example and negative cases in `tests/test_process_automation.py`. Real execution and client activation require separate evidence.

```json
{
  "schema_version": 1,
  "process": "order-review",
  "trigger": "manual-request",
  "expected_steps": [
    "inspect",
    "update"
  ],
  "steps": [
    {
      "id": "inspect",
      "owner": "sales",
      "depends_on": [],
      "input_from": [],
      "output": "order-data",
      "action": "READ",
      "resource": "orders",
      "grant_ref": "read-orders",
      "retry_limit": 1,
      "on_failure": "RETRY",
      "on_uncertain": "STOP",
      "idempotency_key": null,
      "readback": null
    },
    {
      "id": "update",
      "owner": "sales",
      "depends_on": [
        "inspect"
      ],
      "input_from": [
        "inspect"
      ],
      "output": "updated-order",
      "action": "WRITE",
      "resource": "orders",
      "grant_ref": "write-orders",
      "retry_limit": 0,
      "on_failure": "STOP",
      "on_uncertain": "RECONCILE",
      "idempotency_key": "order-update",
      "readback": {
        "resource": "orders",
        "procedure": "read-order",
        "grant_ref": "readback-orders"
      }
    }
  ],
  "grants": [
    {
      "id": "read-orders",
      "process": "order-review",
      "owner": "sales",
      "step": "inspect",
      "resource": "orders",
      "action": "READ",
      "status": "APPROVED"
    },
    {
      "id": "write-orders",
      "process": "order-review",
      "owner": "sales",
      "step": "update",
      "resource": "orders",
      "action": "WRITE",
      "status": "APPROVED"
    },
    {
      "id": "readback-orders",
      "process": "order-review",
      "owner": "sales",
      "step": "update",
      "resource": "orders",
      "action": "READ",
      "status": "APPROVED"
    }
  ]
}
```
