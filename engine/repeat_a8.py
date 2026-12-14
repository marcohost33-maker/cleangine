from cg_contract import *
from families import make
import benchmark_a8 as B,poly_generate as PG
import os,json,sys
if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
name,n,rep=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]);o=dict(make(name,n)['claim'],depth=4,budget=16);basis=PG.householder_hint(n) if name=='householder' else None
for i in range(rep):
    if i%2:_,_,a=B.timed(o,basis,65);b=B.old(o,basis)
    else:b=B.old(o,basis);_,_,a=B.timed(o,basis,65)
    r={'id':f'{name}-{n}','rep':i,'a7':b,'a8':a};print(json.dumps(r),flush=True)
