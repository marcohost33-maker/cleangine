import os, sqlite3, tempfile, unittest, hashlib, shutil
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
import a16b_recovery as R
from test_a15c import K,C,A,T,CLAIM
from cg_contract import Invalid

class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=tempfile.TemporaryDirectory();cls.p=Path(cls.base.name)/'base';cls.z=R.S.init(cls.p,K,CLAIM,T)
        cls.z=R.S.reserve(cls.p,K,cls.z['head'],C,A);cls.z=R.S.perform(cls.p,K,cls.z['head'])
        if cls.z['status']!='COMMITTED':raise RuntimeError('fixture failed')
        cls.b=cls.p.with_name('backup');cls.receipt=R.execute('backup',cls.p,cls.b,K,cls.z['head'])
    @classmethod
    def tearDownClass(cls):cls.base.cleanup()
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.d=Path(self.tmp.name);self.p=self.d/'source';shutil.copyfile(type(self).p,self.p);self.dest=self.d/'dest';self.h=self.z['head']
    def restore(self,**kwargs):
        return R.execute('restore',self.b,self.dest,K,self.h,expected_sha=self.receipt['database_sha256'],**kwargs)
    def test_roundtrip(self):
        r=self.restore();self.assertEqual(r['math'],'FRESH_DUAL_REPLAY');self.assertEqual(R.S.status(self.dest,K,self.h),self.z);self.assertEqual(self.dest.read_bytes(),self.b.read_bytes());self.assertEqual(r['reserved'],self.z['reserved']);self.assertEqual(r['writer_activation'],'NOT_AUTHORIZED_RETIRE_OTHER_WRITERS')
    def test_backup_read_only_source(self):
        before=self.p.read_bytes();r=R.execute('backup',self.p,self.dest,K,self.h);self.assertEqual(self.p.read_bytes(),before);self.assertEqual(r['snapshot_sha256'],self.z['snapshot_sha256']);self.assertEqual(self.dest.stat().st_mode&0o777,0o600)
    def test_existing_destination(self):
        self.dest.write_bytes(b'keep')
        with self.assertRaisesRegex(Invalid,'DESTINATION_EXISTS'):self.restore()
        self.assertEqual(self.dest.read_bytes(),b'keep')
    def test_dangling_destination_symlink(self):
        self.dest.symlink_to(self.d/'missing')
        with self.assertRaisesRegex(Invalid,'DESTINATION_EXISTS'):self.restore()
    def test_source_symlink(self):
        p=self.d/'symlink';p.symlink_to(self.p)
        with self.assertRaisesRegex(Invalid,'REGULAR_NONSYMLINK'):R.execute('backup',p,self.dest,K,self.h)
    def test_wrong_key(self):
        with self.assertRaisesRegex(Invalid,'AUTHENTICATION'):R.execute('backup',self.p,self.dest,b'x'*32,self.h)
        self.assertFalse(self.dest.exists())
    def test_wrong_head(self):
        with self.assertRaisesRegex(Invalid,'EXTERNAL_HEAD'):R.execute('backup',self.p,self.dest,K,'0'*64)
        self.assertFalse(self.dest.exists())
    def test_wrong_backup_hash(self):
        with self.assertRaisesRegex(Invalid,'BACKUP_DIGEST'):R.execute('restore',self.b,self.dest,K,self.h,expected_sha='0'*64)
        self.assertFalse(self.dest.exists())
    def test_corrupt_backup(self):
        p=self.d/'bad';p.write_bytes(self.b.read_bytes()[:-1]+bytes([self.b.read_bytes()[-1]^1]))
        with self.assertRaisesRegex(Invalid,'BACKUP_DIGEST'):R.execute('restore',p,self.dest,K,self.h,expected_sha=self.receipt['database_sha256'])
        self.assertFalse(self.dest.exists())
    def test_pending_reject(self):
        z=R.S.reserve(self.p,K,self.h,C,A)
        with self.assertRaisesRegex(Invalid,'PENDING_OPERATION'):R.execute('backup',self.p,self.dest,K,z['head'])
        self.assertFalse(self.dest.exists())
    def test_newest_head_blocks_old_backup(self):
        z=R.S.reserve(self.p,K,self.h,C,A);z=R.S.abandon(self.p,K,z['head'])
        with self.assertRaisesRegex(Invalid,'EXTERNAL_HEAD'):R.execute('restore',self.b,self.dest,K,z['head'],expected_sha=self.receipt['database_sha256'])
        self.assertFalse(self.dest.exists())
    def test_old_pin_not_freshness(self):
        z=R.S.reserve(self.p,K,self.h,C,A);z=R.S.abandon(self.p,K,z['head']);r=self.restore();self.assertNotEqual(z['head'],r['head'])
    def test_sidecar(self):
        self.dest.with_name('dest-wal').touch()
        with self.assertRaisesRegex(Invalid,'SIDECAR'):self.restore()
    def test_restore_source_sidecar(self):
        self.p.with_name('source-journal').touch()
        with self.assertRaisesRegex(Invalid,'SIDECAR'):R.execute('restore',self.p,self.dest,K,self.h,expected_sha=R.digest_file(self.p)[0])
    def test_schema_extra_table(self):
        with closing(sqlite3.connect(self.p)) as db:db.execute('CREATE TABLE unexpected(x)');db.commit()
        with self.assertRaisesRegex(Invalid,'STORE_SCHEMA'):R.execute('backup',self.p,self.dest,K,self.h)
    def test_actual_replay_budget_failure(self):
        with self.assertRaisesRegex(Invalid,'AUDIT_WORKER_ERROR'):self.restore(profile={'ops':1})
        self.assertFalse(self.dest.exists());self.assertFalse(list(self.d.glob('.cg-recovery-*')))
    def test_publish_race_no_overwrite(self):
        original=R.os.link
        def race(src,dst):Path(dst).write_bytes(b'other');return original(src,dst)
        with patch.object(R.os,'link',side_effect=race),self.assertRaises(FileExistsError):self.restore()
        self.assertEqual(self.dest.read_bytes(),b'other')
    def test_empty_store(self):
        p=self.d/'empty';z=R.S.init(p,K,CLAIM,T);r=R.execute('backup',p,self.dest,K,z['head']);self.assertEqual(r['math'],'NO_SNAPSHOT');self.assertIsNone(r['replay'])
    def test_oversize(self):
        p=self.d/'oversize';p.touch();os.truncate(p,R.CAP+1)
        with self.assertRaisesRegex(Invalid,'DATABASE_SIZE'):R.execute('backup',p,self.dest,K,self.h)
    def test_receipt_digest(self):
        from cg_contract import canonical,sha
        r=self.restore();d=r.pop('receipt_sha256');self.assertEqual(d,sha(b'CG-A16B-RECOVERY\0'+canonical(r)))
    def test_bounded_query_equivalence(self):
        import a16b_query as B,a16_consumer as Q
        from cg_contract import canonical
        key=self.d/'key';key.write_bytes(K);req=self.d/'request';req.write_bytes(canonical({'schema':Q.REQUEST,'consumer':'research-engine','operation':'area_interval','claim_sha256':self.z['claim_sha256'],'params':{}}))
        r=B.query(self.p,key,self.h,req);self.assertEqual(r['response'],Q.query(self.p,K,self.h,req.read_bytes()));self.assertFalse(r['response']['fresh_replay']);self.assertEqual(R.S.status(self.p,K,self.h),self.z)
    def test_bounded_query_wrong_head(self):
        import a16b_query as B,a16_consumer as Q
        from cg_contract import canonical
        key=self.d/'key';key.write_bytes(K);req=self.d/'request';req.write_bytes(canonical({'schema':Q.REQUEST,'consumer':'research-engine','operation':'area_interval','claim_sha256':self.z['claim_sha256'],'params':{}}))
        with self.assertRaisesRegex(Invalid,'QUERY_WORKER_FAILED'):B.query(self.p,key,'0'*64,req)
    def test_legacy_archive(self):
        import a16b_legacy as L
        from cg_contract import canonical,load,sha
        with R.S.tx(self.p) as db:s,c,b,h=R.S.fetch(db,K,self.h)
        cp=self.d/'claim';jp=self.d/'job';cp.write_bytes(c);jp.write_bytes(b);pin=load(b,R.S.J.LIMIT)['digest'];result=L.archive(cp,jp,pin,self.dest);self.assertFalse(result['resume_allowed']);z=load(self.dest.read_bytes(),2*R.S.J.LIMIT+1024*1024);self.assertEqual(bytes.fromhex(z['job_raw_hex']),b);self.assertEqual(z['source_job_digest'],pin);self.assertEqual(z['archive_sha256'],sha(b'CG-A16B-LEGACY\0'+canonical({k:v for k,v in z.items() if k!='archive_sha256'})))
    def test_legacy_wrong_pin(self):
        import a16b_legacy as L
        with R.S.tx(self.p) as db:s,c,b,h=R.S.fetch(db,K,self.h)
        cp=self.d/'claim';jp=self.d/'job';cp.write_bytes(c);jp.write_bytes(b)
        with self.assertRaises(Invalid):L.archive(cp,jp,'0'*64,self.dest)
        self.assertFalse(self.dest.exists())
    def test_bounded_query_actual_lock_timeout(self):
        import a16b_query as B,a16_consumer as Q
        from cg_contract import canonical
        key=self.d/'key';key.write_bytes(K);req=self.d/'request';req.write_bytes(canonical({'schema':Q.REQUEST,'consumer':'research-engine','operation':'area_interval','claim_sha256':self.z['claim_sha256'],'params':{}}))
        with R.S.tx(self.p) as db:
            with self.assertRaisesRegex(Invalid,'QUERY_TIMEOUT'):B.query(self.p,key,self.h,req,seconds=1)
        self.assertEqual(R.S.status(self.p,K,self.h),self.z)
    def test_restore_is_not_writer_authorization(self):
        # Isolated test copies demonstrate why operator must retire the original.
        self.restore();x=R.S.reserve(self.p,K,self.h,C,A);y=R.S.reserve(self.dest,K,self.h,{**C,'work':9},A)
        self.assertEqual(x['status'],y['status']);self.assertNotEqual(x['head'],y['head']);self.assertEqual(x['store_id'],y['store_id'])
if __name__=='__main__':unittest.main()
