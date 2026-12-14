import unittest,tempfile,copy,threading,os
from pathlib import Path
from unittest.mock import patch
import a17d_workspace as W
from cg_contract import Invalid,canonical,load
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)/'w';self.k=b'k'*32;self.p=W.S.plan([('d',W.B.template('diagonal'))],['1/2','1'],1,9);self.v=W.init(self.root,self.k,self.p)
 def reserve(self):self.v=W.reserve(self.root,self.k,self.v['head']);return self.v
 def perform(self):self.v=W.perform(self.root,self.k,self.v['head']);return self.v
 def test_real_resume(self):
  self.reserve();self.perform();self.assertEqual(self.v['events'][0]['status'],'COMPLETE');p=self.v['head'];self.v=W.reserve(self.root,self.k,p);self.perform();self.assertEqual(self.v['reserved'],self.p['total']);r=W.inspect(self.root,self.k,self.v['head']);self.assertEqual(len(r['comparison']['rows']),2);self.assertEqual(r['scope'],'AUTHENTICATED_STORED_RECEIPTS_NOT_FRESH_REPLAY')
 def test_stale(self):
  h=self.v['head'];self.reserve();self.assertRaises(Invalid,W.reserve,self.root,self.k,h)
 def test_wrong_key(self):self.assertRaises(Invalid,W.inspect,self.root,b'z'*32,self.v['head'])
 def test_no_duplicate_reservation(self):self.reserve();self.assertRaises(Invalid,W.reserve,self.root,self.k,self.v['head'])
 def test_abandon_no_refund(self):
  self.reserve();old=self.v['reserved'];self.v=W.abandon(self.root,self.k,self.v['head']);self.assertEqual(old,self.v['reserved']);self.reserve();self.assertEqual(self.v['reserved'],self.p['total'])
 def test_no_retry_partial_directory(self):
  self.reserve();(self.root/'case-01').mkdir();self.assertRaises(Invalid,W.perform,self.root,self.k,self.v['head']);self.assertEqual(W.inspect(self.root,self.k,self.v['head'])['events'][0]['status'],'RESERVED')
 def test_failed_no_refund(self):
  self.reserve();old=self.v['reserved'];
  with patch.object(W.S,'run',side_effect=ValueError('injected')):self.perform()
  self.assertEqual(self.v['events'][0]['status'],'FAILED');self.assertEqual(self.v['reserved'],old)
 def test_tamper_state(self):
  f=self.root/'workspace.json';r=load(f.read_bytes());r['state']['plan']['work']=17;f.write_bytes(canonical(r));self.assertRaises(Invalid,W.inspect,self.root,self.k,self.v['head'])
 def test_report_tamper(self):
  self.reserve();self.perform();f=self.root/'case-01/report.json';r=load(f.read_bytes(),W.S.MAX_REPORT);r['records'][0]['response']['result_is_previous_commit']=not r['records'][0]['response']['result_is_previous_commit'];v=r['records'][0]['response'];v['response_sha256']=W.sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:x for k,x in v.items() if k!='response_sha256'}));r['report_sha256']=W.S.report_hash(r);W.S.validate_report(r);f.write_bytes(canonical(r));self.assertRaises(Invalid,W.inspect,self.root,self.k,self.v['head'])
 def test_scope_receipt_binding(self):
  self.reserve();self.perform();s,_=W.read(self.root,self.k,self.v['head']);f=self.root/'case-01/report.json';r=load(f.read_bytes(),W.S.MAX_REPORT);v=r['records'][0]['response'];v['result_is_previous_commit']=not v['result_is_previous_commit'];v['response_sha256']=W.sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:x for k,x in v.items() if k!='response_sha256'}));r['report_sha256']=W.S.report_hash(r);W.S.validate_report(r);f.write_bytes(canonical(r));self.assertRaises(Invalid,W.verify_case,self.root,s,0)
 def test_stop_no_refund(self):
  self.reserve();e=threading.Event();e.set();self.v=W.perform(self.root,self.k,self.v['head'],e);self.assertEqual(self.v['events'][0]['status'],'FAILED');self.assertEqual(self.v['reserved'],W.S.budget(1,9))
 def test_wrong_path(self):
  other=self.root.parent/'other';os.rename(self.root,other);self.assertRaises(Invalid,W.inspect,other,self.k,self.v['head'])
if __name__=='__main__':unittest.main()
