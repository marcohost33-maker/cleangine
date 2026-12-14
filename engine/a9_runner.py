"""Local Linux trusted-worker supervisor and atomic single-writer checkpoints.
No sandbox, no distributed or adversarial filesystem guarantee.
"""
from cg_contract import *
import os,sys,time,subprocess,tempfile,fcntl,contextlib
ROOT=Path(__file__).resolve().parent
CAP=MAX_CERT+65536

def admission(o,bits):
    integer(bits,16,512);q=parse(o)
    for x in [q.eps,q.target,*q.domain,*(x for row in q.a for z in row for x in z)]:
        need(max(abs(x.numerator).bit_length(),x.denominator.bit_length())<=bits,'INPUT_BITS')
    return q

def worker(mode,claim,old,arg,deadline,memory,cpu):
    left=deadline-time.monotonic();need(left>0,'DEADLINE')
    with tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err:
        cmd=[sys.executable,'-E','-s','-S','-B',str(ROOT/'a9_worker.py'),mode,str(memory),str(cpu),str(CAP),str(claim),str(old),str(arg)]
        try:r=subprocess.run(cmd,stdout=out,stderr=err,timeout=left,check=False)
        except subprocess.TimeoutExpired as e:raise Invalid('WORKER_TIMEOUT') from e
        need(r.returncode==0,'WORKER_ERROR:'+str(r.returncode));need(time.monotonic()<=deadline,'DEADLINE')
        out.seek(0);raw=out.read(CAP+1);need(len(raw)<=CAP,'OUTPUT_LIMIT');return load(raw,CAP)

def atomic(path,data):
    # Directory is trusted and on local Linux filesystem. Same-directory rename.
    path=Path(path);need(len(data)<=CAP,'CHECKPOINT_SIZE');tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.cg-a9-',delete=False) as f:
            tmp=Path(f.name);f.write(data);f.flush();os.fsync(f.fileno())
        os.replace(tmp,path);tmp=None
        try:
            fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
            try:os.fsync(fd)
            finally:os.close(fd)
        except OSError as e:raise Invalid('COMMIT_DURABILITY_UNCERTAIN_RECHECK') from e
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)

@contextlib.contextmanager
def lock(path):
    fd=os.open(str(path)+'.lock',os.O_CREAT|os.O_RDWR,0o600)
    try:
        try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError as e:raise Invalid('CHECKPOINT_BUSY') from e
        yield
    finally:os.close(fd)

def bind(o,c,r):
    from a9_partition import verifier_identity
    need(type(r) is dict and r.get('schema')=='cg-a9-receipt-v1' and r.get('math')=='PASS_SCOPED' and r.get('scope')=='PARTITION_SOUNDNESS_ONLY' and r.get('release')=='HOLD' and r.get('optimization')=='NOT_PROVEN_OPTIMAL' and r.get('claim_sha256')==sha(canonical(o)) and r.get('certificate_sha256')==sha(canonical(c)) and r.get('digest')==c['digest'] and r.get('interval')==c['interval'] and r.get('verifier')==verifier_identity() and r.get('formal')=='NOT_RUN','RECEIPT_BINDING')

def read_checkpoint(o,path,p,d,deadline,memory,cpu,expected=None):
    s=load(read(path,CAP),CAP);keys(s,'schema certificate receipt telemetry release')
    need(s['schema']=='cg-a9-checkpoint-v1' and s['release']=='HOLD','CHECKPOINT_PROFILE')
    old=s['certificate'];need(expected is None or old['digest']==expected,'EXPECTED_PARENT')
    oldpath=d/'old';oldpath.write_bytes(canonical(old))
    prior=worker('recheck',p,oldpath,'-',deadline,memory,cpu);bind(o,old,prior);bind(o,old,s['receipt'])
    need(s['receipt'].get('transition')==('NOT_REQUESTED' if old['parent'] is None else 'VERIFIED_REFINEMENT'),'STORED_TRANSITION')
    need({k:v for k,v in s['receipt'].items() if k!='transition'}=={k:v for k,v in prior.items() if k!='transition'},'STORED_RECEIPT_MISMATCH')
    # Persisted transition is historical unless its parent certificate is also available.
    return s,oldpath

def inspect(claim_path,checkpoint,seconds=30,memory=256,cpu=15,bits=256,expected=None):
    integer(seconds,1,120);integer(memory,64,2048);integer(cpu,1,120)
    o=load(read(claim_path,MAX_INPUT));admission(o,bits);path=Path(checkpoint).resolve();deadline=time.monotonic()+seconds
    with lock(path),tempfile.TemporaryDirectory() as d:
        d=Path(d);p=d/'claim';p.write_bytes(canonical(o));s,_=read_checkpoint(o,path,p,d,deadline,memory,cpu,expected)
        return dict(s['receipt'],transition='HISTORICAL_NOT_REPLAYED' if s['certificate']['parent'] is not None else 'NOT_REQUESTED')

def execute(claim_path,checkpoint,work=17,seconds=30,memory=256,cpu=15,bits=256,expected=None):
    integer(work,1,769);integer(seconds,1,120);integer(memory,64,2048);integer(cpu,1,120);o=load(read(claim_path,MAX_INPUT));admission(o,bits);path=Path(checkpoint).resolve();deadline=time.monotonic()+seconds
    with lock(path),tempfile.TemporaryDirectory() as d:
        d=Path(d);p=d/'claim';p.write_bytes(canonical(o));oldpath='-';old=None;prior=None
        if path.exists():
            prior,oldpath=read_checkpoint(o,path,p,d,deadline,memory,cpu,expected);old=prior['certificate']
        else:need(expected is None,'EXPECTED_PARENT_MISSING')
        result=worker('generate',p,oldpath,work,deadline,memory,cpu);keys(result,'certificate telemetry');t=result['telemetry'];keys(t,'epoch_probes_reported epoch_work_limit attestation');need(integer(t['epoch_work_limit'],1,769)==work and t['attestation']=='GENERATOR_REPORT_ONLY','TELEMETRY');integer(t['epoch_probes_reported'],0,work)
        c=result['certificate'];cp=d/'new';cp.write_bytes(canonical(c));r=worker('verify',p,oldpath,cp,deadline,memory,cpu);bind(o,c,r);need(c['parent']==(old['digest'] if old else None),'PARENT_BINDING');need(r['transition']==('VERIFIED_REFINEMENT' if old else 'NOT_REQUESTED'),'TRANSITION')
        if old is not None and c['leaves']==old['leaves']:
            return dict(prior,operation={'status':'UNCHANGED','telemetry':t,'current_transition':'VERIFIED_NO_CHANGE'})
        s={'schema':'cg-a9-checkpoint-v1','certificate':c,'receipt':r,'telemetry':t,'release':'HOLD'};need(time.monotonic()<=deadline,'DEADLINE');atomic(path,canonical(s));return dict(s,operation={'status':'COMMITTED','telemetry':t,'current_transition':r['transition']})

def main():
    import argparse
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('claim');ap.add_argument('checkpoint');ap.add_argument('--work',type=int,default=17);ap.add_argument('--seconds',type=int,default=30);ap.add_argument('--memory-mib',type=int,default=256);ap.add_argument('--cpu-seconds',type=int,default=15);ap.add_argument('--input-bits',type=int,default=256);ap.add_argument('--expected-parent');a=ap.parse_args()
    try:
        s=execute(a.claim,a.checkpoint,a.work,a.seconds,a.memory_mib,a.cpu_seconds,a.input_bits,a.expected_parent);print(canonical({'receipt':s['receipt'],'operation':s['operation']}).decode());return 0
    except (ValueError,TypeError,KeyError,OSError,OverflowError,RecursionError) as e:print(canonical({'status':'ERROR','reason':str(e),'release':'HOLD'}).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
