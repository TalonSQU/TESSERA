import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DocumentedExampleTests(unittest.TestCase):
    def check_example(self, name):
        content = (ROOT / 'references' / name).read_text(encoding='utf-8')
        blocks = re.findall(r'(?ms)^~~~json\n(.*?)\n~~~$', content)
        self.assertEqual(len(blocks), 2)
        for block, fixture in zip(blocks, ('contract.json', 'expect.json')):
            expected = json.loads((ROOT / 'tests' / 'fixtures' / fixture).read_text(encoding='utf-8'))
            self.assertEqual(json.loads(block), expected)

    def test_russian_example(self):
        self.check_example('EXAMPLE.md')

    def test_english_example(self):
        self.check_example('EXAMPLE.en.md')
