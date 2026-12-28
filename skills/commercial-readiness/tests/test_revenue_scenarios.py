import copy
import json
import pathlib
import re
import subprocess
import sys
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import revenue_scenarios as model


def example():
    baseline = {"id": "base", "units": 100, "price_minor": 1000, "variable_minor": 600,
                "fixed_minor": 5000, "demand_units": 120, "capacity_units": 150, "source": "synthetic-base"}
    variant = {**baseline, "id": "price-test", "units": 90, "price_minor": 1200, "source": "synthetic-test"}
    return {"schema_version": 1, "currency": "RUB", "unit": "ORDER",
            "period": {"start": "2026-01-01", "end": "2026-02-01"},
            "baseline": baseline, "scenarios": [variant]}


class RevenueScenarioTests(unittest.TestCase):
    def test_sensitivity_and_threshold(self):
        result = model.evaluate(example())
        row = result["scenarios"][0]
        self.assertEqual(row["net_revenue_minor"], 108000)
        self.assertEqual(row["operating_minor"], 49000)
        self.assertEqual(row["operating_delta_minor"], 14000)
        self.assertEqual(row["match_baseline_units"], 67)
        self.assertEqual(result["causality"], "NOT_ESTABLISHED")

    def test_unknown_is_not_zero_and_no_margin_threshold(self):
        data = example()
        data["scenarios"][0]["variable_minor"] = None
        result = model.evaluate(data)
        self.assertEqual(result["status"], "PARTIAL_INPUTS")
        row = result["scenarios"][0]
        self.assertIsNone(row["operating_delta_minor"])
        self.assertIsNone(row["match_baseline_units"])
        data["scenarios"][0]["variable_minor"] = 1300
        row = model.evaluate(data)["scenarios"][0]
        self.assertLess(row["operating_minor"], 0)
        self.assertIsNone(row["match_baseline_units"])

    def test_constraints_and_invalid_inputs(self):
        data = example()
        data["scenarios"][0]["demand_units"] = 80
        self.assertEqual(model.evaluate(data)["scenarios"][0]["feasibility"], "EXCEEDS_DECLARED_LIMIT")
        for field, value in (("units", True), ("price_minor", -1), ("fixed_minor", 10**30), ("id", "base"),
                             ("source", "")):
            data = example()
            data["scenarios"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                model.evaluate(data)

    def test_cli_rejects_duplicate_keys(self):
        result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "revenue_scenarios.py")],
                                input='{"schema_version":1,"schema_version":1}', capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout), {"status": "INVALID"})

    def test_threshold_outside_model_bound_is_not_feasible(self):
        data = example()
        data["baseline"]["units"] = 10**9
        data["scenarios"][0].update(price_minor=601, variable_minor=600, demand_units=None, capacity_units=None)
        row = model.evaluate(data)["scenarios"][0]
        self.assertGreater(row["match_baseline_units"], model.MAX_UNITS)
        self.assertEqual(row["threshold_status"], "EXCEEDS_MODEL_LIMIT")

    def test_zero_margin_and_unknown_limits(self):
        data = example()
        data["scenarios"][0].update(price_minor=600, variable_minor=600, demand_units=None)
        row = model.evaluate(data)["scenarios"][0]
        self.assertEqual(row["threshold_status"], "UNREACHABLE_NONPOSITIVE_MARGIN")
        self.assertEqual(row["feasibility"], "LIMITS_UNKNOWN")
        data["baseline"]["fixed_minor"] = None
        row = model.evaluate(data)["scenarios"][0]
        self.assertEqual(row["threshold_status"], "UNKNOWN_INPUT")
        self.assertIsNone(row["operating_delta_minor"])

    def test_bilingual_example(self):
        refs = SCRIPTS.parent / "references"
        samples = []
        for name in ("REVENUE_SCENARIOS.md", "REVENUE_SCENARIOS.en.md"):
            blocks = re.findall(r"```json\s*\n(.*?)\n```", (refs / name).read_text(encoding="utf-8"), re.S)
            self.assertEqual(len(blocks), 1)
            samples.append(json.loads(blocks[0]))
        self.assertEqual(samples[0], samples[1])
        self.assertEqual(model.evaluate(samples[0])["scenarios"][0]["operating_delta_minor"], 14000)
