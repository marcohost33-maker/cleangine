"""Exact auxiliary rules with explicit domain checks."""
from fractions import Fraction as F
from cg_contract import need

def disk_contained(cx,cy,r2,box,strict=False):
    need(all(type(x) in (int,F) for x in (cx,cy,r2,*box)),'EXACT_INPUT');x0,x1,y0,y1=box;need(x0<x1 and y0<y1 and r2>=0,'DOMAIN');ds=(cx-x0,x1-cx,cy-y0,y1-cy)
    return all(d>0 and d*d>r2 if strict else d>=0 and d*d>=r2 for d in ds)
def ritz_bound(residual_sq,gap,rank,n):
    need(type(rank) is int and type(n) is int and 0<=rank<=n,'RANK');need(type(residual_sq) in (int,F) and type(gap) in (int,F) and residual_sq>=0 and gap>0,'DOMAIN');return min(F(2*min(rank,n-rank)),2*F(residual_sq)/F(gap)**2)
