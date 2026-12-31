"""Test PR status collection with a deterministic read-only transport."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from github_commit_status_observation import collect_statuses


def fixture(merge=False):
    head, base, merged = "a" * 40, "b" * 40, "c" * 40
    target = merged if merge else head
    request = {"scope": {"repository": "owner/repo", "repository_id": 123, "pr_number": 5,
                         "pr_head": head, "base_sha": base, "target_sha": target},
               "expected": ["external"]}
    pr = {"number": 5, "state": "open", "merged": False, "mergeable": True,
          "merge_commit_sha": merged, "head": {"sha": head},
          "base": {"sha": base, "repo": {"id": 123}}}
    return request, pr


class Fake:
    def __init__(self, request, pr):
        self.pr, self.paths, self.after = pr, [], None
        self.raw = {"sha": request["scope"]["target_sha"], "repository": {"id": 123},
                    "total_count": 1, "statuses": [{"id": 1, "context": "external", "state": "pending"}]}

    def __call__(self, path):
        self.paths.append(path)
        if path == "/repos/owner/repo":
            return {"id": 123, "full_name": "owner/repo"}
        if path == "/repos/owner/repo/pulls/5":
            if self.after is not None and self.paths.count(path) > 1:
                return self.after
            return self.pr
        if "/status?" in path:
            return {**self.raw, "statuses": self.raw["statuses"] if path.endswith("page=1") else []}
        raise AssertionError(path)


class GithubStatusTests(unittest.TestCase):
    def test_head_and_merge(self):
        for merge in (False, True):
            request, pr = fixture(merge)
            get = Fake(request, pr)
            result = collect_statuses(get, request)
            self.assertEqual(result["target_kind"], "TEST_MERGE" if merge else "HEAD")
            self.assertEqual(result["classification"]["decision"], "WAIT_STATUS")
            self.assertFalse(result["execution_authorized"])
            self.assertEqual(len(get.paths), 6)

    def test_drift_and_count(self):
        request, pr = fixture()
        get = Fake(request, pr)
        get.after = deepcopy(pr)
        get.after["base"]["sha"] = "d" * 40
        with self.assertRaises(ValueError):
            collect_statuses(get, request)
        for field, value in (("sha", "d" * 40), ("repository", {"id": 456}), ("total_count", 2)):
            get = Fake(request, pr)
            get.raw[field] = value
            with self.assertRaises(ValueError):
                collect_statuses(get, request)

    def test_invalid_request_before_transport(self):
        request, pr = fixture()
        request["expected"] = []
        get = Fake(request, pr)
        with self.assertRaises(ValueError):
            collect_statuses(get, request)
        self.assertEqual(get.paths, [])

    def test_duplicate_context_rejected(self):
        request, pr = fixture()
        get = Fake(request, pr)
        get.raw["statuses"].append({"id": 2, "context": "external", "state": "success"})
        get.raw["total_count"] = 2
        with self.assertRaises(ValueError):
            collect_statuses(get, request)


if __name__ == "__main__":
    unittest.main()
