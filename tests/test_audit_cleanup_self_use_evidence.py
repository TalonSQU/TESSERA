import base64
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from self_use_review import verify_artifacts, verify_scope, core

EVIDENCE = ROOT / "docs/audits/self-use-audit-cleanup-1665d78"


class AuditCleanupEvidenceTests(unittest.TestCase):
    def test_recorded_observation_and_scope(self):
        def read(name):
            return json.loads((EVIDENCE / name).read_bytes())
        review = read("review.json")
        bundle = read("bundle.json")
        raw = (EVIDENCE / "observation.json").read_bytes()
        self.assertEqual(base64.b64decode(bundle["contents"][0]["base64"]), raw)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), bundle["contents"][0]["sha256"])
        result = verify_artifacts(review, bundle, "32bb1604e8259398eca7a26cd8eb537706d6fadb001929a983bae42e376635a5")
        result.update(verify_scope(review, read("scope.json"),
            "d8345f1dd01789ca21712b943c875fedc8769b49e80ae93e95982d51d6f7b487"))
        self.assertEqual(result, read("result.json"))
        self.assertEqual(result["recorded_coverage"], dict(recorded=3, applicable=3, ratio=1.0))
        self.assertEqual(result["native_activation"], "NOT_VERIFIED")
        with self.assertRaisesRegex(core.EvidenceError, "SELF_USE_SCOPE_PIN_MISMATCH"):
            verify_scope(review, read("scope.json"), "0" * 64)


    def test_release_preflight_evidence(self):
        folder = ROOT / "docs/audits/self-use-release-4148c47"
        def read(name):
            return json.loads((folder / name).read_bytes())
        raw = (folder / "observation.json").read_bytes()
        bundle = read("bundle.json")
        self.assertEqual(base64.b64decode(bundle["contents"][0]["base64"]), raw)
        result = verify_artifacts(read("review.json"), bundle,
            "a7493eac560798d29e607a0d9c4eab892ab4fa800b131a86ed65cc3eb198c9bb")
        result.update(verify_scope(read("review.json"), read("scope.json"),
            "2c36f96a7d703928d19596bad5f619b8e4091b7984827dd0c98dc8c7e54bb4b8"))
        self.assertEqual(result, read("result.json"))
        self.assertEqual(json.loads(raw)["next_version"], "0.3.19")


if __name__ == "__main__":
    unittest.main()
