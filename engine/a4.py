"""A4 deterministic tie-break overlay. A3 certificates remain immutable.
Only verified A3 maps are admitted; no change to their mathematical policy.
"""
from cg_contract import *
from cg_verify import verify as verify_a3
from cg_generate import solve as solve_a3
from functools import lru_cache
import sys
PROFILE='cg-a4-ascii-v1'
def enc(v):
    # Validate once, serialize once (old recursion serialized each subtree).
    def validate(v):
        if type(v) is str: need(all(32<=ord(c)<=126 for c in v),'ASCII_PROFILE')
        elif type(v) is int: need(abs(v)<=9007199254740991,'INTEGER_PROFILE')
        elif v is None: pass
        elif type(v) is list:
            for x in v: validate(x)
        elif type(v) is dict:
            for k,x in v.items(): need(type(k) is str,'KEY_PROFILE');validate(k);validate(x)
        else: raise Invalid('TYPE_PROFILE')
    validate(v);return canonical(v)
def digest(v): return sha(b'CG-A4\x00'+enc(v))
def map_of(c): return {(tuple(F(x) for x in row['box']),row['remaining_depth']):row['leaf']['tag'] for row in c['search_map']}
def atom(tag,m):return (m if tag=='UNKNOWN' else F(0),m if tag=='INSIDE' else F(0),'0')
def score(x):return (x[0],-x[1],x[2])
def rows(q,items):
    result=[];prev=None;total=area(q.domain)
    for n,(u,l,t) in sorted(items.items()):
        if prev is None or u<prev:
            result.append({'leaves':n,'unknown':str(u/total),'lower':str(l),'upper':str(l+u),'tree_code':t});prev=u
    return result

def optimize(q,m):
    # Generator: retain nondominated states, then lexicographic tie-breaking.
    @lru_cache(None)
    def rec(b,d):
        tag=m[b,d];best={1:atom(tag,area(b))}
        if tag=='UNKNOWN' and d and q.budget>1:
            for ax in (0,1):
                left,right=split(b,ax)
                for n,x in rec(left,d-1).items():
                    for k,y in rec(right,d-1).items():
                        if n+k>q.budget:continue
                        z=(x[0]+y[0],x[1]+y[1],str(ax+1)+x[2]+y[2]);s=n+k
                        if s not in best or score(z)<score(best[s]):best[s]=z
        out={};u=None
        for n,x in sorted(best.items()):
            if u is None or x[0]<u:out[n]=x;u=x[0]
        return out
    return rows(q,rec(q.domain,q.depth))

def replay(q,m):
    # Reference: all exact leaf counts, no dominance pruning at child states.
    @lru_cache(None)
    def rec(b,d):
        tag=m[b,d];a=area(b);options=[(1,a if tag=='UNKNOWN' else F(0),a if tag=='INSIDE' else F(0),'0')]
        if tag=='UNKNOWN' and d and q.budget>1:
            for ax in range(2):
                l,r=split(b,ax)
                for n,u,i,t in rec(l,d-1):
                    for k,v,j,s in rec(r,d-1):
                        if n+k<=q.budget:options.append((n+k,u+v,i+j,str(ax+1)+t+s))
        out=[]
        for n in sorted({p[0] for p in options}):
            out.append(min((p for p in options if p[0]==n),key=lambda p:(p[1],-p[2],p[3])))
        return tuple(out)
    return rows(q,{n:(u,l,t) for n,u,l,t in rec(q.domain,q.depth)})
def payload(o,c,f):
    q=parse(o);return {'schema':'cg-a4-tie-v1','profile':PROFILE,'policy':'MIN_UNKNOWN_THEN_MAX_INSIDE_THEN_PREORDER','claim_sha256':sha(enc(o)),'a3_certificate_sha256':sha(enc(c)),'a3_root':c['root_merkle'],'front':f,'quality_index':len(f)-1,'efficiency_index':next((i for i,x in enumerate(f) if F(x['unknown'])<=q.target),None),'release':'HOLD'}
def build(o,c):
    verify_a3(o,c);p=payload(o,c,optimize(parse(o),map_of(c)));return dict(p,root=digest(p))
def verify(o,c,p):
    verify_a3(o,c);e=payload(o,c,replay(parse(o),map_of(c)));e['root']=digest(e);need(enc(e)==enc(p),'A4_REPLAY_MISMATCH');return {'math':'PASS_SCOPED','tie_break':'VERIFIED_FIXED_POLICY','root':e['root'],'front_points':len(e['front']),'formal':'NOT_RUN','release':'HOLD'}
def main():
    try:
        need(len(sys.argv) in (4,5),'USAGE: a4.py build claim a3cert | verify claim a3cert a4cert');o=load(read(sys.argv[2],MAX_INPUT));c=load(read(sys.argv[3],MAX_CERT),MAX_CERT)
        if sys.argv[1]=='build' and len(sys.argv)==4:r=build(o,c)
        elif sys.argv[1]=='verify' and len(sys.argv)==5:r=verify(o,c,load(read(sys.argv[4],MAX_CERT),MAX_CERT))
        else:raise Invalid('USAGE')
        print(json.dumps(r,indent=2));return 0
    except (ValueError,TypeError,KeyError,OSError,RecursionError,OverflowError) as e:print(str(e),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
