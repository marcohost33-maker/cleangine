"""Recheck stored mathematical result without advancing the checkpoint."""
from a9_runner import inspect
from cg_contract import canonical
import sys
if __name__=='__main__':
    try:
        if len(sys.argv)!=3:raise ValueError('USAGE claim checkpoint')
        print(canonical(inspect(sys.argv[1],sys.argv[2])).decode())
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:
        print(canonical({'status':'ERROR','reason':str(e),'release':'HOLD'}).decode(),file=sys.stderr);sys.exit(2)
