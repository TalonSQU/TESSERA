"""Exercise read-only PR check collection with a deterministic fake transport."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from github_check_observation import collect_checks


def fixture(merge=False):
    head, base, merged = "a" * 40, "b" * 40, "c" * 40
    target = merged if merge else head
    request = {"scope": {"repository": "owner/repo", "repository_id": 123, "pr_number": 5,
                         "pr_head": head, "base_sha": base, "target_sha": target},
               "expected": [{"name": "validate", "app_id": 7}]}
    pr = {"number": 5, "state": "open", "merged": False, "mergeable": True,
          "merge_commit_sha": merged, "head": {"sha": head},
          "base": {"sha": base, "repo": {"id": 123}}}
    run = {"id": 1, "name": "validate", "app": {"id": 7}, "head_sha": target,
           "status": "in_progress", "conclusion": None}
    return request, pr, run


class Fake:
    def __init__(self, pr, run):
        self.pr, self.run = pr, run
        self.paths = []
        self.after = None
        self.count = 1

    def __call__(self, path):
        self.paths.append(path)
        if path == "/repos/owner/repo":
            return {"id": 123, "full_name": "owner/repo"}
        if path == "/repos/owner/repo/pulls/5":
            if self.after is not None and sum("/pulls/5" in p for p in self.paths) > 1:
                return self.after
            return self.pr
        if "/check-runs?" in path:
            return {"total_count": self.count,
                    "check_runs": [self.run] if path.endswith("page=1") else []}
        raise AssertionError(path)


class GithubCheckTests(unittest.TestCase):
    def test_head_and_test_merge(self):
        for merge in (False, True):
            req, pr, run = fixture(merge)
            get = Fake(pr, run)
            result = collect_checks(get, req)
            self.assertEqual(result["target_kind"], "TEST_MERGE" if merge else "HEAD")
            self.assertEqual(result["classification"]["decision"], "WAIT_CI")
            self.assertFalse(result["execution_authorized"])
            self.assertEqual(len(get.paths), 6)

    def test_pr_drift_after_read(self):
        req, pr, run = fixture()
        get = Fake(pr, run)
        get.after = deepcopy(pr)
        get.after["base"]["sha"] = "d" * 40
        with self.assertRaises(ValueError):
            collect_checks(get, req)

    def test_wrong_target_or_repository(self):
        req, pr, run = fixture(True)
        pr["mergeable"] = None
        with self.assertRaises(ValueError):
            collect_checks(Fake(pr, run), req)
        req, pr, run = fixture()
        pr["base"]["repo"]["id"] = 456
        with self.assertRaises(ValueError):
            collect_checks(Fake(pr, run), req)

    def test_count_and_sha_drift(self):
        req, pr, run = fixture()
        get = Fake(pr, run)
        get.count = 2
        with self.assertRaises(ValueError):
            collect_checks(get, req)
        get.count = 1
        run["head_sha"] = "d" * 40
        with self.assertRaises(ValueError):
            collect_checks(get, req)

    def test_invalid_input_never_calls_transport(self):
        req, pr, run = fixture()
        req["scope"]["repository"] = "../repo"
        get = Fake(pr, run)
        with self.assertRaises(ValueError):
            collect_checks(get, req)
        self.assertEqual(get.paths, [])
        req, pr, run = fixture()
        req["expected"] = []
        get = Fake(pr, run)
        with self.assertRaises(ValueError):
            collect_checks(get, req)
        self.assertEqual(get.paths, [])


if __name__ == "__main__":
    unittest.main()
