"""Read-only deferred review and revalidation at the CLI boundary."""
import contextlib
import hashlib
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import tessera as cli


class DeferredReviewTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = pathlib.Path(temporary.name).resolve()
        self.args = ["update", "--scope", "codex-user", "--all", "--agents-root", str(root / ".agents"),
                     "--gh", str(root / "gh.exe"), "--stage-agents-root", str(root / "stage" / ".agents"),
                     "--stage-raw", str(root / "raw")]
        self.plan = {"status": "DRY_RUN_STAGED_PLAN_ONLY", "apply_authorized": False, "actions": []}
        self.digest = hashlib.sha256(cli.encoded(self.plan)).hexdigest()
        self.plan["review_sha256"] = self.digest

    def run_cli(self, args, plan=None, *, historical=False):
        preview = "historical_preview" if historical else "staged_preview"
        with mock.patch.object(cli, "gh_transport", return_value=object()), \
             mock.patch.object(cli, preview, return_value=plan or self.plan) as staged, \
             contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
            code = cli.main(args)
        return code, out.getvalue(), err.getvalue(), staged

    def test_defer_and_recheck_recompute_fresh_plan_without_authorizing_apply(self):
        code, out, _, staged = self.run_cli(self.args + ["--defer-review"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["status"], "WAITING_RESTART")
        self.assertFalse(json.loads(out)["apply_authorized"])
        staged.assert_called_once()
        code, out, _, staged = self.run_cli(self.args + ["--resume-review-sha256", self.digest])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["status"], "REVIEW_REVALIDATED")
        self.assertFalse(json.loads(out)["apply_authorized"])
        staged.assert_called_once()

    def test_changed_or_forged_plan_is_rejected(self):
        changed = {**self.plan, "actions": ["changed"]}
        code, out, err, _ = self.run_cli(self.args + ["--resume-review-sha256", self.digest], changed)
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("CLI_REVIEW_CHANGED", err)

    def test_resume_rejects_recomputed_changed_plans(self):
        for historical in (False, True):
            field = "plan_sha256" if historical else "review_sha256"
            args = list(self.args)
            if historical:
                index = args.index("--all")
                args[index:index + 1] = ["--skill", "alpha", "--history", "alpha", "0.1.1",
                                         str(pathlib.Path(args[args.index("--agents-root") + 1]).parent / "old-raw")]
            base = {"status": "HISTORICAL_MIGRATION_PLAN_ONLY" if historical else "DRY_RUN_STAGED_PLAN_ONLY",
                    "apply_authorized": False, "catalog_commit": "a" * 40,
                    "current_lock_sha256": "b" * 64, "scope_sha256": "c" * 64}
            original_digest = hashlib.sha256(cli.encoded(base)).hexdigest()
            for key, value in (("catalog_commit", "d" * 40), ("current_lock_sha256", "e" * 64),
                               ("scope_sha256", "f" * 64)):
                with self.subTest(historical=historical, changed=key):
                    changed = {**base, key: value}
                    fresh_digest = hashlib.sha256(cli.encoded(changed)).hexdigest()
                    self.assertNotEqual(original_digest, fresh_digest)
                    changed[field] = fresh_digest
                    code, out, err, preview = self.run_cli(
                        args + ["--resume-review-sha256", original_digest], changed, historical=historical)
                    self.assertEqual((code, out), (2, ""))
                    self.assertIn("CLI_REVIEW_CHANGED", err)
                    preview.assert_called_once()
                    code, out, err, preview = self.run_cli(
                        args + ["--resume-review-sha256", fresh_digest], changed, historical=historical)
                    self.assertEqual((code, err), (0, ""))
                    result = json.loads(out)
                    self.assertEqual(result["status"], "REVIEW_REVALIDATED")
                    self.assertFalse(result["apply_authorized"])
                    preview.assert_called_once()

    def test_invalid_digest_and_metadata_only_rejected_before_io(self):
        with mock.patch.object(cli, "gh_transport") as transport, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(self.args + ["--resume-review-sha256", "invalid"]), 2)
            self.assertEqual(cli.main(["update", "--scope", "codex-user", "--all", "--defer-review"]), 2)
        transport.assert_not_called()

    def test_historical_review_uses_its_own_digest_and_rejects_metadata_only(self):
        plan = {"status": "HISTORICAL_MIGRATION_PLAN_ONLY", "apply_authorized": False, "records": []}
        digest = hashlib.sha256(cli.encoded(plan)).hexdigest()
        plan["plan_sha256"] = digest
        self.assertEqual(cli.deferred_review(plan, digest)["status"], "REVIEW_REVALIDATED")
        for invalid in ({**plan, "apply_authorized": True},
                        {**plan, "status": "DRY_RUN_METADATA_ONLY"}):
            with self.assertRaises(cli.CatalogError):
                cli.deferred_review(invalid, digest)
