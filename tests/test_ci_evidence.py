import copy
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "tools"))
from ci_evidence import classify


def fixture():
    scope = dict(repository_id=17, run_id=42, attempt=1, source_sha='a'*40,
                 workflow_sha='b'*40, contract_sha='c'*64)
    groups = {'linux':['l1','l2'], 'windows':['w1','w2']}
    contract = dict(scope=scope, groups=groups, environment_fields=['image','python'],
                    artifact_ids=['wheel','sdk'], max_attempts=2)
    rows = [dict(id=name, scope=copy.deepcopy(scope), product='PASS',
                 environment={'image':group+'-1','python':'3.11.9'},
                 artifacts={'wheel':('d' if group=='linux' else 'e')*64,'sdk':'f'*64})
            for group,names in groups.items() for name in names]
    return contract,rows


class EvidenceTests(unittest.TestCase):
    def test_baseline_and_no_authority(self):
        c,r=fixture(); before=copy.deepcopy((c,r)); result=classify(c,r)
        self.assertEqual(result['status'],'MATCH_RECORDED')
        self.assertEqual(result['comparable_groups'],2)
        self.assertEqual(result['classifications'],[])
        self.assertEqual((c,r),before)
        for k in ('retry_authorized','release_authorized','automatic_retry','execution_authorized','artifact_bytes_rehashed'):
            self.assertFalse(result[k])

    def test_each_replica_image_drift(self):
        for i in range(4):
            c,r=fixture();r[i]['environment']['image']='new'
            result=classify(c,r)
            self.assertEqual(result['classifications'],['INFRASTRUCTURE_DRIFT'])
            self.assertEqual(result['decision'],'RECOMMEND_FULL_RERUN')
            self.assertEqual(result['status'],'BLOCKED')

    def test_product_artifact_and_multi_findings(self):
        c,r=fixture();r[0]['product']='FAIL'
        self.assertEqual(classify(c,r)['classifications'],['PRODUCT_FAILURE'])
        r[1]['artifacts']['wheel']='0'*64
        r[3]['environment']['image']='new'
        self.assertEqual(classify(c,r)['classifications'],['PRODUCT_FAILURE','ARTIFACT_MISMATCH','INFRASTRUCTURE_DRIFT'])
        self.assertEqual(classify(c,r)['decision'],'REVIEW_EVIDENCE')
        c,r=fixture();r[1]['artifacts']['wheel']='0'*64
        self.assertEqual(classify(c,r)['classifications'],['ARTIFACT_MISMATCH'])

    def test_incomplete_and_duplicate_reports(self):
        for change in (lambda r:r.pop(),lambda r:r.append(copy.deepcopy(r[0])),
                       lambda r:r[0].update(id='unknown'),lambda r:r[0].update(product='UNKNOWN'),
                       lambda r:r[0]['environment'].pop('image'),lambda r:r[0]['artifacts'].pop('wheel')):
            c,r=fixture();change(r);self.assertEqual(classify(c,r)['classifications'],['INCOMPLETE_EVIDENCE'])

    def test_scope_and_attempt_binding(self):
        for field,value in [('repository_id',18),('run_id',43),('attempt',2),('source_sha','0'*40),
                            ('workflow_sha','0'*40),('contract_sha','0'*64),('attempt',True)]:
            c,r=fixture();r[0]['scope'][field]=value
            self.assertEqual(classify(c,r)['classifications'],['INCOMPLETE_EVIDENCE'])

    def test_retry_budget(self):
        c,r=fixture();c['scope']['attempt']=2
        for row in r:row['scope']['attempt']=2
        r[3]['environment']['image']='new'
        self.assertEqual(classify(c,r)['decision'],'RETRY_BUDGET_EXHAUSTED')
        c['max_attempts']=3
        self.assertEqual(classify(c,r)['decision'],'RECOMMEND_FULL_RERUN')

    def test_unknown_not_overwritten_by_drift(self):
        c,r=fixture();r[0]['scope']['attempt']=2;r[3]['environment']['image']='new'
        result=classify(c,r)
        self.assertEqual(result['classifications'],['INFRASTRUCTURE_DRIFT','INCOMPLETE_EVIDENCE'])
        self.assertEqual(result['decision'],'REVIEW_EVIDENCE')

    def test_invalid_contract(self):
        for change in (lambda c:c.update(max_attempts=True),lambda c:c.update(max_attempts=4),
                       lambda c:c['groups'].update(windows=['w1','l1']),
                       lambda c:c.update(artifact_ids=['wheel','wheel']),
                       lambda c:c['scope'].update(attempt=True),lambda c:c.update(environment_fields=[])):
            c,r=fixture();change(c)
            with self.assertRaisesRegex(ValueError,'CI_CONTRACT_INVALID'):classify(c,r)

if __name__=='__main__':unittest.main()
