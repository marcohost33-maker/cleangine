"""Third exact arithmetic path for A9 partitions, standalone post-verification.
Shares only the strict input contract; no generator, native library, or old verifier.
Trusted local input; run with OS resource limits for expensive proofs.
"""
from cg_contract import F,need,keys,integer,rat,cpair,parse,canonical,sha,MAX_CERT,MAX_INPUT,load,read
from math import comb,isqrt
from itertools import combinations
from functools import lru_cache
Z=(F(0),F(0)); I=(F(1),F(0))
def add(a,b): return a[0]+b[0],a[1]+b[1]
def mul(a,b): return a[0]*b[0]-a[1]*b[1],a[0]*b[1]+a[1]*b[0]
def scale(a,s): return a[0]*s,a[1]*s
def norm(a): return a[0]*a[0]+a[1]*a[1]
def csum(seq):
    r=Z
    for a in seq:r=add(r,a)
    return r
def powers(z,d):
    r=[I]
    for _ in range(d):r.append(mul(r[-1],z))
    return r
def trim(p):
    p=list(p)
    while len(p)>1 and p[-1]==Z:p.pop()
    return tuple(p)
def area(b):return (b[1]-b[0])*(b[3]-b[2])
def box(q,path):
    need(type(path) is str and len(path)<=q.depth and all(x in '0123' for x in path),'A14_PATH')
    # Compose dyadic integer offsets, independent of recursive split().
    a=[0,0];d=[1,1]
    for x in path:
        j,k=divmod(int(x),2);a[j]=2*a[j]+k;d[j]*=2
    out=[]
    for j in range(2):
        l,h=q.domain[2*j:2*j+2];w=(h-l)/d[j];out.extend((l+w*a[j],l+w*(a[j]+1)))
    return tuple(out)
def corners(b):return [(x,y) for x in b[:2] for y in b[2:]]
def distance(b,z):
    lo=hi=F(0)
    for j in range(2):
        l,h=b[2*j:2*j+2];v=z[j];near=min(max(v,l),h);lo+=(v-near)**2;hi+=max(abs(v-l),abs(v-h))**2
    return lo,hi
def roots_check(p,raw,n):
    if raw is None:return None
    need(type(raw) is list and len(raw)==len(p)-1 and len(raw)<=n,'A14_ROOTS')
    roots=tuple(cpair(r,256) for r in raw);a=[p[-1]]
    for r in roots:
        b=[Z]*(len(a)+1)
        for j,v in enumerate(a):b[j]=add(b[j],scale(mul(v,r),-1));b[j+1]=add(b[j+1],v)
        a=b
    need(tuple(a)==p,'A14_FACTOR_IDENTITY');return roots
@lru_cache(maxsize=32)
def witness(q,raw):
    p=load(raw,MAX_CERT);keys(p,'basis vector vector_roots residual_roots');n=q.n
    for k in ('vector','vector_roots','residual_roots'):need(type(p[k]) is list and len(p[k])==n,'A14_VECTOR_SHAPE')
    U=p['basis'];A=q.a
    if U is not None:
        need(type(U) is list and len(U)==n and all(type(row) is list and len(row)==n for row in U),'A14_BASIS')
        U=tuple(tuple(rat(x,256) for x in row) for row in U)
        need(all(sum(U[k][i]*U[k][j] for k in range(n))==int(i==j) for i in range(n) for j in range(n)),'A14_ORTHOGONAL')
        # Direct double contraction, not A13's two matrix products.
        A=tuple(tuple(csum(scale(q.a[k][l],U[k][i]*U[l][j]) for k in range(n) for l in range(n)) for j in range(n)) for i in range(n))
    v=[]
    for row in p['vector']:
        need(type(row) is list and 1<=len(row)<=n,'A14_POLY_SIZE');a=tuple(cpair(x,256) for x in row);need(a==trim(a),'A14_TRAILING_ZERO');v.append(a)
    d=max(map(len,v));r=[]
    for i in range(n):
        a=[Z]*(d+1)
        for k,x in enumerate(v[i]):a[k+1]=x
        for j in range(n):
            for k,x in enumerate(v[j]):a[k]=add(a[k],scale(mul(A[i][j],x),-1))
        r.append(trim(a))
    vf=tuple(roots_check(a,b,n) for a,b in zip(v,p['vector_roots']));rf=tuple(roots_check(a,b,n) for a,b in zip(r,p['residual_roots']))
    return tuple(v),tuple(r),vf,rf

def sqrt_bounds(x):
    need(x>=0,'A14_RADICAND');s=10**12;k=isqrt(x.numerator*s*s//x.denominator);lo=F(k,s);hi=lo if lo*lo==x else F(k+1,s)
    need(lo*lo<=x<=hi*hi,'A14_SQRT_INVARIANT');return lo,hi

def norm_bounds(p,roots,b):
    if roots is not None:
        l=h=norm(p[-1])
        for z in roots:
            x,y=distance(b,z);l*=x;h*=y
        return l,h
    c=((b[0]+b[1])/2,(b[2]+b[3])/2);rr=sqrt_bounds(((b[1]-b[0])**2+(b[3]-b[2])**2)/4)[1];pw=powers(c,len(p)-1)
    t=[csum(scale(mul(p[j],pw[j-k]),comb(j,k)) for j in range(k,len(p))) for k in range(len(p))]
    lo,hi=sqrt_bounds(norm(t[0]));err=sum(sqrt_bounds(norm(x))[1]*rr**j for j,x in enumerate(t[1:],1));return max(F(0),lo-err)**2,(hi+err)**2

def normalized(p,b):
    # Direct multinomial expansion of z = c + dx*u + i*dy*v.
    c=(b[0],b[2]);dx=b[1]-b[0];dy=b[3]-b[2];pw=powers(c,len(p)-1);out={}
    for k,a in enumerate(p):
        for i in range(k+1):
            for j in range(k-i+1):
                t=mul(mul(a,pw[k-i-j]),powers((F(0),F(1)),j)[-1]);t=scale(t,comb(k,i)*comb(k-i,j)*dx**i*dy**j);out[i,j]=add(out.get((i,j),Z),t)
    return {k:v for k,v in out.items() if v!=Z}

def norm_coeff(p):
    out={};a=list(p.items())
    for k,((i,j),x) in enumerate(a):
        for l in range(k,len(a)):
            (r,s),y=a[l];v=(x[0]*y[0]+x[1]*y[1])*(1 if k==l else 2);out[i+r,j+s]=out.get((i+r,j+s),F(0))+v
    return out

def margin(q,b,v,r):
    out={}
    for seq,factor in ((v,q.eps**2),(r,F(-1))):
        for p in seq:
            for k,x in norm_coeff(normalized(p,b)).items():out[k]=out.get(k,F(0))+factor*x
    return {k:x for k,x in out.items() if x}

def controls(q,b,v,r):
    m=2*max(len(p)-1 for p in v+r);a=margin(q,b,v,r)
    return tuple(tuple(sum(x*F(comb(i,k),comb(m,k))*F(comb(j,l),comb(m,l)) for (k,l),x in a.items() if k<=i and l<=j) for j in range(m+1)) for i in range(m+1))

def positive(h):
    # Rational Schur complement (LDL), no Bareiss, no native dependencies.
    h=[list(row) for row in h];n=len(h)
    need(n>0 and all(len(row)==n for row in h) and all(h[i][j]==h[j][i] for i in range(n) for j in range(i)),'A14_SYMMETRY')
    need(all(type(x) in (int,F) for row in h for x in row),'A14_EXACT_MATRIX');h=[[F(x) for x in row] for row in h]
    for k in range(n):
        p=h[k][k]
        if p<=0:return False
        for i in range(k+1,n):
            for j in range(i,n):h[i][j]=h[j][i]=h[i][j]-h[i][k]*h[j][k]/p
    return True

def gram(q,z,shift):
    n=q.n;M=[[add(scale(q.a[i][j],-1),z if i==j else Z) for j in range(n)] for i in range(n)]
    # Complex Gram first, then realification (different from legacy).
    H=[[csum(mul((M[k][i][0],-M[k][i][1]),M[k][j]) for k in range(n)) for j in range(n)] for i in range(n)]
    for i in range(n):H[i][i]=add(H[i][i],(-q.eps**2-shift,F(0)))
    return [[H[i][j][0] for j in range(n)]+[-H[i][j][1] for j in range(n)] for i in range(n)]+[[H[i][j][1] for j in range(n)]+[H[i][j][0] for j in range(n)] for i in range(n)]

def leaf(q,b,p,bank):
    need(type(p) is dict,'A14_LEAF');m=p.get('method');t=p.get('tag');need(t in ('INSIDE','OUTSIDE','UNKNOWN'),'A14_TAG')
    keys(p,'method tag proof' if m in ('POLY_VECTOR','COUPLED_BERNSTEIN') else 'method tag witness' if m=='VECTOR' else 'method tag')
    if m=='NONE':need(t=='UNKNOWN','A14_UNKNOWN');return t
    need(t!='UNKNOWN','A14_CLASSIFIED')
    if m in ('POLY_VECTOR','COUPLED_BERNSTEIN'):
        need(t=='INSIDE','A14_POLY_TAG');v,r,vf,rf=bank[integer(p['proof'],0,len(bank)-1)]
        if m=='POLY_VECTOR':
            lo=sum(norm_bounds(x,f,b)[0] for x,f in zip(v,vf));hi=sum(norm_bounds(x,f,b)[1] for x,f in zip(r,rf));ok=lo>0 and hi<=q.eps**2*lo
        else:ok=all(x>0 for row in controls(q,b,v,r) for x in row)
    elif m=='VECTOR':
        need(t=='INSIDE' and type(p['witness']) is list and len(p['witness'])==q.n,'A14_VECTOR');v=[cpair(x,2048) for x in p['witness']];nn=sum(norm(x) for x in v);ok=nn>0 and all(sum(norm(add(mul(z,v[i]),scale(csum(mul(q.a[i][j],v[j]) for j in range(q.n)),-1))) for i in range(q.n))<=q.eps**2*nn for z in corners(b))
    elif m=='DIAGONAL':
        need(all(q.a[i][j]==Z for i in range(q.n) for j in range(q.n) if i!=j),'A14_DIAGONAL');ds=[distance(b,q.a[i][i]) for i in range(q.n)];ok=any(h<=q.eps**2 for l,h in ds) if t=='INSIDE' else all(l>q.eps**2 for l,h in ds)
    elif m=='JORDAN':
        need(q.n==2 and q.a[0][0]==q.a[1][1] and (q.a[0][1]==Z or q.a[1][0]==Z),'A14_JORDAN');v=distance(b,q.a[0][0])[t=='INSIDE'];d=v-q.eps**2;ok=(d<=0 or d*d<=q.eps**2*(norm(q.a[0][1])+norm(q.a[1][0])))==(t=='INSIDE')
    elif m=='AFFINE':
        need(t=='OUTSIDE','A14_AFFINE_TAG');s=((b[1]-b[0])**2+(b[3]-b[2])**2)/4;ok=all(positive(gram(q,z,s)) for z in corners(b))
    elif m=='BERNSTEIN22':
        need(t=='OUTSIDE','A14_BERNSTEIN_TAG');dx=b[1]-b[0];dy=b[3]-b[2];ok=all(positive(gram(q,(b[0]+dx*i/2,b[2]+dy*j/2),(dx**2 if i==1 else F(0))/4+(dy**2 if j==1 else F(0))/4)) for i in range(3) for j in range(3))
    else:raise ValueError('A14_METHOD')
    need(ok,'A14_FALSE_PROOF:'+m);return t

def verify(o,c,previous=None):
    q=parse(o);keys(c,'schema claim_sha256 bank leaves interval parent digest release');need(c['schema']=='cg-a9-partition-v1' and c['release']=='HOLD','A14_PROFILE');need(c['claim_sha256']==sha(canonical(o)),'A14_CLAIM');need(len(canonical(c))<=MAX_CERT,'A14_SIZE');need(c['digest']==sha(b'CG-A9-PARTITION\0'+canonical({k:v for k,v in c.items() if k!='digest'})),'A14_DIGEST');import re
    need(c['parent'] is None or (type(c['parent']) is str and re.fullmatch('[0-9a-f]{64}',c['parent']) is not None),'A14_PARENT')
    need(type(c['bank']) is list and len(c['bank'])<=32,'A14_BANK');raw=[canonical(p) for p in c['bank']];need(len(set(raw))==len(raw),'A14_DUP_BANK');bank=[witness(q,p) for p in raw]
    need(type(c['leaves']) is list and 1<=len(c['leaves'])<=q.budget,'A14_LEAF_COUNT');paths={};boxes=[];counts={};lo=un=F(0)
    for row in c['leaves']:
        keys(row,'path proof');k=row['path'];b=box(q,k);need(k not in paths,'A14_DUP_PATH');paths[k]=row['proof'];boxes.append(b)
        t=leaf(q,b,row['proof'],bank);m=row['proof']['method'];counts[m]=counts.get(m,0)+1;a=area(b);lo+=a if t=='INSIDE' else 0;un+=a if t=='UNKNOWN' else 0
    need(list(paths)==sorted(paths),'A14_PATH_ORDER')
    # Geometric cover proof independent of tree traversal: all cells within D by construction.
    need(all(not (max(a[0],b[0])<min(a[1],b[1]) and max(a[2],b[2])<min(a[3],b[3])) for a,b in combinations(boxes,2)),'A14_OVERLAP');need(sum(map(area,boxes))==area(q.domain),'A14_COVER')
    # Also enforce the original binary-tree path grammar (geometry alone is weaker).
    prefixes={p[:i] for p in paths for i in range(len(p))}
    for k in prefixes:
        need(k not in paths,'A14_PREFIX');ch={p[len(k)] for p in paths if p.startswith(k)};need(ch in ({'0','1'},{'2','3'}),'A14_AXIS')
    interval=[str(lo),str(lo+un)];need(c['interval']==interval,'A14_INTERVAL')
    transition='NOT_REQUESTED'
    if previous is not None:
        old=verify(o,previous);need(c['parent']==previous['digest'] and canonical(c['bank'])==canonical(previous['bank']),'A14_PREVIOUS');oldpaths={r['path']:r['proof'] for r in previous['leaves']}
        need(all(k in paths and canonical(paths[k])==canonical(p) for k,p in oldpaths.items() if p['tag']!='UNKNOWN'),'A14_CERTIFIED_CHANGED');need(all(any(k.startswith(p) for p in oldpaths) for k in paths),'A14_NOT_REFINEMENT');need(F(old['interval'][0])<=lo<=lo+un<=F(old['interval'][1]),'A14_MONOTONIC');transition='VERIFIED_REFINEMENT'
    return {'schema':'cg-a14-reference-v1','math':'PASS_SCOPED','scope':'INDEPENDENT_EXACT_PARTITION_REPLAY','formal':'NOT_RUN','release':'HOLD','claim_sha256':c['claim_sha256'],'certificate_sha256':sha(canonical(c)),'digest':c['digest'],'interval':interval,'unknown_fraction':str(un/area(q.domain)),'methods':counts,'transition':transition}

if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser();p.add_argument('claim');p.add_argument('certificate');p.add_argument('--previous');a=p.parse_args()
    try:print(json.dumps(verify(load(read(a.claim,MAX_INPUT)),load(read(a.certificate,MAX_CERT),MAX_CERT),load(read(a.previous,MAX_CERT),MAX_CERT) if a.previous else None),sort_keys=True))
    except Exception as e:raise SystemExit(type(e).__name__+': '+str(e)[:400])
