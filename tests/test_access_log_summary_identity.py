import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import access_log_summary as logs


LINE = b'127.0.0.1 - - [30/Dec/2026:00:00:00 +0000] "GET /private HTTP/1.1" 200 7\n'


class LogIdentityTests(unittest.TestCase):
    def test_replacement_between_check_and_open_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'access.log'
            replacement = Path(temporary) / 'replacement.log'
            path.write_bytes(LINE)
            replacement.write_bytes(LINE + LINE)
            original_open, original_os_open = Path.open, os.open
            replaced = False

            def replace_once(candidate):
                nonlocal replaced
                if not replaced and os.fspath(candidate) == str(path):
                    os.replace(replacement, path)
                    replaced = True

            def open_path(candidate, *args, **kwargs):
                replace_once(candidate)
                return original_open(candidate, *args, **kwargs)

            def open_fd(candidate, *args, **kwargs):
                replace_once(candidate)
                return original_os_open(candidate, *args, **kwargs)

            with patch.object(Path, 'open', open_path), patch.object(os, 'open', open_fd):
                with self.assertRaises((ValueError, OSError)):
                    logs.summarize(path)
            self.assertTrue(replaced)

    def test_changed_open_file_is_rejected_after_read(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / 'access.log'
            path.write_bytes(LINE)
            original_fstat = os.fstat
            calls = 0

            def changed_fstat(fd):
                nonlocal calls
                info = original_fstat(fd)
                calls += 1
                if calls == 2:
                    return SimpleNamespace(st_dev=info.st_dev, st_ino=info.st_ino,
                        st_mode=info.st_mode, st_nlink=info.st_nlink,
                        st_size=info.st_size + 1, st_mtime_ns=info.st_mtime_ns)
                return info

            with patch.object(os, 'fstat', changed_fstat):
                with self.assertRaisesRegex(ValueError, 'file changed'):
                    logs.summarize(path)
            self.assertEqual(calls, 2)

    def test_hardlinked_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            original = Path(temporary) / 'original.log'
            linked = Path(temporary) / 'access.log'
            original.write_bytes(LINE)
            try:
                os.link(original, linked)
            except OSError as exc:
                self.skipTest(f'hard links unavailable: {exc}')
            with self.assertRaises(ValueError):
                logs.summarize(linked)


if __name__ == '__main__':
    unittest.main()
