"""Exact independent 2x2 reference lane. No R30 imports, no float decisions."""
from fractions import Fraction as F
from functools import lru_cache
from dataclasses import dataclass
import re

class Invalid(ValueError): pass

def require(ok, reason):
    if not ok: raise Invalid(reason)

def rat(s):
    require(type(s) is str and len(s)<=128 and re.fullmatch(r'-?(0|[1-9][0-9]*)(/[1-9][0-9]*)?',s) is not None,'RATIONAL_SYNTAX')
    x=F(s); require(str(x)==s,'RATIONAL_NONCANONICAL'); return x

def integer(x,lo,hi):
    require(type(x) is int and lo<=x<=hi,'INTEGER_RANGE');return x

def box(b):
    require(type(b) in (list,tuple) and len(b)==4,'BOX_SHAPE')
    b=tuple(rat(x) for x in b);require(b[0]<b[1] and b[2]<b[3],'BOX_ORDER');return b

def area(b):return (b[1]-b[0])*(b[3]-b[2])
def split(b,axis):
    i=axis*2;mid=(b[i]+b[i+1])/2;left=list(b);right=list(b);left[i+1]=mid;right[i]=mid;return tuple(left),tuple(right)

def corners(b):return ((x,y) for x in b[:2] for y in b[2:])

def distance_extrema(b,c):
    lo=sum(max(l-z,z-h,F(0))**2 for l,h,z in ((b[0],b[1],c[0]),(b[2],b[3],c[1])))
    hi=sum(max(abs(l-z),abs(h-z))**2 for l,h,z in ((b[0],b[1],c[0]),(b[2],b[3],c[1])))
    return lo,hi

@dataclass(frozen=True)
class C:
    r:F=F(0);i:F=F(0)
    def __add__(a,b):return C(a.r+b.r,a.i+b.i)
    def __neg__(a):return C(-a.r,-a.i)
    def __sub__(a,b):return a+-b
    def __mul__(a,b):return C(a.r*b.r-a.i*b.i,a.r*b.i+a.i*b.r)
    def conj(a):return C(a.r,-a.i)
    def abs2(a):return a.r*a.r+a.i*a.i
    def divreal(a,d):return C(a.r/d,a.i/d)

def parse_c(v):
    require(type(v) is list and len(v)==2,'COMPLEX_SHAPE');return C(rat(v[0]),rat(v[1]))

@dataclass(frozen=True)
class Claim:
    a:tuple;domain:tuple;eps:F

def parse_claim(obj):
    require(type(obj) is dict and set(obj)=={'matrix','domain','epsilon'},'CLAIM_FIELDS')
    m=obj['matrix'];require(type(m) is list and len(m)==2 and all(type(r) is list and len(r)==2 for r in m),'MATRIX_SHAPE')
    e=rat(obj['epsilon']);require(e>=0,'EPSILON_NEGATIVE')
    return Claim(tuple(tuple(parse_c(x) for x in r) for r in m),box(obj['domain']),e)

def gram(q,z):
    a=q.a;m00=z-a[0][0];m01=-a[0][1];m10=-a[1][0];m11=z-a[1][1]
    return m00.abs2()+m10.abs2()-q.eps**2,m01.abs2()+m11.abs2()-q.eps**2,m00.conj()*m01+m10.conj()*m11

def pd(h,shift=F(0)):
    a,b,c=h;a-=shift;b-=shift
    return a>0 and a*b>c.abs2()

def point_inside(q,z):return not pd(gram(q,C(*z)))

def jordan_relation(q):
    a=q.a
    if a[0][0]!=a[1][1]:return None
    if a[0][1].abs2() and a[1][0].abs2():return None
    return (a[0][0].r,a[0][0].i), a[0][1].abs2()+a[1][0].abs2()

def disk_le(t,e,b2):
    # Compare t <= e^2 + e*sqrt(b2), avoiding irrational sqrt.
    d=t-e*e;return d<=0 or d*d<=e*e*b2

def jordan_tag(q,b):
    j=jordan_relation(q);require(j is not None,'NOT_JORDAN')
    c,b2=j;lo,hi=distance_extrema(b,c)
    return 'INSIDE' if disk_le(hi,q.eps,b2) else 'OUTSIDE' if not disk_le(lo,q.eps,b2) else 'UNKNOWN'

def witness(q,b):
    z=C((b[0]+b[1])/2,(b[2]+b[3])/2);a,d,c=gram(q,z)
    if a<=0:return C(F(1)),C()
    if d<=0:return C(),C(F(1))
    if a*d<=c.abs2():return (-c).divreal(a),C(F(1))
    return None

def vector_ok(q,b,v):
    if v is None:return False
    x,y=v
    if x.abs2()+y.abs2()==0:return False
    for z in corners(b):
        a,d,c=gram(q,C(*z)); value=a*x.abs2()+d*y.abs2()+2*(x.conj()*c*y).r
        if value>0:return False
    return True

def affine_out(q,b):
    s=((b[1]-b[0])**2+(b[3]-b[2])**2)/4
    return all(pd(gram(q,C(*z)),s) for z in corners(b))

def classify(q,b):
    if jordan_relation(q) is not None:return jordan_tag(q,b)
    if vector_ok(q,b,witness(q,b)):return 'INSIDE'
    if affine_out(q,b):return 'OUTSIDE'
    return 'UNKNOWN'

def prune(vals):
    best=None;out=[]
    for n,u in sorted(vals.items()):
        if best is None or u<best:out.append((n,u));best=u
    return tuple(out)

def optimize(q,depth,budget):
    integer(depth,0,6);integer(budget,1,128)
    @lru_cache(None)
    def rec(b,d,k):
        t=classify(q,b);vals={1:area(b) if t=='UNKNOWN' else F(0)}
        if d and k>1 and t=='UNKNOWN':
            for axis in (0,1):
                l,r=split(b,axis)
                for n,u in rec(l,d-1,k-1):
                    for m,v in rec(r,d-1,k-1):
                        if n+m<=k:vals[n+m]=min(vals.get(n+m,u+v),u+v)
        return prune(vals)
    return rec(q.domain,depth,budget)

def exhaustive(q,depth,budget):
    # Independent enumeration, no Pareto pruning until root. All legal outcomes.
    integer(depth,0,3);integer(budget,1,8)
    def rec(b,d):
        t=classify(q,b);out={(1,area(b) if t=='UNKNOWN' else F(0))}
        if d and t=='UNKNOWN':
            for ax in (0,1):
                l,r=split(b,ax)
                out.update((n+m,u+v) for n,u in rec(l,d-1) for m,v in rec(r,d-1) if n+m<=budget)
        return out
    values=rec(q.domain,depth)
    return tuple(sorted((n,u) for n,u in values if not any(m<=n and v<=u and (m,v)!=(n,u) for m,v in values)))
