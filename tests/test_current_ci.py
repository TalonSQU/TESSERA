import copy
import json
import unittest
from core import release_ci as c

REPO = 'TalonSQU/TESSERA'
RID = 1469133234
HEAD = '52c3c2cfb288093fbd17994fd04502ba6744d0c8'
BASE = 'd28552a97c16dc6d7e83f037d41dbc56eba7638d'
RUN = 49312452261
BRANCH = 'codex-scopeanchor-task-contract'
PRID = 5823816262
TAG = c.REQUIRED_JOBS[1]


def expected(*, event='pull_request', sha=HEAD, run=RUN):
    return dict(repository=REPO, repository_id=RID, run_id=run, commit_sha=sha,
                branch=BRANCH if event == 'pull_request' else 'main', event=event,
                pr_id=PRID if event == 'pull_request' else None,
                pr_number=214 if event == 'pull_request' else None,
                base_sha=BASE if event == 'pull_request' else None)


def observation(e, *, status='completed', conclusion='success', attempt=1):
    repo = {'id': RID, 'full_name': REPO}
    prs = []
    if e['event'] == 'pull_request':
        prs = [dict(id=PRID, number=214,
                    head={'ref': BRANCH, 'sha': e['commit_sha'], 'repo': {'id': RID}},
                    base={'ref': 'main', 'sha': BASE, 'repo': {'id': RID}})]
    return dict(id=e['run_id'], repository=repo.copy(), head_repository=repo.copy(),
                head_sha=e['commit_sha'], head_branch=e['branch'], event=e['event'],
                path=c.EXPECTED_WORKFLOW, status=status, conclusion=conclusion,
                run_attempt=attempt, pull_requests=prs)


def job_payload(e, names, ids, *, attempt=1, active=False):
    rows = [dict(id=jid, name=name, head_sha=e['commit_sha'], run_id=e['run_id'],
                 run_attempt=attempt, status='in_progress' if active else 'completed',
                 conclusion=None if active else ('skipped' if e['event']=='pull_request' and name==TAG else 'success'))
            for name,jid in zip(names,ids,strict=True)]
    return {'total_count':len(rows),'jobs':rows}


def make(e=None, *, status='completed', conclusion='success', attempt=1):
    e = expected() if e is None else e
    r = observation(e,status=status,conclusion=conclusion,attempt=attempt)
    j = job_payload(e,c.SHARDED_JOBS,range(1,9),attempt=attempt,active=status!='completed')
    return e,r,j,copy.deepcopy(r)


class ReviewTests(unittest.TestCase):
    def check(self, data, status, reason=None):
        result = c.review_current_ci(*data)
        self.assertEqual(result['status'], status, result)
        if reason: self.assertEqual(result['reason'], reason)
        for k in ('write_authorized','merge_authorized','tag_verified'): self.assertIs(result[k],False)
        self.assertEqual(result['release_readiness'],'NOT_VERIFIED')
        return result
    def test_completed_pr(self): self.check(make(),'CI_EVIDENCE_MATCH')
    def test_completed_push(self): self.check(make(expected(event='push')),'CI_EVIDENCE_MATCH')
    def test_pending_partial_jobs(self):
        e,r,j,a=make(status='in_progress',conclusion=None)
        j['jobs']=j['jobs'][:5];j['total_count']=5
        self.check((e,r,j,a),'WAIT_CI')
    def test_queued_no_jobs(self):
        e,r,j,a=make(status='queued',conclusion=None);j.update(jobs=[],total_count=0)
        self.check((e,r,j,a),'WAIT_CI')
    def test_completed_failure(self): self.check(make(conclusion='failure'),'CI_FAILED')
    def test_wrong_attempt(self):
        e,r,j,a=make(attempt=2);j['jobs'][0]['run_attempt']=1
        self.check((e,r,j,a),'BLOCKED','CI_JOB_IDENTITY')
    def test_run_changed(self):
        e,r,j,a=make();a['run_attempt']=2
        self.check((e,r,j,a),'REOBSERVE')
    def test_run_status_changed(self):
        e,r,j,a=make();a.update(status='in_progress',conclusion=None)
        self.check((e,r,j,a),'REOBSERVE')
    def test_wrong_run_sha(self):
        e,r,j,a=make();r['head_sha']='a'*40
        self.check((e,r,j,a),'BLOCKED','CI_RUN_IDENTITY')
    def test_wrong_run_id(self):
        e,r,j,a=make();a['id']=RUN+1
        self.check((e,r,j,a),'BLOCKED','CI_RUN_IDENTITY')
    def test_wrong_repo_id(self):
        e,r,j,a=make();r['repository']['id']=RID+1
        self.check((e,r,j,a),'BLOCKED','CI_RUN_IDENTITY')
    def test_wrong_head_repository(self):
        e,r,j,a=make();r['head_repository']['full_name']='other/TESSERA'
        self.check((e,r,j,a),'BLOCKED','CI_RUN_IDENTITY')
    def test_wrong_workflow(self):
        e,r,j,a=make();r['path']='.github/workflows/other.yml'
        self.check((e,r,j,a),'BLOCKED','CI_RUN_IDENTITY')
    def test_wrong_branch(self):
        e,r,j,a=make();r['head_branch']='other'
        self.check((e,r,j,a),'BLOCKED','CI_RUN_IDENTITY')
    def test_pr_link_empty(self):
        e,r,j,a=make();r['pull_requests']=[]
        self.check((e,r,j,a),'BLOCKED','CI_PR_LINK_INVALID')
    def test_pr_link_wrong_base(self):
        e,r,j,a=make();a['pull_requests'][0]['base']['sha']='f'*40
        self.check((e,r,j,a),'BLOCKED','CI_PR_LINK_INVALID')
    def test_pr_link_wrong_number(self):
        e,r,j,a=make();r['pull_requests'][0]['number']=213
        self.check((e,r,j,a),'BLOCKED','CI_PR_LINK_INVALID')
    def test_pr_multiple_links(self):
        e,r,j,a=make();r['pull_requests']*=2
        self.check((e,r,j,a),'BLOCKED','CI_PR_LINK_INVALID')
    def test_missing_shards(self):
        for name in ('history_shard_0','history_shard_1'):
            e,r,j,a=make();j['jobs']=[x for x in j['jobs'] if x['name']!=name];j['total_count']=7
            self.check((e,r,j,a),'BLOCKED','CI_REQUIRED_JOB_MISSING')
    def test_pr_tag_success_refused(self):
        e,r,j,a=make();next(x for x in j['jobs'] if x['name']==TAG)['conclusion']='success'
        self.check((e,r,j,a),'BLOCKED','CI_REQUIRED_JOB_NOT_SUCCESSFUL')
    def test_main_tag_skipped_refused(self):
        e,r,j,a=make(expected(event='push'));next(x for x in j['jobs'] if x['name']==TAG)['conclusion']='skipped'
        self.check((e,r,j,a),'BLOCKED','CI_REQUIRED_JOB_NOT_SUCCESSFUL')
    def test_non_tag_skip_refused(self):
        e,r,j,a=make();j['jobs'][0]['conclusion']='skipped'
        self.check((e,r,j,a),'BLOCKED','CI_REQUIRED_JOB_NOT_SUCCESSFUL')
    def test_duplicate_name(self):
        e,r,j,a=make();j['jobs'][1]['name']=j['jobs'][0]['name']
        self.check((e,r,j,a),'BLOCKED','CI_JOB_SET_INVALID')
    def test_duplicate_job_id(self):
        e,r,j,a=make();j['jobs'][1]['id']=j['jobs'][0]['id']
        self.check((e,r,j,a),'BLOCKED','CI_JOB_SET_INVALID')
    def test_extra_job(self):
        e,r,j,a=make();j['jobs'][0]['name']='other'
        self.check((e,r,j,a),'BLOCKED','CI_JOB_SET_INVALID')
    def test_incomplete_page(self):
        e,r,j,a=make();j['total_count']=9
        self.check((e,r,j,a),'BLOCKED','CI_JOBS_INCOMPLETE')
    def test_wrong_job_sha(self):
        e,r,j,a=make();j['jobs'][0]['head_sha']='e'*40
        self.check((e,r,j,a),'BLOCKED','CI_JOB_IDENTITY')
    def test_wrong_job_run(self):
        e,r,j,a=make();j['jobs'][0]['run_id']=RUN+1
        self.check((e,r,j,a),'BLOCKED','CI_JOB_IDENTITY')
    def test_bad_types(self):
        e,r,j,a=make();j['jobs'][0]['id']=True
        self.check((e,r,j,a),'BLOCKED')
        e,r,j,a=make();r['run_attempt']=True
        self.check((e,r,j,a),'BLOCKED')
        e,r,j,a=make();j['jobs'][0]['status']=[]
        self.check((e,r,j,a),'BLOCKED')
    def test_invalid_expectation(self):
        e,r,j,a=make();e['branch']='main'
        self.check((e,r,j,a),'BLOCKED','CI_EXPECTATION_INVALID')
    def test_current_policy_is_not_historical_policy(self):
        self.assertEqual(c.catalog_job_profile('0.1.47'),'sharded')
        e,r,j,a=make(expected(event='push'))
        j['jobs']=[x for x in j['jobs'] if not x['name'].startswith('history_shard_')];j['total_count']=6
        self.assertEqual(c.validate_ci_evidence(r,j,repository=REPO,run_id=RUN,commit_sha=HEAD)['ci_status'],'PASS')
        self.check((e,r,j,a),'BLOCKED')
    def test_observed_main_attempt_one(self):
        e=expected(event='push',sha=BASE,run=49287262681)
        r=observation(e)
        names=['source_secret_checks','catalog_checks','history_shard_1','history_shard_0','windows_skill_checks','history_checks','validate',TAG]
        ids=[151645132538,151645133083,151645133109,151645133137,151645133202,151652614078,151653779181,151653831362]
        self.check((e,r,job_payload(e,names,ids),copy.deepcopy(r)),'CI_EVIDENCE_MATCH')
    def test_observed_main_attempt_two(self):
        e=expected(event='push',sha='fc7599590bfeafd336effa23cbf52cabb6c4baee',run=49269435560)
        r=observation(e,attempt=2)
        names=['catalog_checks','history_shard_1','source_secret_checks','history_checks','history_shard_0','windows_skill_checks','validate',TAG]
        ids=[151613892477,151613895411,151613896587,151613897270,151613961987,151613980163,151622055317,151622117379]
        self.check((e,r,job_payload(e,names,ids,attempt=2),copy.deepcopy(r)),'CI_EVIDENCE_MATCH')
    def test_observed_active_pr(self):
        e=expected();r=observation(e,status='in_progress',conclusion=None)
        names=['windows_skill_checks','history_shard_0','catalog_checks','history_shard_1','source_secret_checks']
        ids=[151733380085,151733380697,151733380777,151733380840,151733380956]
        self.check((e,r,job_payload(e,names,ids,active=True),copy.deepcopy(r)),'WAIT_CI')

if __name__=='__main__': unittest.main()
