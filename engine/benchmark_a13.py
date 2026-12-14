"""Full runner paired comparison and actual native PD invocation counts."""
import tempfile,time,json,sys,os
from pathlib import Path
from families import suite
from cg_contract import canonical,sha,load
import a12_job as A10,a13_job as A11

def pair(f,work=17,reverse=False):
    o=dict(f['claim'],depth=4,budget=16);total={'probes':work,'cpu_s':30,'wall_s':30,'arithmetic_calls':40_000_000}
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);p=d/'claim';p.write_bytes(canonical(o));z={};cs={}
        for kind,mod in ((('a13',A11),('a12',A10)) if reverse else (('a12',A10),('a13',A11))):
            t=time.monotonic_ns();mod.execute(p,d/kind,work,15,30,20_000_000,8192,256,total);z[kind+'_ms']=(time.monotonic_ns()-t)/1e6
            s=load((d/kind).read_bytes(),mod.LIMIT);cs[kind]=mod.current(s);z[kind+'_verify']=s['events'][-1]['observations']['verify'];z[kind+'_generate']=s['events'][-1]['observations']['generate']
        z.update(id=f['id'],claim_sha256=sha(canonical(o)),work=work,exact_certificate=canonical(cs['a12'])==canonical(cs['a13']),interval=cs['a13']['interval'],order='a13_first' if reverse else 'a12_first')
        if not z['exact_certificate']:raise RuntimeError('CERTIFICATE_MISMATCH')
        return z
if __name__=='__main__':
    if hasattr(os,'sched_setaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    a,b=map(int,sys.argv[1:3]);repeats=int(sys.argv[3]) if len(sys.argv)>3 else 1
    for j in range(repeats):
        for i,f in enumerate(suite()[a:b],a):
            try:print(json.dumps(pair(f,17,bool((i+j)%2)),sort_keys=True),flush=True)
            except Exception as e:print(json.dumps({'id':f['id'],'error':str(e)},sort_keys=True),flush=True)
