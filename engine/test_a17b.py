import unittest,tempfile,copy,threading
from pathlib import Path
from unittest.mock import patch
import a17_studio_core as old
import a17b_core as B
from cg_contract import Invalid,canonical,sha
D=B.D
class Tests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def create(self,cls=B.Session,**kw):return cls.create(self.p/'run',B.template('diagonal'),**kw)
 def test_empty_query_red_green(self):
  s=self.create(old.Session);p=s.pin
  with self.assertRaises(Invalid):s.query()
  self.assertTrue(D.recover_register(s.reg,s.key,p)['pending'])
  t=B.Session.create(self.p/'new',s.claim);pin=t.pin
  with self.assertRaises(Invalid):t.query()
  self.assertEqual(t.pin,pin);self.assertFalse(t.status()['register']['pending']);self.assertFalse(t.blocked)
  t.compute();self.assertIsNotNone(t.query())
 def test_budget_preflight(self):
  s=self.create(total=dict(probes=1,cpu_s=500,wall_s=500,arithmetic_calls=100000000));pin=s.pin
  with self.assertRaises(Invalid):s.compute(17)
  self.assertEqual(s.pin,pin);self.assertFalse(s.status()['register']['pending'])
 def test_invalid_create(self):
  with self.assertRaises(Invalid):self.create(total={})
  self.assertFalse((self.p/'run').exists())
 def test_stop_before(self):
  s=self.create();p=s.pin;e=threading.Event();e.set();self.assertEqual(s.compute_and_query(17,e)['outcome'],'STOPPED_BEFORE_COMPUTE');self.assertEqual(s.pin,p)
 def test_stop_after(self):
  s=self.create();e=threading.Event();compute=s.compute
  def call(w):compute(w);e.set()
  with patch.object(s,'compute',side_effect=call):v=s.compute_and_query(17,e)
  self.assertEqual(v['outcome'],'STOPPED_AFTER_COMMIT');self.assertEqual(v['status']['authority']['status'],'COMMITTED');self.assertIsNone(v['response']);self.assertEqual(v['status']['authority']['reserved']['cpu_s'],22)
 def test_query_budget_after_commit(self):
  s=self.create(total=dict(probes=120,cpu_s=22,wall_s=500,arithmetic_calls=100000000));v=s.compute_and_query(17,threading.Event());self.assertEqual(v['outcome'],'COMMITTED_QUERY_NOT_AVAILABLE');self.assertFalse(s.blocked);self.assertEqual(v['status']['authority']['status'],'COMMITTED')
 def test_missing_authority_red_green(self):
  s=self.create();s.compute();r=s.query();b=s.backup(self.p/'backup');active=Path(s.status()['register']['active']);active.unlink()
  with self.assertRaises((OSError,Invalid)):old.Session.attach(s.folder,s.pin)
  t=B.Session.attach(s.folder,s.pin);self.assertTrue(t.recovery_only);self.assertIsNone(t.status()['authority'])
  with self.assertRaises(Invalid):t.compute()
  t.activate(self.p/'backup',b['database_sha256'],self.p/'restore');self.assertFalse(t.recovery_only);self.assertEqual(t.query()['data'],r['data'])
 def test_pending_reconcile(self):
  s=self.create();r=s.status()['register'];args=B.load((B.ROOT/'a16d_examples/compute.json').read_bytes());m,h=D.read(s.reg,s.key,s.pin);h=D.begin(s.reg,s.key,m,h,'reserve',args,0);v=D.X.reserve(r['active'],s.key,r['authority_head'],args['kind'],args['args']);t=B.Session.attach(s.folder,h);self.assertTrue(t.recovery_only);c=t.recovery_candidate();self.assertEqual(c['observed'],v['head']);t.reconcile(c['observed']);self.assertFalse(t.recovery_only);self.assertEqual(t.status()['authority']['status'],'RESERVED');t.op('abandon');self.assertEqual(t.status()['authority']['status'],'ABANDONED')
 def test_stale_pin(self):
  s=self.create();h=s.pin;s.compute()
  with self.assertRaises(Invalid):B.Session.attach(s.folder,h)
 def test_atomic_export_fail(self):
  p=self.p/'out';
  with patch.object(old,'publish_new',side_effect=OSError('injected')):
   with self.assertRaises(OSError):B.publish_new(p,b'abc')
  self.assertFalse(p.exists());B.publish_new(p,b'abc');
  with self.assertRaises(FileExistsError):B.publish_new(p,b'other')
  self.assertEqual(p.read_bytes(),b'abc')
 def test_metadata_red_green(self):
  s=self.create();s.compute();r=s.query()
  for k,v in [('epsilon','999'),('dimension',8),('scope','GLOBAL_STABILITY'),('optimization','PROVEN')]:
   m=copy.deepcopy(r);m[k]=v;m['response_sha256']=sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:v for k,v in m.items() if k!='response_sha256'}));old.validate_partition(s.claim,m)
   with self.assertRaises(Invalid):B.validate_partition(s.claim,m)
 def test_geometry_exact_match(self):
  s=self.create();s.compute();r=s.query();self.assertEqual(B.geometry(s.claim,r),old.geometry(s.claim,r))
if __name__=='__main__':unittest.main()
