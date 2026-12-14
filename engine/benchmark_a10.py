"""Paired full runner comparisons, cold worker processes, same claims and work."""
import tempfile,time,json,sys,os,statistics
from pathlib import Path
from fractions import Fraction
from families import suite
from cg_contract import canonical,sha
import a9_runner as A9,a10_job as A10

def pair(f,work=17,reverse=False):
    o=dict(f['claim'],depth=4,budget=16);total={'probes':work,'cpu_s':30,'wall_s':30,'arithmetic_calls':40_000_000}
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);p=d/'claim';p.write_bytes(canonical(o));z={};cs={}
        for kind in (('a10','a9') if reverse else ('a9','a10')):
            t=time.monotonic_ns()
            if kind=='a9':
                x=A9.execute(p,d/'a9',work,30,256,15);cs[kind]=x['certificate']
            else:
                x=A10.execute(p,d/'a10',work,15,30,20_000_000,8192,256,total);s=json.loads((d/'a10').read_bytes());cs[kind]=A10.current(s);z['a10_observations']=s['events'][-1]['observations']
            z[kind+'_ms']=(time.monotonic_ns()-t)/1e6
        z.update(id=f['id'],claim_sha256=sha(canonical(o)),work=work,exact_certificate=canonical(cs['a9'])==canonical(cs['a10']),interval=cs['a10']['interval'],leaves=len(cs['a10']['leaves']),order='a10_first' if reverse else 'a9_first')
        if not z['exact_certificate']:raise RuntimeError('CERTIFICATE_MISMATCH')
        return z
if __name__=='__main__':
    if hasattr(os,'sched_setaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    a,b=map(int,sys.argv[1:3]);work=int(sys.argv[3]) if len(sys.argv)>3 else 17
    for i,f in enumerate(suite()[a:b],a):
        try:print(json.dumps(pair(f,work,bool(i%2)),sort_keys=True),flush=True)
        except Exception as e:print(json.dumps({'id':f['id'],'error':str(e)},sort_keys=True),flush=True)
