"""Local recovery of trusted A15c stores. No automatic reanchoring or writer activation.
Backup is a consistent SQLite snapshot, restore is create-only. Caller must retire other
writers and independently retain latest head. Per-call maintenance limits, not ledger charges.
"""
import argparse, contextlib, hashlib, os, sqlite3, stat, sys, tempfile, time
from pathlib import Path
import a15c_store as S
from cg_contract import canonical, load, sha, need, integer, Invalid, MAX_INPUT
CAP=48*1024*1024
SCHEMA='cg-a16b-recovery-v1'

def file_path(p):
    p=Path(p); st=p.lstat();need(stat.S_ISREG(st.st_mode),'REGULAR_NONSYMLINK_FILE');need(0<st.st_size<=CAP,'DATABASE_SIZE');return p

def no_sidecars(p):
    need(not any(os.path.lexists(str(p)+s) for s in ('-journal','-wal','-shm')),'SQLITE_SIDECAR_PRESENT')

def digest_file(p):
    p=file_path(p); h=hashlib.sha256();n=0
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(65536),b''):
            n+=len(chunk);need(n<=CAP,'DATABASE_SIZE');h.update(chunk)
    return h.hexdigest(),n

def deadline_check(deadline):need(time.monotonic()<deadline,'MAINTENANCE_DEADLINE')

@contextlib.contextmanager
def read_db(p,deadline):
    file_path(p);deadline_check(deadline)
    db=sqlite3.connect(Path(p).absolute().as_uri()+'?mode=ro',uri=True,isolation_level=None,timeout=min(1,max(.001,deadline-time.monotonic())))
    try:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,S.J.LIMIT+S.META_CAP+MAX_INPUT+8192)
        db.execute('PRAGMA trusted_schema=OFF');db.execute('PRAGMA query_only=ON')
        db.set_progress_handler(lambda:int(time.monotonic()>=deadline),1000)
        db.execute('BEGIN');need(db.execute('PRAGMA journal_mode').fetchone()[0]=='delete','JOURNAL_MODE')
        need(db.execute('PRAGMA page_count').fetchone()[0]*db.execute('PRAGMA page_size').fetchone()[0]<=CAP,'DATABASE_SIZE')
        # Reject extra schema objects and unexpected state-table shape before fetch.
        need(db.execute("SELECT type,name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%' ORDER BY name").fetchall()==[('table','state')],'STORE_SCHEMA')
        need(db.execute('PRAGMA table_info(state)').fetchall()==[(0,'id','INTEGER',0,None,1),(1,'meta','BLOB',1,None,0),(2,'claim','BLOB',1,None,0),(3,'snapshot','BLOB',0,None,0),(4,'head','TEXT',1,None,0)],'STORE_COLUMNS')
        need(db.execute('SELECT count(*) FROM state').fetchone()==(1,),'STORE_ROW_COUNT')
        yield db
    finally:db.close()

def verify(p,key,head,deadline,profile):
    no_sidecars(p)
    with read_db(p,deadline) as db:
        need(db.execute('PRAGMA integrity_check(1)').fetchall()==[('ok',)],'SQLITE_INTEGRITY')
        s,c,b,h=S.fetch(db,key,S.B.pin(head));v=S.view(s,h)
    need(v['status'] not in ('RESERVED','RUNNING'),'PENDING_OPERATION')
    if b is None:proof=None
    else:
        # Independent fresh dual replay using exact staged bytes, not an unbound path.
        with tempfile.TemporaryDirectory() as d:
            cp=Path(d)/'claim';jp=Path(d)/'job';cp.write_bytes(c);jp.write_bytes(b)
            remaining=int(deadline-time.monotonic());need(remaining>=1,'MAINTENANCE_DEADLINE')
            proof=S.B.audit(cp,jp,load(b,S.J.LIMIT)['digest'],**{**profile,'seconds':min(profile['seconds'],remaining)})
            need(proof['claim_raw_sha256']==sha(c) and proof['snapshot_sha256']==sha(b),'REPLAY_BINDING')
            e=next(e for e in reversed(s['events']) if e['status']=='COMMITTED')
            need(proof['result']==e['evidence']['after']['result'],'REPLAY_RESULT_MISMATCH')
    deadline_check(deadline);return v,proof

def publish(stage,dest):
    # Same-filesystem hard link gives atomic create-only publication, never replace.
    with stage.open('rb') as f:os.fsync(f.fileno())
    os.link(stage,dest)
    try:
        fd=os.open(dest.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        finally:os.close(fd)
    except OSError as exc:raise Invalid('PUBLICATION_DURABILITY_UNCERTAIN_VERIFY_DESTINATION') from exc

def execute(action,source,dest,key,head,*,expected_sha=None,seconds=30,profile=None):
    need(action in ('backup','restore'),'ACTION');head=S.B.pin(head);integer(seconds,2,120);deadline=time.monotonic()+seconds;profile=S.B.profile(**(profile or {}))
    source=file_path(source);dest=Path(dest).absolute();need(not os.path.lexists(dest),'DESTINATION_EXISTS');need(dest.parent.is_dir(),'DESTINATION_PARENT');no_sidecars(dest)
    with tempfile.TemporaryDirectory(prefix='.cg-recovery-',dir=dest.parent) as d:
        stage=Path(d)/'snapshot.sqlite'
        if action=='backup':
            # Read transaction pins the authenticated source snapshot for the SQLite backup.
            with read_db(source,deadline) as db:
                s,c,b,h=S.fetch(db,key,head);need(S.view(s,h)['status'] not in ('RESERVED','RUNNING'),'PENDING_OPERATION')
                fd=os.open(stage,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
                with contextlib.closing(sqlite3.connect(stage,isolation_level=None,timeout=1)) as target:
                    target.execute('PRAGMA synchronous=EXTRA')
                    # Avoid issuing SQL on source during callback: cache page size.
                    page_size=db.execute('PRAGMA page_size').fetchone()[0]
                    def progress(status,left,total):deadline_check(deadline);need(total*page_size<=CAP,'DATABASE_SIZE')
                    db.backup(target,pages=32,progress=progress,sleep=.01)
        else:
            S.B.pin(expected_sha);no_sidecars(source)
            # Copy only a standalone backup, then check exact bytes before parsing.
            fd=os.open(stage,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);n=0;h=hashlib.sha256()
            with os.fdopen(fd,'wb') as dst,source.open('rb') as src:
                for chunk in iter(lambda:src.read(65536),b''):
                    deadline_check(deadline);n+=len(chunk);need(n<=CAP,'DATABASE_SIZE');h.update(chunk);dst.write(chunk)
            need(h.hexdigest()==expected_sha,'BACKUP_DIGEST_MISMATCH');no_sidecars(source)
        v,proof=verify(stage,key,head,deadline,profile);digest,n=digest_file(stage)
        if action=='restore':need(digest==expected_sha,'BACKUP_DIGEST_MISMATCH')
        deadline_check(deadline);publish(stage,dest)
        out={'schema':SCHEMA,'action':action,'head':head,'store_id':v['store_id'],'sequence':v['sequence'],'claim_sha256':v['claim_sha256'],'snapshot_sha256':v['snapshot_sha256'],'database_sha256':digest,'database_bytes':n,'reserved':v['reserved'],'remaining':v['remaining'],'math':'FRESH_DUAL_REPLAY' if proof else 'NO_SNAPSHOT','replay':proof,'writer_activation':'NOT_AUTHORIZED_RETIRE_OTHER_WRITERS','maintenance_budget':'PER_CALL_NOT_PERSISTENT','formal':'NOT_RUN','release':'HOLD'}
        out['receipt_sha256']=sha(b'CG-A16B-RECOVERY\0'+canonical(out));return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['backup','restore']);p.add_argument('source');p.add_argument('destination');p.add_argument('--key',required=True);p.add_argument('--head',required=True);p.add_argument('--sha256');p.add_argument('--seconds',type=int,default=30);a=p.parse_args()
    try:print(canonical(execute(a.action,a.source,a.destination,S.key_read(a.key),a.head,expected_sha=a.sha256,seconds=a.seconds)).decode());return 0
    except (Invalid,ValueError,TypeError,KeyError,OSError,sqlite3.Error,OverflowError,RecursionError) as e:print(canonical({'status':'ERROR','reason':str(e)[:200],'release':'HOLD'}).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
