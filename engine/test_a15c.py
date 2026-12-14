import unittest,tempfile,sqlite3,os,signal,shutil,multiprocessing as mp
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
import a15c_store as S
from cg_contract import Invalid,canonical,load
K=b'\x91'*32 # deterministic test-only key; never a deployment key
C=dict(work=17,cpu=4,seconds=15,ops=2_000_000,bits=8192,memory=256)
A=S.B.profile(cpu=10,seconds=20,ops=4_000_000)
T=dict(zip(S.FIELDS,(120,500,500,100_000_000)))
CLAIM=Path(__file__).resolve().parent/'examples/companion-4.json'

def crash(path,head):
    # actual SIGKILL after committed RUNNING transition and before new compute
    with patch.object(S.J,'execute',side_effect=lambda *a,**k:os.kill(os.getpid(),signal.SIGKILL)):
        S.perform(path,K,head)

def contender(path,head,q):
    try:q.put(S.reserve(path,K,head,C,A)['status'])
    except Exception as e:q.put(type(e).__name__)

class Store(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.p=Path(self.tmp.name)/'store.sqlite';self.z=S.init(self.p,K,CLAIM,T)
    def reserve(self):self.z=S.reserve(self.p,K,self.z['head'],C,A);return self.z
    def run_epoch(self):self.reserve();self.z=S.perform(self.p,K,self.z['head']);self.assertEqual(self.z['status'],'COMMITTED');return self.z
    def test_genesis(self):self.assertEqual(S.status(self.p,K,self.z['head']),self.z);self.assertEqual(self.z['sequence'],0);self.assertEqual(self.z['math'],'NOT_REPLAYED_BY_STATUS')
    def test_existing_init(self):
        with self.assertRaises(FileExistsError):S.init(self.p,K,CLAIM,T)
    def test_wrong_key_and_pin(self):
        for key,head in [(b'x'*32,self.z['head']),(K,'a'*64),(K,None)]:
            with self.assertRaises(Invalid):S.status(self.p,key,head)
    def test_reservation_includes_replay(self):
        self.reserve();self.assertEqual(self.z['reserved'],dict(zip(S.FIELDS,(17,22,35,10_000_000))))
        self.z=S.perform(self.p,K,self.z['head']);self.assertEqual(self.z['status'],'COMMITTED');self.reserve();self.assertEqual(self.z['reserved'],dict(zip(S.FIELDS,(34,54,90,24_000_000))))
    def test_two_epochs_and_view(self):
        self.run_epoch();old=S.result_view(self.p,K,self.z['head']);self.run_epoch();new=S.result_view(self.p,K,self.z['head']);self.assertFalse(new['fresh_replay']);self.assertEqual(new['assurance'],'STORED_DUAL_MATH_REPLAY');self.assertEqual(new['interval'],['45/4','36']);self.assertEqual(old['interval'],['9/2','36']);self.assertEqual(S.export_snapshot(self.p,K,self.z['head'])['job']['events'][-1]['status'],'COMMITTED')
    def test_pending_and_abandon(self):
        self.reserve();h=self.z['head'];used=self.z['reserved'];
        with self.assertRaises(Invalid):S.reserve(self.p,K,h,C,A)
        self.z=S.abandon(self.p,K,h);self.assertEqual(self.z['sequence'],2);self.assertEqual(self.z['reserved'],used)
        with self.assertRaises(Invalid):S.perform(self.p,K,self.z['head'])
    def test_budget_reject_before_work(self):
        p=self.p.with_name('small');z=S.init(p,K,CLAIM,dict(zip(S.FIELDS,(17,21,35,10_000_000))))
        with self.assertRaisesRegex(Invalid,'GLOBAL_BUDGET'):S.reserve(p,K,z['head'],C,A)
        self.assertEqual(S.status(p,K,z['head']),z)
    def test_post_replay_failure_retains_snapshot(self):
        self.run_epoch();old=self.z['snapshot_sha256'];self.reserve();real=S.B.audit;calls=[]
        def fault(*args,**kw):
            calls.append(1)
            if len(calls)==2:raise Invalid('INJECTED_POST_REPLAY_FAILURE')
            return real(*args,**kw)
        with patch.object(S.B,'audit',side_effect=fault):self.z=S.perform(self.p,K,self.z['head'])
        self.assertEqual(self.z['status'],'FAILED');self.assertEqual(self.z['snapshot_sha256'],old);self.assertEqual(self.z['reserved']['probes'],34);self.assertEqual(S.result_view(self.p,K,self.z['head'])['job_status'],'FAILED')
    def test_actual_meter_exhaustion(self):
        a={**A,'ops':1};self.z=S.reserve(self.p,K,self.z['head'],C,a);self.z=S.perform(self.p,K,self.z['head']);self.assertEqual(self.z['status'],'FAILED');self.assertIsNone(self.z['snapshot_sha256'])
    def test_actual_process_crash(self):
        self.run_epoch();old=self.z['snapshot_sha256'];self.reserve();head=self.z['head'];p=mp.get_context('fork').Process(target=crash,args=(self.p,head));p.start();p.join(20);self.assertEqual(p.exitcode,-signal.SIGKILL)
        z=S.recover_status(self.p,K,head);self.assertEqual(z['status'],'RUNNING');self.assertEqual(z['snapshot_sha256'],old)
        with self.assertRaises(Invalid):S.perform(self.p,K,z['head'])
        self.z=S.abandon(self.p,K,z['head']);self.assertEqual(self.z['reserved']['probes'],34);self.assertEqual(self.z['snapshot_sha256'],old);self.run_epoch();self.assertEqual(self.z['reserved']['probes'],51)
    def test_concurrent_reservation(self):
        ctx=mp.get_context('fork');q=ctx.Queue();ps=[ctx.Process(target=contender,args=(self.p,self.z['head'],q)) for _ in range(2)]
        for p in ps:p.start()
        for p in ps:p.join(10);self.assertEqual(p.exitcode,0)
        self.assertCountEqual([q.get(timeout=2),q.get(timeout=2)],['RESERVED','Invalid']);z=S.recover_status(self.p,K,self.z['head']);self.assertEqual(z['reserved']['probes'],17);q.close();q.join_thread()
    def test_old_database_rejected_by_latest_pin(self):
        old=self.p.with_name('old');shutil.copyfile(self.p,old);self.reserve();latest=self.z['head'];
        with self.assertRaisesRegex(Invalid,'EXTERNAL_HEAD_MISMATCH'):S.status(old,K,latest)
    def test_recovery_after_lost_final_response(self):
        self.reserve();head=self.z['head'];self.z=S.perform(self.p,K,head);r=S.recover_status(self.p,K,head);self.assertEqual(r['head'],self.z['head']);self.assertIn('OPERATOR_APPROVAL',r['recovery'])
    def test_old_pin_not_freshness_proof(self):
        old=self.p.with_name('old');shutil.copyfile(self.p,old);old_head=self.z['head'];self.reserve();self.assertEqual(S.status(old,K,old_head)['sequence'],0)
    def test_transaction_rollback(self):
        with self.assertRaises(RuntimeError):
            with S.tx(self.p) as db:
                db.execute('UPDATE state SET head=?',('0'*64,));raise RuntimeError('injected before commit')
        self.assertEqual(S.status(self.p,K,self.z['head']),self.z)
    def test_metadata_tamper(self):
        with closing(sqlite3.connect(self.p)) as db, db:
            raw=db.execute('SELECT meta FROM state').fetchone()[0];s=load(raw,S.META_CAP);s['limits']['probes']+=1;db.execute('UPDATE state SET meta=?',(canonical(s),))
        with self.assertRaisesRegex(Invalid,'AUTHENTICATION'):S.status(self.p,K,self.z['head'])
    def test_snapshot_tamper(self):
        self.run_epoch()
        with closing(sqlite3.connect(self.p)) as db, db:db.execute('UPDATE state SET snapshot=?',(b'{}',))
        with self.assertRaisesRegex(Invalid,'SNAPSHOT_BINDING'):S.status(self.p,K,self.z['head'])
    def test_key_creation(self):
        p=self.p.with_name('key');S.keygen(p);self.assertEqual(len(S.key_read(p)),32);self.assertEqual(p.stat().st_mode & 0o777,0o600)
        with self.assertRaises(FileExistsError):S.keygen(p)
    def test_journal_settings(self):
        with S.tx(self.p) as db:self.assertEqual(db.execute('PRAGMA journal_mode').fetchone()[0],'delete');self.assertEqual(db.execute('PRAGMA synchronous').fetchone()[0],3)
    def test_bool_config(self):
        with self.assertRaises(Invalid):S.reserve(self.p,K,self.z['head'],{**C,'cpu':True},A)
    def test_missing_store_not_created(self):
        p=self.p.with_name('missing');
        with self.assertRaises(sqlite3.Error):S.status(p,K,self.z['head'])
        self.assertFalse(p.exists())
    def test_no_snapshot_view(self):
        with self.assertRaises(Invalid):S.result_view(self.p,K,self.z['head'])
if __name__=='__main__':unittest.main()
