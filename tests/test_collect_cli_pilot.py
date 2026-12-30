"""Offline tests for pilot wiring; these do not prove live CLI acceptance."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import check_collect_cli_pilot as pilot
from github_observation import collect
from plan_tasks import PlanError


def fixture():
    root = "/repos/" + pilot.REPOSITORY
    common = {"state": "open", "updated_at": "2026-01-01T00:00:00Z"}
    issue = {**common, "number": 1, "id": 101,
             "repository_url": "https://api.github.com" + root}
    pr_issue = {**common, "number": 2, "id": 102, "pull_request": {},
                "repository_url": "https://api.github.com" + root}
    pr = {**common, "number": 2, "id": 202, "head": {"sha": "b" * 40},
          "base": {"sha": "a" * 40, "repo": {"id": pilot.REPOSITORY_ID}}}
    data = {
        root: {"id": pilot.REPOSITORY_ID, "full_name": pilot.REPOSITORY, "open_issues_count": 2},
        root + "/branches/main": {"commit": {"sha": "a" * 40}},
        root + "/issues?state=open&per_page=100&page=1": [issue, pr_issue],
        root + "/issues?state=open&per_page=100&page=2": [],
        root + "/pulls?state=open&per_page=100&page=1": [pr],
        root + "/pulls?state=open&per_page=100&page=2": [],
    }
    return collect(data.__getitem__, pilot.REPOSITORY, pilot.REPOSITORY_ID, "main",
                   lambda: datetime(2026, 1, 2, tzinfo=timezone.utc))


class PilotTests(unittest.TestCase):
    def test_real_builder_with_synthetic_policy(self):
        calls = []
        def read(*args):
            calls.append(args)
            return fixture()
        result = pilot.pilot(read)
        self.assertEqual(len(calls), 2)
        self.assertEqual((result["issue_count"], result["pr_count"]), (1, 1))
        self.assertEqual(result["policy"], "SYNTHETIC")
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(result["codex_activation"], "NOT_VERIFIED")
        self.assertNotIn("snapshot", result)
        self.assertEqual(len(result["snapshot_sha256"]), 64)

    def test_drift_blocks(self):
        first = fixture()
        second = deepcopy(first)
        second["issues"][0]["rows"][0]["updated_at"] = "2026-01-01T01:00:00Z"
        rows = iter([first, second])
        with self.assertRaisesRegex(PlanError, "SNAPSHOT_OBSERVATION_DRIFT"):
            pilot.pilot(lambda *args: next(rows))

    def test_multiple_open_prs_remain_advisory(self):
        data = fixture()
        issue_template = data["issues"][0]["rows"][1]
        pr_template = data["pulls"][0]["rows"][0]
        for number in range(3, 8):
            data["issues"][0]["rows"].append({**issue_template, "number": number, "id": 100 + number})
            data["pulls"][0]["rows"].append({**pr_template, "number": number, "id": 200 + number})
        data["open_count"] = 7
        result = pilot.pilot(lambda *args: deepcopy(data))
        self.assertEqual((result["issue_count"], result["pr_count"]), (1, 6))
        self.assertFalse(result["execution_authorized"])

    def test_public_cli_wiring(self):
        import json
        import subprocess
        from unittest.mock import patch
        response = subprocess.CompletedProcess([], 0, json.dumps(fixture()).encode(), b"")
        with patch("check_collect_cli_pilot.subprocess.run", return_value=response) as run:
            result = pilot.read_cli_observation(pilot.REPOSITORY, pilot.REPOSITORY_ID, "main")
        self.assertEqual(result["repository_id"], pilot.REPOSITORY_ID)
        command = run.call_args.args[0]
        self.assertEqual(command[0:2], [sys.executable, "-B"])
        self.assertTrue(command[2].endswith("github_observation.py"))
        self.assertIn(str(pilot.REPOSITORY_ID), command)
        self.assertEqual(run.call_args.kwargs["timeout"], 150)

    def test_public_cli_rejects_invalid_output(self):
        import subprocess
        from unittest.mock import patch
        for raw in (b"{", b'{"a":1,"a":2}', b'{}'):
            response = subprocess.CompletedProcess([], 0, raw, b"")
            with patch("check_collect_cli_pilot.subprocess.run", return_value=response):
                with self.assertRaises((PlanError, ValueError)):
                    pilot.read_cli_observation(pilot.REPOSITORY, pilot.REPOSITORY_ID, "main")

    def test_public_cli_failure_is_bounded_and_redacted(self):
        import subprocess
        from unittest.mock import patch
        for stderr, reason in ((b'{"reason":"SNAPSHOT_HEAD_DRIFT"}', "CLI_SNAPSHOT_HEAD_DRIFT"),
                               (b"private token", "COLLECT_CLI_FAILED")):
            response = subprocess.CompletedProcess([], 2, b"", stderr)
            with patch("check_collect_cli_pilot.subprocess.run", return_value=response):
                with self.assertRaisesRegex(PlanError, reason):
                    pilot.read_cli_observation(pilot.REPOSITORY, pilot.REPOSITORY_ID, "main")

    def test_collector_failure_propagates(self):
        def fail(*args):
            raise PlanError("COLLECT_GH_FAILED")
        with self.assertRaisesRegex(PlanError, "COLLECT_GH_FAILED"):
            pilot.pilot(fail)


if __name__ == "__main__":
    unittest.main()
