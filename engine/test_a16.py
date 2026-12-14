import copy, tempfile, unittest, sqlite3, json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from fractions import Fraction as F
import a16_consumer as A
import a15c_store as S
from cg_contract import canonical,load,sha,Invalid
from test_a15c import C,A as AUDIT,T,CLAIM,K

def req(consumer,claim,params=None):
    return canonical({'schema':A.REQUEST,'consumer':consumer,'operation':A.REGISTRY[consumer].operation,'claim_sha256':claim,'params':params or {}})

class Consumer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(cls.tmp.cleanup);cls.path=Path(cls.tmp.name)/'run.sqlite';cls.z=S.init(cls.path,K,CLAIM,T);cls.initial=cls.z['head'];cls.z=S.reserve(cls.path,K,cls.z['head'],C,AUDIT);cls.z=S.perform(cls.path,K,cls.z['head']);cls.z=S.reserve(cls.path,K,cls.z['head'],C,AUDIT);cls.z=S.perform(cls.path,K,cls.z['head']);A.need(cls.z['status']=='COMMITTED','TEST_SETUP_COMMIT');cls.h=cls.z['head'];cls.claim=cls.z['claim_sha256']
    def get(self,c,p=None):return A.query(self.path,K,self.h,req(c,self.claim,p))
    def test_registry(self):self.assertEqual(len(A.registry()['capabilities']),5);self.assertFalse(A.registry()['fresh_replay'])
    def test_area(self):
        r=self.get('research-engine');self.assertEqual(r['data']['interval'],['45/4','36']);self.assertEqual(r['data']['unknown_fraction'],'11/16');self.assertEqual(r['release'],'HOLD');self.assertFalse(r['fresh_replay']);self.assertEqual(r['response_sha256'],sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:v for k,v in r.items() if k!='response_sha256'})))
    def test_whole_window(self):
        r=self.get('q-forge',{'window':['-3','3','-3','3']});self.assertEqual(r['data']['interval'],self.get('research-engine')['data']['interval']);self.assertFalse(r['data']['closed_window_excluded'])
    def test_window_clip(self):
        r=self.get('q-forge',{'window':['-3','0','-3','0']});d=r['data'];self.assertEqual(d['window_area'],'9');self.assertEqual(sum(F(d[x]) for x in ('inside_area','outside_area','unknown_area')),9)
    def test_boundary_zero_area_not_exclusion(self):
        rows=[('0',(F(0),F(1),F(0),F(1)),'OUTSIDE'),('1',(F(1),F(2),F(0),F(1)),'UNKNOWN')];self.assertEqual(A.intervals(rows,rows[0][1])['interval'],['0','0']);self.assertEqual(A.point_result(rows,SimpleNamespace(domain=(F(0),F(2),F(0),F(1)),eps=F(1)),(F(1),F(1,2)))['classification'],'OUTSIDE')
    def test_point(self):
        cells=self.get('3d-factory')['data']['cells'];b=next(x['box'] for x in cells if x['tag']=='INSIDE');p=[str((F(b[0])+F(b[1]))/2),str((F(b[2])+F(b[3]))/2)];r=self.get('liouscope',{'point':p});self.assertEqual(r['data']['classification'],'INSIDE');self.assertEqual(r['data']['resolvent_2norm']['threshold'],'2');self.assertEqual(r['data']['resolvent_2norm']['relation'],'GE')
    def test_zero_epsilon(self):
        b=tuple(map(F,[0,1,0,1]));q=SimpleNamespace(domain=b,eps=F(0));p=(F(1,2),F(1,2))
        for t,rel in [('INSIDE','SINGULAR'),('OUTSIDE','NONSINGULAR'),('UNKNOWN','NOT_ESTABLISHED')]:self.assertEqual(A.point_result([('',b,t)],q,p)['resolvent_2norm']['relation'],rel)
    def test_contradictory_boundary(self):
        b=tuple(map(F,[0,1,0,1]));q=SimpleNamespace(domain=b,eps=F(1));
        with self.assertRaisesRegex(Invalid,'CONTRADICTORY'):A.point_result([('0',b,'INSIDE'),('1',b,'OUTSIDE')],q,(F(0),F(0)))
    def test_evidence(self):
        r=self.get('validator-engine');self.assertEqual(r['data']['committed_replayed'],2);self.assertEqual(r['data']['history'],'DUAL_MATH_REPLAYED');self.assertEqual(r['snapshot_sha256'],self.z['snapshot_sha256']);self.assertNotIn('source_runtime',r['data'])
    def test_wrong_claim(self):
        with self.assertRaisesRegex(Invalid,'REQUEST_CLAIM_MISMATCH'):A.query(self.path,K,self.h,req('research-engine','0'*64))
    def test_wrong_pin_key(self):
        for k,h in [(K,'0'*64),(b'x'*32,self.h)]:
            with self.assertRaises(Invalid):A.query(self.path,k,h,req('research-engine',self.claim))
    def test_requests(self):
        base=load(req('research-engine',self.claim))
        for delta in [{'schema':'cg-a16-request-v2'},{'consumer':'unknown'},{'operation':'point_resolvent'},{'params':{'fresh_replay':True}},{'extra':0}]:
            with self.assertRaises(Invalid):A.request(canonical({**base,**delta}))
        for raw in [b'{"schema":1,"schema":2}',b'{"a":2.0}',b'x'*65537]:
            with self.assertRaises(Invalid):A.request(raw)
    def test_point_and_window_contract(self):
        for c,p in [('q-forge',{'window':['0','0','0','1']}),('q-forge',{'window':['-4','0','-3','0']}),('liouscope',{'point':['4','0']}),('liouscope',{'point':['2/4','0']}),('liouscope',{'point':[0,'0']}),('liouscope',{'point':['0']})]:
            with self.assertRaises(Invalid):self.get(c,p)
    def test_no_fresh_replay(self):
        with patch.object(S.B,'audit',side_effect=AssertionError('unexpected replay')),patch.object(S.J,'execute',side_effect=AssertionError('unexpected compute')):self.get('research-engine')
    def test_previous_commit_after_abandon(self):
        p=Path(self.tmp.name)/'copy.sqlite';src=sqlite3.connect(self.path);dst=sqlite3.connect(p);src.backup(dst);src.close();dst.close();z=S.reserve(p,K,self.h,C,AUDIT);z=S.abandon(p,K,z['head']);r=A.query(p,K,z['head'],req('research-engine',self.claim));self.assertEqual(r['latest_operation'],'ABANDONED');self.assertTrue(r['result_is_previous_commit']);self.assertEqual(r['data']['interval'],['45/4','36'])
    def test_no_snapshot(self):
        p=Path(self.tmp.name)/'empty.sqlite';z=S.init(p,K,CLAIM,T)
        with self.assertRaisesRegex(Invalid,'NO_SNAPSHOT'):A.query(p,K,z['head'],req('research-engine',z['claim_sha256']))
    def test_readonly(self):
        before=self.path.read_bytes();self.get('research-engine');self.assertEqual(before,self.path.read_bytes())
    def test_partition_clipped_exact(self):
        cells=self.get('3d-factory')['data']['cells'];rows=[(x['path'],tuple(map(F,x['box'])),x['tag']) for x in cells];q=F(1,3)
        for i in range(-8,8):
            w=(i*q,(i+1)*q,F(-2),F(2));d=A.intervals(rows,w);self.assertEqual(F(d['window_area']),F(4,3));self.assertLessEqual(F(d['interval'][0]),F(d['interval'][1]))
    def test_request_binding(self):
        r=self.get('liouscope',{'point':['0','0']});self.assertEqual(r['request_sha256'],sha(req('liouscope',self.claim,{'point':['0','0']})))
    def test_schema(self):
        try:import jsonschema
        except ImportError:self.skipTest('optional jsonschema unavailable')
        base=Path(__file__).parent/'a16_schemas';rs=json.loads((base/'request.json').read_text());os=json.loads((base/'response.json').read_text());jsonschema.Draft202012Validator.check_schema(rs);jsonschema.Draft202012Validator.check_schema(os)
        for c,p in [('research-engine',{}),('q-forge',{'window':['-1','1','-1','1']}),('liouscope',{'point':['0','0']}),('validator-engine',{}),('3d-factory',{})]:
            jsonschema.validate(load(req(c,self.claim,p)),rs);jsonschema.validate(self.get(c,p),os)
if __name__=='__main__':unittest.main()
