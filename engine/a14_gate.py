"""Opt-in independent A14 post-verification gate, without changing A13 jobs.
Each replay is bounded by Linux worker limits. No third-party or untrusted code execution.
"""
import argparse,json,sys,subprocess,resource,tempfile,time,platform
from pathlib import Path
from cg_contract import *
ROOT=Path(__file__).resolve().parent

def worker(claim,cert,previous,mem,cpu):
    for k,v in [(resource.RLIMIT_AS,mem*1024**2),(resource.RLIMIT_CPU,cpu),(resource.RLIMIT_CORE,0),(resource.RLIMIT_FSIZE,MAX_CERT)]:resource.setrlimit(k,(v,v))
    import a14_checker as A, a9_partition as B
    o=load(read(claim,MAX_INPUT));c=load(read(cert,MAX_CERT),MAX_CERT);p=load(read(previous,MAX_CERT),MAX_CERT) if previous!='-' else None
    old=B.verify(o,c,p);new=A.verify(o,c,p)
    for k in ('claim_sha256','certificate_sha256','digest','interval','unknown_fraction','transition'):need(old[k]==new[k],'REFERENCE_DISAGREEMENT:'+k)
    result={'schema':'cg-a14-gate-v1','status':'PASS_SCOPED','formal':'NOT_RUN','flint':'NOT_RUN','release':'HOLD','baseline':old,'independent':new,'previous_sha256':sha(canonical(p)) if p is not None else None,'runtime':{'python':platform.python_version(),'code_sha256':{n:sha((ROOT/n).read_bytes()) for n in ('a14_gate.py','a14_checker.py','cg_contract.py','a9_partition.py','cg_verify.py','poly_cert.py','a8_reference.py')}}}
    result['receipt_sha256']=sha(b'CG-A14-GATE\0'+canonical(result));sys.stdout.buffer.write(canonical(result))

def run(claim,cert,previous=None,mem=256,cpu=15,seconds=30):
    integer(mem,64,2048);integer(cpu,1,120);integer(seconds,1,120)
    # Snapshot bounded bytes; never allow path changes between the two checkers.
    raw=read(claim,MAX_INPUT);c=read(cert,MAX_CERT);p=read(previous,MAX_CERT) if previous is not None else None
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);a=d/'claim';b=d/'cert';a.write_bytes(raw);b.write_bytes(c);old='-'
        if p is not None:old=d/'prev';old.write_bytes(p)
        with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
            try:r=subprocess.run([sys.executable,'-ESsB',str(ROOT/'a14_gate.py'),'--worker',str(a),str(b),str(old),str(mem),str(cpu)],stdout=out,stderr=err,timeout=seconds,check=False)
            except subprocess.TimeoutExpired as e:raise Invalid('A14_TIMEOUT') from e
            err.seek(0);msg=err.read(500).decode(errors='replace');need(r.returncode==0,'A14_WORKER_FAILED:'+msg);out.seek(0);z=load(out.read(MAX_CERT+1),MAX_CERT)
    need(z['status']=='PASS_SCOPED' and z['release']=='HOLD' and z['formal']=='NOT_RUN','A14_RECEIPT_STATUS');need(z['receipt_sha256']==sha(b'CG-A14-GATE\0'+canonical({k:v for k,v in z.items() if k!='receipt_sha256'})),'A14_RECEIPT_DIGEST');return z

if __name__=='__main__':
    try:
        if sys.argv[1]=='--worker':
            _,_,a,b,c,m,t=sys.argv;worker(a,b,c,int(m),int(t))
        else:
            p=argparse.ArgumentParser();p.add_argument('claim');p.add_argument('certificate');p.add_argument('--previous');p.add_argument('--memory-mib',type=int,default=256);p.add_argument('--cpu',type=int,default=15);p.add_argument('--seconds',type=int,default=30);a=p.parse_args();print(json.dumps(run(a.claim,a.certificate,a.previous,a.memory_mib,a.cpu,a.seconds),sort_keys=True))
    except Exception as e:print(type(e).__name__+': '+str(e)[:600],file=sys.stderr);sys.exit(2)
