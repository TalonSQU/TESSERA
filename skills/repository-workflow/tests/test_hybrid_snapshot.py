import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from hybrid_snapshot import compare
from plan_tasks import PlanError


def packet():
    local = dict(schema_version=1, status='OBSERVED', head='a'*40, head_state='ATTACHED',
                 worktree_clean=True, changes={}, status_sha256='b'*64, refs_sha256='c'*64,
                 refs=dict(local_branches=1, annotated_tags=0, other_tags=0), remote_count=1,
                 snapshot_stable_observations=True, content_integrity='NOT_VERIFIED',
                 remote_state='NOT_CHECKED', submodule_worktrees='NOT_CHECKED')
    remote = dict(repository='owner/repo', repository_id=9, head_before='a'*40, head_after='a'*40,
                  observed_at='2026-01-01T10:00:00Z', open_count=0,
                  issues=[dict(page=1, rows=[])], pulls=[dict(page=1, rows=[])])
    return dict(schema_version=1, repository='owner/repo', repository_id=9,
                local_first=dict(observed_at='2026-01-01T10:00:00Z', report=local),
                local_second=dict(observed_at='2026-01-01T10:01:00Z', report=copy.deepcopy(local)),
                remote_first=remote, remote_second=dict(copy.deepcopy(remote), observed_at='2026-01-01T10:01:00Z'))


class HybridSnapshotTests(unittest.TestCase):
    def test_equal_heads_are_only_reported_observations(self):
        result = compare(packet())
        self.assertEqual(result['head_comparison'], 'HEAD_MATCH')
        self.assertEqual(result['repository_binding'], 'NOT_VERIFIED')
        self.assertFalse(result['execution_authorized'])

    def test_dirty_and_different_heads_remain_visible(self):
        data = packet()
        for key in ('local_first', 'local_second'):
            data[key]['report'].update(head='d'*40, worktree_clean=False, changes={'untracked': 1})
        result = compare(data)
        self.assertEqual(result['head_comparison'], 'HEAD_DIFFERENT')
        self.assertEqual(result['local_worktree'], 'DIRTY_REPORTED')

    def test_drift_and_cross_repository_are_refused(self):
        for mutate in (lambda d: d['local_second']['report'].update(status_sha256='d'*64),
                       lambda d: d['remote_second'].update(repository_id=10),
                       lambda d: d['local_second']['report'].update(snapshot_stable_observations=False)):
            data = packet(); mutate(data)
            with self.assertRaises(PlanError): compare(data)

    def test_unborn_and_different_object_formats_are_not_matches(self):
        for head, state, expected in ((None, 'UNBORN', 'NO_LOCAL_HEAD'), ('a'*64, 'DETACHED', 'NOT_COMPARABLE')):
            data = packet()
            for key in ('local_first', 'local_second'):
                data[key]['report'].update(head=head, head_state=state)
            self.assertEqual(compare(data)['head_comparison'], expected)

    def test_time_and_identity_are_checked(self):
        data = packet(); data['repository_id'] = 10
        with self.assertRaisesRegex(PlanError, 'HYBRID_IDENTITY'): compare(data)
        data = packet(); data['local_second']['observed_at'] = '2025-01-01T10:00:00Z'
        with self.assertRaisesRegex(PlanError, 'HYBRID_TIME_ORDER'): compare(data)
        data = packet(); data['local_second']['report']['worktree_clean'] = False
        with self.assertRaisesRegex(PlanError, 'HYBRID_LOCAL_COUNTS'): compare(data)

    def test_disjoint_observation_windows_are_refused(self):
        data = packet()
        for key in ('local_first', 'local_second'):
            data[key]['observed_at'] = '2025-01-01T10:00:00Z'
        with self.assertRaisesRegex(PlanError, 'HYBRID_TIME_OVERLAP'): compare(data)

    def test_cli_blocks_duplicate_keys(self):
        result = subprocess.run([sys.executable, '-B', str(SCRIPTS/'hybrid_snapshot.py')],
                                input=b'{"schema_version":1,"schema_version":1}', capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stderr)['status'], 'BLOCKED')
