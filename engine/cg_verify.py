"""Verifier: separate realification + integer Bareiss, direct norms, full map DP.
Does not import the generator or A1 matrix arithmetic. Shared input contract only.
"""
from cg_contract import *
from functools import lru_cache
from math import lcm
import sys,platform

def real_matrix(q,z):
    n=q.n;x,y=z
    r=[[ (x if i==j else F(0))-q.a[i][j][0] for j in range(n)] for i in range(n)]
    t=[[ (y if i==j else F(0))-q.a[i][j][1] for j in range(n)] for i in range(n)]
    return [r[i]+[-v for v in t[i]] for i in range(n)]+[t[i]+r[i] for i in range(n)]
def positive(h):
    # Bareiss on symmetric matrix, update one triangle only.
    d=lcm(*(x.denominator for row in h for x in row));a=[[int(d*x) for x in row] for row in h];n=len(a);prev=1
    for k in range(n):
        p=a[k][k]
        if p<=0:return False
        for i in range(k+1,n):
            for j in range(i,n):
                v,r=divmod(p*a[i][j]-a[i][k]*a[k][j],prev);need(r==0,'BAREISS_DIVISION');a[i][j]=a[j][i]=v
        prev=p
    return True

def point_pd(q,z,shift=F(0)):
    h=real_gram(q,z);n=len(h)
    return positive([[h[i][j]-(shift if i==j else 0) for j in range(n)] for i in range(n)])
def extrema(b,c):
    lo=hi=F(0)
    for low,high,z in zip(b[::2],b[1::2],c):
        lo+=(low-z)**2 if z<low else (z-high)**2 if z>high else 0
        hi+=max((low-z)**2,(high-z)**2)
    return lo,hi

@lru_cache(maxsize=128)
def _real_gram(q,z):
    # Independent direct scaled-integer dot products, not complex expansion.
    m=real_matrix(q,z);n=2*q.n;d=lcm(*(x.denominator for row in m for x in row));mi=[[int(x*d) for x in row] for row in m];cols=list(zip(*mi));h=[[F(0)]*n for _ in range(n)]
    for i in range(n):
        for j in range(i,n):
            h[i][j]=h[j][i]=F(sum(x*y for x,y in zip(cols[i],cols[j])),d*d)-(q.eps**2 if i==j else 0)
    return tuple(tuple(row) for row in h)

def real_gram(q,z):return [list(row) for row in _real_gram(q,z)]

def bernstein_controls(q,b):
    # Independent corner interpolation: quadratic curvature is |z|^2 I.
    # Mid-control differs from the endpoint average by -(width^2/2) I.
    x0,x1,y0,y1=b;g=[real_gram(q,z) for z in corners(b)];n=2*q.n
    for i in range(3):
        for j in range(3):
            u,v=F(i,2),F(j,2);w=((1-u)*(1-v),(1-u)*v,u*(1-v),u*v)
            shift=((x1-x0)**2/2 if i==1 else F(0))+((y1-y0)**2/2 if j==1 else F(0))
            yield [[sum(w[k]*g[k][r][s] for k in range(4) if w[k])-(shift if r==s else 0) for s in range(n)] for r in range(n)]

def real_witness(h):
    # Interleaved real/imag ordering reproduces complex Schur's pivot policy.
    n=len(h)
    if h[0][0]<=0:return [F(1)]+[F(0)]*(n-1)
    if n==1:return None
    p=h[0][0]
    tail=real_witness([[h[i][j]-h[i][0]*h[0][j]/p for j in range(1,n)] for i in range(1,n)])
    if tail is None:return None
    return [-sum(h[0][j+1]*tail[j] for j in range(n-1))/p]+tail

def policy_tag(q,b):
    diagonal=all(q.a[i][j]==(0,0) for i in range(q.n) for j in range(q.n) if i!=j)
    if diagonal:
        ds=[extrema(b,q.a[i][i]) for i in range(q.n)]
        if any(h<=q.eps**2 for l,h in ds):return 'INSIDE'
        if all(l>q.eps**2 for l,h in ds):return 'OUTSIDE'
    if q.n==2 and q.a[0][0]==q.a[1][1] and (q.a[0][1]==(0,0) or q.a[1][0]==(0,0)):
        l,h=extrema(b,q.a[0][0]); beta2=sum(x*x for a in (q.a[0][1],q.a[1][0]) for x in a)
        def le(t):return t<=q.eps**2 or (t-q.eps**2)**2<=q.eps**2*beta2
        if le(h):return 'INSIDE'
        if not le(l):return 'OUTSIDE'
    center=((b[0]+b[1])/2,(b[2]+b[3])/2)
    if not point_pd(q,center):
        h=real_gram(q,center); order=[j for i in range(q.n) for j in (i,i+q.n)]
        v=real_witness([[h[i][j] for j in order] for i in order]);need(v is not None,'WITNESS_INTERNAL')
        v=v[::2]+v[1::2]
        norm=sum(x*x for x in v)
        if all(len(str(x))<=2048 for x in v) and all(sum(sum(x*y for x,y in zip(row,v))**2 for row in real_matrix(q,z))<=q.eps**2*norm for z in corners(b)):return 'INSIDE'
        return 'UNKNOWN'
    shift=((b[1]-b[0])**2+(b[3]-b[2])**2)/4
    if all(point_pd(q,z,shift) for z in corners(b)):return 'OUTSIDE'
    if all(positive(h) for h in bernstein_controls(q,b)):return 'OUTSIDE'
    return 'UNKNOWN'

def check_leaf(q,b,leaf):
    need(type(leaf) is dict,'LEAF_TYPE');t=leaf.get('tag');m=leaf.get('method');need(t in ('INSIDE','OUTSIDE','UNKNOWN'),'TAG')
    keys(leaf,'tag method witness' if m=='VECTOR' else 'tag method')
    if m=='NONE':need(t=='UNKNOWN','UNKNOWN_METHOD');return t
    need(t!='UNKNOWN','CLASSIFIED_METHOD')
    if m=='VECTOR':
        need(t=='INSIDE','METHOD_TAG');w=leaf['witness'];need(type(w) is list and len(w)==q.n,'WITNESS_SHAPE');v=[cpair(x,2048) for x in w];v=[x[0] for x in v]+[x[1] for x in v];norm=sum(x*x for x in v);need(norm>0,'ZERO_VECTOR')
        for z in corners(b):
            mv=[sum(x*y for x,y in zip(row,v)) for row in real_matrix(q,z)];need(sum(x*x for x in mv)<=q.eps**2*norm,'FALSE_VECTOR')
    elif m=='BERNSTEIN22':
        need(t=='OUTSIDE','METHOD_TAG');need(all(positive(h) for h in bernstein_controls(q,b)),'FALSE_BERNSTEIN')
    elif m=='AFFINE':
        need(t=='OUTSIDE','METHOD_TAG');r2=((b[1]-b[0])**2+(b[3]-b[2])**2)/4
        need(all(point_pd(q,z,r2) for z in corners(b)),'FALSE_AFFINE')
    elif m=='DIAGONAL':
        need(all(q.a[i][j]==(0,0) for i in range(q.n) for j in range(q.n) if i!=j),'NOT_DIAGONAL');d=[extrema(b,q.a[i][i]) for i in range(q.n)];e=q.eps**2
        need(any(h<=e for l,h in d) if t=='INSIDE' else all(l>e for l,h in d),'FALSE_DIAGONAL')
    elif m=='JORDAN':
        need(q.n==2 and q.a[0][0]==q.a[1][1] and ((q.a[0][1]==(0,0)) or (q.a[1][0]==(0,0))),'NOT_JORDAN');lo,hi=extrema(b,q.a[0][0]);e=q.eps;beta2=sum(x*x for a in (q.a[0][1],q.a[1][0]) for x in a);v=hi if t=='INSIDE' else lo;d=v-e*e
        inside=d<=0 or d*d<=e*e*beta2;need(inside==(t=='INSIDE'),'FALSE_JORDAN')
    else:raise Invalid('METHOD')
    return t

def verify(o,cert):
    q=parse(o);total=area(q.domain);keys(cert,'schema claim claim_sha256 classifier front quality_index efficiency_index states search_map optimality release root_merkle');need(cert['schema']=='cg-a3-certificate-v1' and cert['release']=='HOLD' and cert['classifier']=='DIAGONAL_JORDAN_VECTOR_AFFINE_BERNSTEIN_V1' and cert['optimality']=='GENERATOR_FIXED_CLASSIFIER_CLAIM','CERT_SCHEMA');need(canonical(cert['claim'])==canonical(o) and cert['claim_sha256']==sha(canonical(o)),'CLAIM_BINDING')
    entries=cert['search_map'];need(type(entries) is list and 1<=len(entries)<=769 and integer(cert['states'],1,769)==len(entries),'MAP_SIZE');records={}
    for row in entries:
        keys(row,'box remaining_depth leaf');b=row['box'];need(type(b) is list and len(b)==4,'MAP_BOX');b=tuple(rat(x,256) for x in b);d=integer(row['remaining_depth'],0,q.depth);need((b,d) not in records,'DUPLICATE_STATE');records[b,d]=row['leaf']
    visited=set();classes={};digests={};
    @lru_cache(None)
    def all_costs(b,d):
        k=(b,d);need(k in records,'MISSING_STATE');visited.add(k);leaf=records[k];t=check_leaf(q,b,leaf);classes[k]=t;need(t==policy_tag(q,b),'POLICY_MISMATCH');out={1:area(b) if t=='UNKNOWN' else F(0)}
        # Retain minimum for EVERY exact leaf count, not only nondominated.
        if d and q.budget>1 and t=='UNKNOWN':
            for axis in (0,1):
                l,r=split(b,axis);left=all_costs(l,d-1);right=all_costs(r,d-1)
                for n,u in left.items():
                    for m,v in right.items():
                        if n+m<=q.budget:
                            s=n+m;out[s]=min(out.get(s,u+v),u+v)
        f=[];best=None
        for n,u in sorted(out.items()):
            if best is None or u<best:f.append([n,str(u/total)]);best=u
        children=[]
        if d and q.budget>1 and t=='UNKNOWN':
            for ax in (0,1):
                for cb in split(b,ax):children.append(digests[cb,d-1])
        digests[k]=sha(canonical({'profile':'cg-a3-node-v1','box':[str(x) for x in b],'depth':d,'leaf':leaf,'front':f,'children':children}))
        return out
    costs=all_costs(q.domain,q.depth);need(visited==set(records),'EXTRA_STATE');need(cert['root_merkle']==digests[q.domain,q.depth],'ROOT_MERKLE');front=[];best=None
    for n,u in sorted(costs.items()):
        if best is None or u<best:front.append((n,u));best=u
    def tree(b,d,node):
        need(type(node) is dict,'TREE_NODE');k=(b,d);need(k in records,'TREE_STATE')
        if 'axis' in node:
            keys(node,'axis children');need(d>0 and classes[k]=='UNKNOWN','TREE_SPLIT');ax=integer(node['axis'],0,1);ch=node['children'];need(type(ch) is list and len(ch)==2,'TREE_CHILDREN');l,r=split(b,ax);a=tree(l,d-1,ch[0]);c=tree(r,d-1,ch[1]);return tuple(x+y for x,y in zip(a,c))
        need(canonical(node)==canonical(records[k]),'TREE_MAP_MISMATCH');t=classes[k];return (1,area(b) if t=='UNKNOWN' else F(0),area(b) if t=='INSIDE' else F(0),area(b) if t=='OUTSIDE' else F(0))
    f=cert['front'];need(type(f) is list and len(f)==len(front),'FRONT_SIZE');bounds=[]
    for row,(n,u) in zip(f,front):
        keys(row,'leaves unknown_fraction tree');need(integer(row['leaves'],1,q.budget)==n and rat(row['unknown_fraction'],256)==u/total,'FRONT_MISMATCH');a,b,i,o2=tree(q.domain,q.depth,row['tree']);need((a,b)==(n,u) and i+o2+b==total,'TREE_COST');bounds.append({'leaves':n,'unknown_fraction':str(u/total),'area_lower':str(i),'area_upper':str(total-o2)})
    qi=integer(cert['quality_index'],0,len(front)-1);need(qi==len(front)-1,'QUALITY_INDEX');ei=next((i for i,(_,u) in enumerate(front) if u/total<=q.target),None);need(cert['efficiency_index'] is None if ei is None else type(cert['efficiency_index']) is int and cert['efficiency_index']==ei,'EFFICIENCY_INDEX')
    return {'schema':'cg-a3-receipt-v1','math':'PASS_SCOPED','optimization':'OPTIMAL_FOR_AUDITED_FIXED_POLICY','classifier_completeness':'AUDITED_FOR_FIXED_POLICY','root_merkle':digests[q.domain,q.depth],'claim_sha256':sha(canonical(o)),'certificate_sha256':sha(canonical(cert)),'dimension':q.n,'states':len(visited),'front':bounds,'quality_index':qi,'efficiency_index':ei,'target_status':'MET' if ei is not None else 'NOT_MET_FOR_MAP','formal':'NOT_RUN','r30':'NOT_RUN','release':'HOLD'}
def main():
    try:
        need(len(sys.argv)==3,'USAGE: python -B cg_verify.py claim.json certificate.json');o=load(read(sys.argv[1],MAX_INPUT));c=load(read(sys.argv[2],MAX_CERT),MAX_CERT);r=verify(o,c);r['verifier_code_sha256']={n:sha((Path(__file__).resolve().parent/n).read_bytes()) for n in ('cg_contract.py','cg_verify.py')};r['python']=platform.python_version();print(json.dumps(r,indent=2));return 0
    except (ValueError,OSError,OverflowError,TypeError,RecursionError,KeyError) as e:print(json.dumps({'math':'FAIL_OR_ERROR','reason':str(e),'release':'HOLD'}),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
