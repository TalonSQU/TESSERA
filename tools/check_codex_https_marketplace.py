#!/usr/bin/env python3
"""Run a synthetic, loopback-only HTTPS Git marketplace pilot with native Codex."""

import argparse
import hashlib
import http.server
import json
import os
import re
from pathlib import Path
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from build_codex_plugin_pilot import compare_cache


def ordinary_directory(path):
    if not path.is_absolute() or not path.is_dir():
        raise ValueError("WORKSPACE_INVALID")
    home = Path.home()
    if path == path.parent or path == home or path in home.parents:
        raise ValueError("WORKSPACE_PROTECTED")
    for item in (path, *path.parents):
        info = item.lstat()
        if item.is_symlink() or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ValueError("WORKSPACE_REDIRECTED")
    return path


def confirmed_pin_conflict(result):
    expected = b"Error: marketplace 'tessera-pilot' is already added from a different source; remove it before adding this source"
    return result.returncode != 0 and result.stderr.strip() == expected


def measure_command(phase, command, run, requests, clock=None):
    clock = clock or time.perf_counter_ns
    before, request_count = clock(), len(requests)
    result = run(command)
    elapsed = (clock() - before) / 1_000_000
    return result, {'phase': phase, 'elapsed_ms': round(elapsed, 3),
                    'loopback_requests': len(requests) - request_count, 'exit_code': result.returncode}


def main():
    parser = argparse.ArgumentParser(description="Exercise Codex marketplace over loopback TLS Git.")
    parser.add_argument("--codex", type=Path, required=True, help="Trusted native Codex executable")
    parser.add_argument("--openssl", type=Path, required=True, help="Trusted OpenSSL executable")
    parser.add_argument("--workspace", type=Path, required=True, help="Existing private fixture parent")
    args = parser.parse_args()
    root = ordinary_directory(args.workspace)
    native, openssl = args.codex, args.openssl
    if not all(p.is_absolute() and p.is_file() for p in (native, openssl)):
        raise ValueError("EXECUTABLE_INVALID")
    with tempfile.TemporaryDirectory(prefix="https-plugin-", dir=root) as temporary:
        base = Path(temporary)
        home, codex, source = base / "home", base / "codex-home", base / "fixture.git"
        for path in (home, codex, source / ".agents/plugins", source / "plugins/tessera/.codex-plugin",
                     source / "plugins/tessera/skills/probe", base / "roaming", base / "local",
                     base / "temp", base / "xdg"):
            path.mkdir(parents=True)
        empty = base / "empty-config"
        empty.write_bytes(b"")
        env = {k: v for k, v in os.environ.items()
               if not k.upper().startswith(("GIT_", "GH_", "GITHUB_", "OPENAI_"))}
        env.update(HOME=str(home), USERPROFILE=str(home), CODEX_HOME=str(codex),
                   APPDATA=str(base / "roaming"), LOCALAPPDATA=str(base / "local"),
                   TEMP=str(base / "temp"), TMP=str(base / "temp"), XDG_CONFIG_HOME=str(base / "xdg"),
                   HOMEDRIVE=home.drive, HOMEPATH=str(home)[len(home.drive):],
                   GIT_CONFIG_GLOBAL=str(empty), GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0",
                   NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1",
                   GIT_AUTHOR_DATE="2000-01-01T00:00:00Z", GIT_COMMITTER_DATE="2000-01-01T00:00:00Z")

        def run(command, **kwargs):
            return subprocess.run(command, env=env, cwd=base, capture_output=True, timeout=90, **kwargs)

        def checked(command):
            result = run(command)
            if result.returncode:
                raise RuntimeError("COMMAND_FAILED")
            return result.stdout

        cli_version = checked([str(native), "--version"]).decode("utf-8").strip()
        cli_hash = hashlib.sha256()
        with native.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                cli_hash.update(block)

        (source / ".agents/plugins/marketplace.json").write_text(json.dumps({
            "name": "tessera-pilot", "plugins": [{"name": "tessera",
            "source": {"source": "local", "path": "./plugins/tessera"},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "category": "Productivity"}]}), encoding="utf-8")
        (source / "plugins/tessera/.codex-plugin/plugin.json").write_text(
            json.dumps({"name": "tessera", "version": "0.0.1", "skills": "./skills/"}), encoding="utf-8")
        (source / "plugins/tessera/skills/probe/SKILL.md").write_text(
            "---\nname: probe\ndescription: Synthetic fixture\n---\n", encoding="utf-8")
        checked(["git", "-C", str(source), "init", "-q"])
        checked(["git", "-C", str(source), "add", "."])
        checked(["git", "-C", str(source), "-c", "user.name=Fixture", "-c",
                 "user.email=fixture@example.invalid", "commit", "-q", "-m", "fixture"])
        sha = checked(["git", "-C", str(source), "rev-parse", "HEAD"]).decode().strip()
        skill = source / "plugins/tessera/skills/probe/SKILL.md"
        original = skill.read_bytes()
        skill.write_bytes(original + b"\nSecond synthetic version.\n")
        manifest = source / "plugins/tessera/.codex-plugin/plugin.json"
        manifest.write_text(json.dumps({"name": "tessera", "version": "0.0.2", "skills": "./skills/"}), encoding="utf-8")
        checked(["git", "-C", str(source), "add", "."])
        checked(["git", "-C", str(source), "-c", "user.name=Fixture", "-c",
                 "user.email=fixture@example.invalid", "commit", "-q", "-m", "second fixture"])
        second_sha = checked(["git", "-C", str(source), "rev-parse", "HEAD"]).decode().strip()
        updated = skill.read_bytes()
        def expected_files(commit):
            names = (".codex-plugin/plugin.json", "skills/probe/SKILL.md")
            return {"plugins/tessera/" + name: checked(
                ["git", "-C", str(source), "show", f"{commit}:plugins/tessera/{name}"]) for name in names}

        first_files, second_files = expected_files(sha), expected_files(second_sha)
        cert, key = base / "cert.pem", base / "key.pem"
        checked([str(openssl), "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                 "-keyout", str(key), "-out", str(cert), "-subj", "/CN=localhost",
                 "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1"])
        env.update(GIT_SSL_CAINFO=str(cert))
        if sys.platform == "win32":
            env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="http.sslBackend", GIT_CONFIG_VALUE_0="openssl")
        requests, diagnostics = [], []

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def serve(self):
                from urllib.parse import urlsplit
                url = urlsplit(self.path)
                if not url.path.startswith("/fixture.git/"):
                    self.send_error(404)
                    return
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 <= length <= 4 * 1024 * 1024:
                    self.send_error(413)
                    return
                requests.append(self.command)
                cgi = dict(env, GIT_PROJECT_ROOT=str(base), GIT_HTTP_EXPORT_ALL="1",
                           PATH_INFO=url.path, QUERY_STRING=url.query, REQUEST_METHOD=self.command,
                           CONTENT_TYPE=self.headers.get("Content-Type", ""), CONTENT_LENGTH=str(length))
                response = subprocess.run(["git", "http-backend"], env=cgi, input=self.rfile.read(length),
                                          capture_output=True, timeout=30)
                if response.returncode:
                    diagnostics.append("backend: " + response.stderr.decode(errors="replace")[:300])
                    self.send_error(500)
                    return
                headers, separator, body = response.stdout.partition(b"\r\n\r\n")
                if not separator:
                    diagnostics.append("headers: " + repr(response.stdout[:200]))
                    self.send_error(500)
                    return
                pairs = [line.decode("latin1").split(":", 1) for line in headers.split(b"\r\n")]
                status = next((int(v.strip().split()[0]) for k, v in pairs if k.lower() == "status"), 200)
                self.send_response(status)
                for k, v in pairs:
                    if k.lower() != "status":
                        self.send_header(k, v.strip())
                if not any(k.lower() == "content-length" for k, _ in pairs):
                    self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = serve
            do_POST = serve

        class Server(http.server.ThreadingHTTPServer):
            def handle_error(self, request, client_address):
                import traceback
                diagnostics.append(traceback.format_exc()[-1200:])

        server = Server(("127.0.0.1", 0), Handler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            measurements = []
            def measured(phase, command, require_success=True):
                result, record = measure_command(phase, command, run, requests)
                measurements.append(record)
                if require_success and result.returncode:
                    raise RuntimeError("COMMAND_FAILED")
                return result

            url = f"https://localhost:{server.server_port}/fixture.git"
            probe = measured("git_probe", ["git", "ls-remote", url], False)
            if probe.returncode:
                raise RuntimeError("HTTPS_GIT_PROBE_FAILED")
            measured("install_marketplace", [str(native), "plugin", "marketplace", "add", url, "--ref", sha])
            measured("install_plugin", [str(native), "plugin", "add", "tessera@tessera-pilot"])
            manifests = [p for p in (codex / "plugins/cache").rglob("plugin.json") if p.parent.name == ".codex-plugin"]
            if len(manifests) != 1:
                raise RuntimeError("CACHE_COUNT_INVALID")
            cache = manifests[0].parent.parent
            actual = (cache / "skills/probe/SKILL.md").read_bytes()
            if actual != original or compare_cache(cache, first_files)["result"] != "MATCH":
                raise RuntimeError("CACHE_BYTES_DIFFERENT")
            conflict = measured("direct_pin_change", [str(native), "plugin", "marketplace", "add", url, "--ref", second_sha], False)
            if not confirmed_pin_conflict(conflict):
                raise RuntimeError("PIN_CHANGE_CONFLICT_NOT_VERIFIED")
            measured("update_remove", [str(native), "plugin", "marketplace", "remove", "tessera-pilot"])
            measured("update_marketplace", [str(native), "plugin", "marketplace", "add", url, "--ref", second_sha])
            measured("update_plugin", [str(native), "plugin", "add", "tessera@tessera-pilot"])
            manifests = [p for p in (codex / "plugins/cache").rglob("plugin.json") if p.parent.name == ".codex-plugin"]
            second = [p.parent.parent for p in manifests if json.loads(p.read_bytes())["version"] == "0.0.2"]
            if (len(second) != 1 or (second[0] / "skills/probe/SKILL.md").read_bytes() != updated
                    or compare_cache(second[0], second_files)["result"] != "MATCH"):
                raise RuntimeError("UPDATE_CACHE_BYTES_DIFFERENT")
            measured("rollback_remove", [str(native), "plugin", "marketplace", "remove", "tessera-pilot"])
            measured("rollback_marketplace", [str(native), "plugin", "marketplace", "add", url, "--ref", sha])
            measured("rollback_plugin", [str(native), "plugin", "add", "tessera@tessera-pilot"])
            manifests = [p for p in (codex / "plugins/cache").rglob("plugin.json") if p.parent.name == ".codex-plugin"]
            restored = [p.parent.parent for p in manifests if json.loads(p.read_bytes())["version"] == "0.0.1"]
            if (len(restored) != 1 or (restored[0] / "skills/probe/SKILL.md").read_bytes() != original
                    or compare_cache(restored[0], first_files)["result"] != "MATCH"):
                raise RuntimeError("ROLLBACK_CACHE_BYTES_DIFFERENT")
            print(json.dumps(dict(cli_version=cli_version, cli_sha256=cli_hash.hexdigest(),
                                  https_git="PASS", pinned_commit=sha, cache_bytes="MATCH",
                                  updated_commit=second_sha, update_bytes="MATCH", rollback_bytes="MATCH",
                                  direct_pin_change="REFUSED", requests=len(requests), measurements=measurements,
                                  github_https="NOT_VERIFIED",
                                  os_isolation="NOT_VERIFIED", production_profile="NOT_USED")))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        code = str(exc) if re.fullmatch(r"[A-Z_]+", str(exc)) else type(exc).__name__
        print(json.dumps({"status": "BLOCKED", "reason": code}))
        raise SystemExit(1) from None
