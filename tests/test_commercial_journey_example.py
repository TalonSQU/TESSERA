"""Check the documented synthetic journey using the existing FlowParity gate."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("flow_parity", ROOT / "skills/flow-parity/scripts/flow_parity.py")
flow = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flow)


class JourneyExampleTests(unittest.TestCase):
    def test_example_and_negative_controls(self):
        base = ROOT / "skills/commercial-readiness/references"
        docs = [(base / name).read_text(encoding="utf-8") for name in ("JOURNEY.md", "JOURNEY.en.md")]
        manifests = [json.loads(doc.split("```json\n", 1)[1].split("\n```", 1)[0]) for doc in docs]
        self.assertEqual(manifests[0], manifests[1])
        data = manifests[0]
        self.assertEqual(flow.validate(data), [])
        self.assertFalse(flow.evaluate(data)["recorded_gate_pass"])
        data["review"] = {"approved_for_release": True, "security_review": "passed", "license_review": "passed"}
        self.assertTrue(flow.evaluate(data)["recorded_gate_pass"])
        data["tests"][0]["status"] = "failed"
        self.assertFalse(flow.evaluate(data)["recorded_gate_pass"])
