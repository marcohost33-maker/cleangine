"""Local full-authority backup/activation roundtrips; no speedup inference."""
import os, tempfile, shutil, time, statistics, json, platform, sqlite3
from pathlib import Path
import a16d_recovery as D
from test_a16d import K,CLAIM,T,COMPUTE,A,LIMIT,ARGS
X=D.X

def run():
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    rows=[];example=None
    with tempfile.TemporaryDirectory() as t:
        d=Path(t);base=d/'base';z=X.init(base,K,CLAIM,T)
        for epochs in (0,1,2):
            if epochs:
                z=X.reserve(base,K,z['head'],'compute',COMPUTE);z=X.perform(base,K,z['head']);z=X.reserve(base,K,z['head'],'replay',{'profile':A,'seconds':20});z=X.perform(base,K,z['head']);z=X.status(base,K,z['head'])
            for i in range(3):
                with tempfile.TemporaryDirectory(dir=d) as u:
                    p=Path(u);active=p/'active';shutil.copyfile(base,active);reg=p/'register';b=p/'backup';rest=p/'restored';v=D.enroll(reg,K,active,z['head'],LIMIT)
                    t0=time.perf_counter_ns();v=D.recovery(reg,K,v['register_head'],'backup',b,A,20);t1=time.perf_counter_ns();D.need('error' not in v,'BENCH_BACKUP');r=v['receipt'];v=D.recovery(reg,K,v['register_head'],'activate',rest,A,20,source=b,expected_sha=r['database_sha256']);t2=time.perf_counter_ns();D.need('error' not in v,'BENCH_ACTIVATE');D.need(r['authority']==v['receipt']['authority']==z and D.digest(b)==D.digest(rest),'BENCH_EQUALITY');rows.append(dict(epochs=epochs,repeat=i,backup_ms=(t1-t0)/1e6,activate_ms=(t2-t1)/1e6,bytes=b.stat().st_size,exact_bytes=True,outer_reserved=z['reserved'],inner_reserved=z['inner_reserved'],recovery_reserved=v['reserved'],math=r['math']))
                    if epochs==2 and i==2:
                        before=X.status(active,K,z['head']);v2=D.operate(reg,K,v['register_head'],'reserve',ARGS);v3=D.operate(reg,K,v2['register_head'],'perform');D.need(v3['authority']['status']=='COMMITTED','CONTINUATION');D.need(X.status(active,K,z['head'])==before,'OLD_CHANGED');example={'before':z,'backup':r,'activated':v,'continued':v3,'old_unchanged':True,'scope':'TEST_KEY_ONLY; temporary paths no longer exist'}
    report={'python':platform.python_version(),'sqlite':sqlite3.sqlite_version,'cpu_affinity':sorted(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,'rows':rows,'summary':[{ 'epochs':e, 'pairs':sum(r['epochs']==e for r in rows), 'backup_median_ms':statistics.median(r['backup_ms'] for r in rows if r['epochs']==e),'activate_median_ms':statistics.median(r['activate_ms'] for r in rows if r['epochs']==e)} for e in (0,1,2)]}
    Path('A16d_MEASUREMENTS.json').write_text(json.dumps(report,indent=2)+'\n');Path('A16d_example.json').write_text(json.dumps(example,indent=2)+'\n');print(json.dumps(report['summary'],indent=2))
if __name__=='__main__':run()
