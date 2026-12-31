import sys
import unittest
from pathlib import Path
from datetime import datetime, timezone

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from github_observation import collect
from plan_tasks import PlanError


class ObservationTests(unittest.TestCase):
    def run_capture(self, overrides=None):
        root = "/repos/owner/repo"
        responses = {
            root: {"id": 42, "full_name": "owner/repo", "open_issues_count": 0},
            root + "/branches/main": {"commit": {"sha": "a" * 40}},
            root + "/issues?state=open&per_page=100&page=1": [],
            root + "/pulls?state=open&per_page=100&page=1": [],
        }
        responses.update(overrides or {})
        return collect(responses.__getitem__, "owner/repo", 42, "main",
                       lambda: datetime(2026, 12, 19, tzinfo=timezone.utc))

    def test_empty(self):
        self.assertEqual(self.run_capture()["open_count"], 0)

    def test_wrong_repository(self):
        with self.assertRaises(PlanError):
            self.run_capture({"/repos/owner/repo": {
                "id": 43, "full_name": "owner/repo", "open_issues_count": 0}})

    def test_invalid_page(self):
        with self.assertRaises(PlanError):
            self.run_capture({"/repos/owner/repo/issues?state=open&per_page=100&page=1": {}})

    def test_transport_failure(self):
        with self.assertRaises(KeyError):
            self.run_capture({"/repos/owner/repo/issues?state=open&per_page=100&page=1": [
                {"repository_url": "https://api.github.com/repos/owner/repo"}]})

    def test_case_insensitive_repository(self):
        row = {"repository_url": "https://api.github.com/repos/Owner/Repo",
               "number": 1, "id": 2, "state": "open",
               "updated_at": "2026-12-18T00:00:00Z"}
        result = self.run_capture({
            "/repos/owner/repo": {"id": 42, "full_name": "Owner/Repo", "open_issues_count": 1},
            "/repos/owner/repo/issues?state=open&per_page=100&page=1": [row],
            "/repos/owner/repo/issues?state=open&per_page=100&page=2": []})
        self.assertEqual(result["open_count"], 1)

    def test_count_mismatch(self):
        with self.assertRaises(PlanError):
            self.run_capture({"/repos/owner/repo": {
                "id": 42, "full_name": "owner/repo", "open_issues_count": 1}})

    def test_duplicate_issue(self):
        row = {"repository_url": "https://api.github.com/repos/owner/repo",
               "number": 1, "id": 2, "state": "open",
               "updated_at": "2026-12-18T00:00:00Z"}
        with self.assertRaises(PlanError):
            self.run_capture({
                "/repos/owner/repo": {"id": 42, "full_name": "owner/repo", "open_issues_count": 2},
                "/repos/owner/repo/issues?state=open&per_page=100&page=1": [row, row],
                "/repos/owner/repo/issues?state=open&per_page=100&page=2": []})

    def test_head_drift(self):
        root = "/repos/owner/repo"
        heads = iter(["a" * 40, "b" * 40])
        def get(path):
            if path == root:
                return {"id": 42, "full_name": "owner/repo", "open_issues_count": 0}
            if path == root + "/branches/main":
                return {"commit": {"sha": next(heads)}}
            return []
        with self.assertRaises(PlanError):
            collect(get, "owner/repo", 42, "main")


    def test_cli_missing(self):
        from unittest.mock import patch
        from github_observation import collect_cli
        with patch("shutil.which", return_value=None):
            with self.assertRaisesRegex(PlanError, "COLLECT_GH_MISSING"):
                collect_cli("owner/repo", 42, "main")

    def test_cli_failure(self):
        from unittest.mock import patch
        from github_observation import collect_cli
        with patch("shutil.which", return_value="/trusted/gh"), patch(
                "github_observation._run_gh_bounded",
                side_effect=PlanError("COLLECT_GH_FAILED")) as run:
            with self.assertRaisesRegex(PlanError, "COLLECT_GH_FAILED"):
                collect_cli("owner/repo", 42, "main")
            self.assertEqual(run.call_args.args[0],
                             ["/trusted/gh", "api", "--hostname", "github.com",
                              "--method", "GET", "/repos/owner/repo"])

    def test_cli_timeout(self):
        from unittest.mock import patch
        from github_observation import collect_cli
        with patch("shutil.which", return_value="/trusted/gh"), patch(
                "github_observation._run_gh_bounded",
                side_effect=PlanError("COLLECT_GH_TIMEOUT")) as run:
            with self.assertRaisesRegex(PlanError, "COLLECT_GH_TIMEOUT"):
                collect_cli("owner/repo", 42, "main", timeout=5)
            self.assertEqual(run.call_args.args[2], 5)

    def test_cli_invalid_timeout(self):
        from github_observation import collect_cli
        for timeout in (0, 121, True, None):
            with self.assertRaisesRegex(PlanError, "COLLECT_TIMEOUT_CONFIG"):
                collect_cli("owner/repo", 42, "main", timeout=timeout)

    def test_cli_success(self):
        import json
        from unittest.mock import patch
        from github_observation import collect_cli
        responses = [
            {"id": 42, "full_name": "owner/repo", "open_issues_count": 0},
            {"commit": {"sha": "a" * 40}}, [], [],
            {"commit": {"sha": "a" * 40}},
            {"id": 42, "full_name": "owner/repo", "open_issues_count": 0},
        ]
        with patch("shutil.which", return_value="/trusted/gh"), patch(
                "github_observation._run_gh_bounded",
                side_effect=[json.dumps(row).encode() for row in responses]) as run:
            result = collect_cli("owner/repo", 42, "main",
                                 lambda: datetime(2026, 12, 19, tzinfo=timezone.utc))
            self.assertEqual(result["open_count"], 0)
            self.assertEqual(run.call_count, 6)

    def test_cli_invalid_json(self):
        from unittest.mock import patch
        from github_observation import collect_cli
        for raw in (b"{", b'{"id":42,"id":43}'):
            with patch("shutil.which", return_value="/trusted/gh"), patch(
                    "github_observation._run_gh_bounded", return_value=raw):
                with self.assertRaises(PlanError):
                    collect_cli("owner/repo", 42, "main")

    def test_bounded_subprocess(self):
        import sys
        from github_observation import _run_gh_bounded
        command = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'x'*1024)"]
        self.assertEqual(_run_gh_bounded(command, None, 5, 1024), b"x" * 1024)

    def test_bounded_overflow(self):
        import sys
        from github_observation import _run_gh_bounded
        command = [sys.executable, "-c",
                   "import sys; sys.stdout.buffer.write(b'x'*(1024*1024))"]
        with self.assertRaisesRegex(PlanError, "COLLECT_RESPONSE_SIZE"):
            _run_gh_bounded(command, None, 5, 1024)

    def test_bounded_timeout(self):
        import sys
        from github_observation import _run_gh_bounded
        with self.assertRaisesRegex(PlanError, "COLLECT_GH_TIMEOUT"):
            _run_gh_bounded([sys.executable, "-c", "import time; time.sleep(20)"],
                            None, 1, 1024)

    def test_bounded_nonzero(self):
        import sys
        from github_observation import _run_gh_bounded
        with self.assertRaisesRegex(PlanError, "COLLECT_GH_FAILED"):
            _run_gh_bounded([sys.executable, "-c", "raise SystemExit(4)"],
                            None, 5, 1024)

    def test_bounded_spawn_failure(self):
        from unittest.mock import patch
        from github_observation import _run_gh_bounded
        with patch("subprocess.Popen", side_effect=OSError("bad")):
            with self.assertRaisesRegex(PlanError, "COLLECT_GH_RESPONSE"):
                _run_gh_bounded(["missing"], None, 5, 1024)

    def test_cli_duplicate_json_keys(self):
        from unittest.mock import patch
        from github_observation import collect_cli
        with patch("shutil.which", return_value="/trusted/gh"), patch(
                "github_observation._run_gh_bounded",
                return_value=b'{"id":42,"id":43}'):
            with self.assertRaisesRegex(PlanError, "PLAN_DUPLICATE_KEY"):
                collect_cli("owner/repo", 42, "main")

    def test_collection_deadline_stops_before_get(self):
        from unittest.mock import patch
        from github_observation import collect_cli
        with patch("shutil.which", return_value="/trusted/gh"), patch(
                "time.monotonic", side_effect=[0, 121]), patch(
                "github_observation._run_gh_bounded") as run:
            with self.assertRaisesRegex(PlanError, "COLLECT_GH_TIMEOUT"):
                collect_cli("owner/repo", 42, "main", total_timeout=120)
            run.assert_not_called()

    def test_collection_deadline_config(self):
        from github_observation import collect_cli
        for timeout in (0, 601, True, None):
            with self.subTest(timeout=timeout), self.assertRaisesRegex(PlanError, "COLLECT_TIMEOUT_CONFIG"):
                collect_cli("owner/repo", 42, "main", total_timeout=timeout)

    def test_observation_cli(self):
        import io
        import json
        from contextlib import redirect_stdout, redirect_stderr
        from unittest.mock import Mock
        from github_observation import main
        args = ["--repository", "owner/repo", "--repository-id", "42", "--branch", "main"]
        collector = Mock(return_value={"repository": "owner/repo"})
        output, error = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            self.assertEqual(main(args, collector), 0)
        self.assertEqual(json.loads(output.getvalue()), {"repository": "owner/repo"})
        self.assertEqual(error.getvalue(), "")
        collector.assert_called_once_with("owner/repo", 42, "main", timeout=30, total_timeout=120)
        collector = Mock(side_effect=PlanError("private token"))
        output, error = io.StringIO(), io.StringIO()
        with redirect_stdout(output), redirect_stderr(error):
            self.assertEqual(main(args, collector), 2)
        self.assertEqual(output.getvalue(), "")
        self.assertNotIn("private token", error.getvalue())
        self.assertEqual(json.loads(error.getvalue())["status"], "BLOCKED")

class TransportDiagnosticTests(unittest.TestCase):
    def test_http_diagnostics_do_not_expose_stderr(self):
        from github_observation import _run_gh_bounded
        for message, code in [("secret (HTTP 403) rate limit", "COLLECT_GH_RATE_LIMIT"),
                              ("secret (HTTP 503)", "COLLECT_GH_HTTP_503"),
                              ("secret other failure", "COLLECT_GH_FAILED")]:
            with self.subTest(code=code):
                command = [sys.executable, "-c", "import sys; sys.stderr.write(" + repr(message) + "); sys.exit(1)"]
                with self.assertRaises(PlanError) as caught:
                    _run_gh_bounded(command, None, 5, 1024)
                self.assertEqual(str(caught.exception), code)
