"""Independent exact threshold oracle: characteristic coefficients of a realification.
For Hermitian H, H PSD iff det(t I+H) has all nonnegative coefficients.
A negative eigenvalue would give a positive root, impossible for such a polynomial.
Reference cost O(n^4), not the production path.
"""
from fractions import Fraction as F
from cg_contract import parse, area, need

def norm_leq(a,b,t):
    if t<0 or len(a)!=len(b):return False
    n=len(a);D=[[a[i][j][0]-b[i][j][0] for j in range(n)]+[-(a[i][j][1]-b[i][j][1]) for j in range(n)] for i in range(n)]
    D += [[a[i][j][1]-b[i][j][1] for j in range(n)]+[a[i][j][0]-b[i][j][0] for j in range(n)] for i in range(n)]
    m=2*n;H=[[ (t*t if i==j else F(0))-sum(D[k][i]*D[k][j] for k in range(m)) for j in range(m)] for i in range(m)]
    # Faddeev-LeVerrier for det(t I+H) using -H.
    B=[[F(i==j) for j in range(m)] for i in range(m)]
    for k in range(1,m+1):
        T=[[-sum(H[i][l]*B[l][j] for l in range(m)) for j in range(m)] for i in range(m)]
        c=-sum(T[i][i] for i in range(m))/k
        if c<0:return False
        B=[[T[i][j]+(c if i==j else 0) for j in range(m)] for i in range(m)]
    return True

def evaluate(entries):
    """Independent rectangle overlay, using exact midpoints and per-tile set logic.
    Intended for validated partitions; no authentication or parser equivalence claim.
    """
    qs=[parse(e['claim']) for e in entries];m=len(qs);rel=[[norm_leq(a.a,b.a,b.eps-a.eps) for b in qs] for a in qs];d=qs[0].domain
    cells=[[(tuple(map(F,c['box'])),c['tag']) for c in e['response']['data']['cells']] for e in entries]
    xs=sorted({v for cs in cells for b,_ in cs for v in b[:2]});ys=sorted({v for cs in cells for b,_ in cs for v in b[2:]})
    raw=[[F(0),F(0)] for _ in qs];out=[[F(0),F(0)] for _ in qs];diff={(j,i):[F(0),F(0)] for i in range(m) for j in range(i)}
    for l,r in zip(xs,xs[1:]):
        for b,t in zip(ys,ys[1:]):
            x=(l+r)/2;y=(b+t)/2;w=(r-l)*(t-b);tags=[]
            for cs in cells:
                a=[tag for z,tag in cs if z[0]<x<z[1] and z[2]<y<z[3]];need(len(a)==1,'REFERENCE_COVERAGE');tags.append(a[0])
            poss=[]
            for i,tag in enumerate(tags):
                raw[i][0]+=w*(tag=='INSIDE');raw[i][1]+=w*(tag!='OUTSIDE')
                L=int(any(rel[j][i] and tags[j]=='INSIDE' for j in range(m)));U=int(not any(rel[i][j] and tags[j]=='OUTSIDE' for j in range(m)));need(L<=U,'REFERENCE_CONTRADICTION');out[i][0]+=w*L;out[i][1]+=w*U;poss.append(range(L,U+1))
            for (j,i),v in diff.items():
                vals=[y-x for x in poss[j] for y in poss[i] if (not rel[j][i] or x<=y) and (not rel[i][j] or y<=x)];need(vals,'REFERENCE_PAIR');v[0]+=w*min(vals);v[1]+=w*max(vals)
    return dict(rows=[dict(id=e['id'],raw=list(map(str,raw[i])),derived=list(map(str,out[i])),unknown=str(out[i][1]-out[i][0]),gain=str(raw[i][1]-raw[i][0]-out[i][1]+out[i][0])) for i,e in enumerate(entries)],differences=[dict(a=entries[j]['id'],b=entries[i]['id'],interval=list(map(str,v)),a_subset_b=rel[j][i],b_subset_a=rel[i][j]) for (j,i),v in diff.items()])
