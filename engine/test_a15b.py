import unittest,tempfile,copy,subprocess,os
from pathlib import Path
from unittest.mock import patch
from cg_contract import *
import a15_job as J,a15b_replay as B
ROOT=Path(__file__).resolve().parent
CLAIM=ROOT/'examples/companion-4.json';JOB=ROOT/'a15_examples/job.json'
PIN='cbbaa851d9d568d1e967608e2b1ac87f366acde204150f8ca9a4093c67cd641b'
TOTAL={'probes':34,'cpu_s':90,'wall_s':60,'arithmetic_calls':120_000_000}
class TestA15b(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.job=Path(self.tmp.name)/'job';self.job.write_bytes(JOB.read_bytes());self.o=load(read(CLAIM,MAX_INPUT));self.s=load(read(self.job,J.LIMIT),J.LIMIT)
    def alter(self,fn):
        fn(self.s);J.save(self.job,self.s);return self.s['digest']
    def test_archived_dual_replay(self):
        r=B.audit(CLAIM,self.job,PIN);self.assertEqual(r['result']['committed_replayed'],4);self.assertEqual(r['result']['interval'],['63/4','36']);self.assertEqual(r['snapshot_sha256'],sha(self.job.read_bytes()));self.assertGreater(r['worker_usage']['maxrss_kib'],0);self.assertEqual(r['receipt_sha256'],sha(b'CG-A15B-REPLAY\0'+canonical({k:v for k,v in r.items() if k!='receipt_sha256'})))
    def test_wrong_pin(self):
        with self.assertRaisesRegex(Invalid,'EXPECTED_JOB'):B.audit(CLAIM,self.job,'0'*64)
    def test_pin_missing_invalid(self):
        for x in (None,'','A'*64,True):
            with self.assertRaisesRegex(Invalid,'EXTERNAL_PIN_REQUIRED'):B.audit(CLAIM,self.job,x)
    def test_empty_observations_red_green(self):
        p=self.alter(lambda s:s['events'][0].update(observations={}));self.assertEqual(J.inspect(CLAIM,self.job,True)['history'],'DUAL_MATH_REPLAYED')
        with self.assertRaisesRegex(Invalid,'OBS_COMPLETENESS'):B.audit(CLAIM,self.job,p)
    def test_invalid_meter_red_green(self):
        p=self.alter(lambda s:s['events'][0]['observations']['generate']['arithmetic'].update(method_calls=20_000_001));self.assertEqual(J.inspect(CLAIM,self.job,True)['history'],'DUAL_MATH_REPLAYED')
        with self.assertRaisesRegex(Invalid,'INTEGER_RANGE'):B.audit(CLAIM,self.job,p)
    def test_invalid_cache_red_green(self):
        p=self.alter(lambda s:s['events'][0]['observations']['generate']['backend']['cache']['bounds'].update(peak=2097153));self.assertEqual(J.inspect(CLAIM,self.job,True)['history'],'DUAL_MATH_REPLAYED')
        with self.assertRaisesRegex(Invalid,'INTEGER_RANGE'):B.audit(CLAIM,self.job,p)
    def test_false_probe_scope(self):
        p=self.alter(lambda s:s['events'][0]['observations']['generator_telemetry'].update(attestation='PROVEN'))
        with self.assertRaisesRegex(Invalid,'OBS_PROBE_SCOPE'):B.audit(CLAIM,self.job,p)
    def test_pinned_recomputed_digest_rejected(self):
        self.alter(lambda s:s['events'][0]['observations']['generate'].update(child_cpu_us=0))
        with self.assertRaisesRegex(Invalid,'EXPECTED_JOB'):B.audit(CLAIM,self.job,PIN)
    def test_historical_receipt_replay(self):
        p=self.alter(lambda s:s['events'][0]['receipt'].update(target_status='WRONG'))
        with self.assertRaises(Invalid):B.audit(CLAIM,self.job,p)
    def test_budget_exhaustion_readonly(self):
        before=self.job.read_bytes()
        with self.assertRaisesRegex(Invalid,'ARITHMETIC_OP_LIMIT'):B.audit(CLAIM,self.job,PIN,ops=1)
        self.assertEqual(before,self.job.read_bytes())
    def test_timeout_readonly(self):
        before=self.job.read_bytes()
        with patch.object(B.subprocess,'run',side_effect=subprocess.TimeoutExpired('test',1)),self.assertRaisesRegex(Invalid,'AUDIT_TIMEOUT'):B.audit(CLAIM,self.job,PIN)
        self.assertEqual(before,self.job.read_bytes())
    def test_resume_cas_real(self):
        self.job.unlink();x=J.execute(CLAIM,self.job,work=17,cpu=15,seconds=30,ops=20_000_000,total=TOTAL);y=B.resume(CLAIM,self.job,x['job_sha256'],work=17,cpu=15,seconds=30,ops=20_000_000);self.assertEqual(y['operation']['epochs'],2);self.assertEqual(y['previous_audit']['result']['committed_replayed'],1);self.assertEqual(y['operation']['reserved']['cpu_s'],90);self.assertEqual(B.audit(CLAIM,self.job,y['operation']['job_sha256'])['result']['committed_replayed'],2)
    def test_resume_does_not_run_after_failure(self):
        with patch.object(J,'execute') as ex,self.assertRaises(Invalid):B.resume(CLAIM,self.job,PIN,audit_profile={'ops':1})
        ex.assert_not_called()
    def test_resume_compare_and_swap(self):
        real=B.audit
        def changed(*args,**kwargs):
            z=real(*args,**kwargs);self.alter(lambda s:s['events'][0]['observations']['generate'].update(child_cpu_us=0));return z
        with patch.object(B,'audit',changed),self.assertRaisesRegex(Invalid,'EXPECTED_JOB'):B.resume(CLAIM,self.job,PIN)
    def test_observation_stage_prefix(self):
        e=copy.deepcopy(self.s['events'][0]);e['status']='FAILED';e['observations']={'reason':'test','verify':e['observations']['verify']}
        with self.assertRaisesRegex(Invalid,'OBS_STAGE_ORDER'):B.observations(e)
    def test_failed_abandoned_reserved(self):
        for st,obs in [('FAILED',{'reason':'test'}),('ABANDONED',{'reason':'PREVIOUS_UNFINISHED_RESERVATION'}),('RESERVED',{})]:
            e=copy.deepcopy(self.s['events'][0]);e.update(status=st,observations=obs);B.observations(e)
    def test_invalid_resource_types(self):
        for kwargs in ({'ops':True},{'bits':32},{'cpu':0},{'memory':2049},{'seconds':121}):
            with self.assertRaises(Invalid):B.audit(CLAIM,self.job,PIN,**kwargs)
    def test_locked_snapshot(self):
        with J.A9.lock(self.job),self.assertRaisesRegex(Invalid,'CHECKPOINT_BUSY'):B.audit(CLAIM,self.job,PIN)
    def test_nonregular_input(self):
        p=self.job.parent/'fifo';os.mkfifo(p)
        with self.assertRaisesRegex(Invalid,'REGULAR_FILE_REQUIRED'):B.audit(p,self.job,PIN)
    def test_claim_mismatch(self):
        p=self.job.parent/'claim';q=copy.deepcopy(self.o);q['epsilon']='1/7';p.write_bytes(canonical(q))
        with self.assertRaisesRegex(Invalid,'JOB_BINDING'):B.audit(p,self.job,PIN)
if __name__=='__main__':unittest.main()
