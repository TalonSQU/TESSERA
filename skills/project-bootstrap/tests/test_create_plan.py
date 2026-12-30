"""Test the supplied-snapshot guard and two actual disposable vertical slices."""
import importlib.util
import base64
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "scripts" / "create_plan.py"
SPEC = importlib.util.spec_from_file_location("bootstrap_create_plan", SOURCE)
PLAN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PLAN)


def document(create, existing=None, mode="NEW"):
    return {"schema_version": 1, "mode": mode, "snapshot_complete": True,
            "existing": [] if existing is None else existing, "create": create}


def entry(path, kind):
    return {"path": path, "kind": kind}


class CreatePlanTests(unittest.TestCase):
    def blocked(self, value, reason):
        with self.assertRaisesRegex(PLAN.PlanError, "^" + reason + "$"):
            PLAN.check(value)

    def test_new_and_extension_are_advisory(self):
        for value in (document(["README.md", "src/app.py"]),
                      document(["src/new.py"], [entry("src", "dir"),
                              entry("src/old.py", "file"), entry(".git", "other")],
                               "EXTENSION")):
            result = PLAN.check(value)
            self.assertEqual(result["status"], "NO_COLLISION_IN_SUPPLIED_SNAPSHOT")
            self.assertFalse(result["authorization_granted"])
            self.assertEqual(result["live_state"], "NOT_VERIFIED")
            self.assertEqual(result["execution"], "NOT_RUN")

    def test_fingerprints_bind_snapshot_and_ordered_plan(self):
        existing = [entry("src", "dir"), entry("src/old.py", "file")]
        first = PLAN.check(document(["src/a.py", "src/b.py"], existing, "EXTENSION"))
        reordered = PLAN.check(document(["src/a.py", "src/b.py"], list(reversed(existing)), "EXTENSION"))
        changed = PLAN.check(document(["src/b.py", "src/a.py"], existing, "EXTENSION"))
        self.assertEqual(first["snapshot_sha256"], reordered["snapshot_sha256"])
        self.assertEqual(first["plan_sha256"], reordered["plan_sha256"])
        self.assertEqual(first["snapshot_sha256"], changed["snapshot_sha256"])
        self.assertNotEqual(first["plan_sha256"], changed["plan_sha256"])
        other = PLAN.check(document(["src/a.py", "src/b.py"],
                           [entry("src", "dir"), entry("src/old.py", "other")], "EXTENSION"))
        self.assertNotEqual(first["snapshot_sha256"], other["snapshot_sha256"])

    def test_supplied_artifacts_bind_bytes_and_order(self):
        value = document(["a.py", "b.py"])
        value["artifacts"] = {"a.py": base64.b64encode(b"alpha").decode(), "b.py": ""}
        original = PLAN.check(value)
        self.assertEqual(original["artifact_bytes"], 5)
        self.assertEqual(original["artifact_content"], "SUPPLIED_BYTES_ONLY")
        value["artifacts"] = dict(reversed(list(value["artifacts"].items())))
        self.assertEqual(PLAN.check(value)["plan_sha256"], original["plan_sha256"])
        value["artifacts"]["a.py"] = base64.b64encode(b"bravo").decode()
        self.assertNotEqual(PLAN.check(value)["plan_sha256"], original["plan_sha256"])
        self.assertEqual(PLAN.check(value)["snapshot_sha256"], original["snapshot_sha256"])

    def test_artifact_set_and_encoding_are_strict(self):
        value = document(["a.py"])
        value["artifacts"] = {}
        self.blocked(value, "ARTIFACT_SET")
        for encoded in ("%%%", "YQ", "YR==", "YQ==\\n"):
            value["artifacts"] = {"a.py": encoded}
            self.blocked(value, "ARTIFACT_INVALID")

    def test_cli_rejects_stale_or_invalid_plan_fingerprint(self):
        value = document(["README.md"])
        fingerprint = PLAN.check(value)["plan_sha256"]
        for expected, code, reason in ((fingerprint, 0, None), ("a" * 64, 2, "PLAN_CHANGED"),
                                       ("bad", 2, "FINGERPRINT_INVALID")):
            run = subprocess.run([sys.executable, "-B", str(SOURCE), "--expect-plan-sha256", expected],
                                 input=json.dumps(value), capture_output=True, text=True, timeout=15)
            self.assertEqual(run.returncode, code)
            if reason:
                self.assertEqual(json.loads(run.stdout)["reason"], reason)

    def test_unknown_scope_and_nonempty_new(self):
        value = document(["app.py"])
        value["snapshot_complete"] = False
        self.blocked(value, "SNAPSHOT_INCOMPLETE")
        self.blocked(document(["app.py"], mode="EXISTING"), "MODE_INVALID")
        self.blocked(document(["app.py"], [entry("README.md", "file")]),
                     "NEW_ROOT_NOT_EMPTY")

    def test_existing_targets_and_case_aliases(self):
        for target in ("old.py", "OLD.PY"):
            self.blocked(document([target], [entry("old.py", "file")],
                                  "EXTENSION"), "TARGET_EXISTS")
        self.blocked(document(["src"], [entry("src", "dir"),
                     entry("src/old.py", "file")], "EXTENSION"), "TARGET_EXISTS")

    def test_parent_file_link_or_alias(self):
        for parent, kind in (("src", "file"), ("src", "other"), ("SRC", "dir")):
            self.blocked(document(["src/new.py"], [entry(parent, kind)],
                                  "EXTENSION"), "TARGET_PARENT_CONFLICT")

    def test_planned_duplicates_and_prefixes(self):
        for targets in (["app.py", "app.py"], ["app.py", "APP.py"],
                        ["src/a.py", "SRC/b.py"]):
            self.blocked(document(targets), "TARGET_ALIAS")
        for targets in (["src", "src/a.py"], ["src/a.py", "src"]):
            self.blocked(document(targets), "TARGET_PARENT_CONFLICT")

    def test_existing_snapshot_consistency(self):
        self.blocked(document(["a"], [entry("src/x", "file")], "EXTENSION"),
                     "OBSERVED_PARENT_INVALID")
        self.blocked(document(["a"], [entry("src", "dir"), entry("SRC", "dir")],
                              "EXTENSION"), "OBSERVED_ALIAS")
        self.blocked(document(["a"], [entry("src", "other"),
                     entry("src/x", "file")], "EXTENSION"), "OBSERVED_PARENT_INVALID")

    def test_path_escape_and_reserved_names(self):
        for path in ("../a", "/a", "C:/a", "C:a", r"src\a", "src//a",
                     "src/./a", "src/../a", "NUL.txt", "com1", "x.",
                     "src/имя.py", "a" * 129):
            with self.subTest(path=path):
                self.blocked(document([path]), "PATH_INVALID")
        for path in (".git", ".GIT/config", "nested/.git"):
            self.blocked(document([path]), "GIT_METADATA")

    def test_limits_and_types(self):
        self.blocked(document([]), "LIMIT_OR_TYPE")
        self.blocked(document(["a" + str(n) for n in range(257)]), "LIMIT_OR_TYPE")
        value = document(["a"])
        value["schema_version"] = True
        self.blocked(value, "SCHEMA_INVALID")
        self.blocked(document([None]), "PATH_INVALID")

    def test_cli_malformed_and_duplicate_keys(self):
        for raw, reason in ((b"{", "INPUT_INVALID"),
                            (b'{"mode":"NEW","mode":"EXTENSION"}', "DUPLICATE_KEY"),
                            (b" " * (PLAN.MAX_BYTES + 1), "INPUT_LIMIT")):
            run = subprocess.run([sys.executable, "-B", str(SOURCE)], input=raw,
                                 capture_output=True, timeout=15, check=False)
            self.assertEqual(run.returncode, 2)
            result = json.loads(run.stdout)
            self.assertEqual(result["reason"], reason)
            self.assertFalse(result["authorization_granted"])


class DisposableVerticalTests(unittest.TestCase):
    def fixture(self, root, filename, content):
        # Actual write is test-owned, not performed or authorized by the helper.
        self.assertEqual(list(root.iterdir()), [])
        self.assertEqual(PLAN.check(document([filename]))["status"],
                         "NO_COLLISION_IN_SUPPLIED_SNAPSHOT")
        self.assertEqual(list(root.iterdir()), [])
        with (root / filename).open("x", encoding="utf-8") as output:
            output.write(content)

    def run_program(self, root, filename, *args):
        return subprocess.run([sys.executable, "-B", str(root / filename), *args],
                              cwd=root, capture_output=True, text=True,
                              timeout=15, check=False)

    def test_cli_vertical_real_result_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture(root, "total.py",
                         "import sys\ntry:\n    print(sum(map(int, sys.argv[1:])))\n"
                         "except ValueError:\n    sys.exit(2)\n")
            good = self.run_program(root, "total.py", "17", "-4", "2")
            self.assertEqual((good.returncode, good.stdout.strip()), (0, "15"))
            bad = self.run_program(root, "total.py", "invalid")
            self.assertEqual(bad.returncode, 2)
            self.assertEqual(bad.stdout, "")
            self.assertEqual(set(p.name for p in root.iterdir()), {"total.py"})

    def test_pinned_artifact_vertical_in_disposable_root(self):
        content = b"import sys\nprint(int(sys.argv[1]) * 2)\n"
        value = document(["double.py"])
        value["artifacts"] = {"double.py": base64.b64encode(content).decode("ascii")}
        pin = PLAN.check(value)["plan_sha256"]
        command = [sys.executable, "-B", str(SOURCE), "--expect-plan-sha256", pin]
        checked = subprocess.run(command, input=json.dumps(value), text=True, capture_output=True, timeout=15)
        self.assertEqual(checked.returncode, 0)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.assertEqual(list(root.iterdir()), [])
            # Only the test writes this fixed fixture to its own disposable directory.
            with (root / "double.py").open("xb") as output:
                output.write(base64.b64decode(value["artifacts"]["double.py"], validate=True))
            self.assertEqual((root / "double.py").read_bytes(), content)
            result = self.run_program(root, "double.py", "21")
            self.assertEqual((result.returncode, result.stdout.strip()), (0, "42"))
            value["artifacts"]["double.py"] = base64.b64encode(content + b"# changed\n").decode("ascii")
            rejected = subprocess.run(command, input=json.dumps(value), text=True, capture_output=True, timeout=15)
            self.assertEqual(rejected.returncode, 2)
            self.assertEqual(json.loads(rejected.stdout)["reason"], "PLAN_CHANGED")
            self.assertEqual((root / "double.py").read_bytes(), content)

    def test_static_html_vertical_and_escaped_input(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            self.fixture(root, "render.py",
                         "import html, sys\n"
                         "if len(sys.argv) != 2 or not sys.argv[1]:\n    sys.exit(2)\n"
                         "print('<!doctype html><h1>' + html.escape(sys.argv[1]) + '</h1>')\n")
            good = self.run_program(root, "render.py", "Budget & plan")
            self.assertEqual((good.returncode, good.stdout.strip()),
                             (0, "<!doctype html><h1>Budget &amp; plan</h1>"))
            unsafe = self.run_program(root, "render.py", "<script>")
            self.assertEqual(unsafe.stdout.strip(),
                             "<!doctype html><h1>&lt;script&gt;</h1>")
            self.assertEqual(self.run_program(root, "render.py").returncode, 2)
            self.assertEqual(set(p.name for p in root.iterdir()), {"render.py"})


if __name__ == "__main__":
    unittest.main()
