import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from inventory import inventory
from coverage_ledger import LedgerError
import coverage_ledger
from local_coverage_bytes import read_verify, safe_path


def ledger_for(root):
    raw = (root / 'example.py').read_bytes()
    inv = inventory(root)
    return {'schema_version': 1, 'inventory': inv, 'inventory_sha256': inv['metadata_sha256'],
            'reviews': [{'path': 'example.py', 'kind': 'CONTENT_REVIEW', 'reason': None,
                         'content_sha256': hashlib.sha256(raw).hexdigest(),
                         'evidence_sha256': hashlib.sha256(b'review').hexdigest()}]}


class LocalCoverageTests(unittest.TestCase):
    def test_explicit_scope_matches_without_exposing_bytes_or_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'example.py').write_bytes(b'private content')
            result = read_verify(root, ledger_for(root), ['example.py'])
            self.assertEqual(result['status'], 'BYTES_MATCH')
            self.assertEqual(result['local_read'], 'DECLARED_PATHS_ONLY')
            self.assertNotIn('example.py', json.dumps(result))
            self.assertNotIn('private content', json.dumps(result))

    def test_scope_and_changed_content_block(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'example.py').write_bytes(b'abc')
            ledger = ledger_for(root)
            for allowed in ([], ['example.py', 'other'], ['example.py', 'example.py'], ['../example.py']):
                with self.assertRaises(LedgerError):
                    read_verify(root, ledger, allowed)
            (root / 'example.py').write_bytes(b'xyz')
            with self.assertRaises(LedgerError):
                read_verify(root, ledger, ['example.py'])

    def test_cli_rejects_duplicate_keys_without_disclosure(self):
        run = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'local_coverage_bytes.py'),
                              '--root', '.'], input=b'{"ledger":1,"ledger":2,"allowed_paths":[]}',
                             capture_output=True, timeout=10)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)['reason'], 'DUPLICATE_KEY')
        self.assertEqual(run.stderr, b'')

    def test_reserved_paths_and_hardlinks_are_rejected(self):
        for path in ('../x', '.git/config', 'node_modules/x', 'NUL.txt', 'x/COM1', 'a:stream'):
            self.assertFalse(safe_path(path))
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'example.py').write_bytes(b'abc')
            ledger = ledger_for(root)
            try:
                os.link(root / 'example.py', root / 'alias')
            except OSError:
                self.skipTest('hardlinks unavailable')
            with self.assertRaisesRegex(LedgerError, 'LOCAL_FILE_CHANGED'):
                read_verify(root, ledger, ['example.py'])

    def test_incomplete_ledger_never_reads_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'example.py').write_bytes(b'abc')
            ledger = ledger_for(root)
            ledger['reviews'] = []
            with self.assertRaisesRegex(LedgerError, 'LOCAL_LEDGER_INCOMPLETE'):
                read_verify(root, ledger, [])

    def test_equal_size_and_timestamp_do_not_bypass_digest(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / 'example.py'
            path.write_bytes(b'abc')
            ledger = ledger_for(root)
            info = path.stat()
            path.write_bytes(b'xyz')
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
            with self.assertRaisesRegex(LedgerError, 'CONTENT_MISMATCH'):
                read_verify(root, ledger, ['example.py'])

    def test_case_aliases_are_rejected_before_reading(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'example.py').write_bytes(b'abc')
            ledger = ledger_for(root)
            inv = ledger['inventory']
            inv['files'].append({**inv['files'][0], 'path': 'EXAMPLE.py'})
            inv['regular_files'] += 1
            inv['regular_file_bytes'] += 3
            ledger['reviews'].append({**ledger['reviews'][0], 'path': 'EXAMPLE.py'})
            witness = coverage_ledger.metadata_digest(coverage_ledger.inventory_payload(inv))
            inv['metadata_sha256'] = ledger['inventory_sha256'] = witness
            with self.assertRaisesRegex(LedgerError, 'LOCAL_SCOPE_MISMATCH'):
                read_verify(root, ledger, ['example.py', 'EXAMPLE.py'])


if __name__ == '__main__':
    unittest.main()
