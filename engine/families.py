"""24 explicitly defined rational fixtures; stable by exact eigenvalues or Gershgorin."""
from fractions import Fraction as F
from cg_contract import canonical,sha

def make(name,n):
    z=F(0);r=[[z for _ in range(n)] for _ in range(n)];im=[[z for _ in range(n)] for _ in range(n)];rule='exact_triangular_spectrum'
    if name=='grcar':
        r=[[F(1 if 0<=j-i<=3 else -1 if j==i-1 else 0) for j in range(n)] for i in range(n)];rule='gershgorin_real_upper'
    elif name=='kahan':
        c,s=F(3,5),F(4,5);r=[[s**i*(1 if i==j else -c if j>i else 0) for j in range(n)] for i in range(n)]
        for i in range(n):r[i][i]-=2
    elif name=='perturbed_jordan':
        for i in range(n):r[i][i]=-1
        for i in range(n-1):r[i][i+1]=4
        r[-1][0]=F(1,16);rule='gershgorin_real_upper'
    elif name=='hatano_nelson':
        for i in range(n):r[i][i]=-1;im[i][i]=F(i,4)
        for i in range(n-1):r[i][i+1]=3;r[i+1][i]=F(1,2)
        rule='gershgorin_real_upper'
    elif name=='householder':
        u=[F(i+1) for i in range(n)];s=sum(x*x for x in u);q=[[F(i==j)-2*u[i]*u[j]/s for j in range(n)] for i in range(n)];t=[[F(-1 if i==j else 4 if j==i+1 else 0) for j in range(n)] for i in range(n)]
        r=[[sum(q[i][k]*t[k][l]*q[j][l] for k in range(n) for l in range(n)) for j in range(n)] for i in range(n)];rule='rational_orthogonal_similarity'
    elif name=='companion':
        p=[F(1)]
        for k in range(1,n+1):
            q=[F(0)]*(len(p)+1)
            for i,v in enumerate(p):q[i]+=k*v;q[i+1]+=v
            p=q
        for i in range(1,n):r[i][i-1]=F(1)
        for i in range(n):r[i][-1]=-p[i]
        rule='exact_polynomial_roots_minus_1_to_n'
    else:raise ValueError('FAMILY')
    shift=F(0)
    if rule=='gershgorin_real_upper':
        upper=max(r[i][i]+sum(abs(r[i][j])+abs(im[i][j]) for j in range(n) if i!=j) for i in range(n));shift=upper+1
        for i in range(n):r[i][i]-=shift
    a=[[[str(r[i][j]),str(im[i][j])] for j in range(n)] for i in range(n)]
    o={'schema':'cg-a3-claim-v1','matrix':a,'domain':['-3','3','-3','3'],'epsilon':'1/2','depth':2,'budget':4,'target_unknown':'1/3'}
    return {'id':f'{name}-{n}','stability_rule':rule,'shift':str(shift),'claim':o,'claim_sha256':sha(canonical(o))}
def suite():return [make(name,n) for name in ('grcar','kahan','perturbed_jordan','hatano_nelson','householder','companion') for n in (3,4,6,8)]
