"""Local API paired read benchmarks, no generation included in timing."""
import os,time,statistics,json,tempfile
from pathlib import Path
from fractions import Fraction as F
import a16_consumer as A
import a15c_store as S
from cg_contract import canonical,sha
from test_a15c import C,A as AUDIT,T,CLAIM
from test_a16 import req

def main():
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    root=Path(__file__).parent;key=os.urandom(32);records=[];outputs=[];durations=[]
    with tempfile.TemporaryDirectory() as tmp:
        for name in ('companion-4','grcar-4','diagonal'):
            p=Path(tmp)/(name+'.sqlite');cp=root/'examples'/f'{name}.json'
            if name=='grcar-4':
                from families import make
                cp=Path(tmp)/'grcar.json';cp.write_bytes(canonical(dict(make('grcar',4)['claim'],depth=6,budget=64)))
            if name=='diagonal':
                cp=Path(tmp)/'diagonal.json';cp.write_bytes(canonical({'schema':'cg-a3-claim-v1','matrix':[[['0','0']]],'domain':['-3','3','-3','3'],'epsilon':'1/2','depth':4,'budget':16,'target_unknown':'1/3'}))
            z=S.init(p,key,cp,T)
            for _ in range(2):z=S.reserve(p,key,z['head'],C,AUDIT);z=S.perform(p,key,z['head']);A.need(z['status']=='COMMITTED','DEMO_COMMIT')
            head,claim=z['head'],z['claim_sha256'];rq=req('research-engine',claim)
            for i in range(11):
                times={};result={}
                for label in (('a15c','a16') if i%2==0 else ('a16','a15c')):
                    t=time.perf_counter_ns();result[label]=S.result_view(p,key,head) if label=='a15c' else A.query(p,key,head,rq);times[label]=(time.perf_counter_ns()-t)/1e6
                old,new=result['a15c'],result['a16'];A.need(old['interval']==new['data']['interval'] and old['certificate_digest']==new['certificate_digest'] and old['unknown_fraction']==new['data']['unknown_fraction'],'BENCH_MATCH');records.append({'case':name,'iteration':i,'ms':times,'match':True})
            for c,params in [('research-engine',{}),('q-forge',{'window':['1','3','1','3']}),('liouscope',{'point':['2','2']}),('validator-engine',{}),('3d-factory',{})]:
                r=req(c,claim,params);t=time.perf_counter_ns();out=A.query(p,key,head,r);durations.append({'case':name,'consumer':c,'ms':(time.perf_counter_ns()-t)/1e6});outputs.append({'case':name,'request':json.loads(r),'response':out})
                (root/'a16_examples'/f'{name}_{c}.json').write_bytes(canonical({'request':json.loads(r),'response':out})+b'\n')
    metrics={'paired_reads':len(records),'matching':sum(r['match'] for r in records),'real_stores':3,'epochs_each':2,'adapter_calls':len(outputs),'cpu_affinity':sorted(os.sched_getaffinity(0)),'case_results':{}}
    for name in ('companion-4','grcar-4','diagonal'):
        a=[r['ms'] for r in records if r['case']==name];metrics['case_results'][name]={'pairs':len(a),'a15c_median_ms':statistics.median(r['a15c'] for r in a),'a16_median_ms':statistics.median(r['a16'] for r in a),'paired_overhead_median':statistics.median(r['a16']/r['a15c'] for r in a)}
    metrics['adapter_latency_single_observation']=durations
    (root/'A16_benchmark.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records));(root/'A16_MEASUREMENTS.json').write_text(json.dumps(metrics,indent=2)+'\n');print(json.dumps(metrics,indent=2))
if __name__=='__main__':main()
