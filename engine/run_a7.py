"""Local trusted-worker runner; not OS isolation."""
from cg_contract import *
from run_a5 import bounded_worker
import tempfile,time,sys

def execute(path,mode='coupled',seconds=60,basis_path=None):
    integer(seconds,1,120);need(mode in ('a6','coupled'),'MODE');o=load(read(path,MAX_INPUT));parse(o);deadline=time.monotonic()+seconds
    with tempfile.TemporaryDirectory() as t:
        t=Path(t);p=t/'claim.json';p.write_bytes(canonical(o));args=[p,mode]
        if basis_path is not None:
            b=t/'basis.json';b.write_bytes(canonical(load(read(basis_path,MAX_INPUT))));args.append(b)
        c=load(bounded_worker('a7_generate.py',args,deadline,out_limit=MAX_CERT+1),MAX_CERT+1);cp=t/'cert.json';cp.write_bytes(canonical(c));r=load(bounded_worker('a7_verify.py',[p,cp],deadline,out_limit=MAX_CERT),MAX_CERT)
        need(r['schema']=='cg-a7-receipt-v1' and r['math']=='PASS_SCOPED' and r['release']=='HOLD' and r['claim_sha256']==sha(canonical(o)) and r['proof_sha256']==sha(canonical(c)) and r['bank_sha256']==sha(canonical(c['bank'])) and r['front']==c['front'] and c['mode']==mode,'RECEIPT_BINDING')
        return {'schema':'cg-a7-run-v1','claim':o,'certificate':c,'receipt':r,'release':'HOLD'}
def main():
    try:
        need(2<=len(sys.argv)<=5,'USAGE claim [mode] [seconds] [basis]');print(canonical(execute(sys.argv[1],sys.argv[2] if len(sys.argv)>2 else 'coupled',int(sys.argv[3]) if len(sys.argv)>3 else 60,sys.argv[4] if len(sys.argv)>4 else None)).decode());return 0
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
