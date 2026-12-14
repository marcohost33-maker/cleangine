"""One explicitly pinned step at a time, on the existing A17d workspace.
No new ledger; same A16d/A16c authority, full case reservation retained.
Trusted cooperating local clients only; never automatically adopt a discovered head.
"""
from pathlib import Path
from contextlib import contextmanager
import copy
import a17d_workspace as W
import a17e_evidence as Evidence
import a17e_transfer as Transfer
import a16_consumer as C
from cg_contract import canonical, load, sha, need
B=W.B; D=W.D; S=W.S

@contextmanager
def reserved(root,key,head):
    root=W.path(root)
    with D.A9.lock(root/'workspace.json'):
        s,h=W.read(root,key,head)
        need(s['events'] and s['events'][-1]['status']=='RESERVED','NOT_RESERVED')
        i=len(s['events'])-1;p=W.one_plan(s,i);c=p['cases'][0];folder=root/c['id'];session=folder/c['id']
        yield root,s,h,i,p,c,folder,session

def start(root,key,head):
    with reserved(root,key,head) as (_,s,h,i,p,c,folder,session):
        need(not folder.exists() and not folder.is_symlink(),'CASE_PATH_EXISTS')
        folder.mkdir(mode=0o700);B.publish_new(folder/'plan.json',canonical(p))
        x=B.Session.create(session,c['claim'],total=p['total'])
        return dict(workspace_head=h,session_pin=x.pin,case=c['id'],next='RESERVE_COMPUTE',completed_epochs=0,release='HOLD')

def expected_args(p,c,kind):
    if kind=='compute':
        a=load((B.ROOT/'a16d_examples/compute.json').read_bytes())['args'];a['compute']['work']=p['work'];return a
    req=dict(schema=C.REQUEST,consumer='3d-factory',operation='partition',claim_sha256=sha(canonical(c['claim'])),params={})
    return dict(request=req,cpu=2,seconds=5,memory=128)

def validate_history(p,c,m):
    need(m['claim_sha256']==sha(canonical(c['claim'])),'CASE_CLAIM')
    need(m['limits']==p['total'] and m['baseline']==D.X.ZERO and m['imported'] is False,'CASE_LEDGER_PROFILE')
    es=m['events'];need(len(es)<=2*p['epochs'],'CASE_EPOCH_COUNT')
    for j,e in enumerate(es):
        kind='compute' if j%2==0 else 'query'
        need(e['kind']==kind and e['args']==expected_args(p,c,kind),'CASE_OPERATION_BINDING')
        need(e['status']=='COMMITTED' or j==len(es)-1 and e['status'] in ('RESERVED','RUNNING','FAILED','ABANDONED'),'CASE_PREFIX')
    return es

def check(p,c,session,pin):
    x=B.Session.attach(session,pin);need(x.claim==c['claim'],'CASE_CLAIM')
    z=x.status();r=z['register'];need(not r['pending'] and z['authority'] is not None,'RECOVERY_REQUIRED');a=z['authority'];need(a['authority_id']==r['authority_id'],'AUTHORITY_ID')
    with D.X.tx(r['active']) as db:m,_,_,_=D.X.fetch(db,x.key,a['head'])
    es=validate_history(p,c,m)
    done=sum(e['status']=='COMMITTED' for e in es);last=es[-1]['status'] if es else None
    if last in ('RUNNING','FAILED','ABANDONED'):nxt='HOLD_'+last
    elif last=='RESERVED':nxt='PERFORM_'+es[-1]['kind'].upper()
    elif done==2*p['epochs']:nxt='FINALIZE'
    else:nxt='RESERVE_'+('COMPUTE' if done%2==0 else 'QUERY')
    v=dict(session_pin=x.pin,case=c['id'],next=nxt,completed_epochs=done//2,completed_operations=done,reserved=a['reserved'],remaining=a['remaining'],release='HOLD')
    if done>=2:
        # Last committed query, may precede a newer compute. Explicit historical label.
        j=2*(done//2)-1;resp=es[j]['result']['receipt']['response'];B.validate_partition(c['claim'],resp)
        v['last_partition']=copy.deepcopy(resp);v['partition_is_previous_operation']=done%2==1
    return x,v,es

def status(root,key,head,pin):
    with reserved(root,key,head) as (_,s,h,i,p,c,folder,session):
        _,v,_=check(p,c,session,pin);return dict(v,workspace_head=h)

def step(root,key,head,pin,action):
    """Exactly one reserve OR perform. Caller retains returned pin before next step."""
    with reserved(root,key,head) as (_,s,h,i,p,c,folder,session):
        x,v,es=check(p,c,session,pin);need(action==v['next'] and action in ('RESERVE_COMPUTE','RESERVE_QUERY','PERFORM_COMPUTE','PERFORM_QUERY'),'STEP_NOT_ALLOWED')
        if action.startswith('RESERVE_'):
            kind=action[8:].lower();args=expected_args(p,c,kind);x.preflight(kind,args);x.op('reserve',dict(kind=kind,args=args))
        else:x.op('perform')
        _,v,_=check(p,c,session,x.pin);return dict(v,workspace_head=h)

def recovery_candidate(root,key,head,known):
    """Read-only adjacent pin discovery. Operator must independently approve."""
    with reserved(root,key,head) as (_,s,h,i,p,c,folder,session):
        k=D.S.key_read(session/'key.bin');r=D.recover_register(session/'register.json',k,known);out=dict(workspace_head=h,case=c['id'],candidate_pin=r['register_head'],pending=r['pending'],scope='OPERATOR_APPROVAL_REQUIRED_NOT_FRESHNESS_PROOF',release='HOLD')
        if r['pending']:
            x=B.Session.attach(session,r['register_head']);out['candidate_authority']=x.recovery_candidate()['observed']
        return out

def reconcile(root,key,head,pin,observed):
    with reserved(root,key,head) as (_,s,h,i,p,c,folder,session):
        x=B.Session.attach(session,pin);need(x.claim==c['claim'],'CASE_CLAIM')
        r=D.status(x.reg,x.key,pin);need(r['pending'],'REGISTER_NOT_PENDING')
        # Validate the proposed authority against the case plan before changing the register.
        with D.X.tx(r['active']) as db:m,_,_,_=D.X.fetch(db,x.key,observed)
        validate_history(p,c,m);x.reconcile(observed)
        _,v,_=check(p,c,session,x.pin);return dict(v,workspace_head=h)

def finalize(root,key,head,pin):
    with reserved(root,key,head) as (root,s,h,i,p,c,folder,session):
        x,v,es=check(p,c,session,pin);need(v['next']=='FINALIZE','CASE_NOT_COMPLETE')
        rec=dict(id=c['id'],claim=c['claim'],response=v['last_partition'],response_epoch=p['epochs'],register_pin=pin,reserved=v['reserved'],epochs=p['epochs'],outcome='COMPLETE')
        report=S.make_report(p,[rec]);S.validate_report(report);f=folder/'report.json'
        if f.exists():need(load(D.S.B.regular_read(f,S.MAX_REPORT),S.MAX_REPORT)==report,'STAGED_REPORT_MISMATCH')
        else:B.publish_new(f,canonical(report))
        W.verify_case(root,s,i,report['report_sha256'],pin)
        s['events'][i].update(status='COMPLETE',report_sha256=report['report_sha256'],register_pin=pin)
        return W.write(root,key,s,h)

def workspace_recovery_candidate(root,key,known):
    """Adjacent workspace head inspection, no adoption or mutation."""
    root=W.path(root);D.S.B.pin(known)
    with D.A9.lock(root/'workspace.json'):
        o=load(D.S.B.regular_read(root/'workspace.json',W.CAP),W.CAP);s,h=W.read(root,key,o['head']);need(known in (h,s['previous']),'WORKSPACE_NOT_ADJACENT')
        return dict(candidate_head=h,sequence=s['seq'],scope='OPERATOR_APPROVAL_REQUIRED_NOT_FRESHNESS_PROOF',release='HOLD')
