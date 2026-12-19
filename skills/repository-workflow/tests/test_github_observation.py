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
