"""Compare identical fixed grids; record raw paired observations and verified proofs."""
from cg_contract import *
from families import suite
from grid_generate import generate
from grid_verify import verify
from poly_generate import householder_hint,candidates
from poly_cert import _prepared
import cg_generate,cg_verify,time,sys,argparse,platform,os
HARD=('householder-6','householder-8','companion-4','companion-6','companion-8')
def clear():
    candidates.cache_clear();_prepared.cache_clear();cg_generate.base_gram.cache_clear();cg_verify._real_gram.cache_clear()
def main():
    p=argparse.ArgumentParser();p.add_argument('--k',type=int,default=2);p.add_argument('--repeat',type=int,default=3);p.add_argument('--all',action='store_true');p.add_argument('--id');p.add_argument('--save',type=Path);a=p.parse_args();need(0<=a.k<=3 and 1<=a.repeat<=31,'BENCH_LIMIT');
    if a.save:a.save.mkdir(exist_ok=True)
    for f in suite():
        if a.id and f['id']!=a.id:continue
        if not a.id and not a.all and f['id'] not in HARD:continue
        o=dict(f['claim'],depth=2*a.k,budget=4**a.k);basis=householder_hint(len(o['matrix'])) if f['id'].startswith('householder') else None
        for rep in range(a.repeat):
            pair={}
            for m in (('baseline','poly') if rep%2==0 else ('poly','baseline')):
                clear();start=time.perf_counter();c=generate(o,a.k,m,basis if m=='poly' else None);gen=time.perf_counter();r=verify(o,c);end=time.perf_counter();pair[m]={'generate_ms':(gen-start)*1000,'verify_ms':(end-gen)*1000,'summary':r['summary'],'proof_sha256':r['proof_sha256'],'bytes':len(canonical(c)),'poly_cells':sum(x['method']=='POLY_VECTOR' for x in c['cells'])};
                if a.save and rep==0:(a.save/(f['id']+'-'+m+'.json')).write_bytes(canonical({'claim':o,'certificate':c,'receipt':r}))
            need(F(pair['poly']['summary']['unknown_fraction'])<=F(pair['baseline']['summary']['unknown_fraction']),'QUALITY_REGRESSION');print(json.dumps({'id':f['id'],'k':a.k,'rep':rep,'claim_sha256':sha(canonical(o)),**pair}),flush=True)
if __name__=='__main__':main()
