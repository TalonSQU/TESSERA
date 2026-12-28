# Customer journey checks

[Русский — оригинал](JOURNEY.md) | [English](JOURNEY.en.md)

For the complete path from product selection to confirmation, use FlowParity and application tests. Establish required features, scenarios and expected results independently before testing. Check price changes, invalid input, repeated submission and connection loss. For online payments also use CHECKOUT.en.md. Run only authorized tests with synthetic data.

The fictional example below demonstrates the FlowParity structure. The passed and verified entries belong to a teaching fixture and do not establish that a shop works. The check cannot authorize release and the review is intentionally incomplete.

```json
{
  "schema_version": 1,
  "project": "Synthetic shop journey",
  "reference": {
    "label": "Synthetic test brief",
    "basis": "owned",
    "notes": "Fictional example. No live store or payment."
  },
  "sources": [
    {
      "id": "SRC-001",
      "kind": "owned",
      "locator": "synthetic:shop-brief",
      "observed_on": "2026-12-28"
    }
  ],
  "features": [
    {
      "id": "FEAT-001",
      "title": "Select product",
      "priority": "must",
      "status": "verified",
      "source_ids": [
        "SRC-001"
      ],
      "evidence_ids": [
        "EV-001"
      ],
      "notes": "Synthetic fixture only."
    },
    {
      "id": "FEAT-002",
      "title": "Review price",
      "priority": "must",
      "status": "verified",
      "source_ids": [
        "SRC-001"
      ],
      "evidence_ids": [
        "EV-001"
      ],
      "notes": "Synthetic fixture only."
    },
    {
      "id": "FEAT-003",
      "title": "Submit order once",
      "priority": "must",
      "status": "verified",
      "source_ids": [
        "SRC-001"
      ],
      "evidence_ids": [
        "EV-001"
      ],
      "notes": "Synthetic fixture only."
    },
    {
      "id": "FEAT-004",
      "title": "Receive order confirmation",
      "priority": "must",
      "status": "verified",
      "source_ids": [
        "SRC-001"
      ],
      "evidence_ids": [
        "EV-001"
      ],
      "notes": "Synthetic fixture only."
    }
  ],
  "flows": [
    {
      "id": "FLOW-001",
      "title": "Synthetic purchase journey",
      "feature_ids": [
        "FEAT-001",
        "FEAT-002",
        "FEAT-003",
        "FEAT-004"
      ],
      "steps": [
        "Select a product",
        "Review the total",
        "Submit once",
        "Inspect confirmation"
      ],
      "expected": "One order with the reviewed total",
      "test_ids": [
        "TEST-001"
      ]
    }
  ],
  "tests": [
    {
      "id": "TEST-001",
      "flow_id": "FLOW-001",
      "status": "passed",
      "evidence_ids": [
        "EV-001"
      ]
    }
  ],
  "evidence": [
    {
      "id": "EV-001",
      "kind": "test",
      "locator": "synthetic:journey-test",
      "summary": "Fictional recorded test for teaching only"
    }
  ],
  "review": {
    "approved_for_release": false,
    "security_review": "not_run",
    "license_review": "not_run"
  }
}
```

Save the JSON to a file and run `python -B <flow-parity>/scripts/flow_parity.py gate <file.json> --json`. The recorded gate should be blocked because review is missing. For a real project bind evidence to the exact build, inspect its contents and verify security and rights separately.
