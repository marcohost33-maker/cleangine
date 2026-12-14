"""Local real SIGKILL after a durable reservation, then explicit recovery.
No power loss simulation; trusted temporary files only.
"""
import sys,os,signal,time,tempfile,subprocess,json
from pathlib import Path
from cg_contract import load,read,need,canonical,Invalid
import a15_job as J,a15b_replay as B
ROOT=Path(__file__).resolve().parent
CLAIM=ROOT/'examples/companion-4.json'
TOTAL={'probes':51,'cpu_s':135,'wall_s':90,'arithmetic_calls':180_000_000}

def run():
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);job=d/'job';marker=d/'marker';x=J.execute(CLAIM,job,work=17,cpu=15,seconds=30,ops=20_000_000,total=TOTAL)
        # Stop inside the trusted child dispatch, after A15's save() has returned.
        source='''import sys,time,pathlib\nimport a15_job as J\ndef halt(*args):\n pathlib.Path(sys.argv[3]).write_text('durable reservation returned')\n time.sleep(60)\nJ.child=halt\nJ.execute(sys.argv[1],sys.argv[2],work=17,cpu=15,seconds=30,ops=20000000,expected_job=sys.argv[4])'''
        p=subprocess.Popen([sys.executable,'-ESsB','-c',source,str(CLAIM),str(job),str(marker),x['job_sha256']],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            deadline=time.monotonic()+10
            while not marker.exists() and p.poll() is None and time.monotonic()<deadline:time.sleep(.01)
            need(marker.exists() and p.poll() is None,'CRASH_MARKER');p.kill();p.wait(timeout=5);need(p.returncode==-signal.SIGKILL,'CRASH_SIGNAL')
        finally:
            if p.poll() is None:p.kill();p.wait()
        s=load(read(job,J.LIMIT),J.LIMIT);need(s['events'][-1]['status']=='RESERVED' and J.current(s)['digest']==x['certificate_digest'],'CRASH_STATE');need(J.spent(s)['cpu_s']==90,'CRASH_RESERVATION')
        rejected=False
        try:B.audit(CLAIM,job,x['job_sha256'])
        except Invalid as e:rejected='EXPECTED_JOB' in str(e)
        need(rejected,'STALE_PIN_NOT_REJECTED')
        # Explicit recovery decision for this test fixture, not automatic trust promotion.
        y=B.resume(CLAIM,job,s['digest'],work=17,cpu=15,seconds=30,ops=20_000_000);r=B.audit(CLAIM,job,y['operation']['job_sha256']);z=load(read(job,J.LIMIT),J.LIMIT)
        need(z['events'][1]['status']=='ABANDONED' and J.spent(z)['cpu_s']==135 and r['result']['committed_replayed']==2,'RECOVERY')
        return {'signal':p.returncode,'prior_certificate_preserved':True,'stale_pin_rejected':True,'after_kill_status':s['events'][-1]['status'],'after_recovery_statuses':[e['status'] for e in z['events']],'reserved_cpu_s':J.spent(z)['cpu_s'],'replayed_commits':r['result']['committed_replayed'],'interval':r['result']['interval'],'recovery_pin_policy':'EXPLICIT_TEST_FIXTURE_APPROVAL','physical_power_loss':'NOT_RUN'}
if __name__=='__main__':print(json.dumps(run(),indent=2))
