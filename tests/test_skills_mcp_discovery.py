"""Offline checks for supplied MCP Skills capability declarations."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import skills_mcp_discovery as discovery


def fixture():
    return {"protocol_version": discovery.VERSION,
            "client_capabilities": {"extensions": {discovery.EXTENSION: {}}},
            "discover_result": {"resultType": "complete", "supportedVersions": [discovery.VERSION],
                                "capabilities": {
                "resources": {}, "extensions": {discovery.EXTENSION: {"directoryRead": True}}}},
            "method": "skills/get"}


class DiscoveryTests(unittest.TestCase):
    def test_supported_methods_are_declarations_only(self):
        for method in sorted(discovery.METHODS):
            data = fixture()
            data["method"] = method
            result = discovery.check(data)
            self.assertEqual(result["status"], "DECLARATIONS_MATCH")
            self.assertFalse(result["authorization_granted"])
            self.assertEqual(result["server_behavior"], "NOT_VERIFIED")

    def test_missing_extension_or_resources(self):
        for side in ("client", "server", "resources"):
            data = fixture()
            if side == "client":
                del data["client_capabilities"]["extensions"]
            elif side == "server":
                del data["discover_result"]["capabilities"]["extensions"]
            else:
                del data["discover_result"]["capabilities"]["resources"]
            with self.subTest(side=side), self.assertRaises(discovery.DiscoveryError):
                discovery.check(data)

    def test_directory_requires_explicit_true(self):
        for value in (False, None, "true", 1):
            data = fixture()
            data["method"] = "resources/directory/read"
            settings = data["discover_result"]["capabilities"]["extensions"][discovery.EXTENSION]
            settings["directoryRead"] = value
            with self.subTest(value=value), self.assertRaises(discovery.DiscoveryError):
                discovery.check(data)
        data = fixture()
        data["method"] = "resources/directory/read"
        del data["discover_result"]["capabilities"]["extensions"][discovery.EXTENSION]["directoryRead"]
        with self.assertRaisesRegex(discovery.DiscoveryError, "DIRECTORY_NOT_DECLARED"):
            discovery.check(data)

    def test_incomplete_or_unsupported_discovery(self):
        for key, value in (("resultType", "input_required"), ("supportedVersions", ["2025-11-25"])):
            data = fixture()
            data["discover_result"][key] = value
            with self.subTest(key=key), self.assertRaises(discovery.DiscoveryError):
                discovery.check(data)

    def test_unknown_version_and_method(self):
        for key, value in (("protocol_version", "2025-11-25"), ("method", "tools/call")):
            data = fixture()
            data[key] = value
            with self.subTest(key=key), self.assertRaises(discovery.DiscoveryError):
                discovery.check(data)

    def test_duplicate_keys_and_limit(self):
        script = Path(discovery.__file__).resolve()
        for raw in ('{"x":1,"x":2}', " " * (discovery.MAX_INPUT + 1)):
            run = subprocess.run([sys.executable, "-B", str(script)], input=raw,
                                 capture_output=True, text=True, timeout=15)
            self.assertEqual(run.returncode, 2)
            self.assertFalse(json.loads(run.stdout)["authorization_granted"])


if __name__ == "__main__":
    unittest.main()
