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


class EntryContractTests(unittest.TestCase):
    def setUp(self):
        self.uri = "skill://example/SKILL.md"
        self.resource = {"uri": self.uri, "size": 1,
                         "digest": "sha256:" + hashlib.sha256(b"x").hexdigest()}
        self.entry = {"uri": self.uri, "frontmatter": {"name": "example", "description": "Example"},
                      "resources": [self.resource]}

    def test_complete_entry_and_resource_mapping(self):
        from skill_manifest_check import validate_entry
        result = validate_entry(self.entry)
        self.assertEqual(result[self.uri]["size"], 1)

    def test_dynamic_duplicate_escape_and_missing_root_rejected(self):
        from skill_manifest_check import validate_entry
        for resources in ("dynamic", [], [self.resource, self.resource],
                          [self.resource, dict(self.resource, uri="skill://other/file")],
                          [self.resource, dict(self.resource, uri="skill://example/../file")],
                          [dict(self.resource, size=16 * 1024 * 1024 + 1)]):
            with self.assertRaises(ValueError):
                validate_entry(dict(self.entry, resources=resources))

    def test_resource_count_and_total_size_limits(self):
        from skill_manifest_check import validate_entry
        for extra in ([dict(self.resource, uri="skill://example/file" + str(n)) for n in range(512)],
                      [dict(self.resource, uri="skill://example/file", size=16 * 1024 * 1024)]):
            with self.assertRaises(ValueError):
                validate_entry(dict(self.entry, resources=[self.resource] + extra))

    def test_bad_frontmatter_uri_and_digest(self):
        from skill_manifest_check import validate_entry
        for entry in (dict(self.entry, frontmatter={"name": "other", "description": "x"}),
                      dict(self.entry, frontmatter={"name": "example", "description": ""}),
                      dict(self.entry, uri="skill://../example/SKILL.md"),
                      dict(self.entry, resources=[dict(self.resource, digest="sha256:bad")]),
                      dict(self.entry, resources=[dict(self.resource, size=True)])):
            with self.assertRaises(ValueError):
                validate_entry(entry)
