import unittest,tempfile,subprocess,sys
from pathlib import Path
from fractions import Fraction as F
import a10_job as J,a10_arithmetic as M,a9_search as S
from cg_contract import canonical,load,Invalid
from families import make
class A10(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup);self.p=Path(self.d.name)/'claim';self.j=Path(self.d.name)/'job';self.o=dict(make('companion',4)['claim'],depth=4,budget=16);self.p.write_bytes(canonical(self.o));self.total=dict(probes=65,cpu_s=32,wall_s=120,arithmetic_calls=16_000_000)
    def runjob(self,**kw):return J.execute(self.p,self.j,**kw)
    def state(self):return load(self.j.read_bytes(),J.LIMIT)
    def test_exact_ops(self):
        a,b=F(5,7),F(-11,13);expected=(a+b,a-b,a*b,a/b,a**3,2-a,3/a)
        with M.guarded(M.Meter(100,256)) as m:self.assertEqual((a+b,a-b,a*b,a/b,a**3,2-a,3/a),expected)
        self.assertGreater(m.count,0)
    def test_rational_limit(self):
        a=F(1,3)
        with M.guarded(M.Meter(1,64)):
            a+a
            with self.assertRaisesRegex(M.ArithmeticLimit,'ARITHMETIC_OP_LIMIT'):a+a
    def test_bits_precheck(self):
        a=F(2**40+1,3)
        with M.guarded(M.Meter(100,64)):
            with self.assertRaisesRegex(M.ArithmeticLimit,'ARITHMETIC_BIT_BOUND'):a*a
        self.assertEqual(a*a,F((2**40+1)**2,9))
    def test_constructor_bound(self):
        with M.guarded(M.Meter(100,64)):
            with self.assertRaisesRegex(M.ArithmeticLimit,'ARITHMETIC_BIT_BOUND'):F('1'+'0'*100)
    def test_nonexact(self):
        a=F(1,2)
        with M.guarded(M.Meter(100,64)):
            with self.assertRaisesRegex(M.ArithmeticLimit,'NONEXACT_OPERAND'):a+0.1
    def test_fractional_power(self):
        a,b=F(2),F(1,2)
        with M.guarded(M.Meter(100,64)):
            with self.assertRaisesRegex(M.ArithmeticLimit,'NONINTEGER_POWER'):a**b
    def test_resume_exact(self):
        x=self.runjob(total=self.total);y=self.runjob(work=16,expected=x['certificate_digest']);c,_=S.generate(self.o,17);d,_=S.generate(self.o,16,c);self.assertEqual(J.current(self.state()),d);self.assertEqual(y['reserved']['probes'],33);self.assertEqual(J.inspect(self.p,self.j,True)['history'],'MATH_REPLAYED')
    def test_budget_exhaustion(self):
        t=dict(self.total,probes=17);self.runjob(total=t);b=self.j.read_bytes()
        with self.assertRaisesRegex(Invalid,'GLOBAL_BUDGET_EXHAUSTED'):self.runjob(work=1)
        self.assertEqual(b,self.j.read_bytes())
    def test_immutable_limit(self):
        self.runjob(total=self.total)
        with self.assertRaisesRegex(Invalid,'IMMUTABLE_LIMITS'):self.runjob(total=dict(self.total,probes=66))
    def test_actual_op_abort(self):
        with self.assertRaisesRegex(Invalid,'ARITHMETIC_OP_LIMIT'):self.runjob(total=self.total,ops=1)
        s=self.state();self.assertEqual(s['events'][0]['status'],'FAILED');self.assertEqual(J.spent(s)['arithmetic_calls'],2);self.assertIsNone(J.current(s))
    def test_failed_epoch_retains_cert(self):
        x=self.runjob(total=self.total)
        with self.assertRaisesRegex(Invalid,'ARITHMETIC_OP_LIMIT'):self.runjob(work=16,ops=1)
        s=self.state();self.assertEqual(J.current(s)['digest'],x['certificate_digest']);self.assertEqual(J.spent(s)['probes'],33)
    def test_abandoned_reservation(self):
        s=J.initial(self.o,self.total);s['events'].append({'index':0,'parent':None,'reservation':J.reservation(1,4,30,2_000_000,8192,256),'status':'RESERVED','certificate':None,'receipt':None,'observations':{}});J.save(self.j,s);self.runjob(work=17);s=self.state();self.assertEqual([e['status'] for e in s['events']],['ABANDONED','COMMITTED']);self.assertEqual(J.spent(s)['probes'],18)
    def test_real_crash_after_reservation(self):
        code='import os,a10_job as J; J.child=lambda *a,**k:os._exit(77); J.execute('+repr(str(self.p))+','+repr(str(self.j))+',total='+repr(self.total)+')'
        p=subprocess.run([sys.executable,'-ESsB','-c',code],timeout=10);self.assertEqual(p.returncode,77);self.assertEqual(self.state()['events'][0]['status'],'RESERVED');self.runjob(work=16);self.assertEqual(self.state()['events'][0]['status'],'ABANDONED')
    def test_tampered_digest(self):
        self.runjob(total=self.total);s=self.state();s['limits']['probes']=66;self.j.write_bytes(canonical(s))
        with self.assertRaisesRegex(Invalid,'JOB_BINDING'):J.inspect(self.p,self.j)
    def test_overbudget_rehashed(self):
        self.runjob(total=self.total);s=self.state();s['limits']['probes']=1;J.save(self.j,s)
        with self.assertRaisesRegex(Invalid,'GLOBAL_BUDGET'):J.inspect(self.p,self.j)
    def test_runtime_binding(self):
        self.runjob(total=self.total);s=self.state();s['runtime']['python']='bogus';J.save(self.j,s)
        with self.assertRaisesRegex(Invalid,'RUNTIME_IDENTITY'):J.inspect(self.p,self.j)
    def test_reject_same_path(self):
        with self.assertRaisesRegex(Invalid,'SAME_INPUT_OUTPUT'):J.execute(self.p,self.p,total=self.total)
    def test_noop_charged(self):
        self.o['budget']=1;self.p.write_bytes(canonical(self.o));x=self.runjob(total=self.total,work=1);y=self.runjob(work=4);self.assertEqual(y['last_status'],'UNCHANGED');self.assertEqual(x['certificate_digest'],y['certificate_digest']);self.assertEqual(y['reserved']['probes'],5)
    def test_lock(self):
        with J.A9.lock(self.j):
            with self.assertRaisesRegex(Invalid,'CHECKPOINT_BUSY'):self.runjob(total=self.total)
    def test_parent(self):
        self.runjob(total=self.total);b=self.j.read_bytes()
        with self.assertRaisesRegex(Invalid,'EXPECTED_PARENT'):self.runjob(expected='0'*64)
        self.assertEqual(b,self.j.read_bytes())
    def test_expected_job_includes_failed_epoch(self):
        x=self.runjob(total=self.total)
        with self.assertRaisesRegex(Invalid,'ARITHMETIC_OP_LIMIT'):self.runjob(work=1,ops=1)
        self.assertEqual(J.current(self.state())['digest'],x['certificate_digest'])
        before=self.j.read_bytes()
        with self.assertRaisesRegex(Invalid,'EXPECTED_JOB'):self.runjob(work=1,expected_job=x['job_sha256'])
        self.assertEqual(before,self.j.read_bytes())
    def test_historical_receipt_replay(self):
        self.runjob(total=self.total);s=self.state();s['events'][0]['receipt']['unknown_fraction']='0';J.save(self.j,s)
        self.assertEqual(J.inspect(self.p,self.j)['history'],'STRUCTURE_ONLY')
        with self.assertRaisesRegex(Invalid,'HISTORICAL_RECEIPT_MISMATCH'):J.inspect(self.p,self.j,True)
    def test_stored_transition(self):
        self.runjob(total=self.total);s=self.state();s['events'][0]['receipt']['transition']='VERIFIED_REFINEMENT';J.save(self.j,s)
        with self.assertRaisesRegex(Invalid,'STORED_TRANSITION'):J.inspect(self.p,self.j)
    def test_integer_kernels_differential(self):
        code="""from fractions import Fraction as F
import random
import cg_verify as V, coupled_bernstein as B
from cg_contract import parse
from families import make
from a10_arithmetic import Meter, guarded
from a10_integer import install
r=random.Random(9143);hs=[];vs=[];gs=[]
for n in range(1,9):
 for _ in range(10):
  h=[[F(0)]*n for i in range(n)]
  for i in range(n):
   for j in range(i,n):h[i][j]=h[j][i]=F(r.randint(-10,10),r.randint(1,7))
  hs.append((h,V.positive(h)))
  a=tuple(r.randint(-1000,1000) for i in range(n));vs.append((a,False,B.half(a,False)));vs.append((a,True,B.half(a,True)))
for n in (3,4,6,8):
 q=parse(make('householder',n)['claim']);z=(F(1,3),F(-2,5));gs.append((q,z,V._real_gram(q,z)))
with guarded(Meter(2000000,8192)) as m:
 install(m)
 for h,expect in hs:
  if V.positive(h)!=expect:raise RuntimeError('BAREISS_MISMATCH')
 for a,right,expect in vs:
  if B.half(a,right)!=expect:raise RuntimeError('CASTELJAU_MISMATCH')
 for q,z,expect in gs:
  if V._real_gram(q,z)!=expect:raise RuntimeError('GRAM_MISMATCH')
print(len(hs),len(vs),len(gs))
"""
        p=subprocess.run([sys.executable,'-ESsB','-c',code],capture_output=True,timeout=10);self.assertEqual(p.returncode,0,p.stderr.decode());self.assertEqual(p.stdout.strip(),b'80 160 4')
if __name__=='__main__':unittest.main()
