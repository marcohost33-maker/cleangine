"""Paired isolated PD benchmark, includes Python/native boundary and rational denominator clearing."""
import random,time,json,os
from fractions import Fraction as F
from a10_arithmetic import Meter
import a10_integer as I,a11_native as N,cg_verify as V,coupled_bernstein as C
if hasattr(os,'sched_setaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
N.library()
r=random.Random(11011)
for n,w in [(4,32),(8,32),(16,32),(16,128)]:
    x=[[r.randrange(-(1<<w),1<<w) for _ in range(n)] for _ in range(n)]
    a=[[F(sum(x[t][i]*x[t][j] for t in range(n))+(i==j)) for j in range(n)] for i in range(n)]
    for i in range(31):
        z={'n':n,'entry_source_bits':w,'repeat':i,'order':'native_first' if i%2 else 'python_first'}
        for mode in (('native','python') if i%2 else ('python','native')):
            m=Meter(2_000_000,32768);f=I.install(m)['positive'];f=N.install(m) if mode=='native' else f
            t=time.perf_counter_ns();result=f(a);z[mode+'_us']=(time.perf_counter_ns()-t)/1000;z[mode+'_count']=m.count;z[mode+'_peak']=m.peak_bound
            if not result:raise RuntimeError('PD_MISMATCH')
        if z['native_count']!=z['python_count'] or z['native_peak']!=z['python_peak']:raise RuntimeError('METER_MISMATCH')
        print(json.dumps(z,sort_keys=True))
