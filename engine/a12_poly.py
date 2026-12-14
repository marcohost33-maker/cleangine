"""Exact denominator-cleared polynomial generator; independent A8 verifier unchanged."""
from cg_contract import F,need
from a10_arithmetic import ArithmeticLimit
from functools import lru_cache
from math import gcd,comb
from pathlib import Path
import ctypes as C
import coupled_bernstein as B,poly_cert as P

@lru_cache(maxsize=1)
def library():
    f=C.CDLL(str(Path(__file__).resolve().parent/'native/libcg_tensor.so')).cg_tensor
    f.argtypes=[C.c_uint,C.POINTER(C.c_char_p),C.c_void_p,C.c_size_t,C.c_uint64,C.c_uint64,C.POINTER(C.c_uint64),C.POINTER(C.c_uint64)];f.restype=C.c_int
    return f

def bits(x):return abs(x).bit_length()
class Engine:
    def __init__(self,m,mode='auto'):
        need(mode in ('auto','python','gmp'),'TENSOR_MODE');self.m=m;self.mode=mode;self.native_calls=0;self.python_calls=0
    def mul(self,a,b):self.m.charge(bits(a)+bits(b));return a*b
    def add(self,a,b):self.m.charge(max(bits(a),bits(b))+1);return a+b
    def div(self,a,b):
        self.m.charge(max(bits(a),bits(b)));x,r=divmod(a,b);need(r==0,'TENSOR_EXACT_DIV');return x
    def gcd(self,a,b):self.m.charge(max(bits(a),bits(b)));return gcd(a,b)
    def lcm(self,a,b):return self.mul(self.div(a,self.gcd(a,b)),b)
    def clear(self,rows):
        d=1
        for row in rows:
            for x in row:d=self.lcm(d,x.denominator)
        return tuple(tuple(self.mul(x.numerator,self.div(d,x.denominator)) for x in row) for row in rows),d
    def tensor(self,p,tx,ty):
        n=len(p);need(1<=n<=17 and all(len(a)==n and all(len(r)==n for r in a) for a in (p,tx,ty)),'TENSOR_SHAPE')
        need(all(type(x) is int for a in (p,tx,ty) for r in a for x in r),'TENSOR_INT')
        if any(bits(x)>self.m.bits for a in (p,tx,ty) for r in a for x in r):raise ArithmeticLimit('ARITHMETIC_BIT_BOUND')
        use_native=self.mode=='gmp' or self.mode=='auto' and n>=9
        if use_native:
            self.native_calls+=1;stride=self.m.bits//4+4;out=C.create_string_buffer(n*n*stride);vals=[format(x,'x').encode('ascii') for a in (p,tx,ty) for r in a for x in r];data=(C.c_char_p*len(vals))(*vals);count=C.c_uint64();peak=C.c_uint64()
            rc=library()(n,data,out,stride,self.m.limit-self.m.count,self.m.bits,C.byref(count),C.byref(peak));self.m.count+=count.value;self.m.peak_bound=max(self.m.peak_bound,peak.value)
            if rc in (2,3):raise ArithmeticLimit('ARITHMETIC_OP_LIMIT' if rc==2 else 'ARITHMETIC_BIT_BOUND')
            need(rc==0,'NATIVE_TENSOR_CONTRACT');raw=out.raw
            return tuple(tuple(int(raw[(k*n+h)*stride:(k*n+h+1)*stride].split(b'\0',1)[0],16) for h in range(n)) for k in range(n))
        self.python_calls+=1
        def dot(xs,ys):
            s=0
            for x,y in zip(xs,ys):
                if x and y:s=self.add(s,self.mul(x,y))
            return s
        mid=tuple(tuple(dot(row,col) for col in zip(*p)) for row in tx)
        return tuple(tuple(dot(row,col) for col in ty) for row in mid)
    def margin(self,q,raw):
        v,r,_,_=P._prepared(q,raw);m=2*max(len(p)-1 for p in v+r);rows=tuple(tuple(x for a in p for x in a) for p in v+r);ints,d=self.clear(rows);en=self.mul(q.eps.numerator,q.eps.numerator);ed=self.mul(q.eps.denominator,q.eps.denominator)
        # Upper triangle of Hermitian mixed coefficients; conjugate reflected once.
        mixed={}
        for idx,row in enumerate(ints):
            scale=en if idx<len(v) else -ed
            if scale==0:continue
            coeff=list(zip(row[::2],row[1::2]))
            for i,(a,b) in enumerate(coeff):
                if not(a or b):continue
                for j in range(i+1):
                    c,e=coeff[j]
                    if not(c or e):continue
                    re=self.mul(self.add(self.mul(a,c),self.mul(b,e)),scale)
                    im=self.mul(self.add(self.mul(b,c),-self.mul(a,e)),scale)
                    x,y=mixed.get((i,j),(0,0));mixed[i,j]=(self.add(x,re),self.add(y,im))
        out=[[0]*(m+1) for _ in range(m+1)]
        for (i,j),(a,b) in mixed.items():
            if i==j:need(b==0,'MARGIN_NOT_REAL')
            for k in range(i+1):
                for h in range(j+1):
                    y=k+h;x=i+j-y;z=(a,-b,-a,b)[y%4]
                    if not z:continue
                    t=self.mul(self.mul(comb(i,k),comb(j,h)),z)
                    if h%2:t=-t
                    if i!=j:t=self.mul(t,2)
                    out[x][y]=self.add(out[x][y],t)
        return tuple(tuple(row) for row in out),self.mul(self.mul(d,d),ed)
    def root(self,q,raw):
        p,d=self.margin(q,raw);m=len(p)-1;x,y=q.domain[:2],q.domain[2:];tx,dx=self.clear(B.transform(m,*x));ty,dy=self.clear(B.transform(m,*y));out=self.tensor(p,tx,ty);den=self.mul(self.mul(d,dx),dy)
        # Recover the same minimal common denominator as the A11 rational reference.
        g=den
        for row in out:
            for x in row:g=self.gcd(g,x)
        return tuple(tuple(self.div(x,g) for x in row) for row in out)

def install(m,mode='auto'):
    e=Engine(m,mode);B.clear();B.root_controls=lru_cache(maxsize=64)(e.root);return e
