"""Candidate generation: exact complex Schur complements; finite Pareto DP."""
from cg_contract import *
from cg_math import C
from functools import lru_cache
import sys
ZERO=C();ONE=C(F(1))
@lru_cache(maxsize=32)
def base_gram(a):
    n=len(a);m=[[C(*z) for z in row] for row in a]
    return tuple(tuple(sumc(m[k][i].conj()*m[k][j] for k in range(n)) for j in range(n)) for i in range(n))
def gram(q,z,shift=F(0)):
    # Expand (zI-A)* (zI-A) once; exact rational arithmetic.
    a=q.a;g=base_gram(a);w=C(*z);wc=w.conj();d=w.abs2()-q.eps**2-shift
    return [[g[i][j]-wc*C(*a[i][j])-w*C(*a[j][i]).conj()+(C(d) if i==j else ZERO) for j in range(q.n)] for i in range(q.n)]
def sumc(xs):
    s=ZERO
    for x in xs:s=s+x
    return s

def schur(h):
    """Return None iff PD; otherwise a nonzero v with v*Hv <= 0."""
    n=len(h);p=h[0][0].r
    if p<=0:return [ONE]+[ZERO]*(n-1)
    if n==1:return None
    s=[[h[i][j]-(h[i][0]*h[0][j]).divreal(p) for j in range(1,n)] for i in range(1,n)]
    v=schur(s)
    if v is None:return None
    return [(-sumc(h[0][j+1]*v[j] for j in range(n-1))).divreal(p)]+v

def norm_test(q,z,v):
    w=[C(*z)*v[i]-sumc(C(*q.a[i][j])*v[j] for j in range(q.n)) for i in range(q.n)]
    return sum(x.abs2() for x in w)<=q.eps**2*sum(x.abs2() for x in v)
def dist(b,c):
    return (sum(max(l-z,z-h,F(0))**2 for l,h,z in ((b[0],b[1],c[0]),(b[2],b[3],c[1]))),sum(max(abs(l-z),abs(h-z))**2 for l,h,z in ((b[0],b[1],c[0]),(b[2],b[3],c[1]))))
def diag(q,b):
    if any(q.a[i][j]!=(0,0) for i in range(q.n) for j in range(q.n) if i!=j):return None
    ds=[dist(b,q.a[i][i]) for i in range(q.n)];e=q.eps**2
    if any(hi<=e for lo,hi in ds):return {'tag':'INSIDE','method':'DIAGONAL'}
    if all(lo>e for lo,hi in ds):return {'tag':'OUTSIDE','method':'DIAGONAL'}
    return None

def jordan(q,b):
    if q.n!=2 or q.a[0][0]!=q.a[1][1] or (q.a[0][1]!=(0,0) and q.a[1][0]!=(0,0)):return None
    e=q.eps;beta2=sum(v*v for z in (q.a[0][1],q.a[1][0]) for v in z);lo,hi=dist(b,q.a[0][0]);le=lambda t:t<=e*e or (t-e*e)**2<=e*e*beta2
    if le(hi):return {'tag':'INSIDE','method':'JORDAN'}
    if not le(lo):return {'tag':'OUTSIDE','method':'JORDAN'}
    return None

def bernstein_out(q,b):
    # Tensor degree (2,2), exact Gram control matrices.
    x0,x1,y0,y1=b; xs=(x0,(x0+x1)/2,x1);ys=(y0,(y0+y1)/2,y1)
    for i,x in enumerate(xs):
        for j,y in enumerate(ys):
            shift=((x1-x0)**2/4 if i==1 else F(0))+((y1-y0)**2/4 if j==1 else F(0))
            if schur(gram(q,(x,y),shift)) is not None:return False
    return True

def classify(q,b):
    hit=diag(q,b) or jordan(q,b)
    if hit:return hit
    z=((b[0]+b[1])/2,(b[2]+b[3])/2);v=schur(gram(q,z))
    if v is not None and all(norm_test(q,c,v) for c in corners(b)):
        w=[[str(x.r),str(x.i)] for x in v]
        if all(len(s)<=2048 for a in w for s in a):return {'tag':'INSIDE','method':'VECTOR','witness':w}
    if v is not None:return {'tag':'UNKNOWN','method':'NONE'}
    r2=((b[1]-b[0])**2+(b[3]-b[2])**2)/4
    if all(schur(gram(q,c,r2)) is None for c in corners(b)):return {'tag':'OUTSIDE','method':'AFFINE'}
    if bernstein_out(q,b):return {'tag':'OUTSIDE','method':'BERNSTEIN22'}
    return {'tag':'UNKNOWN','method':'NONE'}

def solve(o):
    q=parse(o);total=area(q.domain);states=0;records={};digests={}
    @lru_cache(None)
    def rec(b,d):
        nonlocal states
        states+=1;leaf=classify(q,b);records[(b,d)]=leaf;v={1:(area(b) if leaf['tag']=='UNKNOWN' else F(0),leaf)}
        if d and q.budget>1 and leaf['tag']=='UNKNOWN':
            for ax in (0,1):
                l,r=split(b,ax)
                for n,u,t in rec(l,d-1):
                    for m,w,s in rec(r,d-1):
                        if n+m<=q.budget and (n+m not in v or u+w<v[n+m][0]):v[n+m]=(u+w,{'axis':ax,'children':[t,s]})
        best=None;out=[]
        for n,(u,t) in sorted(v.items()):
            if best is None or u<best:out.append((n,u,t));best=u
        children=[]
        if d and q.budget>1 and leaf['tag']=='UNKNOWN':
            for ax in (0,1):
                for cb in split(b,ax):children.append(digests[cb,d-1])
        digests[b,d]=sha(canonical({'profile':'cg-a3-node-v1','box':[str(x) for x in b],'depth':d,'leaf':leaf,'front':[[n,str(u/total)] for n,u,t in out],'children':children}))
        return tuple(out)
    front=rec(q.domain,q.depth)
    def item(x):return {'leaves':x[0],'unknown_fraction':str(x[1]/total),'tree':x[2]}
    return {'schema':'cg-a3-certificate-v1','claim':o,'claim_sha256':sha(canonical(o)),'classifier':'DIAGONAL_JORDAN_VECTOR_AFFINE_BERNSTEIN_V1','front':[item(x) for x in front],'quality_index':len(front)-1,'efficiency_index':next((i for i,x in enumerate(front) if x[1]/total<=q.target),None),'states':states,'root_merkle':digests[q.domain,q.depth],'search_map':[{'box':[str(x) for x in b],'remaining_depth':d,'leaf':leaf} for (b,d),leaf in sorted(records.items())],'optimality':'GENERATOR_FIXED_CLASSIFIER_CLAIM','release':'HOLD'}
def main():
    try:
        need(len(sys.argv)==2,'USAGE: python -B cg_generate.py claim.json');o=load(read(sys.argv[1],MAX_INPUT));r=solve(o);b=canonical(r);need(len(b)+1<=MAX_CERT,'OUTPUT_LIMIT');sys.stdout.buffer.write(b+b'\n');return 0
    except (ValueError,OSError,OverflowError,TypeError,RecursionError) as e:print(json.dumps({'status':'ERROR','reason':str(e),'release':'HOLD'}),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
