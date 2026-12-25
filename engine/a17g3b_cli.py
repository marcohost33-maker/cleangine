"""Command line of the A17g3b project ledger. Explicit keys and pins, nothing runs by itself."""
import argparse
from pathlib import Path
import a17g3b_project as P
from a17g3b_anchor import GitAnchor, LocalAnchor
from cg_contract import canonical, load, need

def key(p,*roots):
    for r in roots:need(not p.resolve().is_relative_to(r.resolve()),'EXTERNAL_KEY_REQUIRED')
    return P.D.S.key_read(p)
def document(p,cap):return load(P.D.S.B.regular_read(p,cap),cap)

NEEDS={'create':'limits','status':'','activate':'decision decision_pin source source_key source_head dest dest_key','settle':'decision dest_key','forfeit':'decision_pin','run-case':'decision_pin dest_key dest_head','forfeit-case':'decision_pin dest_key dest_head','latest-head':'decision_pin dest_key dest_head'}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=list(NEEDS));p.add_argument('project',type=Path);p.add_argument('--key',type=Path,required=True)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument('--anchor-file',type=Path,help='orders clients, no protection against restored copies');g.add_argument('--anchor-git',metavar='URL',help='repository on another machine that refuses forced updates and deletions');p.add_argument('--anchor-branch')
    for x in ('limits','decision','source','source-key','dest','dest-key'):p.add_argument('--'+x,type=Path)
    for x in ('decision-pin','source-head','dest-head'):p.add_argument('--'+x)
    a=p.parse_args(argv);missing=[x for x in NEEDS[a.action].split() if getattr(a,x) is None]
    if missing:p.error(a.action+' needs '+', '.join('--'+x.replace('_','-') for x in missing))
    if (a.anchor_git is None)!=(a.anchor_branch is None):p.error('--anchor-git and --anchor-branch belong together')
    anchor=LocalAnchor(a.anchor_file) if a.anchor_file else GitAnchor(a.anchor_git,a.anchor_branch);k=key(a.key,a.project);base=(a.project,k,anchor)
    if a.action=='create':v=P.create(*base,document(a.limits,4096))
    elif a.action=='status':v=P.status(*base)
    elif a.action=='activate':v=P.activate(*base,a.source,key(a.source_key,a.source,a.project),a.source_head,document(a.decision,P.G.CAP),a.decision_pin,a.dest,key(a.dest_key,a.dest,a.project))
    elif a.action=='settle':v=P.settle(*base,document(a.decision,P.G.CAP),key(a.dest_key,a.project))
    elif a.action=='forfeit':v=P.forfeit(*base,a.decision_pin)
    else:v={'run-case':P.run_case,'forfeit-case':P.forfeit_case,'latest-head':P.latest_head}[a.action](*base,a.decision_pin,key(a.dest_key,a.project),a.dest_head)
    print(canonical(v).decode())
if __name__=='__main__':main()
