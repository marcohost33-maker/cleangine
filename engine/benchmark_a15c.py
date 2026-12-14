"""Paired two-epoch local benchmark; same claim and math profile; A15c adds final replays and database commits."""
import time, tempfile, os, json, statistics, sqlite3, sys
from pathlib import Path
import a15c_store as S
from cg_contract import canonical,load,sha
C=dict(work=17,cpu=4,seconds=15,ops=2_000_000,bits=8192,memory=256)
A=S.B.profile(cpu=10,seconds=20,ops=4_000_000)
T=dict(zip(S.FIELDS,(120,500,500,100_000_000)))
CLAIM=Path(__file__).resolve().parent/'examples/companion-4.json'

def baseline(d):
 p=d/'base.json';t=time.perf_counter_ns();z=S.J.execute(CLAIM,p,total=T,**C);z=S.B.resume(CLAIM,p,z['job_sha256'],audit_profile=A,**C);elapsed=(time.perf_counter_ns()-t)/1e6
 return elapsed,load(p.read_bytes(),S.J.LIMIT),p.stat().st_size

def candidate(d):
 p=d/'store.sqlite';k=os.urandom(32);t=time.perf_counter_ns();z=S.init(p,k,CLAIM,T)
 for _ in range(2):
  z=S.reserve(p,k,z['head'],C,A);z=S.perform(p,k,z['head']);S.need(z['status']=='COMMITTED','BENCHMARK_FAILURE')
 elapsed=(time.perf_counter_ns()-t)/1e6;export=S.export_snapshot(p,k,z['head']);return elapsed,export['job'],p.stat().st_size,z,S.result_view(p,k,z['head'])

def main():
 cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu});rows=[]
 for i in range(int(sys.argv[1]) if len(sys.argv)>1 else 5):
  with tempfile.TemporaryDirectory() as tmp:
   d=Path(tmp)
   if i%2==0:b=baseline(d);c=candidate(d)
   else:c=candidate(d);b=baseline(d)
   certs=lambda j:[canonical(e['certificate']) for e in j['events'] if e['status']=='COMMITTED']
   equal=certs(b[1])==certs(c[1]);S.need(equal,'CERTIFICATE_MISMATCH')
   row=dict(pair=i+1,order='A15b,A15c' if i%2==0 else 'A15c,A15b',baseline_ms=b[0],candidate_ms=c[0],ratio=c[0]/b[0],equal=equal,commits=len(certs(c[1])),baseline_bytes=b[2],candidate_db_bytes=c[2],interval=c[4]['interval'],reserved=c[3]['reserved']);rows.append(row);print(json.dumps(row),flush=True)
 m={'schema':'cg-a15c-benchmark-v1','case':'companion-4, two epochs, work17 each','cpu':cpu,'sqlite':sqlite3.sqlite_version,'python':sys.version,'profile':{'compute':C,'audit':A},'pairs':rows,'baseline_median_ms':statistics.median(r['baseline_ms'] for r in rows),'candidate_median_ms':statistics.median(r['candidate_ms'] for r in rows),'median_paired_ratio':statistics.median(r['ratio'] for r in rows),'equal_pairs':sum(r['equal'] for r in rows),'scope':'full local API two epochs including A15c init and durable reservations; export/result outside timing; same mathematical certificates; A15b initial A15 and A15b resume; additional post-replays in A15c; not a pure database microbenchmark'}
 Path('A15c_MEASUREMENTS.json').write_text(json.dumps(m,indent=2)+'\n')
if __name__=='__main__':main()
