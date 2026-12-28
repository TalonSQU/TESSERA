import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import revenue_snapshot as check


def fixture():
    return {"schema_version": 1, "currency": "RUB", "period": {"start": "2026-01-01", "end": "2026-02-01"},
            "cohorts": {
                "baseline": {"orders": 10, "gross_minor": 10000, "refund_minor": 1000,
                             "variable_cost_minor": 5000, "source": "synthetic-base"},
                "variant": {"orders": 12, "gross_minor": 12000, "refund_minor": 1000,
                            "variable_cost_minor": 6000, "source": "synthetic-variant"}}}


class RevenueTests(unittest.TestCase):
    def test_calculates_net_and_contribution(self):
        result = check.evaluate(fixture())
        self.assertEqual(result["cohorts"]["baseline"]["net_minor"], 9000)
        self.assertEqual(result["cohorts"]["variant"]["contribution_minor"], 5000)
        self.assertEqual(result["contribution_delta_minor"], 1000)
        self.assertEqual(result["causality"], "NOT_ESTABLISHED")

    def test_unknown_cost_is_not_zero(self):
        data = fixture()
        data["cohorts"]["variant"]["variable_cost_minor"] = None
        result = check.evaluate(data)
        self.assertIsNone(result["cohorts"]["variant"]["contribution_minor"])
        self.assertIsNone(result["contribution_delta_minor"])

    def test_invalid_refunds_and_numbers(self):
        for field, value in (("refund_minor", 10001), ("orders", True), ("gross_minor", -1),
                             ("variable_cost_minor", 1.5), ("source", "")):
            with self.subTest(field=field):
                data = fixture()
                data["cohorts"]["baseline"][field] = value
                with self.assertRaises(ValueError):
                    check.evaluate(data)

    def test_zero_orders_and_period(self):
        data = fixture()
        data["cohorts"]["baseline"] = dict(orders=0, gross_minor=0, refund_minor=0,
                                            variable_cost_minor=0, source="synthetic")
        self.assertIsNone(check.evaluate(data)["cohorts"]["baseline"]["net_per_order_minor"])
        data["period"]["end"] = data["period"]["start"]
        with self.assertRaises(ValueError):
            check.evaluate(data)

    def test_cli_and_duplicate_keys(self):
        command = [sys.executable, "-B", check.__file__]
        run = subprocess.run(command, input=json.dumps(fixture()), text=True, capture_output=True)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(len(json.loads(run.stdout)["input_sha256"]), 64)
        for raw in ('{"x":1,"x":2}', 'NaN', ' ' * (check.LIMIT + 1)):
            self.assertEqual(subprocess.run(command, input=raw, text=True,
                                            capture_output=True).returncode, 2)

    def test_negative_contribution_is_preserved(self):
        data = fixture()
        data["cohorts"]["variant"]["variable_cost_minor"] = 15000
        self.assertEqual(check.evaluate(data)["cohorts"]["variant"]["contribution_minor"], -4000)

    def test_bilingual_examples_match(self):
        refs = Path(__file__).resolve().parents[1] / "references"
        examples = []
        for name in ("REVENUE.md", "REVENUE.en.md"):
            text = (refs / name).read_text(encoding="utf-8")
            examples.append(json.loads(text.split("```json\n", 1)[1].split("```", 1)[0]))
        self.assertEqual(examples[0], examples[1])
        self.assertEqual(check.evaluate(examples[0])["contribution_delta_minor"], 1000)


if __name__ == "__main__":
    unittest.main()
