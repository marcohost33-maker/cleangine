import random,unittest,tempfile,subprocess,sys
from fractions import Fraction as F
from pathlib import Path
from unittest.mock import patch
from cg_contract import canonical,load,Invalid
from a10_arithmetic import Meter,ArithmeticLimit,guarded
import a11_native as N,a10_integer as I,a11_job as J,a10_job as B
from families import make

def ldl(a):
    a=[[F(x) for x in r] for r in a];n=len(a)
    for k in range(n):
        p=a[k][k]
        if p<=0:return False
        for i in range(k+1,n):
            for j in range(k+1,n):a[i][j]-=a[i][k]*a[k][j]/p
    return True

def python_kernel(a,m):
    # A10's exact integer algorithm, as delivered, including rational conversion.
    import cg_verify as V,coupled_bernstein as C
    saved=(V.positive,V._real_gram,V.lcm,C.lcm,C.half)
    try:return I.install(m)['positive']([[F(x) for x in r] for r in a])
    finally:V.positive,V._real_gram,V.lcm,C.lcm,C.half=saved

def corpus():
    r=random.Random(8211)
    for n in (1,2,3,4,6,8,12,16):
        for width in (4,32,128):
            for k in range(6):
                x=[[r.randrange(-(1<<width),1<<width) for _ in range(n)] for _ in range(n)]
                if k%3==0:a=[[sum(x[t][i]*x[t][j] for t in range(n))+(i==j) for j in range(n)] for i in range(n)]
                elif k%3==1:a=[[x[min(i,j)][max(i,j)] for j in range(n)] for i in range(n)]
                else:
                    a=[[sum(x[t][i]*x[t][j] for t in range(n-1)) for j in range(n)] for i in range(n)]
                yield a
class Native(unittest.TestCase):
    def test_library(self):self.assertTrue(N.library().cg_gmp_version())
    def test_reference_corpus(self):
        for a in corpus():
            with self.subTest(n=len(a)):
                expected=ldl(a);self.assertEqual(N.positive_integer(a,Meter(2000000,32768)),expected);self.assertEqual(python_kernel(a,Meter(2000000,32768)),expected)
    def test_1x1(self):
        for x in (-1,0,1):self.assertEqual(N.positive_integer([[x]],Meter(5,64)),x>0)
    def test_asymmetric(self):
        with self.assertRaisesRegex(ValueError,'NATIVE_CONTRACT'):N.positive_integer([[1,2],[3,4]],Meter(100,64))
    def test_bad_shape(self):
        for a in ([],[[1,2]],[[1]*17 for _ in range(17)]):
            with self.assertRaises(Invalid):N.positive_integer(a,Meter(100,64))
    def test_noninteger(self):
        for x in (True,1.0,F(1)):
            with self.assertRaises(Invalid):N.positive_integer([[x]],Meter(100,64))
    def test_input_bits(self):
        with self.assertRaisesRegex(ArithmeticLimit,'BIT_BOUND'):N.positive_integer([[1<<64]],Meter(10,64))
    def test_intermediate_bits(self):
        with self.assertRaisesRegex(ArithmeticLimit,'BIT_BOUND'):N.positive_integer([[1<<40,0],[0,1<<40]],Meter(10,64))
    def test_operation_count(self):
        a=[[2,1],[1,2]];m=Meter(4,64);self.assertTrue(N.positive_integer(a,m));self.assertEqual(m.count,4)
        m=Meter(3,64)
        with self.assertRaisesRegex(ArithmeticLimit,'OP_LIMIT'):N.positive_integer(a,m)
        self.assertEqual(m.count,3)
    def test_meter_accumulates(self):
        m=Meter(8,64);a=[[2,1],[1,2]];N.positive_integer(a,m);N.positive_integer(a,m);self.assertEqual(m.count,8)
        with self.assertRaisesRegex(ArithmeticLimit,'OP_LIMIT'):N.positive_integer(a,m)
    def test_meter_peak(self):
        m=Meter(10,64);N.positive_integer([[2,1],[1,2]],m);self.assertEqual(m.peak_bound,4)
    def test_flint_optional(self):
        import importlib.util
        if importlib.util.find_spec('flint') is None:self.skipTest('FLINT_NOT_INSTALLED')
        for a in corpus():self.assertEqual(N.flint_positive_integer(a),ldl(a))
class Job(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory();self.addCleanup(self.d.cleanup);self.p=Path(self.d.name)/'claim';self.j=Path(self.d.name)/'job';self.b=Path(self.d.name)/'base';self.p.write_bytes(canonical(dict(make('companion',4)['claim'],depth=4,budget=16)));self.t=dict(probes=65,cpu_s=32,wall_s=120,arithmetic_calls=16000000)
    def test_full_runner_and_resume(self):
        for work in (17,16):
            for mod,path in ((J,self.j),(B,self.b)):mod.execute(self.p,path,work=work,total=self.t if work==17 else None)
            self.assertEqual(J.current(load(self.j.read_bytes(),J.LIMIT)),B.current(load(self.b.read_bytes(),B.LIMIT)))
        self.assertEqual(J.inspect(self.p,self.j,True)['history'],'MATH_REPLAYED')
    def test_cross_schema(self):
        B.execute(self.p,self.b,total=self.t)
        with self.assertRaises(Invalid):J.inspect(self.p,self.b)
    def test_runtime_pin(self):
        J.execute(self.p,self.j,total=self.t);s=load(self.j.read_bytes(),J.LIMIT);s['runtime']['gmp_version']='fake';J.save(self.j,s)
        with self.assertRaisesRegex(Invalid,'RUNTIME_IDENTITY'):J.inspect(self.p,self.j)
    def test_missing_library_no_fallback(self):
        N.library.cache_clear()
        try:
            with patch.object(N,'LIB',Path('/nonexistent/libcg_gmp.so')):
                with self.assertRaises(OSError):N.library()
        finally:N.library.cache_clear()
    def test_failed_budget(self):
        with self.assertRaisesRegex(Invalid,'ARITHMETIC_OP_LIMIT'):J.execute(self.p,self.j,total=self.t,ops=1)
        s=load(self.j.read_bytes(),J.LIMIT);self.assertEqual(s['events'][0]['status'],'FAILED');self.assertEqual(J.spent(s)['arithmetic_calls'],2)
if __name__=='__main__':unittest.main()
