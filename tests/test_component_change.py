"""Compare two validated offline component plans."""
import copy
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_resolved_components import fixture
from plan_component_change import compare
from plan_release_manager import CompositionError

class ComponentChangeTests(unittest.TestCase):
    def test_change_propagates_to_dependents(self):
        before=fixture()
        after=copy.deepcopy(before)
        after["resolution"]["skills"][0]["commit"]="f"*40
        result=compare({"schema_version":1,"before":before,"after":after})
        self.assertEqual(result["changed"],["audit"])
        self.assertEqual(result["review_order"],["audit","report"])
        self.assertFalse(result["authorization_granted"])

    def test_unchanged_and_invalid(self):
        before=fixture()
        self.assertEqual(compare({"schema_version":1,"before":before,"after":before})["review_order"],[])
        bad=copy.deepcopy(before)
        bad["contracts"]["report"]["depends_on"]["audit"]="0.0.2"
        with self.assertRaises(CompositionError):
            compare({"schema_version":1,"before":before,"after":bad})

    def test_contract_changes_are_reviewed(self):
        before=fixture()
        after=copy.deepcopy(before)
        after["contracts"]["report"]["requires"]=["inspect"]
        result=compare({"schema_version":1,"before":before,"after":after})
        self.assertEqual(result["changed"],["report"])
        self.assertEqual(result["review_order"],["report"])

    def test_removed_root_and_transitive_consumers(self):
        before=fixture()
        after=copy.deepcopy(before)
        after["roots"]=["audit"]
        result=compare({"schema_version":1,"before":before,"after":after})
        self.assertEqual(result["removed"],["report"])
        self.assertEqual(result["retirement_order"],["report"])
        self.assertEqual(result["review_order"],[])

    def test_cli_rejects_duplicate_keys(self):
        import subprocess,json
        script=Path(__file__).resolve().parents[1]/"tools/plan_component_change.py"
        proc=subprocess.run([sys.executable,"-B",str(script)],input='{"schema_version":1,"schema_version":1}',
                            capture_output=True,text=True,timeout=10)
        self.assertEqual(proc.returncode,2)
        self.assertEqual(json.loads(proc.stdout)["reason"],"DUPLICATE_KEY")
