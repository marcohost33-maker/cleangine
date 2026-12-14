"""Deterministic CPU-pinned paired timings and an actual A17d workspace study."""
import os, tempfile,time,statistics,json,random
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import a17e_transfer as E,a17e_reference as R,a17d_workspace as W,a17c_sweep as S
from cg_contract import canonical,sha,need
from test_a17e import real_plan,mat,zero
from test_a17c import EX
ROOT=Path(__file__).resolve().parent

def ms(f,*a):
    t=time.perf_counter_ns();v=f(*a);return (time.perf_counter_ns()-t)/1e6,v

def main():
    if hasattr(os,'sched_setaffinity'):cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu})
    else:cpu=None
    xs=EX['records'];pairs=[]
    for i in range(21):
        results={}
        for name,f in ([('old',S.compare),('new',E.evaluate),('reference',R.evaluate)] if i%2==0 else [('reference',R.evaluate),('new',E.evaluate),('old',S.compare)]):results[name]=ms(f,xs)
        old,new,ref=(results[k][1] for k in ('old','new','reference'))
        need({k:new[k] for k in ('rows','differences')}==ref,'DIFFERENTIAL')
        for a,b in zip(old['rows'],new['rows']):need(F(a['derived'][0])<=F(b['derived'][0])<=F(b['derived'][1])<=F(a['derived'][1]),'MONOTONE_GAIN')
        pairs.append({k+'_ms':v[0] for k,v in results.items()})
    # Designed fixture set: diagonal, rotated, rank-one, random rational matrices. Not population sample.
    rr=random.Random(1705);decisions=[]
    for n in (2,3,4,6,8):
        for k in range(16):
            a=mat([[F(rr.randrange(1,5),4)*(i==j) if k<8 else F(rr.randrange(-4,5),4) for j in range(n)] for i in range(n)]);b=zero(n);t=F(rr.randrange(2,13),4)
            fo=sum(E.abs2(v) for row in a for v in row)<=t*t
            dt,(ok,method)=ms(E.norm_leq,a,b,t);need(not fo or ok,'FROBENIUS_SOUND');decisions.append(dict(n=n,threshold=str(t),frobenius=fo,exact=ok,method=method,ms=dt))
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/'w';k=os.urandom(32);p=real_plan();v=W.init(root,k,p);timings=[];entries=[]
        for i in range(2):
            v=W.reserve(root,k,v['head']);dt,v=ms(W.perform,root,k,v['head']);need(v['events'][i]['status']=='COMPLETE','WORKSPACE_FAILED');timings.append(dt)
        dt,result=ms(E.inspect_workspace,root,k,v['head']);s,_=W.read(root,k,v['head']);entries=[W.verify_case(root,s,i,e['report_sha256'],e['register_pin'])['records'][0] for i,e in enumerate(s['events'])];old=S.compare(entries);ref=R.evaluate(entries);need({k:result['result'][k] for k in ('rows','differences')}==ref,'REAL_DIFFERENTIAL')
        out=dict(plan=p,stored_receipt_analysis=result,old_same_matrix_analysis=old,case_ms=timings,inspect_ms=dt,source_scope='SYNTHETIC_MODELS_REAL_COMPUTE; historical result after temporary workspace removal; no key exported',source_records=entries)
        (ROOT/'A17e_example.json').write_bytes(canonical(out))
    metrics=dict(cpu=cpu,pairs=pairs,median_ms={k:statistics.median(x[k+'_ms'] for x in pairs) for k in ('old','new','reference')},paired_new_over_old=statistics.median(x['new_ms']/x['old_ms'] for x in pairs),paired_reference_over_new=statistics.median(x['reference_ms']/x['new_ms'] for x in pairs),norm_decisions=decisions,norm_summary=dict(cases=len(decisions),frobenius_accepted=sum(x['frobenius'] for x in decisions),exact_accepted=sum(x['exact'] for x in decisions),methods=dict(Counter(x['method'] for x in decisions))),real_example=dict(case_ms=timings,inspect_ms=dt,old=old['rows'],new=result['result']['rows']))
    (ROOT/'A17e_MEASUREMENTS.json').write_text(json.dumps(metrics,indent=2));print(json.dumps({k:v for k,v in metrics.items() if k not in ('pairs','norm_decisions')},indent=2))
if __name__=='__main__':main()
