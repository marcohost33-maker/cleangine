import unittest,copy,tempfile,threading,random
from pathlib import Path
from unittest.mock import patch
from fractions import Fraction as F
import a17c_sweep as S,a17c_reference as O,a17c_report as H
from cg_contract import canonical,sha,load,Invalid,parse,area
from a9_partition import box_for
ROOT=Path(__file__).resolve().parent
EX=load((ROOT/'A17c_example.json').read_bytes(),S.MAX_REPORT)

def synthetic(claim,labels,id):
    """Structural fixture ONLY: not a real proof. Response digest is intentionally self-generated."""
    q=parse(claim);r=copy.deepcopy(EX['records'][0]['response']);r['claim_sha256']=sha(canonical(claim));r['epsilon']=str(q.eps);r['dimension']=q.n;r['domain']=list(map(str,q.domain));sums={k:F(0) for k in ('INSIDE','OUTSIDE','UNKNOWN')};cells=[]
    for path,tag in labels.items():
        b=box_for(q,path);sums[tag]+=area(b);cells.append(dict(path=path,tag=tag,box=list(map(str,b))))
    a=area(q.domain);r['data']=dict(domain=r['domain'],cells=cells,area=dict(window=r['domain'],window_area=str(a),interval=[str(sums['INSIDE']),str(a-sums['OUTSIDE'])],inside_area=str(sums['INSIDE']),outside_area=str(sums['OUTSIDE']),unknown_area=str(sums['UNKNOWN']),unknown_fraction=str(sums['UNKNOWN']/a)));r['response_sha256']=sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:v for k,v in r.items() if k!='response_sha256'}));return dict(id=id,claim=claim,response=r)

def c(e='1/2',name='diagonal',depth=2):
    o=S.B.template(name);o['epsilon']=e;o['depth']=depth;o['budget']=16;return o
class Tests(unittest.TestCase):
 def test_demo(self):self.assertEqual(S.validate_report(EX),EX);self.assertEqual(len(EX['records']),9);self.assertTrue(all(x['epochs']==2 for x in EX['records']))
 def test_oracle_real(self):self.assertEqual(S.compare(EX['records']),O.compare(EX['records']))
 def test_spatial_gain(self):
    a=synthetic(c('1/4'),{'0':'INSIDE','1':'UNKNOWN'},'a');b=synthetic(c('1/2'),{'2':'INSIDE','3':'UNKNOWN'},'b');r=S.compare([a,b]);self.assertEqual(r['rows'][1]['derived'],['27','36']);self.assertEqual(r['rows'][1]['gain'],'9');self.assertEqual(r,O.compare([a,b]))
 def test_outside_transfer(self):
    a=synthetic(c('1/4'),{'0':'OUTSIDE','1':'UNKNOWN'},'a');b=synthetic(c('1/2'),{'2':'OUTSIDE','3':'UNKNOWN'},'b');r=S.compare([a,b]);self.assertEqual(r['rows'][0]['derived'],['0','9']);self.assertEqual(r['rows'][0]['gain'],'9')
 def test_conflict(self):
    a=synthetic(c('1/4'),{'0':'INSIDE','1':'UNKNOWN'},'a');b=synthetic(c('1/2'),{'2':'OUTSIDE','3':'UNKNOWN'},'b');self.assertRaises(Invalid,S.compare,[a,b])
 def test_equal_epsilon(self):
    a=synthetic(c(),{'0':'INSIDE','1':'UNKNOWN'},'a');b=synthetic(c(),{'2':'INSIDE','3':'UNKNOWN'},'b');r=S.compare([a,b]);self.assertEqual(r['differences'][0]['interval'],['0','0']);self.assertEqual(r['rows'][0]['derived'],['27','36'])
 def test_different_matrix_no_transfer(self):
    a=synthetic(c('1/4'),{'0':'INSIDE','1':'UNKNOWN'},'a');b=synthetic(c('1/2','jordan'),{'2':'OUTSIDE','3':'UNKNOWN'},'b');r=S.compare([a,b]);self.assertEqual(r['rows'][1]['raw'],r['rows'][1]['derived']);self.assertFalse(r['differences'][0]['nested'])
 def test_order(self):
    a=synthetic(c('1/4'),{'0':'INSIDE','1':'UNKNOWN'},'a');b=synthetic(c('1/2'),{'0':'UNKNOWN','1':'INSIDE'},'b');r=S.compare([b,a]);self.assertEqual(r,O.compare([b,a]));self.assertEqual(r['differences'][0]['interval'],['-18','0'])
 def test_random_oracle(self):
    rng=random.Random(1726);paths=('02','03','12','13');q=c('1/4');
    for k in range(120):
      thresholds=[rng.randrange(4) for _ in paths];entries=[]
      for i,e in enumerate(('0','1/4','1/2')):
        v=copy.deepcopy(q);v['epsilon']=e;labels={p:('INSIDE' if i>=t else 'OUTSIDE') if rng.randrange(2) else 'UNKNOWN' for p,t in zip(paths,thresholds)};entries.append(synthetic(v,labels,str(i)))
      rng.shuffle(entries);self.assertEqual(S.compare(entries),O.compare(entries))
      for row in S.compare(entries)['rows']:
        i=int(row['id']);truth=sum(i>=t for t in thresholds)*9;L,U=map(F,row['derived']);self.assertLessEqual(L,truth);self.assertLessEqual(truth,U)
 def test_plan(self):
    p=S.plan([('d',c())],['0','1/2'],2,17);self.assertEqual(p['total'],{k:v*2 for k,v in S.budget(2,17).items()});self.assertRaises(Invalid,S.plan,[('d',c())],['1/2','1/2']);self.assertRaises(Invalid,S.plan,[('d',c())],['0.5']);p['total']['cpu_s']-=1;self.assertRaises(Invalid,S.validate_plan,p)
 def test_bad_domain(self):
    a=c();b=c('1/4');b['domain']=['-2','3','-3','3'];self.assertRaises(Invalid,S.plan,[('a',a),('b',b)],['1/2'])
 def test_report_mutation(self):
    for key,val in [('response_epoch',0),('register_pin',None),('reserved',None)]:
      r=copy.deepcopy(EX);r['records'][0][key]=val;r['report_sha256']=S.report_hash(r);self.assertRaises(Invalid,S.validate_report,r)
    r=copy.deepcopy(EX);r['comparison']['rows'][0]['derived']=['0','0'];r['report_sha256']=S.report_hash(r);self.assertRaises(Invalid,S.validate_report,r)
 def test_stop_before(self):
    with tempfile.TemporaryDirectory() as d:
      p=S.plan([('d',c())],['1/2']);e=threading.Event();e.set();r=S.run(p,Path(d)/'run',e);self.assertEqual(r['records'],[]);self.assertTrue((Path(d)/'run/report.json').exists())
 def test_real_run_and_no_overwrite(self):
    with tempfile.TemporaryDirectory() as d:
      p=S.plan([('d',c())],['1/2'],1,9);f=Path(d)/'run';r=S.run(p,f);self.assertEqual(r['records'][0]['outcome'],'COMPLETE');self.assertEqual(r['records'][0]['reserved'],p['total']);s=S.B.Session.attach(f/'case-01',r['records'][0]['register_pin']);self.assertEqual(s.status()['authority']['reserved'],p['total']);self.assertRaises(FileExistsError,S.run,p,f)
 def test_stop_after_commit(self):
    with tempfile.TemporaryDirectory() as d:
      p=S.plan([('d',c())],['1/2','1'],2,9);e=threading.Event();original=S.B.Session.compute
      def stop(s,w):v=original(s,w);e.set();return v
      with patch.object(S.B.Session,'compute',stop):r=S.run(p,Path(d)/'run',e)
      self.assertEqual(len(r['records']),1);self.assertEqual(r['records'][0]['outcome'],'STOPPED');self.assertEqual(r['records'][0]['epochs'],1);self.assertIsNone(r['records'][0]['response'])
 def test_real_transfer(self):
    r=load((ROOT/'A17c_transfer_example.json').read_bytes(),S.MAX_REPORT);S.validate_report(r);self.assertEqual(r['comparison']['rows'][1]['raw'],['0','36']);self.assertEqual(r['comparison']['rows'][1]['derived'],['9','36']);self.assertEqual(S.compare(r['records']),O.compare(r['records']))
 def test_html(self):
    h=H.render(EX);self.assertIn('kein frischer Replay',h);self.assertIn('Paarweise Flächendifferenzen',h);self.assertNotIn('<script',h);self.assertIn(EX['report_sha256'],h)
if __name__=='__main__':unittest.main()
