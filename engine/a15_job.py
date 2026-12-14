"""A15 three-worker assurance persistent conservative resource reservation, no refund on failure.
Single trusted writer/filesystem. No authentication or global system sandbox.
"""
from cg_contract import *
import a9_runner as A9
import os,sys,time,tempfile,subprocess,resource,math
ROOT=Path(__file__).resolve().parent
LIMIT=32*1024**2;CAP=MAX_CERT+65536;MAX_EPOCHS=32
SCHEMA='cg-a15-job-v1';PROFILE='RESERVE_THREE_WORKERS_DUAL_VERIFY_V1'
FIELDS=('probes','cpu_s','wall_s','arithmetic_calls')

def ident(s):return sha(b'CG-A15-JOB\0'+canonical({k:v for k,v in s.items() if k!='digest'}))
def save(path,s):
    s['digest']=ident(s);raw=canonical(s);need(len(raw)<=LIMIT,'JOB_SIZE');tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.cg-a15-',delete=False) as f:
            tmp=Path(f.name);f.write(raw);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path);tmp=None
        fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
        try:os.fsync(fd)
        except OSError as e:raise Invalid('DURABILITY_UNCERTAIN_RECHECK') from e
        finally:os.close(fd)
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)

def limits(v):
    keys(v,' '.join(FIELDS));return {k:integer(v[k],1,999_999_999) for k in FIELDS}
def reservation(work,cpu,seconds,ops,bits,memory):
    integer(work,1,769);integer(cpu,1,120);integer(seconds,1,120);integer(ops,1,20_000_000);integer(bits,64,32768);integer(memory,64,2048)
    return {'probes':work,'cpu_s':3*cpu,'wall_s':seconds,'arithmetic_calls':3*ops,'bits':bits,'memory_mib':memory}
def runtime_identity():
    import platform
    names=('a15_job.py','a15_worker.py','a14_checker.py','a15_cache.py','a13_job.py','a13_worker.py','a13_norm.py','a11_native.py','a12_poly.py','native/tensor.cpp','native/libcg_tensor.so','native/bareiss.cpp','native/libcg_gmp.so','a10_arithmetic.py','a10_integer.py','a9_runner.py','a9_search.py','a9_partition.py','cg_contract.py','cg_math.py','cg_generate.py','cg_verify.py','poly_cert.py','poly_generate.py','coupled_bernstein.py','a8_reference.py','a8_basis.py')
    from a11_native import library
    version=library().cg_gmp_version().decode('ascii')
    mapped={line.split(maxsplit=5)[5] for line in Path('/proc/self/maps').read_text().splitlines() if len(line.split(maxsplit=5))==6 and '/libgmp' in line.split(maxsplit=5)[5]}
    need(bool(mapped),'GMP_DEPENDENCY_IDENTITY')
    deps={str(Path(x).resolve()):sha(Path(x).read_bytes()) for x in sorted(mapped)}
    return {'python':platform.python_version(),'machine':platform.machine(),'gmp_version':version,'gmp_dependencies':deps,'code_sha256':{n:sha((ROOT/n).read_bytes()) for n in names}}
def initial(o,total):return {'runtime':runtime_identity(),'schema':SCHEMA,'policy':PROFILE,'claim_sha256':sha(canonical(o)),'limits':limits(total),'events':[],'release':'HOLD'}
def spent(s):return {k:sum(e['reservation'][k] for e in s['events']) for k in FIELDS}
def current(s):return next((e['certificate'] for e in reversed(s['events']) if e['status']=='COMMITTED'),None)
def check(o,s):
    keys(s,'schema policy claim_sha256 limits events release digest runtime');need(s['runtime']==runtime_identity(),'RUNTIME_IDENTITY');need(s['schema']==SCHEMA and s['policy']==PROFILE and s['release']=='HOLD','JOB_PROFILE');need(s['claim_sha256']==sha(canonical(o)) and s['digest']==ident(s),'JOB_BINDING');limits(s['limits']);es=s['events'];need(type(es) is list and len(es)<=MAX_EPOCHS,'EVENTS');parent=None;lastcert=None
    for i,e in enumerate(es):
        keys(e,'index parent reservation status certificate receipt independent observations');need(type(e['index']) is int and e['index']==i and e['parent']==parent,'EVENT_ORDER');r=e['reservation'];keys(r,'probes cpu_s wall_s arithmetic_calls bits memory_mib');integer(r['cpu_s'],3,360);integer(r['arithmetic_calls'],3,60_000_000);need(r['cpu_s']%3==0 and r['arithmetic_calls']%3==0,'RESERVATION');need(r==reservation(r['probes'],r['cpu_s']//3,r['wall_s'],r['arithmetic_calls']//3,r['bits'],r['memory_mib']),'RESERVATION')
        st=e['status'];need(st in ('RESERVED','ABANDONED','FAILED','UNCHANGED','COMMITTED'),'EVENT_STATUS');need(st!='RESERVED' or i==len(es)-1,'PENDING_ORDER')
        if st=='COMMITTED':
            c=e['certificate'];need(type(c) is dict and c.get('parent')==parent and c.get('claim_sha256')==s['claim_sha256'],'CERT_PARENT');from a9_partition import identity;need(c.get('digest')==identity(c),'CERT_DIGEST');A9.bind(o,c,e['receipt']);need(e['receipt'].get('transition')==('VERIFIED_REFINEMENT' if parent else 'NOT_REQUESTED'),'STORED_TRANSITION');bind_independent(o,c,e['receipt'],e['independent']);parent=c['digest'];lastcert=c
        else:need(e['certificate'] is None and e['receipt'] is None and e['independent'] is None,'NONCOMMIT_CERT')
        need(type(e['observations']) is dict,'OBSERVATIONS')
    need(all(v<=s['limits'][k] for k,v in spent(s).items()),'GLOBAL_BUDGET');return lastcert

def bind_independent(o,c,base,ind):
    keys(ind,'schema math scope formal release claim_sha256 certificate_sha256 digest interval unknown_fraction methods transition')
    need(ind['schema']=='cg-a14-reference-v1' and ind['math']=='PASS_SCOPED' and ind['scope']=='INDEPENDENT_EXACT_PARTITION_REPLAY' and ind['formal']=='NOT_RUN' and ind['release']=='HOLD','INDEPENDENT_PROFILE')
    A9.bind(o,c,base)
    keys(base,'schema math scope optimization transition claim_sha256 certificate_sha256 digest semantic_sha256 interval unknown_fraction leaves target_status release formal verifier')
    q=parse(o);tags=[[r['path'],r['proof']['tag']] for r in c['leaves']]
    need(type(base['leaves']) is int and base['leaves']==len(tags),'BASE_LEAF_COUNT')
    need(base['semantic_sha256']==sha(b'CG-A9-SEMANTIC\0'+canonical({'claim':o,'tags':tags})),'BASE_SEMANTIC')
    lo,hi=map(F,c['interval']);u=(hi-lo)/area(q.domain);need(0<=lo<=hi<=area(q.domain) and base['unknown_fraction']==str(u),'BASE_INTERVAL')
    need(base['target_status']==('MET' if u<=q.target else 'NOT_MET_FOR_PARTITION'),'BASE_TARGET')
    for k in ('claim_sha256','certificate_sha256','digest','interval','unknown_fraction','transition'):need(ind[k]==base[k],'INDEPENDENT_DISAGREEMENT:'+k)
    counts={}
    for row in c['leaves']:
        method=row['proof']['method'];counts[method]=counts.get(method,0)+1
    need(type(ind['methods']) is dict and all(type(v) is int for v in ind['methods'].values()) and ind['methods']==counts,'INDEPENDENT_METHOD_COUNTS')

def validate_cache(mode,stats):
    from a15_cache import LIMITS
    if mode!='generate':need(stats=={},'CACHE_WORKER_SCOPE');return
    keys(stats,' '.join(LIMITS))
    for k,(count,limit) in LIMITS.items():
        x=stats[k];keys(x,'bytes peak limit entries evictions oversize');need(type(x['limit']) is int and x['limit']==limit,'CACHE_LIMIT')
        integer(x['peak'],0,limit);integer(x['bytes'],0,x['peak']);integer(x['entries'],0,count);integer(x['evictions'],0,999999999);integer(x['oversize'],0,999999999)

def child(mode,claim,old,arg,deadline,r):
    left=deadline-time.monotonic();need(left>0,'DEADLINE');before=resource.getrusage(resource.RUSAGE_CHILDREN);t=time.monotonic_ns()
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        cmd=[sys.executable,'-ESsB',str(ROOT/'a15_worker.py'),mode,str(r['memory_mib']),str(r['cpu_s']//3),str(CAP),str(r['arithmetic_calls']//3),str(r['bits']),str(claim),str(old),str(arg)]
        try:p=subprocess.run(cmd,stdout=out,stderr=err,timeout=left,check=False)
        except subprocess.TimeoutExpired as e:raise Invalid('WORKER_TIMEOUT') from e
        after=resource.getrusage(resource.RUSAGE_CHILDREN);err.seek(0);msg=err.read(1000).decode(errors='replace').strip();need(p.returncode==0,'WORKER_ERROR:'+str(p.returncode)+':'+msg);need(time.monotonic()<=deadline,'DEADLINE');out.seek(0);z=load(out.read(CAP+1),CAP);keys(z,'result arithmetic backend');backend=z['backend'];keys(backend,'id native_pd_calls native_tensor_calls python_tensor_calls norm cache');need(backend['id']==('GMP_PD' if mode=='verify' else ('REFERENCE_A14' if mode=='independent' else 'STRUCTURED_NORM_A13')),'BACKEND_ID');integer(backend['native_pd_calls'],0,999999999);need(mode=='verify' or backend['native_pd_calls']==0,'BACKEND_CALLS');integer(backend['native_tensor_calls'],0,999999999);integer(backend['python_tensor_calls'],0,999999999);need(mode=='generate' or backend['native_tensor_calls']==backend['python_tensor_calls']==0,'TENSOR_CALLS');norm=backend['norm'];keys(norm,'factor_calls taylor_calls cache_hits cache_misses distance_hits distance_misses');[integer(v,0,999999999) for v in norm.values()];need(mode=='generate' or all(v==0 for v in norm.values()),'NORM_CALLS');validate_cache(mode,backend['cache']);m=z['arithmetic'];keys(m,'method_calls limit bit_bound_limit peak_conservative_bits scope');need(m['scope']=='FRACTION_AND_SELECTED_INTEGER_KERNELS' and m['limit']==r['arithmetic_calls']//3 and m['bit_bound_limit']==r['bits'],'METER_PROFILE');integer(m['method_calls'],0,m['limit']);integer(m['peak_conservative_bits'],0,r['bits']);return z['result'],{'arithmetic':m,'backend':backend,'child_cpu_us':max(0,round(((after.ru_utime-before.ru_utime)+(after.ru_stime-before.ru_stime))*1e6)),'worker_wall_us':(time.monotonic_ns()-t)//1000,'cpu_scope':'RUSAGE_CHILDREN_DELTA_SERIAL_SUPERVISOR'}

def execute(claim,job,work=17,cpu=4,seconds=30,ops=2_000_000,bits=8192,memory=256,total=None,expected=None,expected_job=None):
    r=reservation(work,cpu,seconds,ops,bits,memory);o=load(read(claim,MAX_INPUT));A9.admission(o,256);path=Path(job).resolve();need(Path(claim).resolve()!=path,'SAME_INPUT_OUTPUT')
    with A9.lock(path):
        if path.exists():
            s=load(read(path,LIMIT),LIMIT);old=check(o,s);need(total is None or total==s['limits'],'IMMUTABLE_LIMITS')
        else:
            need(total is not None,'TOTAL_REQUIRED');s=initial(o,total);old=None
        need(expected_job is None or (path.exists() and s.get('digest')==expected_job),'EXPECTED_JOB');need(expected is None or (old is not None and old['digest']==expected),'EXPECTED_PARENT');need(len(s['events'])<MAX_EPOCHS,'EPOCH_LIMIT')
        if s['events'] and s['events'][-1]['status']=='RESERVED':
            s['events'][-1]['status']='ABANDONED';s['events'][-1]['observations']={'reason':'PREVIOUS_UNFINISHED_RESERVATION'};save(path,s)
        used=spent(s);need(all(used[k]+r[k]<=s['limits'][k] for k in FIELDS),'GLOBAL_BUDGET_EXHAUSTED')
        e={'index':len(s['events']),'parent':old['digest'] if old else None,'reservation':r,'status':'RESERVED','certificate':None,'receipt':None,'independent':None,'observations':{}};s['events'].append(e);save(path,s) # no worker before durable reservation
        deadline=time.monotonic()+seconds;obs={}
        try:
            with tempfile.TemporaryDirectory() as d:
                d=Path(d);p=d/'claim';p.write_bytes(canonical(o));oldpath='-'
                if old is not None:oldpath=d/'old';oldpath.write_bytes(canonical(old))
                z,obs['generate']=child('generate',p,oldpath,work,deadline,r);keys(z,'certificate telemetry');c=z['certificate'];t=z['telemetry'];keys(t,'epoch_probes_reported epoch_work_limit attestation');need(t['epoch_work_limit']==work and t['attestation']=='GENERATOR_REPORT_ONLY','GENERATOR_REPORT');integer(t['epoch_probes_reported'],0,work);obs['generator_telemetry']=t;cp=d/'new';cp.write_bytes(canonical(c));receipt,obs['verify']=child('verify',p,oldpath,cp,deadline,r);A9.bind(o,c,receipt);need(c['parent']==e['parent'] and receipt['transition']==('VERIFIED_REFINEMENT' if old else 'NOT_REQUESTED'),'TRANSITION');independent,obs['independent']=child('independent',p,oldpath,cp,deadline,r);bind_independent(o,c,receipt,independent);need(time.monotonic()<=deadline,'DEADLINE')
            if old is not None and c['leaves']==old['leaves']:e['status']='UNCHANGED'
            else:e.update(status='COMMITTED',certificate=c,receipt=receipt,independent=independent)
        except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as ex:
            e.update(status='FAILED',certificate=None,receipt=None,independent=None,observations={**obs,'reason':str(ex)[:1000]});save(path,s);raise
        e['observations']=obs;save(path,s);return summary(s)

def summary(s):
    c=current(s);return {'job_sha256':s['digest'],'limits':s['limits'],'reserved':spent(s),'epochs':len(s['events']),'last_status':s['events'][-1]['status'] if s['events'] else None,'certificate_digest':c['digest'] if c else None,'interval':c['interval'] if c else None,'release':'HOLD'}

def inspect(claim,job,replay=False):
    o=load(read(claim,MAX_INPUT));s=load(read(job,LIMIT),LIMIT);check(o,s);previous=None
    if replay:
        from a9_partition import verify
        for e in s['events']:
            if e['status']=='COMMITTED':
                actual=verify(o,e['certificate'],previous);need(actual==e['receipt'],'HISTORICAL_RECEIPT_MISMATCH');from a14_checker import verify as independent_verify
                need(independent_verify(o,e['certificate'],previous)==e['independent'],'HISTORICAL_INDEPENDENT_MISMATCH');previous=e['certificate']
    return {**summary(s),'history':'DUAL_MATH_REPLAYED' if replay else 'STRUCTURE_ONLY','inspection_scope':'SEPARATE_FROM_JOB_RESOURCE_RESERVATIONS'}

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('claim');p.add_argument('job');p.add_argument('--inspect',action='store_true');p.add_argument('--replay',action='store_true');p.add_argument('--work',type=int,default=17);p.add_argument('--cpu',type=int,default=4);p.add_argument('--seconds',type=int,default=30);p.add_argument('--ops',type=int,default=2_000_000);p.add_argument('--bits',type=int,default=8192);p.add_argument('--memory',type=int,default=256);p.add_argument('--total',nargs=4,type=int,metavar=('PROBES','CPU_S','WALL_S','RATIONAL_CALLS'));p.add_argument('--expected-parent');p.add_argument('--expected-job');a=p.parse_args()
    try:
        z=inspect(a.claim,a.job,a.replay) if a.inspect else execute(a.claim,a.job,a.work,a.cpu,a.seconds,a.ops,a.bits,a.memory,dict(zip(FIELDS,a.total)) if a.total else None,a.expected_parent,a.expected_job);print(canonical(z).decode());return 0
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(canonical({'status':'ERROR','reason':str(e),'release':'HOLD'}).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
