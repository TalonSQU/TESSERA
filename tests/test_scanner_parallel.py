import copy
import unittest
from core import release_ci as ci
from test_current_ci import expected, observation, job_payload
from tools import check_workflow_security as guard
from pathlib import Path


class ScannerParallelTests(unittest.TestCase):
    def test_profile_matches_workflow_display_names(self):
        import re
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/validate.yml").read_text(encoding="utf-8")
        jobs = workflow.split("\njobs:\n", 1)[1]
        blocks = re.split(r"(?m)^  ([a-z][a-z0-9_]*):\n", jobs)
        names = set()
        for key, block in zip(blocks[1::2], blocks[2::2], strict=True):
            display = re.search(r"(?m)^    name: (.+)$", block)
            names.add(display.group(1) if display else key)
        self.assertEqual(set(ci.JOB_PROFILES["nvidia_sharded"]), names)

    def test_version_boundary(self):
        self.assertEqual(ci.catalog_job_profile("0.2.31"), "sharded_snapshot")
        self.assertEqual(ci.catalog_job_profile("0.2.32"), "nvidia_parallel")
        self.assertEqual(ci.catalog_job_profile("0.2.38"), "windows_parallel")
        self.assertEqual(ci.catalog_job_profile("0.3.0"), "nvidia_sharded")
        self.assertEqual(len(ci.JOB_PROFILES["scanner_parallel"]), 10)
        self.assertEqual(len(ci.JOB_PROFILES["nvidia_parallel"]), 11)
        self.assertEqual(len(ci.JOB_PROFILES["four_shard_parallel"]), 13)

    def test_four_shard_profile_requires_each_additional_job(self):
        e = expected(event="push")
        run = observation(e)
        names = ci.JOB_PROFILES["four_shard_parallel"]
        jobs = job_payload(e, names, range(1, len(names) + 1))
        def review(profile):
            return ci.review_current_ci(e, run, jobs, run, job_profile=profile)["status"]
        self.assertEqual(review("four_shard_parallel"), "CI_EVIDENCE_MATCH")
        self.assertEqual(review("nvidia_parallel"), "BLOCKED")
        for name in ("history_shard_2", "history_shard_3"):
            row = next(j for j in jobs["jobs"] if j["name"] == name)
            row["conclusion"] = "skipped"
            self.assertEqual(review("four_shard_parallel"), "BLOCKED")
            row["conclusion"] = "success"
            jobs["jobs"].remove(row)
            jobs["total_count"] -= 1
            self.assertEqual(review("four_shard_parallel"), "BLOCKED")
            jobs["jobs"].append(row)
            jobs["total_count"] += 1

    def test_new_profile_requires_scanner_and_exact_identity(self):
        for event in ("push", "pull_request"):
            e = expected(event=event)
            run = observation(e)
            names = ci.JOB_PROFILES["scanner_parallel"]
            jobs = job_payload(e, names, range(1, len(names) + 1))
            def review():
                return ci.review_current_ci(e, run, jobs, copy.deepcopy(run), job_profile="scanner_parallel")
            self.assertEqual(review()["status"], "CI_EVIDENCE_MATCH")
            scanner = next(x for x in jobs["jobs"] if x["name"] == "skillspector_checks")
            scanner["conclusion"] = "skipped"
            self.assertEqual(review()["status"], "BLOCKED")
            scanner["conclusion"] = "success"
            scanner["run_attempt"] = 2
            self.assertEqual(review()["status"], "BLOCKED")
            jobs["jobs"].remove(scanner)
            jobs["total_count"] -= 1
            self.assertEqual(review()["status"], "BLOCKED")

    def test_old_profile_rejects_new_job(self):
        e = expected(event="push")
        run = observation(e)
        names = ci.JOB_PROFILES["scanner_parallel"]
        jobs = job_payload(e, names, range(1, len(names) + 1))
        self.assertEqual(ci.review_current_ci(e, run, jobs, run)["status"], "BLOCKED")

    def test_nvidia_profile_requires_nvidia_and_historical_scanner_rejects_it(self):
        e = expected(event="push")
        run = observation(e)
        names = ci.JOB_PROFILES["nvidia_parallel"]
        jobs = job_payload(e, names, range(1, len(names) + 1))
        def review(profile):
            return ci.review_current_ci(e, run, jobs, run, job_profile=profile)["status"]
        self.assertEqual(review("nvidia_parallel"), "CI_EVIDENCE_MATCH")
        self.assertEqual(review("scanner_parallel"), "BLOCKED")
        jobs["jobs"] = [j for j in jobs["jobs"] if j["name"] != "integrated_nvidia_checks"]
        jobs["total_count"] -= 1
        self.assertEqual(review("nvidia_parallel"), "BLOCKED")
        self.assertEqual(review("scanner_parallel"), "CI_EVIDENCE_MATCH")

    def test_new_profile_transport_and_controller(self):
        from unittest.mock import Mock, patch
        from tools import release_automation as release
        e = expected(event="push")
        run = observation(e)
        names = ci.JOB_PROFILES["nvidia_parallel"]
        jobs = job_payload(e, names, range(1, len(names) + 1))
        transport = Mock(side_effect=[run, jobs, copy.deepcopy(run)])
        report = ci.verify_github_ci(e["repository"], e["run_id"], e["commit_sha"],
                                     request_json=transport, job_profile="nvidia_parallel")
        self.assertEqual(report["ci_status"], "PASS")
        self.assertEqual(transport.call_count, 3)
        with patch.object(release, "git_text", return_value="0.2.32"), \
             patch.object(release, "repo_api", side_effect=[run, jobs, copy.deepcopy(run)]) as api:
            self.assertEqual(release.successful_ci(e["run_id"], e["commit_sha"]), run)
            self.assertEqual(api.call_count, 3)
        jobs["jobs"] = [j for j in jobs["jobs"] if j["name"] != "integrated_nvidia_checks"]
        jobs["total_count"] -= 1
        with patch.object(release, "git_text", return_value="0.2.32"), \
             patch.object(release, "repo_api", side_effect=[run, jobs, copy.deepcopy(run)]):
            with self.assertRaisesRegex(release.Blocked, "CI_REQUIRED_JOBS"):
                release.successful_ci(e["run_id"], e["commit_sha"])

    def test_new_profile_rejects_other_repository(self):
        from unittest.mock import Mock
        transport = Mock()
        with self.assertRaises(ci.CIEvidenceError):
            ci.verify_github_ci("other/repo", 1, "a" * 40, request_json=transport,
                                job_profile="scanner_parallel")
        transport.assert_not_called()

    def test_stream_requires_explicit_version_for_new_profile(self):
        import json
        import subprocess
        import sys
        e = expected(event="push")
        run = observation(e)
        names = ci.JOB_PROFILES["nvidia_parallel"]
        jobs = job_payload(e, names, range(1, len(names) + 1))
        raw = json.dumps(dict(expect=e, before=run, jobs=jobs, after=run)).encode()
        command = [sys.executable, "-B", str(Path(ci.__file__)), "review-current"]
        self.assertEqual(subprocess.run(command, input=raw, capture_output=True).returncode, 2)
        result = subprocess.run(command + ["--catalog-version", "0.2.32"],
                                input=raw, capture_output=True)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["policy"], "NVIDIA_PARALLEL_EXPLICIT")
        self.assertEqual(subprocess.run(command + ["--catalog-version", "0.1.1"],
                                        input=raw, capture_output=True).returncode, 2)

    def test_workflow_requires_scanner(self):
        workflow = (Path(__file__).resolve().parents[1] / ".github/workflows/validate.yml").read_text(encoding="utf-8")
        self.assertEqual(guard.validate_workflow(workflow), [])
        for old, new in (("skillspector_checks.result", "catalog_checks.result"),
                         ("  skillspector_checks:\n", "  skillspector_checks:\n    if: false\n"),
                         ("python tools/check_skillspector_review.py", "echo omitted"),
                         ("python tools/check_skillspector_container.py", "echo omitted")):
            old, new = old.replace("\\n", "\n"), new.replace("\\n", "\n")
            self.assertIn(old, workflow)
            self.assertNotEqual(guard.validate_workflow(workflow.replace(old, new)), [])


if __name__ == "__main__":
    unittest.main()
