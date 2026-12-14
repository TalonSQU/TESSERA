import copy
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from fixture_integrity import FixtureError, fingerprint, verify_cases

BASE = {'status':'completed','run_number':1,'attempt':1,'state':'ready','conclusion':'success'}
CASES = [dict(id=k,path=[k],replacement=v,reason=r) for k,v,r in (
    ('status','queued','STATUS'),('run_number',2,'RUN'),('attempt',2,'ATTEMPT'),
    ('state','unknown','STATE'),('conclusion','failure','CONCLUSION'))]


def oracle(row):
    for k,reason in [('status','STATUS'),('run_number','RUN'),('attempt','ATTEMPT'),('state','STATE'),('conclusion','CONCLUSION')]:
        if row[k] != BASE[k]: return ('REFUSED',reason)
    return ('ACCEPTED','READY')


class IntegrityTests(unittest.TestCase):
    def run_cases(self, base=None, cases=None, observe=oracle, pin=None, expected=('ACCEPTED','READY')):
        base=copy.deepcopy(BASE) if base is None else base
        cases=copy.deepcopy(CASES) if cases is None else cases
        return verify_cases(base,cases,observe,expected_baseline=expected,expected_sha256=fingerprint(base) if pin is None else pin)
    def reject(self, code, **kw):
        with self.assertRaisesRegex(FixtureError,'^'+code+'$'): self.run_cases(**kw)
    def test_exact_five_independent_conditions(self):
        r=self.run_cases();self.assertEqual(r['negative_cases'],5);self.assertEqual(r['positive_controls'],6);self.assertEqual(r['oracle_calls'],11);self.assertEqual(len(r['reason_counts']),5);self.assertFalse(r['write_authorized'])
    def test_corrupt_baseline_detected_even_rehashed(self):
        b={**BASE,'run_number':3}; self.reject('FIXTURE_BASELINE_REFUSED',base=b)
    def test_original_pin_detects_change(self):
        self.reject('FIXTURE_PIN_MISMATCH',base={**BASE,'attempt':2},pin=fingerprint(BASE))
    def test_all_refusals_do_not_pass(self):
        self.reject('FIXTURE_BASELINE_REFUSED',observe=lambda x:('REFUSED','UNRELATED'))
    def test_wrong_specific_reason(self):
        self.reject('FIXTURE_NEGATIVE_MISMATCH',observe=lambda x:('ACCEPTED','READY') if x==BASE else ('REFUSED','UNRELATED'))
    def test_false_accept(self):
        self.reject('FIXTURE_NEGATIVE_MISMATCH',observe=lambda x:('ACCEPTED','READY'))
    def test_restored_baseline_must_work(self):
        calls=[]
        def stateful(x):
            calls.append(1)
            return ('REFUSED','CONTAMINATED') if len(calls)>2 else oracle(x)
        self.reject('FIXTURE_RESTORE_REFUSED',observe=stateful)
    def test_callback_mutates(self):
        def mutate(x):
            x['attempt']=99
            return ('ACCEPTED','READY')
        self.reject('FIXTURE_OBSERVER_MUTATED',observe=mutate)
    def test_callback_mutates_original(self):
        b=copy.deepcopy(BASE)
        def mutate(x):
            b['attempt']=9;return oracle(x)
        self.reject('FIXTURE_BASELINE_CHANGED',base=b,observe=mutate)
    def test_unexpected_error_not_a_refusal(self):
        def boom(x):raise RuntimeError('OTHER')
        with self.assertRaisesRegex(RuntimeError,'OTHER'):self.run_cases(observe=boom)
    def test_bad_path(self):
        c=copy.deepcopy(CASES);c[0]['path']=['missing'];self.reject('FIXTURE_PATH',cases=c)
    def test_noop(self):
        c=copy.deepcopy(CASES);c[0]['replacement']='completed';self.reject('FIXTURE_NO_CHANGE',cases=c)
    def test_duplicate_case(self):
        c=copy.deepcopy(CASES);c.append(copy.deepcopy(c[0]));self.reject('FIXTURE_CASE_ID',cases=c)
    def test_duplicate_mutation(self):
        c=copy.deepcopy(CASES);c.append({**copy.deepcopy(c[0]),'id':'duplicate'});self.reject('FIXTURE_DUPLICATE_MUTATION',cases=c)
    def test_bool_distinct_from_int(self):
        c=[dict(id='type',path=['attempt'],replacement=True,reason='TYPE')]
        def obs(x):return ('REFUSED','TYPE') if type(x['attempt']) is bool else ('ACCEPTED','READY')
        self.assertEqual(self.run_cases(cases=c,observe=obs)['negative_cases'],1)
    def test_alias_fixture_refused(self):
        shared=[]
        with self.assertRaisesRegex(FixtureError,'FIXTURE_ALIAS'):fingerprint({'a':shared,'b':shared})
    def test_invalid_reason(self):
        c=copy.deepcopy(CASES);c[0]['reason']='.*';self.reject('FIXTURE_REASON',cases=c)
    def test_invalid_baseline_expectation(self):self.reject('FIXTURE_BASELINE_EXPECTATION',expected=('REFUSED','RUN'))
    def test_bad_oracle_format(self):self.reject('FIXTURE_ORACLE_FORMAT',observe=lambda x:('ACCEPTED',{}))
    def test_nested_list_index(self):
        b={'rows':[{'attempt':1}]};c=[dict(id='nested',path=['rows',0,'attempt'],replacement=2,reason='ATTEMPT')]
        def obs(x):return ('ACCEPTED','READY') if x==b else ('REFUSED','ATTEMPT')
        self.assertEqual(self.run_cases(base=b,cases=c,observe=obs)['negative_cases'],1)
    def test_oversized_cases(self):self.reject('FIXTURE_CASES',cases=[{}]*129)
    def test_no_raw_fixture_in_output(self):
        r=self.run_cases();self.assertNotIn('replacement',str(r));self.assertNotIn('queued',str(r))

if __name__=='__main__':unittest.main()
