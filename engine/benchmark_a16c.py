"""Paired local measurements; no hardware or physical crash guarantees."""
import json, os, sqlite3, statistics as st, sys, tempfile, time
from pathlib import Path
import a16c_authority as X
from cg_contract import canonical,load,sha,need
from test_a15c import C,A,T,CLAIM
from families import make
ROOT=Path(__file__).resolve().parent

def timed(f):
    t=time.perf_counter_ns();v=f();return v,(time.perf_counter_ns()-t)/1e6

def getcert(p,k,h):
    z=X.S.export_snapshot(p,k,h);return X.S.J.current(z['job'])

def inner(p,k,z,d):
    with X.tx(p) as db:s,b,h,_=X.fetch(db,k,z['head'])
    dst=d/'extracted';dst.write_bytes(b);return dst

def go(p,k,z,kind,args,**kw):
    z=X.reserve(p,k,z['head'],kind,args);z=X.perform(p,k,z['head'],**kw);need(z['status']=='COMMITTED','BENCH_COMMIT');return z

def direct(p,k,z):
    z=X.S.reserve(p,k,z['head'],C,A);z=X.S.perform(p,k,z['head']);need(z['status']=='COMMITTED','BENCH_DIRECT');return z

def main():
    if hasattr(os,'sched_getaffinity'):os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    k=os.urandom(32);rows=[];queries=[];maintenance=[];demo=[]
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp);cp=d/'grcar';cp.write_bytes(canonical(dict(make('grcar',4)['claim'],depth=6,budget=64)));diag=d/'diag';diag.write_bytes(canonical({'schema':'cg-a3-claim-v1','matrix':[[['0','0']]],'domain':['-3','3','-3','3'],'epsilon':'1/2','depth':4,'budget':16,'target_unknown':'1/3'}))
        for name,claim in [('companion-4',CLAIM),('grcar-4',cp),('diagonal-1',diag)]:
            for i in range(3):
                rd=d/f'{name}-{i}';rd.mkdir();p=rd/'direct';q=rd/'authority';a=X.S.init(p,k,claim,T);b=X.init(q,k,claim,T);values={};times={}
                for mode in (('direct','authority') if i%2==0 else ('authority','direct')):
                    values[mode],times[mode]=timed(lambda:direct(p,k,a) if mode=='direct' else go(q,k,b,'compute',{'compute':C,'audit':A}))
                a,b=values['direct'],values['authority'];staged=inner(q,k,b,rd);cert1=getcert(p,k,a['head']);cert2=getcert(staged,k,b['inner_head']);need(canonical(cert1)==canonical(cert2) and a['reserved']==b['reserved'],'BENCH_MISMATCH');rows.append({'case':name,'i':i,'ms':times,'certificate_equal':True,'reserved_equal':True,'interval':cert1['interval'],'authority_bytes':q.stat().st_size,'direct_bytes':p.stat().st_size})
        p=d/'demo-authority';z=X.init(p,k,CLAIM,T);demo.append({'stage':'init','state':z});z=go(p,k,z,'compute',{'compute':C,'audit':A});demo.append({'stage':'compute','state':z});staged=inner(p,k,z,d);keyfile=d/'key';keyfile.write_bytes(k);keyfile.chmod(0o600);r={'schema':X.C.REQUEST,'consumer':'research-engine','operation':'area_interval','claim_sha256':z['claim_sha256'],'params':{}};rq=d/'request';rq.write_bytes(canonical(r));args=dict(request=r,cpu=2,seconds=5,memory=128)
        for i in range(7):
            times={};out={}
            for mode in (('direct','authority') if i%2==0 else ('authority','direct')):
                if mode=='direct':out[mode],times[mode]=timed(lambda:X.Q.query(staged,keyfile,z['inner_head'],rq))
                else:out[mode],times[mode]=timed(lambda:go(p,k,z,'query',args))
            z=out['authority'];need(z['receipt']['response']==out['direct']['response'],'QUERY_MISMATCH');queries.append({'i':i,'ms':times,'same_response':True,'reserved':z['reserved'],'authority_bytes':p.stat().st_size})
        demo.append({'stage':'7_queries','state':z})
        for i in range(3):
            backup=d/f'backup-{i}';z,bt=timed(lambda:go(p,k,z,'backup',dict(profile=A,seconds=20),destination=backup));need(z['delivery']=='PUBLISHED_ARCHIVE_ONLY','DELIVERY');h=sha(backup.read_bytes());z,rt=timed(lambda:go(p,k,z,'restore-check',dict(profile=A,seconds=20,expected_sha256=h),source=backup));maintenance.append({'i':i,'backup_ms':bt,'restore_check_ms':rt,'same_inner':z['inner_head']==demo[-1]['state']['inner_head'],'database_bytes':backup.stat().st_size});need(maintenance[-1]['same_inner'],'MAINTENANCE_MUTATED')
        demo.append({'stage':'3_backup_restore_checks','state':z})
    def summary(rs):return {'pairs':len(rs),'direct_median_ms':st.median(x['ms']['direct'] for x in rs),'authority_median_ms':st.median(x['ms']['authority'] for x in rs),'paired_overhead_median':st.median(x['ms']['authority']/x['ms']['direct'] for x in rs)}
    z={'python':sys.version.split()[0],'sqlite':sqlite3.sqlite_version,'cpu_affinity':sorted(os.sched_getaffinity(0)),'compute':rows,'compute_summary':summary(rows),'compute_cases':{n:summary([x for x in rows if x['case']==n]) for n in ('companion-4','grcar-4','diagonal-1')},'query':queries,'query_summary':summary(queries),'maintenance':maintenance,'maintenance_medians':{'backup_ms':st.median(x['backup_ms'] for x in maintenance),'restore_check_ms':st.median(x['restore_check_ms'] for x in maintenance)},'scope':'One compute epoch per paired case; query direct A16b bounded worker versus A16c reserve+perform; maintenance timing includes ledger transactions; no live keys or DBs in report.'}
    (ROOT/'A16c_MEASUREMENTS.json').write_text(json.dumps(z,indent=2)+'\n');(ROOT/'A16c_example.json').write_text(json.dumps(demo,indent=2)+'\n');print(json.dumps({k:v for k,v in z.items() if k not in ('compute','query','maintenance')},indent=2))
if __name__=='__main__':main()
