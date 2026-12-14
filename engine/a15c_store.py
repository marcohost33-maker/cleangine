"""Local transactional budget and authenticated snapshot store. Trusted local code/filesystem.
Caller owns independent latest head and key. Not a hardware monotonic counter or sandbox.
"""
import argparse, contextlib, hashlib, hmac, os, secrets, sqlite3, sys, tempfile, time
from pathlib import Path
from cg_contract import canonical,load,sha,need,keys,integer,parse,MAX_INPUT,Invalid
import a15_job as J
import a15b_replay as B
FIELDS=J.FIELDS
META_CAP=2*1024*1024
MAX_EVENTS=64
SCHEMA='cg-a15c-store-v1'
ROOT=Path(__file__).resolve().parent

def mac(key,s):
    need(type(key) is bytes and len(key)==32,'KEY_LENGTH')
    return hmac.new(key,b'CG-A15C-HEAD-V1\0'+canonical(s),hashlib.sha256).hexdigest()

def code():
    return {n:sha((ROOT/n).read_bytes()) for n in ('a15c_store.py','a15b_replay.py','a15b_worker.py','a15_job.py','a15_worker.py')}

def key_read(path):
    return B.regular_read(path,32)

def keygen(path):
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,'wb') as f:f.write(secrets.token_bytes(32));f.flush();os.fsync(f.fileno())
    fd=os.open(Path(path).resolve().parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def connect(path):
    # Existing store only. No silent recreation on recovery.
    db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=rw',uri=True,isolation_level=None,timeout=2)
    try:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,J.LIMIT+META_CAP+MAX_INPUT+8192)
        db.execute('PRAGMA trusted_schema=OFF');db.execute('PRAGMA synchronous=EXTRA')
        need(db.execute('PRAGMA journal_mode').fetchone()[0]=='delete','JOURNAL_MODE')
        need(db.execute('PRAGMA synchronous').fetchone()[0]==3,'SYNC_MODE')
        return db
    except BaseException:
        db.close();raise

@contextlib.contextmanager
def tx(path):
    db=connect(path)
    try:
        db.execute('BEGIN IMMEDIATE');yield db;db.execute('COMMIT')
    except BaseException:
        if db.in_transaction:db.execute('ROLLBACK')
        raise
    finally:db.close()

def totals(events):
    return {k:sum(e['reserved'][k] for e in events) for k in FIELDS}

def reserve_amount(c,a,has_old):
    keys(c,'work cpu seconds ops bits memory');keys(a,'cpu seconds ops bits memory')
    r=J.reservation(**c);B.profile(**a);n=2 if has_old else 1
    return {k:r[k]+({'probes':0,'cpu_s':a['cpu'],'wall_s':a['seconds'],'arithmetic_calls':a['ops']}[k])*n for k in FIELDS}

def audit_binding(r,snapshot,claim,profile):
    need(type(r) is dict and r.get('schema')=='cg-a15b-replay-v1' and r.get('release')=='HOLD','AUDIT_PROFILE')
    need(r.get('receipt_sha256')==sha(b'CG-A15B-REPLAY\0'+canonical({k:v for k,v in r.items() if k!='receipt_sha256'})),'AUDIT_RECEIPT_DIGEST')
    need(r['snapshot_sha256']==snapshot and r['claim_raw_sha256']==claim and r['audit_profile']==profile and r['result']['history']=='DUAL_MATH_REPLAYED','AUDIT_BINDING')

def validate(s,claim,snapshot):
    keys(s,'schema id seq previous claim_sha256 snapshot_sha256 code limits events release')
    need(s['schema']==SCHEMA and s['release']=='HOLD','PROFILE');B.pin(s['id']);integer(s['seq'],0,3*MAX_EVENTS)
    if s['seq']==0:need(s['previous'] is None,'GENESIS')
    else:B.pin(s['previous'])
    need(s['claim_sha256']==sha(claim) and s['snapshot_sha256']==(sha(snapshot) if snapshot is not None else None),'SNAPSHOT_BINDING')
    need(s['code']==code(),'RUNTIME_PROFILE');J.limits(s['limits']);parse(load(claim));es=s['events'];need(type(es) is list and len(es)<=MAX_EVENTS,'EVENT_LIMIT')
    count=0;last=None
    for i,e in enumerate(es):
        keys(e,'index compute audit reserved status input_snapshot output_snapshot evidence reservation_head')
        need(type(e['index']) is int and e['index']==i and e['input_snapshot']==last,'EVENT_CHAIN')
        need(e['reserved']==reserve_amount(e['compute'],e['audit'],last is not None),'RESERVATION_MISMATCH')
        st=e['status'];need(st in ('RESERVED','RUNNING','COMMITTED','FAILED','ABANDONED'),'STATUS')
        if st in ('RESERVED','RUNNING'):need(i==len(es)-1 and e['evidence'] is None,'PENDING_ORDER')
        if st=='RESERVED' or (st=='ABANDONED' and e['evidence']=='RESERVED_ABANDONED'):need(e['reservation_head'] is None,'RESERVATION_HEAD')
        else:B.pin(e['reservation_head'])
        if st=='COMMITTED':
            B.pin(e['output_snapshot']);ev=e['evidence'];keys(ev,'before after operation');audit_binding(ev['after'],e['output_snapshot'],s['claim_sha256'],e['audit']);need(ev['operation']=={k:ev['after']['result'][k] for k in ev['operation']} and set(ev['operation'])=={'job_sha256','limits','reserved','epochs','last_status','certificate_digest','interval','release'},'OPERATION_BINDING')
            if last is not None:audit_binding(ev['before'],last,s['claim_sha256'],e['audit'])
            else:need(ev['before'] is None,'GENESIS_AUDIT')
            last=e['output_snapshot']
        else:
            need(e['output_snapshot'] is None,'NONCOMMIT_OUTPUT')
            if st in ('FAILED','ABANDONED'):need(type(e['evidence']) is str and len(e['evidence'])<=500,'FAILURE_EVIDENCE')
        count+=1 if st=='RESERVED' else 2 if st=='RUNNING' else 3 if st in ('COMMITTED','FAILED') else 2 if e['evidence']=='RESERVED_ABANDONED' else 3
    need(s['seq']==count and last==s['snapshot_sha256'],'STATE_SEQUENCE');
    if snapshot is not None:
        j=load(snapshot,J.LIMIT);e=next(e for e in reversed(es) if e['status']=='COMMITTED');need(j['digest']==e['evidence']['operation']['job_sha256'] and j['claim_sha256']==s['claim_sha256'] and j['limits']==s['limits'],'INNER_JOB_BINDING')
    need(all(v<=s['limits'][k] for k,v in totals(es).items()),'GLOBAL_BUDGET')

def fetch(db,key,expected=None):
    row=db.execute('SELECT length(meta),length(claim),length(snapshot),length(head) FROM state WHERE id=1').fetchone()
    need(row is not None and 0<row[0]<=META_CAP and 0<row[1]<=MAX_INPUT and (row[2] is None or 0<row[2]<=J.LIMIT) and row[3]==64,'STORE_SIZE')
    raw,claim,snapshot,head=db.execute('SELECT meta,claim,snapshot,head FROM state WHERE id=1').fetchone();s=load(raw,META_CAP)
    need(hmac.compare_digest(mac(key,s),B.pin(head)),'AUTHENTICATION');need(expected is None or hmac.compare_digest(B.pin(expected),head),'EXTERNAL_HEAD_MISMATCH');validate(s,claim,snapshot)
    return s,claim,snapshot,head

def publish(db,key,s,claim,snapshot,old):
    s['seq']+=1;s['previous']=old;s['snapshot_sha256']=sha(snapshot) if snapshot is not None else None
    validate(s,claim,snapshot);raw=canonical(s);need(len(raw)<=META_CAP,'META_CAP');head=mac(key,s)
    cur=db.execute('UPDATE state SET meta=?,snapshot=?,head=? WHERE id=1 AND head=?',(raw,snapshot,head,old));need(cur.rowcount==1,'CAS');return head

def view(s,head):
    used=totals(s['events']);return {'schema':'cg-a15c-status-v1','head':head,'previous':s['previous'],'sequence':s['seq'],'store_id':s['id'],'claim_sha256':s['claim_sha256'],'snapshot_sha256':s['snapshot_sha256'],'reserved':used,'remaining':{k:s['limits'][k]-used[k] for k in FIELDS},'status':s['events'][-1]['status'] if s['events'] else 'EMPTY','math':'NOT_REPLAYED_BY_STATUS','release':'HOLD'}

def init(path,key,claim_path,total):
    claim=canonical(load(B.regular_read(claim_path,MAX_INPUT)));need(len(claim)<=MAX_INPUT,'CLAIM_SIZE');J.A9.admission(load(claim),256);total=J.limits(total)
    s={'schema':SCHEMA,'id':secrets.token_hex(32),'seq':0,'previous':None,'claim_sha256':sha(claim),'snapshot_sha256':None,'code':code(),'limits':total,'events':[],'release':'HOLD'};head=mac(key,s)
    # O_EXCL prevents replacing an existing store; a crash here may leave an empty unusable file.
    fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    db=sqlite3.connect(path,isolation_level=None)
    try:
        need(db.execute('PRAGMA journal_mode=DELETE').fetchone()[0]=='delete','JOURNAL_MODE');db.execute('PRAGMA synchronous=EXTRA');db.execute('BEGIN IMMEDIATE')
        db.execute('CREATE TABLE state(id INTEGER PRIMARY KEY CHECK(id=1),meta BLOB NOT NULL,claim BLOB NOT NULL,snapshot BLOB,head TEXT NOT NULL)')
        db.execute('INSERT INTO state VALUES(1,?,?,NULL,?)',(canonical(s),claim,head));db.execute('COMMIT')
    finally:db.close()
    fd=os.open(Path(path).resolve().parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)
    return view(s,head)

def status(path,key,expected):
    B.pin(expected)
    with tx(path) as db:s,_,_,h=fetch(db,key,expected);return view(s,h)

def reserve(path,key,expected,compute,audit):
    B.pin(expected)
    with tx(path) as db:
        s,c,b,h=fetch(db,key,expected);need(len(s['events'])<MAX_EVENTS,'EVENT_LIMIT');need(not s['events'] or s['events'][-1]['status'] not in ('RESERVED','RUNNING'),'PENDING');r=reserve_amount(compute,audit,b is not None);used=totals(s['events']);need(all(used[k]+r[k]<=s['limits'][k] for k in FIELDS),'GLOBAL_BUDGET_EXHAUSTED')
        s['events'].append({'index':len(s['events']),'compute':compute,'audit':audit,'reserved':r,'status':'RESERVED','input_snapshot':s['snapshot_sha256'],'output_snapshot':None,'evidence':None,'reservation_head':None});h=publish(db,key,s,c,b,h);return view(s,h)

def _finish(path,key,running,success,new=None,evidence=None):
    with tx(path) as db:
        s,c,b,h=fetch(db,key,running);e=s['events'][-1];need(e['status']=='RUNNING','NOT_RUNNING')
        if success:e.update(status='COMMITTED',output_snapshot=sha(new),evidence=evidence);b=new
        else:e.update(status='FAILED',evidence=str(evidence)[:500])
        h=publish(db,key,s,c,b,h);return view(s,h)

def perform(path,key,expected):
    B.pin(expected)
    # Same stable local advisory lock for perform and abandon; DB CAS handles concurrent reserve.
    with J.A9.lock(Path(str(Path(path).resolve())+'.operation')):
        with tx(path) as db:
            s,c,b,h=fetch(db,key,expected);need(s['events'] and s['events'][-1]['status']=='RESERVED','NOT_RESERVED');e=s['events'][-1];e['status']='RUNNING';e['reservation_head']=h;running=publish(db,key,s,c,b,h)
        # No computation before RUNNING is committed. Private copy: crash cannot publish partial math.
        try:
            with tempfile.TemporaryDirectory() as d:
                cp=Path(d)/'claim';jp=Path(d)/'job';cp.write_bytes(c);before=None;parent=None
                if b is not None:
                    jp.write_bytes(b);parent=load(b,J.LIMIT)['digest'];before=B.audit(cp,jp,parent,**e['audit'])
                result=J.execute(cp,jp,total=s['limits'] if b is None else None,expected_job=parent,**e['compute'])
                new=B.regular_read(jp,J.LIMIT);after=B.audit(cp,jp,result['job_sha256'],**e['audit']);need(after['snapshot_sha256']==sha(new) and after['claim_raw_sha256']==sha(c),'POST_AUDIT_BINDING')
                ev={'before':before,'after':after,'operation':result}
        except Exception as exc:
            return _finish(path,key,running,False,evidence=type(exc).__name__+':'+str(exc))
        return _finish(path,key,running,True,new,ev)

def abandon(path,key,expected):
    B.pin(expected)
    with J.A9.lock(Path(str(Path(path).resolve())+'.operation')):
        with tx(path) as db:
            s,c,b,h=fetch(db,key,expected);need(s['events'] and s['events'][-1]['status'] in ('RESERVED','RUNNING'),'NO_PENDING');e=s['events'][-1];e['evidence']=e['status']+'_ABANDONED';e['status']='ABANDONED';h=publish(db,key,s,c,b,h);return view(s,h)

def recover_status(path,key,known):
    """Explicit operator review: show authenticated current state after known reservation or adjacent head.
    Only current, immediate predecessor or the latest reservation head is accepted.
    Does not independently prove freshness of the database.
    """
    B.pin(known)
    with tx(path) as db:
        s,c,b,h=fetch(db,key);need(known in (h,s['previous'],s['events'][-1]['reservation_head'] if s['events'] else None),'RECOVERY_HEAD_NOT_ADJACENT');return {**view(s,h),'recovery':'OPERATOR_APPROVAL_REQUIRED_NOT_FRESHNESS_PROOF'}

def result_view(path,key,expected):
    B.pin(expected)
    with tx(path) as db:
        s,c,b,h=fetch(db,key,expected);need(b is not None,'NO_SNAPSHOT');e=next(e for e in reversed(s['events']) if e['status']=='COMMITTED');r=e['evidence']['after'];v=r['result'];q=parse(load(c));from cg_contract import area,F
        lo,hi=map(F,v['interval']);return {'schema':'cg-a15c-consumer-v1','head':h,'claim_sha256':s['claim_sha256'],'certificate_digest':v['certificate_digest'],'interval':v['interval'],'domain_area':str(area(q.domain)),'unknown_fraction':str((hi-lo)/area(q.domain)),'assurance':'STORED_DUAL_MATH_REPLAY','fresh_replay':False,'receipt_sha256':r['receipt_sha256'],'job_status':s['events'][-1]['status'],'formal':'NOT_RUN','release':'HOLD'}

def export_snapshot(path,key,expected):
    B.pin(expected)
    with tx(path) as db:
        s,c,b,h=fetch(db,key,expected);need(b is not None,'NO_SNAPSHOT');return {'claim':load(c),'job':load(b,J.LIMIT),'head':h,'release':'HOLD','scope':'AUTHENTICATED_STORED_SNAPSHOT_NOT_FRESH_MATH_REPLAY'}

def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['keygen','init','status','reserve','perform','abandon','recover-status','export','result']);p.add_argument('path');p.add_argument('--key');p.add_argument('--claim');p.add_argument('--head');p.add_argument('--total',type=int,nargs=4);p.add_argument('--work',type=int,default=17);p.add_argument('--cpu',type=int,default=4);p.add_argument('--seconds',type=int,default=30);p.add_argument('--ops',type=int,default=2_000_000);p.add_argument('--audit-ops',type=int,default=20_000_000);a=p.parse_args()
    try:
        if a.action=='keygen':keygen(a.path);return 0
        need(a.key is not None,'KEY_REQUIRED');k=key_read(a.key)
        if a.action=='init':need(a.claim is not None and a.total is not None,'INIT_ARGUMENTS');z=init(a.path,k,a.claim,dict(zip(FIELDS,a.total)))
        else:
            B.pin(a.head)
            if a.action=='reserve':z=reserve(a.path,k,a.head,dict(work=a.work,cpu=a.cpu,seconds=a.seconds,ops=a.ops,bits=8192,memory=256),B.profile(ops=a.audit_ops))
            else:z={'status':status,'perform':perform,'abandon':abandon,'recover-status':recover_status,'export':export_snapshot,'result':result_view}[a.action](a.path,k,a.head)
        print(canonical(z).decode());return 2 if z.get('status')=='FAILED' else 0
    except (ValueError,OSError,TypeError,KeyError,sqlite3.Error,OverflowError,RecursionError) as e:print(canonical({'status':'ERROR','reason':str(e)[:500],'release':'HOLD'}).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
