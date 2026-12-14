"""Verified archival transfer of an A15 job, deliberately not a runnable store migration."""
import argparse,sys,tempfile
from pathlib import Path
import a16b_recovery as R
from cg_contract import canonical,load,sha,need,MAX_INPUT

def archive(claim,job,expected,destination,profile=None):
    import os
    expected=R.S.B.pin(expected);destination=Path(destination).absolute();need(not os.path.lexists(destination),'DESTINATION_EXISTS')
    cb=R.S.B.regular_read(claim,MAX_INPUT);jb=R.S.B.regular_read(job,R.S.J.LIMIT)
    with tempfile.TemporaryDirectory(prefix='.cg-legacy-',dir=destination.parent) as d:
        cp=Path(d)/'claim';jp=Path(d)/'job';cp.write_bytes(cb);jp.write_bytes(jb)
        proof=R.S.B.audit(cp,jp,expected,**R.S.B.profile(**(profile or {})))
        need(proof['claim_raw_sha256']==sha(cb) and proof['snapshot_sha256']==sha(jb),'ARCHIVE_BINDING')
        z={'schema':'cg-a16b-legacy-archive-v1','claim_raw_hex':cb.hex(),'job_raw_hex':jb.hex(),'claim_sha256':sha(cb),'job_raw_sha256':sha(jb),'source_job_digest':expected,'replay':proof,'resume_allowed':False,'migration':'ARCHIVE_ONLY_NO_NEW_LEDGER','release':'HOLD'}
        z['archive_sha256']=sha(b'CG-A16B-LEGACY\0'+canonical(z));stage=Path(d)/'archive';stage.write_bytes(canonical(z));stage.chmod(0o600);R.publish(stage,destination);return {'archive_sha256':z['archive_sha256'],'source_job_digest':expected,'resume_allowed':False,'release':'HOLD'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('claim');p.add_argument('job');p.add_argument('destination');p.add_argument('--expected-job',required=True);a=p.parse_args()
    try:print(canonical(archive(a.claim,a.job,a.expected_job,a.destination)).decode());return 0
    except (ValueError,OSError,TypeError,KeyError,OverflowError,RecursionError):print('LEGACY_ARCHIVE_FAILED',file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
