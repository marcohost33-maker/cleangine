"""Local cooperative pipeline with bounded captured bytes and common deadline.
Trusted local workers only. Not a sandbox, not process-tree or RSS isolation.
"""
import sys,subprocess,time,threading,tempfile,json
from pathlib import Path
from cg_contract import *
ROOT=Path(__file__).resolve().parent
ERR_LIMIT=65536

def bounded_worker(script,args,deadline,out_limit=MAX_CERT,err_limit=ERR_LIMIT):
    need(time.monotonic()<deadline,'WORKER_TIMEOUT')
    flags=threading.Event();buf=[bytearray(),bytearray()];errors=[]
    p=subprocess.Popen([sys.executable,'-E','-s','-B',str(ROOT/script),*map(str,args)],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def drain(stream,i,cap):
        try:
            while True:
                chunk=stream.read1(65536)
                if not chunk:return
                if len(buf[i])+len(chunk)>cap:flags.set();return
                buf[i].extend(chunk)
        except OSError as e:errors.append(str(e));flags.set()
        finally:stream.close()
    ts=[threading.Thread(target=drain,args=(p.stdout,0,out_limit)),threading.Thread(target=drain,args=(p.stderr,1,err_limit))]
    for t in ts:t.start()
    reason=None
    try:
        while p.poll() is None:
            if flags.is_set():reason='WORKER_OUTPUT_LIMIT';break
            if time.monotonic()>=deadline:reason='WORKER_TIMEOUT';break
            time.sleep(.005)
    finally:
        if p.poll() is None:p.kill()
        p.wait()
        for t in ts:t.join()
    need(reason is None,reason);need(not flags.is_set(),'WORKER_OUTPUT_LIMIT_OR_READ_ERROR');need(time.monotonic()<=deadline,'WORKER_TIMEOUT');need(p.returncode==0,'WORKER_FAILED:'+str(script))
    return bytes(buf[0])

def execute(path,seconds=30):
    integer(seconds,1,120);o=load(read(path,MAX_INPUT));parse(o);deadline=time.monotonic()+seconds
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);p=d/'claim.json';p.write_bytes(canonical(o));c=bounded_worker('cg_generate.py',[p],deadline);cp=d/'a3.json';cp.write_bytes(c);a=bounded_worker('a4.py',['build',p,cp],deadline);ap=d/'a4.json';ap.write_bytes(a);r=bounded_worker('a5_assure.py',[p,cp,ap],deadline)
        c=load(c,MAX_CERT);a=load(a,MAX_CERT);r=load(r,MAX_CERT)
        need(r['schema']=='cg-a5-receipt-v1' and r['claim_sha256']==sha(canonical(o)) and r['a3_proof_sha256']==sha(canonical(c)) and r['a4_proof_sha256']==sha(canonical(a)) and r['a4_root']==a['root'] and r['math']=='PASS_SCOPED' and r['release']=='HOLD','RECEIPT_BINDING')
        return {'schema':'cg-a5-run-v1','a3_certificate':c,'a4_certificate':a,'receipt':r,'release':'HOLD'}

def main():
    try:
        need(len(sys.argv) in (2,3),'USAGE claim.json [seconds]');print(json.dumps(execute(sys.argv[1],int(sys.argv[2]) if len(sys.argv)==3 else 30)));return 0
    except (ValueError,TypeError,KeyError,OSError,RecursionError,OverflowError) as e:print(json.dumps({'status':'ERROR','reason':str(e),'release':'HOLD'}),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
