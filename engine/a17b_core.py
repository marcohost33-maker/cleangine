"""A17b local studio overlay; historical engine and A17 files unchanged."""
from a17_studio_core import *
import a17_studio_core as old
import tempfile
from threading import Event

def publish_new(path,raw):
    path=Path(path).absolute();need(path==path.resolve(),'CANONICAL_PATH_REQUIRED')
    with tempfile.TemporaryDirectory(prefix='.cg-export-',dir=path.parent) as tmp:
        p=Path(tmp)/'staged';old.publish_new(p,raw);D.R.publish(p,path)

def validate_partition(o,r):
    d=old.validate_partition(o,r);q=parse(o)
    need(type(r['dimension']) is int and r['dimension']==q.n and r['epsilon']==str(q.eps),'MODEL_METADATA')
    need(r['scope']=='COMPLEX_PLANE_RECTANGLES_NOT_3D_GEOMETRY' and r['optimization']=='NOT_PROVEN_OPTIMAL','RESPONSE_SCOPE')
    for k in ('certificate_digest','receipt_sha256','source_head','snapshot_sha256','request_sha256'):D.S.B.pin(r[k])
    need(type(r['result_is_previous_commit']) is bool,'PREVIOUS_COMMIT_TYPE')
    return d

def geometry(o,r):
    d=validate_partition(o,r);x0,x1,y0,y1=map(F,d['domain']);w=x1-x0;h=y1-y0;scale=max(w,h)
    return dict(width=float(w/scale),height=float(h/scale),cells=[dict(path=c['path'],tag=c['tag'],box=c['box'],x=float((F(c['box'][0])-x0)/scale),y=float((y1-F(c['box'][3]))/scale),w=float((F(c['box'][1])-F(c['box'][0]))/scale),h=float((F(c['box'][3])-F(c['box'][2]))/scale)) for c in d['cells']])

class Session(old.Session):
    recovery_only=False
    @classmethod
    def create(cls,folder,o,total=None,recovery=None):
        # Known invalid inputs must not create partial sessions.
        D.S.J.limits(TOTAL if total is None else total);D.counter(RECOVERY if recovery is None else recovery)
        return super().create(folder,o,total,recovery)
    @classmethod
    def attach(cls,folder,pin):
        p=Path(folder).absolute();need(p==p.resolve(),'CANONICAL_PATH_REQUIRED');o=load(D.S.B.regular_read(p/'claim.json',65536));parse(o);s=cls(p,D.S.key_read(p/'key.bin'),pin,o)
        r=D.status(s.reg,s.key,pin)
        # Only an absent path (not damaged data) permits recovery-only opening.
        if not os.path.lexists(r['active']) or r['pending']:
            s.recovery_only=True
        else:s.status()
        return s
    def status(self):
        r=D.status(self.reg,self.key,self.pin)
        if self.recovery_only:return dict(register=r,authority=None)
        return super().status()
    def preflight(self,kind,args):
        need(not self.recovery_only and not self.blocked,'RECOVERY_OR_REOPEN_REQUIRED');z=self.status();v=z['authority'];r=z['register'];need(not r['pending'] and v['status'] not in ('RESERVED','RUNNING'),'PENDING')
        need(v['adoption']=='READY' or kind=='replay','IMPORT_REPLAY_REQUIRED')
        if kind=='query':need(v['inner_snapshot'] is not None,'NO_SNAPSHOT');need(args['request']['claim_sha256']==v['claim_sha256'],'QUERY_CLAIM_BINDING')
        c=D.X.charge(kind,args,v['inner_snapshot'] is not None);need(all(c[k]<=v['remaining'][k] for k in c),'GLOBAL_BUDGET_EXHAUSTED')
        # Two register entries, one authority event for normal operation.
        m,_=D.read(self.reg,self.key,self.pin);need(len(m['events'])+2<=D.MAX_EVENTS,'REGISTER_EVENT_CAP')
        with D.X.tx(r['active']) as db:s,_,_,_=D.X.fetch(db,self.key,v['head']);need(len(s['events'])<D.X.MAX_EVENTS,'EVENT_CAP')
        return c
    def op(self,k,args=None):
        need(not self.recovery_only,'RECOVERY_OR_REOPEN_REQUIRED');return super().op(k,args)
    def run(self,kind,args):
        self.preflight(kind,args);return super().run(kind,args)
    def compute_and_query(self,work,stop:Event):
        if stop.is_set():return dict(outcome='STOPPED_BEFORE_COMPUTE',response=None,status=self.status())
        self.compute(work)
        if stop.is_set():return dict(outcome='STOPPED_AFTER_COMMIT',response=None,status=self.status())
        try:r=self.query()
        except Exception as exc:
            if self.blocked:raise
            return dict(outcome='COMMITTED_QUERY_NOT_AVAILABLE',response=None,status=self.status(),reason=str(exc)[:160])
        return dict(outcome='COMMITTED',response=r,status=self.status())
    def recovery_candidate(self):
        r=D.status(self.reg,self.key,self.pin);need(r['pending'],'REGISTER_NOT_PENDING');m,_=D.read(self.reg,self.key,self.pin);e=m['events'][-1]
        if e['kind'] in ('backup','activate'):observed=e['input_head']
        else:
            v=D.X.recover_status(r['active'],self.key,e['input_head']);need(v['claim_sha256']==sha(canonical(self.claim)),'CLAIM_BINDING');observed=v['head']
        return dict(register_head=self.pin,observed=observed,kind=e['kind'],scope='OPERATOR_APPROVAL_REQUIRED_NOT_FRESHNESS_PROOF')
    def reconcile(self,observed):
        D.S.B.pin(observed);need(self.recovery_candidate()['observed']==observed,'RECONCILE_HEAD');self._change(lambda:D.reconcile(self.reg,self.key,self.pin,observed));r=D.status(self.reg,self.key,self.pin);self.recovery_only=not os.path.lexists(r['active']);return self.status()
    def activate(self,src,digest,dest):
        r=D.status(self.reg,self.key,self.pin);need(not r['pending'],'REGISTER_PENDING');v=D.X.status(src,self.key,r['authority_head']);need(v['claim_sha256']==sha(canonical(self.claim)) and v['authority_id']==r['authority_id'],'RESTORE_CLAIM_BINDING')
        receipt=super().activate(src,digest,dest);self.recovery_only=False;self.status();return receipt
    def query(self,*args,**kwargs):
        r=super().query(*args,**kwargs)
        if r['consumer']=='3d-factory':
            try:validate_partition(self.claim,r)
            except Exception:self.response=None;raise
        return r
    def export(self,dest):
        need(self.response is not None,'NO_CURRENT_PARTITION');from a17b_viewer import render
        publish_new(dest,render(self.claim,self.response).encode('utf-8'))
