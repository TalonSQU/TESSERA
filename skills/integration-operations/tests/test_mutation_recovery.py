"""Synthetic recovery controls; no provider contact, secrets or writes."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_bound_readback import fixture, PREV, OLD_V, START, ATTEMPT, END, OBS
from readback import Refusal, fingerprint, reconcile
from bound_readback import evaluate
from mutation_recovery import review

LATER='2026-12-15T08:03:00Z'
WINDOW={'valid_from':'2026-12-15T08:00:00Z','valid_until':'2026-12-15T09:00:00Z'}


def pair(profile='cloudflare-deployment', outcome='ambiguous'):
    e, r = fixture(profile)
    r['outcome']=outcome
    if outcome=='not-attempted': r['attempted_at']=None
    origin=copy.deepcopy(r); origin['observations']=[]
    r['as_of']=LATER
    for row in r['observations']: row['observed_at']=LATER
    return e, origin, r, dict(WINDOW)


class RecoveryTests(unittest.TestCase):
    def run_review(self, data, anchor=None):
        e,o,r,w=data
        before=copy.deepcopy(data)
        out=review(e,o,r,w,expected_origin_sha256=fingerprint(o) if anchor is None else anchor)
        self.assertEqual(data,before)
        for k in ('write_authorized','retry_authorized','rollback_authorized','production_verified','original_write_window_extended'):
            self.assertIs(out[k],False)
        for k in ('dispatch_proof','acknowledgement_authority','readback_authority','write_attribution','owner_acceptance','durable_claim','source_authenticity','freshness_authority'):
            self.assertEqual(out[k],'NOT_VERIFIED')
        return out
    def test_cf_recovery_after_write_window_expired(self):
        data=pair();out=self.run_review(data)
        self.assertEqual(out['dispatch_state'],'WRITE_MAY_HAVE_OCCURRED')
        self.assertEqual(out['original_readback'],'READBACK_REQUIRED')
        self.assertEqual(out['readback_state'],'TARGET_STATE_RECORDED')
        self.assertEqual(out['next_action'],'INDEPENDENT_OWNER_REVIEW')
        self.assertEqual(out['origin_sha256'],fingerprint(data[1]))
    def test_tg_recovery_after_expiry(self):
        self.assertEqual(self.run_review(pair('telegram-webhook'))['readback_state'],'TARGET_STATE_RECORDED')
    def test_previous_state_not_proof_no_write(self):
        d=pair();e,o,r,w=d
        for row in r['observations']:row['response']=copy.deepcopy(e['previous'])
        out=self.run_review(d);self.assertEqual(out['dispatch_state'],'WRITE_MAY_HAVE_OCCURRED')
        self.assertEqual(out['readback_state'],'PREVIOUS_STATE_RECORDED_REVIEW')
    def test_rejected_after_attempt_remains_uncertain(self):
        self.assertEqual(self.run_review(pair(outcome='rejected'))['dispatch_state'],'WRITE_MAY_HAVE_OCCURRED')
    def test_ack_only_recorded(self):
        self.assertEqual(self.run_review(pair(outcome='acknowledged'))['dispatch_state'],'ACKNOWLEDGED_RECORDED')
    def test_no_attempt_only_recorded(self):
        self.assertEqual(self.run_review(pair(outcome='not-attempted'))['dispatch_state'],'NO_DISPATCH_RECORDED')
    def test_immutable_outcome(self):
        d=pair();d[2]['outcome']='acknowledged'
        with self.assertRaisesRegex(Refusal,'RECOVERY_ORIGIN_CHANGED'):self.run_review(d)
    def test_immutable_attempt(self):
        d=pair();d[2]['attempted_at']=START
        with self.assertRaisesRegex(Refusal,'RECOVERY_ORIGIN_CHANGED'):self.run_review(d)
    def test_origin_anchor(self):
        with self.assertRaisesRegex(Refusal,'RECOVERY_ORIGIN_MISMATCH'):self.run_review(pair(),'b'*64)
    def test_changed_expectation(self):
        d=pair();d[0]['source_sha256']='b'*64
        with self.assertRaisesRegex(Refusal,'EXPECT_MISMATCH'):self.run_review(d)
    def test_origin_attempt_after_expiry(self):
        d=pair();d[1]['attempted_at']=LATER;d[2]['attempted_at']=LATER
        with self.assertRaisesRegex(Refusal,'ATTEMPT_TIME'):self.run_review(d)
    def test_recovery_not_later(self):
        d=pair();d[3]['valid_from']=OBS
        with self.assertRaisesRegex(Refusal,'RECOVERY_NOT_LATER'):self.run_review(d)
    def test_recovery_window_too_long(self):
        d=pair();d[3]['valid_until']='2026-12-15T09:00:01Z'
        with self.assertRaisesRegex(Refusal,'RECOVERY_WINDOW'):self.run_review(d)
    def test_outside_recovery_window(self):
        d=pair();d[2]['as_of']='2026-12-15T09:00:01Z'
        with self.assertRaisesRegex(Refusal,'RECOVERY_WINDOW'):self.run_review(d)
    def test_old_observation_cannot_be_replayed(self):
        d=pair();d[2]['observations'][0]['observed_at']=OBS
        with self.assertRaisesRegex(Refusal,'OBSERVATION_TIME'):self.run_review(d)
    def test_wrong_target(self):
        d=pair();d[2]['observations'][0]['target']['worker']='other'
        with self.assertRaisesRegex(Refusal,'TARGET_MISMATCH'):self.run_review(d)
    def test_wrong_source(self):
        d=pair();d[2]['observations'][1]['source_sha256']='b'*64
        with self.assertRaisesRegex(Refusal,'SOURCE_MISMATCH'):self.run_review(d)
    def test_partial(self):
        d=pair();d[2]['observations'].pop()
        self.assertEqual(self.run_review(d)['readback_state'],'READBACK_REQUIRED')
    def test_conflicting(self):
        d=pair();d[2]['observations'][1]['response']['id']=PREV
        self.assertEqual(self.run_review(d)['readback_state'],'CONFLICTING_READBACK')
    def test_error_history(self):
        d=pair('telegram-webhook');d[2]['observations'][0]['response']['webhook_info']['last_error_date']=100
        self.assertEqual(self.run_review(d)['readback_state'],'ERROR_HISTORY_REVIEW')
    def test_unchanged_original_api_still_rejects_late(self):
        e,o,r,w=pair()
        with self.assertRaisesRegex(Refusal,'STALE_WINDOW'):evaluate(e,r)
    def test_no_io_in_review(self):
        with patch('urllib.request.urlopen',side_effect=AssertionError('network')),patch('builtins.open',side_effect=AssertionError('file')):
            self.run_review(pair())
    def test_direct_late_result_has_explicit_read_window(self):
        e,o,r,w=pair();out=evaluate(e,r,recovery_window=w)
        self.assertEqual(out['observation_window_kind'],'RECOVERY_READ_ONLY')
        self.assertEqual(out['recovery_window_sha256'],fingerprint(w))
        self.assertIs(out['original_write_window_extended'],False)
        self.assertIs(out['write_authorized'],False)
        self.assertNotIn('observation_window_kind',evaluate(e,o))
    def test_direct_late_window_cannot_move_attempt(self):
        e,o,r,w=pair();r['attempted_at']=LATER
        with self.assertRaisesRegex(Refusal,'ATTEMPT_TIME'):evaluate(e,r,recovery_window=w)
    def test_repeated_readback_deterministic_not_ticket(self):
        data=pair();one=self.run_review(data);two=self.run_review(data)
        self.assertEqual(one,two)
        self.assertNotIn('ticket',one)
    def test_initial_conflict_preserved(self):
        data=pair();e,o,r,w=data
        _,prior=fixture('cloudflare-deployment');o['observations']=prior['observations']
        o['observations'][1]['response']['id']=PREV
        out=self.run_review(data)
        self.assertEqual(out['original_readback'],'CONFLICTING_READBACK')
        self.assertEqual(out['readback_state'],'TARGET_STATE_RECORDED')
    def test_origin_complete_target_does_not_authorize_later_previous(self):
        data=pair();e,o,r,w=data
        _,prior=fixture('cloudflare-deployment');o['observations']=prior['observations']
        for row in r['observations']:row['response']=copy.deepcopy(e['previous'])
        out=self.run_review(data)
        self.assertEqual(out['original_readback'],'TARGET_STATE_RECORDED')
        self.assertEqual(out['readback_state'],'PREVIOUS_STATE_RECORDED_REVIEW')
    def test_no_raw_provider_fields_in_output(self):
        e,o,r,w=pair('telegram-webhook');output=json.dumps(self.run_review((e,o,r,w)))
        self.assertNotIn(e['desired']['url'],output)
        self.assertNotIn('attempted_at',output)
    def test_origin_pin_cannot_be_substituted(self):
        d=pair();anchor=fingerprint(d[1]);d[1]['outcome']='acknowledged';d[2]['outcome']='acknowledged'
        with self.assertRaisesRegex(Refusal,'RECOVERY_ORIGIN_MISMATCH'):self.run_review(d,anchor)
    def test_cli_target_never_success_exit(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);e,o,r,w=pair();args=[]
            for k,data in zip(('expect','origin','observed','window'),(e,o,r,w)):
                p=root/(k+'.json');p.write_text(json.dumps(data),encoding='utf-8');args.extend(('--'+k,str(p)))
            args.extend(('--origin-sha256',fingerprint(o)))
            cli=[sys.executable,'-B',str(Path(__file__).resolve().parents[1]/'scripts'/'mutation_recovery.py')]
            result=subprocess.run(cli+args,capture_output=True,encoding='utf-8',timeout=5)
            self.assertEqual(result.returncode,3,result.stderr)
            self.assertEqual(json.loads(result.stdout)['readback_state'],'TARGET_STATE_RECORDED')
            args[-1]='b'*64
            result=subprocess.run(cli+args,capture_output=True,encoding='utf-8',timeout=5)
            self.assertEqual(result.returncode,2,result.stderr);self.assertEqual(result.stdout,'')
            self.assertEqual(result.stderr.strip(),'RECOVERY_ORIGIN_MISMATCH')

if __name__=='__main__': unittest.main()
