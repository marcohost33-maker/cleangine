from pathlib import Path
import csv,json,zipfile,hashlib,re,collections
root=Path('/mnt/data');here=Path(__file__).resolve().parent
# Preserve original rows, no historical promotion; same ID must have same content.
ledger={};occ=collections.defaultdict(list)
def add(id,kind,phase,source,fields):
    payload=json.dumps(fields,ensure_ascii=False,sort_keys=True)
    if id in ledger and ledger[id][-1]!=payload:
        id=id+'@'+phase # preserve conflicting historical revision, not silently overwrite
    ledger.setdefault(id,[id,kind,phase,source,'NEW_A8' if phase=='A8' else 'HISTORICAL_RETAINED',payload]);occ[id].append(source)
for i in range(1,9):
    d=root/f'CG_Assurance_A{i}'
    for f in sorted(d.glob('*.tsv')):
        if not ('register' in f.name or 'PR_NR' in f.name):continue
        for r in csv.DictReader(f.open(encoding='utf8'),delimiter='\t'):
            r={str(k):str(v) for k,v in r.items() if k is not None};low={k.lower():v for k,v in r.items()};id=low.get('id');kind=low.get('kind') or low.get('type')
            if not id or not kind:continue
            phase=(re.search(r'A[1-8]',id) or [f'A{i}'])[0];add(id,kind,phase,f'{d.name}/{f.name}',r)
# A4 audit had no standalone TSV: extract the separately reviewed classes, not all donor claims as validated.
for i,(k,f) in enumerate([('NR','Ritz source misdiagnosis: historic LE24-F16 already squared gap'),('NR','Claude verifier accepts extra nodes, stale stored digest, budget substitution and float type'),('NR','Squared-distance containment without sign admits external disk'),('NR','Numerical Kreiss/peak grid samples not rigorously certified or optimized'),('NR','Historical runner does not fail closed on module exit or preserve evidence'),('PR','Explicit signed disk containment and capped squared Ritz bound'),('PR','Deterministic Pareto tie-break; separate unpruned DP replay'),('NR','Claude native FLINT missing; Sturm rerun timeout')],1):
    add(f'CG-A4-AUD-{i:02}',k,'A4','CG_Assurance_A4/AUDIT.md',{'finding':f,'status':'historical scoped audit; not newly re-run in A8'})
# Keep Claude register with original IDs and claims as donor evidence, not independent A8 confirmation.
for line in (root/'2026-12-13_ANTWORT_007acc2_Cleangine_R30_Rev3_Gegenaudit_Claude-Cloud.md').read_text().splitlines():
    if line.startswith('| CG30R3-'):
        cells=[x.strip() for x in line.strip('|').split('|')];add(cells[0],cells[1],'Claude-R30Rev3','Claude Gegen-Audit §5',{'raw_row':line,'status':'donor claim, subject to A4 adjudication'})
with (here/'CG_CONSOLIDATED_REGISTER.tsv').open('w',encoding='utf8',newline='') as f:
    w=csv.writer(f,delimiter='\t');w.writerow(['ID','Kind','Origin','First_source','Evidence_class','Original_fields_JSON','Other_occurrences']);w.writerows([r+['; '.join(occ[id])] for id,r in sorted(ledger.items())])
# Byte deduplicated code inventory, not just paths.
inv={}
for i in range(1,8):
    p=root/f'Cleangine_Assurance_A{i}_2026-12-13.zip'
    with zipfile.ZipFile(p) as z:
        for n in z.namelist():
            if not n.endswith('.py'):continue
            b=z.read(n);h=hashlib.sha256(b).hexdigest();v=inv.setdefault(h,[len(b),set(),set()]);v[1].add(n);v[2].add(f'A{i}')
for p in sorted(here.glob('*.py')):
    b=p.read_bytes();h=hashlib.sha256(b).hexdigest();v=inv.setdefault(h,[len(b),set(),set()]);v[1].add(p.name);v[2].add('A8')
with (here/'CG_CODE_INVENTORY.tsv').open('w',encoding='utf8',newline='') as f:
    w=csv.writer(f,delimiter='\t');w.writerow(['SHA256','Bytes','Paths','Releases','Promotion']);w.writerows([h,v[0],'; '.join(sorted(v[1])),','.join(sorted(v[2])),'CANDIDATE_NOT_ADOPTED'] for h,v in sorted(inv.items()))
print('register',len(ledger),collections.Counter(r[1] for r in ledger.values()),'unique code',len(inv))
