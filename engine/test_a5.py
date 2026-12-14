import copy, json, random, tempfile, time, unittest, zipfile
from pathlib import Path
from fractions import Fraction as F
import cg_generate as G,cg_verify as V,a4,kreiss,a5_assure,run_a5
from cg_contract import *
from benchmark_a5 import load_module,BASE_PIN
ROOT=Path(__file__).resolve().parent
J=json.loads((ROOT/'jordan_claim.json').read_text())
B=json.loads((ROOT/'bernstein_claim.json').read_text())
W={**J,'matrix':[[['0','0'],['1/10','0']],[['1/20','0'],['0','0']]],'epsilon':'1','domain':['-1/100','1/100','-1/100','1/100'],'depth':0,'budget':1,'target_unknown':'0'}
class TestA5(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.tmp=tempfile.TemporaryDirectory();p=Path(cls.tmp.name);z=ROOT/'A4_baseline.zip';need(sha(z.read_bytes())==BASE_PIN,'BASELINE_PIN')
    with zipfile.ZipFile(z) as f:
        for name in ('cg_generate.py','cg_verify.py','a4.py'):(p/name).write_bytes(f.read(name))
    cls.bg,cls.bv,cls.ba=[load_module('a4_'+n,p/(n+'.py')) for n in ('cg_generate','cg_verify','a4')]
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def test_gram_differential(self):
    rng=random.Random(1305)
    for n in range(1,9):
        for i in range(3):
            o={**B,'matrix':[[[str(F(rng.randint(-5,5),3)),str(F(rng.randint(-7,7),5))] for j in range(n)] for k in range(n)]};q=parse(o);z=(F(i-1,7),F(i+1,11))
            self.assertEqual(G.gram(q,z,F(1,17)),self.bg.gram(q,z,F(1,17)));self.assertEqual(V.real_gram(q,z),self.bv.real_gram(q,z))
 def test_bernstein_differential(self):
    for n in range(1,9):
        o={**B,'matrix':[[[str(F(i-j,3)),str(F(i+j,5))] for j in range(n)] for i in range(n)]};q=parse(o)
        self.assertEqual(list(V.bernstein_controls(q,q.domain)),list(self.bv.bernstein_controls(q,q.domain)))
 def test_symmetric_bareiss(self):
    rng=random.Random(239)
    for n in range(1,17):
        for _ in range(3):
            m=[[F(rng.randint(-8,8),7) for _ in range(n)] for _ in range(n)];h=[[sum(row[i]*row[j] for row in m)-(F(1,11) if i==j else 0) for j in range(n)] for i in range(n)]
            self.assertEqual(V.positive(h),self.bv.positive(h))
 def test_classification_differential(self):
    rng=random.Random(351)
    for n in range(1,9):
        for k in range(4):
            x=F(k-2,3);o={**B,'domain':list(map(str,(x,x+F(1,2),F(-1,7),F(3,7)))),'matrix':[[[str(F(rng.randint(-4,4),5)),str(F(rng.randint(-4,4),7))] for j in range(n)] for i in range(n)]};q=parse(o);leaf=G.classify(q,q.domain)
            self.assertEqual(leaf,self.bg.classify(q,q.domain));self.assertEqual(V.policy_tag(q,q.domain),self.bv.policy_tag(q,q.domain));self.assertEqual(V.check_leaf(q,q.domain,leaf),leaf['tag'])
 def test_certificates_byte_equal(self):
    for o in (J,B,W):
        c=G.solve(o);self.assertEqual(canonical(c),canonical(self.bg.solve(o)));self.assertEqual(V.verify(o,c),self.bv.verify(o,c));p=a4.build(o,c);self.assertEqual(a4.enc(p),self.ba.enc(p))
 def test_cache_immutable(self):
    q=parse(B);z=(F(0),F(0));h=V.real_gram(q,z);h[0][0]+=1;self.assertNotEqual(h,V.real_gram(q,z))
 def test_shift_metamorphic(self):
    q=parse(B);d=F(2,3);o=copy.deepcopy(B)
    for i in range(q.n):o['matrix'][i][i][0]=str(F(o['matrix'][i][i][0])+d)
    o['domain'][0]=str(F(o['domain'][0])+d);o['domain'][1]=str(F(o['domain'][1])+d)
    p=parse(o);self.assertEqual(G.classify(q,q.domain),G.classify(p,p.domain))
 def test_epsilon_zero(self):
    o={**J,'epsilon':'0','depth':2,'budget':4};c=G.solve(o);r=V.verify(o,c);self.assertEqual(r['front'][-1]['area_lower'],'0')
 def test_semantic_alternate_witness(self):
    c=G.solve(W);p=a4.build(W,c);r=a5_assure.verified_receipt(W,c,p);d=copy.deepcopy(c);leaf=d['search_map'][0]['leaf'];self.assertEqual(leaf['method'],'VECTOR');leaf['witness']=[[str(2*F(v)) for v in pair] for pair in leaf['witness']];d['front'][0]['tree']=copy.deepcopy(leaf);q=parse(W);d['root_merkle']=sha(canonical({'profile':'cg-a3-node-v1','box':W['domain'],'depth':q.depth,'leaf':leaf,'front':[[1,'0']],'children':[]}));p2=a4.build(W,d);r2=a5_assure.verified_receipt(W,d,p2);self.assertNotEqual(r['a3_proof_sha256'],r2['a3_proof_sha256']);self.assertNotEqual(r['a4_proof_sha256'],r2['a4_proof_sha256']);self.assertEqual(r['semantic_sha256'],r2['semantic_sha256'])
 def test_semantic_claim_binding(self):
    c=G.solve(W);p=a4.build(W,c);o={**W,'target_unknown':'1'};c2=G.solve(o);p2=a4.build(o,c2);self.assertNotEqual(a5_assure.verified_receipt(W,c,p)['semantic_sha256'],a5_assure.verified_receipt(o,c2,p2)['semantic_sha256'])
 def test_semantic_invalid_proof(self):
    c=G.solve(W);p=a4.build(W,c);c['root_merkle']='0'*64
    with self.assertRaises(Invalid):a5_assure.verified_receipt(W,c,p)
 def test_enc_equivalent(self):
    obj={'z':[{'b':1,'a':'x'},None],'a':'test'};self.assertEqual(a4.enc(obj),self.ba.enc(obj))
 def test_qualified_runner(self):
    r=run_a5.execute(ROOT/'bernstein_claim.json',10);self.assertEqual(r['receipt']['math'],'PASS_SCOPED');self.assertEqual(r['receipt']['a4_proof_sha256'],sha(canonical(r['a4_certificate'])));self.assertEqual(r['release'],'HOLD')
 def worker(self,code,seconds=3,cap=100):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'worker.py';p.write_text(code);return run_a5.bounded_worker(p,[],time.monotonic()+seconds,out_limit=cap,err_limit=cap)
 def test_worker_positive(self):self.assertEqual(self.worker('print("ok")'),b'ok\n')
 def test_worker_stdout_limit(self):
    with self.assertRaisesRegex(Invalid,'LIMIT'):self.worker('print("x"*1000)')
 def test_worker_stderr_limit(self):
    with self.assertRaisesRegex(Invalid,'LIMIT'):self.worker('import sys;print("x"*1000,file=sys.stderr)')
 def test_worker_timeout(self):
    with self.assertRaisesRegex(Invalid,'TIMEOUT'):self.worker('import time;time.sleep(2)',seconds=.15)
 def test_worker_nonzero(self):
    with self.assertRaisesRegex(Invalid,'FAILED'):self.worker('raise SystemExit(3)')
 def test_kreiss_exact(self):
    c=kreiss.certificate(J,['1','0'],[['1','0'],['1/4','0']]);self.assertEqual(c['lower_squared'],'17/4');self.assertEqual(kreiss.verify(J,c),'17/4')
 def test_kreiss_scale(self):self.assertEqual(kreiss.lower_squared(J,['1','0'],[['2','0'],['1/2','0']]),F(17,4))
 def test_kreiss_singular(self):
    o={**J,'matrix':[[['1','0'],['0','0']],[['0','0'],['0','0']]]}
    with self.assertRaisesRegex(Invalid,'SINGULAR'):kreiss.lower_squared(o,['1','0'],[['0','0'],['1','0']])
 def test_kreiss_wrong_bound(self):
    c=kreiss.certificate(J,['1','0'],[['1','0'],['1/4','0']]);c['lower_squared']='5'
    with self.assertRaisesRegex(Invalid,'BOUND_MISMATCH'):kreiss.verify(J,c)
 def test_kreiss_invalid(self):
    for z,w in [(['0','0'],[['1','0'],['0','0']]),(['1','0'],[['0','0'],['0','0']])]:
        with self.assertRaises(Invalid):kreiss.lower_squared(J,z,w)
if __name__=='__main__':unittest.main()
