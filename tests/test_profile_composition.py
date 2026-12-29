import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from plan_profile_composition import compose, CompositionError
from plan_component_dependencies import resolve
from test_component_dependencies import fixture


def example():
    return {'schema_version': 1, 'host_capabilities': ['inspect', 'network', 'write'],
            'selected': ['offline', 'readonly'], 'profiles': {
                'offline': {'allow': ['inspect', 'write'], 'deny': ['network'], 'requires': ['inspect'], 'conflicts_with': []},
                'readonly': {'allow': ['inspect', 'network'], 'deny': ['write'], 'requires': [], 'conflicts_with': []}}}


class ProfileCompositionTests(unittest.TestCase):
    def test_intersection_and_explicit_denials(self):
        result = compose(example())
        self.assertEqual(result['effective_capabilities'], ['inspect'])
        self.assertFalse(result['authorization_granted'])
        self.assertEqual(result['execution'], 'NOT_RUN')

    def test_host_ceiling_and_required_capability(self):
        data = example()
        data['host_capabilities'].remove('inspect')
        with self.assertRaisesRegex(CompositionError, 'CAPABILITY_DENIED'):
            compose(data)

    def test_composed_ceiling_limits_dependency_plan(self):
        data = example()
        data['profiles']['readonly']['allow'].append('review')
        data['profiles']['offline']['allow'].append('review')
        data['host_capabilities'].append('review')
        plan = fixture()
        plan['host_capabilities'] = compose(data)['effective_capabilities']
        self.assertEqual(len(resolve(plan)['components']), 3)
        data['profiles']['readonly']['deny'].append('review')
        plan['host_capabilities'] = compose(data)['effective_capabilities']
        with self.assertRaisesRegex(CompositionError, 'CAPABILITY_DENIED'):
            resolve(plan)

    def test_allow_cannot_expand_host_and_order_is_irrelevant(self):
        data = example()
        data['profiles']['offline']['allow'].append('publish')
        first = compose(data)
        data['selected'].reverse()
        self.assertEqual(first, compose(data))
        self.assertNotIn('publish', first['effective_capabilities'])

    def test_conflicts_and_unknown_profiles(self):
        data = example()
        data['profiles']['readonly']['conflicts_with'] = ['offline']
        with self.assertRaisesRegex(CompositionError, 'PROFILE_CONFLICT'):
            compose(data)
        data['selected'].append('missing')
        with self.assertRaisesRegex(CompositionError, 'PROFILE_UNKNOWN'):
            compose(data)

    def test_duplicate_selection_and_unselected_invalid_declaration(self):
        data = example()
        data['selected'].append('offline')
        with self.assertRaisesRegex(CompositionError, 'NAMES_DUPLICATE'):
            compose(data)
        data = example()
        data['profiles']['unused'] = {'allow': [], 'deny': [], 'requires': [], 'conflicts_with': ['missing']}
        with self.assertRaisesRegex(CompositionError, 'PROFILE_UNKNOWN'):
            compose(data)

    def test_cli_rejects_duplicate_keys(self):
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'tools/plan_profile_composition.py')],
                             input='{"schema_version":1,"schema_version":1}', text=True, capture_output=True)
        self.assertEqual(run.returncode, 2)
        self.assertEqual(json.loads(run.stdout)['reason'], 'DUPLICATE_KEY')
