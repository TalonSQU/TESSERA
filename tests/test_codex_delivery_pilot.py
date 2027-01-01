import pathlib
import os
import json
from statistics import median
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'tools'))
import check_codex_delivery_pilot as pilot


class DeliveryPilotTests(unittest.TestCase):
    def test_recorded_report_matches_pair_observations(self):
        root = pathlib.Path(__file__).resolve().parents[1]
        report = json.loads((root / 'docs/audits/codex-delivery-1da0048.json').read_bytes())
        self.assertEqual(report['status'], 'FRESH_BYTES_MATCH')
        self.assertEqual(report['desktop_activation'], 'NOT_VERIFIED')
        rows = report['observations']
        self.assertEqual([row['pair'] for row in rows], list(range(1, len(rows) + 1)))
        for index, row in enumerate(rows):
            self.assertEqual(row['order'], list(pilot.order(index)))
        for arm in ('standalone', 'plugin'):
            values = [row['milliseconds'][arm] for row in rows]
            self.assertTrue(all(value > 0 for value in values))
            self.assertEqual(report['median_ms'][arm], median(values))

    def test_git_context_is_scoped_and_restored_on_failure(self):
        with patch.dict(os.environ, {'GIT_DIR': 'untrusted'}):
            with self.assertRaises(RuntimeError):
                with pilot.clean_git_context():
                    self.assertNotIn('GIT_DIR', os.environ)
                    raise RuntimeError()
            self.assertEqual(os.environ['GIT_DIR'], 'untrusted')

    def test_invalid_codex_pin_stops_before_source_access(self):
        with tempfile.TemporaryDirectory() as temp:
            path = pathlib.Path(temp).resolve()
            executable = path / 'codex'
            executable.write_bytes(b'fixture')
            with self.assertRaisesRegex(ValueError, 'DELIVERY_CODEX_PIN'):
                pilot.pilot(path / 'missing', executable, path, '0' * 64, 3)

    def test_order_and_measurement(self):
        self.assertEqual(pilot.order(0), ('standalone', 'plugin'))
        self.assertEqual(pilot.order(1), ('plugin', 'standalone'))
        ticks = iter([1_000_000, 4_000_000])
        calls = []
        def run(command):
            calls.append(command)
            return SimpleNamespace(returncode=0)
        self.assertEqual(pilot.measure([['a'], ['b']], run, lambda: next(ticks)), 3)
        self.assertEqual(calls, [['a'], ['b']])

    def test_failed_command_does_not_record_success(self):
        with self.assertRaisesRegex(ValueError, 'DELIVERY_COMMAND_FAILED'):
            pilot.measure([['a']], lambda _: SimpleNamespace(returncode=1))

    def test_standalone_rejects_unexpected_skill(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            for name in ('example', 'tessera', 'unexpected'):
                (root / name).mkdir()
            (root / 'example/SKILL.md').write_bytes(b'skill')
            files = {'plugins/tessera/skills/example/SKILL.md': b'skill'}
            with self.assertRaisesRegex(ValueError, 'DELIVERY_TARGET_ENTRIES'):
                pilot.verify_standalone(root, files, ['example'])

    def test_standalone_rejects_changed_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = pathlib.Path(temp)
            for name in ('example', 'tessera'):
                (root / name).mkdir()
            (root / 'example/SKILL.md').write_bytes(b'changed')
            files = {'plugins/tessera/skills/example/SKILL.md': b'skill'}
            with self.assertRaisesRegex(ValueError, 'DELIVERY_BYTES_DIFFER'):
                pilot.verify_standalone(root, files, ['example'])


if __name__ == '__main__':
    unittest.main()
