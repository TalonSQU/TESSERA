"""Offline regression for the live gh lock metadata boundary."""
import json
import pathlib
import sys
import tempfile
import unittest
import subprocess

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_official_catalog_pins as pins
from catalog_index import CatalogError, REPO
from check_official_catalog_pins import (verify_lock, quality_report, quality_pin,
    QUALITY_CATALOG, QUALITY_CATALOG_COMMIT, QUALITY_CATALOG_TAG, QUALITY_SKILL_VERSION,
    QUALITY_SKILL_COMMIT, QUALITY_SKILL_TAG, QUALITY_SKILL_TREE, UPDATED, VERSION)
from check_official_catalog_pins import install_failure_context


class CatalogLockTests(unittest.TestCase):
    def test_duplicate_observation_redacts_command_output(self):
        from types import SimpleNamespace
        failed = SimpleNamespace(returncode=1, stderr="gh: already installed SECRET")
        report = pins.duplicate_observation(failed, True, False)
        self.assertTrue(report["already_installed_reported"])
        self.assertFalse(report["lock_unchanged"])
        self.assertNotIn("SECRET", json.dumps(report))
        success = SimpleNamespace(returncode=0, stderr="")
        self.assertEqual(pins.duplicate_observation(success, True, True)["command"], "SUCCESS")
        oversized = SimpleNamespace(returncode=1, stderr="already installed" + "x" * 65536)
        self.assertFalse(pins.duplicate_observation(oversized, True, True)["already_installed_reported"])

    def test_shared_immutable_observations_reduce_calls_but_recheck_refs(self):
        import catalog_index as catalog
        import test_catalog_index
        api = test_catalog_index.CatalogIndexTests().fixture()
        calls = []
        def get(path):
            calls.append(path)
            return api[path]
        cache = pins.ImmutableGitObservations()
        first = catalog.resolve(cache.wrap(get), "0.0.99", all_skills=True, operation="update")
        first_calls = len(calls)
        second = catalog.resolve(cache.wrap(get), "0.0.99", skills=["alpha"], operation="update")
        self.assertEqual(first["skills"], second["skills"])
        self.assertEqual(first_calls, 16)
        self.assertEqual(len(calls) - first_calls, 4)
        self.assertEqual(sum(p.startswith("git/ref/") for p in calls), 8)
        self.assertTrue(all(calls.count(p) == 1 for p in calls if
                            p.startswith(("git/tags/", "git/commits/", "git/trees/", "git/blobs/"))))

    def test_immutable_cache_does_not_hide_ref_changes_or_wrong_object_ids(self):
        import catalog_index as catalog
        import test_catalog_index
        api = test_catalog_index.CatalogIndexTests().fixture()
        cache = pins.ImmutableGitObservations()
        ref = "git/ref/tags/v0.0.99"
        hits = 0
        def get(path):
            nonlocal hits
            if path == ref:
                hits += 1
                if hits == 4:
                    return {"ref": "refs/tags/v0.0.99", "object": {"type": "tag", "sha": "f" * 40}}
            return api[path]
        catalog.resolve(cache.wrap(get), "0.0.99", all_skills=True, operation="update")
        with self.assertRaisesRegex(CatalogError, "CATALOG_REF_CHANGED"):
            catalog.resolve(cache.wrap(get), "0.0.99", all_skills=True, operation="update")
        path = "git/trees/" + "a" * 40
        bad = cache.wrap(lambda _: {"sha": "b" * 40})
        with self.assertRaisesRegex(CatalogError, "CATALOG_OBJECT_ID"):
            bad(path)
        self.assertEqual(cache.wrap(lambda _: {"sha": "a" * 40})(path)["sha"], "a" * 40)

    def test_immutable_cache_isolation_and_non_object_requests(self):
        cache = pins.ImmutableGitObservations()
        calls = []
        def get(path):
            calls.append(path)
            return {"sha": "a" * 40, "nested": ["original"]}
        fetch = cache.wrap(get)
        path = "git/tags/" + "a" * 40
        fetch(path)["nested"].append("modified")
        self.assertEqual(fetch(path)["nested"], ["original"])
        for path in ("git/ref/tags/v0.0.99", "git/matching-refs/tags/v", "git/trees/main"):
            fetch(path)
            fetch(path)
            self.assertEqual(calls.count(path), 2)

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

    def test_blob_kind_reports_only_fixed_categories_for_catalog_files(self):
        prefix = 'gh: failed to install skill "microversion-release": could not fetch skills/microversion-release/'
        for path, expected in (("tests/test_release_tag.py", "TEST"), ("VERSION", "METADATA"),
                               ("LICENSE.txt", "METADATA"), ("README.en.md", "DOCUMENTATION"),
                               ("CHANGELOG.md", "DOCUMENTATION"), ("scripts/tool.py", "SCRIPT"),
                               ("SKILL.md", "ENTRY")):
            with self.subTest(path=path):
                stderr = (prefix + path + ": could not fetch blob: dial tcp private").encode()
                result = subprocess.CompletedProcess([], 1, stderr=stderr)
                context = install_failure_context("COLLISION", {"id": "microversion-release"}, result)
                self.assertEqual(context["blob_kind"], expected)
                self.assertEqual(context["blob_error"], "TRANSPORT_REPORTED")
                self.assertNotIn("discovery_kind", context)
                self.assertNotIn(path, json.dumps(context))
                self.assertNotIn("private", json.dumps(context))

    def test_blob_kind_requires_bounded_installer_reports(self):
        prefix = 'failed to install skill "project-audit": could not fetch skills/'
        suffix = ': could not fetch blob: private'
        metadata = prefix + 'project-audit/VERSION' + suffix
        cases = (
            (prefix + 'other/VERSION' + suffix, "OTHER"),
            (prefix + 'other/scripts/private.py' + suffix, "OTHER"),
            (prefix + 'project-audit/tests/scripts/test_a.py' + suffix, "TEST"),
            (prefix + 'project-audit/tests/../VERSION' + suffix, "OTHER"),
            (prefix + 'project-audit/tests//test_a.py' + suffix, "OTHER"),
            (metadata + '\n' + prefix + 'project-audit/tests/test_a.py' + suffix, "UNCLASSIFIED"),
            (metadata + '\nnoise could not fetch skills/project-audit/scripts/x.py' + suffix, "METADATA"),
            ('could not fetch blob: private\nnoise ' + metadata, "UNCLASSIFIED"),
            (metadata + 'x' * 65536, "NOT_REPORTED"),
        )
        for stderr, expected in cases:
            with self.subTest(expected=expected):
                result = subprocess.CompletedProcess([], 1, stderr=stderr)
                context = install_failure_context("CURRENT_CATALOG", {"id": "project-audit"}, result)
                self.assertEqual(context["blob_kind"], expected)
                self.assertNotIn("private", json.dumps(context))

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
        self.assertEqual(context["rate_or_access"], "UNKNOWN")
        self.assertNotIn("blob_error", context)
        self.assertNotIn("private", json.dumps(context))

    def test_reported_rate_reason_does_not_authorize_retry(self):
        for message, reason in (
                ("You have exceeded a secondary rate limit", "SECONDARY_LIMIT_REPORTED"),
                ("API rate limit exceeded for private", "PRIMARY_LIMIT_REPORTED"),
                ("Resource not accessible by integration", "ACCESS_REPORTED")):
            result = subprocess.CompletedProcess([], 1, stderr=message + " (HTTP 403)")
            context = install_failure_context("CURRENT_CATALOG", {"id": "project-audit"}, result)
            self.assertEqual(context["rate_or_access"], reason)
            self.assertNotIn("private", json.dumps(context))

    def test_discovery_context_is_bounded(self):
        for wrapper, expected in (("could not fetch repository tree:", "REPOSITORY_TREE"),
                                  ("could not read skill directory:", "SKILL_DIRECTORY")):
            with self.subTest(wrapper=wrapper):
                result = subprocess.CompletedProcess([], 1, stderr=(
                    'failed to install skill "alpha": ' + wrapper + ' private'))
                context = install_failure_context("CURRENT_CATALOG", {"id": "project-audit"}, result)
                self.assertEqual(context["discovery_kind"], expected)
                self.assertEqual(context["blob_kind"], "NOT_REPORTED")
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
