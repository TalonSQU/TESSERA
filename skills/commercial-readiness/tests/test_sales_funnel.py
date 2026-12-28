import copy
import json
import pathlib
import re
import subprocess
import sys
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import sales_funnel as funnel


def example():
    cohort = {"unit": "LEAD", "segment": "retail", "period": {"start": "2026-01-01", "end": "2026-02-01"},
              "window_days": 30, "attribution": "first-touch", "source": "synthetic-base",
              "stages": [{"id": "lead", "definition": "lead-created", "count": 100},
                         {"id": "qualified", "definition": "sales-qualified", "count": 40},
                         {"id": "won", "definition": "closed-won", "count": 10}]}
    variant = copy.deepcopy(cohort)
    variant["source"] = "synthetic-variant"
    variant["stages"][1]["count"] = 50
    variant["stages"][2]["count"] = 15
    return {"schema_version": 1, "baseline": cohort, "variant": variant}


class SalesFunnelTests(unittest.TestCase):
    def test_nested_rates_and_percentage_points(self):
        result = funnel.evaluate(example())
        self.assertEqual(result["status"], "CALCULATED_FROM_DECLARED_COUNTS")
        self.assertEqual(result["stages"][2]["overall_delta_pp"], "5.00")
        self.assertEqual(result["stages"][2]["step_delta_pp"], "5.00")
        self.assertEqual(result["causality"], "NOT_ESTABLISHED")
        self.assertEqual(result["evidence"], "NOT_VERIFIED")

    def test_mismatched_context_never_compares(self):
        for field, value in (("unit", "ACCOUNT"), ("segment", "other"), ("window_days", 14),
                             ("attribution", "last-touch"), ("period", {"start": "2026-02-01", "end": "2026-03-01"})):
            data = example()
            data["variant"][field] = value
            with self.subTest(field=field):
                result = funnel.evaluate(data)
                self.assertEqual(result["status"], "NOT_COMPARABLE")
                self.assertEqual(result["stages"], [])
        data = example()
        data["variant"]["stages"][1]["definition"] = "marketing-qualified"
        self.assertEqual(funnel.evaluate(data)["status"], "NOT_COMPARABLE")

    def test_missing_and_zero_are_distinct(self):
        data = example()
        data["baseline"]["stages"][1]["count"] = None
        self.assertEqual(funnel.evaluate(data)["status"], "INCOMPLETE")
        data = example()
        for row in data["baseline"]["stages"]:
            row["count"] = 0
        self.assertIsNone(funnel.evaluate(data)["stages"][1]["baseline_overall_pct"])

    def test_invalid_counts_and_duplicate_stages_rejected(self):
        for field, value in (("count", 101), ("count", True), ("count", -1), ("id", "lead")):
            data = example()
            data["baseline"]["stages"][1][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                funnel.evaluate(data)

    def test_cli_invalid_and_valid(self):
        command = [sys.executable, "-B", str(SCRIPTS / "sales_funnel.py")]
        result = subprocess.run(command, input=json.dumps(example()), text=True, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["status"], "CALCULATED_FROM_DECLARED_COUNTS")
        result = subprocess.run(command, input='{"schema_version":1,"schema_version":1}', text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout), {"status": "INVALID"})

    def test_published_synthetic_example_and_bilingual_references(self):
        references = SCRIPTS.parent / "references"
        samples = []
        for name in ("SALES_FUNNEL.md", "SALES_FUNNEL.en.md"):
            text = (references / name).read_text(encoding="utf-8")
            blocks = re.findall(r"```json\s*\n(.*?)\n```", text, re.S)
            self.assertEqual(len(blocks), 1)
            samples.append(json.loads(blocks[0]))
        self.assertEqual(samples[0], samples[1])
        data = samples[0]
        result = funnel.evaluate(data)
        self.assertEqual(result["stages"][-1]["overall_delta_pp"], "5.00")
        self.assertEqual(result["stages"][-1]["step_delta_pp"], "5.00")

    def test_order_period_window_and_source_validation(self):
        for change in (lambda row: row["stages"].reverse(),
                       lambda row: row["period"].update(end="2026-01-01"),
                       lambda row: row["period"].update(end="2026-02-30"),
                       lambda row: row.update(window_days=0),
                       lambda row: row.update(window_days=True),
                       lambda row: row.update(source=""),
                       lambda row: row.update(unit="EVENT")):
            data = example()
            change(data["baseline"])
            with self.subTest(data=data), self.assertRaises(ValueError):
                funnel.evaluate(data)

    def test_missing_intermediate_stage_cannot_hide_non_nested_counts(self):
        data = example()
        data["baseline"]["stages"][1]["count"] = None
        data["baseline"]["stages"][2]["count"] = 101
        with self.assertRaisesRegex(ValueError, "NON_NESTED"):
            funnel.evaluate(data)
