"""A6 fixed-grid certificate verification. Soundness only, not policy optimality."""
from cg_contract import *
import poly_cert as P
import cg_verify as V
import sys,platform
ROOT=Path(__file__).resolve().parent
SCHEMA='cg-a6-grid-v1'
def grid(q,k):
    integer(k,0,3);need(2*k<=q.depth and 4**k<=q.budget,'GRID_BUDGET');n=2**k;x0,x1,y0,y1=q.domain;dx=(x1-x0)/n;dy=(y1-y0)/n
    return [(x0+i*dx,x0+(i+1)*dx,y0+j*dy,y0+(j+1)*dy) for i in range(n) for j in range(n)]
def summary(tags):
    n=len(tags);counts={t:tags.count(t) for t in ('INSIDE','OUTSIDE','UNKNOWN')};return {'counts':counts,'lower_fraction':str(F(counts['INSIDE'],n)),'upper_fraction':str(1-F(counts['OUTSIDE'],n)),'unknown_fraction':str(F(counts['UNKNOWN'],n))}
def verify(o,c):
    q=parse(o);keys(c,'schema claim_sha256 k proofs cells summary release');need(c['schema']==SCHEMA and c['release']=='HOLD','CERT_SCHEMA');need(c['claim_sha256']==sha(canonical(o)),'CLAIM_BINDING');boxes=grid(q,c['k']);cells=c['cells'];proofs=c['proofs'];need(type(cells) is list and len(cells)==len(boxes),'COVERAGE');need(type(proofs) is list and len(proofs)<=len(boxes),'PROOF_COUNT');dig=[sha(canonical(x)) for x in proofs];need(len(set(dig))==len(dig),'DUPLICATE_PROOF');used=set();tags=[]
    for b,leaf in zip(boxes,cells):
        need(type(leaf) is dict,'LEAF_TYPE')
        if leaf.get('method')=='POLY_VECTOR':
            keys(leaf,'method tag proof');need(leaf['tag']=='INSIDE','METHOD_TAG');j=integer(leaf['proof'],0,len(proofs)-1);need(P.prove(q,b,proofs[j]),'FALSE_POLY_VECTOR');used.add(j);tags.append('INSIDE')
        else:tags.append(V.check_leaf(q,b,leaf))
    need(used==set(range(len(proofs))),'UNUSED_PROOF');s=summary(tags);need(canonical(s)==canonical(c['summary']),'SUMMARY_MISMATCH');return {'schema':'cg-a6-receipt-v1','math':'PASS_SCOPED','scope':'FIXED_GRID_COVERAGE_SOUNDNESS_ONLY','claim_sha256':c['claim_sha256'],'proof_sha256':sha(canonical(c)),'semantic_sha256':sha(b'CG-A6-GRID-SEMANTIC\0'+canonical({'claim':o,'k':c['k'],'tags':tags})),'k':c['k'],'summary':s,'area_interval':[str(area(q.domain)*F(s['lower_fraction'])),str(area(q.domain)*F(s['upper_fraction']))],'release':'HOLD','formal':'NOT_RUN','code_sha256':{p:sha((ROOT/p).read_bytes()) for p in ('grid_verify.py','poly_cert.py','cg_verify.py','cg_contract.py')},'python':platform.python_version()}
def main():
    try:
        need(len(sys.argv)==3,'USAGE claim certificate');o=load(read(sys.argv[1],MAX_INPUT));c=load(read(sys.argv[2],MAX_CERT),MAX_CERT);print(canonical(verify(o,c)).decode());return 0
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError,OSError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
