"""Regression controls for migrated record-only FlowParity contract."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import flow_parity as fp


class MigrationControls(unittest.TestCase):
    def setUp(self):
        self.doc = fp.load(ROOT / 'tests' / 'demo.json')

    def test_orphan_test_refused(self):
        self.doc['tests'].append(dict(id='TEST-002', flow_id='FLOW-001', status='passed', evidence_ids=['EV-001']))
        self.assertIn('missing reciprocal flow link', ' '.join(fp.validate(self.doc)))
        with self.assertRaises(fp.ManifestError):
            fp.evaluate(self.doc)

    def test_unrelated_evidence_blocks_must(self):
        self.doc['evidence'].append(dict(id='EV-002', kind='manual', locator='fixture', summary='unrelated'))
        self.doc['features'][0]['evidence_ids'] = ['EV-002']
        self.assertEqual(fp.validate(self.doc), [])
        self.assertFalse(fp.evaluate(self.doc)['recorded_gate_pass'])
        self.assertIn('no linked passed-test evidence', ' '.join(fp.evaluate(self.doc)['blockers']))

    def test_different_flow_evidence_not_credited(self):
        self.doc['evidence'].append(dict(id='EV-002', kind='test', locator='fixture', summary='other flow'))
        self.doc['features'][0]['evidence_ids'] = ['EV-002']
        self.doc['flows'].append(dict(id='FLOW-002', title='other', expected='other', steps=['step'], feature_ids=['FEAT-002'], test_ids=['TEST-002']))
        self.doc['tests'].append(dict(id='TEST-002', flow_id='FLOW-002', status='passed', evidence_ids=['EV-002']))
        self.assertEqual(fp.validate(self.doc), [])
        self.assertFalse(fp.evaluate(self.doc)['recorded_gate_pass'])

    def test_two_features_need_individual_recorded_links(self):
        self.doc['features'][1].update(priority='must', status='verified', evidence_ids=['EV-002'])
        self.doc['flows'][0]['feature_ids'].append('FEAT-002')
        self.doc['evidence'].append(dict(id='EV-002', kind='test', locator='fixture', summary='second'))
        self.assertFalse(fp.evaluate(self.doc)['recorded_gate_pass'])
        self.doc['tests'][0]['evidence_ids'].append('EV-002')
        self.assertTrue(fp.evaluate(self.doc)['recorded_gate_pass'])

    def test_no_authority_even_if_recorded_gate_passes(self):
        out = fp.evaluate(self.doc)
        self.assertTrue(out['recorded_gate_pass'])
        self.assertFalse(out['release_authorized'])
        self.assertEqual(out['execution'], 'NOT_RUN')
        self.assertEqual(out['evidence_authenticity'], 'NOT_VERIFIED')

    def test_nonreciprocal_cross_flow(self):
        self.doc['flows'].append(dict(id='FLOW-002', title='other', expected='other', steps=['step'], feature_ids=['FEAT-002'], test_ids=['TEST-001']))
        self.assertIn('points to another flow', ' '.join(fp.validate(self.doc)))

    def test_invalid_input_evaluation_fails_closed(self):
        for doc in (None, {}, {'schema_version': True}):
            with self.subTest(doc=doc), self.assertRaises(fp.ManifestError):
                fp.evaluate(doc)

    def test_oversize_links_and_steps_refused(self):
        for row, key, item in ((self.doc['flows'][0], 'steps', 'step'), (self.doc['features'][0], 'evidence_ids', 'EV-001')):
            with self.subTest(key=key):
                old = row[key]; row[key] = [item] * (fp.MAX_LINKS + 1)
                self.assertTrue(fp.validate(self.doc)); row[key] = old

    def test_bounded_read_even_if_size_metadata_underreports(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'fixture.json'
            path.write_bytes(b' ' * (fp.MAX_BYTES + 1))
            actual = os.fstat
            class Size:
                def __init__(self, fd):
                    self.st_mode = actual(fd).st_mode
                    self.st_size = 1
            with patch.object(fp.os, 'fstat', side_effect=Size):
                with self.assertRaisesRegex(fp.ManifestError, '1 MiB'):
                    fp.load(path)

    def test_deep_json_and_duplicate_keys_redacted(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'fixture.json'
            for raw in (b'[' * 5000 + b']' * 5000, b'{"PRIVATE_FIXTURE":1,"PRIVATE_FIXTURE":2}'):
                path.write_bytes(raw)
                with self.assertRaises(fp.ManifestError) as exc:
                    fp.load(path)
                self.assertNotIn('PRIVATE_FIXTURE', str(exc.exception))

    def test_structural_depth_ignores_escaped_quoted_delimiters(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'fixture.json'
            self.doc['reference']['notes'] = '[{' * 100 + '\"' + ']} ' * 100
            path.write_text(json.dumps(self.doc), encoding='utf-8')
            self.assertEqual(fp.load(path), self.doc)
            self.assertEqual(fp.validate(fp.load(path)), [])

    def test_surrogate_title_refused(self):
        self.doc['project'] = chr(0xD800)
        self.assertIn('project:', ' '.join(fp.validate(self.doc)))

    def test_unknown_reference_does_not_echo_value(self):
        self.doc['features'][0]['source_ids'] = ['PRIVATE_FIXTURE']
        self.assertIn('unknown reference', ' '.join(fp.validate(self.doc)))
        self.assertNotIn('PRIVATE_FIXTURE', ' '.join(fp.validate(self.doc)))

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'POSIX FIFO behavior')
    def test_special_file_refused_without_blocking(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'fixture.fifo'
            os.mkfifo(path)
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts' / 'flow_parity.py'), 'validate', str(path)], capture_output=True, timeout=5)
            self.assertEqual(result.returncode, 2)
            self.assertIn(b'ordinary file', result.stderr)


if __name__ == '__main__':
    unittest.main()
