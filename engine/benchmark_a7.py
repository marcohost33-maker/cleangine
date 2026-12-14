"""Paired equal depth/leaf budget: A6 uniform vs adaptive A6 bank vs A7."""
from cg_contract import *
from families import suite
from grid_generate import generate as gridgen
from grid_verify import verify as gridverify
from a7_generate import generate
from a7_verify import verify
from poly_generate import householder_hint,candidates
import coupled_bernstein as B,poly_cert as P,cg_generate as G,cg_verify as V
import time,argparse,os,platform
HARD={'householder-6','householder-8','companion-4','companion-6','companion-8'}
def clear():
    B.clear();P._prepared.cache_clear();candidates.cache_clear();G.base_gram.cache_clear();V._real_gram.cache_clear()
def main():
    p=argparse.ArgumentParser();p.add_argument('--all',action='store_true');p.add_argument('--id');p.add_argument('--family');p.add_argument('--k',type=int,default=2);p.add_argument('--repeat',type=int,default=1);p.add_argument('--save',type=Path);a=p.parse_args();integer(a.k,0,3);integer(a.repeat,1,31)
    if a.save:a.save.mkdir(exist_ok=True)
    for f in suite():
        if a.id and a.id!=f['id']:continue
        if a.family and f['id'].rsplit('-',1)[0]!=a.family:continue
        if not a.id and not a.family and not a.all and f['id'] not in HARD:continue
        o=dict(f['claim'],depth=2*a.k,budget=4**a.k);b=householder_hint(len(o['matrix'])) if f['id'].startswith('householder') else None
        for rep in range(a.repeat):
            row={'id':f['id'],'k':a.k,'rep':rep,'claim_sha256':sha(canonical(o)),'cpu_affinity':sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,'python':platform.python_version()}
            for mode in (('grid','a6','coupled') if rep%2==0 else ('coupled','a6','grid')):
                clear();t=time.perf_counter();c=gridgen(o,a.k,basis=b) if mode=='grid' else generate(o,b,mode);g=time.perf_counter();r=gridverify(o,c) if mode=='grid' else verify(o,c);v=time.perf_counter();u=F(r['summary']['unknown_fraction']) if mode=='grid' else F(r['front'][-1]['unknown']);row[mode]={'unknown':str(u),'leaves':4**a.k if mode=='grid' else r['front'][-1]['leaves'],'generate_ms':(g-t)*1000,'verify_ms':(v-g)*1000,'bytes':len(canonical(c)),'states':4**a.k if mode=='grid' else r['states'],'proof_sha256':sha(canonical(c)),'coupled_states':0 if mode=='grid' else sum(x['leaf']['method']=='COUPLED_BERNSTEIN' for x in c['search_map'])}
                if a.save and rep==0:(a.save/(f['id']+'-'+mode+'.json')).write_bytes(canonical({'claim':o,'certificate':c,'receipt':r}))
            need(F(row['coupled']['unknown'])<=F(row['a6']['unknown'])<=F(row['grid']['unknown']),'QUALITY_REGRESSION');print(json.dumps(row),flush=True)
if __name__=='__main__':main()
