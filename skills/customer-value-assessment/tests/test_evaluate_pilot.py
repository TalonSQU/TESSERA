import json
from pathlib import Path
import subprocess
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from evaluate_pilot import evaluate


def packet():
    plan = dict(workload='tasks-v1', environment='host-v1', baseline_revision='base',
                candidate_revision='new', minimum_pairs=2, minimum_successful_pairs=1, max_error_rate=[1, 2],
                max_median_time_ratio=[3, 4])
    rows = [dict(case_id=str(i), workload='tasks-v1', environment='host-v1',
                 baseline_revision='base', candidate_revision='new',
                 baseline=dict(milliseconds=100, success=True),
                 candidate=dict(milliseconds=75, success=i == 0)) for i in range(2)]
    return dict(schema_version=1, plan=plan, observations=rows)


class PilotTests(unittest.TestCase):
    def test_exact_thresholds_and_no_authority(self):
        result = evaluate(packet())
        self.assertEqual(result['decision'], 'GO')
        self.assertEqual(result['candidate_error_rate'], [1, 2])
        self.assertEqual(result['median_time_ratio'], [3, 4])
        self.assertFalse(result['adoption_authorized'])

    def test_failed_threshold_and_incomparable_or_small_sample(self):
        data = packet(); data['observations'][0]['candidate']['milliseconds'] = 100
        self.assertEqual(evaluate(data)['decision'], 'NO_GO')
        data = packet(); data['observations'][0]['environment'] = 'other'
        self.assertEqual(evaluate(data)['decision'], 'INCONCLUSIVE')
        data = packet(); data['observations'].pop()
        self.assertEqual(evaluate(data)['decision'], 'INCONCLUSIVE')

    def test_duplicate_cases_and_invalid_numbers_are_rejected(self):
        for change in (lambda d: d['observations'][1].update(case_id='0'),
                       lambda d: d['observations'][0]['baseline'].update(milliseconds=0),
                       lambda d: d['plan'].update(max_error_rate=[1, 0]),
                       lambda d: d['plan'].update(minimum_pairs=True)):
            data = packet(); change(data)
            with self.assertRaises(ValueError): evaluate(data)

    def test_quality_limit_and_revision_mismatch(self):
        data = packet(); data['plan']['max_error_rate'] = [0, 1]
        self.assertEqual(evaluate(data)['decision'], 'NO_GO')
        data = packet(); data['observations'][0]['candidate_revision'] = 'other'
        result = evaluate(data)
        self.assertEqual(result['decision'], 'INCONCLUSIVE')
        self.assertIsNone(result['median_time_ratio'])

    def test_cli_rejects_duplicate_keys(self):
        p = subprocess.run([sys.executable, '-B', str(SCRIPTS/'evaluate_pilot.py')],
                           input=b'{"secret":1,"secret":2}', capture_output=True)
        self.assertEqual(p.returncode, 2)
        self.assertFalse(json.loads(p.stdout)['adoption_authorized'])
        self.assertNotIn(b'secret', p.stdout)

    def test_median_uses_exact_successful_pair_ratios(self):
        data = packet()
        data['observations'][0]['candidate']['milliseconds'] = 1
        data['observations'][1]['candidate']['milliseconds'] = 2
        data['observations'][1]['candidate']['success'] = True
        self.assertEqual(evaluate(data)['median_time_ratio'], [3, 200])

    def test_failed_cycles_cannot_produce_a_go_time_result(self):
        data = packet()
        for row in data['observations']:
            row['baseline']['success'] = False
        data['plan'].update(max_error_rate=[1, 1])
        result = evaluate(data)
        self.assertEqual(result['decision'], 'INCONCLUSIVE')
        self.assertIsNone(result['median_time_ratio'])
