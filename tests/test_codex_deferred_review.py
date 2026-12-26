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

    def run_cli(self, args, plan=None):
        with mock.patch.object(cli, "gh_transport", return_value=object()), \
             mock.patch.object(cli, "staged_preview", return_value=plan or self.plan) as staged, \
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
