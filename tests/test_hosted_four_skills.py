import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import check_codex_gh_discovery as pilot


class HostedFourSkillsTest(unittest.TestCase):
    def test_exact_paths_are_observed_in_each_phase(self):
        names = ('microversion-release', 'project-audit', 'project-cleanup', 'repository-workflow')
        expected = {name: Path('C:/fixture') / name / 'SKILL.md' for name in names}
        control = Path('C:/fixture/control/SKILL.md')
        calls = []

        class Server:
            def __init__(self, *args):
                calls.append('start')
            def initialize(self):
                pass
            def request(self, number, method, params):
                calls.append(params.get('forceReload', False))
                rows = [{'name': name, 'path': str(path), 'scope': 'user', 'enabled': True}
                        for name, path in {**expected, 'tessera-hosted-control': control}.items()]
                return {'data': [{'skills': rows}]}
            def close(self):
                calls.append('close')

        with mock.patch.object(pilot, 'Server', Server):
            result = pilot.observe_four('codex', Path('.'), {}, expected, control)
        self.assertEqual(set(result), {'initial', 'force_reload', 'fresh_process'})
        self.assertTrue(all(row['status'] == 'PASS' for row in result.values()))
        self.assertEqual(calls, ['start', False, True, 'close', 'start', False, 'close'])

    def test_missing_skill_never_passes(self):
        expected = {'project-audit': Path('C:/fixture/project-audit/SKILL.md')}
        response = {'data': [{'skills': [
            {'name': 'tessera-hosted-control', 'path': str(Path('C:/fixture/control')),
             'scope': 'user', 'enabled': True}]}]}
        server = mock.Mock()
        server.request.return_value = response
        with mock.patch.object(pilot, 'Server', return_value=server):
            result = pilot.observe_four('codex', Path('.'), {}, expected, Path('C:/fixture/control'))
        self.assertTrue(all(row['status'] == 'NOT_OBSERVED' for row in result.values()))

    def test_wrong_user_path_is_rejected(self):
        response = {'data': [{'skills': [
            {'name': 'tessera-hosted-control', 'path': str(Path('C:/fixture/control')),
             'scope': 'user', 'enabled': True},
            {'name': 'project-audit', 'path': str(Path('C:/other/SKILL.md')),
             'scope': 'user', 'enabled': True}]}]}
        server = mock.Mock()
        server.request.return_value = response
        with mock.patch.object(pilot, 'Server', return_value=server):
            with self.assertRaises(ValueError):
                pilot.observe_four('codex', Path('.'), {},
                                   {'project-audit': Path('C:/fixture/SKILL.md')},
                                   Path('C:/fixture/control'))
        server.close.assert_called_once()

    def test_local_probe_is_rejected_before_install(self):
        with mock.patch.object(pilot, 'windows_runner_temp', side_effect=ValueError('not hosted')), \
             mock.patch.object(pilot, 'run_command') as command:
            with self.assertRaises(ValueError):
                pilot.probe_four('codex', 'gh', Path('home'), Path('codex'), Path('repo'),
                                 {}, {}, Path('raw'), {})
            command.assert_not_called()

    def test_four_installs_reject_lock_drift_after_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            hosted = parent / 'tessera-hosted-discovery-test'
            fixture = hosted / 'four'
            home, codex, repo, raw = (fixture / n for n in ('home', 'codex', 'repo', 'raw'))
            for path in (home, codex, repo, raw):
                path.mkdir(parents=True)
            lock = home / '.agents' / '.skill-lock.json'
            lock.parent.mkdir()
            lock.write_bytes(b'before')
            rows = [{'id': n, 'path': 'skills/' + n, 'version': '0.0.1',
                     'ref': 'refs/tags/' + n + '/v0.0.1', 'commit': 'a' * 40,
                     'tree': 'b' * 40, 'tag_object': 'c' * 40} for n in pilot.FOUR_SKILLS]
            resolution = {'catalog_ref': 'refs/tags/v' + pilot.QUALITY_CATALOG,
                          'catalog_commit': pilot.QUALITY_CATALOG_COMMIT,
                          'catalog_tag_object': pilot.QUALITY_CATALOG_TAG,
                          'selection': 'EXPLICIT', 'skills': rows}

            def mutate(*args):
                lock.write_bytes(b'changed')
                return {phase: {'status': 'PASS'} for phase in ('initial', 'force_reload', 'fresh_process')}

            with mock.patch.object(pilot, 'windows_runner_temp', return_value=parent), \
                 mock.patch.object(pilot, 'run_command', return_value=mock.Mock(returncode=0)) as command, \
                 mock.patch.object(pilot, 'verify_lock'), mock.patch.object(pilot, 'verify', return_value={}), \
                 mock.patch.object(pilot, 'synthetic_at', return_value=codex / 'control'), \
                 mock.patch.object(pilot, 'observe_four', return_value={
                     phase: {'status': 'PASS'} for phase in ('initial', 'force_reload', 'fresh_process')}) as observe:
                args = (hosted / 'codex.exe', hosted / 'gh.exe', home, codex, repo,
                        {'CODEX_HOME': str(codex), 'USERPROFILE': str(home)},
                        {'USERPROFILE': str(home)}, raw, resolution)
                report = pilot.probe_four(*args)
                self.assertEqual(report['catalog']['commit'], pilot.QUALITY_CATALOG_COMMIT)
                self.assertEqual({p['id'] for p in report['pins']}, set(pilot.FOUR_SKILLS))
                observe.side_effect = mutate
                with self.assertRaisesRegex(pilot.HostedProbeError, 'HOSTED_INSTALL_CHANGED'):
                    pilot.probe_four(*args)
                self.assertEqual(command.call_count, 8)


if __name__ == '__main__':
    unittest.main()
