"""Bounded command-line interface, original review and historical parity."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import unittest
from core import release_ci as c
from test_current_ci import make, expected, observation, job_payload, TAG, REPO, HEAD, RUN

ROOT = Path(__file__).resolve().parents[1]


def encoded(data):
    return json.dumps(dict(zip(('expect', 'before', 'jobs', 'after'), data, strict=True)),
                      ensure_ascii=False).encode('utf-8')


class StreamTests(unittest.TestCase):
    def cli(self, raw, *args):
        return subprocess.run([sys.executable, '-B', str(ROOT/'core'/'release_ci.py'), *args],
                              input=raw, capture_output=True, timeout=5)

    def check_cli(self, raw, code, status):
        p = self.cli(raw, 'review-current')
        self.assertEqual(p.returncode, code, p.stderr)
        self.assertEqual(p.stderr, b'')
        result = json.loads(p.stdout)
        self.assertEqual(result['status'], status)
        for k in ('write_authorized', 'merge_authorized', 'tag_verified'):
            self.assertIs(result[k], False)
        for k in ('snapshot_freshness', 'source_authority', 'snapshot_atomicity', 'release_readiness'):
            self.assertEqual(result[k], 'NOT_VERIFIED')
        return result

    def test_completed_pr(self): self.check_cli(encoded(make()), 0, 'CI_EVIDENCE_MATCH')
    def test_completed_push(self): self.check_cli(encoded(make(expected(event='push'))), 0, 'CI_EVIDENCE_MATCH')
    def test_wait(self): self.check_cli(encoded(make(status='in_progress', conclusion=None)), 3, 'WAIT_CI')
    def test_failed(self): self.check_cli(encoded(make(conclusion='failure')), 4, 'CI_FAILED')
    def test_reobserve(self):
        e,r,j,a=make(); a['run_attempt']=2
        self.check_cli(encoded((e,r,j,a)), 5, 'REOBSERVE')
    def test_missing_shard(self):
        e,r,j,a=make(); j['jobs'].pop(); j['total_count']-=1
        self.check_cli(encoded((e,r,j,a)), 2, 'BLOCKED')
    def test_duplicate_key(self):
        raw=encoded(make()).replace(b'"run_id":', b'"run_id":1,"run_id":', 1)
        self.assertEqual(self.check_cli(raw, 2, 'BLOCKED')['reason'], 'CI_REVIEW_INPUT_INVALID')
    def test_unknown_root_field(self):
        self.check_cli(encoded(make())[:-1]+b',"extra":1}', 2, 'BLOCKED')
    def test_nonfinite_number(self):
        self.check_cli(encoded(make())[:-1]+b',"extra":NaN}', 2, 'BLOCKED')
    def test_float(self):
        self.check_cli(encoded(make()).replace(b'"run_id":', b'"extra":1.0,"run_id":', 1), 2, 'BLOCKED')
    def test_integer_limit(self):
        self.check_cli(encoded(make()).replace(b'"run_id":', b'"extra":'+b'9'*21+b',"run_id":', 1), 2, 'BLOCKED')
    def test_size_bound(self): self.check_cli(b' '* (c.MAX_REVIEW_INPUT+1), 2, 'BLOCKED')
    def test_utf8_error(self): self.check_cli(b'\xff', 2, 'BLOCKED')
    def test_empty(self): self.check_cli(b'', 2, 'BLOCKED')
    def test_trailing_document(self): self.check_cli(encoded(make())+b'{}', 2, 'BLOCKED')
    def test_depth(self):
        self.check_cli(encoded(make()).replace(b'"run_id":', b'"extra":'+b'['*40+b'0'+b']'*40+b',"run_id":', 1), 2, 'BLOCKED')
    def test_recursion(self): self.check_cli(b'['*2000+b'0'+b']'*2000, 2, 'BLOCKED')
    def test_diagnostic_no_echo(self):
        p=self.cli(b'PRIVATE_MARKER', 'review-current')
        self.assertNotIn(b'PRIVATE_MARKER',p.stdout+p.stderr)
        self.assertEqual(p.returncode,2)
    def test_bad_args_no_echo(self):
        p=self.cli(b'', 'PRIVATE_MARKER')
        self.assertEqual(p.returncode,2)
        self.assertNotIn(b'PRIVATE_MARKER',p.stdout+p.stderr)
    def test_no_network_or_writes(self):
        from unittest.mock import patch
        with patch('urllib.request.build_opener', side_effect=AssertionError('network')), \
             patch('builtins.open', side_effect=AssertionError('file open')):
            self.assertEqual(c.review_current_stream(encoded(make()))['status'],'CI_EVIDENCE_MATCH')


if __name__ == '__main__':
    unittest.main()
