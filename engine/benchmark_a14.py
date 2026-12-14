"""Cold-cache paired replay benchmark; not full A13 runner or formal checking."""
import json,os,time,statistics,sys
from pathlib import Path
import a14_checker as A,a9_partition as B,a8_reference as R,cg_verify as V,poly_cert as P
from cg_contract import canonical
ROOT=Path(__file__).resolve().parent

def cold():
    for f in (A.witness,R.power,R.trans,V._real_gram,P._prepared):f.cache_clear()

def measure(o,c,f):
    cold();t=time.perf_counter_ns();z=f(o,c);return (time.perf_counter_ns()-t)/1e6,z

def run():
    cpus=sorted(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpus[0]});out=[]
    cases=[]
    for p in sorted((ROOT/'proofs_a9').glob('*.json')):
        d=json.loads(p.read_text())
        if 'claim' in d:cases.append((p.stem,d))
    cases += [('repeat-companion-8',next(d for n,d in cases if n=='companion-8')) for _ in range(7)]
    for i,(name,d) in enumerate(cases):
        fs=[('baseline',B.verify),('a14',A.verify)];fs=fs if i%2==0 else fs[::-1];times={};z={}
        for k,f in fs:times[k],z[k]=measure(d['claim'],d['certificate'],f)
        keys=('claim_sha256','certificate_sha256','digest','interval','unknown_fraction','transition');same=all(z['baseline'][k]==z['a14'][k] for k in keys)
        if not same:raise ValueError('REFERENCE_DISAGREEMENT')
        r={'case':name,'cpu':cpus[0],'order':[x[0] for x in fs],'baseline_ms':times['baseline'],'a14_ms':times['a14'],'ratio':times['a14']/times['baseline'],'same':same,'methods':z['a14']['methods'],'certificate_sha256':z['a14']['certificate_sha256']};print(json.dumps(r),flush=True);out.append(r)
if __name__=='__main__':run()
