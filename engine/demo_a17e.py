import os,tempfile,time,json,argparse
from pathlib import Path
import a17d_workspace as W,a17e_evidence as V
from cg_contract import canonical,need
from test_a17e import real_plan

def main():
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);args=p.parse_args();dest=args.output.absolute();dest.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory() as d:
        root=Path(d)/'w';k=os.urandom(32);v=W.init(root,k,real_plan())
        for i in range(2):v=W.reserve(root,k,v['head']);v=W.perform(root,k,v['head']);need(v['events'][i]['status']=='COMPLETE','DEMO_FAILED')
        t=time.perf_counter_ns();m=V.export(root,k,v['head'],dest/'proof');export_ms=(time.perf_counter_ns()-t)/1e6
    # Verify only after original workspace and keys have been removed.
    t=time.perf_counter_ns();r=V.verify(dest/'proof',m['digest']);replay_ms=(time.perf_counter_ns()-t)/1e6
    (dest/'fresh_replay.json').write_bytes(canonical(r));(dest/'metrics.json').write_text(json.dumps(dict(export_ms=export_ms,replay_ms=replay_ms,cases=len(r['receipts']),epochs=sum(x['result']['committed_replayed'] for x in r['receipts']),manifest_digest=m['digest'],scope='synthetic models; source workspace removed before replay'),indent=2));print(json.dumps(dict(manifest=m['digest'],export_ms=export_ms,replay_ms=replay_ms,epochs=sum(x['result']['committed_replayed'] for x in r['receipts'])),indent=2))
if __name__=='__main__':main()
