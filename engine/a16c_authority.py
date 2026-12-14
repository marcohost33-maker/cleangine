"""Local single-authority state machine. Trusted cooperating Linux clients only.
The authoritative inner SQLite image and reservation ledger share ONE transaction.
Workers receive disposable private copies. Not a distributed lock, TPM, or sandbox.
"""
import argparse, contextlib, hashlib, hmac, os, secrets, sqlite3, stat, sys, tempfile, time
from pathlib import Path
import a15c_store as S
import a16b_recovery as R
import a16b_query as Q
import a16_consumer as C
from cg_contract import canonical, load, sha, need, integer, keys, Invalid, MAX_INPUT

SCHEMA='cg-a16c-authority-v1'
FIELDS=S.FIELDS
ROOT=Path(__file__).resolve().parent
META=4*1024*1024
DB_CAP=64*1024*1024
MAX_EVENTS=128
ZERO={k:0 for k in FIELDS}
OPS=('compute','query','replay','backup','restore-check')

def ident(key,s):
    need(type(key) is bytes and len(key)==32,'KEY_LENGTH')
    return hmac.new(key,b'CG-A16C-AUTHORITY-V1\0'+canonical(s),hashlib.sha256).hexdigest()

def code():
    names=('a16c_authority.py','a16b_recovery.py','a16b_query.py','a16b_query_worker.py','a16_consumer.py','a15c_store.py','a15b_replay.py','a15b_worker.py','a15_job.py','a15_worker.py','cg_contract.py')
    return {n:sha((ROOT/n).read_bytes()) for n in names}

def charge(kind,args,has_snapshot):
    need(kind in OPS,'OPERATION');need(len(canonical(args))<=MAX_INPUT,'ARGS_CAP')
    if kind=='compute':
        keys(args,'compute audit');return S.reserve_amount(args['compute'],args['audit'],has_snapshot)
    if kind=='query':
        keys(args,'request cpu seconds memory');C.request(canonical(args['request']));integer(args['cpu'],1,60);integer(args['seconds'],1,60);integer(args['memory'],64,2048)
        return dict(probes=0,cpu_s=args['cpu'],wall_s=args['seconds'],arithmetic_calls=0)
    keys(args,'profile seconds'+(' expected_sha256' if kind=='restore-check' else ''))
    keys(args['profile'],'cpu seconds ops bits memory');p=S.B.profile(**args['profile']);integer(args['seconds'],2,120)
    if kind=='restore-check':S.B.pin(args['expected_sha256'])
    return dict(probes=0,cpu_s=p['cpu'],wall_s=args['seconds'],arithmetic_calls=p['ops'])

def counts(v):
    keys(v,' '.join(FIELDS));return {k:integer(v[k],0,999_999_999) for k in FIELDS}

def spent(s):return {k:s['baseline'][k]+sum(e['charge'][k] for e in s['events']) for k in FIELDS}

def maintenance_binding(e,claim,inner):
    r=e['result']['receipt'];kind=e['kind'];args=e['args'];head=e['input_head'];snap=e['input_snapshot'];scope=e['result']['scope']
    need(type(r) is dict and r.get('math',scope)==scope,'MAINTENANCE_SCOPE') if kind!='query' else None
    if kind=='query':
        need(args['request']['claim_sha256']==claim,'QUERY_CLAIM_BINDING');keys(r,'schema response usage wall_us budget scope release');q=r['response'];need(r['schema']=='cg-a16b-bounded-query-v1' and r['release']=='HOLD' and q['release']=='HOLD' and q['fresh_replay'] is False and q['source_head']==head and q['request_sha256']==sha(canonical(args['request'])),'QUERY_RECEIPT_BINDING')
        need(q['response_sha256']==sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:v for k,v in q.items() if k!='response_sha256'})),'QUERY_RECEIPT_DIGEST')
        need(r['budget']=={'cpu_s':args['cpu'],'wall_s':args['seconds'],'address_space_mib':args['memory'],'output_bytes':Q.CAP},'QUERY_RECEIPT_BUDGET');return
    if kind=='replay':
        keys(r,'view replay math');v=r['view'];need(v['head']==head and v['snapshot_sha256']==snap and v['claim_sha256']==claim and v['reserved']==inner,'REPLAY_RECEIPT_BINDING')
    else:
        need(r['schema']==R.SCHEMA and r['action']==('backup' if kind=='backup' else 'restore') and r['head']==head and r['snapshot_sha256']==snap and r['claim_sha256']==claim and r['reserved']==inner and r['release']=='HOLD','RECOVERY_RECEIPT_BINDING')
        need(r['receipt_sha256']==sha(b'CG-A16B-RECOVERY\0'+canonical({k:v for k,v in r.items() if k!='receipt_sha256'})),'RECOVERY_RECEIPT_DIGEST')
        if kind=='restore-check':need(r['database_sha256']==args['expected_sha256'],'RESTORE_RECEIPT_DIGEST')
    proof=r['replay']
    if snap is None:need(proof is None,'EMPTY_REPLAY');return
    p=proof['audit_profile'];need(all(p[k]==args['profile'][k] for k in ('cpu','ops','bits','memory')) and 1<=p['seconds']<=min(args['profile']['seconds'],args['seconds']),'REPLAY_PROFILE_BINDING');S.audit_binding(proof,snap,claim,p)

def validate(s,blob):
    keys(s,'schema id seq previous code limits baseline imported claim_sha256 origin_inner_head origin_snapshot inner_head inner_sha256 inner_snapshot inner_reserved events release')
    need(s['schema']==SCHEMA and s['release']=='HOLD' and s['code']==code(),'AUTHORITY_PROFILE');S.B.pin(s['id']);integer(s['seq'],0,3*MAX_EVENTS)
    S.B.pin(s['claim_sha256']);S.B.pin(s['origin_inner_head']);S.B.pin(s['inner_head']);S.B.pin(s['inner_sha256']);need(type(blob) is bytes and 0<len(blob)<=R.CAP and sha(blob)==s['inner_sha256'],'INNER_IMAGE_BINDING')
    for p in (s['origin_snapshot'],s['inner_snapshot']):
        if p is not None:S.B.pin(p)
    if s['seq']:S.B.pin(s['previous'])
    else:need(s['previous'] is None,'GENESIS')
    S.J.limits(s['limits']);counts(s['baseline']);counts(s['inner_reserved']);need(type(s['imported']) is bool,'IMPORT_FLAG')
    need(s['imported'] or (s['baseline']==ZERO and s['origin_snapshot'] is None),'GENESIS_BASELINE')
    es=s['events'];need(type(es) is list and len(es)<=MAX_EVENTS,'EVENT_CAP');old=s['origin_inner_head'];snap=s['origin_snapshot'];inner=dict(s['baseline']);n=0;ready=not s['imported']
    for i,e in enumerate(es):
        keys(e,'index kind args charge status input_head input_snapshot output_head output_snapshot result reservation_head')
        need(type(e['index']) is int and e['index']==i and e['input_head']==old and e['input_snapshot']==snap,'EVENT_CHAIN')
        need(ready or e['kind']=='replay','IMPORT_REPLAY_REQUIRED')
        need(e['charge']==charge(e['kind'],e['args'],snap is not None),'CHARGE_MISMATCH');counts(e['charge'])
        st=e['status'];need(st in ('RESERVED','RUNNING','COMMITTED','FAILED','ABANDONED'),'EVENT_STATUS')
        if st in ('RESERVED','RUNNING'):need(i==len(es)-1 and e['result'] is None,'PENDING_ORDER')
        if st=='RESERVED' or (st=='ABANDONED' and e['result']=='RESERVED_ABANDONED'):need(e['reservation_head'] is None,'RESERVATION_HEAD')
        else:S.B.pin(e['reservation_head'])
        if st=='COMMITTED':
            S.B.pin(e['output_head']);need(type(e['result']) is dict,'RESULT_TYPE')
            if e['kind']=='compute':
                keys(e['result'],'inner_status inner_head inner_snapshot inner_reserved');need(e['result']['inner_status']=='COMMITTED' and e['result']['inner_head']==e['output_head'] and e['result']['inner_snapshot']==e['output_snapshot'],'COMPUTE_RESULT_BINDING')
                for k in FIELDS:inner[k]+=e['charge'][k]
                need(e['result']['inner_reserved']==inner,'INNER_RESERVATION_BINDING');counts(e['result']['inner_reserved']);S.B.pin(e['output_snapshot']);need(e['output_head']!=old,'INNER_HEAD_ADVANCE')
            else:
                need(e['output_head']==old and e['output_snapshot']==snap,'MAINTENANCE_MUTATION')
                keys(e['result'],'receipt_sha256 scope receipt');S.B.pin(e['result']['receipt_sha256']);need(e['result']['receipt_sha256']==sha(canonical(e['result']['receipt'])),'MAINTENANCE_RECEIPT_BINDING');need(e['result']['scope']==('STORED_EVIDENCE_NO_FRESH_REPLAY' if e['kind']=='query' else 'FRESH_DUAL_REPLAY' if snap is not None else 'NO_SNAPSHOT'),'RECEIPT_SCOPE')
                maintenance_binding(e,s['claim_sha256'],inner)
                if e['kind']=='replay':ready=True
            old=e['output_head'];snap=e['output_snapshot']
        else:
            need(e['output_head'] is None and e['output_snapshot'] is None,'NONCOMMIT_OUTPUT')
            if st in ('FAILED','ABANDONED'):need(type(e['result']) is str and len(e['result'])<=200,'FAILURE_RESULT')
        n+=1 if st=='RESERVED' else 2 if st=='RUNNING' or (st=='ABANDONED' and e['reservation_head'] is None) else 3
    need(n==s['seq'] and old==s['inner_head'] and snap==s['inner_snapshot'] and inner==s['inner_reserved'],'CHAIN_FINAL')
    used=spent(s);need(all(inner[k]<=used[k]<=s['limits'][k] for k in FIELDS),'GLOBAL_BUDGET')
    return ready

@contextlib.contextmanager
def tx(path):
    path=Path(path);st=path.lstat();need(stat.S_ISREG(st.st_mode) and 0<st.st_size<=DB_CAP,'AUTHORITY_FILE');db=sqlite3.connect(path.resolve().as_uri()+'?mode=rw',uri=True,isolation_level=None,timeout=2)
    try:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,R.CAP+META+8192);db.execute('PRAGMA trusted_schema=OFF');db.execute('PRAGMA synchronous=EXTRA');need(db.execute('PRAGMA journal_mode').fetchone()[0]=='delete','JOURNAL_MODE');db.execute('BEGIN IMMEDIATE')
        ps=db.execute('PRAGMA page_size').fetchone()[0];need(db.execute('PRAGMA page_count').fetchone()[0]*ps<=DB_CAP,'AUTHORITY_DB_CAP');need(db.execute(f'PRAGMA max_page_count={DB_CAP//ps}').fetchone()[0]==DB_CAP//ps,'AUTHORITY_DB_CAP')
        need(db.execute("SELECT type,name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'").fetchall()==[('table','authority')],'AUTHORITY_SCHEMA')
        need(db.execute('PRAGMA table_info(authority)').fetchall()==[(0,'id','INTEGER',0,None,1),(1,'meta','BLOB',1,None,0),(2,'image','BLOB',1,None,0),(3,'head','TEXT',1,None,0)],'AUTHORITY_COLUMNS')
        yield db;db.execute('COMMIT')
    except BaseException:
        if db.in_transaction:db.execute('ROLLBACK')
        raise
    finally:db.close()

def fetch(db,key,expected):
    S.B.pin(expected);need(db.execute('SELECT count(*) FROM authority').fetchone()==(1,),'AUTHORITY_ROWS');r=db.execute('SELECT length(meta),length(image),length(head) FROM authority WHERE id=1').fetchone();need(r is not None and 0<r[0]<=META and 0<r[1]<=R.CAP and r[2]==64,'AUTHORITY_SIZE')
    raw,b,h=db.execute('SELECT meta,image,head FROM authority WHERE id=1').fetchone();s=load(raw,META);need(hmac.compare_digest(ident(key,s),S.B.pin(h)),'AUTHORITY_HMAC');need(hmac.compare_digest(expected,h),'STALE_AUTHORITY_HEAD');ready=validate(s,b);return s,b,h,ready

def publish(db,key,s,b,old):
    s['seq']+=1;s['previous']=old;s['inner_sha256']=sha(b);ready=validate(s,b);raw=canonical(s);need(len(raw)<=META,'AUTHORITY_META_CAP');h=ident(key,s)
    need(db.execute('UPDATE authority SET meta=?,image=?,head=? WHERE id=1 AND head=?',(raw,b,h,old)).rowcount==1,'AUTHORITY_CAS');return view(s,h,ready)

def view(s,h,ready):
    used=spent(s);return dict(schema='cg-a16c-status-v1',head=h,previous=s['previous'],sequence=s['seq'],authority_id=s['id'],claim_sha256=s['claim_sha256'],inner_head=s['inner_head'],inner_snapshot=s['inner_snapshot'],reserved=used,inner_reserved=s['inner_reserved'],remaining={k:s['limits'][k]-used[k] for k in FIELDS},status=s['events'][-1]['status'] if s['events'] else 'EMPTY',adoption='READY' if ready else 'REPLAY_REQUIRED',release='HOLD')

def init_image(path,key,b,inner,limits,imported):
    limits=S.J.limits(limits);baseline=counts(inner['reserved']);s=dict(schema=SCHEMA,id=secrets.token_hex(32),seq=0,previous=None,code=code(),limits=limits,baseline=baseline,imported=imported,claim_sha256=inner['claim_sha256'],origin_inner_head=inner['head'],origin_snapshot=inner['snapshot_sha256'],inner_head=inner['head'],inner_sha256=sha(b),inner_snapshot=inner['snapshot_sha256'],inner_reserved=baseline,events=[],release='HOLD');ready=validate(s,b);h=ident(key,s)
    # Create only. Failed initialization may leave an unusable file; never overwrite.
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    with contextlib.closing(sqlite3.connect(path,isolation_level=None)) as db:
        need(db.execute('PRAGMA journal_mode=DELETE').fetchone()[0]=='delete','JOURNAL_MODE');db.execute('PRAGMA synchronous=EXTRA');db.execute('BEGIN IMMEDIATE');db.execute('CREATE TABLE authority(id INTEGER PRIMARY KEY CHECK(id=1),meta BLOB NOT NULL,image BLOB NOT NULL,head TEXT NOT NULL)');db.execute('INSERT INTO authority VALUES(1,?,?,?)',(canonical(s),b,h));db.execute('COMMIT')
    fd=os.open(Path(path).resolve().parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return view(s,h,ready)

def init(path,key,claim,limits):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'inner';v=S.init(p,key,claim,limits);return init_image(path,key,p.read_bytes(),v,limits,False)

def adopt(path,key,source,expected_inner,expected_sha):
    """One-time staged A15c adoption, no fresh budget. Before use, reserve replay.
    Caller must retire original writer and independently retain latest inner head.
    """
    S.B.pin(expected_sha);S.B.pin(expected_inner);p=R.file_path(source);R.no_sidecars(p);b=S.B.regular_read(p,R.CAP);need(sha(b)==expected_sha,'ADOPTION_DIGEST');R.no_sidecars(p)
    with tempfile.TemporaryDirectory() as d:
        stage=Path(d)/'inner';stage.write_bytes(b)
        with R.read_db(stage,time.monotonic()+5) as db:
            s,_,_,h=S.fetch(db,key,expected_inner);v=S.view(s,h);need(v['status'] not in ('RESERVED','RUNNING'),'PENDING_SOURCE');limits=s['limits']
        return init_image(path,key,b,v,limits,True)

def status(path,key,head):
    with tx(path) as db:s,_,h,ready=fetch(db,key,head);return view(s,h,ready)

def reserve(path,key,head,kind,args):
    with tx(path) as db:
        s,b,h,ready=fetch(db,key,head);need(ready or kind=='replay','IMPORT_REPLAY_REQUIRED');need(len(s['events'])<MAX_EVENTS,'EVENT_CAP');need(not s['events'] or s['events'][-1]['status'] not in ('RESERVED','RUNNING'),'PENDING');r=charge(kind,args,s['inner_snapshot'] is not None);used=spent(s);need(all(used[k]+r[k]<=s['limits'][k] for k in FIELDS),'GLOBAL_BUDGET_EXHAUSTED')
        if kind=='query':need(s['inner_snapshot'] is not None,'NO_SNAPSHOT');need(args['request']['claim_sha256']==s['claim_sha256'],'QUERY_CLAIM_BINDING')
        s['events'].append(dict(index=len(s['events']),kind=kind,args=args,charge=r,status='RESERVED',input_head=s['inner_head'],input_snapshot=s['inner_snapshot'],output_head=None,output_snapshot=None,result=None,reservation_head=None));return publish(db,key,s,b,h)

def receipt(path,key,head,index):
    with tx(path) as db:
        s,_,_,_=fetch(db,key,head);integer(index,0,len(s['events'])-1);e=s['events'][index];need(e['status']=='COMMITTED','NO_COMMITTED_RECEIPT');return {'event':index,'kind':e['kind'],'result':e['result'],'release':'HOLD'}

def _lock(path):return S.J.A9.lock(Path(str(Path(path).resolve())+'.authority-operation'))

def abandon(path,key,head):
    with _lock(path),tx(path) as db:
        s,b,h,_=fetch(db,key,head);need(s['events'] and s['events'][-1]['status'] in ('RESERVED','RUNNING'),'NO_PENDING');e=s['events'][-1];e['result']=e['status']+'_ABANDONED';e['status']='ABANDONED';return publish(db,key,s,b,h)

def recover_status(path,key,known):
    """Only explicit operator review of adjacent or reserved head; not freshness."""
    S.B.pin(known)
    with tx(path) as db:
        h=db.execute('SELECT head FROM authority WHERE id=1').fetchone()[0];s,_,h,ready=fetch(db,key,h);need(known in (h,s['previous'],s['events'][-1]['reservation_head'] if s['events'] else None),'RECOVERY_HEAD_NOT_ADJACENT');return {**view(s,h,ready),'recovery':'OPERATOR_APPROVAL_REQUIRED_NOT_FRESHNESS_PROOF'}

def _finish(path,key,running,success,result,blob=None,inner=None):
    with tx(path) as db:
        s,b,h,_=fetch(db,key,running);e=s['events'][-1];need(e['status']=='RUNNING','NOT_RUNNING')
        if success:
            if e['kind']=='compute':
                need(inner is not None and blob is not None,'MISSING_COMPUTE');s['inner_head']=inner['head'];s['inner_snapshot']=inner['snapshot_sha256'];s['inner_reserved']=inner['reserved'];b=blob
            e.update(status='COMMITTED',result=result,output_head=s['inner_head'],output_snapshot=s['inner_snapshot'])
        else:e.update(status='FAILED',result=result)
        return publish(db,key,s,b,h)

def perform(path,key,head,*,destination=None,source=None):
    with _lock(path):
        with tx(path) as db:
            s,b,h,_=fetch(db,key,head);need(s['events'] and s['events'][-1]['status']=='RESERVED','NOT_RESERVED');e=s['events'][-1];kind=e['kind'];args=e['args'];need((destination is not None)==(kind=='backup') and (source is not None)==(kind=='restore-check'),'OPERATION_PATHS')
            if destination is not None:need(not os.path.lexists(destination),'DESTINATION_EXISTS')
            e['status']='RUNNING';e['reservation_head']=h;running=publish(db,key,s,b,h)['head']
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'inner';p.write_bytes(b);p.chmod(0o600);inner=None;new=None;proof=None;backup=None
            try:
                v=S.status(p,key,s['inner_head']);need(v['claim_sha256']==s['claim_sha256'] and all(v['reserved'][k]+v['remaining'][k]==s['limits'][k] for k in FIELDS) and v['reserved']==s['inner_reserved'] and v['snapshot_sha256']==s['inner_snapshot'] and v['status'] not in ('RESERVED','RUNNING'),'INNER_BINDING')
                if kind=='compute':
                    v=S.reserve(p,key,v['head'],args['compute'],args['audit']);v=S.perform(p,key,v['head']);need(v['status']=='COMMITTED','INNER_COMPUTE_FAILED');inner=v;new=S.B.regular_read(p,R.CAP);result=dict(inner_status=v['status'],inner_head=v['head'],inner_snapshot=v['snapshot_sha256'],inner_reserved=v['reserved'])
                elif kind=='query':
                    kp=Path(d)/'key';fd=os.open(kp,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
                    with os.fdopen(fd,'wb') as f:f.write(key)
                    rp=Path(d)/'request';rp.write_bytes(canonical(args['request']));proof=Q.query(p,kp,v['head'],rp,cpu=args['cpu'],seconds=args['seconds'],memory=args['memory']);result=dict(receipt_sha256=sha(canonical(proof)),scope='STORED_EVIDENCE_NO_FRESH_REPLAY',receipt=proof)
                else:
                    profile=args['profile'];seconds=args['seconds'];scope='FRESH_DUAL_REPLAY' if v['snapshot_sha256'] is not None else 'NO_SNAPSHOT'
                    if kind=='replay':
                        verified,proof=R.verify(p,key,v['head'],time.monotonic()+seconds,profile);need(verified==v,'REPLAY_VIEW');proof={'view':verified,'replay':proof,'math':scope}
                    elif kind=='backup':
                        backup=Path(d)/'backup';proof=R.execute('backup',p,backup,key,v['head'],seconds=seconds,profile=profile)
                    else:
                        restored=Path(d)/'restored';proof=R.execute('restore',source,restored,key,v['head'],expected_sha=args['expected_sha256'],seconds=seconds,profile=profile);need(S.status(restored,key,v['head'])==v,'RESTORE_VIEW')
                    result=dict(receipt_sha256=sha(canonical(proof)),scope=scope,receipt=proof)
                # Only compute may mutate authoritative image. Maintenance outputs cannot activate a writer.
                if kind!='compute':need(S.status(p,key,s['inner_head'])==v,'MAINTENANCE_CHANGED_STATE')
            except Exception as exc:
                # Only a fixed error category is persisted; no input, paths or secrets.
                return _finish(path,key,running,False,type(exc).__name__)
            out=_finish(path,key,running,True,result,new,inner)
            if backup is not None:
                # Publication is after ledger commit, not part of SQLite transaction. Use same-directory staging.
                try:
                    dest=Path(destination).absolute()
                    with tempfile.TemporaryDirectory(prefix='.cg-authority-backup-',dir=dest.parent) as sd:
                        stage=Path(sd)/'backup';stage.write_bytes(backup.read_bytes());stage.chmod(0o600);need(R.digest_file(stage)[0]==proof['database_sha256'],'BACKUP_DELIVERY_DIGEST');R.publish(stage,dest)
                    out['delivery']='PUBLISHED_ARCHIVE_ONLY'
                except Exception:out['delivery']='FAILED_OR_UNCERTAIN_VERIFY_DESTINATION'
            if proof is not None:out['receipt']=proof
            return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['keygen','init','adopt','status','reserve','perform','abandon','recover-status','receipt']);p.add_argument('path');p.add_argument('--key');p.add_argument('--claim');p.add_argument('--head');p.add_argument('--source');p.add_argument('--destination');p.add_argument('--sha256');p.add_argument('--total',type=int,nargs=4);p.add_argument('--kind',choices=OPS);p.add_argument('--args-json');p.add_argument('--index',type=int);a=p.parse_args()
    try:
        if a.action=='keygen':S.keygen(a.path);return 0
        need(a.key is not None,'KEY_REQUIRED');key=S.key_read(a.key)
        if a.action=='init':need(a.claim and a.total,'INIT_ARGUMENTS');z=init(a.path,key,a.claim,dict(zip(FIELDS,a.total)))
        elif a.action=='adopt':z=adopt(a.path,key,a.source,a.head,a.sha256)
        elif a.action=='reserve':z=reserve(a.path,key,a.head,a.kind,load(S.B.regular_read(a.args_json,MAX_INPUT)))
        elif a.action=='receipt':z=receipt(a.path,key,a.head,a.index)
        elif a.action=='perform':z=perform(a.path,key,a.head,destination=a.destination,source=a.source)
        else:z={'status':status,'abandon':abandon,'recover-status':recover_status}[a.action](a.path,key,a.head)
        print(canonical(z).decode());return 2 if z.get('status')=='FAILED' or z.get('delivery')=='FAILED_OR_UNCERTAIN_VERIFY_DESTINATION' else 0
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error,OverflowError,RecursionError) as e:print(canonical({'status':'ERROR','reason':str(e)[:200],'release':'HOLD'}).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
