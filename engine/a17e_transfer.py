"""Exact spectral-norm threshold and conditional area transfer for A17d.
Trusted, bounded local scientific inputs; structural analysis is not proof authentication.
Only inspect_workspace binds inputs to authenticated stored receipts (not fresh replay).
"""
from fractions import Fraction as F
from pathlib import Path
import a17c_sweep as S
import a17d_workspace as W
from cg_contract import parse, need, canonical, sha, area

ZERO=(F(0),F(0))
def add(x,y): return (x[0]+y[0],x[1]+y[1])
def sub(x,y): return (x[0]-y[0],x[1]-y[1])
def conj(x): return (x[0],-x[1])
def mul(x,y): return (x[0]*y[0]-x[1]*y[1],x[0]*y[1]+x[1]*y[0])
def scale(x,s): return (x[0]*s,x[1]*s)
def abs2(x): return x[0]*x[0]+x[1]*x[1]
def delta(a,b):
    need(type(a) is tuple and type(b) is tuple and len(a)==len(b) and 1<=len(a)<=8,'DIMENSION_MISMATCH')
    n=len(a);need(all(type(r) is tuple and len(r)==n and all(type(v) is tuple and len(v)==2 and all(type(x) is F for x in v) for v in r) for m in (a,b) for r in m),'EXACT_MATRIX_SHAPE')
    return tuple(tuple(sub(x,y) for x,y in zip(r,s)) for r,s in zip(a,b))
def gram(d):
    n=len(d);g=[[ZERO]*n for _ in range(n)]
    for i in range(n):
        for j in range(i,n):
            v=ZERO
            for row in d:v=add(v,mul(conj(row[i]),row[j]))
            g[i][j]=v;g[j][i]=conj(v)
    return g

def psd(h):
    """Exact Hermitian Schur elimination, including singular PSD pivots."""
    h=[list(row) for row in h];n=len(h)
    need(1<=n<=8 and all(len(row)==n and all(type(v) is tuple and len(v)==2 and all(type(x) is F for x in v) for v in row) for row in h),'EXACT_HERMITIAN_SHAPE')
    need(all(h[i][j]==conj(h[j][i]) for i in range(n) for j in range(n)),'HERMITIAN_REQUIRED')
    for i in range(n):
        p,im=h[i][i];need(im==0,'HERMITIAN_DIAGONAL')
        if p<0:return False
        if p==0:
            if any(h[i][j]!=ZERO for j in range(i+1,n)):return False
            continue
        for j in range(i+1,n):
            for k in range(j,n):
                v=sub(h[j][k],scale(mul(conj(h[i][j]),h[i][k]),1/p))
                h[j][k]=v;h[k][j]=conj(v)
    return True

def norm_leq(a,b,t):
    """Returns (decision, method). Exact <= including boundary. Never floats."""
    need(type(t) is F,'RATIONAL_THRESHOLD');d=delta(a,b)
    if t<0:return False,'NEGATIVE_THRESHOLD'
    t2=t*t
    cols=[sum(abs2(row[j]) for row in d) for j in range(len(d))]
    if sum(cols)<=t2:return True,'FROBENIUS_UPPER'
    if max(cols)>t2 or max(sum(abs2(v) for v in row) for row in d)>t2:return False,'ROW_COLUMN_LOWER'
    g=gram(d);n=len(d)
    if max(g[i][i][0]+sum(abs(g[i][j][0])+abs(g[i][j][1]) for j in range(n) if j!=i) for i in range(n))<=t2:return True,'GRAM_GERSHGORIN_UPPER'
    h=[[sub((t2,F(0)) if i==j else ZERO,g[i][j]) for j in range(n)] for i in range(n)]
    return psd(h),'EXACT_HERMITIAN_PSD'

def relation(qs):
    """edge i->j proves Lambda_i subset Lambda_j, not just area ordering."""
    edges=[];rel=[]
    for i,a in enumerate(qs):
        row=[]
        for j,b in enumerate(qs):
            gap=b.eps-a.eps
            if a.n!=b.n:ok,method=False,'DIMENSION_MISMATCH'
            elif gap<0:ok,method=False,'NEGATIVE_THRESHOLD'
            else:ok,method=norm_leq(a.a,b.a,gap)
            row.append(ok)
            if i!=j:edges.append(dict(source=i,target=j,epsilon_gap=str(gap),proved=ok,method=method))
        rel.append(row)
    # Exact threshold is transitive by the triangle inequality; any failure is an internal error.
    need(all(rel[i][k] for i in range(len(qs)) for j in range(len(qs)) for k in range(len(qs)) if rel[i][j] and rel[j][k]),'RELATION_TRANSITIVITY')
    return rel,edges

def prepare(entries):
    need(type(entries) is list and 1<=len(entries)<=S.MAX_CASES,'CASE_COUNT')
    qs=[parse(x['claim']) for x in entries];need(all(q.domain==qs[0].domain for q in qs),'COMMON_DOMAIN_REQUIRED')
    ids=[x['id'] for x in entries];need(all(type(x) is str and 1<=len(x)<=80 for x in ids) and len(set(ids))==len(ids),'CASE_ID')
    n=2**max(q.depth for q in qs);gs=[]
    for x,q in zip(entries,qs):
        S.B.validate_partition(x['claim'],x['response']);gs.append(S.grid(q,x['response'],n))
    return qs,ids,n,gs

def evaluate(entries):
    qs,ids,n,gs=prepare(entries);rel,edges=relation(qs);N=n*n;unit=area(qs[0].domain)/N;full=int.from_bytes(b'\x01'*N,'little')
    raw=[tuple(int.from_bytes(bytes(v==t for v in g),'little') for t in (1,2)) for g in gs];derived=[];rows=[];diff=[]
    for i in range(len(ids)):
        I=O=0
        for j,(a,b) in enumerate(raw):
            if rel[j][i]:I|=a
            if rel[i][j]:O|=b
        need(not I&O,'PERTURBATION_CONTRADICTION');derived.append((I,O));lo=raw[i][0].bit_count()*unit;hi=(N-raw[i][1].bit_count())*unit;L=I.bit_count()*unit;U=(N-O.bit_count())*unit
        rows.append(dict(id=ids[i],raw=[str(lo),str(hi)],derived=[str(L),str(U)],unknown=str(U-L),gain=str((hi-lo)-(U-L))))
    for i,(I,O) in enumerate(derived):
        for j,(J,P) in enumerate(derived[:i]):
            if rel[j][i] and rel[i][j]:lo=hi=0
            elif rel[j][i]:lo=(I&P).bit_count();hi=(full&~(O|J)).bit_count()
            elif rel[i][j]:lo=-(full&~(P|I)).bit_count();hi=-(J&O).bit_count()
            else:lo=I.bit_count()+P.bit_count()-N;hi=N-O.bit_count()-J.bit_count()
            diff.append(dict(a=ids[j],b=ids[i],interval=[str(lo*unit),str(hi*unit)],a_subset_b=rel[j][i],b_subset_a=rel[i][j]))
    return dict(grid_side=n,rows=rows,differences=diff,relations=edges)

def analyze_structural(entries):
    """Conditional on source truth. No claim of authentication."""
    return dict(scope='CONDITIONAL_ON_VALID_SOURCE_PARTITIONS',result=evaluate(entries))

def inspect_workspace(root,key,pin):
    root=W.path(root)
    with W.D.A9.lock(root/'workspace.json'):
        s,h=W.read(root,key,pin);entries=[];sources=[]
        for i,e in enumerate(s['events']):
            if e['status']=='COMPLETE':
                r=W.verify_case(root,s,i,e['report_sha256'],e['register_pin']);v=r['records'][0];entries.append(v);sources.append(dict(id=e['id'],claim_sha256=sha(canonical(v['claim'])),report_sha256=e['report_sha256'],register_pin=e['register_pin'],certificate_digest=v['response']['certificate_digest']))
        need(entries,'NO_COMPLETE_CASES');result=evaluate(entries)
        out=dict(schema='cg-a17e-derived-v1',workspace_head=h,plan_sha256=s['plan_sha256'],sources=sources,result=result,scope='AUTHENTICATED_STORED_RECEIPTS_DERIVED_NOT_FRESH_REPLAY',release='HOLD',code_sha256=sha(Path(__file__).read_bytes()))
        out['advisory_next_plan']=rank_candidates(entries,s['plan']['cases'][len(s['events']):],S.budget(s['plan']['epochs'],s['plan']['work'])['probes']);out['digest']=sha(b'CG-A17E-DERIVED-V1\0'+canonical(out));return out

def reconcile_completed(root,key,reserved_pin,report_pin,register_pin):
    """Recover a completed staged case, only with independently retained pins.
    Does not retry work, refund reservations or infer freshness from an unpinned file.
    """
    root=W.path(root);W.D.S.B.pin(report_pin);W.D.S.B.pin(register_pin)
    with W.D.A9.lock(root/'workspace.json'):
        s,h=W.read(root,key,reserved_pin);need(s['events'] and s['events'][-1]['status']=='RESERVED','NOT_RESERVED');i=len(s['events'])-1
        W.verify_case(root,s,i,report_pin,register_pin)
        s['events'][i].update(status='COMPLETE',report_sha256=report_pin,register_pin=register_pin)
        return W.write(root,key,s,h)

def rank_candidates(entries,cases,probe_cost):
    """Advisory ranking for a *new* plan. Width/probe is an opportunity upper bound,
    not predicted gain; cannot reorder or debit an existing authenticated plan.
    """
    need(type(probe_cost) is int and probe_cost>0,'PROBE_COST');need(type(cases) is list and len(cases)<=S.MAX_CASES,'CASE_COUNT')
    if entries:qs,_,n,gs=prepare(entries)
    else:qs=[];gs=[];n=1
    ids=[c['id'] for c in cases];need(all(type(x) is str for x in ids) and len(ids)==len(set(ids)),'CASE_ID')
    rows=[];targets=[parse(c['claim']) for c in cases];all_qs=qs+targets;need(not all_qs or all(q.domain==all_qs[0].domain for q in all_qs),'COMMON_DOMAIN_REQUIRED')
    for c,q in zip(cases,targets):
        I=O=0;N=n*n;u=area(q.domain)/N
        for a,g in zip(qs,gs):
            if a.n!=q.n:continue
            if norm_leq(a.a,q.a,q.eps-a.eps)[0]:I|=int.from_bytes(bytes(v==1 for v in g),'little')
            if norm_leq(q.a,a.a,a.eps-q.eps)[0]:O|=int.from_bytes(bytes(v==2 for v in g),'little')
        need(not I&O,'PERTURBATION_CONTRADICTION');L=I.bit_count()*u;U=(N-O.bit_count())*u
        rows.append(dict(id=c['id'],interval=[str(L),str(U)],maximum_possible_width_reduction=str(U-L),probe_cost=probe_cost,opportunity_per_probe=str((U-L)/probe_cost)))
    return sorted(rows,key=lambda v:(-F(v['opportunity_per_probe']),v['id']))
