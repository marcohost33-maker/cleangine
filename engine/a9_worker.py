"""Trusted worker, limits set before importing mathematical engine."""
import sys,resource,json

def main():
    mode,mem,cpu,cap,claim,previous,argument=sys.argv[1:]
    for key,val in ((resource.RLIMIT_AS,int(mem)*1024*1024),(resource.RLIMIT_CPU,int(cpu)),(resource.RLIMIT_FSIZE,int(cap)),(resource.RLIMIT_CORE,0)):
        resource.setrlimit(key,(val,val))
    from cg_contract import load,read,MAX_INPUT,MAX_CERT,canonical
    o=load(read(claim,MAX_INPUT));old=load(read(previous,MAX_CERT),MAX_CERT) if previous!='-' else None
    if mode=='generate':
        from a9_search import generate
        c,t=generate(o,int(argument),old);result={'certificate':c,'telemetry':t}
    elif mode=='verify':
        from a9_partition import verify
        result=verify(o,load(read(argument,MAX_CERT),MAX_CERT),old)
    elif mode=='recheck':
        from a9_partition import verify
        result=verify(o,old)
    else:raise ValueError('MODE')
    sys.stdout.buffer.write(canonical(result));sys.stdout.buffer.flush()
if __name__=='__main__':
    try:main()
    except Exception as e:
        print(type(e).__name__+': '+str(e)[:1000],file=sys.stderr);sys.exit(2)
