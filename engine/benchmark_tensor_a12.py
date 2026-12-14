"""Isolated metered tensor comparison, boundary conversions included."""
import json,time,os,random
from a12_poly import Engine,library
from a10_arithmetic import Meter
if hasattr(os,'sched_setaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
library()
for n,bits in [(3,32),(7,32),(9,32),(13,32),(17,32),(17,128)]:
    rng=random.Random(123+n+bits);a,b,c=[tuple(tuple(rng.randrange(-(1<<bits),(1<<bits)) if rng.randrange(3) else 0 for _ in range(n)) for _ in range(n)) for k in range(3)]
    for i in range(31):
        z={};res={};meters={}
        for mode in (('python','gmp') if i%2==0 else ('gmp','python')):
            e=Engine(Meter(20_000_000,8192),mode);t=time.perf_counter_ns();res[mode]=e.tensor(a,b,c);z[mode+'_us']=(time.perf_counter_ns()-t)/1000;meters[mode]=e.m.report()
        if res['python']!=res['gmp'] or meters['python']!=meters['gmp']:raise RuntimeError('DIFFERENTIAL_MISMATCH')
        print(json.dumps(dict(z,n=n,bits=bits,exact=True,meter=meters['gmp'],repeat=i)),flush=True)
