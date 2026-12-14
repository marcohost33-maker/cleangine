"""Explicit local proof-only export and bounded fresh dual replay.
No authority/session keys copied. Mathematical replay is not historical ledger authentication.
Trusted local filesystem, no global maintenance reservation for this separate audit.
"""
from pathlib import Path
import tempfile
import a17e_transfer as E
import a17d_workspace as W
import a15b_replay as A
import a15_job as J
from cg_contract import canonical,load,sha,need,keys,parse
from a9_partition import box_for
CAP=8*1024*1024

def ident(m):return sha(b'CG-A17E-EVIDENCE-V1\0'+canonical({k:v for k,v in m.items() if k!='digest'}))

def export(root,key,pin,dest):
    root=W.path(root);dest=W.path(dest);need(not dest.is_relative_to(root),'EXTERNAL_EXPORT_DIRECTORY')
    # Manifest is published last. A partial export is never accepted.
    with W.D.A9.lock(root/'workspace.json'):
        s,h=W.read(root,key,pin);need(any(e['status']=='COMPLETE' for e in s['events']),'NO_COMPLETE_CASES');dest.mkdir(mode=0o700);items=[];records=[]
        for i,e in enumerate(s['events']):
            if e['status']!='COMPLETE':continue
            r=W.verify_case(root,s,i,e['report_sha256'],e['register_pin']);v=r['records'][0];session=W.B.Session.attach(root/e['id']/e['id'],e['register_pin']);z=session.status();a=z['authority']
            with W.D.X.tx(z['register']['active']) as db:m,b,_,_=W.D.X.fetch(db,session.key,a['head'])
            with tempfile.TemporaryDirectory() as d:
                f=Path(d)/'inner';f.write_bytes(b)
                with W.D.X.S.tx(f) as db:_,claim,job,_=W.D.X.S.fetch(db,session.key,m['inner_head'])
            need(job is not None and sha(job)==v['response']['snapshot_sha256'] and sha(claim)==v['response']['claim_sha256'],'EXPORT_BINDING');j=load(job,J.LIMIT);cid=e['id']
            W.B.publish_new(dest/(cid+'-claim.json'),claim);W.B.publish_new(dest/(cid+'-job.json'),job)
            records.append(v);items.append(dict(id=cid,claim_sha256=sha(claim),job_raw_sha256=sha(job),job_digest=j['digest'],certificate_digest=v['response']['certificate_digest'],report_sha256=e['report_sha256'],register_pin=e['register_pin']))
        need(records,'NO_COMPLETE_CASES');m=dict(schema='cg-a17e-evidence-v1',workspace_head=h,plan_sha256=s['plan_sha256'],items=items,records=records,derived=E.evaluate(records),scope='PROOF_INPUTS_NO_KEYS_HISTORICAL_AUTHORITY_NOT_REAUTHENTICATED',release='HOLD');m['digest']=ident(m);raw=canonical(m);need(len(raw)<=CAP,'MANIFEST_CAP');W.B.publish_new(dest/'evidence.json',raw);return m

def verify(dest,expected,profile=None):
    dest=W.path(dest);A.pin(expected);m=load(A.regular_read(dest/'evidence.json',CAP),CAP);keys(m,'schema workspace_head plan_sha256 items records derived scope release digest');need(m['schema']=='cg-a17e-evidence-v1' and m['scope']=='PROOF_INPUTS_NO_KEYS_HISTORICAL_AUTHORITY_NOT_REAUTHENTICATED' and m['release']=='HOLD','PROFILE');need(ident(m)==m['digest']==expected,'MANIFEST_PIN');A.pin(m['workspace_head']);A.pin(m['plan_sha256']);items=m['items'];records=m['records'];need(type(items) is list and type(records) is list and 1<=len(items)==len(records)<=12,'CASE_COUNT');ids=set();receipts=[]
    import re
    for i,v in zip(items,records):
        keys(i,'id claim_sha256 job_raw_sha256 job_digest certificate_digest report_sha256 register_pin');cid=i['id'];need(type(cid) is str and re.fullmatch('case-[0-9]{2}',cid) is not None and cid not in ids and v['id']==cid,'CASE_ID');ids.add(cid)
        for name in ('claim_sha256','job_raw_sha256','job_digest','certificate_digest','report_sha256','register_pin'):A.pin(i[name])
        c=A.regular_read(dest/(cid+'-claim.json'),65536);b=A.regular_read(dest/(cid+'-job.json'),J.LIMIT);need(sha(c)==i['claim_sha256'] and sha(b)==i['job_raw_sha256'],'FILE_BINDING');o=load(c);need(o==v['claim'],'CLAIM_BINDING');j=load(b,J.LIMIT);need(j['digest']==i['job_digest'],'JOB_BINDING')
        # Private immutable inputs, not a second read of externally modifiable export files.
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'claim').write_bytes(c);(p/'job').write_bytes(b);a=A.audit(p/'claim',p/'job',i['job_digest'],**(profile or {}))
        cert=J.current(j);need(cert is not None and cert['digest']==i['certificate_digest']==a['result']['certificate_digest']==v['response']['certificate_digest'],'CERT_BINDING');q=parse(o);cells=[dict(path=x['path'],tag=x['proof']['tag'],box=list(map(str,box_for(q,x['path'])))) for x in cert['leaves']];need(v['response']['data']['cells']==cells and v['response']['data']['area']['interval']==cert['interval'],'PARTITION_BINDING');need(v['response']['snapshot_sha256']==sha(b),'SNAPSHOT_BINDING');receipts.append(a)
    derived=E.evaluate(records);need(derived==m['derived'],'DERIVED_BINDING');out=dict(schema='cg-a17e-evidence-verification-v1',manifest_digest=expected,scope='FRESH_DUAL_MATH_REPLAY_AND_AREA_TRANSFER_NOT_AUTHORITY_AUTHENTICATION',receipts=receipts,derived=derived,release='HOLD');out['digest']=sha(b'CG-A17E-REPLAY-V1\0'+canonical(out));return out
