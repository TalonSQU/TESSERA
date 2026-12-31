import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/design-direction/scripts"))
from ui_catalog import Catalog

class CompatibilityTests(unittest.TestCase):
    def test_explains_missing_features_and_stack(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"button.tsx").write_bytes(b"button")
            entry=dict(id="button",name="Button",description="Action button",stack="react",
                       tags=["action"],features=["focus"],path="button.tsx",
                       sha256=hashlib.sha256(b"button").hexdigest(),license="MIT",source="local")
            (root/"catalog.json").write_text(json.dumps({"schema_version":1,"components":[entry]}))
            cat=Catalog(root/"catalog.json",root)
            result=cat.search_compatible("button",stack="vue",required=["focus","keyboard"])[0]
            self.assertFalse(result["compatible"])
            self.assertEqual(result["reasons"],["Stack vue is unsupported","Missing features: keyboard"])
            self.assertEqual(result["matched_terms"],["button"])
            self.assertTrue(cat.search_compatible("button",stack="react",required=["focus"])[0]["compatible"])
            self.assertEqual(cat.search("button","vue"),[])

class CompatibilityCliTests(unittest.TestCase):
    def test_cli_reports_missing_features(self):
        import json
        import subprocess
        root = Path(__file__).resolve().parents[1]
        script = root / "skills/design-direction/scripts/ui_tool.py"
        run = subprocess.run([sys.executable, "-B", str(script), "search", "button",
                              "--stack", "vue", "--required", "disabled"],
                             capture_output=True, text=True, check=True)
        result = json.loads(run.stdout)[0]
        self.assertFalse(result["compatible"])
        self.assertEqual(result["reasons"], ["Stack vue is unsupported"])
