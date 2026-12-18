import hashlib
import json
import pathlib
import subprocess
import sys
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "python_stub_analysis.py"
sys.path.insert(0, str(SCRIPT.parent))
import python_stub_analysis as p


class PythonStubTests(unittest.TestCase):
    def test_kinds_and_no_execution(self):
        src = ('raise RuntimeError("never execute")\n'
               'def a(): pass\n'
               'async def b(): ...\n'
               'def c(): raise NotImplementedError("todo")\n'
               'def d(): "doc"\n'
               'def e(): return 42\n')
        r = p.analyze(src)
        self.assertEqual([x["kind"] for x in r["candidates"]],
                         ["PASS", "ELLIPSIS", "NOT_IMPLEMENTED", "DOCSTRING_ONLY"])
        self.assertTrue(r["candidates"][1]["async"])
        self.assertEqual(r["source_sha256"], hashlib.sha256(src.encode()).hexdigest())
        self.assertEqual(r["execution"], "NOT_RUN")

    def test_declaration_hint_and_nested_functions(self):
        r = p.analyze("@abc.abstractmethod\ndef f(): ...\n"
                      "def outer():\n    def inner(): pass\n    return inner\n")
        self.assertEqual([x["line"] for x in r["candidates"]], [2, 4])
        self.assertTrue(r["candidates"][0]["declaration_hint"])
        self.assertFalse(r["candidates"][1]["declaration_hint"])

    def test_real_work_not_stub(self):
        r = p.analyze("def a():\n    log()\n    raise NotImplementedError\n"
                      "def b(): raise NotImplementedError(make_message())\n"
                      "def c(): return None\n")
        self.assertEqual(r["candidates"], [])

    def test_limits_and_syntax(self):
        for src in ("def broken(", "x" * (p.MAX_SOURCE + 1), None):
            with self.subTest(src_type=type(src)), self.assertRaises(p.AnalysisError):
                p.analyze(src)

    def test_node_and_candidate_limits(self):
        from unittest.mock import patch
        with patch.object(p, "MAX_NODES", 2), self.assertRaisesRegex(p.AnalysisError, "NODE_LIMIT"):
            p.analyze("def f(): pass")
        with patch.object(p, "MAX_CANDIDATES", 1), self.assertRaisesRegex(p.AnalysisError, "CANDIDATE_LIMIT"):
            p.analyze("def a(): pass\ndef b(): pass")

    def test_worker_failure_is_blocked(self):
        from unittest.mock import patch
        with patch.object(p.subprocess, "run", side_effect=subprocess.TimeoutExpired("worker", 8)):
            with self.assertRaisesRegex(p.AnalysisError, "WORKER_TIMEOUT"):
                p.isolated(b'{"source":""}')
        with patch.object(p.subprocess, "run", return_value=subprocess.CompletedProcess([], -9, b"", b"")):
            with self.assertRaisesRegex(p.AnalysisError, "WORKER_FAILED"):
                p.isolated(b'{"source":""}')

    def test_cli_redaction_and_invalid_input(self):
        def run(raw):
            return subprocess.run([sys.executable, "-B", str(SCRIPT)], input=raw,
                                  capture_output=True, check=False)
        good = run(json.dumps({"source": "def private_name(): pass"}).encode())
        self.assertEqual(good.returncode, 0)
        self.assertNotIn(b"private_name", good.stdout)
        for raw in (b'{"source":"","source":""}', b'{"source":"def ("}', b"bad"):
            result = run(raw)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stderr, b"")
            self.assertEqual(json.loads(result.stdout)["status"], "BLOCKED")


if __name__ == "__main__":
    unittest.main()
