import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from calculate_value import linear_break_even, compare_scenarios
from test_calculate_value import sample


class BreakEvenTests(unittest.TestCase):
    def test_cli_threshold_and_scenarios(self):
        script = Path(__file__).resolve().parents[1] / "scripts" / "calculate_value.py"

        def run(mode, value):
            result = subprocess.run([sys.executable, "-B", str(script), mode],
                                    input=json.dumps(value), text=True, capture_output=True,
                                    timeout=15, check=False)
            return result.returncode, json.loads(result.stdout)

        threshold = {"schema_version": 1, "currency": "RUB", "minor_unit_exponent": 2,
                     "fixed_cost_minor": 101, "benefit_per_unit_minor": 30, "cost_per_unit_minor": 10}
        code, result = run("--linear-break-even", threshold)
        self.assertEqual((code, result["minimum_units"]), (0, 6))
        threshold["fixed_cost_minor"] = None
        self.assertEqual(run("--linear-break-even", threshold)[0], 1)
        threshold["fixed_cost_minor"] = True
        self.assertEqual(run("--linear-break-even", threshold)[1]["reason"], "NUMBER_INVALID")
        a, b = sample(), sample()
        b["cashflow_complete"] = False
        code, result = run("--compare-scenarios", {"base": a, "unknown": b})
        self.assertEqual((code, result["status"]), (1, "INSUFFICIENT_DATA"))
        b["currency"] = "USD"
        self.assertEqual(run("--compare-scenarios", {"base": a, "other": b})[1]["reason"],
                         "SCENARIO_BASIS_MISMATCH")

    def test_rounding_and_margin(self):
        self.assertEqual(linear_break_even(101, 30, 10)["minimum_units"], 6)
        self.assertEqual(linear_break_even(100, 30, 10)["minimum_units"], 5)

    def test_no_positive_margin(self):
        self.assertEqual(linear_break_even(1, 10, 10)["status"], "UNREACHABLE")
        self.assertIsNone(linear_break_even(1, 5, 10)["minimum_units"])
        self.assertEqual(linear_break_even(0, 0, 10)["minimum_units"], 0)

    def test_unknown_and_invalid(self):
        self.assertEqual(linear_break_even(None, 10, 2)["status"], "INSUFFICIENT_DATA")
        for value in (True, -1, 1.5):
            with self.assertRaises(ValueError):
                linear_break_even(value, 10, 2)

    def test_scenario_comparison(self):
        a = sample()
        b = sample()
        b["months"][0]["benefits"][0]["amount_minor"] = 0
        rows = compare_scenarios({"base": a, "conservative": b})
        self.assertEqual(rows["base"]["financial"]["net_minor"] -
                         rows["conservative"]["financial"]["net_minor"], 5000000)
        b["currency"] = "USD"
        with self.assertRaises(ValueError):
            compare_scenarios({"base": a, "other": b})
