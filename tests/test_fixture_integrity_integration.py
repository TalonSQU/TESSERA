"""Cross-skill synthetic dogfood; no provider contact or write authority."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills' / 'project-audit' / 'scripts'))
sys.path.insert(0, str(ROOT / 'skills' / 'integration-operations' / 'scripts'))
from fixture_integrity import FixtureError, fingerprint, verify_cases
from mutation_recovery import review
from readback import Refusal

BASELINE_PIN = 'fec5adfd00ded5989e894dd7460b19874c2b791afb66417436a41633a73c336e'
CASES = [dict(id=name,path=path,replacement=value,reason=reason) for name,path,value,reason in (
    ('origin-pin',['origin_sha256'],'b'*64,'RECOVERY_ORIGIN_MISMATCH'),
    ('outcome',['observed','outcome'],'acknowledged','RECOVERY_ORIGIN_CHANGED'),
    ('attempt',['observed','attempted_at'],'2026-12-15T08:03:00Z','RECOVERY_ORIGIN_CHANGED'),
    ('recovery-length',['window','valid_until'],'2026-12-15T09:00:01Z','RECOVERY_WINDOW'),
    ('future-deployment',['observed','observations',0,'observed_at'],'2026-12-14T00:00:00Z','FUTURE_DEPLOYMENT'),
    ('old-observation',['observed','observations',0,'observed_at'],'2026-12-14T08:03:00Z','OBSERVATION_TIME'),
    ('wrong-target',['observed','observations',0,'target','worker'],'other','TARGET_MISMATCH'),
    ('wrong-source',['observed','observations',1,'source_sha256'],'b'*64,'SOURCE_MISMATCH'),
    ('changed-expectation',['expect','source_sha256'],'b'*64,'EXPECT_MISMATCH'))]


def baseline():
    return json.loads((ROOT / 'tests' / 'fixtures' / 'fixture-integrity-recovery.json').read_text(encoding='utf-8'))


def observe(x):
    try:
        out = review(x['expect'], x['origin'], x['observed'], x['window'], expected_origin_sha256=x['origin_sha256'])
    except Refusal as exc:
        return ('REFUSED', str(exc))
    if any(out[k] is not False for k in ('write_authorized', 'retry_authorized', 'rollback_authorized', 'production_verified')):
        raise AssertionError('unexpected authority')
    return ('ACCEPTED', out['status'])


class CrossSkillFixtureTests(unittest.TestCase):
    def test_exact_refusal_and_restore(self):
        data = baseline()
        report = verify_cases(data, CASES, observe, expected_baseline=('ACCEPTED', 'TARGET_STATE_RECORDED_REVIEW'), expected_sha256=BASELINE_PIN)
        self.assertEqual(report['negative_cases'], 9)
        self.assertEqual(report['positive_controls'], 10)
        self.assertEqual(report['oracle_calls'], 19)
        self.assertEqual(len(report['reason_counts']), 8)
        self.assertIs(report['write_authorized'], False)
        self.assertEqual(report['semantic_coverage'], 'NOT_VERIFIED')

    def test_corrupted_fixture_blocks_even_rehashed(self):
        data = baseline()
        data['observed']['observations'][1]['source_sha256'] = 'e'*64
        for anchor, code in ((BASELINE_PIN, 'FIXTURE_PIN_MISMATCH'), (fingerprint(data), 'FIXTURE_BASELINE_REFUSED')):
            with self.subTest(code=code), self.assertRaisesRegex(FixtureError, '^'+code+'$'):
                verify_cases(data, CASES, observe, expected_baseline=('ACCEPTED', 'TARGET_STATE_RECORDED_REVIEW'), expected_sha256=anchor)


if __name__ == '__main__':
    unittest.main()
