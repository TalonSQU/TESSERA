#!/usr/bin/env python3
"""Check a static page element at a narrow viewport using native Chromium."""
import argparse
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile
import threading


def redirect(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


class BrowserProfileError(ValueError):
    pass


class SiteOverlapError(ValueError):
    pass


def copy_site(source, dest, entry):
    source = Path(os.path.abspath(source))
    for path in (*reversed(source.parents), source):
        if redirect(path.lstat()):
            raise ValueError('redirected source')
    if not source.is_dir() or not (source / entry).is_file():
        raise ValueError('entry file required')
    if dest.resolve().is_relative_to(source.resolve()):
        raise SiteOverlapError()
    count = size = 0
    entries = []
    for root, dirs, files in os.walk(source, followlinks=False):
        root = Path(root)
        for name in dirs + files:
            if (name.casefold() in ('local state', 'singletonlock', 'singletoncookie',
                                    'singletonsocket', 'devtoolsactiveport', 'secure preferences')
                    or (name.casefold() == 'cookies' and root.name.casefold() == 'network')):
                raise BrowserProfileError()
            if name.casefold() in ('.git', '.env'):
                raise ValueError('private source entry')
            path = root / name
            info = path.lstat()
            if redirect(info) or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                raise ValueError('unsupported file')
            if stat.S_ISREG(info.st_mode) and info.st_nlink != 1:
                raise ValueError('linked file')
            count += 1
            if stat.S_ISREG(info.st_mode):
                size += info.st_size
            if count > 1000 or size > 32 * 1024 * 1024:
                raise ValueError('site exceeds limits')
            entries.append((path, stat.S_ISDIR(info.st_mode)))
    dest.mkdir()
    for path, is_dir in entries:
        target = dest / path.relative_to(source)
        if is_dir:
            target.mkdir()
        else:
            shutil.copyfile(path, target)


class ResultParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.value = ''

    def handle_starttag(self, tag, attrs):
        if tag == 'pre' and dict(attrs).get('id') == 'tessera-result':
            self.active = True

    def handle_endtag(self, tag):
        if tag == 'pre':
            self.active = False

    def handle_data(self, data):
        if self.active:
            self.value += data


def harness(element, entry):
    return ("""<!doctype html><meta charset=utf-8>
<iframe width="390" height="844" style="border:0" src="/""" + entry + """"></iframe>
<pre id="tessera-result">WAIT</pre><script>
document.querySelector('iframe').onload = async function() {
  const win = this.contentWindow, el = win.document.getElementById('""" + element + """');
  const r = el && el.getBoundingClientRect();
  let left = r ? Math.max(0, r.left) : 0, top = r ? Math.max(0, r.top) : 0;
  let right = r ? Math.min(win.innerWidth, r.right) : 0;
  let bottom = r ? Math.min(win.innerHeight, r.bottom) : 0;
  for (let parent = el && el.parentElement; parent; parent = parent.parentElement) {
    const style = win.getComputedStyle(parent), box = parent.getBoundingClientRect();
    const x = box.left + parent.clientLeft, y = box.top + parent.clientTop;
    if (style.overflowX !== 'visible') {
      left = Math.max(left, x); right = Math.min(right, x + parent.clientWidth);
    }
    if (style.overflowY !== 'visible') {
      top = Math.max(top, y); bottom = Math.min(bottom, y + parent.clientHeight);
    }
  }
  const visible = !!(r && el.checkVisibility({checkOpacity:true, checkVisibilityCSS:true})
    && right > left && bottom > top);
  let versions = null;
  try {
    versions = (await navigator.userAgentData.getHighEntropyValues(['fullVersionList'])).fullVersionList;
  } catch (_) {}
  document.getElementById('tessera-result').textContent = JSON.stringify({
    visible, width: win.innerWidth, height: win.innerHeight,
    rect: r ? {width:r.width, height:r.height} : null,
    visible_rect: {width:Math.max(0, right-left), height:Math.max(0, bottom-top)},
    user_agent: navigator.userAgent,
    browser_versions: versions
  });
};</script>""").encode()


def run(site, browser, element, entry):
    if not browser.is_absolute() or not browser.is_file():
        return {'status': 'NOT_VERIFIED', 'reason': 'browser unavailable'}, 2
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,63}', element):
        return {'status': 'NOT_VERIFIED', 'reason': 'invalid element id'}, 2
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}\.html', entry):
        return {'status': 'NOT_VERIFIED', 'reason': 'invalid entry'}, 2
    try:
        with tempfile.TemporaryDirectory(prefix='tessera-narrow-') as tmp:
            root = Path(tmp)
            copy_site(site, root / 'site', entry)
            page = harness(element, entry)

            class Handler(SimpleHTTPRequestHandler):
                def do_GET(self):
                    if self.path == '/_tessera_smoke':
                        self.send_response(200)
                        self.send_header('Content-Type', 'text/html; charset=utf-8')
                        self.end_headers()
                        self.wfile.write(page)
                    else:
                        super().do_GET()

                def log_message(self, *_):
                    pass

            with ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(root / 'site'))) as server:
                thread = threading.Thread(target=server.serve_forever, daemon=True)
                thread.start()
                try:
                    url = f'http://127.0.0.1:{server.server_port}/_tessera_smoke'
                    proc = subprocess.run([str(browser), '--headless=new', '--disable-gpu',
                        '--no-first-run', '--no-default-browser-check', '--disable-extensions',
                        '--disable-background-networking', '--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1',
                        '--user-data-dir=' + str(root / 'profile'), '--window-size=500,1000',
                        '--virtual-time-budget=5000', '--dump-dom', url],
                        capture_output=True, timeout=40, check=False)
                finally:
                    server.shutdown()
                    thread.join(timeout=5)
            parser = ResultParser()
            parser.feed(proc.stdout.decode('utf-8', errors='replace'))
            if proc.returncode or not parser.value.startswith('{'):
                return {'status': 'NOT_VERIFIED', 'reason': 'browser result unavailable'}, 2
            result = json.loads(parser.value)
            if result['width'] != 390 or result['height'] != 844:
                return {'status': 'NOT_VERIFIED', 'reason': 'viewport mismatch'}, 2
            result['viewport'] = {'width': result.pop('width'), 'height': result.pop('height')}
            return {**result, 'status': 'PASS' if result['visible'] else 'FAIL',
                    'physical_device': 'NOT_VERIFIED'}, 0 if result['visible'] else 1
    except BrowserProfileError:
        return {'status': 'NOT_VERIFIED', 'reason': 'browser profile detected'}, 2
    except SiteOverlapError:
        return {'status': 'NOT_VERIFIED', 'reason': 'temporary directory inside site'}, 2
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        return {'status': 'NOT_VERIFIED', 'reason': 'site or browser unavailable'}, 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, required=True)
    parser.add_argument('--browser', type=Path, required=True)
    parser.add_argument('--element-id', required=True)
    parser.add_argument('--entry', default='index.html')
    args = parser.parse_args()
    result, code = run(args.site, args.browser, args.element_id, args.entry)
    print(json.dumps(result, sort_keys=True))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
