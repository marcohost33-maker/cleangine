"""Bounded local two-worker pipeline; no OS sandbox claim."""
from cg_contract import *
from run_a5 import bounded_worker
import tempfile,time,sys

def execute(path,k,seconds=30,basis_path=None):
    integer(seconds,1,120);integer(k,0,3);o=load(read(path,MAX_INPUT));parse(o);deadline=time.monotonic()+seconds
    with tempfile.TemporaryDirectory() as t:
        t=Path(t);p=t/'claim.json';p.write_bytes(canonical(o));args=[p,k]
        if basis_path is not None:
            b=t/'basis.json';b.write_bytes(canonical(load(read(basis_path,MAX_INPUT))));args.append(b)
        raw=bounded_worker('grid_generate.py',args,deadline,out_limit=MAX_CERT+1);c=load(raw,MAX_CERT+1);cp=t/'certificate.json';cp.write_bytes(canonical(c));r=load(bounded_worker('grid_verify.py',[p,cp],deadline),MAX_INPUT)
        need(r['schema']=='cg-a6-receipt-v1' and r['claim_sha256']==sha(canonical(o)) and r['proof_sha256']==sha(canonical(c)) and r['math']=='PASS_SCOPED' and r['release']=='HOLD' and r['k']==k and r['summary']==c['summary'],'RECEIPT_BINDING')
        return {'schema':'cg-a6-run-v1','claim':o,'certificate':c,'receipt':r,'release':'HOLD'}
def main():
    try:
        need(3<=len(sys.argv)<=5,'USAGE claim k [seconds] [basis.json]');print(canonical(execute(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]) if len(sys.argv)>3 else 30,sys.argv[4] if len(sys.argv)>4 else None)).decode());return 0
    except (ValueError,TypeError,KeyError,RecursionError,OSError,OverflowError) as e:print(json.dumps({'status':'ERROR','reason':str(e),'release':'HOLD'}),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
