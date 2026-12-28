import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import release_gate as gate


def fixture():
    sha, tag = "a" * 40, "b" * 40
    return {"schema_version": 1,
            "expected": {"repository": "example/project", "version": "1.2.99",
                         "commit": sha, "tag_object": tag, "ci_run_id": 42},
            "intent": {"schema_version": 2, "mode": "current", "version": "1.2.99", "prepare": True},
            "milestone": {"tag": "v1.2.99", "commit": sha, "tag_object": tag,
                          "local_status": "PASS", "remote_status": "PASS", "ancestor_of_target": True},
            "report": {"schema_version": 1, "requested_version": "1.2.99", "requested_tag": "v1.2.99",
                       "target_commit_sha": sha, "is_historical_commit": False,
                       "local_tag_status": "PASS", "local_tag_object_sha": tag,
                       "local_tag_target_commit_sha": sha, "remote_tag_status": "PASS",
                       "remote_tag_object_sha": tag, "preflight_status": "PASS",
                       "ci_status": "PASS", "ci_run_id": 42, "ci_repository": "example/project",
                       "ci_observed_commit_sha": sha, "stage": "CI_AND_REMOTE_TAG_VERIFIED",
                       "evidence_status": "PASS", "problems": []}}


class ReleaseGateTests(unittest.TestCase):
    def test_recorded_plan_never_authorizes_publication(self):
        result = gate.evaluate(fixture())
        self.assertEqual(result["status"], "PREPARE_PLAN_RECORDED")
        self.assertFalse(result["publication_authorized"])
        self.assertEqual(result["source_authenticity"], "NOT_VERIFIED")

    def test_mismatched_evidence_blocks(self):
        for field, value in (("ci_status", "NOT_CHECKED"), ("ci_run_id", 43),
                             ("remote_tag_object_sha", "c" * 40), ("ci_repository", "other/repo"),
                             ("ci_observed_commit_sha", "c" * 40), ("problems", ["FAILED"]),
                             ("is_historical_commit", True), ("local_tag_status", "BLOCKED")):
            with self.subTest(field=field):
                data = fixture()
                data["report"][field] = value
                self.assertEqual(gate.evaluate(data)["status"], "BLOCKED")

    def test_intent_cannot_authorize_publication(self):
        for change in ({"prepare": False}, {"publish": True}, {"version": "1.2.4"}):
            with self.subTest(change=change):
                data = fixture()
                data["intent"].update(change)
                self.assertEqual(gate.evaluate(data)["status"], "BLOCKED")

    def test_existing_tag_requires_exact_binding(self):
        data = fixture()
        data["intent"].update(mode="existing-tag", commit="a" * 40,
                              tag_object="b" * 40, ci_run_id=42)
        data["report"]["is_historical_commit"] = True
        data["report"]["preflight_status"] = "NOT_CHECKED_HISTORICAL"
        self.assertEqual(gate.evaluate(data)["status"], "PREPARE_PLAN_RECORDED")
        data["intent"]["ci_run_id"] = 43
        self.assertEqual(gate.evaluate(data)["status"], "BLOCKED")

    def test_public_release_requires_99_milestone(self):
        data = fixture()
        data["milestone"]["ancestor_of_target"] = False
        self.assertEqual(gate.evaluate(data)["status"], "BLOCKED")
        data = fixture()
        data["expected"]["version"] = "1.2.3"
        data["intent"]["version"] = "1.2.3"
        data["report"].update(requested_version="1.2.3", requested_tag="v1.2.3")
        self.assertEqual(gate.evaluate(data)["status"], "BLOCKED")
        data = fixture()
        data["expected"]["version"] = "1.3.0"
        data["intent"]["version"] = "1.3.0"
        data["report"].update(requested_version="1.3.0", requested_tag="v1.3.0")
        data["milestone"].update(commit="c" * 40, tag_object="d" * 40)
        self.assertEqual(gate.evaluate(data)["status"], "PREPARE_PLAN_RECORDED")

    def test_manual_early_request_still_cannot_publish(self):
        data = fixture()
        data["expected"]["version"] = "1.2.3"
        data["report"].update(requested_version="1.2.3", requested_tag="v1.2.3",
                              is_historical_commit=True, preflight_status="NOT_CHECKED_HISTORICAL")
        data["intent"] = {"schema_version": 3, "mode": "manual-existing-tag", "version": "1.2.3",
                          "prepare": True, "commit": "a" * 40, "tag_object": "b" * 40, "ci_run_id": 42}
        data["milestone"] = {}
        result = gate.evaluate(data)
        self.assertEqual(result["status"], "PREPARE_PLAN_RECORDED")
        self.assertTrue(result["manual_request_recorded"])
        self.assertFalse(result["publication_authorized"])
        data["intent"]["schema_version"] = 2
        self.assertEqual(gate.evaluate(data)["status"], "BLOCKED")

    def test_manual_versions_follow_catalog_minor_boundaries(self):
        for version, accepted in (("0.0.1", True), ("1.99.100", True),
                                  ("1.100.0", False), ("1.01.0", False), ("01.1.0", False)):
            with self.subTest(version=version):
                data = fixture()
                data["expected"]["version"] = version
                data["intent"] = {"schema_version": 3, "mode": "manual-existing-tag",
                                  "version": version, "prepare": True, "commit": "a" * 40,
                                  "tag_object": "b" * 40, "ci_run_id": 42}
                data["milestone"] = {}
                data["report"].update(requested_version=version, requested_tag="v" + version,
                                      is_historical_commit=True, preflight_status="NOT_CHECKED_HISTORICAL")
                result = gate.evaluate(data)
                self.assertEqual(result["status"] == "PREPARE_PLAN_RECORDED", accepted)

    def test_preflight_must_match_report_history(self):
        data = fixture()
        data["report"]["preflight_status"] = "NOT_CHECKED_HISTORICAL"
        self.assertEqual(gate.evaluate(data)["status"], "BLOCKED")
        data["intent"].update(mode="existing-tag", commit="a" * 40,
                              tag_object="b" * 40, ci_run_id=42)
        data["report"].update(is_historical_commit=True, preflight_status="PASS")
        self.assertEqual(gate.evaluate(data)["status"], "BLOCKED")

    def test_cli_rejects_duplicate_keys(self):
        command = [sys.executable, "-B", gate.__file__]
        result = subprocess.run(command, input='{"x":1,"x":2}', text=True, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["status"], "BLOCKED")
