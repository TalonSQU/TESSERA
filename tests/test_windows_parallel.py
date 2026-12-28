import pathlib
import unittest

from core import release_ci
from tools import check_workflow_security as security
from test_current_ci import expected, observation, job_payload

ROOT = pathlib.Path(__file__).resolve().parents[1]
WORKFLOW = (ROOT / ".github/workflows/validate.yml").read_text(encoding="utf-8")


class WindowsParallelTests(unittest.TestCase):
    def test_profile_boundary_preserves_four_shards(self):
        self.assertEqual(release_ci.catalog_job_profile("0.2.37"), "four_shard_parallel")
        self.assertEqual(release_ci.catalog_job_profile("0.2.38"), "windows_parallel")
        self.assertIn("windows_unit_checks", release_ci.JOB_PROFILES["windows_parallel"])
        self.assertNotIn("windows_unit_checks", release_ci.JOB_PROFILES["four_shard_parallel"])

    def test_windows_unit_job_is_required_and_cannot_skip(self):
        self.assertIn("  windows_unit_checks:\n", WORKFLOW)
        for old, new in (
            ("  windows_unit_checks:\n", "  windows_unit_checks:\n    continue-on-error: true\n"),
            ('test "$WINDOWS_UNIT_RESULT" = success', "echo skipped"),
            ("WINDOWS_UNIT_RESULT: ${{ needs.windows_unit_checks.result }}", "WINDOWS_UNIT_RESULT: success"),
        ):
            changed = WORKFLOW.replace(old, new)
            self.assertNotEqual(changed, WORKFLOW)
            self.assertTrue(security.validate_workflow(changed))

    def test_windows_work_is_partitioned_once(self):
        skill = WORKFLOW.split("  windows_skill_checks:\n", 1)[1].split("  windows_unit_checks:\n", 1)[0]
        unit = WORKFLOW.split("  windows_unit_checks:\n", 1)[1].split("  validate:\n", 1)[0]
        self.assertIn("tools/run_skill_tests.py", skill)
        self.assertIn("tools/check_official_catalog_pins.py", skill)
        self.assertNotIn("unittest discover -s tests", skill)
        self.assertIn("unittest discover -s tests -v", unit)
        self.assertNotIn("tools/run_skill_tests.py", unit)
        self.assertNotIn("tools/check_official_catalog_pins.py", unit)

    def test_profile_requires_both_windows_jobs(self):
        for event in ("push", "pull_request"):
            e = expected(event=event)
            run = observation(e)
            names = release_ci.JOB_PROFILES["windows_parallel"]
            jobs = job_payload(e, names, range(1, len(names) + 1))

            def review():
                return release_ci.review_current_ci(e, run, jobs, run,
                    job_profile="windows_parallel")["status"]

            self.assertEqual(review(), "CI_EVIDENCE_MATCH")
            for name in ("windows_skill_checks", "windows_unit_checks"):
                row = next(item for item in jobs["jobs"] if item["name"] == name)
                row["conclusion"] = "skipped"
                self.assertEqual(review(), "BLOCKED")
                row["conclusion"] = "success"
                jobs["jobs"].remove(row)
                jobs["total_count"] -= 1
                self.assertEqual(review(), "BLOCKED")
                jobs["jobs"].append(row)
                jobs["total_count"] += 1
