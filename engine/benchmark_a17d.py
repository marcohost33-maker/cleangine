import tempfile,time,statistics,json,os
from pathlib import Path
import a17d_workspace as W
from cg_contract import load

def bench():
 p=W.S.plan([('d',W.B.template('diagonal'))],['1/2','1'],1,9);pairs=[]
 if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
 for i in range(5):
  with tempfile.TemporaryDirectory() as tmp:
   d=Path(tmp);k=os.urandom(32);out={}
   def old():
    t=time.perf_counter_ns();r=W.S.run(p,d/'old');return (time.perf_counter_ns()-t)/1e6,r
   def new():
    t=time.perf_counter_ns();v=W.init(d/'new',k,p)
    for _ in p['cases']:v=W.reserve(d/'new',k,v['head']);v=W.perform(d/'new',k,v['head'])
    a=W.inspect(d/'new',k,v['head']);r=[load((d/'new'/c['id']/'report.json').read_bytes(),W.S.MAX_REPORT)['records'][0] for c in p['cases']];return (time.perf_counter_ns()-t)/1e6,dict(records=r,comparison=a['comparison'])
   for f in ([old,new] if i%2==0 else [new,old]):out[f.__name__]=f()
   a,b=out['old'],out['new'];W.need(a[1]['comparison']==b[1]['comparison'],'BENCH_COMPARISON');W.need([r['response']['certificate_digest'] for r in a[1]['records']]==[r['response']['certificate_digest'] for r in b[1]['records']],'BENCH_CERTIFICATE');pairs.append(dict(old_ms=a[0],new_ms=b[0],same_certificates=2))
 return dict(pairs=pairs,median_old_ms=statistics.median(r['old_ms'] for r in pairs),median_new_ms=statistics.median(r['new_ms'] for r in pairs),median_ratio=statistics.median(r['new_ms']/r['old_ms'] for r in pairs))
if __name__=='__main__':print(json.dumps(bench(),indent=2))
