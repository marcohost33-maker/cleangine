"""Versioned certificate for a sound partition, not a proof of search optimality."""
from cg_contract import *
import cg_verify as V, poly_cert as P, a8_reference as R
SCHEMA='cg-a9-partition-v1'
VERIFIER_FILES=('a9_partition.py','cg_contract.py','cg_verify.py','poly_cert.py','a8_reference.py')
def verifier_identity():
    import platform
    root=Path(__file__).resolve().parent
    return {'python':platform.python_version(),'code_sha256':{x:sha((root/x).read_bytes()) for x in VERIFIER_FILES}}

def identity(c):
    return sha(b'CG-A9-PARTITION\0'+canonical({k:v for k,v in c.items() if k!='digest'}))

def box_for(q,k):
    need(type(k) is str and len(k)<=q.depth and all(x in '0123' for x in k),'PATH')
    b=q.domain
    for x in k:
        a,i=divmod(int(x),2);b=split(b,a)[i]
    return b

def verify(o,c,previous=None):
    q=parse(o);keys(c,'schema claim_sha256 bank leaves interval parent digest release')
    need(c['schema']==SCHEMA and c['release']=='HOLD','PROFILE')
    need(c['claim_sha256']==sha(canonical(o)),'CLAIM_BINDING')
    need(len(canonical(c))<=MAX_CERT,'CERT_SIZE');need(c['digest']==identity(c),'DIGEST')
    need(c['parent'] is None or (type(c['parent']) is str and re.fullmatch('[0-9a-f]{64}',c['parent']) is not None),'PARENT_FORMAT')
    bank=c['bank'];need(type(bank) is list and len(bank)<=32,'BANK_SIZE');raw=[canonical(p) for p in bank];need(len(set(raw))==len(raw),'BANK_DUPLICATE')
    for p in raw:P._prepared(q,p)
    rows=c['leaves'];need(type(rows) is list and 1<=len(rows)<=q.budget,'LEAF_COUNT');paths={}
    for row in rows:
        keys(row,'path proof');k=row['path'];box_for(q,k);need(k not in paths,'DUPLICATE_PATH');paths[k]=row['proof']
    need(list(paths)==sorted(paths),'PATH_ORDER')
    used=set();lo=un=F(0);tags=[]
    def visit(k,b,d):
        nonlocal lo,un
        if k in paths:
            used.add(k);p=paths[k];need(type(p) is dict,'LEAF_TYPE');m=p.get('method')
            if m in ('POLY_VECTOR','COUPLED_BERNSTEIN'):
                keys(p,'tag method proof');need(p['tag']=='INSIDE','METHOD_TAG');w=bank[integer(p['proof'],0,len(bank)-1)]
                need((P.prove if m=='POLY_VECTOR' else R.prove)(q,b,w),'FALSE_POLYNOMIAL_PROOF');t='INSIDE'
            else:t=V.check_leaf(q,b,p)
            a=area(b);lo+=a if t=='INSIDE' else 0;un+=a if t=='UNKNOWN' else 0;tags.append([k,t]);return
        need(d>0,'MISSING_LEAF');axes={int(x[len(k)])//2 for x in paths if x.startswith(k) and len(x)>len(k)}
        need(len(axes)==1,'PARTITION_AXIS');a=axes.pop()
        for i,child in enumerate(split(b,a)):visit(k+str(2*a+i),child,d-1)
    visit('',q.domain,q.depth);need(used==set(paths),'EXTRA_LEAF');interval=[str(lo),str(lo+un)];need(c['interval']==interval,'INTERVAL')
    transition='NOT_REQUESTED'
    if previous is not None:
        old=verify(o,previous);need(c['parent']==previous['digest'],'PARENT_BINDING');need(canonical(bank)==canonical(previous['bank']),'BANK_CHANGED')
        oldpaths={r['path']:r['proof'] for r in previous['leaves']}
        for k,p in oldpaths.items():
            if p['tag']!='UNKNOWN':need(k in paths and canonical(paths[k])==canonical(p),'CERTIFIED_LEAF_CHANGED')
        need(all(any(k.startswith(x) for x in oldpaths) for k in paths),'NOT_REFINEMENT')
        need(F(old['interval'][0])<=lo<=lo+un<=F(old['interval'][1]),'NOT_MONOTONE');transition='VERIFIED_REFINEMENT'
    return {'schema':'cg-a9-receipt-v1','math':'PASS_SCOPED','scope':'PARTITION_SOUNDNESS_ONLY','optimization':'NOT_PROVEN_OPTIMAL','transition':transition,'claim_sha256':c['claim_sha256'],'certificate_sha256':sha(canonical(c)),'digest':c['digest'],'semantic_sha256':sha(b'CG-A9-SEMANTIC\0'+canonical({'claim':o,'tags':tags})),'interval':interval,'unknown_fraction':str(un/area(q.domain)),'leaves':len(paths),'target_status':'MET' if un/area(q.domain)<=q.target else 'NOT_MET_FOR_PARTITION','release':'HOLD','formal':'NOT_RUN','verifier':verifier_identity()}
