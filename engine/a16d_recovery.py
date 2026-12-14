"""Full authority recovery with separate local activation register.
Trusted local POSIX directories and cooperating clients only. No hardware counter,
no protection against rollback of register itself, no legacy API access control.
"""
import contextlib, hashlib, hmac, os, sqlite3, stat, tempfile, time
from pathlib import Path
import a16c_authority as X
from cg_contract import canonical, load, sha, need, keys, integer, Invalid
R=X.R; S=X.S; A9=S.J.A9
CAP=512*1024
SCHEMA='cg-a16d-register-v1'
FIELDS=('calls','cpu_s','wall_s','arithmetic_calls')
MAX_EVENTS=128

def pathstr(p):
    p=Path(p).absolute();need(p==p.resolve(),'CANONICAL_PATH_REQUIRED');return str(p)

def mac(key,s):
    need(type(key) is bytes and len(key)==32,'KEY_LENGTH')
    return hmac.new(key,b'CG-A16D-REGISTER-V1\0'+canonical(s),hashlib.sha256).hexdigest()

def counter(v):
    keys(v,' '.join(FIELDS));return {k:integer(v[k],0,999_999_999) for k in FIELDS}

def charge(profile,seconds):
    keys(profile,'cpu seconds ops bits memory');p=S.B.profile(**profile);integer(seconds,2,120)
    return dict(calls=1,cpu_s=p['cpu'],wall_s=seconds,arithmetic_calls=p['ops'])

def validate(s):
    keys(s,'schema code_sha256 authority_id active head generation seq previous limits events release')
    need(s['schema']==SCHEMA and s['release']=='HOLD' and s['code_sha256']==sha(Path(__file__).read_bytes()),'REGISTER_SCHEMA');S.B.pin(s['authority_id']);S.B.pin(s['head']);integer(s['generation'],0,MAX_EVENTS);integer(s['seq'],0,2*MAX_EVENTS);need(type(s['active']) is str and Path(s['active']).is_absolute(),'ACTIVE_PATH');counter(s['limits'])
    if s['seq']:S.B.pin(s['previous'])
    else:need(s['previous'] is None,'REGISTER_GENESIS')
    es=s['events'];need(type(es) is list and len(es)<=MAX_EVENTS,'REGISTER_EVENTS');n=0;g=0;used={k:0 for k in FIELDS};last=None;active=None
    for i,e in enumerate(es):
        keys(e,'index kind start_pin input_head input_path input_sequence args charge status output_head output_path result')
        need(type(e['index']) is int and e['index']==i,'REGISTER_INDEX');need(e['kind'] in ('reserve','perform','abandon','backup','activate'),'REGISTER_KIND');S.B.pin(e['start_pin']);S.B.pin(e['input_head']);need(e['input_sequence'] is None,'ACTIVATION_SEQUENCE_UNOBSERVED') if e['kind']=='activate' else integer(e['input_sequence'],0,3*X.MAX_EVENTS);need(type(e['input_path']) is str and Path(e['input_path']).is_absolute(),'REGISTER_PATH');need(last is None or (e['input_head']==last and e['input_path']==active),'REGISTER_CHAIN')
        a=e['args'];c=e['charge'];counter(c)
        if e['kind'] in ('backup','activate'):
            keys(a,'profile seconds'+(' source_sha256 target' if e['kind']=='activate' else ''));need(c==charge(a['profile'],a['seconds']),'REGISTER_CHARGE')
            if e['kind']=='activate':S.B.pin(a['source_sha256']);need(type(a['target']) is str and Path(a['target']).is_absolute(),'REGISTER_TARGET')
        else:need(c==dict.fromkeys(FIELDS,0),'REGISTER_CHARGE');need(type(a) is dict,'REGISTER_ARGS')
        for k in FIELDS:used[k]+=c[k]
        st=e['status'];need(st in ('PENDING','DONE','FAILED','RECONCILED'),'REGISTER_STATUS')
        if st=='PENDING':need(i==len(es)-1 and e['result'] is None and e['output_head'] is None and e['output_path'] is None,'REGISTER_PENDING');last=e['input_head'];active=e['input_path'];n+=1
        else:
            S.B.pin(e['output_head']);need(type(e['result']) is dict,'REGISTER_RESULT');need(type(e['output_path']) is str,'REGISTER_PATH');n+=2;last=e['output_head'];active=e['output_path']
            if e['kind']=='activate' and st=='DONE':need(active==a['target'] and last==e['input_head'],'ACTIVATION_BINDING');g+=1
            else:need(active==e['input_path'],'REGISTER_PATH_CHANGE')
            if e['kind'] in ('backup','activate'):
                need(last==e['input_head'],'RECOVERY_HEAD_CHANGED')
                if st=='DONE':
                    r=e['result'];keys(r,'authority database_sha256 database_bytes math replay writer_activation release');v=r['authority'];need(v['head']==last and v['authority_id']==s['authority_id'] and v['release']=='HOLD' and r['release']=='HOLD','RECOVERY_RECEIPT_BINDING');S.B.pin(r['database_sha256']);integer(r['database_bytes'],1,X.DB_CAP);need(r['writer_activation']==('REGISTER_SWITCH_ONLY' if e['kind']=='activate' else 'ARCHIVE_ONLY'),'RECOVERY_RECEIPT_SCOPE')
                    if e['kind']=='activate':need(r['database_sha256']==a['source_sha256'],'RECOVERY_RECEIPT_DIGEST')
                    if v['inner_snapshot'] is None:need(r['math']=='NO_SNAPSHOT' and r['replay'] is None,'RECOVERY_RECEIPT_EMPTY')
                    else:
                        need(r['math']=='FRESH_DUAL_REPLAY','RECOVERY_RECEIPT_SCOPE');p=r['replay']['audit_profile'];need(all(p[k]==a['profile'][k] for k in ('cpu','ops','bits','memory')) and 1<=p['seconds']<=min(a['profile']['seconds'],a['seconds']),'RECOVERY_PROFILE');S.audit_binding(r['replay'],v['inner_snapshot'],v['claim_sha256'],p)
    need(n==s['seq'] and g==s['generation'],'REGISTER_SEQUENCE');need(not es or (last==s['head'] and active==s['active']),'REGISTER_FINAL');need(all(used[k]<=s['limits'][k] for k in FIELDS),'MAINTENANCE_BUDGET');return used

def read(reg,key,pin):
    S.B.pin(pin);p=Path(reg);need(stat.S_ISREG(p.lstat().st_mode),'REGISTER_FILE');o=load(S.B.regular_read(p,CAP),CAP);keys(o,'state digest');s=o['state'];h=S.B.pin(o['digest']);need(hmac.compare_digest(h,mac(key,s)),'REGISTER_HMAC');need(hmac.compare_digest(h,pin),'STALE_REGISTER_PIN');validate(s);return s,h

def view(s,h):
    used=validate(s);return dict(schema=SCHEMA,register_head=h,authority_head=s['head'],authority_id=s['authority_id'],active=s['active'],generation=s['generation'],sequence=s['seq'],reserved=used,remaining={k:s['limits'][k]-used[k] for k in FIELDS},pending=bool(s['events'] and s['events'][-1]['status']=='PENDING'),release='HOLD')

def write(reg,key,s,old):
    s['previous']=old;s['seq']+=1;validate(s);h=mac(key,s);raw=canonical(dict(state=s,digest=h));need(len(raw)<=CAP,'REGISTER_CAP');A9.atomic(reg,raw);return view(s,h)

def enroll(reg,key,authority,head,limits):
    reg=Path(pathstr(reg));authority=pathstr(authority);need(str(reg)!=authority,'REGISTER_EQUALS_AUTHORITY');v=X.status(authority,key,head);need(v['status'] not in ('RESERVED','RUNNING') and v['adoption']=='READY','PENDING_OR_UNREADY');s=dict(schema=SCHEMA,code_sha256=sha(Path(__file__).read_bytes()),authority_id=v['authority_id'],active=authority,head=head,generation=0,seq=0,previous=None,limits=counter(limits),events=[],release='HOLD');validate(s);h=mac(key,s)
    with tempfile.TemporaryDirectory(dir=reg.parent) as d:
        p=Path(d)/'register';p.write_bytes(canonical(dict(state=s,digest=h)));p.chmod(0o600);R.publish(p,reg)
    return view(s,h)

def status(reg,key,pin):
    s,h=read(reg,key,pin);return view(s,h)

def begin(reg,key,s,h,kind,args,sequence):
    need(not s['events'] or s['events'][-1]['status']!='PENDING','REGISTER_PENDING');need(len(s['events'])<MAX_EVENTS,'REGISTER_EVENT_CAP');c=charge(args['profile'],args['seconds']) if kind in ('backup','activate') else dict.fromkeys(FIELDS,0);used=validate(s);need(all(used[k]+c[k]<=s['limits'][k] for k in FIELDS),'MAINTENANCE_BUDGET');s['events'].append(dict(index=len(s['events']),kind=kind,start_pin=h,input_head=s['head'],input_path=s['active'],input_sequence=sequence,args=args,charge=c,status='PENDING',output_head=None,output_path=None,result=None));return write(reg,key,s,h)['register_head']

def finish(reg,key,s,h,result,*,new_head=None,new_path=None,state='DONE'):
    e=s['events'][-1];need(e['status']=='PENDING','REGISTER_NOT_PENDING');s['head']=new_head or s['head'];s['active']=new_path or s['active'];s['generation']+=int(e['kind']=='activate' and state=='DONE');e.update(status=state,output_head=s['head'],output_path=s['active'],result=result);return write(reg,key,s,h)

def active_view(s,key):
    v=X.status(s['active'],key,s['head']);need(v['authority_id']==s['authority_id'],'AUTHORITY_ID');return v

def operate(reg,key,pin,kind,args=None):
    """Normal A16c transitions through the registered path only. On uncertainty,
    leave durable pending entry; explicit reconciliation is required."""
    need(kind in ('reserve','perform','abandon'),'WRAPPER_KIND');reg=pathstr(reg);args={} if args is None else args
    if kind=='reserve':keys(args,'kind args');need(args['kind'] in ('compute','query','replay'),'WRAPPER_OPERATION')
    else:keys(args,'')
    with A9.lock(reg):
        s,h=read(reg,key,pin);v=active_view(s,key);need(not s['events'] or s['events'][-1]['status']!='PENDING','REGISTER_PENDING')
        if kind=='reserve':need(v['status'] not in ('RESERVED','RUNNING'),'PENDING');X.charge(args['kind'],args['args'],v['inner_snapshot'] is not None)
        if kind=='perform':need(v['status']=='RESERVED','NOT_RESERVED');
        if kind=='abandon':need(v['status'] in ('RESERVED','RUNNING'),'NO_PENDING')
        if kind=='perform':
            with X.tx(s['active']) as db:m,_,_,_=X.fetch(db,key,s['head']);need(m['events'][-1]['kind'] in ('compute','query','replay'),'WRAPPER_OPERATION')
        h=begin(reg,key,s,h,kind,args,v['sequence']);p=s['active'];old=s['head']
        if kind=='reserve':out=X.reserve(p,key,old,args['kind'],args['args'])
        elif kind=='perform':out=X.perform(p,key,old)
        else:out=X.abandon(p,key,old)
        return dict(finish(reg,key,s,h,{'authority_status':out['status'],'authority_sequence':out['sequence']},new_head=out['head']),authority=out)

def reconcile(reg,key,pin,observed):
    """Operator supplies independently inspected actual head. Never adopt arbitrary
    head or reset resource counters. No new math is asserted by reconciliation."""
    reg=pathstr(reg)
    with A9.lock(reg):
        s,h=read(reg,key,pin);need(s['events'] and s['events'][-1]['status']=='PENDING','REGISTER_NOT_PENDING');e=s['events'][-1];k=e['kind'];old=e['input_head'];p=s['active'];S.B.pin(observed)
        if k in ('backup','activate'):
            need(observed==old,'RECOVERY_HEAD_CHANGED');return finish(reg,key,s,h,{'recovery':'OPERATOR_CANCELLED_PUBLICATION_NOT_ACTIVATED'},state='RECONCILED')
        v=X.recover_status(p,key,old);need(v['head']==observed and v['authority_id']==s['authority_id'],'RECONCILE_HEAD');delta=v['sequence']-e['input_sequence']
        if observed==old:need(delta==0,'RECONCILE_DELTA')
        else:
            need(delta in ({'reserve':(1,), 'perform':(1,2), 'abandon':(1,)}[k]),'RECONCILE_DELTA')
            with X.tx(p) as db:
                m,_,_,_=X.fetch(db,key,observed);ev=m['events'][-1]
                if k=='reserve':need(ev['status']=='RESERVED' and ev['kind']==e['args']['kind'] and ev['args']==e['args']['args'],'RECONCILE_RESERVATION')
                elif k=='perform':need(ev['reservation_head']==old and ev['status'] in ('RUNNING','COMMITTED','FAILED'),'RECONCILE_PERFORM')
                else:need(ev['status']=='ABANDONED','RECONCILE_ABANDON')
        return finish(reg,key,s,h,{'recovery':'OPERATOR_RECONCILED_NO_FRESH_REPLAY','authority_status':v['status'],'authority_sequence':v['sequence']},new_head=observed,state='RECONCILED')

def outer_file(p):
    p=Path(p);st=p.lstat();need(stat.S_ISREG(st.st_mode) and 0<st.st_size<=X.DB_CAP,'OUTER_FILE');return p

def digest(p):
    p=outer_file(p);h=hashlib.sha256();n=0
    with p.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):n+=len(b);need(n<=X.DB_CAP,'OUTER_CAP');h.update(b)
    return h.hexdigest(),n

def snapshot(src,dst,key,head,deadline):
    # Hold a pinned read transaction, not a write transaction, for SQLite backup.
    src=outer_file(src);R.deadline_check(deadline)
    with contextlib.closing(sqlite3.connect(src.absolute().as_uri()+'?mode=ro',uri=True,isolation_level=None,timeout=1)) as db:
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH,R.CAP+X.META+8192);db.execute('PRAGMA trusted_schema=OFF');db.execute('PRAGMA query_only=ON');db.set_progress_handler(lambda:int(time.monotonic()>=deadline),1000);db.execute('BEGIN');need(db.execute('PRAGMA journal_mode').fetchone()[0]=='delete','JOURNAL_MODE');need(db.execute("SELECT type,name FROM sqlite_schema WHERE name NOT LIKE 'sqlite_%'").fetchall()==[('table','authority')],'AUTHORITY_SCHEMA');need(db.execute('PRAGMA table_info(authority)').fetchall()==[(0,'id','INTEGER',0,None,1),(1,'meta','BLOB',1,None,0),(2,'image','BLOB',1,None,0),(3,'head','TEXT',1,None,0)],'AUTHORITY_COLUMNS');s,b,h,ready=X.fetch(db,key,head);v=X.view(s,h,ready);need(v['status'] not in ('RESERVED','RUNNING') and ready,'PENDING_OR_UNREADY');ps=db.execute('PRAGMA page_size').fetchone()[0];need(db.execute('PRAGMA page_count').fetchone()[0]*ps<=X.DB_CAP,'OUTER_CAP')
        fd=os.open(dst,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        with contextlib.closing(sqlite3.connect(dst,isolation_level=None)) as out:
            out.execute('PRAGMA synchronous=EXTRA')
            def progress(status,left,total):R.deadline_check(deadline);need(total*ps<=X.DB_CAP,'OUTER_CAP')
            db.backup(out,pages=32,progress=progress,sleep=.01)
    R.deadline_check(deadline);return v

def verify_outer(p,key,head,deadline,profile):
    outer_file(p);R.no_sidecars(p);R.deadline_check(deadline)
    with X.tx(p) as db:
        db.set_progress_handler(lambda:int(time.monotonic()>=deadline),1000);need(db.execute('PRAGMA integrity_check(1)').fetchall()==[('ok',)],'OUTER_INTEGRITY');s,b,h,ready=X.fetch(db,key,head);v=X.view(s,h,ready);need(ready and v['status'] not in ('RESERVED','RUNNING'),'PENDING_OR_UNREADY')
    with tempfile.TemporaryDirectory() as d:
        inner=Path(d)/'inner';inner.write_bytes(b);iv,proof=R.verify(inner,key,s['inner_head'],deadline,profile)
    need(iv['claim_sha256']==s['claim_sha256'] and iv['snapshot_sha256']==s['inner_snapshot'] and iv['reserved']==s['inner_reserved'] and all(iv['reserved'][k]+iv['remaining'][k]==s['limits'][k] for k in X.FIELDS),'INNER_BINDING');R.deadline_check(deadline);return v,proof

def copy_exact(src,dst,expected,deadline):
    src=outer_file(src);R.no_sidecars(src);S.B.pin(expected);n=0;h=hashlib.sha256();fd=os.open(dst,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    with os.fdopen(fd,'wb') as out,src.open('rb') as f:
        for b in iter(lambda:f.read(65536),b''):R.deadline_check(deadline);n+=len(b);need(n<=X.DB_CAP,'OUTER_CAP');h.update(b);out.write(b)
    need(h.hexdigest()==expected,'BACKUP_DIGEST');R.no_sidecars(src)

def recovery(reg,key,pin,kind,destination,profile,seconds=30,*,source=None,expected_sha=None):
    need(kind in ('backup','activate'),'RECOVERY_KIND');reg=pathstr(reg);dest=Path(pathstr(destination));need(not os.path.lexists(dest),'DESTINATION_EXISTS');R.no_sidecars(dest);need(dest.parent.is_dir(),'DESTINATION_PARENT');a=dict(profile=profile,seconds=seconds);charge(profile,seconds)
    with A9.lock(reg):
        s,h=read(reg,key,pin);need(str(dest) not in (reg,s['active']),'DESTINATION_ACTIVE');need(not s['events'] or s['events'][-1]['status']!='PENDING','REGISTER_PENDING')
        if kind=='backup':v=active_view(s,key);need(v['status'] not in ('RESERVED','RUNNING') and v['adoption']=='READY','PENDING_OR_UNREADY');seq=v['sequence']
        else:
            need(source is not None and expected_sha is not None,'RESTORE_ARGUMENTS');
            if os.path.lexists(s['active']):active_view(s,key) # existing stale/corrupt active path must be quarantined explicitly
            a.update(source_sha256=S.B.pin(expected_sha),target=str(dest));seq=None # activation can work if original unavailable; verified backup supplies authority sequence
        h=begin(reg,key,s,h,kind,a,seq);deadline=time.monotonic()+seconds
        try:
            with tempfile.TemporaryDirectory(prefix='.cg-a16d-',dir=dest.parent) as d:
                stage=Path(d)/'outer.sqlite'
                if kind=='backup':original=snapshot(s['active'],stage,key,s['head'],deadline)
                else:copy_exact(source,stage,expected_sha,deadline)
                v,proof=verify_outer(stage,key,s['head'],deadline,profile);need(v['authority_id']==s['authority_id'],'AUTHORITY_ID');dg,n=digest(stage)
                if kind=='backup':need(v==original and v==active_view(s,key),'BACKUP_STATE_CHANGED')
                else:
                    need(dg==expected_sha,'BACKUP_DIGEST')
                    if os.path.lexists(s['active']):active_view(s,key)
                R.deadline_check(deadline);R.publish(stage,dest)
            result=dict(authority=v,database_sha256=dg,database_bytes=n,math='FRESH_DUAL_REPLAY' if proof else 'NO_SNAPSHOT',replay=proof,writer_activation='REGISTER_SWITCH_ONLY' if kind=='activate' else 'ARCHIVE_ONLY',release='HOLD')
        except Exception as exc:
            return dict(finish(reg,key,s,h,{'error':type(exc).__name__,'delivery':'FAILED_OR_UNCERTAIN_VERIFY_DESTINATION'},state='FAILED'),error=str(exc)[:200])
        # A crash after publication but before this commit leaves pending, never active.
        return dict(finish(reg,key,s,h,result,new_path=str(dest) if kind=='activate' else None),receipt=result)

def recover_register(reg,key,known):
    """Adjacent state inspection only; operator must independently approve pin."""
    S.B.pin(known);reg=pathstr(reg)
    with A9.lock(reg):
        o=load(S.B.regular_read(reg,CAP),CAP);keys(o,'state digest');s,h=read(reg,key,o['digest']);need(known in (h,s['previous'],s['events'][-1]['start_pin'] if s['events'] else None),'REGISTER_NOT_ADJACENT');return dict(view(s,h),recovery='OPERATOR_APPROVAL_REQUIRED_NOT_FRESHNESS_PROOF')

def main():
    import argparse,sys
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['enroll','status','reserve','perform','abandon','backup','activate','reconcile','recover-register']);p.add_argument('register');p.add_argument('--key',required=True);p.add_argument('--pin');p.add_argument('--authority');p.add_argument('--head');p.add_argument('--limits',nargs=4,type=int);p.add_argument('--args');p.add_argument('--destination');p.add_argument('--source');p.add_argument('--sha256');p.add_argument('--profile');p.add_argument('--seconds',type=int,default=30);a=p.parse_args()
    try:
        key=S.key_read(a.key)
        if a.action=='enroll':out=enroll(a.register,key,a.authority,a.head,dict(zip(FIELDS,a.limits)))
        elif a.action=='status':out=status(a.register,key,a.pin)
        elif a.action=='recover-register':out=recover_register(a.register,key,a.pin)
        elif a.action=='reconcile':out=reconcile(a.register,key,a.pin,a.head)
        elif a.action in ('backup','activate'):out=recovery(a.register,key,a.pin,a.action,a.destination,load(S.B.regular_read(a.profile,65536)),a.seconds,source=a.source,expected_sha=a.sha256)
        else:out=operate(a.register,key,a.pin,a.action,load(S.B.regular_read(a.args,65536)) if a.args else None)
        print(canonical(out).decode());return 2 if out.get('error') or out.get('authority',{}).get('status')=='FAILED' else 0
    except (ValueError,TypeError,KeyError,OSError,sqlite3.Error,OverflowError,RecursionError) as e:print(canonical({'status':'ERROR','reason':str(e)[:200],'release':'HOLD'}).decode(),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
