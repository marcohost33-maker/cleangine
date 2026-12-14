"""Scoped exact arithmetic meter for a fresh, trusted Python worker.
Counts selected Fraction method invocations, not all arithmetic or CPU instructions.
Conservative pre-operation cross-product bounds; exact values are not rounded.
"""
from fractions import Fraction
from contextlib import contextmanager
import re
class ArithmeticLimit(ValueError): pass
class Meter:
    def __init__(self,ops,bits):
        if type(ops) is not int or not 1<=ops<=20_000_000 or type(bits) is not int or not 64<=bits<=32768:raise ValueError('ARITHMETIC_PROFILE')
        self.limit=ops;self.bits=bits;self.count=0;self.peak_bound=0
    def charge(self,bound):
        if self.count>=self.limit:raise ArithmeticLimit('ARITHMETIC_OP_LIMIT')
        self.count+=1;self.peak_bound=max(self.peak_bound,bound)
        if bound>self.bits:raise ArithmeticLimit('ARITHMETIC_BIT_BOUND')
    def report(self):return {'method_calls':self.count,'limit':self.limit,'bit_bound_limit':self.bits,'peak_conservative_bits':self.peak_bound,'scope':'FRACTION_AND_SELECTED_INTEGER_KERNELS'}

def pair(x):
    if isinstance(x,Fraction):return abs(x.numerator).bit_length(),x.denominator.bit_length()
    if isinstance(x,int):return abs(x).bit_length(),1
    raise ArithmeticLimit('NONEXACT_OPERAND')

def bound(name,a,b):
    p,q=pair(a)
    if name in ('__neg__','__pos__','__abs__'):return max(p,q)
    r,s=pair(b)
    if name=='__pow__':
        if not isinstance(b,int):raise ArithmeticLimit('NONINTEGER_POWER')
        return max(p,q,1)*abs(b) if b else 1
    if name in ('__mul__','__rmul__'):return max(p+r,q+s,p,q,r,s)
    if name in ('__truediv__','__rtruediv__'):return max(p+s,q+r,p,q,r,s)
    if name in ('__add__','__radd__','__sub__','__rsub__'):return max(p+s+1,q+r+1,q+s,p,q,r,s)
    return max(p+s,q+r,p,q,r,s)

@contextmanager
def guarded(meter):
    # Run only in a dedicated worker, never patch a shared application process.
    names=('__add__','__radd__','__sub__','__rsub__','__mul__','__rmul__','__truediv__','__rtruediv__','__pow__','__neg__','__pos__','__abs__','__lt__','__le__','__gt__','__ge__','__eq__')
    original={name:getattr(Fraction,name) for name in names};new=Fraction.__new__
    def make(name,fn):
        def wrapped(a,*args):
            if name=='__eq__' and not isinstance(args[0],(int,Fraction)):
                # Tuple/dict equality can compare unlike types; no numeric operation.
                return fn(a,*args)
            meter.charge(bound(name,a,args[0] if args else None));res=fn(a,*args)
            if isinstance(res,Fraction) and max(pair(res))>meter.bits:raise ArithmeticLimit('RATIONAL_RESULT_BITS')
            return res
        return wrapped
    def construct(cls,numerator=0,denominator=None,**kw):
        if kw:raise ArithmeticLimit('CONSTRUCTOR_PROFILE')
        if isinstance(numerator,str):
            if denominator is not None or not re.fullmatch(r'-?[0-9]+(?:/[0-9]+)?',numerator):raise ArithmeticLimit('NONCANONICAL_CONSTRUCTOR')
            # 4 bits per decimal digit is an upper bound; check prior to parsing.
            b=max(4*len(x.lstrip('-')) for x in numerator.split('/'))
        else:
            p,q=pair(numerator);b=max(p,q)
            if denominator is not None:
                r,s=pair(denominator);b=max(p+s,q+r,p,q,r,s)
        meter.charge(b);return new(cls,numerator,denominator)
    try:
        Fraction.__new__=staticmethod(construct)
        for name,fn in original.items():setattr(Fraction,name,make(name,fn))
        yield meter
    finally:
        Fraction.__new__=staticmethod(new)
        for name,fn in original.items():setattr(Fraction,name,fn)
