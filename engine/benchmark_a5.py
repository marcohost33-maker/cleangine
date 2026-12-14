"""Paired local benchmark. Exact same claim, canonical certificate and receipt.
Historical baseline modules loaded separately; shared unchanged contract and C type.
No wall-clock speed guarantee. Raw timings retained. Single process per run.
"""
import importlib.util, tempfile, zipfile, pathlib, time, statistics, json, sys, hashlib
from cg_contract import canonical,sha,need
from families import suite
import cg_generate as G,cg_verify as V,a4
ROOT=pathlib.Path(__file__).resolve().parent
BASE_PIN='380d8ecf998ecb6e6561d3f258de34f781e32da4e4de7e412cebb0d68b3a7602'
need(sha((ROOT/'A4_baseline.zip').read_bytes())==BASE_PIN,'BASELINE_PIN')
def load_module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def run(reps=3,depth=0,ids=None):
    with tempfile.TemporaryDirectory() as tmp:
        p=pathlib.Path(tmp)
        with zipfile.ZipFile(ROOT/'A4_baseline.zip') as z:
            for name in ('cg_generate.py','cg_verify.py','a4.py'):(p/name).write_bytes(z.read(name))
        bg,bv,ba=[load_module('baseline_'+name,p/(name+'.py')) for name in ('cg_generate','cg_verify','a4')]
        for fixture in suite():
            if ids is not None and fixture['id'] not in ids:continue
            o=dict(fixture['claim'],depth=depth,budget=1 if depth==0 else 4)
            row={'id':fixture['id'],'depth':depth,'claim_sha256':sha(canonical(o)),'runs':[]}
            expected=None
            for i in range(reps):
                for name,g,v,a in ([('A4',bg,bv,ba),('A5',G,V,a4)] if i%2==0 else [('A5',G,V,a4),('A4',bg,bv,ba)]):
                    # Explicit cold caches per repetition (within-run reuse allowed).
                    if name=='A5': G.base_gram.cache_clear();V._real_gram.cache_clear()
                    t=time.perf_counter_ns();c=g.solve(o);t1=time.perf_counter_ns();r=v.verify(o,c);t2=time.perf_counter_ns()
                    # Compare A4 serialization and tie-breaking on the same certified map.
                    q=a.parse(o);p=a.payload(o,c,a.optimize(q,a.map_of(c)));p['root']=a.digest(p);t3=time.perf_counter_ns()
                    blob=canonical([c,r,p]);h=sha(blob)
                    if expected is None:expected=h
                    need(h==expected,'BYTE_DIFFERENCE:'+fixture['id']);row['runs'].append({'version':name,'generate_ms':(t1-t)/1e6,'verify_ms':(t2-t1)/1e6,'tie_ms':(t3-t2)/1e6,'total_ms':(t3-t)/1e6,'result_sha256':h})
            row['unknown']=r['front'][-1]['unknown_fraction'];row['states']=r['states'];row['leaf_count']=r['front'][-1]['leaves'];row['median_ms']={k:statistics.median(x['total_ms'] for x in row['runs'] if x['version']==k) for k in ('A4','A5')};row['speedup']=row['median_ms']['A4']/row['median_ms']['A5'];print(json.dumps(row),flush=True)
if __name__=='__main__':run(int(sys.argv[1]) if len(sys.argv)>1 else 3,int(sys.argv[2]) if len(sys.argv)>2 else 0,set(sys.argv[3:]) if len(sys.argv)>3 else None)
