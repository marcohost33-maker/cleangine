import unittest,tempfile,copy,os,subprocess,sys
from pathlib import Path
from unittest.mock import patch
import a17f_resume as F
from cg_contract import canonical,load,Invalid

class TestResume(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)/'workspace';self.k=b'f'*32;self.p=F.S.plan([('Diagonal',F.B.template('diagonal'))],['1/2'],2,9);v=F.W.init(self.root,self.k,self.p);v=F.W.reserve(self.root,self.k,v['head']);self.h=v['head'];self.v=None
 def start(self):self.v=F.start(self.root,self.k,self.h);return self.v
 def step(self):self.v=F.step(self.root,self.k,self.h,self.v['session_pin'],self.v['next']);return self.v
 def until(self,n):
  if self.v is None:self.start()
  for _ in range(n):self.step()
 def finish(self):
  if self.v is None:self.start()
  while self.v['next']!='FINALIZE':self.step()
  return F.finalize(self.root,self.k,self.h,self.v['session_pin'])
 def test_full_resume(self):
  self.start();self.assertEqual(self.v['next'],'RESERVE_COMPUTE')
  for _ in range(8):
   self.step();v=F.status(self.root,self.k,self.h,self.v['session_pin']);self.assertEqual(v,self.v)
  self.assertEqual(self.v['completed_epochs'],2);v=self.finish();self.assertEqual(v['reserved'],self.p['total']);self.assertEqual(v['events'][0]['status'],'COMPLETE');self.assertEqual(len(F.Transfer.inspect_workspace(self.root,self.k,v['head'])['result']['rows']),1)
 def test_restart_after_compute(self):
  self.until(2);self.assertEqual(self.v['next'],'RESERVE_QUERY');self.assertEqual(self.v['completed_operations'],1);before=self.v['reserved']['probes'];self.until(2);self.assertEqual(self.v['reserved']['probes'],before);self.assertEqual(self.v['completed_epochs'],1)
 def test_stale_session(self):
  p=self.start()['session_pin'];self.step();self.assertRaises(Invalid,F.status,self.root,self.k,self.h,p)
 def test_wrong_action(self):
  self.start();self.assertRaises(Invalid,F.step,self.root,self.k,self.h,self.v['session_pin'],'PERFORM_COMPUTE');self.assertEqual(F.status(self.root,self.k,self.h,self.v['session_pin'])['completed_operations'],0)
 def test_wrong_workspace_pin(self):self.assertRaises(Invalid,F.start,self.root,self.k,'0'*64)
 def test_wrong_key(self):self.assertRaises(Invalid,F.start,self.root,b'x'*32,self.h)
 def test_duplicate_start(self):self.start();self.assertRaises(Invalid,F.start,self.root,self.k,self.h)
 def test_wrong_profile(self):
  self.start();s=F.B.Session.attach(self.root/'case-01/case-01',self.v['session_pin']);s.compute(1);self.assertRaises(Invalid,F.status,self.root,self.k,self.h,s.pin)
 def test_early_finalize(self):self.until(2);self.assertRaises(Invalid,F.finalize,self.root,self.k,self.h,self.v['session_pin'])
 def test_no_refund(self):
  self.until(1);before=F.W.inspect(self.root,self.k,self.h)['reserved'];v=F.W.abandon(self.root,self.k,self.h);self.assertEqual(before,v['reserved']);self.assertRaises(Invalid,F.step,self.root,self.k,v['head'],self.v['session_pin'],self.v['next'])
 def test_lost_session_response(self):
  self.start();old=self.v['session_pin'];self.step();r=F.recovery_candidate(self.root,self.k,self.h,old);self.assertEqual(r['candidate_pin'],self.v['session_pin']);self.assertIn('OPERATOR_APPROVAL',r['scope']);self.assertRaises(Invalid,F.status,self.root,self.k,self.h,old)
 def test_pending_register_reconcile(self):
  self.start();s=F.B.Session.attach(self.root/'case-01/case-01',self.v['session_pin']);old=s.pin
  # inject response loss after actual inner reserve, before register finish.
  with patch.object(F.D,'finish',side_effect=RuntimeError('simulated crash')):
   self.assertRaises(RuntimeError,F.step,self.root,self.k,self.h,old,'RESERVE_COMPUTE')
  r=F.recovery_candidate(self.root,self.k,self.h,old);self.assertTrue(r['pending']);self.assertRaises(Invalid,F.reconcile,self.root,self.k,self.h,r['candidate_pin'],'0'*64);v=F.reconcile(self.root,self.k,self.h,r['candidate_pin'],r['candidate_authority']);self.assertEqual(v['next'],'PERFORM_COMPUTE')
 def test_lost_finalize_response(self):
  v=self.finish();r=F.workspace_recovery_candidate(self.root,self.k,self.h);self.assertEqual(r['candidate_head'],v['head']);self.assertRaises(Invalid,F.W.inspect,self.root,self.k,self.h)
 def test_staged_report_recovery(self):
  self.until(8)
  with patch.object(F.W,'write',side_effect=RuntimeError('simulated interruption')):self.assertRaises(RuntimeError,F.finalize,self.root,self.k,self.h,self.v['session_pin'])
  v=self.finish();self.assertEqual(v['events'][0]['status'],'COMPLETE')
 def test_staged_report_conflict(self):
  self.until(8);(self.root/'case-01/report.json').write_text('{}');self.assertRaises(Invalid,F.finalize,self.root,self.k,self.h,self.v['session_pin'])
 def test_export_fresh_replay(self):
  v=self.finish();p=Path(self.tmp.name)/'proof';m=F.Evidence.export(self.root,self.k,v['head'],p);r=F.Evidence.verify(p,m['digest']);self.assertEqual(r['derived'],m['derived']);self.assertEqual(len(r['receipts']),1);self.assertFalse(any('key' in x.name for x in p.iterdir()))
 def test_old_result_marked(self):
  self.until(6);self.assertTrue(self.v['partition_is_previous_operation']);self.assertEqual(self.v['next'],'RESERVE_QUERY')
 def test_real_process_loss_after_reserve(self):
  self.start();old=self.v['session_pin'];code='import a17f_resume as F,sys,os,signal;F.step(sys.argv[1],b"f"*32,sys.argv[2],sys.argv[3],"RESERVE_COMPUTE");os.kill(os.getpid(),signal.SIGKILL)';r=subprocess.run([sys.executable,'-B','-c',code,str(self.root),self.h,old]);self.assertEqual(r.returncode,-9);c=F.recovery_candidate(self.root,self.k,self.h,old);v=F.status(self.root,self.k,self.h,c['candidate_pin']);self.assertEqual(v['next'],'PERFORM_COMPUTE');self.assertEqual(v['reserved']['probes'],9)
if __name__=='__main__':unittest.main()
