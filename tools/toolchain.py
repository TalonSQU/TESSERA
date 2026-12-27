#!/usr/bin/env python3
"""Plan local tool use without installing or executing external programs."""
import argparse
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def entry(capabilities, *, exe=(), python=(), builtin=None, repo=None, reuse, boundary):
    return dict(capabilities=capabilities.split(), exe=exe, python=python, builtin=builtin,
                repo=repo, reuse=reuse, boundary=boundary)


TOOLS = {
    'playwright-mcp': entry('browser-agent', reuse='Optional MCP client', boundary='Browser session and network require scope approval'),
    'playwright-test': entry('browser-test visual-test', exe=('playwright',), reuse='skills/design-direction/scripts/ui_capture.py', boundary='Browser binary and test runner require separate verification'),
    'chrome-devtools': entry('browser-diagnostics', exe=('chrome', 'chromium', 'msedge'), reuse='skills/design-direction/scripts/ui_capture.py', boundary='Browser presence does not establish DevTools availability'),
    'lighthouse-ci': entry('performance seo accessibility', exe=('lhci',), reuse='tools/web_quality_report.py', boundary='Collect only against an authorized target'),
    'axe-core': entry('accessibility', reuse='tools/web_quality_report.py', boundary='Requires a rendered-page report; manual review remains necessary'),
    'comfyui': entry('image-generation', reuse='No generation adapter; skills/real-asset-composer/SKILL.md preserves originals', boundary='Generated content must be labeled; models and workflows need review'),
    'blender': entry('3d-render', exe=('blender',), reuse='External local render adapter', boundary='Review scripts, assets and licenses before execution'),
    'gimp': entry('raster-edit', exe=('gimp',), reuse='skills/real-asset-composer/scripts/edit_photo.py', boundary='Preserve originals and record edits'),
    'inkscape': entry('vector-edit', exe=('inkscape',), reuse='skills/design-direction/scripts/asset_pack.py', boundary='Treat SVG and external references as untrusted'),
    'pillow': entry('raster-edit batch-images', python=('Pillow',), reuse='skills/photo-collage-print/scripts/collage.py', boundary='Optional dependency; validate inputs and output bounds'),
    'opencv': entry('image-analysis mockups', python=('opencv-python', 'opencv-python-headless'), reuse='Optional local image analysis', boundary='Verify source fidelity independently'),
    'sharp': entry('image-optimization', reuse='Optional project-local Node dependency', boundary='Inspect the project lockfile before use'),
    'fabric-js': entry('canvas-editor', reuse='Optional project-local Node dependency', boundary='Inspect the project lockfile before use'),
    'three-js': entry('3d-preview', reuse='Optional project-local Node dependency', boundary='Inspect the project lockfile before use'),
    'sqlite': entry('local-database', builtin='sqlite3', reuse='Python standard library sqlite3', boundary='Protect data and backups; never open production for tests'),
    'goaccess': entry('access-log-analysis', exe=('goaccess',), reuse='tools/access_log_summary.py', boundary='Logs may contain personal data'),
    'owasp-zap': entry('security-scan', exe=('zap.sh', 'zap.bat', 'zaproxy'), reuse='Optional isolated scanner', boundary='Active scanning requires explicit target authorization'),
    'k6': entry('load-test', exe=('k6',), reuse='Optional isolated load runner', boundary='Load only an authorized target with a resource budget'),
    'tessera': entry('agent-workflow', repo='skills/repository-workflow/SKILL.md', reuse='skills/repository-workflow/SKILL.md', boundary='Skill presence does not prove client activation'),
}


def observe(tool):
    observations = []
    for name in tool['exe']:
        if shutil.which(name):
            observations.append({'kind': 'PATH_NAME', 'name': name})
    for name in tool['python']:
        try:
            version = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            continue
        observations.append({'kind': 'DISTRIBUTION_METADATA', 'name': name, 'version': version})
    if tool['builtin'] and importlib.util.find_spec(tool['builtin']):
        observations.append({'kind': 'MODULE_SPEC', 'name': tool['builtin']})
    if tool['repo'] and (ROOT / tool['repo']).is_file():
        observations.append({'kind': 'REPOSITORY_FILE', 'name': tool['repo']})
    return observations


def plan(capabilities=(), names=()):
    known = {c for tool in TOOLS.values() for c in tool['capabilities']}
    if set(capabilities) - known or set(names) - TOOLS.keys():
        raise ValueError('unknown capability or tool')
    rows = []
    for name, tool in TOOLS.items():
        if names and name not in names or capabilities and not set(capabilities).intersection(tool['capabilities']):
            continue
        observations = observe(tool)
        rows.append({'tool': name, 'capabilities': tool['capabilities'],
                     'availability': 'OBSERVED' if observations else 'NOT_CHECKED_OR_MISSING',
                     'observations': observations, 'reuse': tool['reuse'], 'boundary': tool['boundary']})
    return {'schema_version': 1, 'mode': 'READ_ONLY_PLAN', 'execution_verified': False, 'tools': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--capability', action='append', default=[])
    group.add_argument('--tool', action='append', default=[])
    args = parser.parse_args()
    try:
        print(json.dumps(plan(args.capability, args.tool), indent=2, sort_keys=True))
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    main()
