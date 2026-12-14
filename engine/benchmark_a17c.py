import os,time,statistics,tempfile,json
from pathlib import Path
import a17c_sweep as S,a17c_reference as O
from cg_contract import load,need
from threading import Event
ROOT=Path(__file__).resolve().parent

def main():
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    e=load((ROOT/'A17c_example.json').read_bytes(),S.MAX_REPORT)['records'];pairs=[];runs=[]
    for i in range(31):
        a={};out={}
        for name,fn in ([('reference',O.compare),('packed',S.compare)] if i%2==0 else [('packed',S.compare),('reference',O.compare)]):
            t=time.perf_counter_ns();out[name]=fn(e);a[name]=(time.perf_counter_ns()-t)/1e6
        need(out['reference']==out['packed'],'BENCHMARK_MISMATCH');pairs.append(a)
    for i,n in enumerate(('diagonal','jordan','companion-4')):
        p=S.plan([(n,S.B.template(n))],['1/2'],1,17);out={};times={}
        with tempfile.TemporaryDirectory() as d:
            for name in (('direct','sweep') if i%2==0 else ('sweep','direct')):
                t=time.perf_counter_ns()
                if name=='direct':
                    s=S.B.Session.create(Path(d)/name,p['cases'][0]['claim'],total=S.budget(1,17));v=s.compute_and_query(17,Event());out[name]=v['response']
                else:out[name]=S.run(p,Path(d)/name)['records'][0]['response']
                times[name]=(time.perf_counter_ns()-t)/1e6
            need(out['direct']['certificate_digest']==out['sweep']['certificate_digest'] and out['direct']['data']==out['sweep']['data'],'BENCHMARK_MISMATCH');runs.append(dict(model=n,**times,same=True))
    data=dict(comparison_pairs=pairs,workflow_pairs=runs,scope='comparison includes validation, grid creation and all pair differences; workflow includes session creation, compute, query, report publication; pinned one CPU; no overall engine speedup claim',median_comparison={k:statistics.median(x[k] for x in pairs) for k in ('reference','packed')},median_paired_speedup=statistics.median(x['reference']/x['packed'] for x in pairs),median_workflow_ratio=statistics.median(x['sweep']/x['direct'] for x in runs));Path('A17c_MEASUREMENTS.json').write_text(json.dumps(data,indent=2)+'\n');print(data['median_comparison'],data['median_paired_speedup'],data['median_workflow_ratio']);print(runs)
if __name__=='__main__':main()
