import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import check_nvidia_full_tier1 as nvidia
import check_workflow_security as security
from core import release_ci
from test_current_ci import expected, observation, job_payload


class NvidiaParallelTests(unittest.TestCase):
    def test_partition_covers_every_skill_once_and_is_order_independent(self):
        names = ["delta", "alpha", "charlie", "bravo", "echo"]
        parts = [nvidia.nvidia_shard_skills(names, i) for i in range(2)]
        self.assertEqual(parts, [nvidia.nvidia_shard_skills(reversed(names), i)
                                 for i in range(2)])
        self.assertFalse(set(parts[0]) & set(parts[1]))
        self.assertEqual(sorted(parts[0] + parts[1]), sorted(names))
        for values, index in (([], 0), (["alpha", "alpha"], 0),
                              (["alpha", "bravo"], 2), (["alpha", "bravo"], True)):
            with self.subTest(values=values, index=index), self.assertRaises(nvidia.InstallCheckError):
                nvidia.nvidia_shard_skills(values, index)

    def test_profile_boundary_preserves_old_evidence(self):
        self.assertEqual(release_ci.catalog_job_profile("0.2.50"), "windows_parallel")
        self.assertEqual(release_ci.catalog_job_profile("0.2.51"), "nvidia_sharded")
        self.assertNotIn("integrated_nvidia_shard_0", release_ci.JOB_PROFILES["windows_parallel"])
        self.assertNotIn("integrated_nvidia_checks", release_ci.JOB_PROFILES["nvidia_sharded"])
        self.assertIn("integrated_nvidia_shard_0", release_ci.JOB_PROFILES["nvidia_sharded"])
        self.assertIn("integrated_nvidia_shard_1", release_ci.JOB_PROFILES["nvidia_sharded"])

    def test_workflow_requires_both_distinct_shards(self):
        workflow = (ROOT / ".github/workflows/validate.yml").read_text(encoding="utf-8")
        self.assertEqual(security.validate_workflow(workflow), [])
        for old, new in (("--shard-index 1", "--shard-index 0"),
                         ("  integrated_nvidia_shard_1:\n",
                          "  integrated_nvidia_shard_1:\n    if: false\n"),
                         ("needs.integrated_nvidia_shard_1.result",
                          "needs.integrated_nvidia_shard_0.result"),
                         ("--sp-packages", "--omitted-packages")):
            with self.subTest(old=old):
                changed = workflow.replace(old, new, 1)
                self.assertNotEqual(workflow, changed)
                self.assertTrue(security.validate_workflow(changed))

    def test_release_evidence_requires_both_shards(self):
        expect = expected(event="push")
        run = observation(expect)
        names = release_ci.JOB_PROFILES["nvidia_sharded"]
        jobs = job_payload(expect, names, range(1, len(names) + 1))

        def review():
            return release_ci.review_current_ci(expect, run, jobs, run,
                                                job_profile="nvidia_sharded")["status"]

        self.assertEqual(review(), "CI_EVIDENCE_MATCH")
        for name in ("integrated_nvidia_shard_0", "integrated_nvidia_shard_1"):
            row = next(item for item in jobs["jobs"] if item["name"] == name)
            row["conclusion"] = "skipped"
            self.assertEqual(review(), "BLOCKED")
            row["conclusion"] = "success"
            jobs["jobs"].remove(row)
            jobs["total_count"] -= 1
            self.assertEqual(review(), "BLOCKED")
            jobs["jobs"].append(row)
            jobs["total_count"] += 1


if __name__ == "__main__":
    unittest.main()
