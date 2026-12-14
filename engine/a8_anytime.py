"""Deterministic probe-budgeted search; no optimality claim."""
from cg_contract import *
import cg_generate as G, poly_generate as PG, poly_cert as P, coupled_bernstein as B
import a7_verify as V7, a8_basis
import sys
SCHEMA='cg-a8-anytime-v1';POLICY='MAX_AREA_UNKNOWN_BEST_IMMEDIATE_SPLIT_V1'
def digest(c):return sha(b'CG-A8-ANYTIME\0'+canonical({k:v for k,v in c.items() if k!='digest'}))
def generate(o,work=33,basis=None):
    q=parse(o);integer(work,1,769);basis=a8_basis.propose(q) if basis is None else basis;bank=list(reversed(PG.candidates(q,canonical(basis) if basis is not None else None)));V7.bank_validate(q,bank);cache={}
    def classify(b):
        if b not in cache:
            need(len(cache)<work,'WORK_BUDGET');leaf=G.classify(q,b)
            if leaf['tag']=='UNKNOWN':
                for i,p in enumerate(bank):
                    if P.prove(q,b,p):leaf={'tag':'INSIDE','method':'POLY_VECTOR','proof':i};break
                    if B.prove(q,b,p):leaf={'tag':'INSIDE','method':'COUPLED_BERNSTEIN','proof':i};break
            cache[b]=leaf
        return cache[b]
    active={'':(q.domain,q.depth,classify(q.domain))};trace=[]
    def checkpoint():
        l=sum(area(b) for b,d,p in active.values() if p['tag']=='INSIDE');u=sum(area(b) for b,d,p in active.values() if p['tag']=='UNKNOWN');trace.append({'leaves':len(active),'probes':len(cache),'lower':str(l),'upper':str(l+u)})
    checkpoint()
    while len(active)<q.budget:
        opts=[(k,b,d) for k,(b,d,p) in active.items() if d and p['tag']=='UNKNOWN']
        if not opts:break
        k,b,d=min(opts,key=lambda x:(-area(x[1]),len(x[0]),x[0]));boxes=[split(b,a) for a in (0,1)]
        if len(cache)+len({x for pair in boxes for x in pair if x not in cache})>work:break
        pairs=[[(x,classify(x)) for x in pair] for pair in boxes];ax=min((0,1),key=lambda a:(sum(area(x) for x,p in pairs[a] if p['tag']=='UNKNOWN'),-(b[2*a+1]-b[2*a]),a));del active[k]
        for i,(x,p) in enumerate(pairs[ax]):active[k+str(2*ax+i)]=(x,d-1,p)
        checkpoint()
    c={'schema':SCHEMA,'policy':POLICY,'claim_sha256':sha(canonical(o)),'work_limit':work,'probes':len(cache),'bank':bank,'leaves':[{'path':k,'proof':p} for k,(b,d,p) in sorted(active.items())],'interval':[trace[-1]['lower'],trace[-1]['upper']],'trace':trace,'release':'HOLD'};c['digest']=digest(c);need(len(canonical(c))<=MAX_CERT,'CERT_SIZE');return c
if __name__=='__main__':
    try:
        need(3<=len(sys.argv)<=4,'USAGE claim work [basis]');print(canonical(generate(load(read(sys.argv[1],MAX_INPUT)),int(sys.argv[2]),load(read(sys.argv[3],MAX_INPUT)) if len(sys.argv)==4 else None)).decode())
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(str(e),file=sys.stderr);sys.exit(2)
