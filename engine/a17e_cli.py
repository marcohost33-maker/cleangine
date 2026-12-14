"""Local A17e entrypoint; all pins supplied explicitly, no network or automatic write."""
import argparse,sys
from pathlib import Path
import a17e_transfer as E,a17e_evidence as V,a17d_workspace as W
from cg_contract import canonical,need,Invalid

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['inspect','reconcile-completed','export-proof','verify-proof']);p.add_argument('root',type=Path);p.add_argument('--key',type=Path);p.add_argument('--head',required=True);p.add_argument('--report-pin');p.add_argument('--register-pin');p.add_argument('--dest',type=Path);a=p.parse_args()
    try:
        if a.action=='verify-proof':out=V.verify(a.root,a.head)
        else:
            need(a.key is not None and not a.key.resolve().is_relative_to(a.root.resolve()),'EXTERNAL_KEY_REQUIRED');k=W.D.S.key_read(a.key)
            if a.action=='inspect':out=E.inspect_workspace(a.root,k,a.head)
            elif a.action=='reconcile-completed':out=E.reconcile_completed(a.root,k,a.head,a.report_pin,a.register_pin)
            else:need(a.dest is not None,'DESTINATION_REQUIRED');out=V.export(a.root,k,a.head,a.dest)
        print(canonical(out).decode());return 0
    except (ValueError,TypeError,KeyError,OSError,RecursionError,OverflowError) as exc:
        code=str(exc);code=code if isinstance(exc,Invalid) and 0<len(code)<=80 and all(c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_' for c in code) else 'LOCAL_VALIDATION_FAILED';print(canonical(dict(status='ERROR',code=code,release='HOLD')).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
