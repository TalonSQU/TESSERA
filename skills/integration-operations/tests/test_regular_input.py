import os
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from readback import load, Refusal
from bound_readback import load_regular

class RegularInputTests(unittest.TestCase):
    def test_shared_loader(self):
        self.assertIs(load, load_regular)

    def test_directory_refused(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(Refusal):
                load(d)

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO unavailable")
    def test_fifo_refused_without_open(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "fifo"
            os.mkfifo(p)
            with self.assertRaises(Refusal):
                load(p)

    def test_empty_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "empty"
            p.touch()
            with self.assertRaises(Refusal):
                load(p)
