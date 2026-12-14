import unittest,copy,random,tempfile
from cg_contract import *
from a7_generate import generate
from a7_verify import verify,identity
import coupled_bernstein as B,poly_cert as P,poly_generate as PG,cg_verify as V,run_a7
from families import make
from math import comb
ROOT=Path(__file__).resolve().parent

def eval_poly(p,z):
    # Direct complex power summation (not the Bernstein expansion or Horner).
    powers=[P.O]
    for _ in range(len(p)-1):powers.append(P.mul(powers[-1],z))
    return P.cs(P.mul(a,b) for a,b in zip(p,powers))
def direct(q,proof,z):
    v=tuple(tuple(tuple(F(t) for t in a) for a in p) for p in proof['vector']);A=P.basis(q,proof['basis']);w=[eval_poly(p,z) for p in v];r=[P.add(P.mul(z,w[i]),P.neg(P.cs(P.mul(A[i][j],w[j]) for j in range(q.n)))) for i in range(q.n)]
    return q.eps**2*sum(P.norm(x) for x in w)-sum(P.norm(x) for x in r)
def eval_controls(c,t,s):
    m=len(c)-1;u=[comb(m,i)*t**i*(1-t)**(m-i) for i in range(m+1)];v=[comb(m,j)*s**j*(1-s)**(m-j) for j in range(m+1)];return sum(c[i][j]*u[i]*v[j] for i in range(m+1) for j in range(m+1))

class TestA7(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.o=dict(make('companion',4)['claim'],depth=4,budget=16);cls.q=parse(cls.o);cls.c=generate(cls.o);cls.ix=next(i for i,x in enumerate(cls.c['search_map']) if x['leaf']['method']=='COUPLED_BERNSTEIN')
 def mutate(self,fn,reason=None):
    c=copy.deepcopy(self.c);fn(c);c['digest']=identity(c)
    with self.assertRaisesRegex(Invalid,reason or '.+'):verify(self.o,c)
 def test_quality_gain(self):
    self.assertEqual(verify(self.o,self.c)['front'][-1]['unknown'],'5/8');self.assertEqual(verify(self.o,generate(self.o,mode='a6'))['front'][-1]['unknown'],'7/8')
 def test_missing_state(self):self.mutate(lambda c:c['search_map'].pop(),'MISSING_STATE')
 def test_extra_state(self):self.mutate(lambda c:c['search_map'].append({'box':['1','2','1','2'],'remaining_depth':0,'leaf':{'tag':'UNKNOWN','method':'NONE'}}),'EXTRA_STATE')
 def test_duplicate_state(self):self.mutate(lambda c:c['search_map'].append(c['search_map'][0]),'DUPLICATE_STATE')
 def test_policy_downgrade(self):self.mutate(lambda c:c['search_map'][self.ix].update(leaf={'tag':'UNKNOWN','method':'NONE'}),'BANK_POLICY')
 def test_policy_wrong_method(self):self.mutate(lambda c:c['search_map'][self.ix]['leaf'].update(method='POLY_VECTOR'),'BANK_POLICY')
 def test_proof_bool(self):self.mutate(lambda c:c['search_map'][self.ix]['leaf'].update(proof=True),'BANK_POLICY')
 def test_front_tamper(self):self.mutate(lambda c:c['front'][-1].update(lower='36'),'FRONT_MISMATCH')
 def test_tree_tamper(self):self.mutate(lambda c:c['front'][-1].update(tree_code='0'),'FRONT_MISMATCH')
 def test_selection(self):self.mutate(lambda c:c.update(quality_index=0),'QUALITY_INDEX')
 def test_claim_pin(self):self.mutate(lambda c:c.update(claim_sha256='0'*64),'CLAIM_BINDING')
 def test_digest(self):
    c=copy.deepcopy(self.c);c['digest']='0'*64
    with self.assertRaisesRegex(Invalid,'DIGEST'):verify(self.o,c)
 def test_bank_duplicates(self):self.mutate(lambda c:c['bank'].append(c['bank'][0]),'BANK_DUPLICATE')
 def test_bank_bad_coeff(self):self.mutate(lambda c:c['bank'][0]['vector'][0][0].__setitem__(0,'2/4'),'RATIONAL_NONCANONICAL')
 def test_bank_scope(self):
    c=generate(self.o);r=verify(self.o,c);self.assertEqual(r['bank_completeness'],'NOT_ASSERTED');self.assertEqual(r['release'],'HOLD')
 def test_exact_power_and_controls(self):
    # Rational complex general cases plus real benchmark candidate. Verify all
    # sampled evaluations are related by ONE positive constant on each box.
    rng=random.Random(1707);checks=0
    for n in (1,2,3,4):
      o=dict(make('companion',max(3,n))['claim']);o['matrix']=[[[str(rng.randrange(-3,4)),str(rng.randrange(-2,3))] for j in range(n)] for i in range(n)];q=parse(o)
      for p in PG.candidates(q)[:2]:
        raw=canonical(p);power=B.margin_power(q,raw)
        for b in (q.domain,split(q.domain,0)[0],split(split(q.domain,1)[1],0)[1]):
          controls=B.controls(q,raw,b);ratio=None
          for t,s in ((F(0),F(0)),(F(1),F(1)),(F(1,3),F(2,5)),(F(3,7),F(1,8))):
            z=(b[0]+t*(b[1]-b[0]),b[2]+s*(b[3]-b[2]));a=direct(q,p,z);v=sum(aij*z[0]**i*z[1]**j for i,row in enumerate(power) for j,aij in enumerate(row) if aij);self.assertEqual(a,v);h=eval_controls(controls,t,s)
            if a==0:self.assertEqual(h,0)
            else:
                if ratio is None:ratio=h/a;self.assertGreater(ratio,0)
                self.assertEqual(h,ratio*a)
            checks+=1
    self.assertEqual(checks,84)
 def test_subdivision_constant(self):
    for ax in (0,1):
      for side in (False,True):self.assertEqual(B.subdivide(((7,7),(7,7)),ax,side),((14,14),(14,14)))
 def test_zero_margin_rejected(self):
    o=dict(self.o,epsilon='0');q=parse(o);self.assertFalse(any(B.prove(q,q.domain,p) for p in PG.candidates(q)))
 def test_point_controls(self):
    checks=0
    for path in sorted((ROOT/'proofs_a7').glob('*-coupled.json')):
      d=load(path.read_bytes(),MAX_CERT);q=parse(d['claim']);c=d['certificate']
      for row in c['search_map']:
        if row['leaf']['method']!='COUPLED_BERNSTEIN':continue
        b=tuple(F(x) for x in row['box']);p=c['bank'][row['leaf']['proof']]
        for z in corners(b)+[((b[0]+b[1])/2,(b[2]+b[3])/2)]:
            self.assertGreater(direct(q,p,z),0);self.assertFalse(V.point_pd(q,z));checks+=1
    self.assertGreater(checks,100)
 def test_runner(self):
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)/'claim';p.write_bytes(canonical(self.o));r=run_a7.execute(p,seconds=30);self.assertEqual(r['receipt']['front'],self.c['front']);self.assertEqual(r['release'],'HOLD')
if __name__=='__main__':unittest.main()
