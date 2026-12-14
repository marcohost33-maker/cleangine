"""Bounded local A15 history replay and externally pinned resume (Linux).
Historical reservation accounting is unchanged. Audit allowance is separate per call.
The caller must retain the expected job digest in an independent trusted location.
"""
import sys,os,time,tempfile,subprocess,resource,re,stat
from pathlib import Path
from cg_contract import load,read,canonical,sha,need,keys,integer,Invalid,MAX_INPUT
import a15_job as J
ROOT=Path(__file__).resolve().parent
CAP=128*1024
MODES=('generate','verify','independent')

def profile(cpu=15,seconds=30,ops=20_000_000,bits=8192,memory=256):
    return dict(cpu=integer(cpu,1,120),seconds=integer(seconds,1,120),ops=integer(ops,1,20_000_000),bits=integer(bits,64,32768),memory=integer(memory,64,2048))

def pin(p):
    need(type(p) is str and re.fullmatch('[0-9a-f]{64}',p) is not None,'EXTERNAL_PIN_REQUIRED');return p

def observations(e):
    """Schema and consistency check, not a retrospective usage attestation."""
    o=e['observations'];r=e['reservation'];st=e['status'];need(type(o) is dict,'OBS_TYPE')
    if st=='RESERVED':need(o=={},'OBS_RESERVED');return
    if st=='ABANDONED':need(o=={'reason':'PREVIOUS_UNFINISHED_RESERVATION'},'OBS_ABANDONED');return
    allowed=['generate','generator_telemetry','verify','independent']
    present=[k for k in allowed if k in o]
    if st=='FAILED':
        need(set(o)==set(present)|{'reason'} and type(o['reason']) is str and len(o['reason'])<=1000,'OBS_FAILURE');need(present==allowed[:len(present)],'OBS_STAGE_ORDER')
    else:need(set(o)==set(allowed),'OBS_COMPLETENESS')
    for mode in MODES:
        if mode not in o:continue
        x=o[mode];keys(x,'arithmetic backend child_cpu_us worker_wall_us cpu_scope');need(x['cpu_scope']=='RUSAGE_CHILDREN_DELTA_SERIAL_SUPERVISOR','OBS_CPU_SCOPE')
        integer(x['child_cpu_us'],0,999999999);integer(x['worker_wall_us'],0,999999999)
        a=x['arithmetic'];keys(a,'method_calls limit bit_bound_limit peak_conservative_bits scope');need(a['scope']=='FRACTION_AND_SELECTED_INTEGER_KERNELS','OBS_METER_SCOPE');need(type(a['limit']) is int and a['limit']==r['arithmetic_calls']//3 and type(a['bit_bound_limit']) is int and a['bit_bound_limit']==r['bits'],'OBS_METER_LIMIT');integer(a['method_calls'],0,a['limit']);integer(a['peak_conservative_bits'],0,r['bits'])
        b=x['backend'];keys(b,'id native_pd_calls native_tensor_calls python_tensor_calls norm cache');need(b['id']=={'generate':'STRUCTURED_NORM_A13','verify':'GMP_PD','independent':'REFERENCE_A14'}[mode],'OBS_BACKEND')
        for k in ('native_pd_calls','native_tensor_calls','python_tensor_calls'):integer(b[k],0,999999999)
        need(mode=='verify' or b['native_pd_calls']==0,'OBS_PD_SCOPE');need(mode=='generate' or b['native_tensor_calls']==b['python_tensor_calls']==0,'OBS_TENSOR_SCOPE')
        keys(b['norm'],'factor_calls taylor_calls cache_hits cache_misses distance_hits distance_misses');[integer(v,0,999999999) for v in b['norm'].values()];need(mode=='generate' or all(v==0 for v in b['norm'].values()),'OBS_NORM_SCOPE');J.validate_cache(mode,b['cache'])
    if 'generator_telemetry' in o:
        t=o['generator_telemetry'];keys(t,'epoch_probes_reported epoch_work_limit attestation');need(type(t['epoch_work_limit']) is int and t['epoch_work_limit']==r['probes'] and t['attestation']=='GENERATOR_REPORT_ONLY','OBS_PROBE_SCOPE');integer(t['epoch_probes_reported'],0,r['probes'])

def replay_snapshot(o,s,expected):
    # All math and structural validation within bounded worker, not supervisor.
    need(s.get('digest')==pin(expected),'EXPECTED_JOB');J.check(o,s)
    from a9_partition import verify
    from a14_checker import verify as independent
    old=None;n=0
    for e in s['events']:
        observations(e)
        if e['status']=='COMMITTED':
            c=e['certificate'];need(verify(o,c,old)==e['receipt'],'HISTORICAL_RECEIPT_MISMATCH');need(independent(o,c,old)==e['independent'],'HISTORICAL_INDEPENDENT_MISMATCH');old=c;n+=1
    return {**J.summary(s),'committed_replayed':n,'history':'DUAL_MATH_REPLAYED','historical_observations':'SCHEMA_AND_CONSISTENCY_ONLY','formal':'NOT_RUN','release':'HOLD'}

def regular_read(path,limit):
    # Reject non-regular file types rather than blocking on pipes or devices.
    fd=os.open(path,os.O_RDONLY|os.O_NONBLOCK)
    with os.fdopen(fd,'rb') as f:
        st=os.fstat(f.fileno());need(stat.S_ISREG(st.st_mode),'REGULAR_FILE_REQUIRED');need(st.st_size<=limit,'INPUT_SIZE');raw=f.read(limit+1);need(len(raw)<=limit,'INPUT_SIZE');return raw

def audit(claim,job,expected,*,cpu=15,seconds=30,ops=20_000_000,bits=8192,memory=256):
    p=profile(cpu,seconds,ops,bits,memory);expected=pin(expected);start=time.monotonic_ns();deadline=time.monotonic()+seconds;self_before=resource.getrusage(resource.RUSAGE_SELF)
    # Snapshot under the inherited single-writer advisory lock. Only bounded byte reads here.
    path=Path(job).resolve();need(Path(claim).resolve()!=path,'SAME_INPUT_OUTPUT')
    with J.A9.lock(path):cb=regular_read(claim,MAX_INPUT);jb=regular_read(path,J.LIMIT)
    with tempfile.TemporaryDirectory() as d,tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        d=Path(d);(d/'claim').write_bytes(cb);(d/'job').write_bytes(jb)
        left=deadline-time.monotonic();need(left>0,'AUDIT_DEADLINE')
        cmd=[sys.executable,'-ESsB',str(ROOT/'a15b_worker.py'),str(d/'claim'),str(d/'job'),expected,str(cpu),str(ops),str(bits),str(memory)]
        try:r=subprocess.run(cmd,stdout=out,stderr=err,timeout=left,check=False)
        except subprocess.TimeoutExpired as e:raise Invalid('AUDIT_TIMEOUT') from e
        err.seek(0);need(r.returncode==0,'AUDIT_WORKER_ERROR:'+str(r.returncode)+':'+err.read(500).decode(errors='replace').strip());need(time.monotonic()<=deadline,'AUDIT_DEADLINE');out.seek(0);z=load(out.read(CAP+1),CAP)
    keys(z,'result meter usage snapshot_sha256 claim_raw_sha256');need(z['snapshot_sha256']==sha(jb) and z['claim_raw_sha256']==sha(cb) and z['result']['job_sha256']==expected,'AUDIT_SNAPSHOT_BINDING');need(z['result']['history']=='DUAL_MATH_REPLAYED' and z['result']['release']=='HOLD','AUDIT_RESULT');m=z['meter'];keys(m,'method_calls limit bit_bound_limit peak_conservative_bits scope');need(m['limit']==ops and m['bit_bound_limit']==bits and m['scope']=='FRACTION_AND_SELECTED_INTEGER_KERNELS','AUDIT_METER');integer(m['method_calls'],0,ops);integer(m['peak_conservative_bits'],0,bits);u=z['usage'];keys(u,'cpu_us maxrss_kib scope');need(u['scope']=='LINUX_RUSAGE_SELF_PRE_OUTPUT','AUDIT_USAGE');integer(u['cpu_us'],0,999999999);integer(u['maxrss_kib'],0,999999999)
    self_after=resource.getrusage(resource.RUSAGE_SELF)
    supervisor_usage={'cpu_us_delta':max(0,round(((self_after.ru_utime-self_before.ru_utime)+(self_after.ru_stime-self_before.ru_stime))*1e6)),'maxrss_kib_process_lifetime':self_after.ru_maxrss,'scope':'LINUX_SUPERVISOR_SELF_PRE_RECEIPT'}
    receipt={'schema':'cg-a15b-replay-v1','audit_profile':p,'expected_job_sha256':expected,'snapshot_sha256':z['snapshot_sha256'],'claim_raw_sha256':z['claim_raw_sha256'],'result':z['result'],'meter':m,'worker_usage':u,'supervisor_usage':supervisor_usage,'supervisor_wall_us':(time.monotonic_ns()-start)//1000,'scope':'TRUSTED_LOCAL_SNAPSHOT_PER_CALL_NOT_GLOBAL_LEDGER','code_sha256':{n:sha((ROOT/n).read_bytes()) for n in ('a15b_replay.py','a15b_worker.py')},'release':'HOLD'}
    receipt['receipt_sha256']=sha(b'CG-A15B-REPLAY\0'+canonical(receipt));return receipt

def resume(claim,job,expected,*,audit_profile=None,**kwargs):
    """Read-only full audit, then A15 CAS under its own lock. No silent fallback.
    Replay cost is separate from the original three-worker persistent reservation.
    """
    need('expected_job' not in kwargs,'USE_EXTERNAL_PIN');r=audit(claim,job,expected,**(audit_profile or {}));z=J.execute(claim,job,expected_job=expected,**kwargs);return {'previous_audit':r,'operation':z,'release':'HOLD'}

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('claim');p.add_argument('job');p.add_argument('--expected-job',required=True);p.add_argument('--cpu',type=int,default=15);p.add_argument('--seconds',type=int,default=30);p.add_argument('--ops',type=int,default=20_000_000);p.add_argument('--bits',type=int,default=8192);p.add_argument('--memory',type=int,default=256);p.add_argument('--resume',action='store_true');p.add_argument('--work',type=int,default=17);a=p.parse_args()
    try:
        pr=profile(a.cpu,a.seconds,a.ops,a.bits,a.memory)
        z=resume(a.claim,a.job,a.expected_job,audit_profile=pr,work=a.work,**pr) if a.resume else audit(a.claim,a.job,a.expected_job,**pr);print(canonical(z).decode());return 0
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(canonical({'status':'ERROR','reason':str(e)[:1000],'release':'HOLD'}).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
