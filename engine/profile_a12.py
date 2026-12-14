"""Diagnostic profile only, not benchmark timing. Use a fresh process for each mode."""
import cProfile,pstats,sys
from families import suite
from a10_arithmetic import Meter,guarded
from a10_integer import install
from a9_search import generate
from cg_contract import canonical,sha
mode=sys.argv[1];assert mode in ('a11','a12')
o=dict(suite()[23]['claim'],depth=4,budget=16);m=Meter(20_000_000,8192)
p=cProfile.Profile();p.enable()
with guarded(m):
    install(m)
    if mode=='a12':
        from a12_poly import install as pi
        pi(m)
    c,t=generate(o,17)
p.disable();print(mode,sha(canonical(c)),m.report());pstats.Stats(p).sort_stats('cumulative').print_stats(35)
