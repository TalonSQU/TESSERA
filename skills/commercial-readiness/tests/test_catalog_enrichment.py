import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import catalog_enrichment as check


def fixture():
    return {"schema_version": 1, "as_of": "2026-12-28", "max_age_days": 30,
            "expected": [{"sku": "A", "variant": "red", "attributes": ["material"]}],
            "attributes": [{"sku": "A", "variant": "red", "attribute": "material",
                            "value": "cotton", "unit": None, "source": "spec-1",
                            "observed_on": "2026-12-20", "verification": "VERIFIED"}],
            "images": [{"sku": "A", "variant": "red", "asset_id": "img-1",
                        "sha256": "a" * 64, "rights": "VERIFIED", "rights_source": "license-1"}]}


class CatalogEnrichmentTests(unittest.TestCase):
    def test_complete_record(self):
        result = check.evaluate(fixture())
        self.assertEqual(result["status"], "COMPLETE_RECORDED")
        self.assertEqual(result["source_authenticity"], "NOT_VERIFIED")
        self.assertEqual(result["attributes_covered"], 1)

    def test_foreign_variant_does_not_cover(self):
        data = fixture()
        data["attributes"][0]["variant"] = "blue"
        result = check.evaluate(data)
        self.assertEqual(result["attributes_covered"], 0)
        self.assertIn("UNEXPECTED_VARIANT", [x["code"] for x in result["findings"]])

    def test_stale_conflict_and_missing_rights(self):
        for field, value, code in (("observed_on", "2026-01-01", "STALE_ATTRIBUTE"),
                                   ("verification", "CONFLICT", "UNVERIFIED_ATTRIBUTE"),
                                   ("source", None, "UNVERIFIED_ATTRIBUTE")):
            with self.subTest(field=field):
                data = fixture()
                data["attributes"][0][field] = value
                self.assertIn(code, [x["code"] for x in check.evaluate(data)["findings"]])
        data = fixture()
        data["images"][0]["rights_source"] = None
        self.assertIn("IMAGE_RIGHTS_UNKNOWN", [x["code"] for x in check.evaluate(data)["findings"]])

    def test_duplicates_and_future_dates_rejected(self):
        for group in ("expected", "attributes", "images"):
            with self.subTest(group=group):
                data = fixture()
                data[group].append(copy.deepcopy(data[group][0]))
                with self.assertRaises(ValueError):
                    check.evaluate(data)
        data = fixture()
        data["attributes"][0]["observed_on"] = "2027-01-01"
        with self.assertRaises(ValueError):
            check.evaluate(data)

    def test_missing_attribute_and_image_are_not_pass(self):
        data = fixture()
        data["attributes"] = []
        data["images"] = []
        result = check.evaluate(data)
        self.assertEqual(result["status"], "INCOMPLETE_RECORDED")
        self.assertEqual({x["code"] for x in result["findings"]},
                         {"MISSING_ATTRIBUTE", "MISSING_IMAGE"})

    def test_age_boundary_and_unknown_digest(self):
        data = fixture()
        data["max_age_days"] = 8
        self.assertEqual(check.evaluate(data)["status"], "COMPLETE_RECORDED")
        data["max_age_days"] = 7
        data["images"][0]["sha256"] = None
        codes = {x["code"] for x in check.evaluate(data)["findings"]}
        self.assertEqual(codes, {"STALE_ATTRIBUTE", "IMAGE_DIGEST_UNKNOWN"})

    def test_cli_and_invalid_json(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            command = [sys.executable, "-B", check.__file__, "--input", str(path)]
            path.write_text(json.dumps(fixture()), encoding="utf-8")
            run = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0)
            self.assertEqual(len(json.loads(run.stdout)["input_sha256"]), 64)
            data = fixture()
            data["images"] = []
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
            for raw in ('{"x":1,"x":2}', " " * (check.LIMIT + 1)):
                path.write_text(raw, encoding="utf-8")
                self.assertEqual(subprocess.run(command, capture_output=True).returncode, 2)


if __name__ == "__main__":
    unittest.main()
