"""Polynomial proposals via adjugate recurrence. All acceptance is exact."""
from cg_contract import *
from cg_math import C
import poly_cert as pc
from functools import lru_cache

def serial(p):return [[str(a),str(b)] for a,b in p]
def factors(p,candidates):
    # Rational roots supplied as hints only. Synthetic division, exact remainder.
    if len(p)==1:return []
    p0=p;out=[]
    for r in candidates:
        while len(p)>1:
            q=[pc.Z]*(len(p)-1);q[-1]=p[-1]
            for i in range(len(q)-2,-1,-1):q[i]=pc.add(p[i+1],pc.mul(r,q[i+1]))
            if pc.add(p[0],pc.mul(r,q[0]))!=pc.Z:break
            p=tuple(q);out.append(r)
    return serial(out) if len(p)==1 else None

@lru_cache(maxsize=32)
def candidates(q,raw_basis=None):
    raw=load(raw_basis) if raw_basis else None;n=q.n;A=pc.basis(q,raw);M=[[C(*x) for x in row] for row in A]
    B=[[C(F(i==j)) for j in range(n)] for i in range(n)];seq=[B]
    for k in range(1,n):
        T=[[sumc(M[i][l]*B[l][j] for l in range(n)) for j in range(n)] for i in range(n)];c=(-sumc(T[i][i] for i in range(n))).divreal(F(k));B=[[T[i][j]+(c if i==j else C()) for j in range(n)] for i in range(n)];seq.append(B)
    roots=list(dict.fromkeys([pc.Z]+[A[i][i] for i in range(n)]+[(F(-i),F(0)) for i in range(1,n+1)]));out=[]
    for j in range(n):
        v=tuple(pc.trim([(s[i][j].r,s[i][j].i) for s in reversed(seq)]) for i in range(n));r=pc.residual(A,v)
        # Overlong coefficients are a conservative unavailable proposal, not a math failure.
        if any(len(str(x))>256 for p in v for pair in p for x in pair):continue
        out.append({'basis':raw,'vector':[serial(p) for p in v],'vector_roots':[factors(p,roots) for p in v],'residual_roots':[factors(p,roots) for p in r]})
    return tuple(out)

def sumc(v):
    t=C()
    for a in v:t=t+a
    return t

def householder_hint(n):
    u=list(range(1,n+1));s=sum(x*x for x in u);return [[str(F(i==j)-F(2*u[i]*u[j],s)) for j in range(n)] for i in range(n)]
