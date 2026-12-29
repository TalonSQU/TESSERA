import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import hyperv_dependencies as hv


def disk(name, parent=None, kind="BASE"):
    return dict(id=name, parent=parent, kind=kind)


def consumer(name, kind, disks, parent=None):
    return dict(id=name, kind=kind, disks=disks, parent=parent)


def coverage():
    return dict.fromkeys(hv.SCOPES, True)


class HyperVDependenciesTests(unittest.TestCase):
    def test_transitive_retention_from_all_consumer_types(self):
        disks = [disk("base"), disk("child", "base", "DIFFERENCING"),
                 disk("leaf", "child", "DIFFERENCING"), disk("external"),
                 disk("unregistered"), disk("unused")]
        users = [consumer("vm", "VM", ["leaf"]),
                 consumer("cp", "CHECKPOINT", ["child"], "vm"),
                 consumer("backup", "EXTERNAL", ["external"]),
                 consumer("config", "UNREGISTERED", ["unregistered"])]
        result = hv.review_dependencies(disks, users, coverage())
        decisions = {r["id"]: r["decision"] for r in result["disks"]}
        self.assertEqual(result["status"], "SUPPLIED_GRAPH_COMPLETE")
        self.assertEqual(decisions.pop("unused"), "REVIEW_UNREFERENCED")
        self.assertEqual(set(decisions.values()), {"KEEP"})
        self.assertFalse(result["deletion_authorized"])

    def test_incomplete_scope_never_reviews_unreferenced(self):
        for scope in hv.SCOPES:
            state = coverage()
            state[scope] = None
            result = hv.review_dependencies([disk("a"), disk("b")],
                                            [consumer("vm", "VM", ["a"])], state)
            self.assertEqual(result["status"], "INCOMPLETE")
            self.assertEqual([x["decision"] for x in result["disks"]], ["KEEP", "UNKNOWN"])

    def test_missing_parent_attachment_and_checkpoint_are_incomplete(self):
        for disks, users in (([disk("a", "missing", "DIFFERENCING")], []),
                             ([disk("a", None, "DIFFERENCING")], []),
                             ([disk("a")], [consumer("vm", "VM", ["missing"])]),
                             ([disk("a")], [consumer("cp", "CHECKPOINT", [], "missing")]),
                             ([disk("a")], [consumer("vm", "VM", None)])):
            with self.subTest(disks=disks, users=users):
                result = hv.review_dependencies(disks, users, coverage())
                self.assertEqual(result["status"], "INCOMPLETE")
                self.assertEqual(result["disks"][0]["decision"], "UNKNOWN")

    def test_cycles_and_aliases_rejected(self):
        for disks, users in (([disk("a", "b", "DIFFERENCING"), disk("b", "a", "DIFFERENCING")], []),
                             ([disk("a"), disk("A")], []),
                             ([disk("a")], [consumer("x", "CHECKPOINT", [], "y"),
                                           consumer("y", "CHECKPOINT", [], "x")]),
                             ([disk("a")], [consumer("vm", "VM", ["a", "A"])])):
            with self.subTest(disks=disks, users=users), self.assertRaises(ValueError):
                hv.review_dependencies(disks, users, coverage())

    def test_invalid_inputs_and_cli(self):
        value = dict(schema_version=1, disks=[disk("a")], consumers=[], coverage=coverage())
        command = [sys.executable, "-B", str(SCRIPTS / "hyperv_dependencies.py")]
        p = subprocess.run(command, input=json.dumps(value), capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["disks"][0]["decision"], "REVIEW_UNREFERENCED")
        p = subprocess.run(command, input='{"schema_version":1,"schema_version":2}',
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertFalse(json.loads(p.stdout)["deletion_authorized"])
        with self.assertRaises(ValueError):
            hv.review_dependencies([disk("../unsafe")], [], coverage())

    def test_seeded_graphs_match_independent_reachability(self):
        rng = random.Random(126)
        for size in range(1, 100):
            parent = [None if i == 0 or rng.randrange(4) == 0 else rng.randrange(i)
                      for i in range(size)]
            disks = [disk(f"d{i}", None if p is None else f"d{p}",
                          "BASE" if p is None else "DIFFERENCING") for i, p in enumerate(parent)]
            roots = {rng.randrange(size) for _ in range(size // 3)}
            expected = set(roots)
            for root in roots:
                while parent[root] is not None:
                    root = parent[root]
                    expected.add(root)
            result = hv.review_dependencies(disks, [consumer("vm", "VM", [f"d{i}" for i in roots])],
                                            coverage())
            actual = {int(row["id"][1:]) for row in result["disks"] if row["decision"] == "KEEP"}
            self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()
