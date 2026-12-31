import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from fractions import Fraction

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import calculate_value as cv


def item(key, kind, value, basis="MEASURED"):
    return {"effect_id": key, "kind": kind, "amount_minor": value,
            "basis": basis, "evidence_ref": "synthetic-fixture"}


def sample():
    return {"schema_version": 1, "currency": "RUB", "minor_unit_exponent": 2,
            "cashflow_complete": True,
            "opening_costs": [item("setup", "implementation", 12000000)],
            "months": [{"month": n, "volume": 100, "affected": 100,
                        "before_minutes": 480, "after_minutes": 60,
                        "capacity_basis": "MEASURED", "capacity_evidence_ref": "synthetic-time",
                        "benefits": [item("hire", "avoided_hiring", 5000000)],
                        "costs": [item("support", "maintenance", 2000000)]}
                       for n in range(1, 13)]}


class ValueTests(unittest.TestCase):
    def test_owner_example(self):
        result = cv.calculate(sample())
        self.assertEqual(result["status"], "CALCULATED")
        self.assertEqual(result["freed_minutes"], 12 * 700 * 60)
        f = result["financial"]
        self.assertEqual((f["benefits_minor"], f["tco_minor"], f["net_minor"]),
                         (60000000, 36000000, 24000000))
        self.assertEqual(Fraction(f["roi_percent"]["numerator"], f["roi_percent"]["denominator"]), Fraction(200, 3))
        self.assertEqual((f["payback_month"], f["sustained_payback_month"]), (4, 4))
        self.assertFalse(result["decision_authorized"])

    def test_time_not_money_and_negative_roi(self):
        value = sample()
        for row in value["months"]:
            row["benefits"] = []
        result = cv.calculate(value)
        self.assertEqual(result["freed_minutes"], 504000)
        self.assertEqual(result["financial"]["benefits_minor"], 0)
        self.assertEqual(result["financial"]["roi_percent"]["numerator"], -3600000000)
        self.assertIsNone(result["financial"]["payback_month"])

    def test_zero_cost(self):
        value = sample()
        value["opening_costs"] = []
        for row in value["months"]:
            row["costs"] = []
        result = cv.calculate(value)["financial"]
        self.assertIsNone(result["roi_percent"])
        self.assertEqual(result["payback_status"], "NO_OBSERVED_DEFICIT")

    def test_unknown_not_zero_and_incomplete(self):
        value = sample()
        value["months"][0]["benefits"][0].update(amount_minor=None, basis="UNKNOWN")
        result = cv.calculate(value)
        self.assertEqual(result["status"], "INSUFFICIENT_DATA")
        self.assertIsNone(result["financial"])
        self.assertEqual(result["unknown_cash_items"], 1)
        self.assertTrue(all(r["cumulative_minor"] is None for r in result["months"]))
        self.assertEqual(result["freed_minutes"], 504000)
        value = sample()
        value["cashflow_complete"] = False
        self.assertIsNone(cv.calculate(value)["financial"])

    def test_unknown_capacity_keeps_cash_calculation_separate(self):
        value = sample()
        value["months"][0].update(affected=None, capacity_basis="UNKNOWN")
        result = cv.calculate(value)
        self.assertEqual(result["status"], "INSUFFICIENT_DATA")
        self.assertIsNone(result["freed_minutes"])
        self.assertEqual(result["financial"]["net_minor"], 24000000)

    def test_duplicate_effect_across_benefit_and_cost(self):
        value = sample()
        value["months"][0]["costs"][0]["effect_id"] = "HIRE"
        with self.assertRaisesRegex(cv.ValueErrorInput, "DUPLICATE_EFFECT"):
            cv.calculate(value)

    def test_opening_effect_cannot_be_charged_again(self):
        value = sample()
        value["months"][2]["costs"][0]["effect_id"] = "SETUP"
        with self.assertRaisesRegex(cv.ValueErrorInput, "DUPLICATE_EFFECT"):
            cv.calculate(value)

    def test_delayed_investment(self):
        value = sample()
        value["opening_costs"] = []
        value["months"][1]["costs"].append(item("delayed-setup", "implementation", 12000000))
        f = cv.calculate(value)["financial"]
        self.assertEqual((f["payback_month"], f["sustained_payback_month"]), (4, 4))

    def test_ramp_and_quality_cost(self):
        value = sample()
        value["months"][0].update(affected=20, after_minutes=600, benefits=[])
        value["months"][0]["costs"].append(item("rework", "quality", 1000000, "ASSUMPTION"))
        result = cv.calculate(value)
        self.assertEqual(result["months"][0]["freed_minutes"], -2400)
        self.assertEqual(result["financial"]["net_minor"], 18000000)
        self.assertTrue(result["assumption_present"])

    def test_payback_can_reverse(self):
        value = sample()
        value["months"][4]["costs"].append(item("repair", "maintenance", 10000000))
        f = cv.calculate(value)["financial"]
        self.assertEqual((f["payback_month"], f["sustained_payback_month"]), (4, 8))

    def test_invalid_inputs(self):
        changes = [("month", 2), ("affected", 101), ("volume", True),
                   ("before_minutes", -1), ("after_minutes", 0.5),
                   ("capacity_basis", "UNKNOWN")]
        for key, bad in changes:
            value = sample()
            value["months"][0][key] = bad
            with self.subTest(key=key), self.assertRaises(cv.ValueErrorInput):
                cv.calculate(value)
        value = sample()
        value["opening_costs"][0]["amount_minor"] = None
        with self.assertRaisesRegex(cv.ValueErrorInput, "BASIS_INVALID"):
            cv.calculate(value)

    def test_cli_and_redaction(self):
        def invoke(raw):
            p = subprocess.run([sys.executable, "-B", str(SCRIPTS / "calculate_value.py")],
                               input=raw, capture_output=True, timeout=15, check=False)
            return p.returncode, json.loads(p.stdout)
        code, result = invoke(json.dumps(sample()).encode())
        self.assertEqual(code, 0)
        self.assertNotIn("synthetic-fixture", json.dumps(result))
        value = copy.deepcopy(sample())
        value["cashflow_complete"] = False
        self.assertEqual(invoke(json.dumps(value).encode())[0], 1)
        self.assertEqual(invoke(b'{"a":1,"a":2}')[1]["reason"], "DUPLICATE_KEY")
        self.assertEqual(invoke(b" " * (cv.MAX_BYTES + 1))[1]["reason"], "INPUT_LIMIT")


class PriceTests(unittest.TestCase):
    def test_require_one_unambiguous_cost_kind(self):
        scenario = sample()
        data = {"scenario": scenario, "cost_effect_id": "missing"}
        with self.assertRaisesRegex(cv.ValueErrorInput, "PRICE_NOT_FOUND"):
            cv.price_document(data)
        data["cost_effect_id"] = "support"
        row = scenario["months"][0]
        row["costs"][0]["kind"] = "labor"
        with self.assertRaisesRegex(cv.ValueErrorInput, "PRICE_AMBIGUOUS"):
            cv.price_document(data)
        row["costs"] = []
        row["benefits"][0]["effect_id"] = "SUPPORT"
        with self.assertRaisesRegex(cv.ValueErrorInput, "PRICE_AMBIGUOUS"):
            cv.price_document(data)

    def test_zero_ceiling_is_distinct_from_unreachable(self):
        scenario = sample()
        data = {"scenario": scenario, "cost_effect_id": "setup"}
        for month in scenario["months"]:
            month["benefits"][0].update(amount_minor=2000000, basis="ASSUMPTION")
        result = cv.price_document(data)
        self.assertTrue(result["assumption_present"])
        self.assertEqual((result["status"], result["max_total_price_minor"]), ("CALCULATED", 0))
        scenario["months"][0]["benefits"][0]["amount_minor"] -= 1
        result = cv.price_document(data)
        self.assertEqual((result["status"], result["max_total_price_minor"]), ("UNREACHABLE", None))

    def test_solve_for_unknown_recurring_price_without_filling_other_gaps(self):
        scenario = sample()
        data = {"scenario": scenario, "cost_effect_id": "support"}
        for month in scenario["months"]:
            month["costs"][0].update(amount_minor=None, basis="UNKNOWN")
        original = copy.deepcopy(data)
        result = cv.price_document(data)
        self.assertEqual((result["status"], result["max_total_price_minor"]),
                         ("CALCULATED", 48000000))
        self.assertEqual(data, original)
        scenario["cashflow_complete"] = False
        self.assertIsNone(cv.price_document(data)["max_total_price_minor"])
        scenario["cashflow_complete"] = True
        scenario["months"][0]["benefits"][0].update(amount_minor=None, basis="UNKNOWN")
        result = cv.price_document(data)
        self.assertEqual(result["status"], "INSUFFICIENT_DATA")
        self.assertIsNone(result["max_total_price_minor"])

    def test_ceiling_replaces_selected_price_only(self):
        scenario = sample()
        data = {"scenario": scenario, "cost_effect_id": "SETUP"}
        run = subprocess.run([sys.executable, "-B", str(SCRIPTS / "calculate_value.py"),
                              "--price-ceiling"], input=json.dumps(data), text=True,
                             capture_output=True, timeout=15, check=False)
        self.assertEqual(run.returncode, 0, run.stderr)
        result = json.loads(run.stdout)
        self.assertEqual(result["max_total_price_minor"], 36000000)
        self.assertEqual(result["other_costs_minor"], 24000000)
        self.assertFalse(result["decision_authorized"])
        self.assertNotIn("synthetic-fixture", run.stdout)
        for price, net in ((36000000, 0), (36000001, -1)):
            scenario["opening_costs"][0]["amount_minor"] = price
            self.assertEqual(cv.calculate(scenario)["financial"]["net_minor"], net)


class ContributionTests(unittest.TestCase):
    def fixture(self):
        def measured(value):
            return {"value": value, "basis": "MEASURED", "evidence_ref": "synthetic"}
        return {"schema_version": 1, "currency": "RUB", "minor_unit_exponent": 2,
                "period": "month", "unit": "order", "capacity": measured(100),
                "demand": measured(40), "margin_per_unit_minor": measured(2500)}

    def test_demand_and_capacity_limit_contribution(self):
        data = self.fixture()
        result = cv.contribution_document(data)
        self.assertEqual((result["incremental_units"], result["contribution_minor"]), (40, 100000))
        data["capacity"]["value"] = 20
        self.assertEqual(cv.contribution_document(data)["contribution_minor"], 50000)
        data["margin_per_unit_minor"]["value"] = -100
        self.assertEqual(cv.contribution_document(data)["contribution_minor"], -2000)


    def test_cli_reports_unknown_without_posting_cash(self):
        data = self.fixture()
        data["capacity"].update(value=None, basis="UNKNOWN")
        script = SCRIPTS / "calculate_value.py"
        run = subprocess.run([sys.executable, "-B", str(script), "--incremental-contribution"],
                             input=json.dumps(data), text=True, capture_output=True, check=False)
        self.assertEqual(run.returncode, 1)
        result = json.loads(run.stdout)
        self.assertEqual(result["status"], "INSUFFICIENT_DATA")
        self.assertFalse(result["cashflow_posted"])

    def test_unknown_zero_and_assumption_remain_distinct(self):
        data = self.fixture()
        data["demand"].update(value=None, basis="UNKNOWN")
        self.assertIsNone(cv.contribution_document(data)["contribution_minor"])
        data["demand"].update(value=0, basis="ASSUMPTION")
        result = cv.contribution_document(data)
        self.assertEqual(result["contribution_minor"], 0)
        self.assertTrue(result["assumption_present"])
        self.assertFalse(result["cashflow_posted"])
        data["demand"]["basis"] = "UNKNOWN"
        with self.assertRaises(cv.ValueErrorInput):
            cv.contribution_document(data)


if __name__ == "__main__":
    unittest.main()
