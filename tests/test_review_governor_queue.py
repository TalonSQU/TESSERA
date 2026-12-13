import copy
import unittest
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from review_governor_queue import review
from github_rate_response import classify_response


def task(name, stream, status='READY', *, write=False, priority='P0', depends=()):
    return dict(id=name, stream=stream, priority=priority, status=status, depends_on=list(depends),
                write_scope=[f'work/{name}'] if write else [], resources=[], read_only=not write,
                evidence=['fixture'] if status == 'COMPLETE' else [])


def effect(kind='LIVE_READ', repo='1469133234'):
    return [dict(kind=kind, repository_id=repo)]


def estimate(name, amount=3, credential_class='PAT', identity='account-a'):
    return dict(id=name, credential_class=credential_class, scope_identity=identity,
                resource='core', estimated_requests=amount)


def obs(scope='USER', identity='account-a', remaining=8, **kw):
    return dict(scope=scope, identity=identity, resource='core', limit=100, remaining=remaining,
                reserve=2, reset=1300, observed_at=990, evidence='RESPONSE_HEADERS', cooldown_until=None) | kw


def input_data(rows, operations, estimates, **kw):
    return dict(planning=dict(team=dict(plan=dict(streams=list(dict.fromkeys(r['stream'] for r in rows)), tasks=rows),
        actor='agent', assignments={r['id']: 'agent' for r in rows}, live_read_scope={r['id']: [] for r in rows}),
        operations=operations), estimates=estimates, quota=dict(now=1000, max_age=60, observations=[obs()],
        outstanding=[], outstanding_complete=True, unresolved_rate_failure=False) | kw)


def names(result):
    return [item['id'] for item in result['selection']]


class GovernorCompositionTests(unittest.TestCase):
    def baseline(self):
        rows = [task('ci', 'p0', 'WAIT_CI', write=True), task('publish', 'p0', write=True),
                task('local', 'p0', priority='P1'), task('repo-b', 'p1', write=True),
                task('repo-c', 'p2'), task('research', 'p2', priority='P1')]
        operations = dict(ci=effect('HISTORY_CI'), publish=effect('PUSH'), local=effect('OFFLINE_ONLY', None),
                          **{'repo-b': effect('PUSH', '42'), 'repo-c': effect('LIVE_READ', '43')},
                          research=effect('OFFLINE_ONLY', None))
        estimates = {'publish': estimate('publish'), 'repo-b': estimate('repo-b', 4),
                     'repo-c': estimate('repo-c', 4, 'OAUTH_USER')}
        return input_data(rows, operations, estimates)

    def test_ref_hold_and_shared_budget_with_offline_fallback(self):
        data = self.baseline()
        original = copy.deepcopy(data)
        result = review(data)
        self.assertEqual(names(result), ['local', 'repo-b', 'research'])
        self.assertIn('ci', result['deferred']['publish']['conflicts'])
        self.assertEqual(result['quota_deferred'], {'repo-c': 'WAIT_BUDGET'})
        self.assertEqual(result['write_budget'], dict(max_active=2, held=1, after_selection=2))
        self.assertFalse(result['execution_authorized'])
        self.assertEqual(data, original)

    def test_unknown_scope_selects_offline(self):
        data = self.baseline()
        data['estimates']['repo-b'] = estimate('repo-b', credential_class='UNKNOWN', identity=None)
        result = review(data)
        self.assertNotIn('repo-b', names(result))
        self.assertEqual(result['quota_deferred']['repo-b'], 'WAIT_SCOPE')
        self.assertIn('repo-c', names(result))

    def test_unresolved_failure_all_remote_deferred(self):
        data = self.baseline()
        failure = classify_response(status=429, header_pairs=[], body=None, observed_at=999, now=1000, read_only=True)
        self.assertEqual(failure['scope'], 'UNKNOWN')
        data['quota']['unresolved_rate_failure'] = True  # explicit coordinator evidence, no guessed scope
        result = review(data)
        self.assertEqual(names(result), ['local', 'research'])
        self.assertEqual(set(result['quota_deferred'].values()), {'WAIT_RATE_RECONCILIATION'})
        self.assertEqual(result['write_budget']['held'], 1)

    def test_stale_budget_not_replenished(self):
        data = self.baseline()
        data['quota']['now'] = 1300
        result = review(data)
        self.assertEqual(names(result), ['local', 'research'])
        self.assertEqual(set(result['quota_deferred'].values()), {'WAIT_FRESH_RESPONSE'})

    def test_independent_actions_repo_budgets(self):
        data = self.baseline()
        data['estimates']['repo-b'] = estimate('repo-b', 4, 'GITHUB_TOKEN', '42')
        data['estimates']['repo-c'] = estimate('repo-c', 4, 'GITHUB_TOKEN', '43')
        data['quota']['observations'] = [obs('ACTIONS_REPOSITORY', '42'), obs('ACTIONS_REPOSITORY', '43')]
        self.assertEqual(names(review(data)), ['local', 'repo-b', 'repo-c'])

    def test_mismatched_actions_repository_refused(self):
        data = self.baseline()
        data['estimates']['repo-b'] = estimate('repo-b', 4, 'GITHUB_TOKEN', '43')
        with self.assertRaisesRegex(ValueError, 'GOVERNOR_ACTIONS_SCOPE'):
            review(data)

    def test_multi_repo_actions_task_refused(self):
        data = self.baseline()
        data['estimates']['repo-b'] = estimate('repo-b', 4, 'GITHUB_TOKEN', '42')
        data['planning']['operations']['repo-b'] += effect('LIVE_READ', '43')
        with self.assertRaisesRegex(ValueError, 'GOVERNOR_ACTIONS_SCOPE'):
            review(data)

    def test_missing_and_extra_estimates_refused(self):
        for mutation in ('missing', 'extra'):
            data = self.baseline()
            if mutation == 'missing': del data['estimates']['publish']
            else: data['estimates']['local'] = estimate('local')
            with self.assertRaisesRegex(ValueError, 'GOVERNOR_ESTIMATE_SELECTION'):
                review(data)

    def test_failed_ci_hold_retained_when_retry_blocked(self):
        rows = [task('retry', 'p0', 'CI_FAILED', write=True), task('offline', 'p0', priority='P1'),
                task('push', 'p1', write=True)]
        ops = dict(retry=effect('HISTORY_CI'), offline=effect('OFFLINE_ONLY', None), push=effect('PUSH'))
        data = input_data(rows, ops, dict(retry=estimate('retry', 9), push=estimate('push')))
        got = review(data)
        self.assertEqual(names(got), ['offline'])
        self.assertIn('retry', got['waiting'])
        self.assertIn('retry', got['deferred']['push']['conflicts'])
        self.assertEqual(got['write_budget']['held'], 1)

    def test_dependencies_not_satisfied_by_estimate(self):
        rows = [task('first', 'p0'), task('dependent', 'p1', depends=['first'])]
        data = input_data(rows, dict(first=effect(), dependent=effect()), dict(first=estimate('first'), dependent=estimate('dependent')))
        self.assertEqual(names(review(data)), ['first'])

    def test_invalid_unselected_estimate_refused(self):
        data = self.baseline()
        data['estimates']['publish']['estimated_requests'] = -1
        with self.assertRaisesRegex(ValueError, 'QUOTA_ESTIMATE'):
            review(data)

    def test_same_repo_all_ref_write_classes_conflict(self):
        from plan_repo_resources import REF_WRITES
        for kind in sorted(REF_WRITES):
            data = self.baseline()
            data['planning']['operations']['publish'] = effect(kind)
            with self.subTest(kind=kind):
                self.assertIn('ci', review(data)['deferred']['publish']['conflicts'])

    def test_no_shared_scope_claim_from_results(self):
        result = review(self.baseline())
        self.assertEqual(result['quota_scope_identity'], 'NOT_VERIFIED')
        self.assertEqual(result['quota_reservation'], 'NOT_ACQUIRED')
        self.assertFalse(result['execution_authorized'])
        self.assertFalse(result['retry_authorized'])

    def test_many_blocked_tasks_terminate_with_offline_fallback(self):
        rows = [task(f'remote-{i}', f'stream-{i}') for i in range(127)]
        rows.append(task('offline', 'stream-0', priority='P1'))
        operations = {r['id']: effect() for r in rows}
        operations['offline'] = effect('OFFLINE_ONLY', None)
        estimates = {r['id']: estimate(r['id'], 9) for r in rows[:-1]}
        data = input_data(rows, operations, estimates)
        result = review(data)
        self.assertEqual(names(result), ['offline'])
        self.assertEqual(len(result['quota_deferred']), 127)

    def test_cli_standalone_and_redacted_rejection(self):
        import json
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            snapshot = pathlib.Path(folder) / 'snapshot.json'
            script = pathlib.Path(__file__).resolve().parents[1] / 'tools' / 'review_governor_queue.py'
            cmd = [sys.executable, '-B', str(script), '--snapshot', str(snapshot)]
            snapshot.write_text(json.dumps(self.baseline()), encoding='utf-8')
            got = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            self.assertEqual(got.returncode, 0, got.stderr)
            self.assertEqual(names(json.loads(got.stdout)), ['local', 'repo-b', 'research'])
            snapshot.write_text('{"private-fixture": invalid}', encoding='utf-8')
            got = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            self.assertEqual(got.returncode, 1)
            self.assertEqual(got.stderr.strip(), 'GOVERNOR_INPUT_INVALID')
            self.assertEqual(got.stdout, '')
