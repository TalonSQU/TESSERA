"""Check the recorded pilot's arithmetic and unknown-data boundary offline."""
import importlib.util
import json
from pathlib import Path
import statistics
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/customer-value-assessment/scripts/calculate_value.py"
spec = importlib.util.spec_from_file_location("pilot_value_model", SCRIPT)
model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(model)


class CustomerValuePilotTests(unittest.TestCase):
    def test_unknown_inputs_do_not_produce_roi(self):
        data = json.loads((ROOT / "docs/customer-value-pilot.json").read_text(encoding="utf-8"))
        result = model.calculate(data["scenario"])
        self.assertEqual(result["status"], "INSUFFICIENT_DATA")
        self.assertIsNone(result["financial"])
        self.assertIsNone(result["freed_minutes"])
        self.assertFalse(result["decision_authorized"])

    def test_observation_summary(self):
        data = json.loads((ROOT / "docs/customer-value-pilot.json").read_text(encoding="utf-8"))
        rows = data["observations"]
        self.assertEqual(len({row["run_id"] for row in rows}), 3)
        self.assertEqual(statistics.median(row["job_span_seconds"] for row in rows), 691)
        for row in rows:
            self.assertEqual(row["successful_jobs"], row["total_jobs"])
            self.assertEqual(row["attempt"], 1)
            self.assertEqual(len(row["history_shard_seconds"]), 4)
            self.assertGreaterEqual(row["job_span_seconds"], max(row["history_shard_seconds"]))


if __name__ == "__main__":
    unittest.main()
