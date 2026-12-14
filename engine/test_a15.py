import unittest,tempfile,copy,subprocess,sys,os
from pathlib import Path
from unittest.mock import patch
from cg_contract import *
from a10_arithmetic import Meter
from a15_cache import WeightedLRU,BudgetNorm,weight,LIMITS
import a15_job as J, a13_job as B, a14_checker as R, poly_cert as P
ROOT=Path(__file__).resolve().parent
TOTAL={'probes':68,'cpu_s':180,'wall_s':120,'arithmetic_calls':240000000}
class TestA15(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=Path(self.tmp.name);self.p=self.d/'claim';self.job=self.d/'job';self.o=load(read(ROOT/'examples/companion-4.json',MAX_INPUT));self.p.write_bytes(canonical(self.o))
    def run_job(self,**kw):return J.execute(self.p,self.job,**dict({'work':17,'cpu':15,'seconds':30,'ops':20_000_000,'total':TOTAL},**kw))
    def state(self):return load(read(self.job,J.LIMIT),J.LIMIT)
    def test_reservation_three_workers(self):
        self.assertEqual(J.reservation(17,15,30,100,8192,256)['arithmetic_calls'],300);self.assertEqual(J.reservation(17,15,30,100,8192,256)['cpu_s'],45)
    def test_commit_and_replay(self):
        z=self.run_job();self.assertEqual(z['last_status'],'COMMITTED');s=self.state();e=s['events'][0];self.assertEqual(e['independent'],R.verify(self.o,e['certificate']));self.assertEqual(J.inspect(self.p,self.job,True)['history'],'DUAL_MATH_REPLAYED');self.assertEqual(e['observations']['independent']['backend']['id'],'REFERENCE_A14')
    def test_second_epoch(self):
        x=self.run_job();y=self.run_job(expected_job=x['job_sha256']);self.assertEqual(y['epochs'],2);self.assertEqual(y['reserved']['cpu_s'],90);self.assertEqual(J.inspect(self.p,self.job,True)['history'],'DUAL_MATH_REPLAYED');a,b=map(F,x['interval']);c,d=map(F,y['interval']);self.assertTrue(a<=c<=d<=b)
    def test_same_certificate_as_a13(self):
        self.run_job();B.execute(self.p,self.d/'a13',17,15,30,20_000_000,8192,256,TOTAL);s=load(read(self.d/'a13',B.LIMIT),B.LIMIT);self.assertEqual(canonical(J.current(self.state())),canonical(B.current(s)))
    def test_reject_two_worker_budget(self):
        with self.assertRaisesRegex(ValueError,'GLOBAL_BUDGET_EXHAUSTED'):self.run_job(total=dict(TOTAL,cpu_s=30))
        self.assertFalse(self.job.exists())
    def test_third_worker_failure_preserves_previous(self):
        self.run_job();old=J.current(self.state());real=J.child
        def fail(mode,*args):
            if mode=='independent':raise Invalid('INJECTED_REFERENCE_FAILURE')
            return real(mode,*args)
        with patch.object(J,'child',fail),self.assertRaisesRegex(ValueError,'INJECTED_REFERENCE_FAILURE'):self.run_job()
        s=self.state();self.assertEqual(s['events'][-1]['status'],'FAILED');self.assertEqual(J.current(s),old);self.assertEqual(J.spent(s)['cpu_s'],90);self.assertIsNone(s['events'][-1]['independent'])
    def test_reference_disagreement(self):
        real=J.child
        def wrong(mode,*args):
            z,t=real(mode,*args)
            if mode=='independent':z['unknown_fraction']='0'
            return z,t
        with patch.object(J,'child',wrong),self.assertRaisesRegex(ValueError,'INDEPENDENT_DISAGREEMENT'):self.run_job()
        self.assertEqual(self.state()['events'][0]['status'],'FAILED');self.assertIsNone(J.current(self.state()))
    def test_missing_independent_receipt(self):
        self.run_job();s=self.state();s['events'][0]['independent']=None;J.save(self.job,s)
        with self.assertRaises(ValueError):J.inspect(self.p,self.job)
    def test_changed_independent_method_counts(self):
        self.run_job();s=self.state();s['events'][0]['independent']['methods']={'NONE':99};J.save(self.job,s)
        with self.assertRaisesRegex(ValueError,'INDEPENDENT_METHOD_COUNTS'):J.inspect(self.p,self.job)
    def test_changed_standard_semantic(self):
        self.run_job();s=self.state();s['events'][0]['receipt']['semantic_sha256']='0'*64;J.save(self.job,s)
        with self.assertRaisesRegex(ValueError,'BASE_SEMANTIC'):J.inspect(self.p,self.job)
    def test_job_pin(self):
        self.run_job();old=self.job.read_bytes()
        with self.assertRaisesRegex(ValueError,'EXPECTED_JOB'):self.run_job(expected_job='0'*64)
        self.assertEqual(old,self.job.read_bytes())
    def test_reference_real_arithmetic_limit(self):
        self.run_job();c=J.current(self.state());cp=self.d/'cert';cp.write_bytes(canonical(c));r=J.reservation(1,5,10,1,8192,256)
        import time
        with self.assertRaisesRegex(ValueError,'ARITHMETIC_OP_LIMIT'):J.child('independent',self.p,'-',cp,time.monotonic()+10,r)
    def test_reference_budget_and_no_commit(self):
        with self.assertRaises(ValueError):self.run_job(ops=1)
        s=self.state();self.assertEqual(s['events'][0]['status'],'FAILED');self.assertEqual(J.spent(s)['arithmetic_calls'],3)
    def test_weighted_cache_bounds_and_eviction(self):
        c=WeightedLRU(lambda x:(x,x),2,1000)
        for i in range(20):c(i);self.assertLessEqual(c.bytes,c.limit);self.assertLessEqual(len(c.entries),2)
        self.assertGreater(c.evictions,0);before=c.hits;c(19);self.assertEqual(c.hits,before+1)
    def test_oversize_not_retained(self):
        c=WeightedLRU(lambda x:2**10000,10,1000);self.assertEqual(c(1),2**10000);self.assertEqual(c.bytes,0);self.assertEqual(c.oversize,1)
    def test_strict_cache_key(self):
        c=WeightedLRU(lambda x:x,10,1000);c(1)
        for x in (True,1.0,[1]):
            with self.assertRaises(TypeError):c(x)
    def test_cache_exact_differential(self):
        import random
        r=random.Random(15);e=BudgetNorm(Meter(20_000_000,8192));b=(F(-1,3),F(4,3),F(-1),F(2))
        for j in range(120):
            p=tuple((F(r.randrange(-5,6),7),F(r.randrange(-5,6),11)) for i in range(1+j%8));self.assertEqual(e.bounds(p,None,b),P.bounds(p,None,b));self.assertEqual(e.bounds(p,None,b),P.bounds(p,None,b))
        for k,v in e.cache_stats().items():self.assertLessEqual(v['peak'],LIMITS[k][1])
    def test_invalid_cache_telemetry(self):
        with self.assertRaises(ValueError):J.validate_cache('verify',{'fake':1})
        e=BudgetNorm(Meter(100,8192));s=e.cache_stats();s['bounds']['peak']=LIMITS['bounds'][1]+1
        with self.assertRaises(ValueError):J.validate_cache('generate',s)
    def test_abandoned_reservation(self):
        s=J.initial(self.o,TOTAL);r=J.reservation(17,15,30,20_000_000,8192,256);s['events'].append({'index':0,'parent':None,'reservation':r,'status':'RESERVED','certificate':None,'receipt':None,'independent':None,'observations':{}});J.save(self.job,s);self.run_job();s=self.state();self.assertEqual(s['events'][0]['status'],'ABANDONED');self.assertEqual(J.spent(s)['cpu_s'],90)
if __name__=='__main__':unittest.main()
