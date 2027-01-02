"""Check the recorded self-use evidence without claiming native activation."""
import base64
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import self_use_review as review


class SelfUseReceiptTests(unittest.TestCase):
    def test_recorded_planner_artifacts_match_receipt(self):
        folder = ROOT / 'docs/audits/self-use-861af0b'
        load = lambda name: json.loads((folder / name).read_bytes())
        digest = lambda raw: hashlib.sha256(raw).hexdigest()
        receipt = load('receipt.json')
        result = (folder / 'result.json').read_bytes()
        self.assertEqual(digest((folder / 'tasks.json').read_bytes()), receipt['input_sha256'])
        self.assertEqual(digest(result), receipt['normalized_stdout_sha256'])
        self.assertEqual(json.loads(result)['selection'][0]['id'], '183-audit')
        bundle = load('bundle.json')
        self.assertEqual(base64.b64decode(bundle['contents'][0]['base64'], validate=True), result)
        checked = review.verify_artifacts(load('review.json'), bundle, receipt['review_sha256'])
        checked.update(review.verify_scope(load('review.json'), load('scope.json'), receipt['scope_sha256']))
        self.assertEqual(checked, load('review-result.json'))
        self.assertEqual(checked['native_activation'], 'NOT_VERIFIED')
        self.assertEqual(checked['source_authenticity'], 'NOT_VERIFIED')


if __name__ == '__main__':
    unittest.main()
