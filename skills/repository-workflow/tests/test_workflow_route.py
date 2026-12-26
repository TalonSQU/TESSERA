"""Regression tests for the advisory workflow coordinator."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import workflow_route as route

BASE, CANDIDATE, MERGED = "a" * 40, "b" * 40, "c" * 40


def snapshot(goals=("sync",), grants=(), evidence=(), candidate=CANDIDATE,
             merged=None, tag=True):
    return dict(schema_version=1, goals=list(goals), grants=list(grants),
                base_sha=BASE, candidate_sha=candidate, merge_sha=merged,
                tag_required=tag, evidence=list(evidence))


def proof(stage, sha, status="PASS"):
    return dict(stage=stage, sha=sha, status=status, reference="test/run")


class WorkflowRouteTests(unittest.TestCase):
    def test_read_only_goal_does_not_expand_scope(self):
        result = route.decide(snapshot(("research",)))
        self.assertEqual(result["next"]["stage"], "research")
        self.assertEqual(result["stages"], ["research"])
        self.assertFalse(result["execution_authorized"])

    def test_missing_grant_blocks_write(self):
        result = route.decide(snapshot(("document",)))
        self.assertEqual(result["next"]["action"], "BLOCKED")

    def test_stale_pass_does_not_unlock_merge(self):
        result = route.decide(snapshot(grants=("merge",), evidence=[
            proof("verify", CANDIDATE), proof("push_pr", CANDIDATE),
            proof("ci", BASE)]))
        self.assertEqual(result["next"]["stage"], "ci")
        self.assertEqual(result["next"]["action"], "OBSERVE")

    def test_failed_ci_requires_repair(self):
        result = route.decide(snapshot(evidence=[
            proof("verify", CANDIDATE), proof("push_pr", CANDIDATE),
            proof("ci", CANDIDATE, "FAIL")]))
        self.assertEqual(result["next"]["action"], "REPAIR")

    def test_candidate_and_merge_are_distinct(self):
        e = [proof(s, CANDIDATE) for s in ("verify", "push_pr", "ci", "merge")]
        result = route.decide(snapshot(evidence=e, merged=MERGED))
        self.assertEqual(result["next"]["stage"], "main_ci")
        e.append(proof("main_ci", MERGED))
        self.assertEqual(route.decide(snapshot(evidence=e, merged=MERGED))["next"]["stage"], "tag")
        e.append(proof("tag", MERGED))
        self.assertEqual(route.decide(snapshot(evidence=e, merged=MERGED))["next"]["action"], "BLOCKED")
        next_step = route.decide(snapshot(evidence=e, merged=MERGED,
                                          grants=("sync_local",)))["next"]
        self.assertEqual((next_step["stage"], next_step["action"]), ("sync_local", "RUN"))

    def test_missing_candidate_and_merge_identity(self):
        self.assertEqual(route.decide(snapshot(candidate=None))["next"]["stage"], "prepare_candidate")
        e = [proof(s, CANDIDATE) for s in ("verify", "push_pr", "ci", "merge")]
        self.assertEqual(route.decide(snapshot(evidence=e))["next"]["action"], "RECONCILE")

    def test_complete_and_optional_tag(self):
        e = [proof(s, CANDIDATE) for s in ("verify", "push_pr", "ci", "merge")]
        e += [proof(s, MERGED) for s in ("main_ci", "sync_local")]
        self.assertIsNone(route.decide(snapshot(evidence=e, merged=MERGED, tag=False))["next"])

    def test_rejects_duplicate_and_invalid_evidence(self):
        for e in ([proof("ci", BASE), proof("ci", BASE)], [proof("ci", "short")],
                  [proof("unknown", BASE)]):
            with self.assertRaises(route.RouteError):
                route.decide(snapshot(evidence=e))

    def test_cli_rejects_duplicate_json_keys(self):
        p = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/workflow_route.py")],
                           input='{"schema_version":1,"schema_version":1}', text=True,
                           capture_output=True, timeout=5)
        self.assertNotEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["error"], "ROUTE_DUPLICATE_KEY")


if __name__ == "__main__":
    unittest.main()
