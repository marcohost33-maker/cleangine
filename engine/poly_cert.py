"""Exact region-dependent polynomial witness verifier, A6 profile.
For all z in B: ||(zI-A)v(z)||² <= eps²||v(z)||² and ||v(z)||²>0.
Optional rational real orthogonal basis, independently checked. No floating point.
"""
from cg_contract import *
from math import isqrt,comb
from functools import lru_cache
Z=(F(0),F(0)); O=(F(1),F(0)); SCALE=10**12

def add(a,b):return (a[0]+b[0],a[1]+b[1])
def neg(a):return (-a[0],-a[1])
def mul(a,b):return (a[0]*b[0]-a[1]*b[1],a[0]*b[1]+a[1]*b[0])
def norm(a):return a[0]**2+a[1]**2
def sm(a,t):return (a[0]*t,a[1]*t)
def cs(xs):
    r=i=F(0)
    for a,b in xs:r+=a;i+=b
    return r,i

def sqrt_bounds(x):
    need(x>=0,'NEGATIVE_RADICAND');k=isqrt((x.numerator*SCALE*SCALE)//x.denominator);a=F(k,SCALE)
    return a,a if a*a==x else F(k+1,SCALE)

def trim(p):
    p=list(p)
    while len(p)>1 and p[-1]==Z:p.pop()
    return tuple(p)

def product(p,q):
    out=[Z]*(len(p)+len(q)-1)
    for i,a in enumerate(p):
        for j,b in enumerate(q):out[i+j]=add(out[i+j],mul(a,b))
    return trim(out)

def factor_poly(lead,roots):
    p=(lead,)
    for r in roots:p=product(p,(neg(r),O))
    return p

def dist2(b,r):
    return sum(max(l-x,x-h,F(0))**2 for l,h,x in zip(b[::2],b[1::2],r)),sum(max((l-x)**2,(h-x)**2) for l,h,x in zip(b[::2],b[1::2],r))

def parse_poly(p,n):
    need(type(p) is list and 1<=len(p)<=n+1,'POLY_SIZE');v=tuple(cpair(x,256) for x in p);need(v==trim(v),'POLY_TRAILING_ZERO');return v

def read_factor(f,p,n):
    if f is None:return None
    need(type(f) is list and len(f)==len(p)-1 and len(f)<=n,'FACTOR_SIZE');r=tuple(cpair(x,256) for x in f)
    need(factor_poly(p[-1],r)==p,'FACTOR_MISMATCH');return r

def bounds(p,roots,b):
    if roots is not None:
        lo=hi=norm(p[-1])
        for r in roots:
            a,c=dist2(b,r);lo*=a;hi*=c
        return lo,hi
    # Exact Taylor expansion about rectangle centre, enclosing in a disc.
    c=((b[0]+b[1])/2,(b[2]+b[3])/2);rr=sqrt_bounds(((b[1]-b[0])**2+(b[3]-b[2])**2)/4)[1]
    powers=[O]
    for k in range(1,len(p)):powers.append(mul(powers[-1],c))
    t=[cs(sm(mul(p[j],powers[j-k]),comb(j,k)) for j in range(k,len(p))) for k in range(len(p))]
    a,h=sqrt_bounds(norm(t[0]));err=sum(sqrt_bounds(norm(v))[1]*rr**k for k,v in enumerate(t) if k)
    return max(F(0),a-err)**2,(h+err)**2

def basis(q,raw):
    n=q.n
    if raw is None:return q.a
    need(type(raw) is list and len(raw)==n and all(type(row) is list and len(row)==n for row in raw),'BASIS_SHAPE')
    U=tuple(tuple(rat(x,256) for x in row) for row in raw)
    need(all(sum(U[k][i]*U[k][j] for k in range(n))==int(i==j) for i in range(n) for j in range(n)),'BASIS_NOT_ORTHOGONAL')
    AU=[[cs(sm(q.a[i][k],U[k][j]) for k in range(n)) for j in range(n)] for i in range(n)]
    return tuple(tuple(cs(sm(AU[k][j],U[k][i]) for k in range(n)) for j in range(n)) for i in range(n))

def residual(A,v):
    n=len(A);d=max(map(len,v));out=[]
    for i in range(n):
        out.append(trim([add(v[i][k-1] if 0<k<=len(v[i]) else Z,neg(cs(mul(A[i][j],v[j][k]) for j in range(n) if k<len(v[j])))) for k in range(d+1)]))
    return tuple(out)

@lru_cache(maxsize=64)
def _prepared(q,raw):
    o=load(raw,MAX_CERT);keys(o,'basis vector vector_roots residual_roots');A=basis(q,o['basis']);n=q.n
    for k in ('vector','vector_roots','residual_roots'):need(type(o[k]) is list and len(o[k])==n,'POLY_VECTOR_SHAPE')
    v=tuple(parse_poly(p,n-1) for p in o['vector']);r=residual(A,v)
    vf=tuple(read_factor(f,p,n) for f,p in zip(o['vector_roots'],v));rf=tuple(read_factor(f,p,n) for f,p in zip(o['residual_roots'],r))
    return v,r,vf,rf

def prove(q,b,o):
    v,r,vf,rf=_prepared(q,canonical(o));lo=sum(bounds(p,f,b)[0] for p,f in zip(v,vf));hi=sum(bounds(p,f,b)[1] for p,f in zip(r,rf));return lo>0 and hi<=q.eps*q.eps*lo
