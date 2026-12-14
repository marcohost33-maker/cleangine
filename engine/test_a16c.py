import multiprocessing as mp, os, signal, sqlite3, tempfile, unittest, shutil
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import a16c_authority as X
from cg_contract import Invalid, canonical, sha, load
from test_a15c import K,C,A,T,CLAIM
COMPUTE={'compute':C,'audit':A}
REPLAY={'profile':A,'seconds':20}

def competitor(p,h,q):
    try:q.put(X.reserve(p,K,h,'compute',COMPUTE)['status'])
    except Exception as e:q.put(type(e).__name__)

def die(p,h):
    with patch.object(X.S,'reserve',side_effect=lambda *a,**kw:os.kill(os.getpid(),signal.SIGKILL)):
        X.perform(p,K,h)

class Authority(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.base=Path(cls.temp.name)/'authority';z=X.init(cls.base,K,CLAIM,T);cls.gen=z
        z=X.reserve(cls.base,K,z['head'],'compute',COMPUTE);cls.done=X.perform(cls.base,K,z['head']);
        if cls.done['status']!='COMMITTED':raise RuntimeError('fixture failed')
        with X.tx(cls.base) as db:cls.meta,cls.image,_,_=X.fetch(db,K,cls.done['head'])
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=Path(self.tmp.name);self.p=self.d/'authority';shutil.copyfile(self.base,self.p);self.z=self.done
    def reserve(self,kind='compute',args=COMPUTE):self.z=X.reserve(self.p,K,self.z['head'],kind,args);return self.z
    def perform(self,**kw):self.z=X.perform(self.p,K,self.z['head'],**kw);return self.z
    def query_args(self):
        with X.tx(self.p) as db:s,_,_,_=X.fetch(db,K,self.z['head'])
        claim=load(CLAIM.read_bytes());return {'request':{'schema':X.C.REQUEST,'consumer':'research-engine','operation':'area_interval','claim_sha256':sha(canonical(claim)),'params':{}},'cpu':2,'seconds':5,'memory':128}
    def test_genesis(self):
        p=self.d/'new';v=X.init(p,K,CLAIM,T);self.assertEqual(v['reserved'],X.ZERO);self.assertEqual(X.status(p,K,v['head']),v);self.assertEqual(v['adoption'],'READY')
    def test_existing_create(self):
        with self.assertRaises(FileExistsError):X.init(self.p,K,CLAIM,T)
    def test_stale_head(self):
        with self.assertRaisesRegex(Invalid,'STALE_AUTHORITY_HEAD'):X.status(self.p,K,self.gen['head'])
    def test_wrong_key(self):
        with self.assertRaisesRegex(Invalid,'AUTHORITY_HMAC'):X.status(self.p,b'x'*32,self.z['head'])
    def test_compute(self):
        self.reserve();self.perform();self.assertEqual(self.z['status'],'COMMITTED');self.assertNotEqual(self.z['inner_head'],self.done['inner_head']);self.assertEqual(self.z['reserved'],self.z['inner_reserved']);self.assertEqual(self.z['reserved']['probes'],34)
    def test_query_and_receipt(self):
        args=self.query_args();self.reserve('query',args);r=self.perform();self.assertEqual(r['status'],'COMMITTED');self.assertEqual(r['inner_head'],self.done['inner_head']);self.assertEqual(r['reserved']['cpu_s'],self.done['reserved']['cpu_s']+2);self.assertEqual(r['inner_reserved'],self.done['inner_reserved']);self.assertFalse(r['receipt']['response']['fresh_replay']);self.assertEqual(X.receipt(self.p,K,r['head'],1)['result']['receipt'],r['receipt'])
    def test_replay(self):
        self.reserve('replay',REPLAY);r=self.perform();self.assertEqual(r['status'],'COMMITTED');self.assertEqual(r['receipt']['math'],'FRESH_DUAL_REPLAY');self.assertEqual(r['inner_head'],self.done['inner_head']);self.assertEqual(r['reserved']['arithmetic_calls'],self.done['reserved']['arithmetic_calls']+A['ops'])
    def test_backup_restore_check(self):
        b=self.d/'backup';self.reserve('backup',REPLAY);r=self.perform(destination=b);self.assertEqual(r['delivery'],'PUBLISHED_ARCHIVE_ONLY');self.assertEqual(r['receipt']['database_sha256'],sha(b.read_bytes()));self.reserve('restore-check',{**REPLAY,'expected_sha256':sha(b.read_bytes())});r=self.perform(source=b);self.assertEqual(r['status'],'COMMITTED');self.assertEqual(r['inner_head'],self.done['inner_head']);self.assertEqual(r['receipt']['writer_activation'],'NOT_AUTHORIZED_RETIRE_OTHER_WRITERS')
    def test_old_backup_after_compute(self):
        b=self.d/'old';b.write_bytes(self.image);self.reserve();self.perform();head=self.z['inner_head'];self.reserve('restore-check',{**REPLAY,'expected_sha256':sha(b.read_bytes())});r=self.perform(source=b);self.assertEqual(r['status'],'FAILED');self.assertEqual(r['inner_head'],head)
    def test_failed_replay_keeps_budget(self):
        a={**REPLAY,'profile':{**A,'ops':1}};self.reserve('replay',a);r=self.perform();self.assertEqual(r['status'],'FAILED');self.assertEqual(r['inner_head'],self.done['inner_head']);self.assertEqual(r['reserved']['arithmetic_calls'],self.done['reserved']['arithmetic_calls']+1)
    def test_failed_compute_keeps_budget(self):
        self.reserve();r=self.z['reserved'];
        with patch.object(X.S,'perform',side_effect=RuntimeError('test')):self.perform()
        self.assertEqual(self.z['status'],'FAILED');self.assertEqual(self.z['reserved'],r);self.assertEqual(self.z['inner_head'],self.done['inner_head']);self.assertEqual(self.z['inner_reserved'],self.done['inner_reserved'])
    def test_retry_after_failure(self):
        self.reserve();
        with patch.object(X.S,'perform',side_effect=RuntimeError('test')):self.perform()
        self.reserve();self.perform();self.assertEqual(self.z['status'],'COMMITTED');self.assertEqual(self.z['reserved']['probes'],51);self.assertEqual(self.z['inner_reserved']['probes'],34)
    def test_pending_exclusion(self):
        self.reserve();
        with self.assertRaisesRegex(Invalid,'PENDING'):self.reserve('replay',REPLAY)
    def test_abandon_reserved(self):
        self.reserve();v=self.z['reserved'];r=X.abandon(self.p,K,self.z['head']);self.assertEqual(r['status'],'ABANDONED');self.assertEqual(r['reserved'],v);self.assertEqual(r['inner_head'],self.done['inner_head'])
    def test_real_crash(self):
        self.reserve();head=self.z['head'];v=self.z['reserved'];proc=mp.get_context('fork').Process(target=die,args=(self.p,head));proc.start();proc.join(10);self.assertEqual(proc.exitcode,-signal.SIGKILL);r=X.recover_status(self.p,K,head);self.assertEqual(r['status'],'RUNNING');self.assertEqual(r['reserved'],v);self.assertEqual(r['inner_head'],self.done['inner_head']);
        with self.assertRaisesRegex(Invalid,'NOT_RESERVED'):X.perform(self.p,K,r['head'])
        z=X.abandon(self.p,K,r['head']);self.assertEqual(z['status'],'ABANDONED');self.assertEqual(z['reserved'],v)
    def test_concurrent_reservation(self):
        ctx=mp.get_context('fork');q=ctx.Queue();ps=[ctx.Process(target=competitor,args=(self.p,self.z['head'],q)) for _ in range(2)]
        for p in ps:p.start()
        for p in ps:p.join(10);self.assertEqual(p.exitcode,0)
        self.assertEqual(sorted([q.get(timeout=2),q.get(timeout=2)]),['Invalid','RESERVED']);q.close();q.join_thread()
    def test_exclusive_perform_lock(self):
        self.reserve();
        with X._lock(self.p):
            with self.assertRaisesRegex(Invalid,'CHECKPOINT_BUSY'):self.perform()
            with self.assertRaisesRegex(Invalid,'CHECKPOINT_BUSY'):X.abandon(self.p,K,self.z['head'])
    def test_budget(self):
        p=self.d/'limited';z=X.init(p,K,CLAIM,dict(probes=1,cpu_s=1,wall_s=1,arithmetic_calls=1));
        with self.assertRaisesRegex(Invalid,'GLOBAL_BUDGET'):X.reserve(p,K,z['head'],'replay',REPLAY)
        self.assertEqual(X.status(p,K,z['head']),z)
    def test_migration(self):
        old=self.d/'legacy';old.write_bytes(self.image);p=self.d/'adopted';v=X.adopt(p,K,old,self.done['inner_head'],sha(self.image));self.assertEqual(v['adoption'],'REPLAY_REQUIRED');self.assertEqual(v['reserved'],self.done['inner_reserved']);
        with self.assertRaisesRegex(Invalid,'IMPORT_REPLAY_REQUIRED'):X.reserve(p,K,v['head'],'compute',COMPUTE)
        v=X.reserve(p,K,v['head'],'replay',REPLAY);v=X.perform(p,K,v['head']);self.assertEqual(v['adoption'],'READY');self.assertEqual(v['inner_reserved'],self.done['inner_reserved']);self.assertEqual(v['reserved']['arithmetic_calls'],self.done['inner_reserved']['arithmetic_calls']+A['ops']);v=X.reserve(p,K,v['head'],'compute',COMPUTE);v=X.perform(p,K,v['head']);self.assertEqual(v['status'],'COMMITTED');self.assertEqual(v['inner_reserved']['probes'],34);self.assertEqual(old.read_bytes(),self.image)
    def test_migration_bad_digest(self):
        old=self.d/'legacy';old.write_bytes(self.image)
        with self.assertRaisesRegex(Invalid,'ADOPTION_DIGEST'):X.adopt(self.d/'new',K,old,self.done['inner_head'],'0'*64)
    def test_migration_bad_head(self):
        old=self.d/'legacy';old.write_bytes(self.image)
        with self.assertRaisesRegex(Invalid,'EXTERNAL_HEAD'):X.adopt(self.d/'new',K,old,'0'*64,sha(self.image))
    def test_migration_failed_replay(self):
        old=self.d/'legacy';old.write_bytes(self.image);p=self.d/'new';v=X.adopt(p,K,old,self.done['inner_head'],sha(self.image));v=X.reserve(p,K,v['head'],'replay',{**REPLAY,'profile':{**A,'ops':1}});v=X.perform(p,K,v['head']);self.assertEqual(v['status'],'FAILED');self.assertEqual(v['adoption'],'REPLAY_REQUIRED')
    def test_tampered_image(self):
        with closing(sqlite3.connect(self.p)) as db:db.execute('UPDATE authority SET image=?',(b'x',));db.commit()
        with self.assertRaisesRegex(Invalid,'INNER_IMAGE_BINDING'):X.status(self.p,K,self.z['head'])
    def test_tampered_meta(self):
        with closing(sqlite3.connect(self.p)) as db:s=dict(self.meta);s['seq']+=1;db.execute('UPDATE authority SET meta=?',(canonical(s),));db.commit()
        with self.assertRaisesRegex(Invalid,'AUTHORITY_HMAC'):X.status(self.p,K,self.z['head'])
    def test_old_authority_copy_with_current_pin(self):
        old=self.d/'old';shutil.copyfile(self.p,old);self.reserve();self.perform();
        with self.assertRaisesRegex(Invalid,'STALE_AUTHORITY_HEAD'):X.status(old,K,self.z['head'])
        # Negative result: old copy + old valid external pin still authenticates.
        self.assertEqual(X.status(old,K,self.done['head']),self.done)
    def test_backup_publication_failure(self):
        self.reserve('backup',REPLAY);b=self.d/'backup'
        with patch.object(X.R,'publish',wraps=X.R.publish) as pub:
            original=X.R.publish
            def race(stage,dest):
                if Path(dest)==b:raise OSError('delivery failed')
                # call real function (wrapped original is mock otherwise)
                return original._mock_wraps(stage,dest)
            pub.side_effect=race;r=self.perform(destination=b)
        self.assertEqual(r['status'],'COMMITTED');self.assertEqual(r['delivery'],'FAILED_OR_UNCERTAIN_VERIFY_DESTINATION');self.assertFalse(b.exists());self.assertEqual(X.status(self.p,K,r['head'])['reserved'],r['reserved'])
    def test_wrong_receipt_digest_even_with_valid_mac(self):
        self.reserve('query',self.query_args());self.perform();
        with X.tx(self.p) as db:s,b,h,_=X.fetch(db,K,self.z['head']);s['events'][-1]['result']['receipt_sha256']='0'*64;new=X.ident(K,s);db.execute('UPDATE authority SET meta=?,head=?',(canonical(s),new))
        with self.assertRaisesRegex(Invalid,'MAINTENANCE_RECEIPT_BINDING'):X.status(self.p,K,new)
    def test_two_authority_copies_can_fork(self):
        # Explicit boundary: a copied authority is not a distributed monotonic service.
        other=self.d/'other';shutil.copyfile(self.p,other);args=self.query_args();self.reserve('replay',REPLAY);v=X.abandon(self.p,K,self.z['head']);w=X.reserve(other,K,self.done['head'],'query',args);w=X.abandon(other,K,w['head']);self.assertNotEqual(v['head'],w['head']);self.assertEqual(v['sequence'],w['sequence'])
    def test_query_claim_rejected_before_reservation(self):
        a=self.query_args();a['request']['claim_sha256']='0'*64
        with self.assertRaisesRegex(Invalid,'QUERY_CLAIM_BINDING'):self.reserve('query',a)
        self.assertEqual(X.status(self.p,K,self.done['head']),self.done)
    def test_query_receipt_rebinding_rejected(self):
        self.reserve('query',self.query_args());self.perform()
        with X.tx(self.p) as db:
            s,b,h,_=X.fetch(db,K,self.z['head']);result=s['events'][-1]['result'];q=result['receipt']['response'];q['source_head']='0'*64;q['response_sha256']=sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:v for k,v in q.items() if k!='response_sha256'}));result['receipt_sha256']=sha(canonical(result['receipt']));new=X.ident(K,s);db.execute('UPDATE authority SET meta=?,head=?',(canonical(s),new))
        with self.assertRaisesRegex(Invalid,'QUERY_RECEIPT_BINDING'):X.status(self.p,K,new)
    def test_file_cap(self):
        p=self.d/'big';p.touch();os.truncate(p,X.DB_CAP+1)
        with self.assertRaisesRegex(Invalid,'AUTHORITY_FILE'):X.status(p,K,self.z['head'])
    def test_schema_extra(self):
        with closing(sqlite3.connect(self.p)) as db:db.execute('CREATE TABLE unexpected(x)');db.commit()
        with self.assertRaisesRegex(Invalid,'AUTHORITY_SCHEMA'):X.status(self.p,K,self.z['head'])
if __name__=='__main__':unittest.main()
