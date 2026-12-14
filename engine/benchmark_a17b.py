import time,tempfile,statistics,json,os
from pathlib import Path
from threading import Event
import a17_studio_core as A
import a17b_core as B

def run():
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    rows=[];plots=[]
    for name in ('diagonal','jordan','companion-4'):
        for i in range(3):
            with tempfile.TemporaryDirectory() as d:
                outcomes={}
                for k,cls in ([('A17',A.Session),('A17b',B.Session)] if i%2==0 else [('A17b',B.Session),('A17',A.Session)]):
                    s=cls.create(Path(d)/k,A.template(name));start=time.perf_counter_ns()
                    if k=='A17':s.compute();r=s.query();s.status()
                    else:r=s.compute_and_query(17,Event())['response']
                    outcomes[k]=( (time.perf_counter_ns()-start)/1e6,r)
                x,y=outcomes['A17'][1],outcomes['A17b'][1];same=x['data']==y['data'] and x['certificate_digest']==y['certificate_digest'];assert same
                rows.append(dict(model=name,repeat=i,a17_ms=outcomes['A17'][0],a17b_ms=outcomes['A17b'][0],same_certificate_and_data=same))
                if i==0:
                    o=s.claim;r=y;g=B.geometry(o,r);n=101
                    # Isolate repeated geometry preparation, not full canvas draw.
                    for j in range(n):
                        t=time.perf_counter_ns();v=A.geometry(o,r);a=time.perf_counter_ns()-t;t=time.perf_counter_ns();w=g;b=time.perf_counter_ns()-t;assert v==w;plots.append(dict(model=name,old_ns=a,cached_ns=b))
    return dict(pairs=rows,geometry_pairs=plots,median_overhead=statistics.median(x['a17b_ms']/x['a17_ms'] for x in rows),scope='full compute+query+status; separate geometry access microbenchmark; not GUI rendering')
if __name__=='__main__':
    z=run();Path('A17b_MEASUREMENTS.json').write_text(json.dumps(z,indent=2)+'\n');print('median ratio',z['median_overhead']);print('medians',[(n,statistics.median(x['a17_ms'] for x in z['pairs'] if x['model']==n),statistics.median(x['a17b_ms'] for x in z['pairs'] if x['model']==n)) for n in ('diagonal','jordan','companion-4')]);print('geometry ns',statistics.median(x['old_ns'] for x in z['geometry_pairs']),statistics.median(x['cached_ns'] for x in z['geometry_pairs']))
