"""A7 generator: adaptively search the A6 polynomial bank with optional coupled bounds."""
from cg_contract import *
import cg_generate as G,poly_generate as PG,poly_cert as P,coupled_bernstein as B,a4
from a7_verify import SCHEMA,POLICY,identity,bank_validate
import sys

def generate(o,basis=None,mode='coupled'):
    need(mode in ('a6','coupled'),'MODE');q=parse(o);bank=list(reversed(PG.candidates(q,canonical(basis) if basis is not None else None)));bank_validate(q,bank);records={}
    def visit(b,d):
        if (b,d) in records:return
        leaf=G.classify(q,b)
        if leaf['tag']=='UNKNOWN':
            for method,fn in [('POLY_VECTOR',P.prove)]+([('COUPLED_BERNSTEIN',B.prove)] if mode=='coupled' else []):
                for i,p in enumerate(bank):
                    if fn(q,b,p):leaf={'tag':'INSIDE','method':method,'proof':i};break
                if leaf['tag']=='INSIDE':break
        records[b,d]=leaf
        if d and q.budget>1 and leaf['tag']=='UNKNOWN':
            for ax in (0,1):
                for child in split(b,ax):visit(child,d-1)
    visit(q.domain,q.depth);front=a4.optimize(q,{k:v['tag'] for k,v in records.items()});c={'schema':SCHEMA,'policy':POLICY,'mode':mode,'claim_sha256':sha(canonical(o)),'bank':bank,'search_map':[{'box':[str(x) for x in b],'remaining_depth':d,'leaf':v} for (b,d),v in sorted(records.items())],'front':front,'quality_index':len(front)-1,'efficiency_index':next((i for i,x in enumerate(front) if F(x['unknown'])<=q.target),None),'release':'HOLD'};c['digest']=identity(c);need(len(canonical(c))<=MAX_CERT,'CERT_SIZE');return c

def main():
    try:
        need(3<=len(sys.argv)<=4,'USAGE claim mode [basis]');o=load(read(sys.argv[1],MAX_INPUT));basis=load(read(sys.argv[3],MAX_INPUT)) if len(sys.argv)==4 else None;print(canonical(generate(o,basis,sys.argv[2])).decode());return 0
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
