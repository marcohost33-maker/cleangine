"""Trusted local worker; operating-system limits before importing engine."""
import sys,resource

def main():
    mode,mem,cpu,cap,ops,bits,claim,previous,arg=sys.argv[1:]
    for k,v in ((resource.RLIMIT_AS,int(mem)*1024**2),(resource.RLIMIT_CPU,int(cpu)),(resource.RLIMIT_FSIZE,int(cap)),(resource.RLIMIT_CORE,0)):
        resource.setrlimit(k,(v,v))
    from a10_arithmetic import Meter,guarded
    m=Meter(int(ops),int(bits))
    from cg_contract import load,read,MAX_INPUT,MAX_CERT,canonical
    native_pd=None;poly=None;norm=None
    with guarded(m):
        from a10_integer import install
        install(m)
        o=load(read(claim,MAX_INPUT));old=load(read(previous,MAX_CERT),MAX_CERT) if previous!='-' else None
        if mode=='generate':
            from a12_poly import install as poly_install
            poly=poly_install(m)
            from a15_cache import install as norm_install
            norm=norm_install(m)
            from a9_search import generate
            c,t=generate(o,int(arg),old);result={'certificate':c,'telemetry':t}
        elif mode=='verify':
            from a11_native import install as native_install
            native_pd=native_install(m)
            from a9_partition import verify
            result=verify(o,load(read(arg,MAX_CERT),MAX_CERT),old)
        elif mode=='independent':
            from a14_checker import verify
            result=verify(o,load(read(arg,MAX_CERT),MAX_CERT),old)
        else:raise ValueError('MODE')
        raw=canonical({'result':result,'arithmetic':m.report(),'backend':{'id':'GMP_PD' if native_pd is not None else ('REFERENCE_A14' if mode=='independent' else 'STRUCTURED_NORM_A13'),'native_pd_calls':native_pd.calls if native_pd is not None else 0,'native_tensor_calls':poly.native_calls if poly is not None else 0,'python_tensor_calls':poly.python_calls if poly is not None else 0,'cache':norm.cache_stats() if norm is not None else {},'norm':norm.stats() if norm is not None else dict.fromkeys(('factor_calls','taylor_calls','cache_hits','cache_misses','distance_hits','distance_misses'),0)}})
    sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
if __name__=='__main__':
    try:main()
    except Exception as e:print(type(e).__name__+': '+str(e)[:500],file=sys.stderr);sys.exit(2)
