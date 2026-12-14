import unittest,random,tempfile
from pathlib import Path
from cg_contract import *
from a10_arithmetic import Meter,ArithmeticLimit,guarded
from a13_norm import NormEngine
import poly_cert as P, a13_job as J, a12_job as OLD
from families import suite
from poly_generate import candidates
from a8_basis import propose

B=(F(-2,3),F(5,7),F(-1,5),F(2,3))
def engine(ops=20_000_000,bits=8192):return NormEngine(Meter(ops,bits))
def val(p,z):
    a=P.Z
    for x in reversed(p):a=P.add(P.mul(a,z),x)
    return P.norm(a)
class TestA13(unittest.TestCase):
    def test_taylor_exact(self):
        r=random.Random(13);e=engine()
        for i in range(180):
            p=tuple((F(r.randrange(-9,10),r.randrange(1,12)),F(r.randrange(-9,10),r.randrange(1,12))) for _ in range(1+i%9))
            b=tuple(F(r.randrange(-30,31),r.randrange(1,8)) for _ in range(4));b=(*sorted(b[:2]),*sorted(b[2:]))
            self.assertEqual(e.bounds(p,None,b),P.bounds(p,None,b))
    def test_factor_exact(self):
        r=random.Random(132);e=engine()
        for i in range(120):
            roots=tuple((F(r.randrange(-8,9),r.randrange(1,8)),F(r.randrange(-8,9),r.randrange(1,8))) for _ in range(i%9));p=P.factor_poly((F(2,3),F(-3,7)),roots)
            self.assertEqual(e.bounds(p,roots,B),P.bounds(p,roots,B))
    def test_point_enclosure(self):
        r=random.Random(131);e=engine()
        for j in range(90):
            p=tuple((F(r.randrange(-4,5),3),F(r.randrange(-4,5),7)) for _ in range(j%9+1));lo,hi=e.bounds(p,None,B)
            for i in range(5):
                z=(B[0]+(B[1]-B[0])*F(r.randrange(21),20),B[2]+(B[3]-B[2])*F(r.randrange(21),20));self.assertLessEqual(lo,val(p,z));self.assertLessEqual(val(p,z),hi)
    def test_square_root_grid(self):
        r=random.Random(133);e=engine();xs=[F(0),F(1),F(1,10**24),F(1,10**25),F(10**24-1,10**24),F(10**24+1,10**24)]+[F(r.randrange(10**8),r.randrange(1,10**8)) for _ in range(250)]
        for x in xs:
            a,b=e.square_root(x.numerator,x.denominator);self.assertEqual((a,b),P.sqrt_bounds(x));self.assertLessEqual(a*a,x);self.assertLessEqual(x,b*b)
    def test_zero_and_constant(self):
        e=engine()
        for p in [(P.Z,), (P.O,), ((F(1,3),F(2,7)),)]:
            for f in (None,()):self.assertEqual(e.bounds(p,f,B),P.bounds(p,f,B))
    def test_repeated_boundary_roots(self):
        e=engine();roots=((B[0],B[2]),)*4;p=P.factor_poly(P.O,roots);self.assertEqual(e.bounds(p,roots,B),P.bounds(p,roots,B));self.assertEqual(e.bounds(p,roots,B)[0],0)
    def test_cache_key_is_box_and_roots(self):
        e=engine();p=P.factor_poly(P.O,((F(1),F(0)),));a=e.bounds(p,None,B);c=e.m.count;self.assertEqual(e.bounds(p,None,B),a);self.assertEqual(e.m.count,c);self.assertEqual(e.bounds(p,((F(1),F(0)),),B),P.bounds(p,((F(1),F(0)),),B));self.assertEqual(e.bounds(p,None,split(B,0)[0]),P.bounds(p,None,split(B,0)[0]));self.assertEqual(e.stats()['cache_hits'],1)
    def test_bounded_cache(self):
        e=engine();p=(P.O,)
        for i in range(2100):e.bounds(p,(),(F(i),F(i+1),F(0),F(1)))
        self.assertEqual(e.bounds.cache_info().currsize,2048)
    def test_worker_meter_and_bit_limit(self):
        with self.assertRaises(ArithmeticLimit):engine(ops=1).bounds((P.O,P.O),None,B)
        with self.assertRaises(ArithmeticLimit):engine(bits=64).square_root(2**63,1)
    def test_reject_bad_sqrt(self):
        for n,d in [(-1,1),(1,0),(1,-1)]:
            with self.assertRaises(ValueError):engine().square_root(n,d)
    def test_guarded_exact(self):
        p=((F(1,7),F(3,11)),(F(-2,9),F(5,13)),P.O);ref=P.bounds(p,None,B);e=engine()
        with guarded(e.m):self.assertEqual(e.bounds(p,None,B),ref)
        self.assertGreater(e.m.count,0)
    def test_fixture_witnesses(self):
        e=engine()
        for f in suite()[16:]:
            q=parse(f['claim']);b=propose(q)
            for w in candidates(q,canonical(b) if b is not None else None):
                v,r,vf,rf=P._prepared(q,canonical(w))
                for p,roots in zip(v+r,vf+rf):self.assertEqual(e.bounds(p,roots,q.domain),P.bounds(p,roots,q.domain))
    def test_runtime_binding(self):
        z=J.runtime_identity()['code_sha256'];self.assertIn('a13_norm.py',z);self.assertEqual(z['poly_cert.py'],OLD.runtime_identity()['code_sha256']['poly_cert.py'])
    def test_resume_and_separate_verifier(self):
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);p=d/'claim';p.write_bytes(canonical(dict(suite()[21]['claim'],depth=4,budget=16)));j=d/'job';total=dict(probes=34,cpu_s=60,wall_s=60,arithmetic_calls=80_000_000)
            first=J.execute(p,j,17,15,30,20_000_000,8192,256,total);second=J.execute(p,j,17,15,30,20_000_000,8192,256,expected_job=first['job_sha256']);self.assertEqual(second['epochs'],2);self.assertEqual(J.inspect(p,j,True)['history'],'MATH_REPLAYED')
            s=load(j.read_bytes(),J.LIMIT);self.assertTrue(all(all(v==0 for v in x['observations']['verify']['backend']['norm'].values()) for x in s['events']))
            with self.assertRaises(ValueError):OLD.inspect(p,j)
            with self.assertRaises(ValueError):J.execute(p,j,17,15,30,20_000_000,8192,256)
if __name__=='__main__':unittest.main()
