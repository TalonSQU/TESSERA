import copy
import pathlib
import sys
import unittest
import json
import subprocess
import tempfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'tools'))
from plan_work import context_plan, plan_work, PlanError

def task(name, stream, status='READY', read_only=False):
    return {'id':name,'stream':stream,'priority':'P1','status':status,'depends_on':[], 'write_scope':[] if read_only else [name], 'resources':[], 'read_only':read_only,'evidence':[]}

def fixture():
    return ({'streams':['core','design','research'], 'tasks':[task('ci','core','WAIT_CI'),task('visual','design'),task('read','research',read_only=True)]}, {'schema_version':1,'common':['AGENTS.md','CHECKPOINT.md'],'streams':{'core':['docs/release.md'],'design':['docs/design.md'],'research':['docs/research.md']}})

class ContextPlanTests(unittest.TestCase):
    def test_selected_only_and_input_unchanged(self):
        d,c=fixture(); before=copy.deepcopy((d,c)); result=plan_work(d); p=context_plan(d,result,c)
        self.assertEqual(p['common'],['AGENTS.md','CHECKPOINT.md'])
        self.assertEqual(p['selected'],[{'id':'visual','stream':'design','additional':['docs/design.md']},{'id':'read','stream':'research','additional':['docs/research.md']}]);self.assertEqual((d,c),before)
        self.assertFalse(p['files_read']);self.assertFalse(p['execution_authorized']);self.assertFalse(p['source_verified'])
    def test_no_ready(self):
        d,c=fixture();d['tasks']=d['tasks'][:1];p=context_plan(d,plan_work(d),c);self.assertEqual(p['selected'],[]);self.assertEqual(p['common'],c['common'])
    def test_missing_and_extra_stream(self):
        d,c=fixture();r=plan_work(d)
        for mutate in [lambda x:x['streams'].pop('core'),lambda x:x['streams'].update(other=[])]:
            q=copy.deepcopy(c);mutate(q)
            with self.assertRaisesRegex(PlanError,'CONTEXT_STREAMS'):context_plan(d,r,q)
    def test_unsafe_path_and_alias(self):
        d,c=fixture();r=plan_work(d)
        for path in ['../x','/x','C:/x','.','a/.git/x','a/CON','a/ x','a/\u200bx','agents.md']:
            with self.subTest(path=path):
                q=copy.deepcopy(c);q['streams']['research']=[path]
                with self.assertRaises(PlanError):context_plan(d,r,q)
    def test_duplicate_and_shared_reference(self):
        d,c=fixture();r=plan_work(d);c['streams']['research']=['docs/design.md'];self.assertEqual(len(context_plan(d,r,c)['selected']),2)
        for vals in [['AGENTS.md'],['docs/design.md','docs/design.md']]:
            q=copy.deepcopy(c);q['streams']['research']=vals
            with self.assertRaisesRegex(PlanError,'CONTEXT_DUPLICATE'):context_plan(d,r,q)
    def test_schema_and_budget(self):
        d,c=fixture();r=plan_work(d)
        for value in [True,2]:
            q=copy.deepcopy(c);q['schema_version']=value
            with self.assertRaisesRegex(PlanError,'CONTEXT_SCHEMA'):context_plan(d,r,q)
        q=copy.deepcopy(c);q['common']=[]
        with self.assertRaisesRegex(PlanError,'CONTEXT_COMMON_REQUIRED'):context_plan(d,r,q)
        q=copy.deepcopy(c);q['streams']['research']=[f'docs/{i}.md' for i in range(63)]
        with self.assertRaisesRegex(PlanError,'CONTEXT_LIMIT'):context_plan(d,r,q)
    def test_actual_cli(self):
        d,c=fixture()
        with tempfile.TemporaryDirectory() as tmp:
            p=pathlib.Path(tmp);a=p/'tasks.json';b=p/'context.json';a.write_text(json.dumps(d),encoding='utf-8');b.write_text(json.dumps(c),encoding='utf-8');before=(a.read_bytes(),b.read_bytes())
            cmd=[sys.executable,'-B',str(pathlib.Path(__file__).resolve().parents[1]/'tools'/'plan_work.py'),'--tasks',str(a),'--context',str(b)]
            r=subprocess.run(cmd,capture_output=True,timeout=10);self.assertEqual(r.returncode,0,r.stderr);self.assertEqual(json.loads(r.stdout)['context_plan'],context_plan(d,plan_work(d),c));self.assertEqual(before,(a.read_bytes(),b.read_bytes()))
            b.write_text('{"schema_version":1,"schema_version":1}',encoding='utf-8');r=subprocess.run(cmd,capture_output=True,timeout=10);self.assertEqual(r.returncode,1);self.assertIn(b'PLAN_DUPLICATE_KEY',r.stderr)
if __name__=='__main__':unittest.main()
