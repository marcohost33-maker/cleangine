"""Trusted local worker for a17g2h_run: operating-system limits first, then the engine.

Same limits, meter and arithmetic backends as the delivered generate role (a15_worker). Verification
is not done here: a17g2h_run starts the delivered worker for both verifiers."""
import resource
import sys


def main():
    mode, mem, cpu, cap, ops, bits, claim, previous, work = sys.argv[1:]
    for k, v in ((resource.RLIMIT_AS, int(mem) * 1024 ** 2), (resource.RLIMIT_CPU, int(cpu)), (resource.RLIMIT_FSIZE, int(cap)), (resource.RLIMIT_CORE, 0)):
        resource.setrlimit(k, (v, v))
    from a10_arithmetic import Meter, guarded
    m = Meter(int(ops), int(bits))
    from cg_contract import MAX_CERT, MAX_INPUT, canonical, load, read
    with guarded(m):
        from a10_integer import install as integer_install
        from a12_poly import install as poly_install
        from a15_cache import install as norm_install
        integer_install(m); poly_install(m); norm_install(m)
        import a17g2h_search as S
        o = load(read(claim, MAX_INPUT)); old = load(read(previous, MAX_CERT), MAX_CERT) if previous != '-' else None
        if mode == 'search': c, t = S.generate(o, int(work), old)
        elif mode == 'upgrade': c, t = S.upgrade(o, old)
        else: raise ValueError('MODE')
        raw = canonical({'result': {'certificate': c, 'telemetry': t}, 'arithmetic': m.report()})
    sys.stdout.buffer.write(raw); sys.stdout.buffer.flush()


if __name__ == '__main__':
    try: main()
    except Exception as e: print(type(e).__name__ + ': ' + str(e)[:500], file=sys.stderr); sys.exit(2)
