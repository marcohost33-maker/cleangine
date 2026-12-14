"""Exact row-counting oracle for the clipped Jordan disk, no float decisions."""
from fractions import Fraction as F
from bisect import bisect_right
from functools import lru_cache
import json, time

def atan_bounds(x,n=40):
    if not 0<x<1 or n<1:raise ValueError('ATAN_DOMAIN')
    s=sum((-1)**i*x**(2*i+1)/ (2*i+1) for i in range(n))
    t=s+(-1)**n*x**(2*n+1)/(2*n+1)
    return min(s,t),max(s,t)

def analytic():
    a,b=atan_bounds(F(1,5));c,d=atan_bounds(F(1,239));p=(16*a-4*d,16*b-4*c)
    a,b=atan_bounds(F(1,4));seg=(F(17,4)*a-1,F(17,4)*b-1)
    disk=tuple(F(17,4)*x for x in p)
    return (disk[0]-seg[1],disk[1]-seg[0]),disk,seg

def grid(k):
    if type(k) is not int or not 0<=k<=16:raise ValueError('GRID_LEVEL')
    n=2**k
    def ext(a,b):return (0 if a<=0<=b else min(a*a,b*b),max(a*a,b*b))
    x=[ext(-2*n+6*i,-2*n+6*(i+1)) for i in range(n)]
    near=sorted(a for a,b in x);far=sorted(b for a,b in x)
    inside=possible=0
    for j in range(n):
        lo,hi=ext(-3*n+6*j,-3*n+6*(j+1));t=17*n*n//4
        inside+=bisect_right(far,t-hi);possible+=bisect_right(near,t-lo)
    cell=F(36,n*n)
    return {'k':k,'depth':2*k,'cells':n*n,'inside':inside,'outside':n*n-possible,'unknown':possible-inside,'lower':str(inside*cell),'upper':str(possible*cell),'unknown_fraction':str(F(possible-inside,n*n))}

def run():
    a,d,s=analytic();rows=[]
    for k in range(14):
        t=time.perf_counter();r=grid(k);l,u=F(r['lower']),F(r['upper']);r.update(clipped_in=l<=a[0]<=a[1]<=u,full_disk_excluded=d[0]>u or d[1]<l,seconds=time.perf_counter()-t);rows.append(r)
    return {'analytic_bounds':[str(x) for x in a],'disk_bounds':[str(x) for x in d],'segment_bounds':[str(x) for x in s],'rows':rows}
if __name__=='__main__':print(json.dumps(run(),indent=2))
