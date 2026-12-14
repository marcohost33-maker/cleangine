import unittest,tempfile,shutil,sqlite3,os,signal,multiprocessing as mp
from pathlib import Path
from unittest.mock import patch
from cg_contract import Invalid,canonical,load
import a16d_recovery as D
from test_a16c import K,CLAIM,T,COMPUTE,A
X=D.X
LIMIT=dict(calls=12,cpu_s=120,wall_s=240,arithmetic_calls=48_000_000)
ARGS={'kind':'compute','args':COMPUTE}
def crash_after_reserve(reg,pin):
    real=X.reserve
    def die(*a,**kw):real(*a,**kw);os.kill(os.getpid(),signal.SIGKILL)
    with patch.object(X,'reserve',side_effect=die):D.operate(reg,K,pin,'reserve',ARGS)
def crash_after_publish(reg,pin,dest,source,digest):
    real=D.R.publish
    def die(*a,**kw):real(*a,**kw);os.kill(os.getpid(),signal.SIGKILL)
    with patch.object(D.R,'publish',side_effect=die):D.recovery(reg,K,pin,'activate',dest,A,20,source=source,expected_sha=digest)
class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.base=Path(cls.tmp.name)/'base';z=X.init(cls.base,K,CLAIM,T);cls.gen=z;z=X.reserve(cls.base,K,z['head'],'compute',COMPUTE);z=X.perform(cls.base,K,z['head']);z=X.reserve(cls.base,K,z['head'],'replay',{'profile':A,'seconds':20});cls.done=X.perform(cls.base,K,z['head']);cls.done=X.status(cls.base,K,cls.done['head'])
        if cls.done['status']!='COMMITTED':raise RuntimeError('fixture')
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=Path(self.tmp.name);self.p=self.d/'authority';shutil.copyfile(self.base,self.p);self.reg=self.d/'register';self.z=D.enroll(self.reg,K,self.p,self.done['head'],LIMIT)
    def pin(self):return self.z['register_head']
    def backup(self):
        self.b=self.d/'backup';self.z=D.recovery(self.reg,K,self.pin(),'backup',self.b,A,20);self.assertNotIn('error',self.z);return self.z['receipt']
    def activate(self,r):
        self.dst=self.d/'restored';self.z=D.recovery(self.reg,K,self.pin(),'activate',self.dst,A,20,source=self.b,expected_sha=r['database_sha256']);return self.z
    def op(self,k,args=None):self.z=D.operate(self.reg,K,self.pin(),k,args);return self.z
    def test_enroll(self):self.assertEqual(D.status(self.reg,K,self.pin()),self.z)
    def test_full_ledger(self):
        r=self.backup();self.assertEqual(r['authority'],self.done);self.assertEqual(r['math'],'FRESH_DUAL_REPLAY');self.assertEqual(X.status(self.b,K,self.done['head']),self.done);self.assertNotEqual(self.done['reserved'],self.done['inner_reserved'])
    def test_activate_continue(self):
        r=self.backup();z=self.activate(r);self.assertNotIn('error',z);self.assertEqual(z['generation'],1);self.assertEqual(D.digest(self.b),D.digest(self.dst));self.assertEqual(z['reserved']['calls'],2);self.op('reserve',ARGS);self.op('perform');self.assertEqual(self.z['authority']['status'],'COMMITTED');self.assertEqual(X.status(self.p,K,self.done['head']),self.done)
    def test_original_loss(self):r=self.backup();self.p.unlink();self.assertNotIn('error',self.activate(r))
    def test_bad_digest(self):
        self.backup();z=self.activate({'database_sha256':'0'*64});self.assertIn('error',z);self.assertEqual(z['reserved']['calls'],2);self.assertFalse(self.dst.exists())
    def test_old_backup(self):
        r=self.backup();self.op('reserve',ARGS);self.op('perform');h=self.z['authority_head'];z=self.activate(r);self.assertIn('error',z);self.assertEqual(z['authority_head'],h);self.assertEqual(z['generation'],0)
    def test_existing_destination(self):
        p=self.d/'exists';p.write_bytes(b'keep')
        with self.assertRaisesRegex(Invalid,'DESTINATION_EXISTS'):D.recovery(self.reg,K,self.pin(),'backup',p,A,20)
        self.assertEqual(p.read_bytes(),b'keep')
    def test_pending_backup(self):
        self.op('reserve',ARGS)
        with self.assertRaisesRegex(Invalid,'PENDING_OR_UNREADY'):D.recovery(self.reg,K,self.pin(),'backup',self.d/'b',A,20)
    def test_stale_pin(self):
        p=self.pin();self.backup()
        with self.assertRaisesRegex(Invalid,'STALE_REGISTER_PIN'):D.status(self.reg,K,p)
    def test_wrong_key(self):
        with self.assertRaisesRegex(Invalid,'REGISTER_HMAC'):D.status(self.reg,b'x'*32,self.pin())
    def test_tamper(self):
        o=load(self.reg.read_bytes(),D.CAP);o['state']['head']='a'*64;self.reg.write_bytes(canonical(o))
        with self.assertRaisesRegex(Invalid,'REGISTER_HMAC'):D.status(self.reg,K,self.pin())
    def test_budget(self):
        p=self.d/'low';v=D.enroll(p,K,self.p,self.done['head'],dict.fromkeys(D.FIELDS,0))
        with self.assertRaisesRegex(Invalid,'MAINTENANCE_BUDGET'):D.recovery(p,K,v['register_head'],'backup',self.d/'b',A,20)
    def test_meter(self):
        z=D.recovery(self.reg,K,self.pin(),'backup',self.d/'b',{**A,'ops':1},20);self.assertIn('error',z);self.assertEqual(z['reserved']['arithmetic_calls'],1)
    def test_crash_reserve(self):
        pin=self.pin();p=mp.get_context('fork').Process(target=crash_after_reserve,args=(self.reg,pin));p.start();p.join(15);self.assertEqual(p.exitcode,-signal.SIGKILL);self.z=D.recover_register(self.reg,K,pin);self.assertTrue(self.z['pending']);v=X.recover_status(self.p,K,self.done['head']);self.z=D.reconcile(self.reg,K,self.pin(),v['head']);self.op('abandon');self.assertEqual(self.z['authority']['status'],'ABANDONED')
    def test_crash_publication(self):
        r=self.backup();pin=self.pin();dst=self.d/'orphan';p=mp.get_context('fork').Process(target=crash_after_publish,args=(self.reg,pin,dst,self.b,r['database_sha256']));p.start();p.join(30);self.assertEqual(p.exitcode,-signal.SIGKILL);self.assertTrue(dst.exists());self.z=D.recover_register(self.reg,K,pin);self.assertTrue(self.z['pending']);self.z=D.reconcile(self.reg,K,self.pin(),self.done['head']);self.assertEqual(self.z['generation'],0);self.assertEqual(self.z['reserved']['calls'],2);self.assertEqual(self.z['active'],str(self.p))
    def test_lock(self):
        with D.A9.lock(self.reg):
            with self.assertRaisesRegex(Invalid,'CHECKPOINT_BUSY'):self.backup()
    def test_rollback_limit(self):
        raw=self.reg.read_bytes();pin=self.pin();self.backup();latest=self.pin();self.reg.write_bytes(raw)
        with self.assertRaises(Invalid):D.status(self.reg,K,latest)
        self.assertEqual(D.status(self.reg,K,pin)['reserved']['calls'],0)
    def test_existing_active_advanced(self):
        r=self.backup();X.reserve(self.p,K,self.done['head'],'compute',COMPUTE)
        with self.assertRaisesRegex(Invalid,'STALE_AUTHORITY_HEAD'):self.activate(r)
        self.assertFalse(self.dst.exists());self.assertEqual(D.status(self.reg,K,self.pin())['generation'],0)
    def test_lost_final_response(self):
        pin=self.pin();self.backup();v=D.recover_register(self.reg,K,pin);self.assertEqual(v['register_head'],self.pin());self.assertFalse(v['pending'])
    def test_legacy_bypass_limit(self):
        r=self.backup();self.activate(r);v=X.reserve(self.p,K,self.done['head'],'compute',COMPUTE);self.assertEqual(v['status'],'RESERVED');self.assertEqual(D.status(self.reg,K,self.pin())['active'],str(self.dst))
if __name__=='__main__':unittest.main()
