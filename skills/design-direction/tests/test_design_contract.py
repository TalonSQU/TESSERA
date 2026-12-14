import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import design_contract as d


class ContractTests(unittest.TestCase):
    def setUp(self):
        self.data = d.load(ROOT / 'tests/fixtures/contract.json')
        self.expected = d.load(ROOT / 'tests/fixtures/expect.json')

    def blocked(self, edit):
        edit(self.data)
        with self.assertRaises(d.ContractError):
            d.evaluate(self.data)

    def test_exact_contrast_bounds(self):
        self.assertAlmostEqual(d.contrast('#000000', '#FFFFFF'), 21)
        self.assertEqual(d.contrast('#777777', '#777777'), 1)
        self.assertLess(d.contrast('#777777', '#FFFFFF'), 4.5)
        self.assertGreater(d.contrast('#767676', '#FFFFFF'), 4.5)

    def test_both_themes(self):
        report = d.evaluate(self.data)
        self.assertEqual(report['status'], 'CONTRACT_VALIDATED')
        self.assertEqual(len(report['pairs']), 8)
        self.assertTrue(all(x['status'] == 'PASS' for x in report['pairs']))

    def test_no_false_completion(self):
        report = d.evaluate(self.data)
        for field in ('originality', 'source_authenticity', 'runtime_acceptance'):
            self.assertEqual(report[field], 'NOT_VERIFIED')
        self.assertFalse(report['release_authorized'])

    def test_stable_digest(self):
        report = d.evaluate(self.data)
        self.assertEqual(report, d.evaluate(json.loads(json.dumps(self.data, sort_keys=True))))
        self.data['decision'] += ' Revised rationale.'
        self.assertNotEqual(report['contract_sha256'], d.evaluate(self.data)['contract_sha256'])

    def test_color_failure(self):
        self.data['themes']['dark']['muted'] = self.data['themes']['dark']['background']
        self.assertEqual(d.evaluate(self.data)['status'], 'BLOCKED')
        with self.assertRaises(d.ContractError):
            d.css(self.data)

    def test_missing_theme(self):
        self.blocked(lambda x: x['themes'].pop('dark'))

    def test_missing_semantic_role(self):
        self.blocked(lambda x: x['themes']['light'].pop('focus'))

    def test_invalid_color(self):
        self.blocked(lambda x: x['themes']['light'].update(text='red; } body {display:none}'))

    def test_theme_injection(self):
        self.blocked(lambda x: x['required_themes'].append('a"]{}'))

    def test_invalid_selection(self):
        self.blocked(lambda x: x.update(selected='unknown'))

    def test_one_direction(self):
        self.blocked(lambda x: x['directions'].pop())

    def test_duplicate_direction(self):
        def edit(x):
            x['directions'][1] = {**copy.deepcopy(x['directions'][0]), 'id': 'duplicate'}
        self.blocked(edit)

    def test_duplicate_id(self):
        self.blocked(lambda x: x['directions'][1].update(id=x['selected']))

    def test_empty_rationale(self):
        self.blocked(lambda x: x['directions'][0].update(rationale=' '))

    def test_non_exact_source(self):
        self.blocked(lambda x: x['project'].update(snapshot='main'))

    def test_wrong_version_type(self):
        self.blocked(lambda x: x.update(schema_version=True))

    def test_no_gui_or_colors(self):
        self.data['project']['surface'] = 'CLI'
        self.data['project']['mode'] = 'LOCAL'
        self.data.update(color_applicability='NOT_APPLICABLE', color_reason='Plain monochrome machine output.',
                         themes={}, required_themes=[])
        report = d.evaluate(self.data)
        self.assertEqual(report['status'], 'CONTRACT_VALIDATED')
        self.assertEqual(report['pairs'], [])
        with self.assertRaises(d.ContractError):
            d.css(self.data)

    def test_applicable_no_colors_refused(self):
        self.blocked(lambda x: x.update(themes={}, required_themes=[]))

    def test_css_safe_and_deterministic(self):
        css = d.css(self.data)
        self.assertIn('[data-theme="dark"]', css)
        self.assertIn('--on-accent: #ffffff;', css)
        self.assertEqual(css.count('--'), 12)
        self.assertEqual(css, d.css(self.data))

    def test_bounded_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'contract.json'
            path.write_bytes(b' ' * (d.MAX_BYTES + 1))
            with self.assertRaises(d.ContractError):
                d.load(path)

    def test_duplicate_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'contract.json'
            path.write_text('{"a":1,"a":2}')
            with self.assertRaises(d.ContractError):
                d.load(path)

    def test_scope_is_separate_and_not_authority(self):
        self.assertEqual(d.evaluate(self.data)['scope_expectation']['status'], 'NOT_SUPPLIED')
        scope = d.evaluate(self.data, self.expected)['scope_expectation']
        self.assertEqual(scope['status'], 'MATCH_RECORDED')
        self.assertEqual(scope['authority'], 'NOT_VERIFIED')
        self.assertEqual(len(scope['expectation_sha256']), 64)

    def test_drop_theme_detected_against_expectation(self):
        self.data['themes'].pop('light')
        self.data['required_themes'].remove('light')
        self.assertEqual(d.evaluate(self.data)['status'], 'CONTRACT_VALIDATED')
        with self.assertRaisesRegex(d.ContractError, 'EXPECT_SCOPE_MISMATCH'):
            d.evaluate(self.data, self.expected)

    def test_n_a_override_detected_against_expectation(self):
        self.data.update(color_applicability='NOT_APPLICABLE', color_reason='Unverified exclusion',
                         themes={}, required_themes=[])
        with self.assertRaisesRegex(d.ContractError, 'EXPECT_SCOPE_MISMATCH'):
            d.evaluate(self.data, self.expected)

    def test_stale_snapshot_detected_against_expectation(self):
        self.data['project']['snapshot'] = '0' * 40
        with self.assertRaisesRegex(d.ContractError, 'EXPECT_SCOPE_MISMATCH'):
            d.evaluate(self.data, self.expected)

    def test_project_identity_scope_mismatch(self):
        for field, value in (('id','another-project'), ('mode','LOCAL'), ('surface','CLI')):
            with self.subTest(field=field):
                data = copy.deepcopy(self.data)
                data['project'][field] = value
                with self.assertRaisesRegex(d.ContractError, 'EXPECT_SCOPE_MISMATCH'):
                    d.evaluate(data, self.expected)

    def test_bad_expectation(self):
        for change in ({'schema_version': True}, {'required_themes': ['dark','dark']},
                       {'snapshot': 'main'}, {'required_themes': []}, {'project_id': 'a/b'},
                       {'authority': True}):
            with self.subTest(change=change), self.assertRaises(d.ContractError):
                d.evaluate(self.data, {**self.expected, **change})

    def test_css_scope_mismatch_blocked(self):
        with self.assertRaisesRegex(d.ContractError, 'EXPECT_SCOPE_MISMATCH'):
            d.css(self.data, {**self.expected, 'project_id': 'another-project'})

    def test_theme_order_is_not_scope_drift(self):
        expected = {**self.expected, 'required_themes': ['light', 'dark']}
        self.assertEqual(d.evaluate(self.data, expected)['scope_expectation']['status'], 'MATCH_RECORDED')

    def test_bound_cli_no_color(self):
        data = copy.deepcopy(self.data)
        data['project'].update(mode='LOCAL', surface='CLI')
        data.update(color_applicability='NOT_APPLICABLE', color_reason='Machine-readable output',
                    themes={}, required_themes=[])
        expected = {**self.expected, 'mode':'LOCAL', 'surface':'CLI',
                    'color_applicability':'NOT_APPLICABLE', 'required_themes':[]}
        report = d.evaluate(data, expected)
        self.assertEqual(report['scope_expectation']['status'], 'MATCH_RECORDED')
        self.assertEqual(report['pairs'], [])
        self.assertFalse(report['release_authorized'])
        with self.assertRaises(d.ContractError):
            d.css(data, expected)

    @unittest.skipUnless(hasattr(os, 'mkfifo'), 'FIFO unavailable')
    def test_fifo_refused_without_open(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'fifo'
            os.mkfifo(path)
            with self.assertRaisesRegex(d.ContractError, 'CONTRACT_FILE_TYPE'):
                d.load(path)

    def test_symlink_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'target'
            target.write_text('{}', encoding='utf-8')
            link = Path(folder) / 'link'
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest('Symlink unavailable')
            with self.assertRaisesRegex(d.ContractError, 'CONTRACT_FILE_TYPE'):
                d.load(link)

    def test_directory_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(d.ContractError, 'CONTRACT_FILE_TYPE'):
                d.load(Path(folder))

    def test_unknown_fields_refused(self):
        self.blocked(lambda x: x.update(approved=True))


if __name__ == '__main__':
    unittest.main()
