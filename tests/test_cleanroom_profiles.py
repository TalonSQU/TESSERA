import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from plan_profile_composition import compose, CompositionError


def example():
    return json.loads((ROOT / "docs/examples/cleanroom-profiles.json").read_text(encoding="utf-8"))


class CleanroomProfiles(unittest.TestCase):
    def test_stage_boundaries(self):
        data = example()
        for stage, profile in data["profiles"].items():
            data["selected"] = [stage]
            result = compose(data)
            self.assertEqual(set(result["effective_capabilities"]), set(profile["allow"]))
            self.assertFalse(result["authorization_granted"])
        data["selected"] = ["implementation"]
        self.assertNotIn("read-sources", compose(data)["effective_capabilities"])

    def test_conflict_and_missing_capability(self):
        data = example()
        data["selected"] = ["research", "implementation"]
        with self.assertRaises(CompositionError):
            compose(data)
        data["selected"] = ["implementation"]
        data["host_capabilities"].remove("write-workspace")
        with self.assertRaises(CompositionError):
            compose(data)
