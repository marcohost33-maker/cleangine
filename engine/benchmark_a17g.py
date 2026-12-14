"""Paired bounded prefix optimizer vs exhaustive subset enumeration and real next batch."""
import copy,itertools,json,os,platform,random,statistics,tempfile,time
from pathlib import Path
from fractions import Fraction as F
import a17g_adaptive as G
from test_a17g import cand,source,run_case,budget
from test_a17c import c,synthetic
from cg_contract import canonical,sha,need

def exhaustive(rows,profiles,b):
    scores=set();eligible=[r for r in rows if not r['already_sampled'] and F(r['unknown'])>0]
    for p in profiles:
        t=G.S.budget(p['epochs'],p['work']);limit=min(len(eligible),*(b[k]//t[k] for k in G.FIELDS))
        for n in range(1,limit+1):
            cost=tuple(t[k]*n for k in G.FIELDS)
            for sub in itertools.combinations(eligible,n):scores.add((sum((F(x['unknown']) for x in sub),F(0)),*cost))
    # For each exact cost, only the largest objective can be nondominated.
    m={}
    for a in scores:m[a[1:]]=max(a[0],m.get(a[1:],F(0)))
    scores={(v,*k) for k,v in m.items()}
    return {a for a in scores if not any(z!=a and z[0]>=a[0] and all(x<=y for x,y in zip(z[1:],a[1:])) for z in scores)}
def objective(front):return {(F(r['opportunity']),*(r['cost'][k] for k in G.FIELDS)) for r in front}
def main():
    cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu});rng=random.Random(887);pairs=[];profiles=[dict(epochs=1,work=9),dict(epochs=1,work=17),dict(epochs=2,work=9)];cs=[cand(c(str(F(i+1,16))),str(i)) for i in range(12)]
    for j in range(21):
        rows=[dict(claim_sha256=sha(canonical(x['claim'])),unknown=str(rng.randrange(1,37)),already_sampled=False) for x in cs];b=budget(8,17);r={};o={}
        for mode in ('prefix','exhaustive') if j%2==0 else ('exhaustive','prefix'):
            t=time.perf_counter_ns();o[mode]=objective(G.choose(rows,cs,b,profiles)) if mode=='prefix' else exhaustive(rows,profiles,b);r[mode]=(time.perf_counter_ns()-t)/1e6
        need(o['prefix']==o['exhaustive'],'FRONT_MISMATCH');pairs.append(dict(**r,front_size=len(o['prefix']),ratio=r['exhaustive']/r['prefix']))
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/'prior';k=b'g'*32;t=time.perf_counter_ns();v=source(root,k);base_ms=(time.perf_counter_ns()-t)/1e6;t=time.perf_counter_ns();x=G.decide(root,k,v['head'],budget(),profiles);plan_ms=(time.perf_counter_ns()-t)/1e6;dest=Path(d)/'next';nkey=b'n'*32;t=time.perf_counter_ns();v2=G.initialize(root,k,v['head'],x,x['digest'],dest,nkey);v2=run_case(dest,nkey,v2['head']);next_ms=(time.perf_counter_ns()-t)/1e6;t=time.perf_counter_ns();cv=G.compare_rounds(root,k,v['head'],dest,nkey,v2['head'],x['candidates']);compare_ms=(time.perf_counter_ns()-t)/1e6
        demo=dict(decision=x,convergence=cv,actual_reserved=v2['reserved'],actual_status=v2['events'][0]['status'],scope='synthetic models, historical pinned receipts, not fresh replay')
        Path('A17g_EXAMPLE.json').write_bytes(canonical(demo))
    result=dict(schema='cg-a17g-benchmark-v1',python=platform.python_version(),cpu=cpu,pairs=pairs,median_prefix_ms=statistics.median(x['prefix'] for x in pairs),median_exhaustive_ms=statistics.median(x['exhaustive'] for x in pairs),median_paired_speedup=statistics.median(x['ratio'] for x in pairs),scope='12 candidates, 3 uniform profiles, synthetic opportunity rows; compares full plan creation against objective-only enumeration; not solver benchmark',real=dict(prior_ms=base_ms,design_ms=plan_ms,initialize_execute_ms=next_ms,compare_ms=compare_ms,rows=cv['rows'],cost=v2['reserved']))
    Path('A17g_MEASUREMENTS.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='pairs'},indent=2))
if __name__=='__main__':main()
