"""Resume from a checked partition, reusing certified leaves; epoch probe budget."""
from cg_contract import *
import cg_generate as G, poly_generate as PG, poly_cert as P, coupled_bernstein as B, a8_basis
from a9_partition import SCHEMA,identity,box_for,verify

def generate(o,work=17,previous=None):
    q=parse(o);integer(work,1,769);cache={}
    if previous is None:
        basis=a8_basis.propose(q);bank=list(reversed(PG.candidates(q,canonical(basis) if basis is not None else None)));active={'':{'tag':'UNKNOWN','method':'NONE'}}
    else:
        verify(o,previous);bank=previous['bank'];active={x['path']:x['proof'] for x in previous['leaves']}
    probes=0
    def classify(b):
        nonlocal probes
        if b not in cache:
            need(probes<work,'WORK_BUDGET');probes+=1;p=G.classify(q,b)
            if p['tag']=='UNKNOWN':
                for i,v in enumerate(bank):
                    if P.prove(q,b,v):p={'tag':'INSIDE','method':'POLY_VECTOR','proof':i};break
                    if B.prove(q,b,v):p={'tag':'INSIDE','method':'COUPLED_BERNSTEIN','proof':i};break
            cache[b]=p
        return cache[b]
    if previous is None:active['']=classify(q.domain)
    while len(active)<q.budget:
        opts=[(k,box_for(q,k)) for k,p in active.items() if len(k)<q.depth and p['tag']=='UNKNOWN']
        if not opts:break
        k,b=min(opts,key=lambda x:(-area(x[1]),len(x[0]),x[0]));boxes=[split(b,a) for a in (0,1)]
        if probes+len({x for pair in boxes for x in pair if x not in cache})>work:break
        pairs=[[(x,classify(x)) for x in pair] for pair in boxes];ax=min((0,1),key=lambda a:(sum(area(x) for x,p in pairs[a] if p['tag']=='UNKNOWN'),-(b[2*a+1]-b[2*a]),a));del active[k]
        for i,(x,p) in enumerate(pairs[ax]):active[k+str(2*ax+i)]=p
    lo=sum(area(box_for(q,k)) for k,p in active.items() if p['tag']=='INSIDE');u=sum(area(box_for(q,k)) for k,p in active.items() if p['tag']=='UNKNOWN')
    c={'schema':SCHEMA,'claim_sha256':sha(canonical(o)),'bank':bank,'leaves':[{'path':k,'proof':p} for k,p in sorted(active.items())],'interval':[str(lo),str(lo+u)],'parent':previous['digest'] if previous else None,'release':'HOLD'};c['digest']=identity(c)
    need(len(canonical(c))<=MAX_CERT,'CERT_SIZE')
    return c,{'epoch_probes_reported':probes,'epoch_work_limit':work,'attestation':'GENERATOR_REPORT_ONLY'}
