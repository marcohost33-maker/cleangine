"""Three models, three repetitions, real local workflows, no GUI/render profiler."""
import time,tempfile,json,statistics,platform,os
from pathlib import Path
from a17_studio_core import Session,template,canonical,validate_partition
from a17_viewer import render
ROOT=Path(__file__).resolve().parent

def measure(fn):
    t=time.perf_counter_ns();z=fn();return z,(time.perf_counter_ns()-t)/1e6

def run():
    rows=[]
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    for name in ('diagonal','jordan','companion-4'):
        for rep in range(3):
            with tempfile.TemporaryDirectory() as d:
                p=Path(d);o=template(name);s,a=measure(lambda:Session.create(p/'run',o));_,b=measure(s.compute);r,c=measure(s.query);h,e=measure(lambda:render(o,r));v=s.status();rows.append(dict(model=name,repeat=rep,create_ms=a,compute_ms=b,query_ms=c,html_render_ms=e,interval=r['data']['area']['interval'],unknown_fraction=r['data']['area']['unknown_fraction'],certificate=r['certificate_digest'],cells=len(r['data']['cells']),reserved=v['authority']['reserved'],html_bytes=len(h.encode())))
    summary={name:{k:statistics.median(r[k] for r in rows if r['model']==name) for k in ('create_ms','compute_ms','query_ms','html_render_ms')} for name in ('diagonal','jordan','companion-4')}
    return dict(scope='REAL_LOCAL_API_WORKFLOW_NO_GUI_TIMING_NO_SPEEDUP_CLAIM',python=platform.python_version(),platform=platform.platform(),cpu_affinity=sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,rows=rows,medians=summary)
if __name__=='__main__':
    z=run();(ROOT/'A17_MEASUREMENTS.json').write_text(json.dumps(z,indent=2)+'\n');print(json.dumps(z['medians'],indent=2))
