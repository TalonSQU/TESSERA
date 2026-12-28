"""Exercise checkout evidence with a synthetic scenario, not a live store."""
import hashlib
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/commercial-readiness/scripts/checkout_assurance.py"
spec = importlib.util.spec_from_file_location("checkout_assurance", SCRIPT)
checkout = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checkout)


class CheckoutSelfUseTests(unittest.TestCase):
    def test_synthetic_scenarios_on_catalog_snapshot(self):
        snapshot = hashlib.sha256((ROOT / "CATALOG.json").read_bytes()).hexdigest()
        observations = {case: {"snapshot": snapshot, "result": "PASS", "evidence": "synthetic:" + case}
                        for case in checkout.COMMON}
        data = {"schema_version": 1, "snapshot": snapshot, "mode": "manual_order",
                "observations": observations}
        self.assertEqual(checkout.evaluate(data)["status"], "PASS_RECORDED")
        observations["order_review"]["snapshot"] = "0" * 64
        self.assertEqual(checkout.evaluate(data)["status"], "NOT_VERIFIED")
