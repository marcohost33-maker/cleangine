import unittest,copy,tempfile,random
from cg_contract import *
from families import make
import a8_anytime as A,a8_verify as V,a8_reference as R,coupled_bernstein as B,poly_generate as PG,run_a8
class A8(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.o=dict(make('companion',4)['claim'],depth=4,budget=16);cls.c=A.generate(cls.o,65)
 def mutate(self,fn,msg):
    c=copy.deepcopy(self.c);fn(c);c['digest']=A.digest(c)
    with self.assertRaisesRegex(Invalid,msg):V.verify(self.o,c)
 def test_reference_all_archived(self):
    count=0
    for p in sorted(Path(__file__).parent.joinpath('proofs_a7').glob('*-coupled.json')):
        d=load(p.read_bytes(),MAX_CERT);q=parse(d['claim']);c=d['certificate']
        for x in c['search_map']:
            if x['leaf']['method']=='COUPLED_BERNSTEIN':
                self.assertTrue(R.prove(q,tuple(F(y) for y in x['box']),c['bank'][x['leaf']['proof']]));count+=1
    self.assertEqual(count,90)
 def test_direct_coefficients(self):
    rng=random.Random(818);count=0
    for n in range(1,5):
        o=dict(self.o,matrix=[[[str(rng.randrange(-3,4)),str(rng.randrange(-2,3))] for _ in range(n)] for _ in range(n)]);q=parse(o)
        for p in PG.candidates(q):
            for b in (q.domain,split(q.domain,0)[0],split(split(q.domain,0)[1],1)[1]):
                a=R.controls(q,b,p);c=B.controls(q,canonical(p),b);ratios=[]
                for x,y in zip(sum(a,()),sum(c,())):
                    if x:ratios.append(y/x)
                    else:self.assertEqual(y,0)
                if ratios:self.assertGreater(ratios[0],0);self.assertTrue(all(x==ratios[0] for x in ratios))
                count+=1
    self.assertEqual(count,30)
 def test_partition(self):self.assertEqual(V.verify(self.o,self.c)['unknown_fraction'],'5/8')
 def test_prefix(self):
    p=None
    for work in (1,5,9,17,33,65):
        c=A.generate(self.o,work);V.verify(self.o,c);self.assertLessEqual(c['probes'],work)
        if p:self.assertEqual(p['trace'],c['trace'][:len(p['trace'])])
        p=c
 def test_drop(self):self.mutate(lambda c:c['leaves'].pop(),'PARTITION_AXIS|MISSING_LEAF')
 def test_duplicate(self):self.mutate(lambda c:c['leaves'].append(c['leaves'][0]),'PATH|LEAF_COUNT')
 def test_overlap(self):self.mutate(lambda c:c['leaves'].append({'path':'','proof':{'tag':'UNKNOWN','method':'NONE'}}),'EXTRA_LEAF|LEAF_COUNT')
 def test_wrong_interval(self):self.mutate(lambda c:c.update(interval=['0','36']),'INTERVAL')
 def test_probe(self):self.mutate(lambda c:c.update(probes=True),'INTEGER_RANGE')
 def test_trace(self):self.mutate(lambda c:c['trace'][-1].update(lower='0'),'TRACE_MONOTONIC|TRACE_FINAL')
 def test_claim(self):self.mutate(lambda c:c.update(claim_sha256='0'*64),'CLAIM_BINDING')
 def test_coupled_false(self):
    c=A.generate(self.o,1);c['leaves'][0]['proof']={'tag':'INSIDE','method':'COUPLED_BERNSTEIN','proof':0};c['digest']=A.digest(c)
    with self.assertRaisesRegex(Invalid,'FALSE_POLYNOMIAL_PROOF'):V.verify(self.o,c)
 def test_unknown_allowed(self):
    c=A.generate(self.o,1);r=V.verify(self.o,c);self.assertEqual(r['optimization'],'HEURISTIC_NOT_PROVEN_OPTIMAL');self.assertEqual(r['unknown_fraction'],'1')
 def test_runner(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'c';p.write_bytes(canonical(self.o));r=run_a8.execute(p,33,30);self.assertEqual(r['receipt']['math'],'PASS_SCOPED')
 def test_auto_basis(self):
    import a8_basis,poly_cert as P
    for n in (3,4,6,8):
        o=dict(make('householder',n)['claim'],depth=4,budget=16);q=parse(o);b=a8_basis.propose(q);self.assertIsNotNone(b);t=P.basis(q,b);self.assertTrue(all(t[i][j]==(F(-1 if i==j else 4 if j==i+1 else 0),F(0)) for i in range(n) for j in range(n)));r=V.verify(o,A.generate(o,65));self.assertEqual(r['unknown_fraction'],{3:'3/4',4:'5/8',6:'1/2',8:'1/2'}[n])
 def test_non_jordan_basis_declines(self):
    import a8_basis
    self.assertIsNone(a8_basis.propose(parse(self.o)))
 def test_irrational_normalization_declines(self):
    import a8_basis
    self.assertIsNone(a8_basis.unit((F(1),F(1))))
if __name__=='__main__':unittest.main()
