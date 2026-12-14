"""A17d: authenticated case-granular experiment ledger, trusted local POSIX only.
Separate reserve/perform allows external pin retention before work; no retry/refund.
Historical result binding, not a fresh mathematical replay. No global OS sandbox.
"""
import copy, hashlib, hmac, threading, argparse
from pathlib import Path
import a17c_sweep as S
from cg_contract import canonical, load, sha, need, keys, integer
B=S.B; D=B.D; CAP=512*1024; SCHEMA='cg-a17d-workspace-v1'

def path(p):
    p=Path(p).absolute();need(p==p.resolve(),'CANONICAL_PATH');return p

def mac(k,s):
    need(type(k) is bytes and len(k)==32,'KEY_LENGTH');return hmac.new(k,b'CG-A17D-WORKSPACE-V1\0'+canonical(s),hashlib.sha256).hexdigest()

def validate(s,root):
    keys(s,'schema root code plan plan_sha256 events seq previous release')
    need(s['schema']==SCHEMA and s['root']==str(root) and s['code']==sha(Path(__file__).read_bytes()) and s['release']=='HOLD','WORKSPACE_PROFILE');t=S.validate_plan(s['plan']);need(s['plan_sha256']==S.digest(s['plan']),'PLAN_BINDING')
    es=s['events'];need(type(es) is list and len(es)<=len(s['plan']['cases']),'EVENT_COUNT');seq=0
    for i,e in enumerate(es):
        keys(e,'id status charge report_sha256 register_pin');need(e['id']==s['plan']['cases'][i]['id'],'CASE_ORDER');need(type(e['charge']) is dict and all(type(x) is int for x in e['charge'].values()) and e['charge']==t,'CHARGE');st=e['status'];need(st in ('RESERVED','COMPLETE','FAILED','ABANDONED'),'STATE');seq+=1 if st=='RESERVED' else 2
        if st=='RESERVED':need(i==len(es)-1,'PENDING_ORDER')
        if st=='COMPLETE':D.S.B.pin(e['report_sha256']);D.S.B.pin(e['register_pin'])
        else:need(e['report_sha256'] is None and e['register_pin'] is None,'NONCOMMIT_EVIDENCE')
    need(type(s['seq']) is int and s['seq']==seq,'SEQUENCE')
    if seq:D.S.B.pin(s['previous'])
    else:need(s['previous'] is None,'GENESIS')
    return {k:t[k]*len(es) for k in t}

def read(root,k,pin):
    root=path(root);D.S.B.pin(pin);o=load(D.S.B.regular_read(root/'workspace.json',CAP),CAP);keys(o,'state head');s=o['state'];h=D.S.B.pin(o['head']);need(hmac.compare_digest(h,mac(k,s)) and hmac.compare_digest(h,pin),'WORKSPACE_PIN');validate(s,root);return s,h

def view(s,h):
    spent=validate(s,Path(s['root']));return dict(head=h,sequence=s['seq'],reserved=spent,remaining={k:s['plan']['total'][k]-spent[k] for k in spent},events=copy.deepcopy(s['events']),release='HOLD')

def init(root,k,p):
    root=path(root);S.validate_plan(p);s=dict(schema=SCHEMA,root=str(root),code=sha(Path(__file__).read_bytes()),plan=p,plan_sha256=S.digest(p),events=[],seq=0,previous=None,release='HOLD');validate(s,root);h=mac(k,s);root.mkdir(mode=0o700);B.publish_new(root/'workspace.json',canonical(dict(state=s,head=h)));return view(s,h)

def write(root,k,s,h):
    s['seq']+=1;s['previous']=h;validate(s,root);new=mac(k,s);raw=canonical(dict(state=s,head=new));need(len(raw)<=CAP,'WORKSPACE_CAP');D.A9.atomic(root/'workspace.json',raw);return view(s,new)

def one_plan(s,i):
    p=copy.deepcopy(s['plan']);p['cases']=[p['cases'][i]];p['total']=S.budget(p['epochs'],p['work']);S.validate_plan(p);return p

def reserve(root,k,pin):
    root=path(root)
    with D.A9.lock(root/'workspace.json'):
        s,h=read(root,k,pin);es=s['events'];need(not es or es[-1]['status']!='RESERVED','PENDING');need(len(es)<len(s['plan']['cases']),'ALL_CASES_RESERVED');c=s['plan']['cases'][len(es)];need(not (root/c['id']).exists(),'CASE_PATH_EXISTS');es.append(dict(id=c['id'],status='RESERVED',charge=S.budget(s['plan']['epochs'],s['plan']['work']),report_sha256=None,register_pin=None));return write(root,k,s,h)

def verify_case(root,s,i,expected_report=None,expected_pin=None):
    """Bind report to exact authenticated final authority receipt. No new query or replay."""
    p=one_plan(s,i);c=p['cases'][0];folder=root/c['id'];r=load(D.S.B.regular_read(folder/'report.json',S.MAX_REPORT),S.MAX_REPORT);S.validate_report(r);need(r['plan']==p and len(r['records'])==1,'CASE_PLAN');v=r['records'][0];need(v['outcome']=='COMPLETE','CASE_NOT_COMPLETE')
    if expected_report is not None:need(r['report_sha256']==expected_report,'CASE_REPORT_PIN')
    if expected_pin is not None:need(v['register_pin']==expected_pin,'CASE_REGISTER_PIN')
    session=B.Session.attach(folder/c['id'],v['register_pin']);z=session.status();a=z['authority'];need(a is not None and a['reserved']==v['reserved']==p['total'],'CASE_LEDGER');need(a['inner_snapshot']==v['response']['snapshot_sha256'] and a['inner_head']==v['response']['source_head'],'CASE_RESULT_BINDING')
    with D.X.tx(z['register']['active']) as db:m,_,_,_=D.X.fetch(db,session.key,a['head']);e=m['events'][-1];need(e['kind']=='query' and e['status']=='COMMITTED','CASE_QUERY');need(e['result']['receipt']['response']==v['response'],'CASE_RECEIPT_BINDING');need(len(m['events'])==2*p['epochs'] and all(x['status']=='COMMITTED' and x['kind']==('compute' if j%2==0 else 'query') for j,x in enumerate(m['events'])),'CASE_EPOCH_BINDING')
    return r

def perform(root,k,pin,stop=None):
    root=path(root)
    with D.A9.lock(root/'workspace.json'):
        s,h=read(root,k,pin);need(s['events'] and s['events'][-1]['status']=='RESERVED','NOT_RESERVED');i=len(s['events'])-1;e=s['events'][i];folder=root/e['id'];need(not folder.exists(),'UNCERTAIN_CASE_NO_RETRY')
        try:
            S.run(one_plan(s,i),folder,stop or threading.Event());r=verify_case(root,s,i);e.update(status='COMPLETE',report_sha256=r['report_sha256'],register_pin=r['records'][0]['register_pin'])
        except Exception:
            e['status']='FAILED'
        return write(root,k,s,h)

def abandon(root,k,pin):
    root=path(root)
    with D.A9.lock(root/'workspace.json'):
        s,h=read(root,k,pin);need(s['events'] and s['events'][-1]['status']=='RESERVED','NOT_RESERVED');s['events'][-1]['status']='ABANDONED';return write(root,k,s,h)

def inspect(root,k,pin):
    root=path(root)
    with D.A9.lock(root/'workspace.json'):
        s,h=read(root,k,pin);v=view(s,h);entries=[]
        for i,e in enumerate(s['events']):
            if e['status']=='COMPLETE':entries+=verify_case(root,s,i,e['report_sha256'],e['register_pin'])['records']
        v['comparison']=S.compare(entries);v['scope']='AUTHENTICATED_STORED_RECEIPTS_NOT_FRESH_REPLAY';return v

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('action',choices=['init','reserve','perform','abandon','inspect']);ap.add_argument('root',type=Path);ap.add_argument('--key',required=True,type=Path);ap.add_argument('--head');ap.add_argument('--plan',type=Path);a=ap.parse_args();need(not a.key.resolve().is_relative_to(a.root.resolve()),'EXTERNAL_KEY_REQUIRED');k=D.S.key_read(a.key)
    v=init(a.root,k,load(D.S.B.regular_read(a.plan,65536))) if a.action=='init' else globals()[a.action](a.root,k,a.head);print(canonical(v).decode())
