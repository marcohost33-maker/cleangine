import unittest,json,random,copy,tempfile
from pathlib import Path
from fractions import Fraction as F
import a14_checker as A,a14_gate as G,a9_partition as B,cg_verify as V,a8_reference as R,poly_cert as P
from cg_contract import canonical,sha,parse,area
ROOT=Path(__file__).resolve().parent

def fixture(name='companion-4'):
    d=json.loads((ROOT/'proofs_a9'/f'{name}.json').read_text());return d['claim'],d['certificate']
def rehash(c):c['digest']=B.identity(c);return c
def claim(matrix,domain,eps='1',depth=4,budget=16):return {'schema':'cg-a3-claim-v1','matrix':matrix,'domain':domain,'epsilon':eps,'depth':depth,'budget':budget,'target_unknown':'0'}
def cert(o,leaves,interval,bank=None):return rehash({'schema':'cg-a9-partition-v1','claim_sha256':sha(canonical(o)),'bank':bank or [],'leaves':leaves,'interval':interval,'parent':None,'release':'HOLD'})
def row(k,t,m,**kw):return {'path':k,'proof':{'tag':t,'method':m,**kw}}
class TestA14(unittest.TestCase):
    def test_all_24_archives(self):
        for p in sorted((ROOT/'proofs_a9').glob('*.json')):
            d=json.loads(p.read_text())
            if 'claim' not in d:continue
            a=A.verify(d['claim'],d['certificate']);self.assertEqual(a['interval'],d['receipt']['interval']);self.assertEqual(a['unknown_fraction'],d['receipt']['unknown_fraction'])
    def test_dyadic_geometry(self):
        o,c=fixture();q=parse(o)
        import itertools
        for d in range(5):
            for p in itertools.product('0123',repeat=d):
                k=''.join(p);self.assertEqual(A.box(q,k),B.box_for(q,k))
    def test_independent_controls(self):
        for name in ['companion-3','companion-4','companion-6','companion-8','householder-3','householder-4','householder-6','householder-8']:
            o,c=fixture(name);q=parse(o)
            for x in c['leaves']:
                p=x['proof']
                if p['method']!='COUPLED_BERNSTEIN':continue
                b=A.box(q,x['path']);w=c['bank'][p['proof']];v,r,_,_=A.witness(q,canonical(w));self.assertEqual(A.controls(q,b,v,r),R.controls(q,b,w))
    def test_gram_controls_exact(self):
        r=random.Random(1402)
        for k in range(12):
            n=1+k%4;o=claim([[[str(F(r.randrange(-6,7),3)),str(F(r.randrange(-6,7),5))] for j in range(n)] for i in range(n)],['-2/3','5/7','-1/5','2/3'],'2/3');q=parse(o);b=q.domain;dx=b[1]-b[0];dy=b[3]-b[2]
            for (i,j),h in zip(((i,j) for i in range(3) for j in range(3)),V.bernstein_controls(q,b)):
                z=(b[0]+dx*i/2,b[2]+dy*j/2);shift=((dx**2 if i==1 else F(0))+(dy**2 if j==1 else F(0)))/4
                g=A.gram(q,z,shift);self.assertTrue(all(type(x) is F for row in g for x in row));self.assertEqual(g,h)
    def test_normalized_complex_polynomial(self):
        r=random.Random(1403);o=claim([[['0','0']]],['-2/3','5/7','-1/5','2/3']);q=parse(o);b=q.domain
        for k in range(40):
            p=tuple((F(r.randrange(-6,7),3),F(r.randrange(-6,7),7)) for _ in range(k%5+1));a=A.normalized(p,b);u=F(r.randrange(11),10);v=F(r.randrange(11),10);z=(b[0]+(b[1]-b[0])*u,b[2]+(b[3]-b[2])*v);h=A.Z
            for x in reversed(p):h=A.add(A.mul(h,z),x)
            self.assertEqual(h,A.csum(A.scale(x,u**i*v**j) for (i,j),x in a.items()))
    def test_ldl_differential(self):
        r=random.Random(1401)
        for i in range(120):
            n=1+i%8;h=[[F(r.randrange(-8,9),r.randrange(1,8)) for _ in range(n)] for _ in range(n)];h=[[h[i][j]+h[j][i] for j in range(n)] for i in range(n)]
            if i%3==0:h=[[sum(h[k][i]*h[k][j] for k in range(n))+int(i==j) for j in range(n)] for i in range(n)]
            self.assertEqual(A.positive(h),V.positive(h))
    def test_ldl_integer_and_invalid(self):
        self.assertTrue(A.positive([[2,1],[1,1]]));self.assertFalse(A.positive([[1,2],[2,1]]));self.assertFalse(A.positive([[1,1],[1,1]]))
        for x in ([[1,2],[1,1]],[[1.0]],[[True]]):
            with self.assertRaises(ValueError):A.positive(x)
    def test_diagonal_boundary(self):
        o=claim([[['0','0']]],['0','3/5','0','4/5']);c=cert(o,[row('','INSIDE','DIAGONAL')],['12/25','12/25']);self.assertEqual(A.verify(o,c)['interval'],c['interval']);c['leaves'][0]['proof']['tag']='OUTSIDE';c['interval']=['0','0'];
        with self.assertRaises(ValueError):A.verify(o,rehash(c))
    def test_jordan(self):
        o=claim([[['0','0'],['2','0']],[['0','0'],['0','0']]],['0','1','0','1']);c=cert(o,[row('','INSIDE','JORDAN')],['1','1']);self.assertEqual(A.verify(o,c)['interval'],['1','1']);self.assertEqual(B.verify(o,c)['interval'],['1','1'])
    def test_vector(self):
        o=claim([[['0','0']]],['0','1/2','0','1/2']);c=cert(o,[row('','INSIDE','VECTOR',witness=[['1','0']])],['1/4','1/4']);A.verify(o,c);c['leaves'][0]['proof']['witness']=[['0','0']]
        with self.assertRaises(ValueError):A.verify(o,rehash(c))
    def test_invalid_interval(self):
        o,c=fixture();c['interval']=['0','0']
        with self.assertRaises(ValueError):A.verify(o,rehash(c))
    def test_overlap_and_cover(self):
        o=claim([[['0','0']]],['0','1','0','1'])
        for leaves in [[row('0','UNKNOWN','NONE')],[row('0','UNKNOWN','NONE'),row('2','UNKNOWN','NONE')],[row('0','UNKNOWN','NONE'),row('0','UNKNOWN','NONE')],[row('','UNKNOWN','NONE'),row('1','UNKNOWN','NONE')]]:
            with self.assertRaises(ValueError):A.verify(o,cert(o,leaves,['0','1']))
    def test_axis_mixed_geometrically_valid(self):
        o=claim([[['0','0']]],['0','1','0','1']);c=cert(o,[row('00','UNKNOWN','NONE'),row('01','UNKNOWN','NONE'),row('20','UNKNOWN','NONE'),row('21','UNKNOWN','NONE')],['0','1'])
        with self.assertRaises(ValueError):A.verify(o,c)
        # Four quadrants encoded by mixed first axes, geometrically disjoint full cover.
        c=cert(o,[row('02','UNKNOWN','NONE'),row('03','UNKNOWN','NONE'),row('21','UNKNOWN','NONE'),row('31','UNKNOWN','NONE')],['0','1'])
        with self.assertRaisesRegex(ValueError,'A14_AXIS'):A.verify(o,c)
    def test_invalid_factor(self):
        o,c=fixture();w=c['bank'][0];w['vector_roots'][0]=[['999','0']]
        with self.assertRaises(ValueError):A.verify(o,rehash(c))
    def test_invalid_basis(self):
        o,c=fixture('householder-4');w=c['bank'][0];w['basis'][0][0]='99'
        with self.assertRaises(ValueError):A.verify(o,rehash(c))
    def test_false_coupled(self):
        o,c=fixture('companion-4');p=next(x['proof'] for x in c['leaves'] if x['proof']['method']=='COUPLED_BERNSTEIN');q=parse(o);w=copy.deepcopy(c['bank'][p['proof']]);w['vector']=[[['0','0']] for _ in range(q.n)];w['vector_roots']=[None]*q.n;w['residual_roots']=[None]*q.n;c['bank'][p['proof']]=w
        with self.assertRaises(ValueError):A.verify(o,rehash(c))
    def test_refinement(self):
        o=claim([[['0','0']]],['0','1','0','1']);old=cert(o,[row('','UNKNOWN','NONE')],['0','1']);new=cert(o,[row('0','UNKNOWN','NONE'),row('1','UNKNOWN','NONE')],['0','1']);new['parent']=old['digest'];rehash(new);self.assertEqual(A.verify(o,new,old)['transition'],'VERIFIED_REFINEMENT');new['parent']='0'*64
        with self.assertRaises(ValueError):A.verify(o,rehash(new),old)
    def test_real_histories(self):
        for name in ('companion-4','grcar-4','householder-6'):
            o=json.loads((ROOT/'checkpoint_chain'/f'{name}-claim.json').read_text());old=None
            for i in range(1,5):
                d=json.loads((ROOT/'checkpoint_chain'/f'{name}-epoch-{i}.json').read_text());c=d.get('certificate',d)
                if old is not None and c['digest']==old['digest']:
                    self.assertEqual(canonical(c),canonical(old));continue
                A.verify(o,c,old);old=c
    def test_bounded_gate(self):
        o,c=fixture()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'claim';p.write_bytes(canonical(o));x=Path(d)/'certificate';x.write_bytes(canonical(c));r=G.run(p,x);self.assertEqual(r['independent']['interval'],c['interval']);self.assertEqual(r['formal'],'NOT_RUN');c['interval']=['0','0'];x.write_bytes(canonical(rehash(c)))
            with self.assertRaises(ValueError):G.run(p,x)
    def test_sqrt_brackets(self):
        r=random.Random(14)
        for i in range(256):
            x=F(r.randrange(0,10**24),r.randrange(1,10**24));l,h=A.sqrt_bounds(x);self.assertLessEqual(l*l,x);self.assertLessEqual(x,h*h);self.assertEqual((l,h),P.sqrt_bounds(x))
if __name__=='__main__':unittest.main()
