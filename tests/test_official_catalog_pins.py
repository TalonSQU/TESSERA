"""Offline regression for the live gh lock metadata boundary."""
import json
import pathlib
import sys
import tempfile
import unittest
import subprocess

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from catalog_index import CatalogError, REPO
from check_official_catalog_pins import (verify_lock, quality_report, quality_pin,
    QUALITY_CATALOG, QUALITY_CATALOG_COMMIT, QUALITY_CATALOG_TAG, QUALITY_SKILL_VERSION,
    QUALITY_SKILL_COMMIT, QUALITY_SKILL_TAG, QUALITY_SKILL_TREE, UPDATED, VERSION)
from check_official_catalog_pins import install_failure_context


class CatalogLockTests(unittest.TestCase):
    def test_install_failure_context_is_bounded_and_redacted(self):
        result = subprocess.CompletedProcess([], 1, stderr=(
            'failed to install skill "private": could not fetch '
            'skills/project-audit/references/private.md: could not fetch blob: private detail'))
        context = install_failure_context("CURRENT_CATALOG", {"id": "project-audit"}, result)
        self.assertEqual(context, {"fixture": "CURRENT_CATALOG", "skill": "project-audit",
                                   "failure": "CATALOG_LIVE_INSTALL_PHASE_REPORTED_BLOB",
                                   "blob_kind": "REFERENCE", "blob_error": "UNCLASSIFIED"})
        self.assertNotIn("private", json.dumps(context))
        result.stderr = "x" * 65537
        context = install_failure_context("CURRENT_CATALOG", {"id": "private"}, result)
        self.assertEqual(context["skill"], "OTHER")
        self.assertEqual(context["blob_kind"], "NOT_REPORTED")

    def test_blob_error_reports_only_unambiguous_bounded_categories(self):
        cases = (
            ('could not fetch blob: Get "https://private": dial tcp 10.0.0.1: connection reset', "TRANSPORT_REPORTED"),
            ('could not fetch blob: could not decode blob content: illegal base64 data', "DECODE_REPORTED"),
            ('could not fetch blob: unexpected blob encoding: private', "DECODE_REPORTED"),
            ('could not fetch blob: unknown private detail', "UNCLASSIFIED"),
            ('could not fetch blob: dial tcp: could not decode blob content: private', "UNCLASSIFIED"),
            ('could not fetch blob: dial tcp: context deadline exceeded\n'
             'could not fetch skills/private/SKILL.md: could not decode blob content: private', "UNCLASSIFIED"),
        )
        for suffix, expected in cases:
            with self.subTest(expected=expected):
                result = subprocess.CompletedProcess([], 1, stderr=(
                    'failed to install skill "project-audit": could not fetch skills/private/SKILL.md: ' + suffix))
                context = install_failure_context("CURRENT_CATALOG", {"id": "project-audit"}, result)
                self.assertEqual(context["blob_error"], expected)
                self.assertNotIn("private", json.dumps(context))
                self.assertNotIn("10.0.0.1", json.dumps(context))

    def test_direct_decode_requires_exact_unambiguous_wrapper(self):
        wrapper = 'failed to install skill "project-audit": could not fetch skills/private/SKILL.md: '
        for marker in ('could not decode blob content: private', 'unexpected blob encoding: private'):
            result = subprocess.CompletedProcess([], 1, stderr=wrapper + marker)
            context = install_failure_context("CURRENT_CATALOG", {"id": "project-audit"}, result)
            self.assertEqual(context["failure"], "CATALOG_LIVE_INSTALL_UNCLASSIFIED")
            self.assertEqual(context["blob_error"], "DECODE_REPORTED")
            self.assertNotIn("private", json.dumps(context))
            for ambiguous in (marker, wrapper + marker + chr(10) + wrapper + marker,
                              'arbitrary text ' + wrapper + marker, wrapper + 'unknown private'):
                result.stderr = ambiguous
                context = install_failure_context("CURRENT_CATALOG", {"id": "project-audit"}, result)
                self.assertNotIn("blob_error", context)
                self.assertNotIn("private", json.dumps(context))

    def test_reported_http_status_takes_priority_over_transport_markers(self):
        result = subprocess.CompletedProcess([], 1, stderr=(
            'failed to install skill "project-audit": could not fetch skills/private/SKILL.md: '
            'could not fetch blob: dial tcp (HTTP 403)'))
        context = install_failure_context("CURRENT_CATALOG", {"id": "project-audit"}, result)
        self.assertEqual(context["failure"], "CATALOG_LIVE_INSTALL_HTTP_REPORTED_403")
        self.assertNotIn("blob_error", context)
        self.assertNotIn("private", json.dumps(context))

    def test_exact_lock_and_wrong_pin(self):
        row = {"id": "alpha", "path": "skills/alpha", "tree": "a" * 40,
               "ref": "refs/tags/alpha/v0.0.1"}
        entry = {"source": REPO, "sourceType": "github",
                 "sourceUrl": "https://github.com/" + REPO + ".git",
                 "skillPath": "skills/alpha/SKILL.md", "skillFolderHash": row["tree"],
                 "pinnedRef": row["ref"], "installedAt": "fixture", "updatedAt": "fixture"}
        with tempfile.TemporaryDirectory() as folder:
            lock = pathlib.Path(folder) / "lock.json"
            data = {"version": 3, "skills": {"alpha": entry}}
            def write():
                lock.write_text(json.dumps(data), encoding="utf-8")
            write()
            verify_lock(lock, {"skills": [row]})
            entry["pinnedRef"] = "main"
            write()
            with self.assertRaisesRegex(CatalogError, "CATALOG_LIVE_LOCK_PIN"):
                verify_lock(lock, {"skills": [row]})
            entry["pinnedRef"] = row["ref"]
            data["skills"]["other"] = entry
            write()
            with self.assertRaisesRegex(CatalogError, "CATALOG_LIVE_LOCK_SET"):
                verify_lock(lock, {"skills": [row]})


class QualityPilotTests(unittest.TestCase):
    def fixture(self):
        row = {"id": UPDATED, "path": "skills/" + UPDATED, "version": QUALITY_SKILL_VERSION,
               "ref": "refs/tags/" + UPDATED + "/v" + QUALITY_SKILL_VERSION,
               "commit": QUALITY_SKILL_COMMIT, "tag_object": QUALITY_SKILL_TAG,
               "tree": QUALITY_SKILL_TREE}
        resolution = {"status": "RESOLVED", "repository": REPO,
                      "catalog_ref": "refs/tags/v" + QUALITY_CATALOG,
                      "catalog_tag_object": QUALITY_CATALOG_TAG, "catalog_commit": QUALITY_CATALOG_COMMIT,
                      "selection": "EXPLICIT", "selected_count": 1,
                      "install_authorized": False, "skills": [row]}
        proof = {"status": "GH_STAGE_MATCHES_SUPPLIED_RAW_TREE",
                 "skills": [{**row, "raw_sha256": "a" * 64, "stage_sha256": "b" * 64}]}
        context = {"platform": "win32", "scope": "DISPOSABLE_GH_INSTALL", "gh_version": VERSION,
                   "check_commit": "a" * 40, "run_id": "123", "run_attempt": "1"}
        return resolution, context, "2026-12-10T00:00:00Z", proof

    def test_quality_pilot_only_two_scopes_recorded(self):
        report = quality_report(*self.fixture())
        card = report["card"]
        self.assertEqual(card["counts"], {"NOT_VERIFIED": 13, "PASS_RECORDED": 2})
        self.assertEqual({row["id"] for row in card["criteria"]
                          if row["state"] == "PASS_RECORDED"}, {"integrity", "installation"})
        self.assertEqual(card["readiness"], "NOT_VERIFIED")
        self.assertFalse(card["install_authorized"])

    def test_quality_pilot_rejects_wrong_pinned_tree(self):
        resolution, *_ = self.fixture()
        resolution["skills"][0]["tree"] = "0" * 40
        with self.assertRaisesRegex(CatalogError, "QUALITY_PILOT_PIN"):
            quality_pin(resolution)

    def test_quality_pilot_rejects_incomplete_proof(self):
        resolution, context, timestamp, proof = self.fixture()
        proof["skills"][0].pop("stage_sha256")
        with self.assertRaisesRegex(CatalogError, "QUALITY_PILOT_PROOF"):
            quality_report(resolution, context, timestamp, proof)

    def test_quality_pilot_rejects_unknown_runner(self):
        resolution, context, timestamp, proof = self.fixture()
        context["run_id"] = ""
        with self.assertRaisesRegex(CatalogError, "QUALITY_PILOT_CONTEXT"):
            quality_report(resolution, context, timestamp, proof)

    def test_quality_pilot_platforms_are_separate(self):
        resolution, context, timestamp, proof = self.fixture()
        win = quality_report(resolution, context, timestamp, proof)
        linux = quality_report(resolution, {**context, "platform": "linux"}, timestamp, proof)
        self.assertNotEqual(win["card"]["snapshot_id"], linux["card"]["snapshot_id"])
        self.assertEqual(win["card"]["counts"], linux["card"]["counts"])
        record = next(row for row in linux["register"]["evidence"]
                      if row["scope"] == "quality.installation")
        self.assertIn("disposable linux CI only", record["limitations"][0])
        record = next(row for row in win["register"]["evidence"]
                      if row["scope"] == "quality.installation")
        self.assertIn("disposable win32 CI only", record["limitations"][0])

    def test_quality_pilot_rejects_unsupported_platform(self):
        resolution, context, timestamp, proof = self.fixture()
        with self.assertRaisesRegex(CatalogError, "QUALITY_PILOT_CONTEXT"):
            quality_report(resolution, {**context, "platform": "darwin"}, timestamp, proof)
