"""Per-call bounded A16 query, no persistent maintenance debit, trusted local POSIX worker."""
import argparse, subprocess, sys, tempfile, time
from pathlib import Path
from cg_contract import canonical,load,sha,need,integer,Invalid,keys
CAP=1024*1024
ROOT=Path(__file__).resolve().parent

def query(db,key_path,head,request_path,*,cpu=2,seconds=5,memory=128):
    import a16_consumer as Q
    integer(cpu,1,60);integer(seconds,1,60);integer(memory,64,2048);Q.S.B.pin(head)
    raw=Q.S.B.regular_read(request_path,Q.CAP);r,_=Q.request(raw)
    start=time.monotonic_ns()
    with tempfile.TemporaryDirectory() as d,tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        p=Path(d)/'request';p.write_bytes(raw)
        cmd=[sys.executable,'-ESsB',str(ROOT/'a16b_query_worker.py'),str(db),str(key_path),head,str(p),str(cpu),str(memory)]
        try:res=subprocess.run(cmd,stdout=out,stderr=err,timeout=seconds,check=False)
        except subprocess.TimeoutExpired as e:raise Invalid('QUERY_TIMEOUT') from e
        need(res.returncode==0,'QUERY_WORKER_FAILED');out.seek(0);z=load(out.read(CAP+1),CAP)
    keys(z,'response usage');keys(z['usage'],'cpu_us maxrss_kib scope');integer(z['usage']['cpu_us'],0,999999999);integer(z['usage']['maxrss_kib'],0,999999999);need(z['usage']['scope']=='LINUX_RUSAGE_SELF_PRE_OUTPUT','QUERY_USAGE_SCOPE')
    q=z['response'];need(q['source_head']==head and q['request_sha256']==sha(canonical(r)) and q['release']=='HOLD' and q['fresh_replay'] is False,'QUERY_BINDING');need(q['response_sha256']==sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:v for k,v in q.items() if k!='response_sha256'})),'RESPONSE_DIGEST')
    return {'schema':'cg-a16b-bounded-query-v1','response':q,'usage':z['usage'],'wall_us':(time.monotonic_ns()-start)//1000,'budget':{'cpu_s':cpu,'wall_s':seconds,'address_space_mib':memory,'output_bytes':CAP},'scope':'PER_CALL_NOT_PERSISTENT_NO_FRESH_REPLAY','release':'HOLD'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',required=True);p.add_argument('--key',required=True);p.add_argument('--head',required=True);p.add_argument('--request',required=True);p.add_argument('--cpu',type=int,default=2);p.add_argument('--seconds',type=int,default=5);p.add_argument('--memory',type=int,default=128);a=p.parse_args()
    try:print(canonical(query(a.db,a.key,a.head,a.request,cpu=a.cpu,seconds=a.seconds,memory=a.memory)).decode());return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError) as e:print(canonical({'status':'ERROR','reason':'BOUNDED_QUERY_FAILED','release':'HOLD'}).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
