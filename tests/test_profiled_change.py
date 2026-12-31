"""Profile-aware comparisons must validate both supplied ceilings."""
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
sys.path.insert(0, str(ROOT / 'tests'))
from test_profiled_components import example
from plan_component_change import compare
from plan_release_manager import CompositionError


class ProfiledChangeTests(unittest.TestCase):
    def test_expanded_ceiling_is_reported_without_authority(self):
        before = example()
        after = copy.deepcopy(before)
        after['profile']['profiles']['readonly']['allow'].append('write')
        after['profile']['profiles']['readonly']['deny'].remove('write')
        result = compare({'schema_version': 1, 'before': before, 'after': after})
        self.assertEqual(result['capabilities_added'], ['write'])
        self.assertEqual(result['capabilities_removed'], [])
        self.assertTrue(result['profile_review_required'])
        self.assertFalse(result['authorization_granted'])
        self.assertEqual(result['review_order'], [])

    def test_denied_requirement_blocks_either_side(self):
        for side in ('before', 'after'):
            data = {'schema_version': 1, 'before': example(), 'after': example()}
            data[side]['components']['contracts']['audit']['requires'] = ['write']
            with self.assertRaisesRegex(CompositionError, 'CAPABILITY_DENIED'):
                compare(data)

    def test_removed_capability_and_unchanged_profile(self):
        after = example()
        before = copy.deepcopy(after)
        before['profile']['profiles']['readonly']['allow'].append('write')
        before['profile']['profiles']['readonly']['deny'].remove('write')
        result = compare({'schema_version': 1, 'before': before, 'after': after})
        self.assertEqual(result['capabilities_removed'], ['write'])
        unchanged = compare({'schema_version': 1, 'before': after, 'after': after})
        self.assertFalse(unchanged['profile_review_required'])

    def test_mixed_and_injected_ceilings_are_rejected(self):
        data = {'schema_version': 1, 'before': example(), 'after': example()}
        data['after']['components']['host_capabilities'] = ['inspect', 'write']
        with self.assertRaises(CompositionError):
            compare(data)
        data = {'schema_version': 1, 'before': example(), 'after': example()['components']}
        with self.assertRaises(CompositionError):
            compare(data)


if __name__ == '__main__':
    unittest.main()
