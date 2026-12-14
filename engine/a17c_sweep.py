"""A17c bounded, sequential local scientific experiments. Historical export is not authentication."""
import copy, time, re, threading, argparse, sys
from pathlib import Path
from fractions import Fraction as F
import a17b_core as B
from cg_contract import canonical, load, parse, rat, sha, need, keys, integer, area
SCHEMA='cg-a17c-plan-v1'; REPORT='cg-a17c-report-v1'; MAX_CASES=12; MAX_REPORT=8*1024*1024
FIELDS=tuple(B.TOTAL)
PRESETS=('diagonal','jordan','companion-4','companion-6','companion-8','householder-6','householder-8')
def budget(epochs,work):
    integer(epochs,1,3);integer(work,1,129)
    a=load((B.ROOT/'a16d_examples/compute.json').read_bytes())['args'];a['compute']['work']=work
    charges=[B.D.X.charge('compute',a,i>0) for i in range(epochs)]
    t={k:sum(c[k] for c in charges) for k in FIELDS};t['cpu_s']+=2*epochs;t['wall_s']+=5*epochs
    return B.D.S.J.limits(t)
def digest(o):return sha(b'CG-A17C-PLAN-V1\0'+canonical(o))
def validate_plan(o):
    keys(o,'schema cases epochs work total');need(o['schema']==SCHEMA,'PLAN_SCHEMA');c=o['cases'];need(type(c) is list and 1<=len(c)<=MAX_CASES,'CASE_COUNT');t=budget(o['epochs'],o['work']);seen=set();labels=set();dom=None
    for v in c:
        keys(v,'id label claim');need(type(v['id']) is str and re.fullmatch(r'case-[0-9]{2}',v['id']) is not None and v['id'] not in labels,'CASE_ID');labels.add(v['id']);need(type(v['label']) is str and 1<=len(v['label'])<=80 and v['label'].isprintable(),'CASE_LABEL');q=parse(v['claim']);h=sha(canonical(v['claim']));need(h not in seen,'DUPLICATE_CLAIM');seen.add(h);need(dom is None or q.domain==dom,'COMMON_DOMAIN_REQUIRED');dom=q.domain
    want={k:t[k]*len(c) for k in FIELDS};need(type(o['total']) is dict and all(type(x) is int for x in o['total'].values()) and o['total']==want,'PLAN_TOTAL');return t

def plan(models,epsilons,epochs=1,work=17):
    need(type(models) is list and type(epsilons) is list and 1<=len(models)*len(epsilons)<=MAX_CASES,'CASE_COUNT');t=budget(epochs,work);cases=[]
    for label,base in models:
        for e in epsilons:
            rat(e);c=copy.deepcopy(base);c['epsilon']=e;parse(c);cases.append(dict(id=f'case-{len(cases)+1:02}',label=f'{label} · eps={e}',claim=c))
    p=dict(schema=SCHEMA,cases=cases,epochs=epochs,work=work,total={k:t[k]*len(cases) for k in FIELDS});validate_plan(p);return p

def grid(q,r,n):
    """Exact dyadic common grid. No float classification or interpolation."""
    b=q.domain;dx=b[1]-b[0];dy=b[3]-b[2];g=bytearray([255])*(n*n);tags={'UNKNOWN':0,'INSIDE':1,'OUTSIDE':2}
    for c in r['data']['cells']:
        x0,x1,y0,y1=map(F,c['box']);u=[(x0-b[0])*n/dx,(x1-b[0])*n/dx,(y0-b[2])*n/dy,(y1-b[2])*n/dy];need(all(x.denominator==1 and 0<=x<=n for x in u),'GRID_ALIGNMENT');a,z,h,k=map(int,u);need(a<z and h<k,'GRID_CELL');tag=tags[c['tag']]
        for y in range(h,k):
            i=y*n+a;j=y*n+z;need(all(x==255 for x in g[i:j]),'GRID_OVERLAP');g[i:j]=bytes([tag])*(z-a)
    need(255 not in g,'GRID_COVERAGE');return g

def compare(entries):
    """Exact packed masks: one bit per tile (stored one per byte for fast construction)."""
    if not entries:return dict(grid_side=0,rows=[],differences=[])
    need(len(entries)<=MAX_CASES,'CASE_COUNT');qs=[parse(x['claim']) for x in entries];need(all(q.domain==qs[0].domain for q in qs),'COMMON_DOMAIN_REQUIRED');n=2**max(q.depth for q in qs);N=n*n;unit=area(qs[0].domain)/N;full=int.from_bytes(b'\x01'*N,'little');raw=[];groups={};ids=set()
    for i,(x,q) in enumerate(zip(entries,qs)):
        need(x['id'] not in ids,'CASE_ID');ids.add(x['id']);B.validate_partition(x['claim'],x['response']);g=grid(q,x['response'],n);raw.append(tuple(int.from_bytes(bytes(v==tag for v in g),'little') for tag in (1,2)));groups.setdefault(q.a,[]).append(i)
    masks=list(raw)
    for indices in groups.values():
        for i in indices:
            inside,outside=raw[i]
            for j in indices:
                if qs[j].eps<=qs[i].eps:inside|=raw[j][0]
                if qs[j].eps>=qs[i].eps:outside|=raw[j][1]
            need(not inside&outside,'EPSILON_NESTING_CONTRADICTION');masks[i]=(inside,outside)
    rows=[];diff=[]
    for i,x in enumerate(entries):
        a,b=raw[i];I,O=masks[i];lo=a.bit_count()*unit;hi=(N-b.bit_count())*unit;L=I.bit_count()*unit;U=(N-O.bit_count())*unit
        rows.append(dict(id=x['id'],epsilon=str(qs[i].eps),raw=[str(lo),str(hi)],derived=[str(L),str(U)],unknown=str(U-L),gain=str((hi-lo)-(U-L))))
        for j in range(i):
            J,P=masks[j];same=qs[i].a==qs[j].a
            if same and qs[i].eps==qs[j].eps:low=high=0
            elif same and qs[i].eps>qs[j].eps:low=(I&P).bit_count();high=(full&~(O|J)).bit_count()
            elif same:low=-(full&~(P|I)).bit_count();high=-(J&O).bit_count()
            else:low=I.bit_count()+P.bit_count()-N;high=N-O.bit_count()-J.bit_count()
            diff.append(dict(a=entries[j]['id'],b=x['id'],interval=[str(low*unit),str(high*unit)],meaning='AREA_B_MINUS_AREA_A',nested=same))
    return dict(grid_side=n,rows=rows,differences=diff)

def report_hash(r):return sha(b'CG-A17C-REPORT-V1\0'+canonical({k:v for k,v in r.items() if k!='report_sha256'}))
def make_report(p,records):
    entries=[dict(id=v['id'],claim=v['claim'],response=v['response']) for v in records if v['response'] is not None]
    r=dict(schema=REPORT,analysis_code_sha256=sha(Path(__file__).read_bytes()),plan=p,plan_sha256=digest(p),records=records,comparison=compare(entries),scope='HISTORICAL_DERIVED_NOT_FRESH_REPLAY_OR_AUTHENTICATION',release='HOLD');r['report_sha256']=report_hash(r);return r

def validate_report(r):
    keys(r,'schema plan plan_sha256 records comparison scope release report_sha256 analysis_code_sha256');need(r['schema']==REPORT and r['release']=='HOLD' and r['scope']=='HISTORICAL_DERIVED_NOT_FRESH_REPLAY_OR_AUTHENTICATION','REPORT_SCOPE');need(r['analysis_code_sha256']==sha(Path(__file__).read_bytes()),'ANALYSIS_CODE_BINDING');p=r['plan'];t=validate_plan(p);need(r['plan_sha256']==digest(p) and r['report_sha256']==report_hash(r),'REPORT_DIGEST');rs=r['records'];need(type(rs) is list and len(rs)<=len(p['cases']),'RECORD_COUNT')
    for i,v in enumerate(rs):
        keys(v,'id claim response response_epoch register_pin reserved epochs outcome');c=p['cases'][i];need(v['id']==c['id'] and v['claim']==c['claim'],'RECORD_CLAIM');integer(v['epochs'],0,p['epochs']);need(v['outcome'] in ('COMPLETE','STOPPED','FAILED'),'OUTCOME');need(v['outcome']!='COMPLETE' or (v['epochs']==p['epochs'] and v['response'] is not None),'COMPLETE_RECORD');integer(v['response_epoch'],0,v['epochs']);need((v['response'] is None)==(v['response_epoch']==0),'RESPONSE_EPOCH');need(v['outcome']!='COMPLETE' or v['response_epoch']==v['epochs'],'COMPLETE_RESPONSE_EPOCH')
        if v['register_pin'] is not None:B.D.S.B.pin(v['register_pin'])
        need(v['outcome']!='COMPLETE' or (v['register_pin'] is not None and v['reserved']==t),'COMPLETE_LEDGER');need(v['outcome']=='COMPLETE' or i==len(rs)-1,'TERMINAL_RECORD')
        need(v['reserved'] is None or (type(v['reserved']) is dict and set(v['reserved'])==set(t) and all(type(v['reserved'][k]) is int and 0<=v['reserved'][k]<=t[k] for k in t)),'RESERVED')
    need(r['comparison']==make_report(p,rs)['comparison'],'COMPARISON_BINDING');return r

def run(p,folder,stop=None):
    t=validate_plan(p);stop=stop or threading.Event();folder=Path(folder).absolute();need(folder==folder.resolve(),'CANONICAL_PATH_REQUIRED');folder.mkdir(mode=0o700);B.publish_new(folder/'plan.json',canonical(p));records=[]
    for c in p['cases']:
        if stop.is_set():break
        s=None;r=None;count=0;response_epoch=0;outcome='FAILED';reserved=None
        try:
            s=B.Session.create(folder/c['id'],c['claim'],total=t)
            for i in range(p['epochs']):
                if stop.is_set():outcome='STOPPED';break
                v=s.compute_and_query(p['work'],stop);out=v['outcome'];reserved=v['status']['authority']['reserved']
                if out=='STOPPED_BEFORE_COMPUTE':outcome='STOPPED';break
                if out in ('COMMITTED','STOPPED_AFTER_COMMIT','COMMITTED_QUERY_NOT_AVAILABLE'):count+=1
                # Keep last successfully queried response; explicitly historical if later epoch stopped.
                if v['response'] is not None:r=v['response'];response_epoch=count
                B.publish_new(folder/c['id']/f'epoch-{i+1:02}.json',canonical(dict(outcome=out,register_pin=s.pin,reserved=reserved,response=v['response'])))
                if out!='COMMITTED':outcome='STOPPED' if out.startswith('STOPPED') else 'FAILED';break
            else:outcome='COMPLETE'
        except Exception as e:
            B.publish_new(folder/f'{c["id"]}-hold.txt',f'{type(e).__name__}: {str(e)[:200]}\nCheck independently retained register pin; no automatic retry.\n'.encode());outcome='FAILED';reserved=None
        rec=dict(id=c['id'],claim=c['claim'],response=r,response_epoch=response_epoch,register_pin=s.pin if s and not s.blocked else None,reserved=reserved,epochs=count,outcome=outcome);records.append(rec);B.publish_new(folder/f'{c["id"]}-record.json',canonical(rec))
        if outcome!='COMPLETE':break
    result=make_report(p,records);validate_report(result);B.publish_new(folder/'report.json',canonical(result));return result

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('plan',type=Path);ap.add_argument('folder',type=Path);a=ap.parse_args();p=load(B.D.S.B.regular_read(a.plan,65536));r=run(p,a.folder);print(r['report_sha256']);sys.exit(0 if len(r['records'])==len(p['cases']) and all(v['outcome']=='COMPLETE' for v in r['records']) else 2)
