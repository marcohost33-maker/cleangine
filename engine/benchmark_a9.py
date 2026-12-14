"""Controlled comparisons; writes only new A9 benchmark artifacts."""
import time,os,json,tempfile,resource,platform,sys
from cg_contract import *
from families import suite,make
import a8_anytime as A,a8_verify as AV,a9_search as G,a9_partition as V,a9_runner as R,benchmark_a8 as BA,cg_generate,cg_verify

def clear():
    BA.clear()
    for m in (cg_generate,cg_verify):
        for f in vars(m).values():
            if hasattr(f,'cache_clear'):f.cache_clear()
def a8(o):
    clear();t=time.perf_counter_ns();c=A.generate(o,65);r=AV.verify(o,c);return {'ms':(time.perf_counter_ns()-t)/1e6,'unknown':r['unknown_fraction'],'leaves':r['leaves'],'probes':c['probes']}
def a9(o,epochs):
    p=None;steps=[];start=time.perf_counter_ns()
    for w in epochs:
        clear();t=time.perf_counter_ns();c,x=G.generate(o,w,p);r=V.verify(o,c,p);steps.append({'ms':(time.perf_counter_ns()-t)/1e6,'unknown':r['unknown_fraction'],'interval':r['interval'],'probes':x['epoch_probes_reported'],'leaves':r['leaves']});p=c
    return {'ms':(time.perf_counter_ns()-start)/1e6,'unknown':r['unknown_fraction'],'leaves':r['leaves'],'probes':sum(x['probes'] for x in steps),'steps':steps},c

def main():
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    rows=[];out=Path('proofs_a9');out.mkdir(exist_ok=True)
    if len(sys.argv)==1 and Path('A9_cases.jsonl').exists():
        rows=[json.loads(x) for x in Path('A9_cases.jsonl').read_text().splitlines()];need(len(rows)==24 and len({r['id'] for r in rows})==24,'COMPLETE_CASES')
    for i,fixture in enumerate(suite()):
        if len(sys.argv)==1 and rows:break
        if len(sys.argv)>1 and not int(sys.argv[1])<=i<int(sys.argv[2]):continue
        o=dict(fixture['claim'],depth=4,budget=16)
        if i%2:st,c=a9(o,(17,16,16,16));base=a8(o)
        else:base=a8(o);st,c=a9(o,(17,16,16,16))
        one,_=a9(o,(65,))
        rows.append({'id':fixture['id'],'claim_sha256':sha(canonical(o)),'a8':base,'a9_staged':st,'a9_one':one});(out/(fixture['id']+'.json')).write_bytes(canonical({'claim':o,'certificate':c,'receipt':V.verify(o,c)}));print(fixture['id'],base['unknown'],st['unknown'],flush=True)
        with open('A9_cases.jsonl','a') as f:f.write(json.dumps(rows[-1])+'\n');f.flush();os.fsync(f.fileno())
    if len(sys.argv)>1:return
    repeated=[];o=dict(make('companion',4)['claim'],depth=4,budget=16)
    for i in range(9):
        if i%2:st,_=a9(o,(17,16,16,16));base=a8(o)
        else:base=a8(o);st,_=a9(o,(17,16,16,16))
        repeated.append({'a8':base,'a9_staged':st})
    actual=[]
    for family,n in [('companion',4),('householder',6),('grcar',4)]:
        o=dict(make(family,n)['claim'],depth=4,budget=16);steps=[]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'claim';cp=Path(d)/'checkpoint';p.write_bytes(canonical(o));parent=None
            for w in (17,16,16,16):
                t=time.perf_counter_ns();s=R.execute(p,cp,w,30,256,15,256,parent);parent=s['certificate']['digest'];steps.append({'ms':(time.perf_counter_ns()-t)/1e6,'interval':s['receipt']['interval'],'unknown':s['receipt']['unknown_fraction'],'leaves':s['receipt']['leaves'],'probes':s['operation']['telemetry']['epoch_probes_reported'],'bytes':cp.stat().st_size,'transition':s['operation']['current_transition'],'operation':s['operation']['status']})
            (out/(f'{family}-{n}-checkpoint.json')).write_bytes(cp.read_bytes())
        actual.append({'id':f'{family}-{n}','steps':steps});print('runner',family,n,steps[-1],flush=True)
    result={'scope':'Synthetic 24 fixtures; exact same claims; no hints; fixed CPU; cold math caches; staged includes per-epoch re-verification, but first comparison in-process excludes worker and disk costs. 9 pairs single case; 12 separate real checkpoint runs include worker startup, atomic writes and verification. CPU/RSS not per epoch.','platform':platform.platform(),'python':platform.python_version(),'rows':rows,'repeat_pairs':repeated,'runner':actual,'peak_rss_self_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'peak_rss_children_kib_max':resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss}
    Path('A9_MEASUREMENTS.json').write_text(json.dumps(result,indent=2))
if __name__=='__main__':main()
