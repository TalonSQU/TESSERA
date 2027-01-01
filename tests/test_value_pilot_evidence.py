"""Replay the recorded, synthetic-input A/A control without running a client pilot."""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/customer-value-assessment/scripts'))
from evaluate_pilot import evaluate


class RecordedPilotTests(unittest.TestCase):
    def test_recorded_control_bytes_and_result(self):
        expected = {
            'plan': 'dd78a40d3e1de70904fae8211dc35049cb66d62ab8a0f89898c44e7ac955ad56',
            'input': '343c26b2d0590da7acd044b8631ecda2ee43c0e56cca91d7400a29f3eba44210',
            'result': '7169e01f31d4c66801412b8c56ee5f44fb836ae9dc6202d61cb0aa159598cce6',
        }
        records = {}
        for name, digest in expected.items():
            raw = (ROOT / 'docs/audits' / f'value-pilot-3b43725-{name}.json').read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), digest)
            records[name] = json.loads(raw)
        self.assertEqual(records['input']['plan'], records['plan'])
        self.assertEqual(evaluate(records['input']), records['result'])
        self.assertFalse(records['result']['adoption_authorized'])
