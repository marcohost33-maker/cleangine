import copy,random,tempfile,unittest
from pathlib import Path
from fractions import Fraction as F
from cg_contract import Invalid,parse,load,canonical
import a17e_transfer as E,a17e_reference as R,a17e_evidence as V
from test_a17c import synthetic,c,EX
import a17c_sweep as S,a17d_workspace as W

def mat(rows):return tuple(tuple((F(v[0]),F(v[1])) if isinstance(v,tuple) else (F(v),F(0)) for v in row) for row in rows)
def zero(n):return mat([[0]*n for _ in range(n)])
def variant(o,shift='1/16',eps='1/2'):
    b=copy.deepcopy(o);b['matrix'][0][0][0]=str(F(b['matrix'][0][0][0])+F(shift));b['epsilon']=eps;return b

def real_plan():
    a=S.B.template('companion-4');a['epsilon']='1/4';b=variant(a);b['depth']=0;b['budget']=1
    t=S.budget(2,17);p=dict(schema=S.SCHEMA,cases=[dict(id='case-01',label='Companion 4',claim=a),dict(id='case-02',label='Perturbed companion 4',claim=b)],epochs=2,work=17,total={k:v*2 for k,v in t.items()});S.validate_plan(p);return p

class Tests(unittest.TestCase):
 def test_exact_boundary(self):
    a=mat([['6/5','8/5'],['-4/5','3/5']]);b=zero(2);self.assertEqual(E.norm_leq(a,b,F(2)),(True,'EXACT_HERMITIAN_PSD'));self.assertFalse(E.norm_leq(a,b,F(199,100))[0]);self.assertTrue(R.norm_leq(a,b,F(2)))
 def test_gram_sharper_frobenius(self):
    a=mat([[1,0],[0,1]]);self.assertEqual(E.norm_leq(a,zero(2),F(1)),(True,'GRAM_GERSHGORIN_UPPER'))
 def test_complex(self):
    a=mat([[(3,4),0],[0,0]]);self.assertTrue(E.norm_leq(a,zero(2),F(5))[0]);self.assertFalse(E.norm_leq(a,zero(2),F(499,100))[0])
 def test_psd_singular(self):
    self.assertTrue(E.psd(mat([[0,0],[0,1]])));self.assertFalse(E.psd(mat([[0,1],[1,1]])));self.assertFalse(E.psd(mat([[1,2],[2,1]])))
 def test_negative_zero(self):
    self.assertFalse(E.norm_leq(zero(2),zero(2),F(-1))[0]);self.assertTrue(E.norm_leq(zero(2),zero(2),F(0))[0]);self.assertFalse(E.norm_leq(mat([[0,1],[0,0]]),zero(2),F(0))[0])
 def test_random_independent_threshold(self):
    r=random.Random(117);seen=set()
    for n in (1,2,3,4):
      for _ in range(40):
        a=mat([[(F(r.randint(-4,4),3),F(r.randint(-4,4),5)) for j in range(n)] for i in range(n)]);b=zero(n);t=F(r.randrange(16),4);v,m=E.norm_leq(a,b,t);seen.add(m);self.assertEqual(v,R.norm_leq(a,b,t))
    self.assertIn('EXACT_HERMITIAN_PSD',seen)
 def test_invalid_matrix(self):
    self.assertRaises(Invalid,E.norm_leq,(((1.0,0.0),),),zero(1),F(1));self.assertRaises(Invalid,E.norm_leq,((),),zero(1),F(1));self.assertRaises(Invalid,E.psd,mat([[1,0],[1,1]]))
 def test_large_dimension_bound(self):
    a=mat([[F(i==j) for j in range(8)] for i in range(8)]);self.assertTrue(E.norm_leq(a,zero(8),F(1))[0]);self.assertFalse(E.norm_leq(a,zero(8),F(99,100))[0])
 def test_cross_inside_outside(self):
    a=c('1/4');b=variant(a);x=synthetic(a,{'0':'INSIDE','1':'UNKNOWN'},'a');y=synthetic(b,{'2':'UNKNOWN','3':'OUTSIDE'},'b')
    # These conflict in upper-left, which must be rejected, not averaged.
    self.assertRaises(Invalid,E.evaluate,[x,y]);y=synthetic(b,{'0':'UNKNOWN','1':'OUTSIDE'},'b');v=E.evaluate([x,y]);self.assertEqual(v['rows'][0]['derived'],['18','18']);self.assertEqual(v['rows'][1]['derived'],['18','18']);self.assertEqual(v['differences'][0]['interval'],['0','0']);self.assertEqual({k:v[k] for k in ('rows','differences')},R.evaluate([x,y]))
 def test_direction_and_gap(self):
    a=c('1/4');b=variant(a,'1','1/2');x=synthetic(a,{'0':'INSIDE','1':'UNKNOWN'},'a');y=synthetic(b,{'':'UNKNOWN'},'b');v=E.evaluate([x,y]);self.assertEqual(v['rows'][1]['gain'],'0');self.assertFalse(v['relations'][0]['proved'])
 def test_dim_mismatch(self):
    a=c();b=S.B.template('companion-4');x=synthetic(a,{'':'UNKNOWN'},'a');y=synthetic(b,{'':'UNKNOWN'},'b');self.assertFalse(E.evaluate([x,y])['relations'][0]['proved'])
 def test_domain_mismatch(self):
    a=c();b=variant(a);b['domain']=['-2','3','-3','3'];self.assertRaises(Invalid,E.evaluate,[synthetic(a,{'':'UNKNOWN'},'a'),synthetic(b,{'':'UNKNOWN'},'b')])
 def test_equal_matrix_epsilon(self):
    a=c();x=synthetic(a,{'0':'INSIDE','1':'UNKNOWN'},'a');y=synthetic(a,{'2':'INSIDE','3':'UNKNOWN'},'b');self.assertEqual(E.evaluate([x,y])['differences'][0]['interval'],['0','0'])
 def test_reference_archived(self):
    x=EX['records'];v=E.evaluate(x);self.assertEqual({k:v[k] for k in ('rows','differences')},R.evaluate(x))
 def test_random_overlay(self):
    r=random.Random(271);paths=('02','03','12','13');a=c('1/4')
    for _ in range(60):
      ts=[r.randrange(4) for _ in paths];es=[]
      for i in range(3):
        b=variant(a,str(F(i,16)),str(F(i+1,4)));tags={p:('INSIDE' if i>=t else 'OUTSIDE') if r.randrange(2) else 'UNKNOWN' for p,t in zip(paths,ts)};es.append(synthetic(b,tags,str(i)))
      r.shuffle(es);v=E.evaluate(es);self.assertEqual({k:v[k] for k in ('rows','differences')},R.evaluate(es))
      for row in v['rows']:
        truth=F(9*sum(int(row['id'])>=t for t in ts));lo,hi=map(F,row['derived']);self.assertLessEqual(lo,truth);self.assertLessEqual(truth,hi)
 def test_rank(self):
    a=c('1/4');x=synthetic(a,{'0':'INSIDE','1':'UNKNOWN'},'a');b=variant(a);d=variant(a,'1','1/2');v=E.rank_candidates([x],[dict(id='b',claim=b),dict(id='d',claim=d)],9);self.assertEqual([z['id'] for z in v],['d','b']);self.assertEqual(v[1]['interval'],['18','36']);self.assertRaises(Invalid,E.rank_candidates,[x],[],0)
 def test_reconcile(self):
    with tempfile.TemporaryDirectory() as t:
      p=W.S.plan([('d',c())],['1/2'],1,9);root=Path(t)/'w';k=b'k'*32;v=W.init(root,k,p);v=W.reserve(root,k,v['head']);pin=v['head'];s,_=W.read(root,k,pin);r=S.run(W.one_plan(s,0),root/'case-01');rp=r['report_sha256'];gp=r['records'][0]['register_pin'];self.assertRaises(Invalid,E.reconcile_completed,root,k,pin,'0'*64,gp);v=E.reconcile_completed(root,k,pin,rp,gp);self.assertEqual(v['events'][0]['status'],'COMPLETE');self.assertEqual(v['reserved'],p['total']);self.assertRaises(Invalid,E.reconcile_completed,root,k,pin,rp,gp);d=E.inspect_workspace(root,k,v['head']);self.assertEqual(len(d['sources']),1)
 def test_real_workspace(self):
    with tempfile.TemporaryDirectory() as t:
      p=real_plan();root=Path(t)/'w';k=b'k'*32;v=W.init(root,k,p)
      for i in range(2):v=W.reserve(root,k,v['head']);v=W.perform(root,k,v['head']);self.assertEqual(v['events'][i]['status'],'COMPLETE')
      result=E.inspect_workspace(root,k,v['head']);self.assertGreater(F(result['result']['rows'][1]['gain']),0);self.assertEqual(v['reserved'],p['total']);self.assertEqual(result['scope'],'AUTHENTICATED_STORED_RECEIPTS_DERIVED_NOT_FRESH_REPLAY')
 def test_proof_export_and_replay(self):
    with tempfile.TemporaryDirectory() as t:
      p=W.S.plan([('d',c())],['1/2'],1,9);root=Path(t)/'w';k=b'k'*32;v=W.init(root,k,p);v=W.reserve(root,k,v['head']);v=W.perform(root,k,v['head']);dest=Path(t)/'proof';m=V.export(root,k,v['head'],dest);self.assertEqual(sorted(x.name for x in dest.iterdir()),['case-01-claim.json','case-01-job.json','evidence.json']);self.assertRaises(Invalid,V.verify,dest,'0'*64);x=V.verify(dest,m['digest']);self.assertEqual(x['receipts'][0]['result']['history'],'DUAL_MATH_REPLAYED');self.assertEqual(x['derived'],m['derived']);self.assertRaises(FileExistsError,V.export,root,k,v['head'],dest)
      f=dest/'case-01-job.json';old=f.read_bytes();f.write_bytes(old+b' ');self.assertRaises(Invalid,V.verify,dest,m['digest']);f.write_bytes(old)
      m['records'][0]['response']['data']['cells'][0]['tag']='OUTSIDE' if m['records'][0]['response']['data']['cells'][0]['tag']!='OUTSIDE' else 'INSIDE';m['digest']=V.ident(m);(dest/'evidence.json').write_bytes(canonical(m));self.assertRaises(Invalid,V.verify,dest,m['digest'])
 def test_proof_export_wrong_pin(self):
    with tempfile.TemporaryDirectory() as t:
      p=W.S.plan([('d',c())],['1/2'],1,9);root=Path(t)/'w';k=b'k'*32;v=W.init(root,k,p);self.assertRaises(Invalid,V.export,root,k,'0'*64,Path(t)/'proof');self.assertFalse((Path(t)/'proof').exists())
if __name__=='__main__':unittest.main()
