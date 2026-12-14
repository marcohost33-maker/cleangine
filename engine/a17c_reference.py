"""Direct cell-by-cell oracle for A17c comparison (shared partition input validation)."""
from fractions import Fraction as F
from cg_contract import parse,area,need
import a17b_core as B
from a17c_sweep import grid,MAX_CASES
def compare(entries):
    """Propagate only mathematically justified epsilon nesting. Original responses unchanged."""
    if not entries:return dict(grid_side=0,rows=[],differences=[])
    need(len(entries)<=MAX_CASES,'CASE_COUNT');qs=[parse(x['claim']) for x in entries];need(all(q.domain==qs[0].domain for q in qs),'COMMON_DOMAIN_REQUIRED');n=2**max(q.depth for q in qs);unit=area(qs[0].domain)/(n*n);raw=[];groups={};ids=set()
    for i,(x,q) in enumerate(zip(entries,qs)):
        need(x['id'] not in ids,'CASE_ID');ids.add(x['id']);B.validate_partition(x['claim'],x['response']);g=grid(q,x['response'],n);raw.append(g);groups.setdefault(q.a,[]).append(i)
    g=[bytearray(x) for x in raw]
    for indices in groups.values():
        # Include equal epsilon in both directions; not merely adjacent sorted cases.
        for i in indices:
            for j in indices:
                if qs[j].eps<=qs[i].eps:
                    for k,v in enumerate(raw[j]):
                        if v==1:need(g[i][k]!=2,'EPSILON_NESTING_CONTRADICTION');g[i][k]=1
                if qs[j].eps>=qs[i].eps:
                    for k,v in enumerate(raw[j]):
                        if v==2:need(g[i][k]!=1,'EPSILON_NESTING_CONTRADICTION');g[i][k]=2
    rows=[];diff=[]
    for i,x in enumerate(entries):
        a=raw[i];b=g[i];lo=a.count(1)*unit;hi=(len(a)-a.count(2))*unit;L=b.count(1)*unit;U=(len(b)-b.count(2))*unit
        rows.append(dict(id=x['id'],epsilon=str(qs[i].eps),raw=[str(lo),str(hi)],derived=[str(L),str(U)],unknown=str(U-L),gain=str((hi-lo)-(U-L))))
        for j in range(i):
            # area(i)-area(j). Local set inclusion gives extra restrictions.
            low=high=0;same=qs[i].a==qs[j].a;ij=same and qs[i].eps<=qs[j].eps;ji=same and qs[j].eps<=qs[i].eps
            for a,b in zip(g[i],g[j]):
                ai=(1,) if a==1 else (0,) if a==2 else (0,1);bj=(1,) if b==1 else (0,) if b==2 else (0,1)
                vals=[x-y for x in ai for y in bj if (not ij or x<=y) and (not ji or y<=x)];need(bool(vals),'EPSILON_NESTING_CONTRADICTION');low+=min(vals);high+=max(vals)
            diff.append(dict(a=entries[j]['id'],b=x['id'],interval=[str(low*unit),str(high*unit)],meaning='AREA_B_MINUS_AREA_A',nested=same))
    return dict(grid_side=n,rows=rows,differences=diff)

