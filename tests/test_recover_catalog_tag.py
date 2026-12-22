from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import recover_catalog_tag as m


def evidence():
    run = {"id": m.RUN, "head_sha": m.SOURCE, "head_branch": "main", "event": "push",
           "status": "completed", "conclusion": "failure",
           "repository": {"full_name": m.REPO}, "head_repository": {"full_name": m.REPO},
           "path": ".github/workflows/validate.yml"}
    jobs = [{"name": name, "status": "completed", "conclusion": "success"}
            for name in sorted(m.SUCCESS_JOBS)]
    jobs.append({"name": m.TAG_JOB, "status": "completed", "conclusion": "failure",
                 "steps": [{"name": m.TAG_STEP, "conclusion": "failure"}]})
    return run, {"total_count": len(jobs), "jobs": jobs}


class RecoveryTests(unittest.TestCase):
    def test_exact_evidence(self):
        m.verify_evidence(*evidence())

    def test_reject_other_source_and_repository(self):
        for key, value in (("head_sha", "a" * 40), ("head_branch", "feature"),
                           ("repository", {"full_name": "other/repo"}),
                           ("conclusion", "cancelled"), ("path", "other.yml")):
            run, jobs = evidence()
            run[key] = value
            with self.assertRaises(m.TagError):
                m.verify_evidence(run, jobs)

    def test_reject_missing_duplicate_or_failed_validation(self):
        for change in ("missing", "duplicate", "failed", "wrong_step"):
            run, jobs = evidence()
            if change == "missing":
                jobs["jobs"].pop()
            elif change == "duplicate":
                jobs["jobs"][0] = jobs["jobs"][1]
            elif change == "failed":
                jobs["jobs"][0]["conclusion"] = "failure"
            else:
                jobs["jobs"][-1]["steps"][0]["name"] = "other"
            with self.assertRaises(m.TagError):
                m.verify_evidence(run, jobs)

    def test_plan_never_writes(self):
        head = "b" * 40
        calls = []
        def git(root, *args):
            calls.append(args)
            if args == ("rev-parse", "HEAD"):
                return head
            if args[:2] == ("status", "--porcelain=v1"):
                return ""
            if args == ("rev-parse", "--is-shallow-repository"):
                return "false"
            if args == ("remote", "get-url", "origin"):
                return "https://github.com/TalonSQU/TESSERA.git"
            if args[:2] == ("rev-list", "--first-parent"):
                return head + "\n" + m.SOURCE
            if args == ("show", m.SOURCE + ":VERSION"):
                return m.VERSION
            self.fail("unexpected git operation")
        run, jobs = evidence()
        def api(path):
            return jobs if "/jobs?" in path else run
        with patch.object(m, "git", side_effect=git), \
             patch.object(m, "require_single_remote"), \
             patch.object(m, "remote_refs", return_value={"refs/heads/main": head}), \
             patch.object(m, "local_object", return_value=None):
            self.assertEqual(m.recover(Path("."), head, get_api=api), "READY_FOR_REVIEW")
        self.assertFalse(any(args[0] in {"push", "tag", "-c"} for args in calls))

    def test_remote_main_changed_blocks_before_api(self):
        head = "b" * 40
        def git(root, *args):
            return {("rev-parse", "HEAD"): head,
                    ("status", "--porcelain=v1", "--untracked-files=all"): "",
                    ("rev-parse", "--is-shallow-repository"): "false",
                    ("remote", "get-url", "origin"): "https://github.com/TalonSQU/TESSERA"}[args]
        with patch.object(m, "git", side_effect=git), \
             patch.object(m, "require_single_remote"), \
             patch.object(m, "remote_refs", return_value={"refs/heads/main": "c" * 40}):
            with self.assertRaisesRegex(m.TagError, "MAIN_CHANGED"):
                m.recover(Path("."), head, publish=True, get_api=lambda _: self.fail("unexpected API"))


if __name__ == "__main__":
    unittest.main()
