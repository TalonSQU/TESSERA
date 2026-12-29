"""Version boundary and automatic public CI review; no network or publication."""
import copy
import unittest
from unittest.mock import Mock
from core import release_ci as c
from test_current_ci import expected, observation, job_payload, make, REPO, HEAD, RUN, TAG


def verify(e, run, jobs, after=None, *, version):
    profile=c.catalog_job_profile(version)
    responses=[run,jobs]+([copy.deepcopy(run) if after is None else after] if profile in c.STRICT_PROFILES else [])
    transport=Mock(side_effect=responses)
    result=c.verify_github_ci(e['repository'],e['run_id'],e['commit_sha'],request_json=transport,job_profile=profile)
    return result,transport


class VersionedTests(unittest.TestCase):
    def test_snapshot_boundary_and_exact_jobs(self):
        self.assertEqual(c.catalog_job_profile('0.2.5'), 'sharded')
        self.assertEqual(c.catalog_job_profile('0.2.6'), 'sharded_snapshot')
        self.assertEqual(c.catalog_job_profile('0.2.31'), 'sharded_snapshot')
        # Historical run shape with synthetic job IDs.
        e,r,j,a=make(expected(event='push', run=52271581649,
                            sha='90f5a9ba290d9a73524848c8432e98af095d1c53'))
        j['jobs'].append(dict(j['jobs'][0], id=99, name='history_ref_snapshot'))
        j['total_count']=len(j['jobs'])
        result,t=verify(e,r,j,a,version='0.2.6')
        self.assertEqual(result['ci_status'],'PASS',result)
        self.assertEqual(t.call_count,3)
        self.assertEqual(verify(e,r,j,a,version='0.2.5')[0]['ci_status'],'BLOCKED')
        j['jobs'].pop(); j['total_count']-=1
        self.assertEqual(verify(e,r,j,a,version='0.2.6')[0]['ci_status'],'BLOCKED')

    def test_snapshot_rejects_failed_or_duplicate_jobs(self):
        e,r,j,a=make(expected(event='push'))
        snapshot=dict(j['jobs'][0], id=99, name='history_ref_snapshot')
        j['jobs'].append(snapshot); j['total_count']+=1
        snapshot['conclusion']='failure'
        self.assertEqual(verify(e,r,j,a,version='0.2.6')[0]['ci_status'],'BLOCKED')
        snapshot['conclusion']='success'; snapshot['run_attempt']=2
        self.assertEqual(verify(e,r,j,a,version='0.2.6')[0]['ci_status'],'BLOCKED')
        snapshot['run_attempt']=1; snapshot['id']=j['jobs'][0]['id']
        self.assertEqual(verify(e,r,j,a,version='0.2.6')[0]['ci_status'],'BLOCKED')

    def test_snapshot_review_pr_tag_is_skipped(self):
        e,r,j,a=make()
        j['jobs'].append(dict(j['jobs'][0], id=99, name='history_ref_snapshot'))
        j['total_count']+=1
        result=c.review_current_ci(e,r,j,a,job_profile='sharded_snapshot')
        self.assertEqual(result['status'],'CI_EVIDENCE_MATCH',result)
        self.assertEqual(result['expected_jobs'],9)
        self.assertEqual(result['policy'],'SHARDED_SNAPSHOT_EXPLICIT')

    def test_exact_boundary_and_later(self):
        for v,p in [('0.0.67','legacy'),('0.0.68','parallel'),('0.0.71','parallel'),('0.0.72','source'),('0.0.75','source'),('0.0.76','current'),('0.1.1','current'),('0.1.19','current'),('0.1.20','sharded'),('0.1.48','sharded'),('0.1.100','sharded'),('0.2.0','sharded'),('0.2.5','sharded'),('0.2.6','sharded_snapshot'),('0.2.30','sharded_snapshot'),('0.2.31','sharded_snapshot'),('0.2.32','nvidia_parallel'),('0.2.33','nvidia_parallel'),('0.2.34','four_shard_parallel'),('0.2.37','four_shard_parallel'),('0.2.38','windows_parallel'),('0.2.51','nvidia_sharded'),('1.0.0','nvidia_sharded')]:
            self.assertEqual(c.catalog_job_profile(v),p)

    def test_snapshot_profile_requires_snapshot_and_rejects_scanner(self):
        e=expected(event='push')
        r=observation(e)
        names=list(c.SHARDED_JOBS)+['history_ref_snapshot']
        jobs=job_payload(e,names,range(1,len(names)+1))
        result,t=verify(e,r,jobs,version='0.2.6')
        self.assertEqual(result['ci_status'],'PASS')
        self.assertEqual(t.call_count,3)
        jobs['jobs'].pop(); jobs['total_count']-=1
        self.assertEqual(verify(e,r,jobs,version='0.2.6')[0]['ci_status'],'BLOCKED')
        names.append('skillspector_checks')
        jobs=job_payload(e,names,range(1,len(names)+1))
        self.assertEqual(verify(e,r,jobs,version='0.2.6')[0]['ci_status'],'BLOCKED')
    def test_actual_boundary_six(self):
        e=expected(event='push',sha='14f8e4009b188c5e93996ed79da23246e295fdda',run=48876208392)
        r=observation(e)
        names=['catalog_checks','source_secret_checks','history_checks','windows_skill_checks','validate',TAG]
        ids=[150305487870,150305488426,150305488594,150305488595,150316416740,150316480243]
        result,transport=verify(e,r,job_payload(e,names,ids),version='0.1.19')
        self.assertEqual(result['ci_status'],'PASS');self.assertEqual(transport.call_count,2)
    def test_actual_boundary_eight(self):
        e=expected(event='push',sha='ae69a41d6c3f29b1ef3670524b4d111d921d2921',run=48885673280)
        r=observation(e)
        names=['history_shard_0','windows_skill_checks','history_shard_1','source_secret_checks','catalog_checks','history_checks','validate',TAG]
        ids=[150338699269,150338699517,150338699756,150338699768,150338699774,150344591900,150344771659,150344846226]
        result,transport=verify(e,r,job_payload(e,names,ids),version='0.1.20')
        self.assertEqual(result['ci_status'],'PASS');self.assertEqual(transport.call_count,3)
        self.assertEqual(transport.call_args_list[0],transport.call_args_list[2])
    def test_missing_shards_no_downgrade(self):
        e,r,j,a=make(expected(event='push'));j['jobs']=j['jobs'][:-2];j['total_count']=6
        result,_=verify(e,r,j,version='0.1.48')
        self.assertEqual(result['ci_status'],'BLOCKED')
    def test_old_profile_does_not_accept_new_jobs(self):
        e,r,j,a=make(expected(event='push'))
        result,_=verify(e,r,j,version='0.1.19')
        self.assertEqual(result['ci_status'],'BLOCKED')
        self.assertIn('CI_JOB_PROFILE_MISMATCH',result['problems'])
    def test_run_change_blocks(self):
        e,r,j,a=make(expected(event='push'));a['run_attempt']=2
        result,_=verify(e,r,j,a,version='0.1.48')
        self.assertEqual(result['ci_status'],'BLOCKED');self.assertEqual(result['problems'],['CI_RUN_CHANGED'])
    def test_wrong_repository_identity_blocks(self):
        e,r,j,a=make(expected(event='push'));r['repository']['id']+=1
        result,_=verify(e,r,j,version='0.1.48')
        self.assertEqual(result['ci_status'],'BLOCKED')
    def test_other_repository_sharded_not_applicable(self):
        transport=Mock()
        with self.assertRaises(c.CIEvidenceError):
            c.verify_github_ci('other/repo',RUN,HEAD,request_json=transport,job_profile='sharded')
        transport.assert_not_called()
    def test_third_request_unavailable_blocks(self):
        e,r,j,a=make(expected(event='push'))
        t=Mock(side_effect=[r,j,c.CIEvidenceError('CI_API_UNAVAILABLE')])
        result=c.verify_github_ci(REPO,RUN,HEAD,request_json=t,job_profile='sharded')
        self.assertEqual(result['ci_status'],'BLOCKED');self.assertEqual(t.call_count,3)
    def test_legacy_generic_unchanged_two_requests(self):
        e,r,j,a=make(expected(event='push'));j['jobs']=j['jobs'][:-2];j['total_count']=6
        result,t=verify(e,r,j,version='0.1.1')
        self.assertEqual(result['ci_status'],'PASS');self.assertEqual(t.call_count,2)
    def test_generic_current_does_not_inherit_tessera_policy(self):
        e=expected(event='push'); e['repository']='other/repo'
        r=observation(e); r['repository']['full_name']=e['repository']
        j=job_payload(e,c.SHARDED_JOBS,range(1,9))
        result=c.validate_ci_evidence(r,j,repository=e['repository'],run_id=RUN,commit_sha=HEAD)
        self.assertEqual(result['ci_status'],'PASS')

    def test_unknown_extra_job_blocks(self):
        e,r,j,a=make(expected(event='push'));j['jobs'][0]['name']='other'
        self.assertEqual(verify(e,r,j,version='0.1.48')[0]['ci_status'],'BLOCKED')
    def test_failed_shard_blocks(self):
        e,r,j,a=make(expected(event='push'));j['jobs'][-1]['conclusion']='failure'
        self.assertEqual(verify(e,r,j,version='0.1.48')[0]['ci_status'],'BLOCKED')
    def test_wrong_job_attempt_blocks(self):
        e,r,j,a=make(expected(event='push'));j['jobs'][0]['run_attempt']=2
        self.assertEqual(verify(e,r,j,version='0.1.48')[0]['ci_status'],'BLOCKED')

if __name__=='__main__':unittest.main()
