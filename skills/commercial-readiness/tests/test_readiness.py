import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import check_readiness as check


class ReadinessTests(unittest.TestCase):
    def test_complete_record(self):
        data = {'schema_version': 1, 'snapshot': 'fixture',
                'checks': {key: {'result': 'PASS', 'evidence': 'fixture'} for key in check.CHECKS}}
        self.assertEqual(check.evaluate(data)['status'], 'PASS_RECORDED')
        data['checks']['pricing']['result'] = 'FAIL'
        self.assertEqual(check.evaluate(data)['status'], 'FAIL_RECORDED')

    def test_missing_and_empty_evidence(self):
        result = check.evaluate({'schema_version': 1, 'snapshot': 'fixture',
                                 'checks': {'pricing': {'result': 'PASS', 'evidence': ''}}})
        self.assertEqual(result['status'], 'NOT_VERIFIED')
        self.assertEqual(result['checks']['pricing'], 'NOT_VERIFIED')

    def test_unknown_check_rejected(self):
        with self.assertRaises(ValueError):
            check.evaluate({'schema_version': 1, 'snapshot': 'fixture', 'checks': {'other': None}})
