"""Paired full runner benchmark. Compare certificate bytes, not receipt format."""
import tempfile,time,json,sys,os
from pathlib import Path
from families import suite
from cg_contract import canonical,sha,load,need
import a13_job as A13,a15_job as A15

def pair(f,work=17,reverse=False):
    o=dict(f['claim'],depth=4,budget=16);total={'probes':work,'cpu_s':45,'wall_s':30,'arithmetic_calls':60_000_000}
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);p=d/'claim';p.write_bytes(canonical(o));z={};cs={}
        order=(('a15',A15),('a13',A13)) if reverse else (('a13',A13),('a15',A15))
        for name,mod in order:
            t=time.monotonic_ns();mod.execute(p,d/name,work,15,30,20_000_000,8192,256,total);z[name+'_ms']=(time.monotonic_ns()-t)/1e6
            s=load((d/name).read_bytes(),mod.LIMIT);cs[name]=mod.current(s);z[name+'_observations']=s['events'][-1]['observations']
        z.update(id=f['id'],claim_sha256=sha(canonical(o)),work=work,exact_certificate=canonical(cs['a13'])==canonical(cs['a15']),interval=cs['a15']['interval'],order=order[0][0],certificate_sha256=sha(canonical(cs['a15'])))
        need(z['exact_certificate'],'CERTIFICATE_MISMATCH');return z
if __name__=='__main__':
    if hasattr(os,'sched_setaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    a,b=map(int,sys.argv[1:3]);repeats=int(sys.argv[3]) if len(sys.argv)>3 else 1
    for j in range(repeats):
        for i,f in enumerate(suite()[a:b],a):
            print(json.dumps(pair(f,17,bool((i+j)%2)),sort_keys=True),flush=True)
