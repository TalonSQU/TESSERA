import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from calculate_value import linear_break_even, compare_scenarios
from test_calculate_value import sample


class BreakEvenTests(unittest.TestCase):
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
