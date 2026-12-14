"""Exact bounded next-batch design, not a prediction or cross-batch budget authority.
Source: pinned completed workspace receipts, exact execution-profile checks.
All model claims use the same rectangular domain and closed 2-norm pseudospectra.
"""
from fractions import Fraction as F
from pathlib import Path
import copy, argparse
import a17f_resume as R
import a17e_transfer as E
from cg_contract import canonical, load, parse, need, keys, integer, sha, area
W=R.W; S=R.S; D=R.D; B=R.B
FIELDS=S.FIELDS; CAP=512*1024

def semantic(q):return (q.a,q.domain,q.eps)

def strict_records(root,key,head):
    root=W.path(root)
    with D.A9.lock(root/'workspace.json'):
        s,h=W.read(root,key,head); records=[]; sources=[]
        for i,e in enumerate(s['events']):
            if e['status']!='COMPLETE':continue
            r=W.verify_case(root,s,i,e['report_sha256'],e['register_pin']);v=r['records'][0]
            p=W.one_plan(s,i);c=p['cases'][0]
            x,z,es=R.check(p,c,root/c['id']/c['id'],e['register_pin'])
            need(z['next']=='FINALIZE' and z['last_partition']==v['response'],'SOURCE_PROFILE')
            records.append(v);sources.append(dict(id=c['id'],report=e['report_sha256'],register=e['register_pin'],certificate=v['response']['certificate_digest']))
        need(records,'NO_COMPLETE_CASES')
        return records,dict(workspace_head=h,plan_sha256=s['plan_sha256'],sources=sources)

def midpoint_candidates(records):
    """Finite adjacent rational epsilon midpoints, not continuous global optimum."""
    groups={};out=[]
    for v in records:
        q=parse(v['claim']);groups.setdefault((q.a,q.domain),{})[q.eps]=v['claim']
    for group in groups.values():
        es=sorted(group)
        for a,b in zip(es,es[1:]):
            c=copy.deepcopy(group[a]);c['epsilon']=str((a+b)/2);parse(c)
            out.append(dict(label='Midpoint eps='+c['epsilon'],claim=c))
    need(len(out)<=12,'CANDIDATE_COUNT');return out

def inclusion(a,b):return a.n==b.n and b.eps>=a.eps and E.norm_leq(a.a,b.a,b.eps-a.eps)[0]

def evaluate(records,candidates):
    """Conditional set bounds on candidates, including ones not yet computed."""
    need(type(records) is list and 1<=len(records)<=12,'SOURCE_COUNT')
    need(type(candidates) is list and 1<=len(candidates)<=12,'CANDIDATE_COUNT')
    qs,ids,_,_=E.prepare(records);cq=[];seen=set()
    for c in candidates:
        keys(c,'label claim');need(type(c['label']) is str and 1<=len(c['label'])<=80 and c['label'].isprintable(),'LABEL')
        q=parse(c['claim']);need(q.domain==qs[0].domain,'COMMON_DOMAIN_REQUIRED');k=semantic(q);need(k not in seen,'DUPLICATE_SEMANTIC_CANDIDATE');seen.add(k);cq.append(q)
    n=2**max(q.depth for q in qs+cq);N=n*n;unit=area(qs[0].domain)/N
    raw=[]
    for v,q in zip(records,qs):
        g=S.grid(q,v['response'],n);raw.append(tuple(int.from_bytes(bytes(x==t for x in g),'little') for t in (1,2)))
    rows=[]
    for c,q in zip(candidates,cq):
        I=O=0;ins=[];outs=[]
        for j,s in enumerate(qs):
            if inclusion(s,q):I|=raw[j][0];ins.append(ids[j])
            if inclusion(q,s):O|=raw[j][1];outs.append(ids[j])
        need(not I&O,'TRANSFER_CONTRADICTION');L=I.bit_count()*unit;U=(N-O.bit_count())*unit
        rows.append(dict(claim_sha256=sha(canonical(c['claim'])),label=c['label'],interval=[str(L),str(U)],unknown=str(U-L),inside_sources=ins,outside_sources=outs,already_sampled=semantic(q) in {semantic(s) for s in qs}))
    return rows

def validate_budget(b):
    need(type(b) is dict and set(b)==set(FIELDS),'BUDGET_FIELDS')
    for v in b.values():integer(v,0,999999999)
    return b

def choose(rows,candidates,budget,profiles):
    """Exact Pareto frontier of prefixes for uniform A17d profiles. Objectives:
    maximize sum of per-candidate uncertainty (opportunity, not gain), minimize
    four resource reservations. No assumption of additive actual information gain.
    """
    validate_budget(budget);need(type(profiles) is list and 1<=len(profiles)<=12,'PROFILE_COUNT')
    ranked=sorted((i for i,r in enumerate(rows) if not r['already_sampled'] and F(r['unknown'])>0),key=lambda i:(-F(rows[i]['unknown']),rows[i]['claim_sha256']))
    all_options=[];seen=set()
    for p in profiles:
        keys(p,'epochs work');t=S.budget(p['epochs'],p['work']);k=(p['epochs'],p['work']);need(k not in seen,'DUPLICATE_PROFILE');seen.add(k)
        for count in range(1,len(ranked)+1):
            cost={k:t[k]*count for k in FIELDS}
            if any(cost[k]>budget[k] for k in FIELDS):break
            ids=ranked[:count];value=sum((F(rows[i]['unknown']) for i in ids),F(0));plan=dict(schema=S.SCHEMA,cases=[dict(id=f'case-{j+1:02}',**copy.deepcopy(candidates[i])) for j,i in enumerate(ids)],epochs=p['epochs'],work=p['work'],total=cost);S.validate_plan(plan)
            all_options.append(dict(opportunity=str(value),cost=cost,selected=[rows[i]['claim_sha256'] for i in ids],plan=plan,plan_sha256=S.digest(plan)))
    # Equal objectives collapse with deterministic digest tie-break, without dropping distinct tradeoffs.
    unique={}
    for a in all_options:
        k=(F(a['opportunity']),*(a['cost'][f] for f in FIELDS));prev=unique.get(k)
        if prev is None or a['plan_sha256']<prev['plan_sha256']:unique[k]=a
    def dominates(a,b):
        return a!=b and a[0]>=b[0] and all(x<=y for x,y in zip(a[1:],b[1:]))
    front=[v for k,v in unique.items() if not any(dominates(j,k) for j in unique)]
    front.sort(key=lambda a:(-F(a['opportunity']),*(a['cost'][f] for f in FIELDS),a['plan_sha256']))
    return front

def decide(root,key,head,budget,profiles,candidates=None):
    records,binding=strict_records(root,key,head)
    if candidates is None:candidates=midpoint_candidates(records)
    rows=evaluate(records,candidates) if candidates else []
    front=choose(rows,candidates,budget,profiles)
    out=dict(schema='cg-a17g-decision-v1',source=binding,code_sha256=sha(Path(__file__).read_bytes()),budget=budget,profiles=profiles,candidates=candidates,rows=rows,front=front,selected=front[0] if front else None,scope='PINNED_STORED_RECEIPTS_OPPORTUNITY_NOT_GAIN_NO_GLOBAL_RESERVATION',release='HOLD')
    out['digest']=sha(b'CG-A17G-DECISION-V1\0'+canonical(out));need(len(canonical(out))<=CAP,'DECISION_CAP');return out

def initialize(root,key,head,decision,expected,dest,newkey):
    """Recompute selection before creating a NEW standard A17d workspace.
    This is plan admission, not single-use authorization; repeated decisions can fork.
    """
    need(type(decision) is dict and decision.get('digest')==expected,'DECISION_PIN');D.S.B.pin(expected)
    current=decide(root,key,head,decision['budget'],decision['profiles'],decision['candidates']);need(canonical(current)==canonical(decision),'DECISION_REPLAY')
    need(current['selected'] is not None,'NO_AFFORDABLE_UNSAMPLED_CASE');dest=W.path(dest);need(not dest.is_relative_to(W.path(root)),'EXTERNAL_DESTINATION')
    return W.init(dest,newkey,current['selected']['plan'])

def compare_rounds(root,key,head,nextroot,nextkey,nexthead,candidates):
    """Combine two independently pinned source snapshots; no global transaction.
    Actual fresh results can only tighten the transferred set enclosure.
    """
    need(W.path(root)!=W.path(nextroot),'DISTINCT_WORKSPACES')
    a,ab=strict_records(root,key,head);b,bb=strict_records(nextroot,nextkey,nexthead)
    need(len(a)+len(b)<=12,'COMBINED_SOURCE_CAP')
    for prefix,records in (('prior:',a),('next:',b)):
        for v in records:v['id']=prefix+v['id']
    before=evaluate(a,candidates);after=evaluate(a+b,candidates);rows=[]
    for x,y in zip(before,after):
        l,u=map(F,x['interval']);L,U=map(F,y['interval']);need(l<=L<=U<=u,'NONMONOTONE_BOUND')
        rows.append(dict(claim_sha256=x['claim_sha256'],before=x['interval'],after=y['interval'],observed_width_reduction=str((u-l)-(U-L))))
    out=dict(schema='cg-a17g-convergence-v1',prior=ab,next=bb,candidates=candidates,rows=rows,scope='PINNED_STORED_RECEIPTS_EXACT_AREA_ENCLOSURES_NOT_GLOBAL_CONVERGENCE',release='HOLD')
    out['digest']=sha(b'CG-A17G-CONVERGENCE-V1\0'+canonical(out));return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=Path);p.add_argument('--key',required=True,type=Path);p.add_argument('--head',required=True);p.add_argument('--request',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();need(not a.key.resolve().is_relative_to(a.root.resolve()),'EXTERNAL_KEY_REQUIRED');o=load(D.S.B.regular_read(a.request,65536));keys(o,'budget profiles candidates');r=decide(a.root,D.S.key_read(a.key),a.head,**o);B.publish_new(a.output,canonical(r));print(r['digest'])
if __name__=='__main__':main()
