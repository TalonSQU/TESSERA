"""Exercise the pricing checker with synthetic prices for actual catalog IDs."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/commercial-readiness/scripts/pricing_integrity.py"
spec = importlib.util.spec_from_file_location("pricing_integrity", SCRIPT)
pricing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pricing)


class CommercialPricingSelfUseTests(unittest.TestCase):
    def test_catalog_ids_with_synthetic_amounts(self):
        catalog = json.loads((ROOT / "CATALOG.json").read_text(encoding="utf-8"))
        ids = [row["id"] for row in catalog["skills"]][:2]
        self.assertEqual(len(ids), 2)
        quote = {"schema_version": 1, "currency": "RUB",
                 "catalog": {ids[0]: 100, ids[1]: 200},
                 "lines": [{"sku": ids[0], "quantity": 2, "unit_minor": 100},
                           {"sku": ids[1], "quantity": 1, "unit_minor": 200}],
                 "discount_minor": 0, "shipping_minor": 0, "total_minor": 400}
        self.assertEqual(pricing.evaluate(quote)["status"], "MATCH_RECORDED")
        quote["lines"][0]["unit_minor"] = 1
        self.assertEqual(pricing.evaluate(quote)["status"], "MISMATCH_RECORDED")
