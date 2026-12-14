import unittest,random,tempfile,subprocess,sys
from pathlib import Path
from cg_contract import *
from a10_arithmetic import Meter,ArithmeticLimit
from a12_poly import Engine
import coupled_bernstein as B, a8_reference as R, a12_job as J
from families import suite
from poly_generate import candidates
from a8_basis import propose

def make(n,seed=8):
    rng=random.Random(seed);return tuple(tuple(rng.randrange(-100,101) if rng.randrange(3) else 0 for _ in range(n)) for _ in range(n))
def E(mode='auto',ops=20_000_000,bits=8192):return Engine(Meter(ops,bits),mode)
class TestA12(unittest.TestCase):
    def test_native_exact(self):
        for n in (1,3,7,9,13,17):
            for s in range(6):
                a,b,c=(make(n,s*3+i) for i in range(3));p,g=E('python'),E('gmp');self.assertEqual(p.tensor(a,b,c),g.tensor(a,b,c));self.assertEqual(p.m.report(),g.m.report())
    def test_tensor_oracle(self):
        for n in (1,3,5):
            a,b,c=(make(n,i) for i in range(3));r=tuple(tuple(sum(b[k][i]*a[i][j]*c[h][j] for i in range(n) for j in range(n)) for h in range(n)) for k in range(n));self.assertEqual(E('gmp').tensor(a,b,c),r)
    def test_zero(self):
        z=((0,0),(0,0));e=E('gmp');self.assertEqual(e.tensor(z,z,z),z);self.assertEqual(e.m.count,0)
    def test_bad_shape(self):
        for m in ('python','gmp'):
            with self.assertRaises(ValueError):E(m).tensor(((1,),),((1,2),),((1,),))
            with self.assertRaises(ValueError):E(m).tensor((),(),())
    def test_bad_type(self):
        for m in ('python','gmp'):
            for x in (True,1.0,F(1)):
                with self.assertRaises(ValueError):E(m).tensor(((x,),),((1,),),((1,),))
    def test_bit_input(self):
        for m in ('python','gmp'):
            with self.assertRaises(ArithmeticLimit):E(m,bits=64).tensor(((2**64,),),((1,),),((1,),))
    def test_bit_product(self):
        for m in ('python','gmp'):
            with self.assertRaises(ArithmeticLimit):E(m,bits=64).tensor(((2**40,),),((2**40,),),((1,),))
    def test_ops(self):
        for m in ('python','gmp'):
            e=E(m,ops=1)
            with self.assertRaises(ArithmeticLimit):e.tensor(((1,),),((1,),),((1,),))
            self.assertEqual(e.m.count,1)
    def test_route(self):
        e=E();a=make(7);e.tensor(a,a,a);a=make(9);e.tensor(a,a,a);self.assertEqual((e.python_calls,e.native_calls),(1,1))
    def test_clear(self):
        a=((F(-1,3),F(2,5)),(F(0),F(8,7)));out,d=E().clear(a);self.assertEqual(tuple(tuple(F(v,d) for v in row) for row in out),a)
    def test_rational_fixtures(self):
        for f in suite()[16:]:
            q=parse(f['claim']);b=propose(q);bank=candidates(q,canonical(b) if b is not None else None)
            for p in bank:
                raw=canonical(p);e=E();v,d=e.margin(q,raw);self.assertEqual(tuple(tuple(F(x,d) for x in row) for row in v),B.margin_power(q,raw));self.assertEqual(e.root(q,raw),B.root_controls(q,raw))
    def test_complex_rational(self):
        rng=random.Random(122)
        for seed in range(12):
            n=1+seed%4
            def c():return [str(F(rng.randrange(-4,5),rng.randrange(1,6))) for _ in range(2)]
            o=dict(suite()[0]['claim'],matrix=[[c() for _ in range(n)] for _ in range(n)],domain=['-2/3','7/5','-9/7','1/3'],epsilon=str(F(seed,7)))
            q=parse(o);v=[[c() for _ in range(n)] for _ in range(n)]
            for p in v:
                if p[-1]==['0','0']:p[-1]=['1','0']
            w={'basis':None,'vector':v,'vector_roots':[None]*n,'residual_roots':[None]*n};raw=canonical(w);e=E();p,d=e.margin(q,raw);self.assertEqual(tuple(tuple(F(x,d) for x in row) for row in p),B.margin_power(q,raw));r=e.root(q,raw);self.assertEqual(r,B.root_controls(q,raw));self.assertEqual(tuple(x>0 for row in r for x in row),tuple(x>0 for row in R.controls(q,q.domain,w) for x in row))
    def test_runner_resume(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/'claim';p.write_bytes(canonical(dict(suite()[21]['claim'],depth=4,budget=16)));j=d/'job';total=dict(probes=34,cpu_s=60,wall_s=60,arithmetic_calls=80_000_000)
            first=J.execute(p,j,17,15,30,20_000_000,8192,256,total);second=J.execute(p,j,17,15,30,20_000_000,8192,256,expected_job=first['job_sha256']);self.assertEqual(second['epochs'],2);self.assertEqual(J.inspect(p,j,True)['history'],'MATH_REPLAYED')
            with self.assertRaises(ValueError):J.execute(p,j,17,15,30,20_000_000,8192,256)
    def test_runtime_binding(self):
        d=J.runtime_identity()['code_sha256'];self.assertIn('a12_poly.py',d);self.assertIn('native/libcg_tensor.so',d)
if __name__=='__main__':unittest.main()
