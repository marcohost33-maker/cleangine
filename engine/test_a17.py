import unittest,tempfile,copy,os,time
from pathlib import Path
from a17_studio_core import *
from a17_viewer import render
class Core(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.o=template('companion-4');cls.s=Session.create(Path(cls.tmp.name)/'run',cls.o);cls.s.compute();cls.r=cls.s.query()
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_matrix_roundtrip(self):
        for name in ('companion-4','companion-6','companion-8','householder-6','householder-8','diagonal','jordan'):
            o=template(name);self.assertEqual(model(matrix_text(o),' '.join(o['domain']),o['epsilon'],o['depth'],o['budget'],o['target_unknown']),o)
    def test_complex(self):self.assertEqual(model('1/2,-3/4','-3 3 -3 3','0',0,1,'1')['matrix'],[[['1/2','-3/4']]])
    def test_invalid(self):
        for x in ('1.0','1/0','1/2,0,0','1 2','2/4','1e3'):
            with self.subTest(x=x),self.assertRaises(Invalid):model(x,'-3 3 -3 3','1/2',0,1,'1')
    def test_actual_interval(self):self.assertEqual(validate_partition(self.o,self.r)['area']['interval'],['9/2','36'])
    def test_geometry(self):
        g=geometry(self.o,self.r);self.assertEqual((g['width'],g['height']),(1,1));self.assertAlmostEqual(sum(c['w']*c['h'] for c in g['cells']),1)
    def mutate(self,fn):
        r=copy.deepcopy(self.r);fn(r);r['response_sha256']=sha(b'CG-A16-RESPONSE-V1\0'+canonical({k:v for k,v in r.items() if k!='response_sha256'}));return r
    def test_area_tamper(self):
        with self.assertRaises(Invalid):validate_partition(self.o,self.mutate(lambda r:r['data']['area'].update(interval=['0','36'])))
    def test_cell_tamper(self):
        with self.assertRaises(Invalid):validate_partition(self.o,self.mutate(lambda r:r['data']['cells'][0].update(box=['0','1','0','1'])))
    def test_missing(self):
        with self.assertRaises(Invalid):validate_partition(self.o,self.mutate(lambda r:r['data']['cells'].pop()))
    def test_duplicate(self):
        with self.assertRaises(Invalid):validate_partition(self.o,self.mutate(lambda r:r['data']['cells'].append(r['data']['cells'][0])))
    def test_scope(self):
        with self.assertRaises(Invalid):validate_partition(self.o,self.mutate(lambda r:r.update(fresh_replay=True)))
    def test_claim(self):
        with self.assertRaises(Invalid):validate_partition(template('jordan'),self.r)
    def test_html(self):
        h=render(self.o,self.r);self.assertIn('[9/2; 36]',h);self.assertIn('keine Authentifizierung',h);self.assertNotIn('<script',h);self.assertIn('UNKNOWN',h)
    def test_create_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x';publish_new(p,b'a');
            with self.assertRaises(FileExistsError):publish_new(p,b'b')
            self.assertEqual(p.read_bytes(),b'a')
    def test_attach(self):
        s=Session.attach(self.s.folder,self.s.pin);self.assertEqual(s.claim,self.o)
        with self.assertRaises(Invalid):Session.attach(self.s.folder,'0'*64)
    def test_recovery_end_to_end(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);s=Session.create(p/'run',template('diagonal'));s.compute();r=s.query();b=s.backup(p/'backup');old=s.status();s.activate(p/'backup',b['database_sha256'],p/'restored');new=s.status();self.assertEqual(old['authority']['reserved'],new['authority']['reserved']);self.assertEqual(new['register']['generation'],1);self.assertEqual(s.query()['data'],r['data']);s.compute();self.assertEqual(s.status()['authority']['status'],'COMMITTED')
    def test_failed_stale(self):
        with tempfile.TemporaryDirectory() as d:
            s=Session.create(Path(d)/'run',template('diagonal'));t=Session.attach(s.folder,s.pin);s.compute();
            with self.assertRaises(Invalid):t.compute()
            self.assertTrue(t.blocked)
            with self.assertRaises(Invalid):t.compute()
    def test_export_no_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            s=Session.create(Path(d)/'run',template('diagonal'))
            with self.assertRaises(Invalid):s.export(Path(d)/'x.html')
    def test_replay_and_query_reservation(self):
        with tempfile.TemporaryDirectory() as d:
            s=Session.create(Path(d)/'run',template('diagonal'));s.compute();a=s.status()['authority']['reserved'];s.query();b=s.status()['authority']['reserved'];self.assertEqual(b['cpu_s']-a['cpu_s'],2);self.assertEqual(b['wall_s']-a['wall_s'],5);s.replay();self.assertIsNone(s.response);self.assertGreater(s.status()['authority']['reserved']['arithmetic_calls'],b['arithmetic_calls'])
if __name__=='__main__':unittest.main()
