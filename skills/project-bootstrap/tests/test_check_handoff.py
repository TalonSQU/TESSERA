import base64
import hashlib
from pathlib import Path
import sys
import json
import subprocess
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from check_handoff import check
from create_plan import PlanError


def evidence(kind):
    raw = (kind + ' succeeded').encode()
    return dict(kind=kind, source_commit='a'*40, exit_code=0,
                sha256=hashlib.sha256(raw).hexdigest(), bytes_base64=base64.b64encode(raw).decode())


def packet():
    return dict(schema_version=1, source_commit='a'*40, version='0.0.0',
                entrypoint='src/app.py', evidence=[evidence('RUN'), evidence('TEST')])


class HandoffTests(unittest.TestCase):
    def test_matches_supplied_bytes_without_claiming_execution(self):
        result = check(packet())
        self.assertEqual(result['status'], 'SUPPLIED_HANDOFF_MATCH')
        self.assertEqual(result['execution'], 'NOT_VERIFIED')
        self.assertFalse(result['production_ready'])

    def test_rejects_missing_duplicate_failed_and_changed_evidence(self):
        for change in (lambda d: d['evidence'].pop(),
                       lambda d: d['evidence'].append(evidence('RUN')),
                       lambda d: d['evidence'][0].update(exit_code=1),
                       lambda d: d['evidence'][0].update(sha256='b'*64),
                       lambda d: d['evidence'][0].update(source_commit='b'*40),
                       lambda d: d['evidence'][0].update(bytes_base64='%%%')):
            data = packet(); change(data)
            with self.assertRaises(PlanError): check(data)

    def test_rejects_unsafe_entrypoint_and_boolean_exit_code(self):
        data = packet(); data['entrypoint'] = '../app.py'
        with self.assertRaises(PlanError): check(data)

    def test_cli_rejects_duplicate_keys_without_echoing_input(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/check_handoff.py'
        result = subprocess.run([sys.executable, '-B', str(script)], input=b'{"secret":1,"secret":2}',
                                capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)['reason'], 'DUPLICATE_KEY')
        self.assertNotIn(b'secret', result.stdout)

    def test_cli_checks_real_supplied_bytes_and_bounds_input(self):
        script = Path(__file__).resolve().parents[1] / 'scripts/check_handoff.py'
        command = [sys.executable, '-B', str(script)]
        result = subprocess.run(command, input=json.dumps(packet()).encode(), capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)['status'], 'SUPPLIED_HANDOFF_MATCH')
        result = subprocess.run(command, input=b' ' * (256 * 1024 + 1), capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)['reason'], 'INPUT_LIMIT')

    def test_rejects_null_commit(self):
        data = packet()
        data['source_commit'] = '0' * 40
        for row in data['evidence']:
            row['source_commit'] = data['source_commit']
        with self.assertRaises(PlanError): check(data)

    def test_rejects_reused_output(self):
        data = packet()
        data['evidence'][1].update(sha256=data['evidence'][0]['sha256'],
                                   bytes_base64=data['evidence'][0]['bytes_base64'])
        with self.assertRaises(PlanError): check(data)
        data = packet(); data['evidence'][0]['exit_code'] = False
        with self.assertRaises(PlanError): check(data)
