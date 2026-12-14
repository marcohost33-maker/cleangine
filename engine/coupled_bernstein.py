"""A7 exact coupled margin polynomial, tensor Bernstein controls.
All controls scaled by a common positive denominator. Strict positivity
of eps^2 ||v||^2 - ||r||^2 also proves v != 0. No floating point.
"""
from cg_contract import F, canonical, need
import poly_cert as P
from math import comb,lcm
from functools import lru_cache

def conj(a):return (a[0],-a[1])

@lru_cache(maxsize=64)
def margin_power(q,raw):
    v,r,_,_=P._prepared(q,raw)
    m=2*max(len(p)-1 for p in v+r)
    # Accumulate coefficients of z^i conjugate(z)^j, including cancellation.
    mixed={}
    for polys,scale in ((v,q.eps**2),(r,-F(1))):
        for p in polys:
            for i,a in enumerate(p):
                for j,b in enumerate(p):
                    k=(i,j);mixed[k]=P.add(mixed.get(k,P.Z),P.sm(P.mul(a,conj(b)),scale))
    # z=x+iy, conj(z)=x-iy. Group by total degree.
    re=[[F(0) for _ in range(m+1)] for _ in range(m+1)]
    im=[[F(0) for _ in range(m+1)] for _ in range(m+1)]
    phases=((1,0),(0,1),(-1,0),(0,-1))
    for (i,j),a in mixed.items():
        for k in range(i+1):
            for h in range(j+1):
                x,y=i+j-k-h,k+h
                z=P.sm(P.mul(a,phases[y%4]),comb(i,k)*comb(j,h)*(-1)**h)
                re[x][y]+=z[0];im[x][y]+=z[1]
    need(not any(x for row in im for x in row),'MARGIN_NOT_REAL')
    return tuple(tuple(row) for row in re)

@lru_cache(maxsize=64)
def transform(m,l,h):
    w=h-l
    return tuple(tuple(sum(F(comb(i,j)*comb(k,j),comb(m,j))*l**(i-j)*w**j for j in range(min(i,k)+1)) for i in range(m+1)) for k in range(m+1))

@lru_cache(maxsize=64)
def root_controls(q,raw):
    p=margin_power(q,raw);m=len(p)-1;x0,x1,y0,y1=q.domain
    tx,ty=transform(m,x0,x1),transform(m,y0,y1)
    t=[[sum(tx[k][i]*p[i][j] for i in range(m-j+1) if p[i][j]) for j in range(m+1)] for k in range(m+1)]
    b=[[sum(ty[h][j]*t[k][j] for j in range(m+1) if t[k][j]) for h in range(m+1)] for k in range(m+1)]
    den=lcm(*(x.denominator for row in b for x in row))
    return tuple(tuple(int(x*den) for x in row) for row in b)

def half(seq,right):
    # de Casteljau with integer sums. Each output is scaled by 2**degree.
    a=list(seq);m=len(a)-1;edge=[]
    for k in range(m+1):
        edge.append((a[-1] if right else a[0]) << (m-k))
        a=[x+y for x,y in zip(a,a[1:])]
    return tuple(reversed(edge)) if right else tuple(edge)

def subdivide(c,axis,right):
    if axis==1:return tuple(half(row,right) for row in c)
    return tuple(zip(*(half(col,right) for col in zip(*c))))

@lru_cache(maxsize=512)
def controls(q,raw,b):
    if b==q.domain:return root_controls(q,raw)
    for ax in (0,1):
        i=2*ax;w=b[i+1]-b[i];total=q.domain[i+1]-q.domain[i]
        if w<total:
            j=(b[i]-q.domain[i])/w
            need(j.denominator==1 and (total/w).denominator==1,'NOT_DYADIC')
            right=bool(j.numerator%2);par=list(b)
            if right:par[i]-=w
            else:par[i+1]+=w
            return subdivide(controls(q,raw,tuple(par)),ax,right)
    raise ValueError('BOX_NOT_IN_DOMAIN')

def prove(q,b,proof):
    raw=canonical(proof);v,r,_,_=P._prepared(q,raw)
    # Cheap necessary centre condition, avoids expensive expansions on impossible cells.
    z=((b[0]+b[1])/2,(b[2]+b[3])/2)
    def evaluate(p):
        s=P.Z
        for a in reversed(p):s=P.add(P.mul(s,z),a)
        return P.norm(s)
    if q.eps**2*sum(map(evaluate,v))<=sum(map(evaluate,r)):return False
    return all(x>0 for row in controls(q,raw,b) for x in row)

def clear():
    for f in (margin_power,transform,root_controls,controls):f.cache_clear()
