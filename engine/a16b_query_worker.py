"""Trusted dedicated query process. No sandbox claim."""
import resource,sys

def main():
    db,key,head,request,cpu,mem=sys.argv[1:]
    for k,v in ((resource.RLIMIT_AS,int(mem)*1024**2),(resource.RLIMIT_CPU,int(cpu)),(resource.RLIMIT_FSIZE,1024**2),(resource.RLIMIT_CORE,0)):resource.setrlimit(k,(v,v))
    import a16_consumer as Q
    from cg_contract import canonical
    z=Q.query(db,Q.S.key_read(key),head,Q.S.B.regular_read(request,Q.CAP));u=resource.getrusage(resource.RUSAGE_SELF)
    sys.stdout.buffer.write(canonical({'response':z,'usage':{'cpu_us':round((u.ru_utime+u.ru_stime)*1e6),'maxrss_kib':u.ru_maxrss,'scope':'LINUX_RUSAGE_SELF_PRE_OUTPUT'}}));sys.stdout.buffer.flush()
if __name__=='__main__':
    try:main()
    except Exception:sys.exit(2)
