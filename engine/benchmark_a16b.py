"""Measured maintenance roundtrip and paired A16 consumer query latency, synthetic local store."""
import json, os, platform, statistics, tempfile, time
from pathlib import Path
import a16b_recovery as R, a16b_query as B, a16_consumer as Q
from cg_contract import canonical,need
from test_a15c import K,C,A,T,CLAIM

def main():
    cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu});rows=[];queries=[];receipts=[]
    def timed(fn):
        t=time.perf_counter_ns();r=fn();return r,(time.perf_counter_ns()-t)/1e6
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);p=d/'store';key=d/'key';key.write_bytes(K);key.chmod(0o600);z=R.S.init(p,K,CLAIM,T)
        for ep in range(3):
            if ep:
                z=R.S.reserve(p,K,z['head'],C,A);z=R.S.perform(p,K,z['head']);need(z['status']=='COMMITTED','BENCH_COMMIT')
            for i in range(3):
                b=d/f'b{ep}-{i}';r=d/f'r{ep}-{i}';x,t1=timed(lambda:R.execute('backup',p,b,K,z['head']));y,t2=timed(lambda:R.execute('restore',b,r,K,z['head'],expected_sha=x['database_sha256']));need(R.S.status(r,K,z['head'])==z and b.read_bytes()==r.read_bytes(),'BENCH_ROUNDTRIP')
                rows.append(dict(epochs=ep,repeat=i,backup_ms=t1,restore_ms=t2,bytes=x['database_bytes'],state_equal=True,bytes_equal=True,math=x['math'],replay_cpu_us=x['replay']['worker_usage']['cpu_us'] if x['replay'] else None));receipts.append({'backup':x,'restore':y})
        raw=canonical({'schema':Q.REQUEST,'consumer':'research-engine','operation':'area_interval','claim_sha256':z['claim_sha256'],'params':{}});request=d/'request';request.write_bytes(raw)
        for i in range(9):
            f=lambda:Q.query(p,K,z['head'],raw);g=lambda:B.query(p,key,z['head'],request)
            if i%2:a,t1=timed(f);b,t2=timed(g)
            else:b,t2=timed(g);a,t1=timed(f)
            need(a==b['response'],'BENCH_QUERY');queries.append(dict(repeat=i,direct_ms=t1,bounded_ms=t2,equal=True,worker_rss_kib=b['usage']['maxrss_kib'],worker_cpu_us=b['usage']['cpu_us']))
    result={'sqlite':R.sqlite3.sqlite_version,'python':platform.python_version(),'cpu_affinity':cpu,'maintenance':rows,'query':queries,'maintenance_medians':{str(ep):{k:statistics.median(r[k] for r in rows if r['epochs']==ep) for k in ('backup_ms','restore_ms','bytes')} for ep in range(3)},'query_medians':{k:statistics.median(r[k] for r in queries) for k in ('direct_ms','bounded_ms','worker_rss_kib','worker_cpu_us')},'paired_query_overhead':statistics.median(r['bounded_ms']/r['direct_ms'] for r in queries),'scope':'Single synthetic companion-4; no power-loss test; per-call maintenance'}
    Path('A16b_MEASUREMENTS.json').write_text(json.dumps(result,indent=2)+'\n');Path('A16b_recovery_examples.json').write_text(json.dumps(receipts[-1],indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k not in ('maintenance','query')},indent=2))
if __name__=='__main__':main()
