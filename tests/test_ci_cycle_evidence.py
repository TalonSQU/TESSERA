import json
from datetime import datetime
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ci_timing import summarize, summarize_attempts, TimingError, timestamp


class CiCycleEvidenceTests(unittest.TestCase):
    def test_recorded_cycles_reconcile(self):
        report = json.loads((ROOT / "docs/audits/ci-cycles-457-459.json").read_bytes())
        self.assertEqual([r["pr"] for r in report["runs"]], [457, 458, 459])
        for row in report["runs"]:
            run, sha = row["run_id"], row["head_sha"]
            attempts = row["attempt_metadata"]
            self.assertEqual(summarize_attempts({"attempts": attempts}, run, sha, len(attempts)),
                             row["windows"])
            self.assertEqual(attempts[-1]["conclusion"], "success")
            totals, excluded = 0, 0
            for number, data in enumerate(row["attempt_snapshots"], 1):
                try:
                    result = summarize(data, run, number, sha)
                except TimingError as error:
                    self.assertEqual(str(error), "TIMING_INTERVAL")
                    valid = []
                    for job in data["jobs"]:
                        duration = (timestamp(job["completed_at"]) - timestamp(job["started_at"])).total_seconds()
                        if duration < 0:
                            self.assertEqual(job["conclusion"], "skipped")
                            self.assertEqual(duration, -1)
                            excluded += 1
                        else:
                            valid.append(job)
                    self.assertLess(len(valid), len(data["jobs"]))
                    result = summarize({"total_count": len(valid), "jobs": valid}, run, number, sha)
                totals += result["job_seconds"]
            self.assertEqual(totals, row["measured_job_seconds"])
            self.assertEqual(excluded, row["excluded_invalid_skipped"])
            pr = row["pr_observation"]
            self.assertEqual(pr["merge_commit_sha"], sha)
            seconds = (timestamp(pr["merged_at"]) - timestamp(pr["created_at"])).total_seconds()
            self.assertEqual(seconds, pr["open_to_merge_seconds"])


if __name__ == "__main__":
    unittest.main()
