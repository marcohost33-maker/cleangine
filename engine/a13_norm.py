"""Exact structured norm bounds, candidate worker only; per-worker bounded caches."""
from cg_contract import F,need
from a12_poly import Engine,bits
from functools import lru_cache
from math import isqrt
import poly_cert as P

class NormEngine(Engine):
    def __init__(self,m):
        super().__init__(m,'python')
        self.dist=lru_cache(maxsize=1024)(P.dist2)
        self.geometry=lru_cache(maxsize=256)(self._geometry)
        self.coefficients=lru_cache(maxsize=512)(self._coefficients)
        self.bounds=lru_cache(maxsize=2048)(self._bounds)
        self.factor_calls=0;self.taylor_calls=0
    def square_root(self,n,d):
        need(n>=0 and d>0,'NORM_RADICAND')
        x=self.mul(self.mul(n,P.SCALE),P.SCALE);self.m.charge(max(bits(x),bits(d)));k=isqrt(x//d)
        a=F(k,P.SCALE)
        return a,a if self.mul(self.mul(k,k),d)==x else F(self.add(k,1),P.SCALE)
    def _geometry(self,b):
        c=((b[0]+b[1])/2,(b[2]+b[3])/2)
        w=((b[1]-b[0])**2+(b[3]-b[2])**2)/4
        rr=self.square_root(w.numerator,w.denominator)[1]
        rows,d=self.clear((c,));return rows[0],d,rr
    def _coefficients(self,p):
        rows,d=self.clear(p);return rows,d
    def _bounds(self,p,roots,b):
        if roots is not None:
            self.factor_calls+=1
            lo=hi=P.norm(p[-1])
            if not lo:return lo,hi
            for r in roots:
                a,c=self.dist(b,r);lo*=a;hi*=c
            return lo,hi
        self.taylor_calls+=1
        if len(p)==1:
            x=P.norm(p[0]);a,h=self.square_root(x.numerator,x.denominator);return a*a,h*h
        (cr,ci),dc,rr=self.geometry(b);co,dp=self.coefficients(p)
        # q represents the polynomial in w with denominator dp*dc**step.
        q=[co[-1]];scale=1
        for ar,ai in reversed(co[:-1]):
            scale=self.mul(scale,dc);out=[]
            for k in range(len(q)+1):
                x,y=q[k] if k<len(q) else (0,0)
                r=self.add(self.mul(cr,x),-self.mul(ci,y));i=self.add(self.mul(cr,y),self.mul(ci,x))
                if k:
                    u,v=q[k-1];r=self.add(r,self.mul(dc,u));i=self.add(i,self.mul(dc,v))
                else:r=self.add(r,self.mul(ar,scale));i=self.add(i,self.mul(ai,scale))
                out.append((r,i))
            q=out
        den=self.mul(dp,scale);den2=self.mul(den,den)
        mags=[self.square_root(self.add(self.mul(x,x),self.mul(y,y)),den2) for x,y in q]
        a,h=mags[0];err=F(0);power=rr
        for k,(_,upper) in enumerate(mags[1:],1):
            if upper:err+=upper*power
            if k<len(mags)-1:power*=rr
        return max(F(0),a-err)**2,(h+err)**2
    def stats(self):
        return {'factor_calls':self.factor_calls,'taylor_calls':self.taylor_calls,'cache_hits':self.bounds.cache_info().hits,'cache_misses':self.bounds.cache_info().misses,'distance_hits':self.dist.cache_info().hits,'distance_misses':self.dist.cache_info().misses}

def install(m):
    e=NormEngine(m);P.bounds=e.bounds;return e
