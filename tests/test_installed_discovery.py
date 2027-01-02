import hashlib
import pathlib
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
import check_codex_installed_discovery as probe


class InstalledDiscoveryTests(unittest.TestCase):
    def test_hash_mismatch_never_starts_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            executable = pathlib.Path(tmp) / ("codex.exe" if sys.platform == "win32" else "codex")
            executable.write_bytes(b"fixture")
            with mock.patch.object(probe, "Server") as server:
                with self.assertRaisesRegex(ValueError, "PROBE_EXECUTABLE_HASH"):
                    probe.check(executable.resolve(), "0" * 64, pathlib.Path(tmp), ["alpha"])
                server.assert_not_called()

    def test_exact_user_identity_and_missing_are_distinguished(self):
        home = pathlib.Path.cwd()
        expected = {"alpha": home / ".agents/skills/alpha/SKILL.md",
                    "beta": home / ".agents/skills/beta/SKILL.md"}
        row = {"name": "alpha", "scope": "user", "enabled": True, "path": str(expected["alpha"])}
        result = probe.classify({"data": [{"skills": [row]}]}, expected)
        self.assertEqual(result, {"found": ["alpha"], "missing": ["beta"]})
        for bad in ([row, row], [{**row, "enabled": False}],
                    [{**row, "path": str(home / "other")}]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                probe.classify({"data": [{"skills": bad}]}, expected)

    def test_three_observations_do_not_claim_execution(self):
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            home = pathlib.Path(tmp)
            exe = home / ("codex.exe" if sys.platform == "win32" else "codex")
            exe.write_bytes(b"fixture")
            class FakeServer:
                def __init__(self, executable, cwd, env):
                    self.env = env
                    calls.append(("start", env["HOME"], env["CODEX_HOME"]))
                def initialize(self):
                    pass
                def request(self, number, method, params):
                    calls.append((method, params.get("forceReload", False)))
                    return {"data": [{"skills": [{"name": "alpha", "scope": "user", "enabled": True,
                        "path": str(home / ".agents/skills/alpha/SKILL.md")}]}]}
                def close(self):
                    pass
            with mock.patch.object(probe, "Server", FakeServer):
                result = probe.check(exe.resolve(), hashlib.sha256(b"fixture").hexdigest(), home, ["alpha"])
            self.assertEqual([x for x in calls if x[0] == "skills/list"],
                             [("skills/list", False), ("skills/list", True), ("skills/list", False)])
            self.assertEqual(result["skill_execution"], "NOT_VERIFIED")
            self.assertEqual(result["desktop_activation"], "NOT_VERIFIED")
            self.assertEqual(result["fresh_process"]["found"], ["alpha"])
            self.assertTrue(all(x[2] != str(home) for x in calls if x[0] == "start"))


if __name__ == "__main__":
    unittest.main()
