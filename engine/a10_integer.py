"""Meter selected integer kernels; exact arithmetic, conservative prechecks."""
from functools import lru_cache
from math import gcd
from fractions import Fraction as F

def install(m):
    import cg_verify as V, coupled_bernstein as B
    def bits(x):return abs(x).bit_length()
    def mul(a,b):m.charge(bits(a)+bits(b));return a*b
    def add(a,b):m.charge(max(bits(a),bits(b))+1);return a+b
    def sub(a,b):m.charge(max(bits(a),bits(b))+1);return a-b
    def div(a,b):m.charge(max(bits(a),bits(b)));return divmod(a,b)
    def lcm(*xs):
        t=1
        for x in xs:
            m.charge(max(bits(t),bits(x)));g=gcd(t,x)
            t=abs(mul(div(t,g)[0],x)) if g else 0
        return t
    def dot(a,b):
        s=0
        for x,y in zip(a,b):s=add(s,mul(x,y))
        return s
    def positive(h):
        d=lcm(*(x.denominator for row in h for x in row));a=[[int(d*x) for x in row] for row in h];n=len(a);prev=1
        for k in range(n):
            p=a[k][k]
            if p<=0:return False
            for i in range(k+1,n):
                for j in range(i,n):
                    v,r=div(sub(mul(p,a[i][j]),mul(a[i][k],a[k][j])),prev);V.need(r==0,'BAREISS_DIVISION');a[i][j]=a[j][i]=v
            prev=p
        return True
    @lru_cache(maxsize=128)
    def real_gram(q,z):
        mat=V.real_matrix(q,z);n=2*q.n;d=lcm(*(x.denominator for row in mat for x in row));mi=[[int(x*d) for x in row] for row in mat];cols=list(zip(*mi));h=[[F(0)]*n for _ in range(n)];dd=mul(d,d)
        for i in range(n):
            for j in range(i,n):h[i][j]=h[j][i]=F(dot(cols[i],cols[j]),dd)-(q.eps**2 if i==j else 0)
        return tuple(tuple(row) for row in h)
    def half(seq,right):
        a=list(seq);n=len(a)-1;edge=[]
        for k in range(n+1):
            x=a[-1] if right else a[0];m.charge(bits(x)+n-k);edge.append(x<<(n-k));a=[add(x,y) for x,y in zip(a,a[1:])]
        return tuple(reversed(edge)) if right else tuple(edge)
    V.positive=positive;V._real_gram=real_gram;V.lcm=lcm;B.lcm=lcm;B.half=half
    return {'positive':positive,'real_gram':real_gram,'half':half,'lcm':lcm}
