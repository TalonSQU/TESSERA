"""Offline tests for the narrow Skills-over-MCP integrity contract."""
import base64
import copy
import hashlib
from pathlib import Path
import sys
import json
import subprocess
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import skills_mcp_manifest as contract

SERVER = "trusted-connection-1"
ROOT = "skill://demo/SKILL.md"
FILE = "skill://demo/references/guide.md"


def fixture():
    raw = "Проверка\n".encode("utf-8")
    digest = "sha256:" + hashlib.sha256(raw).hexdigest()
    return {"server_id": SERVER,
            "skill_result": {"resultType": "complete", "skill": {
                "uri": ROOT, "frontmatter": {"name": "demo", "description": "Test"},
                "resources": [{"uri": ROOT, "digest": "sha256:" + "a" * 64, "size": 1},
                              {"uri": FILE, "digest": digest, "size": len(raw)}]}},
            "read_result": {"resultType": "complete",
                            "contents": [{"uri": FILE, "text": raw.decode("utf-8")}]}}


class ManifestTests(unittest.TestCase):
    def test_text_and_blob_match_bytes_without_activation(self):
        data = fixture()
        result = contract.check(data, SERVER, FILE)
        self.assertEqual(result["status"], "RESOURCE_INTEGRITY_MATCH")
        self.assertFalse(result["authorization_granted"])
        self.assertEqual(result["activation"], "NOT_VERIFIED")
        content = data["read_result"]["contents"][0]
        content["blob"] = base64.b64encode(content.pop("text").encode()).decode()
        self.assertEqual(contract.check(data, SERVER, FILE)["resource_bytes"], result["resource_bytes"])

    def test_server_identity_and_changed_content_refused(self):
        data = fixture()
        with self.assertRaisesRegex(contract.ContractError, "SERVER_ID_MISMATCH"):
            contract.check(data, "other-connection", FILE)
        data["read_result"]["contents"][0]["text"] = "changed"
        with self.assertRaisesRegex(contract.ContractError, "(SIZE|DIGEST)_MISMATCH"):
            contract.check(data, SERVER, FILE)

    def test_approved_manifest_pin_detects_later_changes(self):
        data = fixture()
        pin = contract.check(data, SERVER, FILE)["manifest_sha256"]
        self.assertEqual(contract.check(data, SERVER, FILE, pin)["manifest_pin"], "DECLARED_MATCH")
        data["skill_result"]["skill"]["resources"].reverse()
        self.assertEqual(contract.check(data, SERVER, FILE, pin)["manifest_sha256"], pin)
        data["skill_result"]["skill"]["frontmatter"]["description"] = "Changed"
        with self.assertRaisesRegex(contract.ContractError, "MANIFEST_CHANGED"):
            contract.check(data, SERVER, FILE, pin)
        with self.assertRaisesRegex(contract.ContractError, "MANIFEST_PIN_INVALID"):
            contract.check(fixture(), SERVER, FILE, "bad")

    def test_equal_size_substitution_is_detected(self):
        data = fixture()
        content = data["read_result"]["contents"][0]
        content["text"] = content["text"].replace("П", "Т", 1)
        with self.assertRaisesRegex(contract.ContractError, "DIGEST_MISMATCH"):
            contract.check(data, SERVER, FILE)

    def test_cli_rejects_duplicate_keys_and_oversized_input(self):
        script = Path(contract.__file__).resolve()
        for raw in ('{"x":1,"x":2}', " " * (contract.MAX_INPUT + 1)):
            run = subprocess.run([sys.executable, "-B", str(script), "--expected-server-id", SERVER,
                                  "--resource-uri", FILE], input=raw, capture_output=True,
                                 text=True, timeout=15)
            self.assertEqual(run.returncode, 2)
            self.assertFalse(json.loads(run.stdout)["authorization_granted"])

    def test_outside_or_encoded_paths_refused(self):
        for path in ("skill://other/a.md", "skill://demo/../a.md", "skill://demo/%2e%2e/a.md",
                     "skill://demo/a.md?x=1", "skill://demo/a\\b"):
            data = fixture()
            data["skill_result"]["skill"]["resources"][1]["uri"] = path
            with self.subTest(path=path), self.assertRaises(contract.ContractError):
                contract.check(data, SERVER, path)

    def test_dynamic_duplicate_and_wrong_read_refused(self):
        data = fixture()
        data["skill_result"]["skill"]["resources"] = "dynamic"
        with self.assertRaisesRegex(contract.ContractError, "DYNAMIC_NOT_VERIFIED"):
            contract.check(data, SERVER, FILE)
        data = fixture()
        entries = data["skill_result"]["skill"]["resources"]
        entries.append(copy.deepcopy(entries[0]))
        with self.assertRaisesRegex(contract.ContractError, "MANIFEST_DUPLICATE_URI"):
            contract.check(data, SERVER, FILE)
        data = fixture()
        data["read_result"]["contents"][0]["uri"] = ROOT
        with self.assertRaisesRegex(contract.ContractError, "RESOURCE_URI_MISMATCH"):
            contract.check(data, SERVER, FILE)

    def test_invalid_blob_and_missing_root_refused(self):
        data = fixture()
        content = data["read_result"]["contents"][0]
        del content["text"]
        content["blob"] = "%%%bad"
        with self.assertRaisesRegex(contract.ContractError, "CONTENT_INVALID"):
            contract.check(data, SERVER, FILE)
        data = fixture()
        data["skill_result"]["skill"]["resources"].pop(0)
        with self.assertRaisesRegex(contract.ContractError, "RESOURCE_NOT_DECLARED"):
            contract.check(data, SERVER, FILE)


if __name__ == "__main__":
    unittest.main()
