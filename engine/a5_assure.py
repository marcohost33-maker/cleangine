"""A5 evidence profile. Distinguish semantic identity from proof representation.
The existing A3/A4 formats remain unchanged. This is a verified derivative.
"""
from cg_contract import *
import a4,sys,platform
ROOT=Path(__file__).resolve().parent
FILES=('cg_contract.py','cg_math.py','cg_generate.py','cg_verify.py','a4.py','a5_assure.py')
PROFILE='cg-a5-semantic-v1'

def verified_receipt(o,c,p):
    r=a4.verify(o,c,p)
    # Coordinates canonical and records unique after A3 verification.
    labels=sorted(({'box':x['box'],'remaining_depth':x['remaining_depth'],'tag':x['leaf']['tag']} for x in c['search_map']),key=lambda x:(tuple(F(t) for t in x['box']),x['remaining_depth']))
    sem={'profile':PROFILE,'claim':o,'classifier':c['classifier'],'tie_policy':p['policy'],'labels':labels,'front':p['front'],'quality_index':p['quality_index'],'efficiency_index':p['efficiency_index']}
    return {'schema':'cg-a5-receipt-v1','semantic_sha256':sha(b'CG-A5-SEMANTIC\0'+a4.enc(sem)),'claim_sha256':sha(a4.enc(o)),'a3_proof_sha256':sha(a4.enc(c)),'a4_proof_sha256':sha(a4.enc(p)),'a4_root':r['root'],'front_points':r['front_points'],'math':'PASS_SCOPED','policy':'VERIFIED_FIXED_POLICY','code_sha256':{n:sha((ROOT/n).read_bytes()) for n in FILES},'python':platform.python_version(),'formal':'NOT_RUN','release':'HOLD'}

def main():
    try:
        need(len(sys.argv)==4,'USAGE claim a3cert a4cert');o=load(read(sys.argv[1],MAX_INPUT));c=load(read(sys.argv[2],MAX_CERT),MAX_CERT);p=load(read(sys.argv[3],MAX_CERT),MAX_CERT);print(json.dumps(verified_receipt(o,c,p),indent=2));return 0
    except (ValueError,TypeError,KeyError,OSError,RecursionError,OverflowError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
