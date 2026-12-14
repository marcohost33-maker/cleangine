"""Local CLI for A17g. Explicit independent pins, no automatic execution."""
import argparse
from pathlib import Path
import a17g_adaptive as G
from cg_contract import load,keys,canonical,need

def key(root,p):
    need(not p.resolve().is_relative_to(root.resolve()),'EXTERNAL_KEY_REQUIRED')
    return G.D.S.key_read(p)
def read(p,cap):return load(G.D.S.B.regular_read(p,cap),cap)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['design','initialize','compare-rounds']);p.add_argument('root',type=Path);p.add_argument('--key',type=Path,required=True);p.add_argument('--head',required=True);p.add_argument('--request',type=Path);p.add_argument('--output',type=Path);p.add_argument('--decision',type=Path);p.add_argument('--decision-pin');p.add_argument('--next-root',type=Path);p.add_argument('--next-key',type=Path);p.add_argument('--next-head');a=p.parse_args();k=key(a.root,a.key)
    if a.action=='design':
        need(a.request is not None and a.output is not None,'REQUEST_OUTPUT_REQUIRED');r=read(a.request,65536);keys(r,'budget profiles candidates');v=G.decide(a.root,k,a.head,**r);G.B.publish_new(a.output,canonical(v))
    elif a.action=='initialize':
        need(all(x is not None for x in (a.decision,a.decision_pin,a.next_root,a.next_key)),'INIT_ARGUMENTS');v=G.initialize(a.root,k,a.head,read(a.decision,G.CAP),a.decision_pin,a.next_root,key(a.next_root,a.next_key))
    else:
        need(all(x is not None for x in (a.request,a.output,a.next_root,a.next_key,a.next_head)),'COMPARE_ARGUMENTS');r=read(a.request,65536);keys(r,'candidates');v=G.compare_rounds(a.root,k,a.head,a.next_root,key(a.next_root,a.next_key),a.next_head,r['candidates']);G.B.publish_new(a.output,canonical(v))
    print(canonical(v).decode())
if __name__=='__main__':main()
