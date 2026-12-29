import hashlib
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from skill_manifest_check import verify


class ManifestTests(unittest.TestCase):
    def test_exact_origin_and_bytes(self):
        data = b"example"
        uri = "skill://example/SKILL.md"
        manifest = {uri: {"size": len(data), "digest": "sha256:" + hashlib.sha256(data).hexdigest()}}
        response = {"server": "trusted-label", "uri": uri, "bytes": data}
        self.assertFalse(verify("trusted-label", uri, manifest, response)["activation_authorized"])
        for change in ({"server": "other"}, {"uri": "skill://other/SKILL.md"}, {"bytes": b"changed"}):
            with self.assertRaises(ValueError):
                verify("trusted-label", uri, manifest, dict(response, **change))
        with self.assertRaises(ValueError):
            verify("trusted-label", uri, {}, response)
