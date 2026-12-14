"""A7 adaptive proof checker. Replays fixed classifier over the declared bank.
No import of candidate generation. DP replay without child dominance pruning.
"""
from cg_contract import *
import cg_verify as V, poly_cert as P, coupled_bernstein as B, a4
import sys,platform
SCHEMA='cg-a7-adaptive-v1';POLICY='A5_THEN_A6_BANK_THEN_COUPLED_BERNSTEIN_V1';LIMIT=32
ROOT=Path(__file__).resolve().parent

def bank_validate(q,bank):
    need(type(bank) is list and len(bank)<=LIMIT,'BANK_SIZE');raws=[canonical(p) for p in bank];need(len(set(raws))==len(raws),'BANK_DUPLICATE')
    for raw in raws:P._prepared(q,raw)

def extension(q,b,bank,mode):
    for i,p in enumerate(bank):
        if P.prove(q,b,p):return {'tag':'INSIDE','method':'POLY_VECTOR','proof':i}
    if mode=='coupled':
        for i,p in enumerate(bank):
            if B.prove(q,b,p):return {'tag':'INSIDE','method':'COUPLED_BERNSTEIN','proof':i}
    return {'tag':'UNKNOWN','method':'NONE'}

def identity(c):return sha(b'CG-A7-CERT-V1\0'+canonical({k:v for k,v in c.items() if k!='digest'}))
def verify(o,c):
    q=parse(o);keys(c,'schema policy mode claim_sha256 bank search_map front quality_index efficiency_index release digest');need(c['schema']==SCHEMA and c['policy']==POLICY and c['release']=='HOLD' and c['mode'] in ('a6','coupled'),'CERT_PROFILE');need(c['claim_sha256']==sha(canonical(o)),'CLAIM_BINDING');need(len(canonical(c))<=MAX_CERT,'CERT_SIZE');need(c['digest']==identity(c),'DIGEST')
    bank=c['bank'];bank_validate(q,bank);m=c['search_map'];need(type(m) is list and 1<=len(m)<=769,'MAP_SIZE');records={}
    for row in m:
        keys(row,'box remaining_depth leaf');b=row['box'];need(type(b) is list and len(b)==4,'BOX');b=tuple(rat(x,256) for x in b);d=integer(row['remaining_depth'],0,q.depth);need((b,d) not in records,'DUPLICATE_STATE');records[b,d]=row['leaf']
    tags={}
    def visit(b,d):
        if (b,d) in tags:return
        need((b,d) in records,'MISSING_STATE');leaf=records[b,d];need(type(leaf) is dict,'LEAF_TYPE');base=V.policy_tag(q,b)
        if base!='UNKNOWN':need(V.check_leaf(q,b,leaf)==base,'BASE_POLICY')
        else:need(canonical(leaf)==canonical(extension(q,b,bank,c['mode'])),'BANK_POLICY')
        tag=leaf['tag'];tags[b,d]=tag
        if d and q.budget>1 and tag=='UNKNOWN':
            for ax in (0,1):
                for child in split(b,ax):visit(child,d-1)
    visit(q.domain,q.depth);need(set(tags)==set(records),'EXTRA_STATE');front=a4.replay(q,tags);need(canonical(c['front'])==canonical(front),'FRONT_MISMATCH');qi=len(front)-1;ei=next((i for i,x in enumerate(front) if F(x['unknown'])<=q.target),None);need(type(c['quality_index']) is int and c['quality_index']==qi,'QUALITY_INDEX');need(canonical(c['efficiency_index'])==canonical(ei),'EFFICIENCY_INDEX')
    return {'schema':'cg-a7-receipt-v1','math':'PASS_SCOPED','optimization':'OPTIMAL_FOR_DECLARED_BANK_AND_FIXED_POLICY','bank_completeness':'NOT_ASSERTED','claim_sha256':c['claim_sha256'],'proof_sha256':sha(canonical(c)),'semantic_sha256':sha(b'CG-A7-SEMANTIC\0'+canonical({'claim':o,'policy':POLICY,'mode':c['mode'],'front':front})),'bank_sha256':sha(canonical(bank)),'front':front,'states':len(tags),'quality_index':qi,'efficiency_index':ei,'release':'HOLD','formal':'NOT_RUN','code_sha256':{p:sha((ROOT/p).read_bytes()) for p in ('a7_verify.py','coupled_bernstein.py','poly_cert.py','cg_verify.py','cg_contract.py','a4.py')},'python':platform.python_version()}
def main():
    try:
        need(len(sys.argv)==3,'USAGE claim cert');o=load(read(sys.argv[1],MAX_INPUT));c=load(read(sys.argv[2],MAX_CERT),MAX_CERT);print(canonical(verify(o,c)).decode());return 0
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
