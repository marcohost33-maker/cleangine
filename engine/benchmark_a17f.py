"""Paired complete local workflows, identical plan, fresh sessions, alternating order."""
import json, os, statistics, tempfile,time,platform
from pathlib import Path
import a17f_resume as F

def run(root,p,mode):
 k=b'b'*32;t=time.perf_counter_ns();v=F.W.init(root,k,p);v=F.W.reserve(root,k,v['head']);h=v['head']
 if mode=='A17d':v=F.W.perform(root,k,h)
 else:
  v=F.start(root,k,h)
  while v['next']!='FINALIZE':v=F.step(root,k,h,v['session_pin'],v['next'])
  v=F.finalize(root,k,h,v['session_pin'])
 elapsed=(time.perf_counter_ns()-t)/1e6
 if v['events'][0]['status']!='COMPLETE':raise RuntimeError('case incomplete')
 r=F.Transfer.inspect_workspace(root,k,v['head']);return dict(ms=elapsed,cert=r['sources'][0]['certificate_digest'],interval=r['result']['rows'][0]['raw'],reserved=v['reserved'])

def main():
 cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu});rows=[]
 with tempfile.TemporaryDirectory() as d:
  for i,name in enumerate(['diagonal','companion-4','diagonal','companion-4','diagonal']):
   p=F.S.plan([(name,F.B.template(name))],['1/2'],2,9);r={}
   for mode in (('A17d','A17f') if i%2==0 else ('A17f','A17d')):r[mode]=run(Path(d)/f'{i}-{mode}',p,mode)
   a,b=r['A17d'],r['A17f'];same=all(a[k]==b[k] for k in ('cert','interval','reserved'))
   if not same:raise RuntimeError('paired mismatch')
   rows.append(dict(model=name,**r,equal=same,ratio=b['ms']/a['ms']))
 out=dict(schema='cg-a17f-benchmark-v1',python=platform.python_version(),cpu=cpu,scope='full case init/reserve/compute/query/finalize; read-only comparison outside timer; no GUI or operator time',pairs=rows,median_a17d_ms=statistics.median(r['A17d']['ms'] for r in rows),median_a17f_ms=statistics.median(r['A17f']['ms'] for r in rows),median_paired_ratio=statistics.median(r['ratio'] for r in rows));Path('A17f_MEASUREMENTS.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='pairs'}))
if __name__=='__main__':main()
