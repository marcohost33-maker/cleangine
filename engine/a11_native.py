"""Explicit GMP verifier kernel, no silent fallback; only trusted local binary."""
from pathlib import Path
import ctypes as C
from functools import lru_cache
from a10_arithmetic import ArithmeticLimit
from cg_contract import need
LIB=Path(__file__).resolve().parent/'native'/'libcg_gmp.so'
@lru_cache(maxsize=1)
def library():
    lib=C.CDLL(str(LIB));lib.cg_pd.argtypes=[C.c_uint,C.POINTER(C.c_char_p),C.c_uint64,C.c_uint64,C.POINTER(C.c_uint64),C.POINTER(C.c_uint64)];lib.cg_pd.restype=C.c_int
    lib.cg_gmp_version.restype=C.c_char_p;return lib

def positive_integer(a,m):
    n=len(a);need(1<=n<=16 and all(len(r)==n for r in a),'NATIVE_SHAPE')
    need(all(type(x) is int for row in a for x in row),'NATIVE_INTEGER')
    if any(abs(x).bit_length()>m.bits for row in a for x in row):raise ArithmeticLimit('ARITHMETIC_BIT_BOUND')
    values=[format(x,'x').encode('ascii') for row in a for x in row];arg=(C.c_char_p*len(values))(*values);count=C.c_uint64();peak=C.c_uint64()
    rc=library().cg_pd(n,arg,m.limit-m.count,m.bits,C.byref(count),C.byref(peak));m.count+=count.value;m.peak_bound=max(m.peak_bound,peak.value)
    if rc in (0,1):return bool(rc)
    if rc==2:raise ArithmeticLimit('ARITHMETIC_OP_LIMIT')
    if rc==3:raise ArithmeticLimit('ARITHMETIC_BIT_BOUND')
    raise ValueError('NATIVE_BAREISS_DIVISION' if rc==5 else 'NATIVE_CONTRACT')

def install(m):
    import cg_verify as V
    library() # missing native dependency is a hard error
    def positive(h):
        n=len(h);need(1<=n<=16 and all(len(r)==n for r in h),'NATIVE_SHAPE')
        d=V.lcm(*(x.denominator for row in h for x in row));a=[[int(d*x) for x in row] for row in h]
        positive.calls+=1
        return positive_integer(a,m)
    positive.calls=0
    V.positive=positive
    return positive

def flint_positive_integer(a):
    """Optional independent Sylvester reference, NOT part of A10 metering."""
    n=len(a);need(1<=n<=16 and all(len(r)==n for r in a),'FLINT_SHAPE');need(all(type(x) is int for r in a for x in r),'FLINT_INTEGER');need(all(a[i][j]==a[j][i] for i in range(n) for j in range(i)),'FLINT_SYMMETRY')
    from flint import fmpz_mat
    return all(fmpz_mat([r[:k] for r in a[:k]]).det()>0 for k in range(1,n+1))
