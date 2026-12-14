"""Trusted dedicated process; limits set before importing mathematical engine."""
import sys,resource

def main():
    claim,job,expected,cpu,ops,bits,mem=sys.argv[1:]
    for k,v in ((resource.RLIMIT_AS,int(mem)*1024**2),(resource.RLIMIT_CPU,int(cpu)),(resource.RLIMIT_FSIZE,128*1024),(resource.RLIMIT_CORE,0)):resource.setrlimit(k,(v,v))
    from cg_contract import load,read,canonical,sha,MAX_INPUT
    from a15b_replay import replay_snapshot,J
    from a10_arithmetic import Meter,guarded
    m=Meter(int(ops),int(bits));cb=read(claim,MAX_INPUT);jb=read(job,J.LIMIT)
    with guarded(m):
        from a10_integer import install
        install(m);z=replay_snapshot(load(cb),load(jb,J.LIMIT),expected)
    u=resource.getrusage(resource.RUSAGE_SELF)
    raw=canonical({'result':z,'meter':m.report(),'usage':{'cpu_us':round((u.ru_utime+u.ru_stime)*1e6),'maxrss_kib':u.ru_maxrss,'scope':'LINUX_RUSAGE_SELF_PRE_OUTPUT'},'snapshot_sha256':sha(jb),'claim_raw_sha256':sha(cb)})
    sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
if __name__=='__main__':
    try:main()
    except Exception as e:print(type(e).__name__+': '+str(e)[:400],file=sys.stderr);sys.exit(2)
