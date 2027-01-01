import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from self_use_review import review, core


def fixture():
    fingerprint = "a" * 64
    record = dict(id="E1", snapshot_id="S1", fingerprint=fingerprint, scope="tool",
                  kind="CHECK", result="PASS", source="fixture",
                  observed_at="2026-12-21T00:00:00Z", limitations=[])
    register = dict(schema_version=1, snapshot=dict(id="S1", fingerprint=fingerprint,
                    as_of="2026-12-21T01:00:00Z"), evidence=[record],
                    criteria=[dict(id="C1", scope="tool", evidence_ids=["E1"])])
    row = dict(id="C1", disposition="USED", reason="Applicable tool", fallback=None, next_step="Review result")
    return dict(register=register, dispositions=[row])


class SelfUseTests(unittest.TestCase):
    def test_scope_contract_detects_omissions_and_reports_recorded_coverage(self):
        from self_use_review import input_digest, verify_scope
        data = fixture()
        scope = dict(schema_version=1, snapshot=dict(id='S1', fingerprint='a' * 64),
                     criteria=[dict(id='C1', applicability='APPLICABLE')])
        result = verify_scope(data, scope, input_digest(scope))
        self.assertEqual(result['recorded_coverage'], dict(recorded=1, applicable=1, ratio=1.0))
        self.assertEqual(result['scope_authenticity'], 'NOT_VERIFIED')
        scope['criteria'].append(dict(id='C2', applicability='APPLICABLE'))
        with self.assertRaisesRegex(core.EvidenceError, 'SELF_USE_SCOPE_COVERAGE'):
            verify_scope(data, scope, input_digest(scope))
        scope['criteria'].pop()
        scope['snapshot']['fingerprint'] = 'b' * 64
        with self.assertRaisesRegex(core.EvidenceError, 'SELF_USE_SCOPE_SNAPSHOT'):
            verify_scope(data, scope, input_digest(scope))

    def test_scope_contract_zero_denominator_and_exceptions(self):
        from self_use_review import input_digest, verify_scope
        data = fixture()
        data['dispositions'][0].update(disposition='NOT_APPLICABLE', fallback='No action')
        scope = dict(schema_version=1, snapshot=dict(id='S1', fingerprint='a' * 64),
                     criteria=[dict(id='C1', applicability='NOT_APPLICABLE')])
        self.assertEqual(verify_scope(data, scope, input_digest(scope))['recorded_coverage'],
                         dict(recorded=0, applicable=0, ratio=None))
        scope['criteria'][0]['applicability'] = 'APPLICABLE'
        with self.assertRaisesRegex(core.EvidenceError, 'SELF_USE_SCOPE_DISPOSITION'):
            verify_scope(data, scope, input_digest(scope))
        with self.assertRaisesRegex(core.EvidenceError, 'SELF_USE_SCOPE_PIN_MISMATCH'):
            verify_scope(data, scope, '0' * 64)

    def test_artifact_bytes_and_independent_review_pin(self):
        import base64
        import hashlib
        import json
        from self_use_review import verify_artifacts
        data = fixture()
        raw = b'actual scoped command output'
        digest = hashlib.sha256(raw).hexdigest()
        data['register']['evidence'][0]['source'] = 'sha256:' + digest
        pin = hashlib.sha256(json.dumps(data, ensure_ascii=True, sort_keys=True,
                            separators=(',', ':'), allow_nan=False).encode('ascii')).hexdigest()
        bundle = dict(schema_version=1, contents=[dict(sha256=digest, base64=base64.b64encode(raw).decode())])
        result = verify_artifacts(data, bundle, pin)
        self.assertEqual(result['artifact_integrity'], 'BYTES_MATCH')
        self.assertEqual(result['source_authenticity'], 'NOT_VERIFIED')
        bundle['contents'][0]['base64'] = base64.b64encode(b'tampered').decode()
        with self.assertRaises(core.EvidenceError):
            verify_artifacts(data, bundle, pin)
        bundle['contents'][0]['base64'] = base64.b64encode(raw).decode()
        bundle['contents'].append(dict(bundle['contents'][0]))
        with self.assertRaisesRegex(core.EvidenceError, 'SELF_USE_ARTIFACT_UNEXPECTED'):
            verify_artifacts(data, bundle, pin)
        bundle['contents'].clear()
        with self.assertRaisesRegex(core.EvidenceError, 'SELF_USE_ARTIFACT_MISSING'):
            verify_artifacts(data, bundle, pin)
        bundle['contents'].append(dict(sha256=digest, base64=base64.b64encode(raw).decode()))
        data['dispositions'][0]['reason'] = 'changed declaration'
        with self.assertRaisesRegex(core.EvidenceError, 'SELF_USE_REVIEW_PIN_MISMATCH'):
            verify_artifacts(data, bundle, pin)

    def test_artifact_check_rejects_mixed_stale_evidence(self):
        import base64
        import hashlib
        from self_use_review import input_digest, verify_artifacts
        data = fixture()
        raw = b'current output'
        digest = hashlib.sha256(raw).hexdigest()
        current = data['register']['evidence'][0]
        current['source'] = 'sha256:' + digest
        data['register']['evidence'].append(dict(current, id='old', fingerprint='b' * 64))
        data['register']['criteria'][0]['evidence_ids'].append('old')
        bundle = dict(schema_version=1, contents=[dict(sha256=digest, base64=base64.b64encode(raw).decode())])
        with self.assertRaisesRegex(core.EvidenceError, 'SELF_USE_EVIDENCE_INCOMPLETE'):
            verify_artifacts(data, bundle, input_digest(data))

    def test_recorded_use_is_limited(self):
        r = review(fixture())
        self.assertEqual(r["criteria"][0]["use_evidence"], "PASS_RECORDED")
        self.assertEqual(r["native_activation"], "NOT_VERIFIED")
        self.assertEqual(r["scope_completeness"], "NOT_VERIFIED")

    def test_stale_and_indirect_not_use(self):
        for field, value in (("fingerprint", "b" * 64), ("kind", "OWNER_REPORT")):
            data = fixture()
            data["register"]["evidence"][0][field] = value
            self.assertEqual(review(data)["criteria"][0]["use_evidence"], "NOT_VERIFIED")

    def test_exceptions_require_reason_and_fallback(self):
        data = fixture()
        data["dispositions"][0]["disposition"] = "UNSAFE"
        with self.assertRaises(core.EvidenceError):
            review(data)
        data["dispositions"][0]["fallback"] = "Read-only review"
        self.assertEqual(review(data)["criteria"][0]["use_evidence"], "NOT_VERIFIED")

    def test_missing_and_duplicate_dispositions(self):
        data = fixture()
        data["dispositions"] = []
        with self.assertRaises(core.EvidenceError):
            review(data)
        data = fixture()
        data["dispositions"][0]["id"] = "C2"
        with self.assertRaises(core.EvidenceError):
            review(data)


class CliTests(unittest.TestCase):
    def test_artifact_cli_requires_both_options_and_checks_bytes(self):
        import base64
        import hashlib
        import json
        import subprocess
        import tempfile
        from self_use_review import input_digest
        tool = pathlib.Path(__file__).resolve().parents[1] / 'tools/self_use_review.py'
        raw = b'fixture output'
        digest = hashlib.sha256(raw).hexdigest()
        data = fixture()
        data['register']['evidence'][0]['source'] = 'sha256:' + digest
        bundle = dict(schema_version=1, contents=[dict(sha256=digest, base64=base64.b64encode(raw).decode())])
        with tempfile.TemporaryDirectory() as tmp:
            inp, artifacts = pathlib.Path(tmp) / 'input.json', pathlib.Path(tmp) / 'bundle.json'
            inp.write_text(json.dumps(data), encoding='utf-8')
            artifacts.write_text(json.dumps(bundle), encoding='utf-8')
            cmd = [sys.executable, '-B', str(tool), '--input', str(inp)]
            self.assertNotEqual(subprocess.run(cmd + ['--artifact-bundle', str(artifacts)], capture_output=True).returncode, 0)
            cmd += ['--artifact-bundle', str(artifacts), '--expected-review-sha256', input_digest(data)]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual((result.returncode, json.loads(result.stdout)['artifact_integrity']), (0, 'BYTES_MATCH'))
            scope = dict(schema_version=1, snapshot=dict(id='S1', fingerprint='a' * 64),
                         criteria=[dict(id='C1', applicability='APPLICABLE')])
            scope_path = pathlib.Path(tmp) / 'scope.json'
            scope_path.write_text(json.dumps(scope), encoding='utf-8')
            scope_cmd = cmd + ['--scope-contract', str(scope_path)]
            self.assertNotEqual(subprocess.run(scope_cmd, capture_output=True).returncode, 0)
            result = subprocess.run(scope_cmd + ['--expected-scope-sha256', input_digest(scope)],
                                    capture_output=True, text=True)
            self.assertEqual((result.returncode, json.loads(result.stdout)['recorded_coverage']['applicable']), (0, 1))
            artifacts.write_text(json.dumps(dict(schema_version=1, contents=[])), encoding='utf-8')
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)

    def test_cli_inputs_and_exit_codes(self):
        import json
        import subprocess
        import tempfile
        tool = pathlib.Path(__file__).resolve().parents[1] / "tools/self_use_review.py"
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "input.json"
            command = [sys.executable, "-B", str(tool), "--input", str(path)]

            def run():
                return subprocess.run(command, capture_output=True, text=True, timeout=15)

            path.write_text(json.dumps(fixture()), encoding="utf-8")
            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], "DECLARATIONS_REVIEWED")
            for name, raw in (
                ("duplicate", b'{"a":1,"a":2}'),
                ("oversized", b" " * (core.MAX_BYTES + 1)),
                ("invalid", b"{"),
                ("deep", b"[" * 10000 + b"]" * 10000),
            ):
                with self.subTest(name=name):
                    path.write_bytes(raw)
                    result = run()
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "")
                    self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
