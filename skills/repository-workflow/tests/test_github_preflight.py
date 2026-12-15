import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock

SOURCE = Path(__file__).resolve().parents[1] / 'scripts' / 'github_preflight.py'
SPEC = importlib.util.spec_from_file_location('github_preflight_fixture', SOURCE)
gp = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = gp
SPEC.loader.exec_module(gp)

SHA = 'a' * 40
OTHER = 'b' * 40
REPO = 'example/sample'
BRANCH = 'main'
IDENT = 'Example | Developer <developer@example.invalid> 123 +0000\n'


def reply(value):
    return gp.Result(0, json.dumps(value))


class FakeRunner:
    def __init__(self, root):
        self.root = Path(root)
        self.env = {}
        self.network_helper = None
        self.calls = []
        self.responses = {}

    def call(self, tool, args, retry=False):
        self.calls.append((tool, args, retry))
        key = (tool, tuple(args))
        result = self.responses.get(key)
        if isinstance(result, list):
            return result.pop(0)
        if result is None:
            raise AssertionError('unexpected command ' + repr(key))
        return result

    def set(self, tool, args, response):
        self.responses[tool, tuple(args)] = response

    def git(self, args, out):
        self.set('git', args, gp.Result(0, out))

    def api(self, endpoint, projection, value):
        self.set('gh', ['api', '--hostname', 'github.com', '--method', 'GET', endpoint, '--jq', projection], reply(value))

    def baseline(self):
        self.git(['rev-parse', '--show-toplevel'], str(self.root) + '\n')
        for k in ('AUTHOR', 'COMMITTER'):
            self.git(['var', f'GIT_{k}_IDENT'], IDENT)
        self.git(['config', '--null', '--get-all', 'remote.origin.url'], f'https://github.com/{REPO}.git\0')
        self.git(['remote', 'get-url', '--all', 'origin'], f'https://github.com/{REPO}.git\n')
        self.git(['rev-parse', '--verify', 'HEAD'], SHA + '\n')
        self.git(['rev-parse', '--verify', 'refs/remotes/origin/main'], SHA + '\n')
        self.git(['ls-remote', '--exit-code', '--refs', 'origin', 'refs/heads/main'], SHA + '\trefs/heads/main\n')
        self.set('gh', ['auth', 'status', '--hostname', 'github.com'], gp.Result(0))
        self.api(f'repos/{REPO}', '{full_name, default_branch}', {'full_name': REPO, 'default_branch': BRANCH})
        self.api(f'repos/{REPO}/git/ref/heads/main', '{ref, sha: .object.sha, type: .object.type}',
                 {'ref': 'refs/heads/main', 'sha': SHA, 'type': 'commit'})

    def empty_inventory(self):
        for route, query, projection, _ in gp.COLLECTIONS.values():
            self.api(f'repos/{REPO}/{route}?{query}per_page=100&page=1', projection, [])


class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.r = FakeRunner(self.tmp.name)
        self.r.baseline()

    def git(self):
        return gp.git_probe(self.r, REPO, BRANCH, 'Example | Developer', 'developer@example.invalid')

    def test_exact_remote_and_identity(self):
        result = self.git()
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(result['remote_sha'], SHA)
        self.assertTrue(result['head_matches_remote'])
        self.assertFalse(result['fetch_executed'])
        self.assertNotIn('developer@example.invalid', json.dumps(result))

    def test_stale_tracking(self):
        self.r.git(['rev-parse', '--verify', 'refs/remotes/origin/main'], OTHER + '\n')
        result = self.git()
        self.assertEqual(result['tracking_freshness'], 'STALE')
        self.assertEqual(result['status'], 'BLOCKED')

    def test_live_error_does_not_confirm_cached_tracking(self):
        self.r.set('git', ['ls-remote', '--exit-code', '--refs', 'origin', 'refs/heads/main'], gp.Result(128, reason='TRANSIENT_NETWORK'))
        result = self.git()
        self.assertEqual(result['tracking_freshness'], 'NOT_VERIFIED')
        self.assertIsNone(result['remote_sha'])
        self.assertEqual(result['remote_probe']['exit_code'], 128)

    def test_feature_head_is_separate_from_tracking(self):
        self.r.git(['rev-parse', '--verify', 'HEAD'], OTHER + '\n')
        result = self.git()
        self.assertEqual(result['tracking_freshness'], 'MATCH')
        self.assertFalse(result['head_matches_remote'])

    def test_redirected_git_environment_blocks_before_commands(self):
        self.r.env['GIT_DIR'] = 'other'
        self.assertEqual(self.git()['reason'], 'GIT_CONTEXT_REDIRECTED')
        self.assertEqual(self.r.calls, [])

    def test_wrong_checkout(self):
        self.r.git(['rev-parse', '--show-toplevel'], str(self.r.root / 'other') + '\n')
        self.assertEqual(self.git()['reason'], 'CHECKOUT_ROOT_NOT_VERIFIED')

    def test_wrong_remote_and_credentials_not_reported(self):
        self.r.git(['remote', 'get-url', '--all', 'origin'], 'https://secret@github.com/example/sample.git\n')
        result = self.git()
        self.assertEqual(result['reason'], 'ORIGIN_NOT_VERIFIED')
        self.assertNotIn('secret', json.dumps(result))
        self.assertFalse(any('ls-remote' in args for _, args, _ in self.r.calls))

    def test_origin_diagnostics_rewrite_and_multiple_block_before_network(self):
        for configured, effective, expected in [
            (f'https://github.com/{REPO}.git\0', f'git@github.com:{REPO}.git\n', ('HTTPS', 'SSH', True, 1, 1)),
            (f'https://github.com/{REPO}.git\0https://example.invalid/x\0',
             f'https://github.com/{REPO}.git\nhttps://example.invalid/x\n', ('MULTIPLE', 'MULTIPLE', False, 2, 2)),
            ('file:///private/canary\0', f'https://github.com/{REPO}.git\n', ('UNSUPPORTED', 'HTTPS', True, 1, 1)),
            ('http://github.com/example/sample.git\0', 'http://github.com/example/sample.git\n', ('HTTP', 'HTTP', False, 1, 1)),
        ]:
            with self.subTest(expected=expected):
                self.r.calls.clear()
                self.r.git(['config', '--null', '--get-all', 'remote.origin.url'], configured)
                self.r.git(['remote', 'get-url', '--all', 'origin'], effective)
                result = self.git()
                self.assertEqual(result['reason'], 'ORIGIN_NOT_VERIFIED')
                origin = result['origin']
                self.assertEqual(tuple(origin[key] for key in ('configured_kind', 'effective_kind', 'url_rewritten',
                                 'configured_count', 'effective_count')), expected)
                self.assertFalse(any('ls-remote' in args for _, args, _ in self.r.calls))
                self.assertNotIn('private/canary', json.dumps(result))
                self.assertNotIn('example.invalid/x', json.dumps(result))

    def test_origin_configured_credentials_and_malformed_output_redacted(self):
        for configured in ['https://private-canary@github.com/example/sample.git\0',
                           'https://github.com/example/sample.git', '\0',
                           'https://github.com/example/sample.git\nprivate-canary\0']:
            with self.subTest(configured=repr(configured)):
                self.r.calls.clear()
                self.r.git(['config', '--null', '--get-all', 'remote.origin.url'], configured)
                result = self.git()
                self.assertEqual(result['reason'], 'ORIGIN_NOT_VERIFIED')
                self.assertNotIn('private-canary', json.dumps(result))
                self.assertFalse(any('ls-remote' in args for _, args, _ in self.r.calls))

    def test_origin_same_repository_rewrite_is_reported_and_crlf_supported(self):
        self.r.git(['config', '--null', '--get-all', 'remote.origin.url'], f'https://github.com/{REPO}\0')
        self.r.git(['remote', 'get-url', '--all', 'origin'], f'https://github.com/{REPO}.git\r\n')
        result = self.git()
        self.assertEqual(result['status'], 'PASS')
        self.assertTrue(result['origin']['url_rewritten'])
        self.assertTrue(result['origin']['stable_during_probe'])

    def test_configured_url_changes_while_effective_unchanged(self):
        args = ['config', '--null', '--get-all', 'remote.origin.url']
        self.r.set('git', args, [gp.Result(0, f'https://github.com/{REPO}.git\0'),
                                gp.Result(0, f'https://github.com/{REPO}\0')])
        result = self.git()
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertIsNone(result['remote_sha'])
        self.assertFalse(result['origin']['stable_during_probe'])

    def test_remote_changes_during_probe(self):
        self.r.set('git', ['remote', 'get-url', '--all', 'origin'], [gp.Result(0, f'https://github.com/{REPO}.git\n'), gp.Result(0, 'https://github.com/other/sample.git\n')])
        self.assertEqual(self.git()['tracking_freshness'], 'NOT_VERIFIED')

    def test_wrong_committer(self):
        self.r.git(['var', 'GIT_COMMITTER_IDENT'], 'Unexpected <other@example.invalid> 123 +0000\n')
        result = self.git()
        self.assertEqual(result['identity']['status'], 'BLOCKED')
        self.assertFalse(result['identity']['committer']['matches'])
        self.assertNotIn('other@example.invalid', json.dumps(result))

    def test_missing_expected_identity(self):
        result = gp.git_probe(self.r, REPO, BRANCH, '', '')
        self.assertEqual(result['identity']['reason'], 'EXPECTED_IDENTITY_REQUIRED')
        self.assertEqual(result['status'], 'BLOCKED')

    def test_gh_rest_only(self):
        result = gp.gh_probe(self.r, REPO, BRANCH)
        self.assertEqual(result['status'], 'PASS')
        self.assertEqual(result['graphql'], 'NOT_RUN')
        self.assertEqual(result['remote_sha'], SHA)
        self.assertTrue(all('graphql' not in args for _, args, _ in self.r.calls))

    def test_gh_auth_failure_even_if_public_rest_works(self):
        self.r.set('gh', ['auth', 'status', '--hostname', 'github.com'], gp.Result(1, reason='COMMAND_FAILED'))
        result = gp.gh_probe(self.r, REPO, BRANCH)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertTrue(result['repository_verified'])

    def test_gh_wrong_ref(self):
        self.r.api(f'repos/{REPO}/git/ref/heads/main', '{ref, sha: .object.sha, type: .object.type}', {'ref': 'refs/heads/other', 'sha': SHA, 'type': 'commit'})
        self.assertEqual(gp.gh_probe(self.r, REPO, BRANCH)['status'], 'BLOCKED')

    def test_inventory_pagination_and_issue_filter(self):
        self.r.empty_inventory()
        route, query, projection, _ = gp.COLLECTIONS['issues']
        self.r.api(f'repos/{REPO}/{route}?{query}per_page=100&page=1', projection, [{'number': i, 'state': 'open', 'is_pr': True} for i in range(1,101)])
        self.r.api(f'repos/{REPO}/{route}?{query}per_page=100&page=2', projection, [{'number': 101, 'state': 'open', 'is_pr': False}])
        result = gp.inventory(self.r, REPO, 2)['issues']
        self.assertEqual(result['count'], 1)
        self.assertEqual(result['pages_complete'], 2)
        self.assertEqual(result['items'][0]['number'], 101)
        self.assertFalse(result['atomic_snapshot'])
        self.assertTrue(any(f'repos/{REPO}/issues?state=open&per_page=100&page=2' in args for _, args, _ in self.r.calls))

    def test_inventory_page_limit_is_not_complete(self):
        self.r.empty_inventory()
        route, query, projection, _ = gp.COLLECTIONS['tags']
        self.r.api(f'repos/{REPO}/{route}?{query}per_page=100&page=1', projection, [{'name': f't{i}', 'sha': SHA} for i in range(100)])
        result = gp.inventory(self.r, REPO, 1)['tags']
        self.assertEqual(result['reason'], 'PAGE_LIMIT')
        self.assertNotIn('items', result)

    def test_inventory_duplicate_page_is_blocked(self):
        self.r.empty_inventory()
        route, query, projection, _ = gp.COLLECTIONS['tags']
        self.r.api(f'repos/{REPO}/{route}?{query}per_page=100&page=1', projection, [{'name': f't{i}', 'sha': SHA} for i in range(100)])
        self.r.api(f'repos/{REPO}/{route}?{query}per_page=100&page=2', projection, [{'name': 't0', 'sha': SHA}])
        self.assertEqual(gp.inventory(self.r, REPO, 2)['tags']['reason'], 'PAGE_KEYS_INVALID_OR_REPEATED')

    def test_inventory_failed_page_preserves_independent_observations(self):
        self.r.empty_inventory()
        route, query, projection, _ = gp.COLLECTIONS['tags']
        self.r.set('gh', ['api','--hostname','github.com','--method','GET',f'repos/{REPO}/{route}?{query}per_page=100&page=1','--jq',projection], gp.Result(1, reason='COMMAND_FAILED'))
        result = gp.inventory(self.r, REPO, 1)
        self.assertEqual(result['tags']['status'], 'BLOCKED')
        self.assertEqual(result['branches']['status'], 'OBSERVED')

    def test_inventory_unexpected_fields_not_exported(self):
        self.r.empty_inventory()
        route, query, projection, _ = gp.COLLECTIONS['tags']
        self.r.api(f'repos/{REPO}/{route}?{query}per_page=100&page=1', projection, [{'name':'v1','sha':SHA,'secret':'do-not-report'}])
        result = gp.inventory(self.r, REPO, 1)['tags']
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertNotIn('do-not-report', json.dumps(result))

    def test_windows_line_endings(self):
        self.r.git(['var', 'GIT_AUTHOR_IDENT'], IDENT.replace('\n', '\r\n'))
        self.r.git(['ls-remote', '--exit-code', '--refs', 'origin', 'refs/heads/main'], SHA + '\trefs/heads/main\r\n')
        self.assertEqual(self.git()['status'], 'PASS')

    def test_aggregate_requires_both_routes(self):
        self.r.api(f'repos/{REPO}/git/ref/heads/main', '{ref, sha: .object.sha, type: .object.type}', {'ref': 'refs/heads/main', 'sha': OTHER, 'type': 'commit'})
        data = gp.collect(self.r, REPO, BRANCH, 'Example | Developer', 'developer@example.invalid')
        self.assertEqual(data['status'], 'PARTIAL')
        self.assertFalse(data['remote_routes_agree'])
        self.assertFalse(data['write_authorized'])

    def test_aggregate_complete_inventory(self):
        self.r.empty_inventory()
        self.r.env['HTTPS_PROXY'] = 'configured-private-proxy'
        route, query, projection, _ = gp.COLLECTIONS['branches']
        self.r.api(f'repos/{REPO}/{route}?{query}per_page=100&page=1', projection, [{'name': BRANCH, 'sha': SHA}])
        data = gp.collect(self.r, REPO, BRANCH, 'Example | Developer', 'developer@example.invalid', True)
        self.assertEqual(data['status'], 'PASS')
        self.assertTrue(data['proxy_env_present'])
        self.assertTrue(data['inventory_branch_agrees'])
        self.assertEqual(data['network_route'], 'NOT_VERIFIED')
        self.assertNotIn('configured-private-proxy', json.dumps(data))

    def test_inventory_moving_branch_is_partial(self):
        self.r.empty_inventory()
        route, query, projection, _ = gp.COLLECTIONS['branches']
        self.r.api(f'repos/{REPO}/{route}?{query}per_page=100&page=1', projection, [{'name': BRANCH, 'sha': OTHER}])
        data = gp.collect(self.r, REPO, BRANCH, 'Example | Developer', 'developer@example.invalid', True)
        self.assertEqual(data['status'], 'PARTIAL')
        self.assertFalse(data['inventory_branch_agrees'])

    def test_mixed_git_output_is_refused_not_filtered(self):
        self.r.git(['ls-remote','--exit-code','--refs','origin','refs/heads/main'], 'route: proxy\n'+SHA+'\trefs/heads/main\n')
        result = self.git()
        self.assertIsNone(result['remote_sha'])
        self.assertEqual(result['remote_probe']['reason'], 'REMOTE_REF_OUTPUT_INVALID')

    def test_mixed_rest_output_is_refused_not_filtered(self):
        self.r.set('gh', ['api','--hostname','github.com','--method','GET',f'repos/{REPO}','--jq','{full_name, default_branch}'], gp.Result(0, 'route: proxy\n'+json.dumps({'full_name':REPO,'default_branch':BRANCH})))
        result = gp.gh_probe(self.r, REPO, BRANCH)
        self.assertFalse(result['repository_verified'])
        self.assertEqual(result['rest']['reason'], 'REPOSITORY_OUTPUT_INVALID')

    def test_validation(self):
        for bad in ['-x/main','example/..','example/x?foo','example/x&foo','https://github.com/example/sample']:
            self.assertFalse(gp.valid_repo(bad), bad)
        for bad in ['--upload-pack=x','a..b','a//b','a/.b','a.lock','a*','a&b']:
            self.assertFalse(gp.valid_branch(bad), bad)
        self.assertTrue(gp.valid_branch('feature/test-1'))


class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.execute = Mock()
        self.sleep = Mock()
        self.env = {'PATH': os.defpath, 'HTTPS_PROXY': 'http://example.invalid:8080', 'GIT_CONFIG_COUNT': '1'}
        self.runner = gp.Runner(Path.cwd(), env=self.env, execute=self.execute,
                                locate=lambda *_a, **_kw: str(Path.cwd().parent / 'trusted-tool'), sleep=self.sleep)

    def test_argv_proxy_and_environment_preserved(self):
        self.execute.return_value = subprocess.CompletedProcess([], 0, b'{}', b'')
        url = 'repos/example/sample/issues?state=open&per_page=100&page=1'
        gp.api(self.runner, url, 'map({number})')
        args, kwargs = self.execute.call_args
        self.assertIn(url, args[0])
        self.assertFalse(kwargs['shell'])
        self.assertEqual(kwargs['env']['HTTPS_PROXY'], self.env['HTTPS_PROXY'])
        self.assertEqual(kwargs['env']['GIT_CONFIG_COUNT'], '1')
        self.assertNotIn('GH_PROMPT_DISABLED', self.env)

    def test_transient_retry_bounded_and_stderr_redacted(self):
        self.execute.side_effect = [subprocess.CompletedProcess([], 1, b'', b'connection reset private details'), subprocess.CompletedProcess([], 0, b'{}', b'')]
        result = self.runner.call('gh', ['api'], retry=True)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(self.execute.call_count, 2)
        self.assertNotIn('private details', json.dumps(result.public()))

    def test_nontransient_no_retry(self):
        self.execute.return_value = subprocess.CompletedProcess([], 1, b'', b'HTTP 401 unauthorized')
        result = self.runner.call('gh', ['api'], retry=True)
        self.assertEqual(result.reason, 'COMMAND_FAILED')
        self.assertEqual(self.execute.call_count, 1)

    def test_timeout_limit(self):
        self.execute.side_effect = subprocess.TimeoutExpired(['gh'], 20)
        result = self.runner.call('gh', ['api'], retry=True)
        self.assertEqual(result.reason, 'TIMEOUT')
        self.assertEqual(result.attempts, 2)
        self.assertEqual(self.execute.call_count, 2)

    def test_checkout_executable_blocked(self):
        self.runner.locate = lambda *_a, **_kw: str(Path.cwd() / 'untrusted-tool')
        self.assertEqual(self.runner.call('gh', ['api']).reason, 'TOOL_IN_CHECKOUT')
        self.execute.assert_not_called()

    def test_explicit_helper_passes_literal_git_and_gh_arguments(self):
        with tempfile.TemporaryDirectory() as temp:
            helper = Path(temp) / 'trusted network.ps1'
            helper.write_text('# fixture only\n', encoding='utf-8')
            self.runner.network_helper = helper
            self.execute.return_value = subprocess.CompletedProcess([], 0, b'{}', b'')
            url = 'repos/example/sample/issues?state=open&per_page=100&page=1'
            gp.api(self.runner, url, 'map({number})')
            args, kwargs = self.execute.call_args
            self.assertEqual(args[0][1:5], ['-NoProfile', '-NonInteractive', '-Command', gp.POWERSHELL_DRIVER])
            self.assertNotIn(url, args[0])
            self.assertEqual(json.loads(kwargs['input']), {'helper':str(helper.resolve()), 'mode':'Gh', 'argv':['api','--hostname','github.com','--method','GET',url,'--jq','map({number})']})
            self.assertFalse(kwargs['shell'])
            self.assertNotIn('stdin', kwargs)
            self.runner.call('git', ['ls-remote', '--exit-code', '--refs', 'origin', 'refs/heads/main'], retry=True)
            self.assertEqual(json.loads(self.execute.call_args.kwargs['input'])['mode'], 'Git')
            self.runner.call('git', ['var', 'GIT_AUTHOR_IDENT'])
            self.assertEqual(self.execute.call_args.args[0][1:], ['var', 'GIT_AUTHOR_IDENT'])

    def test_invalid_helper_refused_without_native_fallback(self):
        self.runner.network_helper = Path('relative.ps1')
        result = self.runner.call('gh', ['api'])
        self.assertEqual(result.reason, 'NETWORK_HELPER_INVALID')
        self.execute.assert_not_called()

    def test_helper_inside_checkout_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            helper = root / 'network.ps1'
            helper.write_text('# fixture only\n', encoding='utf-8')
            self.assertIsNone(gp.trusted_helper(helper, root))

    def test_helper_failure_never_changes_route(self):
        with tempfile.TemporaryDirectory() as temp:
            helper = Path(temp) / 'network.ps1'
            helper.write_text('# fixture only\n', encoding='utf-8')
            self.runner.network_helper = helper
            self.execute.return_value = subprocess.CompletedProcess([], 1, b'', b'connection reset')
            result = self.runner.call('gh', ['api'], retry=True)
            self.assertEqual(result.attempts, 2)
            self.assertTrue(all(call.args[0][1:5] == ['-NoProfile', '-NonInteractive', '-Command', gp.POWERSHELL_DRIVER] and json.loads(call.kwargs['input'])['mode']=='Gh' for call in self.execute.call_args_list))

    def test_debug_context_refused_without_removal(self):
        self.runner.env['GIT_TRACE_CURL'] = 'configured-private-path'
        result = self.runner.call('git', ['var', 'GIT_AUTHOR_IDENT'])
        self.assertEqual(result.reason, 'TRACE_CONTEXT_PRESENT')
        self.execute.assert_not_called()
        self.assertNotIn('configured-private-path', json.dumps(result.public()))

    def test_missing_tool(self):
        self.runner.locate = lambda *_a, **_kw: None
        self.assertEqual(self.runner.call('gh', ['api']).reason, 'TOOL_UNAVAILABLE')
        self.execute.assert_not_called()

    def test_output_limits_and_encoding(self):
        for raw, reason in [(b'x' * (1024*1024+1), 'OUTPUT_LIMIT'), (b'\xff', 'INVALID_UTF8')]:
            self.execute.return_value = subprocess.CompletedProcess([], 0, raw, b'')
            self.assertEqual(self.runner.call('gh', ['api']).reason, reason)


@unittest.skipUnless(shutil.which('pwsh.exe' if os.name=='nt' else 'pwsh'), 'PowerShell unavailable')
class NativePowerShellTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / 'checkout'
        self.root.mkdir()
        self.helper = Path(self.tmp.name) / 'network fixture.ps1'
        self.runner = gp.Runner(self.root, network_helper=self.helper)

    def test_named_binding_separates_information_stream(self):
        self.helper.write_text("""[CmdletBinding()]param([string]$Mode='Diagnose',[string[]]$CommandArgs)
Write-Host 'private diagnostic banner'
Write-Warning 'private warning'
Write-Output (ConvertTo-Json -InputObject @{mode=$Mode; argv=@($CommandArgs)} -Compress)
exit 0
""", encoding='utf-8')
        argv=['api','--method','GET','repos/example/sample/issues?state=open&per_page=100&page=2','--jq','map({name: .name, quote: "a b"})']
        result=self.runner.call('gh',argv)
        self.assertTrue(result.ok, result.public())
        self.assertEqual(json.loads(result.out), {'mode':'Gh','argv':argv})
        self.assertNotIn('private',result.out)

    def test_exit_and_success_stream_pollution_not_hidden(self):
        self.helper.write_text("""param([string]$Mode,[string[]]$CommandArgs)
Write-Host 'diagnostic'
Write-Output 'unexpected success-stream line'
Write-Output '{}'
exit 7
""",encoding='utf-8')
        result=self.runner.call('gh',['api'])
        self.assertEqual(result.code,7)
        self.assertFalse(result.ok)
        self.helper.write_text(self.helper.read_text(encoding='utf-8').replace('exit 7','exit 0'),encoding='utf-8')
        result=self.runner.call('gh',['api'])
        self.assertTrue(result.ok)
        self.assertIsNone(gp.parse_json(result))


class NativeGitTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('git'), 'native Git unavailable')
    def test_real_effective_identity_in_disposable_checkout(self):
        # Explicit test-only environment; never change process/global settings.
        if any(k.upper().startswith('GIT_') and k.upper() != 'GIT_PAGER' for k in os.environ):
            raise RuntimeError('FIXTURE_GIT_CONTEXT_UNSAFE')
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            keys = ('PATH', 'SystemRoot', 'WINDIR', 'COMSPEC', 'PATHEXT', 'TEMP', 'TMP', 'TMPDIR', 'LANG', 'LC_ALL', 'LC_CTYPE', 'TZ')
            env = {k: v for k in keys if (v := os.getenv(k)) is not None}
            env.update(GIT_CONFIG_NOSYSTEM='1', GIT_CONFIG_GLOBAL=os.devnull)
            def git(*args):
                return subprocess.run(['git', *args], cwd=root, env=env, capture_output=True, check=True)
            git('init', '-q')
            git('config', 'user.name', 'Example | Developer')
            git('config', 'user.email', 'developer@example.invalid')
            runner = gp.Runner(root, env=env)
            self.assertEqual(gp.identity(runner, 'Example | Developer', 'developer@example.invalid')['status'], 'PASS')
            self.assertEqual(gp.identity(runner, 'Different', 'developer@example.invalid')['status'], 'BLOCKED')


if __name__ == '__main__':
    unittest.main()
