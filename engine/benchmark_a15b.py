"""Paired complete CLI replay cost on real A15 four-epoch example prefixes."""
import sys,os,time,tempfile,subprocess,json,copy
from pathlib import Path
from cg_contract import load,read,canonical,MAX_INPUT,need
import a15_job as J
ROOT=Path(__file__).resolve().parent

def run(n,reps):
    cpu=min(os.sched_getaffinity(0));os.sched_setaffinity(0,{cpu});claim=ROOT/'examples/companion-4.json';base=load(read(ROOT/'a15_examples/job.json',J.LIMIT),J.LIMIT)
    with tempfile.TemporaryDirectory() as d:
        s=copy.deepcopy(base);s['events']=s['events'][:n];job=Path(d)/'job';J.save(job,s)
        cmds={'legacy':[sys.executable,'-ESsB',str(ROOT/'a15_job.py'),str(claim),str(job),'--inspect','--replay'],'bounded':[sys.executable,'-ESsB',str(ROOT/'a15b_replay.py'),str(claim),str(job),'--expected-job',s['digest']]}
        for i in range(reps):
            row={'epochs':n,'repeat':i,'cpu':cpu,'job_sha256':s['digest']};out={}
            for mode in (('legacy','bounded') if i%2==0 else ('bounded','legacy')):
                t=time.perf_counter_ns();p=subprocess.run(cmds[mode],capture_output=True,timeout=30,check=True);row[mode+'_ms']=(time.perf_counter_ns()-t)/1e6;out[mode]=json.loads(p.stdout)
            old,new=out['legacy'],out['bounded']['result'];need(all(old[k]==new[k] for k in old if k!='inspection_scope'),'BENCHMARK_RESULT_MISMATCH');need(new['committed_replayed']==n,'REPLAY_COUNT');row.update(match=True,worker_usage=out['bounded']['worker_usage'],supervisor_usage=out['bounded']['supervisor_usage'],meter=out['bounded']['meter']);print(json.dumps(row),flush=True)
if __name__=='__main__':run(int(sys.argv[1]),int(sys.argv[2]))
