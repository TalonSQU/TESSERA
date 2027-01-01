import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from ci_timing import summarize

SHA = 'a' * 40

def job(ident, name, start, end, conclusion='success'):
    return dict(id=ident, name=name, run_id=12, run_attempt=1, head_sha=SHA,
                status='completed', conclusion=conclusion,
                started_at='2027-01-01T00:00:' + start + 'Z',
                completed_at='2027-01-01T00:00:' + end + 'Z')

def packet():
    return dict(total_count=2, jobs=[job(1, 'first', '00', '10'), job(2, 'second', '05', '20', 'failure')])

class TimingTests(unittest.TestCase):
    def test_overlap_is_not_counted_twice_as_wall_time(self):
        result = summarize(packet(), 12, 1, SHA)
        self.assertEqual(result['wall_seconds'], 20)
        self.assertEqual(result['job_seconds'], 25)
        self.assertEqual(result['peak_overlap'], 2)
        self.assertEqual(result['longest'][0]['name'], 'second')
        self.assertEqual(result['conclusions'], {'failure': 1, 'success': 1})
        self.assertEqual(result['ci_acceptance'], 'NOT_VERIFIED')

    def test_incomplete_mixed_and_duplicate_jobs_are_rejected(self):
        for change in (lambda d: d.update(total_count=3),
                       lambda d: d['jobs'][0].update(run_attempt=2),
                       lambda d: d['jobs'][0].update(head_sha='b'*40),
                       lambda d: d['jobs'][0].update(status='in_progress'),
                       lambda d: d['jobs'][0].update(completed_at=None),
                       lambda d: d['jobs'][0].update(completed_at='2026-01-01T00:00:00Z'),
                       lambda d: d['jobs'][0].update(id=2)):
            data = packet(); change(data)
            with self.assertRaises(ValueError): summarize(data, 12, 1, SHA)

    def test_adjacent_and_zero_duration_jobs_do_not_overlap(self):
        data = packet()
        data['jobs'][1].update(started_at='2027-01-01T00:00:10Z')
        data['jobs'].append(job(3, 'empty', '10', '10'))
        data['total_count'] = 3
        self.assertEqual(summarize(data, 12, 1, SHA)['peak_overlap'], 1)

    def test_cli_rejects_duplicate_keys_without_echoing_input(self):
        script = Path(__file__).resolve().parents[1] / 'tools/ci_timing.py'
        p = subprocess.run([sys.executable, '-B', str(script), '--run-id', '12', '--attempt', '1',
                            '--head-sha', SHA], input=b'{"secret":1,"secret":2}', capture_output=True)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)['status'], 'BLOCKED')
        self.assertNotIn(b'secret', p.stdout)

    def test_cli_reports_identity_mismatch(self):
        script = Path(__file__).resolve().parents[1] / 'tools/ci_timing.py'
        data = packet(); del data['jobs'][0]['run_attempt']
        p = subprocess.run([sys.executable, '-B', str(script), '--run-id', '12', '--attempt', '1',
                            '--head-sha', SHA], input=json.dumps(data).encode(), capture_output=True)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)['reason'], 'TIMING_IDENTITY')
