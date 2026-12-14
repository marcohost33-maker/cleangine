"""Candidate generator: fixed-grid cover; exact polynomial proofs + A5 fallback."""
from cg_contract import *
import cg_generate as G,poly_cert as P,poly_generate as PG
from grid_verify import grid,summary,SCHEMA
import sys

def generate(o,k,mode='poly',basis=None):
    need(mode in ('poly','baseline'),'MODE');q=parse(o);boxes=grid(q,k);proofs=[];seen={};cells=[]
    cs=PG.candidates(q,canonical(basis) if basis is not None else None) if mode=='poly' else ()
    # A6 preserves A5's recognized regions; polynomial is a fallback for UNKNOWN.
    for b in boxes:
        leaf=G.classify(q,b)
        if leaf['tag']=='UNKNOWN':
            for p in reversed(cs):
                if P.prove(q,b,p):
                    h=sha(canonical(p));i=seen.get(h)
                    if i is None:i=len(proofs);seen[h]=i;proofs.append(p)
                    leaf={'tag':'INSIDE','method':'POLY_VECTOR','proof':i};break
        cells.append(leaf)
    s=summary([x['tag'] for x in cells]);c={'schema':SCHEMA,'claim_sha256':sha(canonical(o)),'k':k,'proofs':proofs,'cells':cells,'summary':s,'release':'HOLD'};need(len(canonical(c))<=MAX_CERT,'CERT_SIZE');return c

def main():
    try:
        need(len(sys.argv) in (3,4),'USAGE claim k [basis.json]');o=load(read(sys.argv[1],MAX_INPUT));k=int(sys.argv[2]);basis=load(read(sys.argv[3],MAX_INPUT)) if len(sys.argv)==4 else None;print(canonical(generate(o,k,basis=basis)).decode());return 0
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
