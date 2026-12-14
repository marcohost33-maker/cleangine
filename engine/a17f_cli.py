"""Explicit single-step CLI. Independent pin storage is the caller's responsibility."""
import argparse,sys
from pathlib import Path
import a17f_resume as F
from cg_contract import canonical,need

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['start','status','step','finalize','discover-session','reconcile','discover-workspace','inspect','export-proof','verify-proof']);p.add_argument('root',type=Path);p.add_argument('--key',type=Path);p.add_argument('--head',required=True);p.add_argument('--pin');p.add_argument('--operation');p.add_argument('--observed');p.add_argument('--dest',type=Path);a=p.parse_args()
 try:
  if a.action=='verify-proof':r=F.Evidence.verify(a.root,a.head)
  else:
   need(a.key is not None and not a.key.resolve().is_relative_to(a.root.resolve()),'EXTERNAL_KEY_REQUIRED');k=F.D.S.key_read(a.key);args=(a.root,k,a.head)
   if a.action=='start':r=F.start(*args)
   elif a.action=='status':r=F.status(*args,a.pin)
   elif a.action=='step':r=F.step(*args,a.pin,a.operation)
   elif a.action=='finalize':r=F.finalize(*args,a.pin)
   elif a.action=='discover-session':r=F.recovery_candidate(*args,a.pin)
   elif a.action=='reconcile':r=F.reconcile(*args,a.pin,a.observed)
   elif a.action=='discover-workspace':r=F.workspace_recovery_candidate(*args)
   elif a.action=='inspect':r=F.Transfer.inspect_workspace(*args)
   else:need(a.dest is not None,'DESTINATION_REQUIRED');r=F.Evidence.export(*args,a.dest)
  print(canonical(r).decode());return 0
 except Exception as e:
  print(canonical(dict(status='HOLD',error=type(e).__name__,reason=str(e)[:160])).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
