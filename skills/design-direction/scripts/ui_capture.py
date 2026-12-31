#!/usr/bin/env python3
"""Capture an already running loopback page with optional Playwright."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
from urllib.parse import urlsplit


def origin(value):
    url = urlsplit(value)
    if (url.scheme != 'http' or url.hostname not in ('127.0.0.1', '::1')
            or url.username is not None or url.password is not None
            or url.query or url.fragment):
        raise ValueError('literal loopback HTTP URL without credentials, query or fragment required')
    return (url.scheme, url.hostname, url.port or 80)


def direct(path):
    for part in (*reversed(path.parents), path):
        try:
            info = part.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('redirected output path')


def validate(url, output, state, width, height, theme):
    target_origin = origin(url)
    if not output.is_absolute() or '..' in output.parts:
        raise ValueError('absolute output directory required')
    direct(output)
    if output.exists() or not output.parent.is_dir():
        raise ValueError('output must be new under an existing directory')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,63}', state):
        raise ValueError('invalid state id')
    if theme not in ('light', 'dark', 'system') or not all(100 <= n <= 2560 for n in (width, height)):
        raise ValueError('invalid viewport or theme')
    return target_origin


def validate_ready_id(value):
    if value is not None and not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}', value):
        raise ValueError('invalid ready id')


class BuildMismatch(ValueError):
    pass


class ThemeMismatch(ValueError):
    pass


def check_theme_marker(page, theme, marker_id, timeout_ms):
    if marker_id is None:
        return None
    marker = page.locator('#' + marker_id)
    marker.wait_for(state='visible', timeout=timeout_ms)
    declared = marker.inner_text(timeout=timeout_ms).strip()
    if declared not in ('light', 'dark') or (theme != 'system' and declared != theme):
        raise ThemeMismatch('theme marker mismatch')
    return declared


def validate_build_marker(build_id, marker_id):
    if (build_id is None) != (marker_id is None):
        raise ValueError('build id and marker id must be supplied together')
    if build_id is not None and (not re.fullmatch(r'(?:[0-9a-f]{40}|[0-9a-f]{64})', build_id)
                                 or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}', marker_id)):
        raise ValueError('invalid build marker')


def check_build_marker(page, build_id, marker_id, timeout_ms):
    if build_id is not None:
        marker = page.locator('#' + marker_id)
        marker.wait_for(state='visible', timeout=timeout_ms)
        if marker.inner_text(timeout=timeout_ms).strip() != build_id:
            raise BuildMismatch('build marker mismatch')


def wait_for_ready(page, ready_id, timeout_ms):
    if ready_id is not None:
        page.locator('#' + ready_id).wait_for(state='visible', timeout=timeout_ms)


def capture(args):
    target = validate(args.url, args.output, args.state, args.width, args.height, args.theme)
    validate_ready_id(args.ready_id)
    validate_ready_id(args.theme_marker_id)
    validate_build_marker(args.build_id, args.build_marker_id)
    if not 100 <= args.ready_timeout_ms <= 15000:
        raise ValueError('invalid readiness timeout')
    if args.scroll_lazy and not args.full_page:
        raise ValueError("scroll-lazy requires full-page")
    executable = args.browser_executable
    if executable is not None:
        if not executable.is_absolute() or not executable.is_file():
            raise ValueError('browser executable must be an existing absolute file')
        direct(executable)
    try:
        from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
    except ImportError:
        return {'status': 'NOT_VERIFIED', 'reason': 'Playwright unavailable; no installation attempted'}, 2
    viewport = {'width': args.width, 'height': args.height}
    activity = {'blocked_requests': 0, 'failed_requests': 0}
    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(headless=True, chromium_sandbox=True,
                                                 executable_path=str(executable) if executable else None)
        except Exception:
            return {'status': 'NOT_VERIFIED', 'reason': 'Chromium unavailable or launch failed'}, 2
        try:
            context = browser.new_context(viewport=viewport, service_workers='block',
                                          accept_downloads=False,
                                          color_scheme='no-preference' if args.theme == 'system' else args.theme)
            if not hasattr(context, 'route_web_socket'):
                return {'status': 'NOT_VERIFIED', 'reason': 'WebSocket routing unavailable'}, 2
            def block_socket(socket):
                activity['blocked_requests'] += 1
                socket.close()

            context.route_web_socket('**/*', block_socket)

            def restrict(route):
                try:
                    if route.request.method not in ('GET', 'HEAD') or origin(route.request.url) != target:
                        activity['blocked_requests'] += 1
                        route.abort()
                        return
                    response = route.fetch(max_redirects=0, timeout=15000)
                    if 300 <= response.status < 400:
                        activity['blocked_requests'] += 1
                        route.abort()
                    else:
                        if response.status >= 400:
                            activity['failed_requests'] += 1
                        route.fulfill(response=response)
                except Exception:
                    activity['blocked_requests'] += 1
                    route.abort()

            context.route('**/*', restrict)
            page = context.new_page()
            response = page.goto(args.url, wait_until='domcontentloaded', timeout=15000)
            if not response or not response.ok or origin(page.url) != target:
                raise ValueError('page unavailable')
            try:
                wait_for_ready(page, args.ready_id, args.ready_timeout_ms)
            except PlaywrightTimeoutError:
                return {'status': 'NOT_VERIFIED', 'reason': 'readiness marker timed out'}, 2
            try:
                check_build_marker(page, args.build_id, args.build_marker_id, args.ready_timeout_ms)
            except BuildMismatch:
                return {'status': 'NOT_VERIFIED', 'reason': 'build marker mismatch'}, 2
            except PlaywrightTimeoutError:
                return {'status': 'NOT_VERIFIED', 'reason': 'build marker timed out'}, 2
            try:
                declared_theme = check_theme_marker(page, args.theme, args.theme_marker_id, args.ready_timeout_ms)
            except ThemeMismatch:
                return {'status': 'NOT_VERIFIED', 'reason': 'theme marker mismatch'}, 2
            except PlaywrightTimeoutError:
                return {'status': 'NOT_VERIFIED', 'reason': 'theme marker timed out'}, 2
            page_info = None
            if args.full_page:
                page_info = page.evaluate('''async (scroll) => {
                    const root = document.scrollingElement || document.documentElement;
                    const startX = window.scrollX, startY = window.scrollY;
                    let steps = 0;
                    if (scroll) {
                        try {
                            while (steps < 24 && root.scrollTop + innerHeight < root.scrollHeight
                                   && root.scrollHeight <= 16000) {
                                window.scrollBy(0, innerHeight);
                                await new Promise(resolve => setTimeout(resolve, 150));
                                steps++;
                            }
                        } finally { window.scrollTo(startX, startY); }
                    }
                    return {width: root.scrollWidth, height: root.scrollHeight, steps,
                            reached_end: root.scrollTop + innerHeight >= root.scrollHeight
                                         || (scroll && steps < 24 && root.scrollHeight <= 16000)};
                }''', args.scroll_lazy)
                if page_info['width'] > 4096 or page_info['height'] > 16000:
                    raise ValueError("full page exceeds capture bounds")
            png = page.screenshot(type='png', timeout=15000, full_page=args.full_page)
            if len(png) > 16 * 1024 * 1024:
                raise ValueError('capture exceeds evidence limit')
        finally:
            browser.close()
    metadata = {'state_id': args.state, 'viewport': viewport, 'theme': args.theme,
                'artifact': {'path': 'capture.png', 'sha256': hashlib.sha256(png).hexdigest()},
                'activity': activity, 'theme_status': 'NOT_VERIFIED'}
    if declared_theme is not None:
        metadata['theme_status'] = 'DECLARED_OBSERVED' if args.theme == 'system' else 'DECLARED_MATCH'
        metadata['declared_theme'] = declared_theme
        metadata['theme_marker_id'] = args.theme_marker_id
    if args.build_id is not None:
        metadata['artifact']['build_id'] = args.build_id
        metadata['build_marker_id'] = args.build_marker_id
        metadata['build_marker_status'] = 'DECLARED_MATCH'
    if args.ready_id is not None:
        metadata['ready_id'] = args.ready_id
    if page_info is not None:
        metadata['full_page'] = page_info
    direct(args.output)
    args.output.mkdir()
    with (args.output / 'capture.png').open('xb') as stream:
        stream.write(png)
    with (args.output / 'capture.json').open('x', encoding='utf-8') as stream:
        json.dump(metadata, stream, indent=2)
    return dict(status='CAPTURED', **metadata), 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--state', required=True)
    parser.add_argument('--width', type=int, required=True)
    parser.add_argument('--height', type=int, required=True)
    parser.add_argument('--theme', choices=('light', 'dark', 'system'), required=True)
    parser.add_argument('--ready-id', help='Wait for a visible element with this HTML id')
    parser.add_argument('--theme-marker-id', help='Visible element declaring light or dark')
    parser.add_argument('--ready-timeout-ms', type=int, default=5000)
    parser.add_argument('--build-id', help='Expected lowercase commit or build digest')
    parser.add_argument('--build-marker-id', help='Visible HTML id containing the declared build ID')
    parser.add_argument('--full-page', action='store_true')
    parser.add_argument('--scroll-lazy', action='store_true')
    parser.add_argument('--browser-executable', type=Path,
                        help='Optional absolute path to a trusted Chromium executable')
    args = parser.parse_args(argv)
    try:
        result, code = capture(args)
    except Exception:
        result, code = {'status': 'NOT_VERIFIED', 'reason': 'invalid input or capture failed'}, 1
    print(json.dumps(result))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
