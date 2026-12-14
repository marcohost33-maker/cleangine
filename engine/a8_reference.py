"""Independent exact real polynomial Horner/convolution and Bernstein conversion."""
from cg_contract import *
from math import comb
from functools import lru_cache
import poly_cert as P

def plus(a,b,s=1):
    c=dict(a)
    for k,v in b.items():c[k]=c.get(k,F(0))+s*v
    return {k:v for k,v in c.items() if v}
def times(a,b):
    c={}
    for (i,j),v in a.items():
        for (k,l),w in b.items():c[i+k,j+l]=c.get((i+k,j+l),F(0))+v*w
    return {k:v for k,v in c.items() if v}
def zmul(p):
    a,b=p;x={(1,0):F(1)};y={(0,1):F(1)}
    return plus(times(x,a),times(y,b),-1),plus(times(y,a),times(x,b))
def norm(p):return plus(times(p[0],p[0]),times(p[1],p[1]))
@lru_cache(maxsize=32)
def power(q,raw):
    o=load(raw,MAX_CERT);P._prepared(q,raw);A=P.basis(q,o['basis']);v=[]
    for poly in o['vector']:
        r,i={},{}
        for a in reversed(poly):
            r,i=zmul((r,i));x,y=cpair(a,256);r=plus(r,{(0,0):x});i=plus(i,{(0,0):y})
        v.append((r,i))
    m={}
    for j in range(q.n):
        m=plus(m,norm(v[j]),q.eps**2);r,i=zmul(v[j])
        for (ar,ai),(vr,vi) in zip(A[j],v):
            r=plus(plus(r,vr,-ar),vi,ai);i=plus(plus(i,vr,-ai),vi,-ar)
        m=plus(m,norm((r,i)),-1)
    return tuple(sorted(m.items()))
@lru_cache(maxsize=128)
def trans(m,lo,hi):
    w=hi-lo
    return tuple(tuple(sum(F(comb(i,j)*comb(k,j),comb(m,j))*lo**(i-j)*w**j for j in range(min(i,k)+1)) for i in range(m+1)) for k in range(m+1))
def controls(q,b,p):
    need(q.domain[0]<=b[0]<b[1]<=q.domain[1] and q.domain[2]<=b[2]<b[3]<=q.domain[3],'BOX_RANGE');raw=canonical(p);v,r,_,_=P._prepared(q,raw);m=2*max(len(x)-1 for x in v+r);tx,ty=trans(m,*b[:2]),trans(m,*b[2:]);mid=[[F(0)]*(m+1) for _ in range(m+1)]
    for (i,j),v in power(q,raw):
        for k in range(m+1):mid[k][j]+=tx[k][i]*v
    return tuple(tuple(sum(mid[k][j]*ty[h][j] for j in range(m+1) if mid[k][j]) for h in range(m+1)) for k in range(m+1))
def prove(q,b,p):return all(x>0 for row in controls(q,b,p) for x in row)
