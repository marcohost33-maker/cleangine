import unittest,copy,tempfile,random
from cg_contract import *
from families import make
from grid_generate import generate
from grid_verify import verify,grid
import poly_cert as P,poly_generate as PG,cg_verify as V,run_a6
ROOT=Path(__file__).resolve().parent
class TestA6(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.o=dict(make('companion',4)['claim'],depth=4,budget=16);cls.q=parse(cls.o);cls.c=generate(cls.o,2);cls.poly_i=next(i for i,l in enumerate(cls.c['cells']) if l['method']=='POLY_VECTOR')
 def mutate(self,fn):
    c=copy.deepcopy(self.c);fn(c)
    with self.assertRaises((Invalid,TypeError)):verify(self.o,c)
 def test_hard_gain(self):
    self.assertEqual(verify(self.o,self.c)['summary']['lower_fraction'],'1/8');self.assertEqual(generate(self.o,2,'baseline')['summary']['unknown_fraction'],'1')
 def test_missing_cell(self):self.mutate(lambda c:c['cells'].pop())
 def test_extra_cell(self):self.mutate(lambda c:c['cells'].append(c['cells'][0]))
 def test_claim_pin(self):self.mutate(lambda c:c.update(claim_sha256='0'*64))
 def test_float_count(self):self.mutate(lambda c:c['summary']['counts'].update(INSIDE=2.0))
 def test_wrong_bound(self):self.mutate(lambda c:c['summary'].update(lower_fraction='1'))
 def test_wrong_factor(self):self.mutate(lambda c:c['proofs'][0]['residual_roots'].__setitem__(0,[['123','0']]))
 def test_zero_vector(self):
    def f(c):
        p=c['proofs'][0];p['vector']=[[['0','0']] for _ in range(self.q.n)];p['vector_roots']=[[]]*self.q.n;p['residual_roots']=[[]]*self.q.n
    self.mutate(f)
 def test_wrong_proof_index(self):self.mutate(lambda c:c['cells'][self.poly_i].update(proof=True))
 def test_unreferenced(self):self.mutate(lambda c:c['proofs'].append({'extra':1}))
 def test_duplicate(self):self.mutate(lambda c:c['proofs'].append(copy.deepcopy(c['proofs'][0])))
 def test_basis_nonorthogonal(self):
    with self.assertRaisesRegex(Invalid,'BASIS_NOT_ORTHOGONAL'):P.basis(self.q,[['1']*self.q.n]*self.q.n)
 def test_wrong_grid_budget(self):
    with self.assertRaises(Invalid):generate(self.o,3)
 def test_sqrt_enclosure(self):
    rng=random.Random(1306)
    for _ in range(1000):
        v=F(rng.randrange(1000000),rng.randrange(1,1000000));a,b=P.sqrt_bounds(v);self.assertLessEqual(a*a,v);self.assertGreaterEqual(b*b,v);self.assertLessEqual(b-a,F(1,10**12))
 def test_factor_bounds(self):
    b=(F(-1),F(2),F(-2),F(3));p=P.factor_poly((F(2),F(1)),((F(4),F(0)),));lo,hi=P.bounds(p,((F(4),F(0)),),b);self.assertEqual(lo,20);self.assertEqual(hi,170)
 def test_taylor_bounds(self):
    rng=random.Random(42)
    for _ in range(50):
        p=tuple((F(rng.randrange(-9,10),7),F(rng.randrange(-9,10),5)) for _ in range(5));b=(F(-1,3),F(1,2),F(-2,3),F(1,7));lo,hi=P.bounds(p,None,b)
        for x in (b[0],(b[0]+b[1])/2,b[1]):
            for y in (b[2],(b[2]+b[3])/2,b[3]):
                r=P.Z
                for a in reversed(p):r=P.add(P.mul(r,(x,y)),a)
                self.assertLessEqual(lo,P.norm(r));self.assertLessEqual(P.norm(r),hi)
 def test_saved_proofs_and_points(self):
    visits=0;files=list(ROOT.glob('proofs_k*/*-poly.json'));self.assertEqual(len(files),10)
    for p in files:
        d=load(p.read_bytes(),MAX_CERT);o=d['claim'];q=parse(o);c=d['certificate'];self.assertEqual(verify(o,c)['summary'],d['receipt']['summary'])
        for b,leaf in zip(grid(q,c['k']),c['cells']):
            if leaf['tag']!='UNKNOWN':
                for i in range(3):
                    for j in range(3):
                        z=(b[0]+(b[1]-b[0])*F(i,2),b[2]+(b[3]-b[2])*F(j,2));self.assertEqual(V.point_pd(q,z),leaf['tag']=='OUTSIDE');visits+=1
    self.assertGreater(visits,1000)
 def test_complex_polynomial(self):
    o={'schema':'cg-a3-claim-v1','matrix':[[['-1','1'],['2','1']],[['0','0'],['-1','1']]],'domain':['-1','-9/10','1','11/10'],'epsilon':'1/2','depth':0,'budget':1,'target_unknown':'0'};q=parse(o);self.assertTrue(any(P.prove(q,q.domain,c) for c in PG.candidates(q)))
 def test_runner(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'claim.json';p.write_bytes(canonical(self.o));r=run_a6.execute(p,2,20);self.assertEqual(r['receipt']['summary'],self.c['summary']);self.assertEqual(r['release'],'HOLD')
if __name__=='__main__':unittest.main()
