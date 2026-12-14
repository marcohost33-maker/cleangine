import unittest,copy,json
from fractions import Fraction as F
from pathlib import Path
from a4 import *
from math_rules import *
class TestA4(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.o=load(Path('jordan_claim.json').read_bytes());cls.c=load(Path('jordan_certificate.json').read_bytes(),MAX_CERT);cls.p=build(cls.o,cls.c)
 def test_replay(self):self.assertEqual(verify(self.o,self.c,self.p)['tie_break'],'VERIFIED_FIXED_POLICY')
 def test_front(self):
    self.assertEqual(len(self.p['front']),19);self.assertEqual(self.p['front'][-1]['unknown'],'1/4')
 def test_max_l(self):
    r=next(x for x in self.p['front'] if x['leaves']==8);self.assertEqual((r['lower'],r['upper']),('9/2','207/8'))
 def test_eff(self):self.assertEqual(self.p['front'][self.p['efficiency_index']]['leaves'],19)
 def test_tie_mutation(self):
    p=copy.deepcopy(self.p);r=next(x for x in p['front'] if x['leaves']==8);r.update(lower='27/8',upper='99/4');p['root']=digest({k:v for k,v in p.items() if k!='root'});self.assertRaises(Invalid,verify,self.o,self.c,p)
 def test_code_mutation(self):
    p=copy.deepcopy(self.p);p['front'][-1]['tree_code']='0';p['root']=digest({k:v for k,v in p.items() if k!='root'});self.assertRaises(Invalid,verify,self.o,self.c,p)
 def test_extra(self):p=dict(self.p,extra=1);self.assertRaises(Invalid,verify,self.o,self.c,p)
 def test_float(self):self.assertRaises(Invalid,enc,1.0)
 def test_bool(self):self.assertRaises(Invalid,enc,True)
 def test_unicode(self):self.assertRaises(Invalid,enc,'ä')
 def test_canonical(self):self.assertEqual(enc({'z':1,'a':'1/2'}),b'{"a":"1/2","z":1}')
 def test_binding(self):
    o=copy.deepcopy(self.o);o['budget']=64;self.assertRaises(Invalid,verify,o,self.c,self.p)
 def test_outside_center(self):self.assertFalse(disk_contained(10,0,F(1),(-3,3,-3,3)))
 def test_tangent(self):self.assertTrue(disk_contained(0,0,1,(-1,1,-1,1)));self.assertFalse(disk_contained(0,0,1,(-1,1,-1,1),True))
 def test_jordan_clip(self):self.assertFalse(disk_contained(-1,0,F(17,4),(-3,3,-3,3)))
 def test_ritz(self):
    delta=F(50,101);r=F(25,10201);self.assertEqual(ritz_bound(r,delta,2,3),F(1,50));self.assertLess(2*r/delta,F(2,101))
 def test_ritz_bad(self):self.assertRaises(Invalid,ritz_bound,F(1),F(0),1,2)
 def test_small_configs(self):
    for d,b in [(2,4),(3,8),(4,16),(5,32),(6,8),(6,16),(6,19),(6,64)]:
        o=dict(self.o,depth=d,budget=b);q=parse(o);c=solve_a3(o);m=map_of(c);self.assertEqual(optimize(q,m),replay(q,m))
if __name__=='__main__':unittest.main()
