import unittest,copy,json,random,sys
from pathlib import Path
from fractions import Fraction as F
from cg_contract import *
import cg_generate as G,cg_verify as V
from geometry import grid,analytic
from families import suite
ROOT=Path(__file__).resolve().parent
J={'schema':'cg-a3-claim-v1','matrix':[[['-1','0'],['8','0']],[['0','0'],['-1','0']]],'epsilon':'1/2','domain':['-3','3','-3','3'],'depth':6,'budget':32,'target_unknown':'1/3'}
B=json.loads((ROOT/'bernstein_claim.json').read_text())
class TestA3(unittest.TestCase):
 def test_grid_counts(self):
  self.assertEqual(grid(3)['unknown'],20)
  self.assertAlmostEqual(float(F(grid(11)['lower'])),13.288049697875977)
  self.assertEqual(grid(13)['cells'],67108864)
 def test_grid_bruteforce(self):
  for k in range(5):
   n=2**k;d=F(6,n);q=parse(J);count={t:0 for t in ('INSIDE','OUTSIDE','UNKNOWN')}
   for i in range(n):
    for j in range(n):
     b=(-3+i*d,-3+(i+1)*d,-3+j*d,-3+(j+1)*d);t=G.jordan(q,b);count[t['tag'] if t else 'UNKNOWN']+=1
   r=grid(k);self.assertEqual([r[x.lower()] for x in count],list(count.values()))
 def test_analytic_exclusion(self):
  a,d,_=analytic();self.assertLess(d[1],F(grid(10)['upper']));self.assertGreater(d[0],F(grid(11)['upper']))
  for k in range(14):r=grid(k);self.assertLessEqual(F(r['lower']),a[0]);self.assertLessEqual(a[1],F(r['upper']))
 def test_bernstein_gain(self):
  q=parse(B);self.assertEqual(G.classify(q,q.domain)['method'],'BERNSTEIN22');r=V.verify(B,G.solve(B));self.assertEqual(r['front'][-1]['unknown_fraction'],'0')
  shift=sum((q.domain[i+1]-q.domain[i])**2 for i in (0,2))/4;self.assertFalse(all(V.point_pd(q,z,shift) for z in corners(q.domain)))
 def test_false_bernstein(self):
  q=parse(J)
  with self.assertRaisesRegex(Invalid,'FALSE_BERNSTEIN'):V.check_leaf(q,q.domain,{'tag':'OUTSIDE','method':'BERNSTEIN22'})
 def test_control_identity(self):
  for n in range(1,5):
   o=copy.deepcopy(B);o['matrix']=[[[str(F(i-j,3)),str(F(i+j,5))] for j in range(n)] for i in range(n)];q=parse(o);b=q.domain
   controls=list(V.bernstein_controls(q,b));x0,x1,y0,y1=b
   for u,v in [(F(0),F(1)),(F(1,3),F(2,5)),(F(1,2),F(1,2)),(F(1),F(0))]:
    w=lambda t:((1-t)**2,2*t*(1-t),t*t);weights=[a*c for a in w(u) for c in w(v)];h=V.real_gram(q,(x0+u*(x1-x0),y0+v*(y1-y0)));self.assertEqual(h,[[sum(w*C[i][j] for w,C in zip(weights,controls)) for j in range(2*n)] for i in range(2*n)])
 def test_policy_differential(self):
  r=random.Random(42)
  for n in range(1,5):
   for seed in range(8):
    o=copy.deepcopy(B);o['matrix']=[[[str(F(r.randint(-3,3),2)),str(F(r.randint(-2,2),3))] for j in range(n)] for i in range(n)];x=F(seed-4,2);o['domain']=list(map(str,(x,x+F(1,2),F(0),F(1,2))));q=parse(o);b=q.domain;leaf=G.classify(q,b);self.assertEqual(leaf['tag'],V.policy_tag(q,b));self.assertEqual(leaf['tag'],V.check_leaf(q,b,leaf))
 def test_all_dims_dense(self):
  for n in range(1,9):
   o=copy.deepcopy(B);o['matrix']=[[[str(F(i-j,100)),str(F(i+j+1,100))] for j in range(n)] for i in range(n)];o['epsilon']='1';o['domain']=['-1/100','1/100','-1/100','1/100'];self.assertEqual(V.verify(o,G.solve(o))['front'][-1]['unknown_fraction'],'0');o['domain']=['10','101/10','10','101/10'];self.assertEqual(V.verify(o,G.solve(o))['front'][-1]['unknown_fraction'],'0')
 def test_historical_fronts(self):
  for row in json.loads((ROOT/'r30_fixture.json').read_text())['rows']:
   o={**J,'depth':row['depth'],'budget':row['budget']};r=V.verify(o,G.solve(o));self.assertEqual([[str(x['leaves']),x['unknown_fraction']] for x in r['front']],row['frontier'])
 def test_policy_unknown_downgrade(self):
  c=G.solve(B);leaf={'tag':'UNKNOWN','method':'NONE'};c['search_map'][0]['leaf']=leaf;c['front'][0].update(unknown_fraction='1',tree=leaf);c['efficiency_index']=None
  with self.assertRaisesRegex(Invalid,'POLICY_MISMATCH'):V.verify(B,c)
 def test_merkle_mutation(self):
  c=G.solve(B);c['root_merkle']='0'*64
  with self.assertRaisesRegex(Invalid,'ROOT_MERKLE'):V.verify(B,c)
 def test_claim_binding(self):
  c=G.solve(B);o={**B,'epsilon':'1'}
  with self.assertRaisesRegex(Invalid,'CLAIM_BINDING'):V.verify(o,c)
 def test_missing_state(self):
  o={**J,'depth':2,'budget':4};c=G.solve(o);c['search_map'].pop();c['states']-=1
  with self.assertRaisesRegex(Invalid,'MISSING_STATE'):V.verify(o,c)
 def test_front_mutation(self):
  c=G.solve(B);c['front'][0]['unknown_fraction']='1'
  with self.assertRaisesRegex(Invalid,'FRONT_MISMATCH'):V.verify(B,c)
 def test_dual_objective(self):
  o={**J,'depth':2,'budget':4,'target_unknown':'1'};c=G.solve(o);c['efficiency_index']=1
  with self.assertRaisesRegex(Invalid,'EFFICIENCY_INDEX'):V.verify(o,c)
 def test_fixture_roster(self):
  fs=suite();self.assertEqual(len(fs),24);self.assertEqual(len({f['claim_sha256'] for f in fs}),24)
  for f in fs:parse(f['claim']);self.assertEqual(f['claim_sha256'],sha(canonical(f['claim'])))
 def test_strict_json(self):
  for b in [b'{"a":1,"a":2}',b'{"a":1.0}',b'{"a":1e400}',b'{\xe2\x80\x8b"a":1}']:
   with self.assertRaises(Invalid):load(b)
if __name__=='__main__':unittest.main()
