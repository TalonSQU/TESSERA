#!/usr/bin/env python3
"""Measure fresh standalone and local Codex plugin installs on one catalog."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
from statistics import median
import subprocess
import sys
import tempfile
import time
import zipfile

from build_catalog_package import build, inspect_source
from build_codex_plugin_pilot import compare_cache, prepare
from check_codex_https_marketplace import ordinary_directory
from install_codex import runtime_snapshot, snapshot


def require(condition, code):
    if not condition:
        raise ValueError(code)


def file_hash(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def order(index):
    return ('standalone', 'plugin') if index % 2 == 0 else ('plugin', 'standalone')


@contextmanager
def clean_git_context():
    inherited = {key: value for key, value in os.environ.items() if key.upper().startswith('GIT_')}
    for key in inherited:
        del os.environ[key]
    try:
        yield
    finally:
        os.environ.update(inherited)


def measure(commands, run, clock=time.perf_counter_ns):
    start = clock()
    for command in commands:
        require(run(command).returncode == 0, 'DELIVERY_COMMAND_FAILED')
    return round((clock() - start) / 1_000_000, 3)


def verify_standalone(target, files, ids):
    require(target.is_dir() and {p.name for p in target.iterdir()} == set(ids) | {'tessera'},
            'DELIVERY_TARGET_ENTRIES')
    for name in ids:
        prefix = 'plugins/tessera/skills/' + name + '/'
        expected = {key[len(prefix):]: value for key, value in files.items() if key.startswith(prefix)}
        require('SKILL.md' in expected and snapshot(target / name) == expected, 'DELIVERY_BYTES_DIFFER')


def fixture_env(base):
    home, codex = base / 'home', base / 'codex-home'
    for path in (home, codex, base / 'roaming', base / 'local', base / 'temp', base / 'xdg'):
        path.mkdir(parents=True)
    empty = base / 'empty-git-config'
    empty.write_bytes(b'')
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(('GIT_', 'GH_', 'GITHUB_', 'OPENAI_', 'CODEX_'))}
    env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(codex),
               APPDATA=str(base / 'roaming'), LOCALAPPDATA=str(base / 'local'),
               TEMP=str(base / 'temp'), TMP=str(base / 'temp'), XDG_CONFIG_HOME=str(base / 'xdg'),
               HOMEDRIVE=home.drive, HOMEPATH=str(home)[len(home.drive):],
               GIT_CONFIG_GLOBAL=str(empty), GIT_CONFIG_NOSYSTEM='1', GIT_TERMINAL_PROMPT='0',
               PYTHONDONTWRITEBYTECODE='1')
    return env, codex


def pilot(repo, codex, workspace, expected_codex_sha256, pairs):
    with clean_git_context():
        return run_pilot(repo, codex, workspace, expected_codex_sha256, pairs)


def run_pilot(repo, codex, workspace, expected_codex_sha256, pairs):
    require(type(pairs) is int and 3 <= pairs <= 10, 'DELIVERY_PAIR_COUNT')
    workspace = ordinary_directory(workspace)
    require(codex.is_absolute() and codex.is_file() and file_hash(codex) == expected_codex_sha256,
            'DELIVERY_CODEX_PIN')
    version, commit = inspect_source(repo, require_tag=False)
    with tempfile.TemporaryDirectory(prefix='paired-delivery-', dir=workspace) as temp:
        base = Path(temp)
        version_env, _ = fixture_env(base / 'version-probe')
        version_result = subprocess.run([str(codex), '--version'], env=version_env, cwd=base,
                                        capture_output=True, timeout=30, check=False)
        cli_version = version_result.stdout.decode('ascii').strip()
        require(version_result.returncode == 0 and re.fullmatch(r'codex-cli [0-9A-Za-z.+-]+', cli_version),
                'DELIVERY_CODEX_VERSION')
        package = build(repo, base / 'archive', check_reproducible=True)
        archive = base / 'archive' / package['archive_name']
        files, _ = prepare(archive=archive, version=version, source_commit=commit,
                           archive_sha256=package['archive_sha256'])
        # prepare has verified this exact archive and its paths before extraction.
        with zipfile.ZipFile(archive) as package_zip:
            package_zip.extractall(base / 'standalone-source')
        standalone_source = base / 'standalone-source' / ('TESSERA-' + version)
        source = base / 'marketplace'
        for name, data in files.items():
            path = source / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        catalog = json.loads((repo / 'CATALOG.json').read_bytes())
        ids = [row['id'] for row in catalog['skills']]
        require(ids and len(ids) == len(set(ids)), 'DELIVERY_CATALOG_INVALID')
        observations = []
        for index in range(pairs):
            elapsed = {}
            for arm in order(index):
                arm_dir = base / f'{index}-{arm}'
                arm_dir.mkdir()
                env, codex_home = fixture_env(arm_dir)
                target = arm_dir / 'standalone-skills'
                def run(command):
                    return subprocess.run(command, cwd=arm_dir, env=env, capture_output=True,
                                          timeout=180, check=False)
                if arm == 'standalone':
                    commands = [[sys.executable, '-B', str(standalone_source / 'tools/install_codex.py'),
                                 '--target-root', str(target), '--all', '--apply']]
                else:
                    commands = [[str(codex), 'plugin', 'marketplace', 'add', str(source)],
                                [str(codex), 'plugin', 'add', 'tessera@tessera-pilot']]
                elapsed[arm] = measure(commands, run)
                if arm == 'standalone':
                    verify_standalone(target, files, ids)
                    require(snapshot(target / 'tessera') == runtime_snapshot(
                        standalone_source / 'tools/integrations/codex/tessera', router=True),
                        'DELIVERY_ROUTER_DIFFER')
                else:
                    manifests = [p for p in (codex_home / 'plugins/cache').rglob('plugin.json')
                                 if p.parent.name == '.codex-plugin']
                    require(len(manifests) == 1, 'DELIVERY_CACHE_COUNT')
                    require(compare_cache(manifests[0].parent.parent, files)['result'] == 'MATCH',
                            'DELIVERY_CACHE_DIFFER')
            observations.append(dict(pair=index + 1, order=list(order(index)), milliseconds=elapsed))
        require(inspect_source(repo, require_tag=False) == (version, commit), 'DELIVERY_SOURCE_CHANGED')
        return dict(status='FRESH_BYTES_MATCH', source_commit=commit, catalog_version=version,
                    archive_sha256=package['archive_sha256'], codex_sha256=expected_codex_sha256,
                    codex_version=cli_version,
                    skill_count=len(ids), observations=observations,
                    median_ms={arm: median(row['milliseconds'][arm] for row in observations)
                               for arm in ('standalone', 'plugin')},
                    scope='LOCAL_FRESH_INSTALL_SHARED_SKILLS', standalone_extra='TESSERA_ROUTER',
                    network_requests='NOT_VERIFIED', update_rollback='NOT_VERIFIED',
                    production_up02='NOT_VERIFIED',
                    desktop_activation='NOT_VERIFIED', os_isolation='NOT_VERIFIED',
                    production_profile='NOT_USED', release_attestation='NOT_VERIFIED')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True, help='Clean trusted TESSERA checkout')
    parser.add_argument('--codex', type=Path, required=True, help='Trusted native Codex executable')
    parser.add_argument('--codex-sha256', required=True)
    parser.add_argument('--workspace', type=Path, required=True, help='Existing private fixture parent')
    parser.add_argument('--pairs', type=int, default=3)
    args = parser.parse_args()
    try:
        result = pilot(args.repo.resolve(strict=True), args.codex, args.workspace,
                       args.codex_sha256, args.pairs)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        code = str(exc) if isinstance(exc, ValueError) and str(exc).startswith('DELIVERY_') else type(exc).__name__
        print(json.dumps(dict(status='BLOCKED', reason=code)))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
