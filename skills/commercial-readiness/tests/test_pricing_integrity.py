import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pricing_integrity as check


def fixture():
    return {"schema_version": 1, "currency": "RUB",
            "catalog": {"A": 1250, "B": 300},
            "lines": [{"sku": "A", "quantity": 2, "unit_minor": 1250},
                      {"sku": "B", "quantity": 1, "unit_minor": 300}],
            "discount_minor": 100, "shipping_minor": 200, "total_minor": 2900}


class PricingTests(unittest.TestCase):
    def test_match(self):
        result = check.evaluate(fixture())
        self.assertEqual(result["status"], "MATCH_RECORDED")
        self.assertEqual(result["expected_total_minor"], 2900)
        self.assertEqual(result["source_authenticity"], "NOT_VERIFIED")

    def test_unit_price(self):
        data = fixture()
        data["lines"][0]["unit_minor"] = 1
        self.assertIn("UNIT_PRICE_MISMATCH", [x["code"] for x in check.evaluate(data)["findings"]])

    def test_total(self):
        data = fixture()
        data["total_minor"] += 1
        self.assertEqual(check.evaluate(data)["findings"], [{"code": "TOTAL_MISMATCH"}])

    def test_unknown_sku(self):
        data = fixture()
        data["lines"][0]["sku"] = "missing"
        result = check.evaluate(data)
        self.assertIsNone(result["expected_total_minor"])
        self.assertEqual(result["status"], "MISMATCH_RECORDED")

    def test_discount(self):
        data = fixture()
        data["discount_minor"] = 2801
        self.assertEqual(check.evaluate(data)["findings"], [{"code": "DISCOUNT_EXCEEDS_SUBTOTAL"}])

    def test_invalid_values(self):
        for value in (True, -1, 1.5, "12", None, check.MAX_AMOUNT + 1):
            with self.subTest(value=value):
                data = fixture()
                data["total_minor"] = value
                with self.assertRaises(ValueError):
                    check.evaluate(data)

    def test_duplicate_sku(self):
        data = fixture()
        data["lines"].append(copy.deepcopy(data["lines"][0]))
        with self.assertRaises(ValueError):
            check.evaluate(data)

    def test_invalid_quantity(self):
        for value in (0, True, 1001, "1"):
            with self.subTest(value=value):
                data = fixture()
                data["lines"][0]["quantity"] = value
                with self.assertRaises(ValueError):
                    check.evaluate(data)

    def test_invalid_contract(self):
        for change in ({"currency": "rub"}, {"schema_version": True},
                       {"catalog": {}}, {"lines": []}, {"extra": 1}):
            with self.subTest(change=change):
                data = fixture()
                data.update(change)
                with self.assertRaises(ValueError):
                    check.evaluate(data)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "quote.json"
            command = [sys.executable, "-B", str(Path(check.__file__)), "--input", str(path)]
            path.write_text(json.dumps(fixture()), encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            data = fixture()
            data["total_minor"] = 0
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
            path.write_text('{"a":1,"a":2}', encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)
            path.write_bytes(b" " * (check.LIMIT + 1))
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
