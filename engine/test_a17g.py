import copy,itertools,random,tempfile,unittest
from pathlib import Path
from fractions import Fraction as F
import a17g_adaptive as G
from cg_contract import Invalid,canonical,sha
from test_a17c import synthetic,c
from test_a17e import variant
import a17e_reference as Ref

def cand(q,label='candidate'):return dict(label=label,claim=q)
def budget(k=2,work=9):return {f:v*k for f,v in G.S.budget(1,work).items()}
def run_case(root,k,h):
    v=G.W.reserve(root,k,h);h=v['head'];v=G.R.start(root,k,h)
    while v['next']!='FINALIZE':v=G.R.step(root,k,h,v['session_pin'],v['next'])
    return G.R.finalize(root,k,h,v['session_pin'])
def source(root,k):
    p=G.S.plan([('Diagonal',G.B.template('diagonal'))],['1/4','3/4'],1,9);v=G.W.init(root,k,p)
    for _ in p['cases']:v=run_case(root,k,v['head'])
    return v

class Tests(unittest.TestCase):
 def test_midpoint(self):
    a=c('1/4');b=c('3/4');rs=[synthetic(a,{'':'UNKNOWN'},'a'),synthetic(b,{'':'UNKNOWN'},'b')];self.assertEqual(G.midpoint_candidates(rs)[0]['claim']['epsilon'],'1/2')
    self.assertEqual(G.midpoint_candidates([rs[0],synthetic(variant(c(),'1/4','3/4'),{'':'UNKNOWN'},'b')]),[])
 def test_direction(self):
    a=c('1/4');b=c('3/4');rs=[synthetic(a,{'0':'INSIDE','1':'UNKNOWN'},'a'),synthetic(b,{'0':'UNKNOWN','1':'OUTSIDE'},'b')];r=G.evaluate(rs,[cand(c('1/2'))])[0];self.assertEqual(r['interval'],['18','18']);self.assertEqual(r['unknown'],'0')
 def test_perturbation(self):
    a=c('1/4');r=G.evaluate([synthetic(a,{'0':'INSIDE','1':'UNKNOWN'},'a')],[cand(variant(a,'1/16','1/2'))])[0];self.assertEqual(r['interval'],['18','36'])
 def test_semantic_duplicate(self):
    a=c();b=copy.deepcopy(a);b['budget']=1;rs=[synthetic(a,{'':'UNKNOWN'},'a')];self.assertRaises(Invalid,G.evaluate,rs,[cand(a),cand(b)]);self.assertTrue(G.evaluate(rs,[cand(b)])[0]['already_sampled'])
 def test_domain_reject(self):
    a=c();b=copy.deepcopy(a);b['domain']=['-2','3','-3','3'];self.assertRaises(Invalid,G.evaluate,[synthetic(a,{'':'UNKNOWN'},'a')],[cand(b)])
 def test_contradiction(self):
    a=c('1/4');b=c('3/4');self.assertRaises(Invalid,G.evaluate,[synthetic(a,{'':'INSIDE'},'a'),synthetic(b,{'':'OUTSIDE'},'b')],[cand(c('1/2'))])
 def test_budget(self):
    r=[synthetic(c('1/4'),{'':'UNKNOWN'},'a')];cs=[cand(c('1/2')),cand(c('3/4'))];rs=G.evaluate(r,cs);p=[dict(epochs=1,work=9)];self.assertEqual(G.choose(rs,cs,budget(0),p),[]);b=budget(2);b['wall_s']=40;self.assertEqual(len(G.choose(rs,cs,b,p)[0]['selected']),1);b['probes']=True;self.assertRaises(Invalid,G.validate_budget,b)
 def test_no_duplicate_sampling(self):
    a=c();r=[synthetic(a,{'':'UNKNOWN'},'a')];cs=[cand(a)];self.assertEqual(G.choose(G.evaluate(r,cs),cs,budget(),[dict(epochs=1,work=9)]),[])
 def test_reference_random(self):
    rng=random.Random(1707)
    for _ in range(40):
      truth=[rng.randrange(4) for i in range(4)];es=[];a=c('1/4');paths=['02','03','12','13']
      for i in (0,2):
        q=variant(a,str(F(i,16)),str(F(i+1,4)));tags={p:('INSIDE' if i>=t else 'OUTSIDE') if rng.randrange(2) else 'UNKNOWN' for p,t in zip(paths,truth)};es.append(synthetic(q,tags,str(i)))
      q=variant(a,'1/16','1/2');actual=G.evaluate(es,[cand(q)])[0];want=Ref.evaluate(es+[synthetic(q,{'':'UNKNOWN'},'new')])['rows'][-1]['derived'];self.assertEqual(actual['interval'],want);L,U=map(F,want);self.assertLessEqual(L,9*sum(t<=1 for t in truth));self.assertGreaterEqual(U,9*sum(t<=1 for t in truth))
 def test_exhaustive_pareto(self):
    rng=random.Random(420);profiles=[dict(epochs=1,work=9),dict(epochs=1,work=17),dict(epochs=2,work=9)]
    for _ in range(80):
      cs=[cand(c(str(F(i+1,8)))) for i in range(6)];rows=[dict(claim_sha256=sha(canonical(x['claim'])),unknown=str(rng.randrange(37)),already_sampled=bool(rng.randrange(4)==0)) for x in cs];b=budget(rng.randrange(5),17);got=G.choose(rows,cs,b,profiles);possible=set()
      for p in profiles:
        t=G.S.budget(p['epochs'],p['work'])
        for bits in itertools.product((0,1),repeat=len(cs)):
          ids=[i for i,bit in enumerate(bits) if bit];cost=tuple(t[k]*len(ids) for k in G.FIELDS)
          if not ids or any(rows[i]['already_sampled'] or F(rows[i]['unknown'])==0 for i in ids) or any(x>b[k] for x,k in zip(cost,G.FIELDS)):continue
          possible.add((sum(F(rows[i]['unknown']) for i in ids),*cost))
      expected={a for a in possible if not any(b!=a and b[0]>=a[0] and all(x<=y for x,y in zip(b[1:],a[1:])) for b in possible)}
      self.assertEqual({(F(x['opportunity']),*(x['cost'][k] for k in G.FIELDS)) for x in got},expected)
 def test_real_adaptive(self):
    with tempfile.TemporaryDirectory() as d:
      root=Path(d)/'source';k=b'g'*32;v=source(root,k);h=v['head'];profiles=[dict(epochs=1,work=9)];x=G.decide(root,k,h,budget(),profiles);self.assertEqual(len(x['candidates']),1);self.assertIsNotNone(x['selected']);dest=Path(d)/'next';v2=G.initialize(root,k,h,x,x['digest'],dest,b'n'*32);v2=run_case(dest,b'n'*32,v2['head']);self.assertEqual(v2['events'][0]['status'],'COMPLETE');rs,_=G.strict_records(dest,b'n'*32,v2['head']);self.assertEqual(rs[0]['claim']['epsilon'],'1/2');self.assertEqual(v2['reserved'],x['selected']['cost']);conv=G.compare_rounds(root,k,h,dest,b'n'*32,v2['head'],x['candidates']);self.assertEqual(conv['rows'][0]['before'],x['rows'][0]['interval']);self.assertGreaterEqual(F(conv['rows'][0]['observed_width_reduction']),0);self.assertRaises(FileExistsError,G.initialize,root,k,h,x,x['digest'],dest,b'n'*32)
      wrong=copy.deepcopy(x);wrong['rows'][0]['interval']=['0','0'];self.assertRaises(Invalid,G.initialize,root,k,h,wrong,x['digest'],Path(d)/'bad',b'n'*32);self.assertRaises(Invalid,G.decide,root,k,'0'*64,budget(),profiles)
 def test_legacy_wrong_work_profile(self):
    with tempfile.TemporaryDirectory() as d:
      root=Path(d)/'w';k=b'g'*32;p=G.S.plan([('d',G.B.template('diagonal'))],['1/2'],2,9);v=G.W.init(root,k,p);v=G.W.reserve(root,k,v['head']);h=v['head'];s,_=G.W.read(root,k,h);folder=root/'case-01';folder.mkdir();x=G.B.Session.create(folder/'case-01',p['cases'][0]['claim'],total=p['total']);from threading import Event
      for work in (8,10):r=x.compute_and_query(work,Event());self.assertEqual(r['outcome'],'COMMITTED')
      rec=dict(id='case-01',claim=p['cases'][0]['claim'],response=r['response'],response_epoch=2,register_pin=x.pin,reserved=r['status']['authority']['reserved'],epochs=2,outcome='COMPLETE');report=G.S.make_report(p,[rec]);G.B.publish_new(folder/'report.json',canonical(report));self.assertEqual(G.W.verify_case(root,s,0),report);s['events'][0].update(status='COMPLETE',report_sha256=report['report_sha256'],register_pin=x.pin);v=G.W.write(root,k,s,h)
      with self.assertRaisesRegex(Invalid,'CASE_OPERATION_BINDING'):G.strict_records(root,k,v['head'])
if __name__=='__main__':unittest.main()
