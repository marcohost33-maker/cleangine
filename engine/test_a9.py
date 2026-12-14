import unittest,copy,tempfile,subprocess,sys,time,os
from unittest.mock import patch
from cg_contract import *
from families import make
import a9_partition as V,a9_search as G,a9_runner as R,a8_anytime as A,a8_verify as AV
class A9(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.o=dict(make('companion',4)['claim'],depth=4,budget=16);cls.c,cls.t=G.generate(cls.o,17);cls.d,cls.u=G.generate(cls.o,16,cls.c)
 def mutated(self,fn,reason,old=None):
    c=copy.deepcopy(self.d);fn(c);c['digest']=V.identity(c)
    with self.assertRaisesRegex(Invalid,reason):V.verify(self.o,c,old)
 def test_resume(self):
    r=V.verify(self.o,self.d,self.c);self.assertEqual(r['transition'],'VERIFIED_REFINEMENT');self.assertLess(F(r['unknown_fraction']),F(V.verify(self.o,self.c)['unknown_fraction']))
 def test_probe_bounds(self):self.assertLessEqual(self.t['epoch_probes_reported'],17);self.assertLessEqual(self.u['epoch_probes_reported'],16)
 def test_parent(self):self.mutated(lambda c:c.update(parent='0'*64),'PARENT_BINDING',self.c)
 def test_digest(self):
    c=copy.deepcopy(self.c);c['digest']='0'*64
    with self.assertRaisesRegex(Invalid,'DIGEST'):V.verify(self.o,c)
 def test_drop(self):self.mutated(lambda c:c['leaves'].pop(),'PARTITION_AXIS|MISSING_LEAF')
 def test_duplicate(self):self.mutated(lambda c:c['leaves'].append(c['leaves'][0]),'DUPLICATE_PATH|LEAF_COUNT')
 def test_overlap(self):self.mutated(lambda c:c['leaves'].insert(0,{'path':'','proof':{'tag':'UNKNOWN','method':'NONE'}}),'EXTRA_LEAF|INTERVAL')
 def test_interval(self):self.mutated(lambda c:c.update(interval=['0','36']),'INTERVAL')
 def test_bad_claim(self):self.mutated(lambda c:c.update(claim_sha256='1'*64),'CLAIM_BINDING')
 def test_wrong_type(self):self.mutated(lambda c:c['leaves'][0].update(path=1),'PATH')
 def test_coarsen(self):
    c=copy.deepcopy(self.c);c['parent']=self.d['digest'];c['digest']=V.identity(c)
    with self.assertRaisesRegex(Invalid,'CERTIFIED_LEAF_CHANGED|NOT_REFINEMENT'):V.verify(self.o,c,self.d)
 def test_proof_forgery(self):
    c,_=G.generate(self.o,1);c['leaves'][0]['proof']={'tag':'INSIDE','method':'COUPLED_BERNSTEIN','proof':0};c['digest']=V.identity(c)
    with self.assertRaisesRegex(Invalid,'FALSE_POLYNOMIAL_PROOF'):V.verify(self.o,c)
 def test_a8_telemetry_scope(self):
    c=A.generate(self.o,65);c['trace'][0]['probes']=2;c['digest']=A.digest(c);self.assertEqual(AV.verify(self.o,c)['telemetry'],'UNVERIFIED_GENERATOR_REPORT')
 def test_input_bits(self):
    o=dict(self.o,epsilon='65536')
    with self.assertRaisesRegex(Invalid,'INPUT_BITS'):R.admission(o,16)
 def test_worker_resume_and_parent(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'claim';c=Path(d)/'checkpoint';p.write_bytes(canonical(self.o));x=R.execute(p,c,17);y=R.execute(p,c,16,expected=x['certificate']['digest']);self.assertEqual(y['receipt']['transition'],'VERIFIED_REFINEMENT');self.assertEqual(y['certificate'],self.d);old=c.read_bytes()
        with self.assertRaisesRegex(Invalid,'EXPECTED_PARENT'):R.execute(p,c,16,expected=x['certificate']['digest'])
        self.assertEqual(c.read_bytes(),old)
 def test_bad_receipt(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'claim';c=Path(d)/'checkpoint';p.write_bytes(canonical(self.o));R.execute(p,c,1);s=load(c.read_bytes(),R.CAP);s['receipt']['unknown_fraction']='0';c.write_bytes(canonical(s));old=c.read_bytes()
        with self.assertRaisesRegex(Invalid,'STORED_RECEIPT_MISMATCH'):R.execute(p,c,17)
        self.assertEqual(c.read_bytes(),old)
 def test_atomic_replace_failure(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'checkpoint';p.write_bytes(b'old')
        with patch('a9_runner.os.replace',side_effect=OSError('test')):
            with self.assertRaises(OSError):R.atomic(p,b'new')
        self.assertEqual(p.read_bytes(),b'old');self.assertEqual(list(Path(d).iterdir()),[p])
 def test_uncertain_durability(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'checkpoint';p.write_bytes(b'old')
        with patch('a9_runner.os.fsync',side_effect=[None,OSError('directory')]):
            with self.assertRaisesRegex(Invalid,'COMMIT_DURABILITY_UNCERTAIN'):R.atomic(p,b'new')
        self.assertEqual(p.read_bytes(),b'new')
 def test_lock(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'cp'
        with R.lock(p):
            with self.assertRaisesRegex(Invalid,'CHECKPOINT_BUSY'):
                with R.lock(p):pass
 def test_timeout_preserves(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'claim';c=Path(d)/'checkpoint';p.write_bytes(canonical(self.o));R.execute(p,c,1);old=c.read_bytes()
        with patch('a9_runner.worker',side_effect=Invalid('WORKER_TIMEOUT')):
            with self.assertRaisesRegex(Invalid,'WORKER_TIMEOUT'):R.execute(p,c,17)
        self.assertEqual(c.read_bytes(),old)
 def test_actual_deadline(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'claim';p.write_bytes(canonical(self.o))
        with self.assertRaisesRegex(Invalid,'WORKER_TIMEOUT|DEADLINE'):R.worker('generate',p,'-',65,time.monotonic()+.001,256,15)
 def test_memory_limit(self):
    code='import resource; resource.setrlimit(resource.RLIMIT_AS,(64*1024**2,64*1024**2)); bytearray(128*1024**2)'
    p=subprocess.run([sys.executable,'-ESsB','-c',code],capture_output=True,timeout=5);self.assertNotEqual(p.returncode,0);self.assertIn(b'MemoryError',p.stderr)
 def test_cpu_limit(self):
    code='import resource; resource.setrlimit(resource.RLIMIT_CPU,(1,1));\nwhile True: pass'
    p=subprocess.run([sys.executable,'-ESsB','-c',code],capture_output=True,timeout=5);self.assertLess(p.returncode,0)
 def test_output_limit(self):
    with tempfile.TemporaryFile() as f:
        code='import resource,sys;resource.setrlimit(resource.RLIMIT_FSIZE,(1024,1024));sys.stdout.buffer.write(b"x"*4096);sys.stdout.flush()'
        p=subprocess.run([sys.executable,'-ESsB','-c',code],stdout=f,stderr=subprocess.PIPE,timeout=5);self.assertNotEqual(p.returncode,0);self.assertLessEqual(f.tell(),1024)
 def test_noop_preserves_checkpoint(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'claim';c=Path(d)/'checkpoint';p.write_bytes(canonical(dict(self.o,budget=1)));a=R.execute(p,c,1);before=c.read_bytes();b=R.execute(p,c,4,expected=a['certificate']['digest']);self.assertEqual(b['operation']['status'],'UNCHANGED');self.assertEqual(b['operation']['telemetry']['epoch_probes_reported'],0);self.assertEqual(before,c.read_bytes())
 def test_inspect_readonly(self):
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'claim';c=Path(d)/'checkpoint';p.write_bytes(canonical(self.o));R.execute(p,c,17);R.execute(p,c,16);before=c.read_bytes();r=R.inspect(p,c);self.assertEqual(r['transition'],'HISTORICAL_NOT_REPLAYED');self.assertEqual(before,c.read_bytes())
if __name__=='__main__':unittest.main()
