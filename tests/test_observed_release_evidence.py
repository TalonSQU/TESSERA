import base64
import json
from pathlib import Path
from statistics import median
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import self_use_review as review


class ObservedReleaseEvidenceTests(unittest.TestCase):
    def test_release_pilot_matches_attested_asset(self):
        audit = ROOT / 'docs/audits'
        receipt = json.loads((audit / 'release-0.3.2-attestation.json').read_bytes())
        pilot = json.loads((audit / 'codex-delivery-release-0.3.2.json').read_bytes())
        self.assertEqual(receipt['asset_verify'], 'PASS')
        self.assertTrue(receipt['rebuilt_matches_download'])
        self.assertEqual(pilot['archive_sha256'], receipt['asset_sha256'])
        self.assertEqual(pilot['source_commit'], receipt['source_commit'])
        self.assertEqual(pilot['desktop_activation'], 'NOT_VERIFIED')
        for arm in ('standalone', 'plugin'):
            self.assertEqual(pilot['median_ms'][arm], median(
                row['milliseconds'][arm] for row in pilot['observations']))

    def test_release_preflight_receipt_and_negative_pin(self):
        audit = ROOT / 'docs/audits/self-use-release-e293970'
        data = json.loads((audit / 'review.json').read_bytes())
        bundle = json.loads((audit / 'bundle.json').read_bytes())
        scope = json.loads((audit / 'scope.json').read_bytes())
        self.assertEqual(base64.b64decode(bundle['contents'][0]['base64'], validate=True),
                         (audit / 'observation.json').read_bytes())
        pin = 'af406104d10fc1bf6e8ac9ce5bc506c905d07af8fccf69361d1468f64a6753da'
        result = review.verify_artifacts(data, bundle, pin)
        result.update(review.verify_scope(data, scope, '0f04ac4a69346b937c585b7e7cb59cfb48110f611fd0fc372b0890e76f503689'))
        self.assertEqual(result['artifact_integrity'], 'BYTES_MATCH')
        self.assertEqual(result['native_activation'], 'NOT_VERIFIED')
        self.assertEqual(result['recorded_coverage']['recorded'], 1)
        with self.assertRaisesRegex(ValueError, 'SELF_USE_REVIEW_PIN_MISMATCH'):
            review.verify_artifacts(data, bundle, '0' * 64)
