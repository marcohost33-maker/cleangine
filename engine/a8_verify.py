"""Separate partition proof verifier. Telemetry is not certified."""
from cg_contract import *
import cg_verify as V, poly_cert as P, a8_reference as R
import sys
SCHEMA='cg-a8-anytime-v1';POLICY='MAX_AREA_UNKNOWN_BEST_IMMEDIATE_SPLIT_V1'
def verify(o,c):
    q=parse(o);keys(c,'schema policy claim_sha256 work_limit probes bank leaves interval trace release digest');need(c['schema']==SCHEMA and c['policy']==POLICY and c['release']=='HOLD','PROFILE');need(c['claim_sha256']==sha(canonical(o)),'CLAIM_BINDING');need(len(canonical(c))<=MAX_CERT,'CERT_SIZE');need(c['digest']==sha(b'CG-A8-ANYTIME\0'+canonical({k:v for k,v in c.items() if k!='digest'})),'DIGEST');lim=integer(c['work_limit'],1,769);integer(c['probes'],1,lim)
    bank=c['bank'];need(type(bank) is list and len(bank)<=32,'BANK_SIZE');raw=[canonical(p) for p in bank];need(len(set(raw))==len(raw),'BANK_DUP')
    for p in raw:P._prepared(q,p)
    leaves=c['leaves'];need(type(leaves) is list and 1<=len(leaves)<=q.budget,'LEAF_COUNT');paths={}
    for row in leaves:
        keys(row,'path proof');k=row['path'];need(type(k) is str and len(k)<=q.depth and all(x in '0123' for x in k) and k not in paths,'PATH');paths[k]=row['proof']
    used=set();tags=[];lo=u=F(0);coupled=0
    def walk(k,b,d):
        nonlocal lo,u,coupled
        if k in paths:
            used.add(k);leaf=paths[k];need(type(leaf) is dict,'LEAF_TYPE');method=leaf.get('method')
            if method in ('POLY_VECTOR','COUPLED_BERNSTEIN'):
                keys(leaf,'tag method proof');need(leaf['tag']=='INSIDE','METHOD_TAG');p=bank[integer(leaf['proof'],0,len(bank)-1)];need((P.prove if method=='POLY_VECTOR' else R.prove)(q,b,p),'FALSE_POLYNOMIAL_PROOF');coupled+=int(method=='COUPLED_BERNSTEIN');tag='INSIDE'
            else:tag=V.check_leaf(q,b,leaf)
            a=area(b);lo+=a if tag=='INSIDE' else 0;u+=a if tag=='UNKNOWN' else 0;tags.append([k,tag]);return
        need(d>0,'MISSING_LEAF');axes=[a for a in (0,1) if any(x.startswith(k+str(2*a)) or x.startswith(k+str(2*a+1)) for x in paths)];need(len(axes)==1,'PARTITION_AXIS');a=axes[0]
        for i,child in enumerate(split(b,a)):walk(k+str(2*a+i),child,d-1)
    walk('',q.domain,q.depth);need(used==set(paths),'EXTRA_LEAF');interval=[str(lo),str(lo+u)];need(canonical(c['interval'])==canonical(interval),'INTERVAL');need(type(c['trace']) is list and len(c['trace'])==len(leaves),'TRACE_SHAPE')
    prev_l,prev_h,prev_p=F(0),area(q.domain),0
    for i,row in enumerate(c['trace'],1):
        keys(row,'leaves probes lower upper');need(integer(row['leaves'],1,q.budget)==i,'TRACE_LEAVES');p=integer(row['probes'],1,lim);l,h=rat(row['lower'],256),rat(row['upper'],256);need(prev_l<=l<=h<=prev_h and prev_p<p,'TRACE_MONOTONIC');prev_l,prev_h,prev_p=l,h,p
    need([str(prev_l),str(prev_h)]==interval and prev_p==c['probes'],'TRACE_FINAL')
    return {'schema':'cg-a8-receipt-v1','math':'PASS_SCOPED','scope':'PARTITION_SOUNDNESS_ONLY','optimization':'HEURISTIC_NOT_PROVEN_OPTIMAL','telemetry':'UNVERIFIED_GENERATOR_REPORT','claim_sha256':c['claim_sha256'],'proof_sha256':sha(canonical(c)),'semantic_sha256':sha(b'CG-A8-SEMANTIC\0'+canonical({'claim':o,'tags':tags})),'interval':interval,'unknown_fraction':str(u/area(q.domain)),'leaves':len(leaves),'independent_coupled_proofs':coupled,'release':'HOLD','formal':'NOT_RUN'}
if __name__=='__main__':
    try:
        need(len(sys.argv)==3,'USAGE claim cert');print(canonical(verify(load(read(sys.argv[1],MAX_INPUT)),load(read(sys.argv[2],MAX_CERT),MAX_CERT))).decode())
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(str(e),file=sys.stderr);sys.exit(2)
