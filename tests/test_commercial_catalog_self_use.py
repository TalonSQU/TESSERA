"""Use real catalog identifiers with explicitly synthetic enrichment evidence."""
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "catalog_enrichment", ROOT / "skills/commercial-readiness/scripts/catalog_enrichment.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


class CatalogSelfUseTests(unittest.TestCase):
    def test_synthetic_evidence_for_catalog_ids(self):
        catalog = json.loads((ROOT / "CATALOG.json").read_text(encoding="utf-8"))
        sku = catalog["skills"][0]["id"]
        data = {"schema_version": 1, "as_of": "2026-12-28", "max_age_days": 30,
                "expected": [{"sku": sku, "variant": "synthetic", "attributes": ["kind"]}],
                "attributes": [{"sku": sku, "variant": "synthetic", "attribute": "kind",
                                "value": "fixture", "unit": None, "source": "fixture",
                                "observed_on": "2026-12-28", "verification": "VERIFIED"}],
                "images": [{"sku": sku, "variant": "synthetic", "asset_id": "fixture",
                            "sha256": "a" * 64, "rights": "VERIFIED", "rights_source": "fixture"}]}
        self.assertEqual(check.evaluate(data)["status"], "COMPLETE_RECORDED")
        data["attributes"][0]["variant"] = "other"
        self.assertEqual(check.evaluate(data)["attributes_covered"], 0)
