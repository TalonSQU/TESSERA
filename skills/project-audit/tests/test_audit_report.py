import sys
import json
import subprocess
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_report import build_report, markdown
from evidence_core import EvidenceError


def fixture():
    register = {'schema_version': 1, 'snapshot': {'id': 'S1', 'fingerprint': 'a' * 64,
                'as_of': '2026-12-29T11:00:00Z'}, 'evidence': [],
                'criteria': [{'id': 'C1', 'scope': 'unit', 'evidence_ids': ['E1']}]}
    register['evidence'].append({'id': 'E1', 'snapshot_id': 'S1', 'fingerprint': 'a' * 64,
        'scope': 'unit', 'kind': 'CHECK', 'result': 'FAIL', 'source': 'private locator',
        'observed_at': '2026-12-29T10:00:00Z', 'limitations': []})
    return {'schema_version': 1, 'register': register,
            'links': [{'requirement': 'R1', 'implementation': ['I1'], 'tests': ['T1'], 'criteria': ['C1']}],
            'coverage': None, 'findings': [{'id': 'F1', 'priority': 'P1', 'status': 'CONFIRMED',
                'criterion': 'C1', 'description': 'Failure observed', 'acceptance': 'Check passes'}],
            'tasks': [{'id': 'A1', 'finding': 'F1', 'depends_on': [], 'acceptance': 'Check passes'}]}


class ReportTests(unittest.TestCase):
    def test_preserves_evidence_limits_and_hides_sources(self):
        report = build_report(fixture())
        self.assertEqual(report['criteria'][0]['state'], 'FAIL_RECORDED')
        self.assertIsNone(report['coverage'])
        self.assertFalse(report['audit_complete'])
        self.assertNotIn('private locator', str(report))
        self.assertIn(r'FAIL\_RECORDED', markdown(report))

    def test_rejects_coverage_from_a_different_snapshot(self):
        from test_coverage_ledger import fixture as coverage_fixture
        data = fixture()
        data['coverage'] = coverage_fixture()
        data['register']['evidence'][0]['result'] = 'PASS'
        data['findings'], data['tasks'] = [], []
        with self.assertRaisesRegex(EvidenceError, 'REPORT_SNAPSHOT_MISMATCH'):
            build_report(data)

    def test_binds_coverage_to_the_register_snapshot(self):
        from test_coverage_ledger import fixture as coverage_fixture
        data = fixture()
        data['coverage'] = coverage_fixture()
        digest = data['coverage']['inventory_sha256']
        data['register']['snapshot']['fingerprint'] = digest
        data['register']['evidence'][0]['fingerprint'] = digest
        report = build_report(data)
        self.assertEqual(report['coverage']['inventory_sha256'], digest)
        self.assertEqual(report['criteria'][0]['state'], 'FAIL_RECORDED')
        data['register']['snapshot']['fingerprint'] = None
        with self.assertRaisesRegex(EvidenceError, 'REPORT_SNAPSHOT_MISMATCH'):
            build_report(data)

    def test_rejects_stale_confirmed_finding(self):
        data = fixture()
        data['register']['snapshot']['fingerprint'] = 'b' * 64
        with self.assertRaisesRegex(EvidenceError, 'FINDING_EVIDENCE'):
            build_report(data)

    def test_rejects_conflicting_evidence_and_task_cycles(self):
        data = fixture()
        data['register']['evidence'].append(dict(data['register']['evidence'][0], id='E2', result='PASS'))
        data['register']['criteria'][0]['evidence_ids'].append('E2')
        with self.assertRaisesRegex(EvidenceError, 'FINDING_EVIDENCE'):
            build_report(data)
        data = fixture()
        data['tasks'][0]['depends_on'] = ['A1']
        with self.assertRaisesRegex(EvidenceError, 'TASK_CYCLE'):
            build_report(data)

    def test_hypotheses_remain_unverified_and_markdown_escapes(self):
        data = fixture()
        data['findings'][0].update(status='HYPOTHESIS', description='<script>*text*')
        data['register']['evidence'][0]['result'] = 'UNKNOWN'
        output = markdown(build_report(data))
        self.assertNotIn('<script>', output)
        self.assertIn('HYPOTHESIS', output)

    def test_optional_requirement_inventory(self):
        data = fixture()
        self.assertNotIn('requirement_coverage', build_report(data))
        self.assertIn('Denominator unknown', markdown(build_report(data)))
        data['expected_requirements'] = ['R1', 'R2']
        report = build_report(data)
        self.assertEqual(report['requirement_coverage']['missing'], ['R2'])
        self.assertEqual(report['requirement_coverage']['expected_count'], 2)
        self.assertIn('R2', markdown(report))
        data['expected_requirements'] = ['R1', 'R1']
        with self.assertRaisesRegex(EvidenceError, 'REQUIREMENT_BASELINE_DUPLICATE'):
            build_report(data)

    def test_cli_blocks_cross_snapshot_coverage(self):
        from test_coverage_ledger import fixture as coverage_fixture
        data = fixture()
        data['coverage'] = coverage_fixture()
        script = Path(__file__).resolve().parents[1] / 'scripts/audit_report.py'
        run = subprocess.run([sys.executable, '-B', str(script)], input=json.dumps(data),
                             text=True, capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout), {'status': 'BLOCKED', 'reason': 'REPORT_SNAPSHOT_MISMATCH'})

    def test_cli_formats_and_rejects_duplicate_keys(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/audit_report.py'
        for fmt in ('json', 'markdown'):
            run = subprocess.run([sys.executable, '-B', str(script), '--format', fmt],
                                 input=json.dumps(fixture()), text=True, capture_output=True)
            self.assertEqual(run.returncode, 0)
            self.assertIn('FAIL', run.stdout)
        run = subprocess.run([sys.executable, '-B', str(script)],
                             input='{"x":1,"x":2}', text=True, capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)['reason'], 'EVIDENCE_DUPLICATE_KEY')
