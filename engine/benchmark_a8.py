"""Fresh A8 measurements, archived A7 reference; optional paired fresh runs."""
from cg_contract import *
import a8_anytime as A,a8_verify as V,a7_generate as G,a7_verify as H,poly_generate as PG,poly_cert as P,coupled_bernstein as B,a8_reference as R
import time,os,statistics,json,sys,resource
from families import suite

def clear():
    for m in (PG,P,B,R):
        for f in vars(m).values():
            if hasattr(f,'cache_clear'):f.cache_clear()
def timed(o,basis,work):
    clear();t=time.perf_counter_ns();c=A.generate(o,work,basis);g=time.perf_counter_ns();r=V.verify(o,c);h=time.perf_counter_ns();return c,r,{'generation_ms':(g-t)/1e6,'verification_ms':(h-g)/1e6,'total_ms':(h-t)/1e6,'unknown':r['unknown_fraction'],'leaves':r['leaves'],'probes':c['probes'],'bytes':len(canonical(c)),'coupled':r['independent_coupled_proofs']}
def old(o,basis):
    clear();t=time.perf_counter_ns();c=G.generate(o,basis);g=time.perf_counter_ns();r=H.verify(o,c);h=time.perf_counter_ns();return {'total_ms':(h-t)/1e6,'unknown':r['front'][-1]['unknown'],'leaves':r['front'][-1]['leaves'],'states':r['states']}
def main():
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    out=[];arch={x['id']:x for x in json.loads(Path('A7_MEASUREMENTS.json').read_text())['rows']};path=Path('proofs_a8');path.mkdir(exist_ok=True)
    for row in suite():
        id=row['id'];o=dict(row['claim'],depth=4,budget=16);basis=PG.householder_hint(parse(o).n) if id.startswith('householder') else None
        need(arch[id]['claim_sha256']==sha(canonical(o)),'HISTORICAL_CLAIM');r0={'id':id,'a7_historical':arch[id]['coupled']}
        for work in (17,65):
            c,r,m=timed(o,basis,work);r0[str(work)]=m;(path/f'{id}-{work}.json').write_bytes(canonical({'claim':o,'certificate':c,'receipt':r}));
        out.append(r0);print(id,r0['65']['unknown'],flush=True)
    Path('A8_MEASUREMENTS.json').write_text(json.dumps({'scope':'A8 fresh cold-cache in-process generation and verification, fixed CPU; A7 historical same claim, not paired time comparison; known basis hints for Householder','rows':out,'peak_rss_process_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},indent=2))
if __name__=='__main__':main()
