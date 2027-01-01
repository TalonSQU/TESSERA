import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from ci_timing import summarize, summarize_attempts

SHA = 'a' * 40

def job(ident, name, start, end, conclusion='success'):
    return dict(id=ident, name=name, run_id=12, run_attempt=1, head_sha=SHA,
                status='completed', conclusion=conclusion,
                started_at='2027-01-01T00:00:' + start + 'Z',
                completed_at='2027-01-01T00:00:' + end + 'Z')

def packet():
    return dict(total_count=2, jobs=[job(1, 'first', '00', '10'), job(2, 'second', '05', '20', 'failure')])

class TimingTests(unittest.TestCase):
    def test_attempt_windows_separate_retry_and_wait(self):
        def attempt(n, start, end, conclusion):
            return dict(id=12, run_attempt=n, head_sha=SHA, status='completed', conclusion=conclusion,
                        run_started_at='2027-01-01T00:00:' + start + 'Z',
                        updated_at='2027-01-01T00:00:' + end + 'Z')
        data = dict(attempts=[attempt(1, '00', '10', 'failure'), attempt(2, '15', '25', 'success')])
        result = summarize_attempts(data, 12, SHA, 2)
        self.assertEqual(result['reported_elapsed_seconds'], 25)
        self.assertEqual(result['retry_window_seconds'], 10)
        self.assertEqual(result['between_windows_seconds'], 5)
        self.assertEqual(result['ci_acceptance'], 'NOT_VERIFIED')

    def test_attempt_windows_reject_mixed_or_overlapping_runs(self):
        base = dict(id=12, run_attempt=1, head_sha=SHA, status='completed', conclusion='failure',
                    run_started_at='2027-01-01T00:00:00Z', updated_at='2027-01-01T00:00:10Z')
        for change in (dict(id=13), dict(head_sha='b'*40), dict(run_attempt=3),
                       dict(run_started_at='2027-01-01T00:00:09Z'), dict(status='in_progress')):
            second = dict(base, run_attempt=2, run_started_at='2027-01-01T00:00:15Z',
                          updated_at='2027-01-01T00:00:20Z')
            second.update(change)
            with self.assertRaises(ValueError):
                summarize_attempts(dict(attempts=[base, second]), 12, SHA, 2)

    def test_truncated_attempt_prefix_is_rejected(self):
        first = dict(id=12, run_attempt=1, head_sha=SHA, status='completed', conclusion='failure',
                     run_started_at='2027-01-01T00:00:00Z', updated_at='2027-01-01T00:00:10Z')
        with self.assertRaisesRegex(ValueError, 'TIMING_COVERAGE'):
            summarize_attempts(dict(attempts=[first]), 12, SHA, 2)

    def test_recorded_retry_windows_cli(self):
        root = Path(__file__).resolve().parents[1]
        sha = '8d2c4b684fac91b7f62faf50ef5acfd8adf0ceab'
        raw = (root / 'docs/audits/ci-attempts-53186454064.json').read_bytes()
        p = subprocess.run([sys.executable, '-B', str(root / 'tools/ci_timing.py'), '--run-id',
                            '53186454064', '--head-sha', sha, '--attempt-windows', '--last-attempt', '2'],
                           input=raw, capture_output=True)
        self.assertEqual(p.returncode, 0)
        result = json.loads(p.stdout)
        self.assertEqual([x['seconds'] for x in result['attempts']], [780, 495])
        self.assertEqual(result['reported_elapsed_seconds'], 1343)
        self.assertEqual(result['between_windows_seconds'], 68)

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
