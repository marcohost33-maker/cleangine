"""Trusted two-worker local runner with common deadline, not an OS sandbox."""
from cg_contract import *
from run_a5 import bounded_worker
import sys,tempfile,time

def execute(path,work=33,seconds=60,basis_path=None):
    integer(work,1,769);integer(seconds,1,120);o=load(read(path,MAX_INPUT));parse(o);deadline=time.monotonic()+seconds
    with tempfile.TemporaryDirectory() as t:
        t=Path(t);p=t/'claim.json';p.write_bytes(canonical(o));args=[p,str(work)]
        if basis_path is not None:
            b=t/'basis.json';b.write_bytes(canonical(load(read(basis_path,MAX_INPUT))));args.append(b)
        c=load(bounded_worker('a8_anytime.py',args,deadline,out_limit=MAX_CERT+1),MAX_CERT+1);cp=t/'certificate.json';cp.write_bytes(canonical(c));r=load(bounded_worker('a8_verify.py',[p,cp],deadline,out_limit=MAX_CERT),MAX_CERT)
        need(r['schema']=='cg-a8-receipt-v1' and r['math']=='PASS_SCOPED' and r['scope']=='PARTITION_SOUNDNESS_ONLY' and r['release']=='HOLD' and r['claim_sha256']==sha(canonical(o)) and r['proof_sha256']==sha(canonical(c)) and canonical(r['interval'])==canonical(c['interval']) and type(c['work_limit']) is int and c['work_limit']==work,'RECEIPT_BINDING')
        return {'schema':'cg-a8-run-v1','claim':o,'certificate':c,'receipt':r,'release':'HOLD'}
if __name__=='__main__':
    try:
        need(2<=len(sys.argv)<=5,'USAGE claim [work] [seconds] [basis]');print(canonical(execute(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 33,int(sys.argv[3]) if len(sys.argv)>3 else 60,sys.argv[4] if len(sys.argv)>4 else None)).decode())
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(str(e),file=sys.stderr);sys.exit(2)
