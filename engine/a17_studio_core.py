"""A17 local studio controller. Only A16d mutating entrypoints; no auto-recovery.
Trusted local paths, cooperative clients. Display is not a new math proof.
"""
from pathlib import Path
from fractions import Fraction as F
import os, re, copy
from cg_contract import canonical,load,parse,rat,sha,need,area,integer,keys,Invalid
import a16d_recovery as D
from a9_partition import box_for
ROOT=Path(__file__).resolve().parent
TOTAL=dict(probes=120,cpu_s=500,wall_s=500,arithmetic_calls=100_000_000)
RECOVERY=dict(calls=12,cpu_s=120,wall_s=240,arithmetic_calls=48_000_000)
def template(name):
    need(name in ('companion-4','companion-6','companion-8','householder-6','householder-8','diagonal','jordan'),'PRESET')
    if name in ('diagonal','jordan'):
        return dict(schema='cg-a3-claim-v1',matrix=[[['-1','0'],['8' if name=='jordan' else '0','0']],[['0','0'],['-1','0']]],domain=['-3','3','-3','3'],epsilon='1/2',depth=6,budget=64,target_unknown='1/3')
    return load((ROOT/'examples'/f'{name}.json').read_bytes())
def matrix_text(o):return '\n'.join(' '.join(r+(','+i if i!='0' else '') for r,i in row) for row in o['matrix'])
def model(text,domain,epsilon,depth,budget,target):
    need(len(text)<=8192,'MATRIX_TEXT_SIZE')
    m=[]
    for row in text.strip().splitlines():
        rr=[]
        for x in row.split():
            p=x.split(',');need(len(p) in (1,2),'MATRIX_CELL');rr.append(p if len(p)==2 else [p[0],'0'])
        m.append(rr)
    o=dict(schema='cg-a3-claim-v1',matrix=m,domain=domain.split(),epsilon=epsilon,depth=depth,budget=budget,target_unknown=target);parse(o);return o

def publish_new(path,raw):
    # create-only: no silent replacement of user files
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())

def validate_partition(o,response):
    q=parse(o);r=response;need(r['schema']=='cg-a16-response-v1' and r['consumer']=='3d-factory' and r['operation']=='partition','PARTITION_RESPONSE');need(r['claim_sha256']==sha(canonical(o)) and r['release']=='HOLD' and r['fresh_replay'] is False and r['formal']=='NOT_RUN' and r['assurance']=='AUTHENTICATED_STORED_DUAL_REPLAY','EVIDENCE_SCOPE')
    need(r['response_sha256']==sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:v for k,v in r.items() if k!='response_sha256'})),'RESPONSE_DIGEST');d=r['data'];need(d['domain']==r['domain']==list(map(str,q.domain)),'DOMAIN_BINDING');cells=d['cells'];need(type(cells) is list and 1<=len(cells)<=q.budget,'CELLS');paths={};sums=dict.fromkeys(('INSIDE','OUTSIDE','UNKNOWN'),F(0))
    for c in cells:
        keys(c,'path box tag');p=c['path'];b=box_for(q,p);need(p not in paths and c['box']==list(map(str,b)) and c['tag'] in sums,'CELL_BINDING');paths[p]=c;sums[c['tag']]+=area(b)
    visited=set()
    def walk(p):
        if p in paths:visited.add(p);return
        need(len(p)<q.depth,'MISSING_CELL');a={int(k[len(p)])//2 for k in paths if k.startswith(p) and len(k)>len(p)};need(len(a)==1,'PARTITION_AXIS');i=2*a.pop();walk(p+str(i));walk(p+str(i+1))
    walk('');need(visited==set(paths),'ORPHAN_CELL');a=area(q.domain);lo=sums['INSIDE'];hi=a-sums['OUTSIDE'];want=dict(window=list(map(str,q.domain)),window_area=str(a),interval=[str(lo),str(hi)],inside_area=str(lo),outside_area=str(sums['OUTSIDE']),unknown_area=str(sums['UNKNOWN']),unknown_fraction=str(sums['UNKNOWN']/a));need(d['area']==want and sum(sums.values())==a,'AREA_BINDING');return d

def geometry(o,r):
    d=validate_partition(o,r);x0,x1,y0,y1=map(F,d['domain']);w=x1-x0;h=y1-y0;scale=max(w,h)
    return dict(width=float(w/scale),height=float(h/scale),cells=[dict(path=c['path'],tag=c['tag'],box=c['box'],x=float((F(c['box'][0])-x0)/scale),y=float((y1-F(c['box'][3]))/scale),w=float((F(c['box'][1])-F(c['box'][0]))/scale),h=float((F(c['box'][3])-F(c['box'][2]))/scale)) for c in d['cells']])

class Session:
    def __init__(self,folder,key,pin,o):self.folder=Path(folder);self.key=key;self.pin=pin;self.claim=copy.deepcopy(o);self.response=None;self.blocked=False
    @property
    def reg(self):return self.folder/'register.json'
    @classmethod
    def create(cls,folder,o,total=None,recovery=None):
        parse(o);p=Path(folder).absolute();need(p==p.resolve(),'CANONICAL_PATH_REQUIRED');p.mkdir(mode=0o700);publish_new(p/'claim.json',canonical(o));D.S.keygen(p/'key.bin');k=D.S.key_read(p/'key.bin');a=D.X.init(p/'authority.sqlite',k,p/'claim.json',TOTAL if total is None else total);z=D.enroll(p/'register.json',k,p/'authority.sqlite',a['head'],RECOVERY if recovery is None else recovery);return cls(p,k,z['register_head'],o)
    @classmethod
    def attach(cls,folder,pin):
        p=Path(folder).absolute();need(p==p.resolve(),'CANONICAL_PATH_REQUIRED');o=load(D.S.B.regular_read(p/'claim.json',65536));parse(o);s=cls(p,D.S.key_read(p/'key.bin'),pin,o);s.status();return s
    def status(self):
        r=D.status(self.reg,self.key,self.pin);a=D.X.status(r['active'],self.key,r['authority_head']);need(a['claim_sha256']==sha(canonical(self.claim)),'CLAIM_BINDING');return dict(register=r,authority=a)
    def _change(self,fn):
        need(not self.blocked,'SESSION_REOPEN_REQUIRED');self.response=None
        try:z=fn();self.pin=z['register_head'];return z
        except Exception:self.blocked=True;raise
    def op(self,k,args=None):return self._change(lambda:D.operate(self.reg,self.key,self.pin,k,args))
    def run(self,kind,args):
        self.op('reserve',dict(kind=kind,args=args));z=self.op('perform');need(z['authority']['status']=='COMMITTED','OPERATION_NOT_COMMITTED');return z
    def compute(self,work=17):
        integer(work,1,769);a=load((ROOT/'a16d_examples/compute.json').read_bytes())['args'];a['compute']['work']=work;return self.run('compute',a)
    def query(self,consumer='3d-factory',params=None):
        import a16_consumer as C
        need(consumer in C.REGISTRY,'UNKNOWN_CONSUMER');req=dict(schema=C.REQUEST,consumer=consumer,operation=C.REGISTRY[consumer].operation,claim_sha256=sha(canonical(self.claim)),params=params or {});C.request(canonical(req));z=self.run('query',dict(request=req,cpu=2,seconds=5,memory=128));a=z['authority'];index=None
        # receipt is read from the exact registered authority head, not from a different state
        with D.X.tx(z['active']) as db:m,_,_,_=D.X.fetch(db,self.key,a['head']);index=m['events'][-1]['index']
        r=D.X.receipt(z['active'],self.key,a['head'],index)['result']['receipt']['response'];need(r['request_sha256']==sha(canonical(req)) and r['source_head']==a['inner_head'] and r['snapshot_sha256']==a['inner_snapshot'],'QUERY_BINDING')
        if consumer=='3d-factory':validate_partition(self.claim,r);self.response=r
        return r
    def replay(self):
        p=load((ROOT/'a16d_examples/profile.json').read_bytes());return self.run('replay',dict(profile=p,seconds=20))
    def backup(self,dest):
        p=load((ROOT/'a16d_examples/profile.json').read_bytes());z=self._change(lambda:D.recovery(self.reg,self.key,self.pin,'backup',dest,p,20));need('error' not in z,'BACKUP_FAILED');return z['receipt']
    def activate(self,src,digest,dest):
        p=load((ROOT/'a16d_examples/profile.json').read_bytes());z=self._change(lambda:D.recovery(self.reg,self.key,self.pin,'activate',dest,p,20,source=src,expected_sha=digest));need('error' not in z,'ACTIVATION_FAILED');return z['receipt']
    def export(self,dest):
        need(self.response is not None,'NO_CURRENT_PARTITION');from a17_viewer import render
        # export an immutable historical view, not proof of current authority freshness
        publish_new(dest,render(self.claim,self.response).encode('utf-8'))
