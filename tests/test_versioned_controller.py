"""Test the versioned controller boundary with explicit mocked GET/Git reads."""
import copy
import unittest
from unittest.mock import patch, call
from tools import release_automation as release
from test_current_ci import expected, observation, job_payload, make, HEAD, RUN, TAG


def control(e, run, jobs, after=None, *, version, fail=None):
    profile=release.catalog_job_profile(version) if version != 'invalid' else None
    rows=[run,jobs]+([copy.deepcopy(run) if after is None else after] if profile in release.STRICT_PROFILES else [])
    with patch.object(release,'repo_api',side_effect=rows) as api, patch.object(release,'git_text',return_value=version) as git:
        if fail is None:
            result=release.successful_ci(e['run_id'],e['commit_sha'])
        else:
            try:
                release.successful_ci(e['run_id'],e['commit_sha'])
            except release.Blocked as exc:
                if str(exc)!=fail: raise AssertionError((str(exc),fail)) from exc
            else:
                raise AssertionError('incorrect acceptance')
            result=None
        return result,api.call_args_list,git.call_args_list


class ControllerTests(unittest.TestCase):
    def test_snapshot_controller_boundary(self):
        e,r,j,a=make(expected(event='push',run=52271581649,
                            sha='90f5a9ba290d9a73524848c8432e98af095d1c53'))
        j['jobs'].append(dict(j['jobs'][0],id=99,name='history_ref_snapshot'))
        j['total_count']=len(j['jobs'])
        result,api,_=control(e,r,j,a,version='0.2.6')
        self.assertEqual(result,r);self.assertEqual(len(api),3)
        control(e,r,j,a,version='0.2.5',fail='CI_REQUIRED_JOBS')
        j['jobs'].pop();j['total_count']-=1
        control(e,r,j,a,version='0.2.6',fail='CI_REQUIRED_JOBS')

    def test_existing_public_release(self):
        e=expected(event='push',sha='99128263d2b3d1202be6be5b4a93c49d02ea23ca',run=48300819216)
        r=observation(e)
        names=['catalog_checks','windows_skill_checks','history_checks','source_secret_checks','validate',TAG]
        ids=[148292314185,148292314542,148292314733,148292315208,148300292414,148300336821]
        result,api,git=control(e,r,job_payload(e,names,ids),version='0.1.1')
        self.assertEqual(result,r);self.assertEqual(len(api),2)
        self.assertEqual(git,[call('show',e['commit_sha']+':VERSION')])
    def test_sharded_controller(self):
        e,r,j,a=make(expected(event='push'));result,api,git=control(e,r,j,a,version='0.1.48')
        self.assertEqual(result,r);self.assertEqual(api,[call('actions/runs/'+str(RUN)),call('actions/runs/'+str(RUN)+'/jobs?filter=latest&per_page=100'),call('actions/runs/'+str(RUN))])
        self.assertEqual(git,[call('show',HEAD+':VERSION')])
    def test_snapshot_controller_requires_snapshot(self):
        e,r,j,a=make(expected(event='push'))
        control(e,r,j,a,version='0.2.6',fail='CI_REQUIRED_JOBS')
        from core.release_ci import JOB_PROFILES
        from test_current_ci import job_payload
        names=JOB_PROFILES['sharded_snapshot']
        j=job_payload(e,names,range(1,len(names)+1))
        result,api,_=control(e,r,j,a,version='0.2.6')
        self.assertEqual(result,r);self.assertEqual(len(api),3)
    def test_missing_shards(self):
        e,r,j,a=make(expected(event='push'));j['jobs']=j['jobs'][:-2];j['total_count']=6
        control(e,r,j,a,version='0.1.48',fail='CI_REQUIRED_JOBS')
    def test_changed_run(self):
        e,r,j,a=make(expected(event='push'));a['run_attempt']=2
        control(e,r,j,a,version='0.1.48',fail='CI_REQUIRED_JOBS')
    def test_wrong_job_commit(self):
        e,r,j,a=make(expected(event='push'));j['jobs'][0]['head_sha']='f'*40
        control(e,r,j,a,version='0.1.48',fail='CI_REQUIRED_JOBS')
    def test_historical_wrong_attempt(self):
        e,r,j,a=make(expected(event='push'));j['jobs']=j['jobs'][:-2];j['total_count']=6;j['jobs'][0]['run_attempt']=2
        control(e,r,j,a,version='0.1.1',fail='CI_REQUIRED_JOBS')
    def test_historical_extra_shards(self):
        e,r,j,a=make(expected(event='push'));control(e,r,j,a,version='0.1.1',fail='CI_REQUIRED_JOBS')
    def test_failed_run_no_version_or_jobs(self):
        e,r,j,a=make(expected(event='push'),conclusion='failure');_,api,git=control(e,r,j,a,version='0.1.48',fail='CI_NOT_SUCCESS')
        self.assertEqual(len(api),1);self.assertEqual(git,[])
    def test_invalid_version_no_jobs(self):
        e,r,j,a=make(expected(event='push'));_,api,git=control(e,r,j,a,version='invalid',fail='CI_PROFILE_UNSUPPORTED')
        self.assertEqual(len(api),1);self.assertEqual(len(git),1)
    def test_older_profile_remains_unsupported_by_controller(self):
        e,r,j,a=make(expected(event='push'));_,api,_=control(e,r,j,a,version='0.0.67',fail='CI_PROFILE_UNSUPPORTED')
        self.assertEqual(len(api),1)
    def test_invalid_expectation_no_reads(self):
        with patch.object(release,'repo_api') as api, patch.object(release,'git_text') as git:
            for run,sha in [(True,HEAD),(0,HEAD),(RUN,'main'),(RUN,None)]:
                with self.assertRaisesRegex(release.Blocked,'CI_EXPECTATION'):
                    release.successful_ci(run,sha)
            api.assert_not_called();git.assert_not_called()

if __name__=='__main__':unittest.main()
