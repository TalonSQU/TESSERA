"""Redacted native GitHub CLI failure classification, not live HTTP proof."""
import contextlib
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import catalog_index as c
from check_official_local_install import run_command, InstallCheckError
from check_official_remote_install import observe_core_quota


class GhDiagnosticTests(unittest.TestCase):
    def result(self, stderr, status=1):
        return subprocess.CompletedProcess(["private-path"], status, stdout=b"private-fixture",
                                           stderr=stderr)

    def test_http_reported_status_only(self):
        for status in (401, 403, 404, 429, 500, 503):
            with self.subTest(status=status):
                for stderr in (f"gh: private-fixture (HTTP {status})",
                               f"HTTP {status}: private-fixture".encode()):
                    self.assertEqual(c.gh_failure_code("CATALOG_API_FAILED", self.result(stderr)),
                                     f"CATALOG_API_FAILED_HTTP_REPORTED_{status}")

    def test_nested_blob_http_status_is_redacted_and_unambiguous(self):
        wrapper = ('failed to install skill "private": could not fetch '
                   'skills/private/references/file.md: could not fetch blob: ')
        for detail in ("HTTP 502: private", "unexpected HTTP 503 for GET private"):
            with self.subTest(detail=detail):
                expected = "502" if detail.startswith("HTTP") else "503"
                self.assertEqual(c.gh_failure_code("INSTALL", self.result(wrapper + detail)),
                                 "INSTALL_HTTP_REPORTED_" + expected)
        self.assertEqual(c.gh_failure_code("INSTALL", self.result(
            wrapper + "HTTP 502: private (HTTP 403)")), "INSTALL_UNCLASSIFIED")
        self.assertEqual(c.gh_failure_code("INSTALL", self.result(
            "unrelated text " + wrapper + "HTTP 502: private")), "INSTALL_UNCLASSIFIED")

    def test_ambiguous_malformed_or_oversized_is_unclassified(self):
        for stderr in (b"secret fixture", b"gh: (HTTP 200)", b"(HTTP 403) (HTTP 429)",
                       b"x" * 65537, None, "path HTTP 403 other"):
            self.assertEqual(c.gh_failure_code("REMOTE_INSTALL_TAG_FAILED", self.result(stderr)),
                             "REMOTE_INSTALL_TAG_FAILED_UNCLASSIFIED")

    def test_reported_native_install_phases_without_raw_output(self):
        for message, phase in (
            ("could not resolve version: private-ref", "REF"),
            ("gh: could not look up repository private-fixture: detail", "REPOSITORY"),
            ("could not fetch repository tree: private-fixture", "DISCOVERY"),
            ("could not read skill directory: private-fixture", "DISCOVERY"),
            ('failed to install skill "private-fixture": could not list skill files: detail', "TREE"),
            ('failed to install skill "private-fixture": could not fetch private-path: could not fetch blob: detail', "BLOB"),
            ("could not fetch latest release: private-detail", "REF"),
            ('failed to install skill "private-fixture": could not inject metadata: detail', "METADATA"),
            ('failed to install skill "private-fixture": could not write private-path: detail', "FILESYSTEM"),
        ):
            with self.subTest(phase=phase):
                self.assertEqual(c.gh_failure_code("REMOTE_INSTALL_TAG_FAILED",
                                                   self.result(message.encode())),
                                 "REMOTE_INSTALL_TAG_FAILED_PHASE_REPORTED_" + phase)

    def test_http_marker_precedes_phase_and_ambiguity_fails_closed(self):
        self.assertEqual(c.gh_failure_code("REMOTE_INSTALL_TAG_FAILED",
                         self.result("could not resolve version: detail (HTTP 403)")),
                         "REMOTE_INSTALL_TAG_FAILED_HTTP_REPORTED_403")
        for text in ("could not resolve version: detail\ncould not look up repository x: detail",
                     "could not resolve version: detail (HTTP 403) (HTTP 429)",
                     "prefix could not resolve version: detail",
                     "could not fetch arbitrary private-data: detail",
                     'failed to install skill "x": unrelated private-fixture'):
            self.assertEqual(c.gh_failure_code("REMOTE_INSTALL_TAG_FAILED", self.result(text)),
                             "REMOTE_INSTALL_TAG_FAILED_UNCLASSIFIED")

    def test_reported_native_update_outer_wrappers(self):
        for message, phase in (
            ('X Failed to update fixture: failed to install skill "fixture": could not list skill files: private', "TREE"),
            ('X Failed to update fixture: failed to install skill "fixture": could not fetch private-path: could not fetch blob: private', "BLOB"),
            ('X Failed to update fixture: could not create staging directory: private', "FILESYSTEM"),
            ('X Failed to update fixture: could not move private-path into place: private', "FILESYSTEM"),
            ('X Failed to update fixture: could not move private-path aside: private', "FILESYSTEM"),
            ('! Skipping fixture: could not resolve owner/repo: private', "LOOKUP"),
            ('X Skipping fixture: could not resolve owner/repo: private', "LOOKUP"),
            ('! Skipping fixture: invalid repository metadata: private', "METADATA"),
            ('! Skipping fixture: could not fetch repository tree: private', "DISCOVERY"),
            ('X Not updating fixture: owner/repo is not the repository it was installed from. To use the new repository, reinstall the skill with `gh skill install`', "REPOSITORY_IDENTITY"),
        ):
            with self.subTest(phase=phase, message=message):
                self.assertEqual(c.gh_failure_code("UPDATE_NATIVE_APPLY_FAILED", self.result(message)),
                                 "UPDATE_NATIVE_APPLY_FAILED_PHASE_REPORTED_" + phase)

    def test_update_wrapper_unknown_conflicting_and_http(self):
        for message in (
            "X Failed to update fixture: private unknown",
            "prefix X Failed to update fixture: could not create staging directory: detail",
            "X Failed to update fixture: could not create staging directory: detail\n"
            "! Skipping fixture: could not fetch repository tree: detail",
            "X Failed to update fixture: could not move private arbitrary detail",
        ):
            self.assertEqual(c.gh_failure_code("UPDATE_NATIVE_APPLY_FAILED", self.result(message)),
                             "UPDATE_NATIVE_APPLY_FAILED_UNCLASSIFIED")
        self.assertEqual(c.gh_failure_code("UPDATE_NATIVE_APPLY_FAILED", self.result(
            "X Failed to update fixture: could not create staging directory: detail (HTTP 503)")),
            "UPDATE_NATIVE_APPLY_FAILED_HTTP_REPORTED_503")

    def test_success_missing_expected_output_is_not_http_failure(self):
        self.assertEqual(c.gh_failure_code("UPDATE_NATIVE_APPLY_FAILED",
                         self.result("gh: (HTTP 403)", 0)),
                         "UPDATE_NATIVE_APPLY_FAILED_EXPECTED_OUTPUT")

    def test_transport_returns_only_fixed_failure_code(self):
        with mock.patch.object(c.subprocess, "run",
                               return_value=self.result(b"gh: private-fixture (HTTP 429)")):
            with self.assertRaisesRegex(c.CatalogError, "^CATALOG_API_FAILED_HTTP_REPORTED_429_ENDPOINT_REPOSITORY$"):
                c.gh_transport(pathlib.Path(sys.executable).absolute())("")

    def test_transport_framed_response(self):
        for status, stderr, expected in (
            (403, b"gh: private (HTTP 403)", "CATALOG_API_FAILED_HTTP_REPORTED_403_ENDPOINT_REPOSITORY_LIMIT_PRIMARY_LIMIT_REPORTED"),
            (403, b"gh: private (HTTP 429)", "CATALOG_API_FAILED_HTTP_REPORTED_429_ENDPOINT_REPOSITORY"),
        ):
            run = self.result(stderr)
            run.stdout = f"HTTP/2 {status}\r\nX-RateLimit-Remaining: 0\r\n\r\n{{}}".encode()
            with mock.patch.object(c.subprocess, "run", return_value=run) as runner:
                with self.assertRaisesRegex(c.CatalogError, "^" + expected + "$"):
                    c.gh_transport(pathlib.Path(sys.executable).absolute())("")
                self.assertEqual(runner.call_count, 1)
        run = self.result(b"", 0)
        run.stdout = b'HTTP/2 200\r\nContent-Type: application/json\r\n\r\n{"ok":true}'
        with mock.patch.object(c.subprocess, "run", return_value=run):
            self.assertEqual(c.gh_transport(pathlib.Path(sys.executable).absolute())(""), {"ok": True})

    def test_tag_phase_wrappers_are_reported_without_raw_values(self):
        for message, phase in (
            ('could not resolve version: tag "private-ref" not found in owner/repo: private', "REF_TAG_LOOKUP"),
            ('could not resolve version: could not dereference annotated tag "private-ref": private', "REF_TAG_DEREFERENCE"),
            ('could not resolve version: unknown private wrapper', "REF"),
        ):
            self.assertEqual(c.gh_failure_code("REMOTE_INSTALL_TAG_FAILED", self.result(message)),
                             "REMOTE_INSTALL_TAG_FAILED_PHASE_REPORTED_" + phase)
        message = ('could not resolve version: tag "private-ref" not found in owner/repo: detail\n'
                   'could not resolve version: could not dereference annotated tag "private-ref": detail')
        self.assertEqual(c.gh_failure_code("REMOTE_INSTALL_TAG_FAILED", self.result(message)),
                         "REMOTE_INSTALL_TAG_FAILED_UNCLASSIFIED")
        self.assertEqual(c.gh_failure_code("REMOTE_INSTALL_TAG_FAILED", self.result(
            'could not resolve version: tag "private-ref" not found in owner/repo: detail (HTTP 403)')),
            "REMOTE_INSTALL_TAG_FAILED_HTTP_REPORTED_403")

    def test_failed_response_diagnostics_are_bounded_and_redacted(self):
        for status, headers, classification, counters in (
            (403, b"X-RateLimit-Remaining: 0\r\nX-RateLimit-Reset: 123\r\n",
             "PRIMARY_LIMIT_REPORTED", {"remaining": 0, "reset": 123}),
            (429, b"Retry-After: 30\r\n", "RATE_LIMIT_REPORTED", {"retry_after": 30}),
            (403, b"Retry-After: 30\r\n", "COOLDOWN_REPORTED", {"retry_after": 30}),
            (403, b"Retry-After: 1\r\nRetry-After: 2\r\n", "UNKNOWN", {}),
            (403, b"Retry-After: private\r\n", "UNKNOWN", {}),
            (403, b"", "RATE_OR_ACCESS_UNKNOWN", {}),
        ):
            run = self.result(f"gh: private (HTTP {status})")
            run.stdout = (f"HTTP/2 {status}\r\n".encode() + headers +
                          b"Authorization: private\r\n\r\nprivate")
            output = io.StringIO()
            with mock.patch.object(c.subprocess, "run", return_value=run), contextlib.redirect_stderr(output):
                with self.assertRaises(c.CatalogError) as error:
                    c.gh_transport(pathlib.Path(sys.executable).absolute())("git/ref/heads/main")
            line = output.getvalue().strip()
            self.assertNotIn("private", line)
            self.assertEqual(json.loads(line.removeprefix("GH_HTTP_DIAGNOSTIC: ")),
                             {"status": status, "endpoint": "REF", "classification": classification,
                              "retry_authorized": False, **counters})
            self.assertEqual(str(error.exception), f"CATALOG_API_FAILED_HTTP_REPORTED_{status}"
                             f"_ENDPOINT_REF_LIMIT_{classification}")

    def test_failed_response_reports_allowed_rate_resource(self):
        run = self.result("gh: private (HTTP 403)")
        run.stdout = (b"HTTP/2 403\nX-RateLimit-Remaining: 0\r\n"
                      b"X-RateLimit-Resource: core\r\n\r\nprivate")
        output = io.StringIO()
        with mock.patch.object(c.subprocess, "run", return_value=run), contextlib.redirect_stderr(output):
            with self.assertRaises(c.CatalogError):
                c.gh_transport(pathlib.Path(sys.executable).absolute())("git/blobs/" + "a" * 40)
        self.assertEqual(json.loads(output.getvalue().removeprefix("GH_HTTP_DIAGNOSTIC: ")),
                         {"status": 403, "endpoint": "BLOB", "classification": "PRIMARY_LIMIT_REPORTED",
                          "retry_authorized": False, "remaining": 0, "resource": "core"})

    def test_failed_response_counters_are_header_only_and_bounded(self):
        for status in (403, 429):
            run = self.result(f"gh: private (HTTP {status})")
            run.stdout = (f"HTTP/2 {status}\r\n".encode() +
                          b"X-RateLimit-Remaining: 0\r\nX-RateLimit-Limit: 5000\r\n"
                          b"X-RateLimit-Used: 5000\r\nX-RateLimit-Resource: core\r\n\r\n"
                          b"X-RateLimit-Limit: 9999\r\nX-RateLimit-Used: private\r\n")
            output = io.StringIO()
            with mock.patch.object(c.subprocess, "run", return_value=run), contextlib.redirect_stderr(output):
                with self.assertRaises(c.CatalogError):
                    c.gh_transport(pathlib.Path(sys.executable).absolute())("git/blobs/" + "a" * 40)
            result = json.loads(output.getvalue().removeprefix("GH_HTTP_DIAGNOSTIC: "))
            self.assertEqual((result['limit'], result['used']), (5000, 5000))
            self.assertEqual(result['classification'], 'PRIMARY_LIMIT_REPORTED')
            self.assertNotIn('private', output.getvalue())
            self.assertFalse(result['retry_authorized'])

    def test_optional_rate_counters_reject_invalid_or_duplicate_values(self):
        from tools.catalog_http_diagnostics import classify
        for extras in ([("X-RateLimit-Limit", "private"), ("X-RateLimit-Used", "12345678901")],
                       [("X-RateLimit-Limit", "5000"), ("x-ratelimit-limit", "5000"),
                        ("X-RateLimit-Used", "3"), ("x-ratelimit-used", "4")]):
            result = classify(403, [("X-RateLimit-Remaining", "0"), *extras])
            self.assertEqual(result, {"classification": "PRIMARY_LIMIT_REPORTED",
                                      "retry_authorized": False, "remaining": 0})

    def test_rate_counters_in_response_body_are_never_observed(self):
        run = self.result("gh: private (HTTP 429)")
        run.stdout = (b"HTTP/2 429\r\nX-RateLimit-Remaining: 3\r\n\r\n"
                      b"X-RateLimit-Limit: 5000\r\nX-RateLimit-Used: 4997\r\n")
        output = io.StringIO()
        with mock.patch.object(c.subprocess, "run", return_value=run), contextlib.redirect_stderr(output):
            with self.assertRaises(c.CatalogError):
                c.gh_transport(pathlib.Path(sys.executable).absolute())("git/blobs/" + "a" * 40)
        result = json.loads(output.getvalue().removeprefix("GH_HTTP_DIAGNOSTIC: "))
        self.assertNotIn('limit', result)
        self.assertNotIn('used', result)
        self.assertEqual(result['classification'], 'RATE_LIMIT_REPORTED')

    def test_rate_resource_is_allowlisted_and_unambiguous(self):
        from tools.catalog_http_diagnostics import classify
        for resource in ("core", "search", "graphql", "code_search"):
            self.assertEqual(classify(403, [("X-RateLimit-Resource", resource)])['resource'], resource)
        for headers in (
                [("X-RateLimit-Resource", "private-token")],
                [("X-RateLimit-Resource", "CORE")],
                [("X-RateLimit-Resource", "core"), ("x-ratelimit-resource", "core")],
                [("X-RateLimit-Resource", "private-token"), ("x-ratelimit-resource", "core")]):
            result = classify(403, [("X-RateLimit-Remaining", "0"), *headers])
            self.assertEqual(result, {"classification": "PRIMARY_LIMIT_REPORTED",
                                      "retry_authorized": False, "remaining": 0})
            self.assertEqual(classify(429, [("Retry-After", "30"), *headers]),
                             {"classification": "RATE_LIMIT_REPORTED", "retry_authorized": False,
                              "retry_after": 30})

    def test_mismatched_http_does_not_emit_diagnostics(self):
        run = self.result("gh: private (HTTP 429)")
        run.stdout = b"HTTP/2 403\r\nX-RateLimit-Remaining: 0\r\n\r\nprivate"
        output = io.StringIO()
        with mock.patch.object(c.subprocess, "run", return_value=run), contextlib.redirect_stderr(output):
            with self.assertRaises(c.CatalogError):
                c.gh_transport(pathlib.Path(sys.executable).absolute())("")
        self.assertEqual(output.getvalue(), "")

    def test_transport_timeout_and_launch_failure(self):
        for exc, suffix in ((subprocess.TimeoutExpired(["private-path"], 20), "TIMEOUT"),
                            (OSError("private-path"), "PROCESS_UNAVAILABLE")):
            with mock.patch.object(c.subprocess, "run", side_effect=exc):
                with self.assertRaisesRegex(c.CatalogError, "^CATALOG_API_FAILED_" + suffix + "$"):
                    c.gh_transport(pathlib.Path(sys.executable).absolute())("")

    def test_transport_timeout_diagnostic_is_redacted(self):
        output = io.StringIO()
        failure = subprocess.TimeoutExpired(["private-path"], 20)
        with mock.patch.object(c.subprocess, "run", side_effect=failure), contextlib.redirect_stderr(output):
            with self.assertRaisesRegex(c.CatalogError, "^CATALOG_API_FAILED_TIMEOUT$"):
                c.gh_transport(pathlib.Path(sys.executable).absolute())("git/ref/heads/main")
        line = output.getvalue().strip()
        self.assertNotIn("private-path", line)
        self.assertTrue(line.startswith("GH_TRANSPORT_DIAGNOSTIC: "))
        data = json.loads(line.split(": ", 1)[1])
        self.assertEqual(data, {"status": "PROCESS_TIMEOUT", "endpoint": "REF",
                                "retry_authorized": False})

    def test_native_command_timeout_is_distinct(self):
        with tempfile.TemporaryDirectory() as folder:
            runner = mock.Mock(side_effect=subprocess.TimeoutExpired(["private-path"], 60))
            with self.assertRaisesRegex(InstallCheckError, "^INSTALL_PROCESS_UNAVAILABLE_TIMEOUT$"):
                run_command(runner, ["private-path"], cwd=pathlib.Path(folder), env={})

    def quota(self, payload, status=0, stderr="private-fixture"):
        with tempfile.TemporaryDirectory() as folder:
            runner = mock.Mock(return_value=subprocess.CompletedProcess(
                [], status, stdout=json.dumps(payload), stderr=stderr))
            output = io.StringIO()
            error = None
            with contextlib.redirect_stdout(output):
                try:
                    result = observe_core_quota(pathlib.Path("fixture-gh"), pathlib.Path(folder),
                                                {"GH_TOKEN": "fixture-value"}, "REMOTE_INSTALL",
                                                runner=runner)
                except InstallCheckError as exc:
                    error = str(exc)
                    result = None
            runner.assert_called_once()
            self.assertEqual(runner.call_args.args[0][1:],
                             ["api", "--hostname", "github.com", "--method", "GET", "rate_limit"])
            self.assertEqual(runner.call_args.kwargs["timeout"], 10)
            self.assertNotIn("private-fixture", output.getvalue())
            self.assertNotIn("fixture-value", output.getvalue())
            report = json.loads(output.getvalue().removeprefix("GH_CORE_QUOTA: "))
            return result, error, report

    def test_ci_quota_reports_only_fixed_core_counters(self):
        payload = {"resources": {"core": {"limit": 1000, "remaining": 300, "used": 700,
                    "reset": 1000000000, "opaque": "private-fixture"}, "opaque": "private-fixture"}}
        result, error, report = self.quota(payload)
        self.assertIsNone(error)
        self.assertEqual(result, report)
        self.assertEqual(report, {"phase": "REMOTE_INSTALL", "status": "OBSERVED", "limit": 1000,
                                  "remaining": 300, "used": 700, "reset": 1000000000})

    def test_ci_quota_zero_blocks_without_retry(self):
        _, error, report = self.quota({"resources": {"core": {"limit": 1000, "remaining": 0,
                                         "used": 1000, "reset": 1000000000}}})
        self.assertEqual(error, "GH_QUOTA_EXHAUSTED")
        self.assertEqual(report["status"], "EXHAUSTED")

    def test_ci_quota_rate_or_access_refusal_blocks(self):
        for status in (403, 429):
            _, error, report = self.quota({}, 1, f"gh: private-fixture (HTTP {status})")
            self.assertEqual(error, "GH_QUOTA_PROBE_RATE_OR_ACCESS_BLOCKED")
            self.assertEqual(report["status"], "UNAVAILABLE")

    def test_ci_quota_unknown_is_not_pass_or_exhaustion(self):
        for payload in ({}, {"resources": {"core": {"limit": 1000, "remaining": False,
                         "used": 1000, "reset": 1}}}, {"resources": {"core": {"limit": 1,
                         "remaining": 2, "used": 0, "reset": 1}}}):
            _, error, report = self.quota(payload)
            self.assertIsNone(error)
            self.assertEqual(report["status"], "UNAVAILABLE")
        _, error, report = self.quota({}, 1, "private-fixture")
        self.assertIsNone(error)
        self.assertEqual(report["status"], "UNAVAILABLE")

    def test_invalid_base_cannot_echo_arbitrary_text(self):
        with self.assertRaisesRegex(c.CatalogError, "^CATALOG_DIAGNOSTIC_CODE$"):
            c.gh_failure_code("private/path", self.result(b""))


if __name__ == "__main__":
    unittest.main()
