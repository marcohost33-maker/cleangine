"""Versioned local read-only adapters over an authenticated A15c snapshot.
No fresh math replay, no remote service, no consumer identity authentication.
"""
from dataclasses import dataclass
from types import MappingProxyType
from fractions import Fraction as F
import argparse, sys, sqlite3
from pathlib import Path
from cg_contract import canonical, load, sha, need, keys, rat, area, parse, Invalid
import a15c_store as S
from a9_partition import box_for, identity

REQUEST='cg-a16-request-v1'; RESPONSE='cg-a16-response-v1'; CAP=65536
@dataclass(frozen=True)
class Capability:
    consumer: str
    operation: str
    params: str
    scope: str

REGISTRY=MappingProxyType({c.consumer:c for c in (
    Capability('research-engine','area_interval','','CLOSED_EPSILON_PSEUDOSPECTRUM_IN_DOMAIN'),
    Capability('q-forge','window_interval','window','BOUNDED_WINDOW_ONLY_NOT_GLOBAL_STABILITY'),
    Capability('liouscope','point_resolvent','point','MATRIX_2_NORM_POINT_ONLY_NOT_TRANSIENT_BOUND'),
    Capability('validator-engine','evidence','','STORED_EVIDENCE_NOT_FRESH_REPLAY'),
    Capability('3d-factory','partition','','COMPLEX_PLANE_RECTANGLES_NOT_3D_GEOMETRY'),
)})

def registry():
    return {'schema':'cg-a16-registry-v1','model':'cg-a3-claim-v1','arithmetic':'EXACT_RATIONAL_STRINGS','dimension_range':[1,8],'local_only':True,'fresh_replay':False,'release':'HOLD','capabilities':[{'consumer':c.consumer,'operation':c.operation,'parameters':c.params.split(),'scope':c.scope} for c in REGISTRY.values()]}

def request(raw):
    r=load(raw,CAP);keys(r,'schema consumer operation claim_sha256 params');need(r['schema']==REQUEST,'REQUEST_SCHEMA');need(type(r['consumer']) is str and r['consumer'] in REGISTRY,'UNKNOWN_CONSUMER');c=REGISTRY[r['consumer']];need(r['operation']==c.operation,'UNSUPPORTED_OPERATION');S.B.pin(r['claim_sha256']);keys(r['params'],c.params)
    if c.params:
        p=r['params'][c.params];need(type(p) is list and len(p)==(4 if c.params=='window' else 2),'PARAM_SHAPE');p=tuple(rat(x) for x in p)
        if c.params=='window':need(p[0]<p[1] and p[2]<p[3],'WINDOW_ORDER')
    return r,c

def contains(b,p):return b[0]<=p[0]<=b[1] and b[2]<=p[1]<=b[3]
def subset(b,d):return d[0]<=b[0]<b[1]<=d[1] and d[2]<=b[2]<b[3]<=d[3]
def overlap(b,w):
    x0,x1=max(b[0],w[0]),min(b[1],w[1]);y0,y1=max(b[2],w[2]),min(b[3],w[3]);return max(F(0),x1-x0)*max(F(0),y1-y0)
def strings(xs):return [str(x) for x in xs]

def intervals(rows,w):
    amounts={t:F(0) for t in ('INSIDE','OUTSIDE','UNKNOWN')}
    for _,b,t in rows:amounts[t]+=overlap(b,w)
    a=area(w);need(sum(amounts.values())==a,'WINDOW_COVERAGE');lo=amounts['INSIDE'];hi=a-amounts['OUTSIDE'];return {'window':strings(w),'window_area':str(a),'interval':strings((lo,hi)),'inside_area':str(lo),'outside_area':str(amounts['OUTSIDE']),'unknown_area':str(amounts['UNKNOWN']),'unknown_fraction':str(amounts['UNKNOWN']/a)}

def point_result(rows,q,p):
    need(contains(q.domain,p),'POINT_OUTSIDE_DOMAIN');tags={t for _,b,t in rows if contains(b,p)};need(bool(tags),'POINT_NOT_COVERED');known=tags-{'UNKNOWN'};need(len(known)<=1,'CONTRADICTORY_BOUNDARY');tag=next(iter(known),'UNKNOWN');e=q.eps
    # A singular point is included via the extended norm convention +infinity.
    bound={'relation':'NOT_ESTABLISHED','threshold':None,'singular_convention':'INFINITE_RESOLVENT_NORM'}
    if tag!='UNKNOWN' and e>0:bound.update(relation='GE' if tag=='INSIDE' else 'LT',threshold=str(1/e))
    elif tag=='INSIDE' and e==0:bound.update(relation='SINGULAR',threshold=None)
    elif tag=='OUTSIDE' and e==0:bound.update(relation='NONSINGULAR',threshold=None)
    return {'point':strings(p),'classification':tag,'sigma_min_relation':{'INSIDE':'LE','OUTSIDE':'GT','UNKNOWN':'NOT_ESTABLISHED'}[tag],'epsilon':str(e),'resolvent_2norm':bound,'boundary_rule':'ANY_CERTIFIED_CLOSED_CELL_CONTRADICTION_REJECTED'}

def project(s,claim,snapshot,head,r,c):
    need(s['claim_sha256']==r['claim_sha256'],'REQUEST_CLAIM_MISMATCH');need(snapshot is not None,'NO_SNAPSHOT');o=load(claim);q=parse(o);job=load(snapshot,S.J.LIMIT)
    # Existing structural binding check; no fresh mathematical proof execution.
    cert=S.J.check(o,job);need(cert is not None,'NO_CERTIFICATE')
    e=next(e for e in reversed(s['events']) if e['status']=='COMMITTED');receipt=e['evidence']['after'];v=receipt['result'];need(v['certificate_digest']==cert['digest']==identity(cert) and v['interval']==cert['interval'],'RECEIPT_CERTIFICATE_BINDING')
    rows=[(x['path'],box_for(q,x['path']),x['proof']['tag']) for x in cert['leaves']]
    whole=intervals(rows,q.domain);need(whole['interval']==cert['interval'],'AREA_BINDING')
    if c.operation=='area_interval':data=whole
    elif c.operation=='window_interval':
        w=tuple(rat(x) for x in r['params']['window']);need(subset(w,q.domain),'WINDOW_OUTSIDE_DOMAIN');data=intervals(rows,w)
        # No eigenvalue / pseudospectrum exclusion from zero measure alone.
        data['closed_window_excluded']=all(t=='OUTSIDE' for _,b,t in rows if max(b[0],w[0])<=min(b[1],w[1]) and max(b[2],w[2])<=min(b[3],w[3]))
    elif c.operation=='point_resolvent':data=point_result(rows,q,tuple(rat(x) for x in r['params']['point']))
    elif c.operation=='partition':data={'domain':strings(q.domain),'cells':[{'path':p,'box':strings(b),'tag':t} for p,b,t in rows],'area':whole}
    else:data={'committed_replayed':v['committed_replayed'],'history':v['history'],'historical_observations':v['historical_observations'],'receipt_sha256':receipt['receipt_sha256'],'snapshot_sha256':sha(snapshot),'certificate_sha256':sha(canonical(cert)),'inner_job_sha256':job['digest'],'source_runtime_sha256':sha(canonical(job['runtime']))}
    used=S.totals(s['events']);out={'schema':RESPONSE,'request_sha256':sha(canonical(r)),'consumer':c.consumer,'operation':c.operation,'scope':c.scope,'claim_sha256':s['claim_sha256'],'certificate_digest':cert['digest'],'receipt_sha256':receipt['receipt_sha256'],'snapshot_sha256':sha(snapshot),'source_head':head,'sequence':s['seq'],'latest_operation':s['events'][-1]['status'],'source_commit_index':e['index'],'result_is_previous_commit':e['index']!=len(s['events'])-1,'dimension':q.n,'epsilon':str(q.eps),'domain':strings(q.domain),'reserved':used,'remaining':{k:s['limits'][k]-used[k] for k in S.FIELDS},'assurance':'AUTHENTICATED_STORED_DUAL_REPLAY','fresh_replay':False,'formal':'NOT_RUN','optimization':'NOT_PROVEN_OPTIMAL','release':'HOLD','data':data}
    out['response_sha256']=sha(b'CG-A16-RESPONSE-V1\0'+canonical(out));return out

def query(path,key,expected,raw):
    r,c=request(raw);S.B.pin(expected)
    # One pinned transaction, not separate status/result/export calls.
    with S.tx(path) as db:
        s,claim,snapshot,head=S.fetch(db,key,expected)
        return project(s,claim,snapshot,head,r,c)

def error(code):return {'schema':'cg-a16-error-v1','code':code,'release':'HOLD'}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['registry','query']);p.add_argument('--db');p.add_argument('--key');p.add_argument('--head');p.add_argument('--request');a=p.parse_args()
    try:
        if a.action=='registry':z=registry()
        else:
            need(all(x is not None for x in (a.db,a.key,a.head,a.request)),'REQUIRED_ARGUMENTS');z=query(a.db,S.key_read(a.key),a.head,S.B.regular_read(a.request,CAP))
        print(canonical(z).decode());return 0
    except (Invalid,ValueError,TypeError,KeyError,OverflowError,RecursionError) as ex:
        # Only known fixed-code invalid errors, no local paths/credentials in exported problems.
        msg=str(ex);code=msg if isinstance(ex,Invalid) and msg and len(msg)<=80 and all(ch in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_' for ch in msg) else 'VALIDATION_FAILED';print(canonical(error(code)).decode(),file=sys.stderr);return 2
    except (OSError,sqlite3.Error):print(canonical(error('LOCAL_STORE_UNAVAILABLE')).decode(),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
