"""Worker-local weighted LRU. Accounted object-size budget, not process RSS.
Counts shared referents again per occurrence; fixed overhead allowance per entry.
Only immutable exact numeric and tuple objects supported by this cache.
"""
from collections import OrderedDict,namedtuple
from fractions import Fraction
from sys import getsizeof
from a13_norm import NormEngine
import poly_cert as P

Info=namedtuple('Info','hits misses maxsize currsize')
LIMITS={'dist':(1024,512*1024),'geometry':(256,256*1024),'coefficients':(512,1024*1024),'bounds':(2048,2*1024*1024)}

def weight(x):
    if x is None or type(x) is int:return getsizeof(x)
    if type(x) is Fraction:return getsizeof(x)+getsizeof(x.numerator)+getsizeof(x.denominator)
    if type(x) is tuple:return getsizeof(x)+sum(map(weight,x))
    raise TypeError('CACHE_IMMUTABLE_EXACT_ONLY')

class WeightedLRU:
    def __init__(self,fn,maxsize,limit):
        if type(maxsize) is not int or maxsize<1 or type(limit) is not int or limit<1:raise ValueError('CACHE_LIMIT')
        self.fn=fn;self.maxsize=maxsize;self.limit=limit;self.entries=OrderedDict();self.bytes=0;self.peak=0;self.hits=0;self.misses=0;self.evictions=0;self.oversize=0
    def __call__(self,*args):
        key_size=weight(args)
        if args in self.entries:
            self.hits+=1;self.entries.move_to_end(args);return self.entries[args][0]
        self.misses+=1;value=self.fn(*args);size=key_size+weight(value)+256
        if size>self.limit:self.oversize+=1;return value
        while len(self.entries)>=self.maxsize or self.bytes+size>self.limit:
            _,(_,n)=self.entries.popitem(last=False);self.bytes-=n;self.evictions+=1
        self.entries[args]=(value,size);self.bytes+=size;self.peak=max(self.peak,self.bytes);return value
    def cache_info(self):return Info(self.hits,self.misses,self.maxsize,len(self.entries))
    def stats(self):return {'bytes':self.bytes,'peak':self.peak,'limit':self.limit,'entries':len(self.entries),'evictions':self.evictions,'oversize':self.oversize}

class BudgetNorm(NormEngine):
    def __init__(self,m):
        super().__init__(m)
        for name,fn in [('dist',P.dist2),('geometry',self._geometry),('coefficients',self._coefficients),('bounds',self._bounds)]:
            setattr(self,name,WeightedLRU(fn,*LIMITS[name]))
    def cache_stats(self):return {k:getattr(self,k).stats() for k in LIMITS}

def install(m):
    e=BudgetNorm(m);P.bounds=e.bounds;return e
