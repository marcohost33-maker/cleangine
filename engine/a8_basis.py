"""Candidate-only exact basis recovery for real rational orthogonal Jordan chains.
No external hints; return None if any hypothesis fails. Not a generic Schur solver.
"""
from cg_contract import F
from math import isqrt

def unit(v):
    d=sum(x*x for x in v)
    if not d:return None
    p,q=isqrt(d.numerator),isqrt(d.denominator)
    if p*p!=d.numerator or q*q!=d.denominator:return None
    return tuple(x/F(p,q) for x in v)
def null1(M):
    a=[list(x) for x in M];n=len(a);piv=[];r=0
    for j in range(n):
        k=next((k for k in range(r,n) if a[k][j]),None)
        if k is None:continue
        a[r],a[k]=a[k],a[r];v=a[r][j];a[r]=[x/v for x in a[r]]
        for k in range(n):
            if k!=r and a[k][j]:v=a[k][j];a[k]=[x-v*y for x,y in zip(a[k],a[r])]
        piv.append(j);r+=1
    if len(piv)!=n-1:return None
    j=next(j for j in range(n) if j not in piv);v=[F(0)]*n;v[j]=F(1)
    for i,k in enumerate(piv):v[k]=-a[i][j]
    return tuple(v)
def propose(q):
    n=q.n
    if n<3 or any(z[1] for row in q.a for z in row):return None
    a=[[z[0] for z in row] for row in q.a];alpha=sum(a[i][i] for i in range(n))/n;N=[[a[i][j]-(alpha if i==j else 0) for j in range(n)] for i in range(n)];v=null1(N)
    if v is None:return None
    v=unit(v)
    if v is None:return None
    cols=[v]
    for k in range(1,n):
        v=[sum(N[j][i]*cols[-1][j] for j in range(n)) for i in range(n)]
        for w in cols:
            d=sum(x*y for x,y in zip(v,w));v=[x-d*y for x,y in zip(v,w)]
        v=unit(v)
        if v is None:return None
        cols.append(v)
    # Restrict to a bidiagonal Jordan chain, test exact invariants.
    if not all(sum(x*y for x,y in zip(v,w))==int(i==j) for i,v in enumerate(cols) for j,w in enumerate(cols)):return None
    t=[[sum(cols[i][k]*N[k][l]*cols[j][l] for k in range(n) for l in range(n)) for j in range(n)] for i in range(n)]
    if any(t[i][j] for i in range(n) for j in range(n) if j!=i+1) or any(not t[i][i+1] for i in range(n-1)):return None
    raw=[[str(cols[j][i]) for j in range(n)] for i in range(n)]
    if any(len(x)>256 for row in raw for x in row):return None
    return raw
