import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/conversion_snapshot.py"
spec = importlib.util.spec_from_file_location("conversion_snapshot", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def fixture():
    return {"schema_version": 1, "period": {"start": "2026-01-01", "end": "2026-02-01"},
            "unit": "SESSION", "segment": "synthetic",
            "stages": ["visit", "cart", "order"],
            "cohorts": {"baseline": {"counts": [100, 40, 10], "evidence_ref": "synthetic:baseline"},
                        "variant": {"counts": [100, 50, 15], "evidence_ref": "synthetic:variant"}}}


class ConversionTests(unittest.TestCase):
    def test_rates_and_differences(self):
        result = module.evaluate(fixture())
        row = result["stages"][2]
        self.assertEqual(row["baseline_overall_pct"], "10.00")
        self.assertEqual(row["variant_overall_pct"], "15.00")
        self.assertEqual(row["overall_delta_pp"], "5.00")
        self.assertEqual(row["baseline_step_pct"], "25.00")
        self.assertEqual(row["variant_step_pct"], "30.00")
        self.assertEqual(row["step_delta_pp"], "5.00")
        self.assertEqual(result["causality"], "NOT_ESTABLISHED")
        self.assertEqual(result["uncertainty"], "NOT_CALCULATED")

    def test_zero_denominators_are_unknown(self):
        data = fixture()
        data["cohorts"]["baseline"]["counts"] = [0, 0, 0]
        row = module.evaluate(data)["stages"][2]
        self.assertIsNone(row["baseline_overall_pct"])
        self.assertIsNone(row["baseline_step_pct"])
        self.assertIsNone(row["overall_delta_pp"])

    def test_round_after_difference(self):
        self.assertEqual(module.percent(module.Fraction(1, 3)), "33.33")
        self.assertEqual(module.percent(module.Fraction(2, 3) - module.Fraction(1, 3)), "33.33")

    def test_invalid_inputs(self):
        cases = []
        for field, value in (("schema_version", True), ("unit", "EVENT"),
                             ("stages", ["visit", "visit"]), ("segment", "")):
            data = fixture()
            data[field] = value
            cases.append(data)
        for values in ([100, 40, 41], [100, -1, 0], [100, True, 0], [100, 2], [10**13, 1, 0]):
            data = fixture()
            data["cohorts"]["baseline"]["counts"] = values
            cases.append(data)
        data = fixture()
        data["period"]["end"] = "2026-01-01"
        cases.append(data)
        data = fixture()
        data["cohorts"]["variant"]["evidence_ref"] = ""
        cases.append(data)
        for data in cases:
            with self.subTest(data=data), self.assertRaises(ValueError):
                module.evaluate(data)

    def test_cli_and_duplicate_keys(self):
        run = subprocess.run([sys.executable, "-B", str(SCRIPT)], input=json.dumps(fixture()),
                             text=True, capture_output=True, check=False)
        self.assertEqual(run.returncode, 0)
        self.assertEqual(json.loads(run.stdout)["status"], "CALCULATED_FROM_DECLARED_COUNTS")
        for raw in ('{"schema_version":1,"schema_version":1}', '{"x":NaN}', '{broken'):
            run = subprocess.run([sys.executable, "-B", str(SCRIPT)], input=raw,
                                 text=True, capture_output=True, check=False)
            self.assertEqual(run.returncode, 2)
            self.assertEqual(json.loads(run.stdout), {"status": "INVALID"})


    def test_documented_examples(self):
        base = SCRIPT.parents[1] / 'references'
        fence = chr(96) * 3
        for name in ('CONVERSION.md', 'CONVERSION.en.md'):
            doc = (base / name).read_text(encoding='utf-8')
            example = json.loads(doc.split(fence + 'json\n', 1)[1].split('\n' + fence, 1)[0])
            self.assertEqual(example, fixture())
            self.assertEqual(module.evaluate(example)['stages'][-1]['overall_delta_pp'], '5.00')


if __name__ == "__main__":
    unittest.main()
