"""Strict replay of historical R30 fixture; read-only input; explicit scoped results."""
from cg_math import *
from pathlib import Path
import hashlib,json,math,statistics,sys,platform

ROOT=Path(__file__).resolve().parent
PIN='4e8a8c0eb587e16b4687e68545a408cb8a708e0d49ac8ee5849dc6f11d31bd86'
ROSTER=((2,4),(3,8),(4,16),(5,32),(6,8),(6,16),(6,19),(6,32),(6,64))
Q=parse_claim({'matrix':[[['-1','0'],['8','0']],[['0','0'],['-1','0']]],'epsilon':'1/2','domain':['-3','3','-3','3']})
TAGS=('INSIDE','OUTSIDE','UNKNOWN')
def digest(b):return hashlib.sha256(b).hexdigest()
def read_bounded(p,limit=262144):
    with open(p,'rb') as f: b=f.read(limit+1)
    require(len(b)<=limit,'INPUT_SIZE');return b

def strict_load(b):
    def pairs(seq):
        d={}
        for k,v in seq:
            require(k not in d,'DUPLICATE_KEY');d[k]=v
        return d
    def constant(s):raise Invalid('NONFINITE_JSON')
    require(type(b) is bytes and len(b)<=262144,'INPUT_SIZE')
    try:return json.loads(b.decode('utf-8'),object_pairs_hook=pairs,parse_constant=constant)
    except (UnicodeError,ValueError,RecursionError) as e:
        if isinstance(e,Invalid):raise
        raise Invalid('JSON_PARSE') from e

def fields(o,keys):require(type(o) is dict and set(o)==set(keys.split()),'FIELDS')
def finite(x):require(type(x) in (int,float) and math.isfinite(x) and x>=0,'TIMING_VALUE');return x

def atan_bounds(x,n=32):
    s=sum(((-1)**k*x**(2*k+1)/F(2*k+1) for k in range(n)),F(0));t=s+(-1)**n*x**(2*n+1)/F(2*n+1);return min(s,t),max(s,t)
def clipped_bounds():
    a,b=atan_bounds(F(1,5));c,d=atan_bounds(F(1,239));e,f=atan_bounds(F(1,4));return 1+F(17,4)*(16*a-4*d-f),1+F(17,4)*(16*b-4*c-e)

def partition(q,rows,depth,budget):
    require(type(rows) is list and 1<=len(rows)<=budget,'LEAF_BUDGET');d=q.domain;leaves={};counts=dict.fromkeys(TAGS,0);areas=dict.fromkeys(TAGS,F(0))
    for row in rows:
        require(type(row) is list and len(row)==5,'LEAF_SHAPE');b=box(row[:4]);t=row[4];require(type(t) is str and t in TAGS,'LABEL');require(d[0]<=b[0]<b[1]<=d[1] and d[2]<=b[2]<b[3]<=d[3],'OUT_OF_DOMAIN');require(b not in leaves,'DUPLICATE_LEAF');require(t=='UNKNOWN' or t==classify(q,b),'LABEL_FALSE');leaves[b]=t;counts[t]+=1;areas[t]+=area(b)
    def tree(b,ls,h):
        if ls==frozenset((b,)):return True
        if h==0:return False
        for axis in (0,1):
            l,r=split(b,axis);i=axis*2;m=l[i+1];ll=frozenset(x for x in ls if x[i+1]<=m);rr=frozenset(x for x in ls if x[i]>=m)
            if ll and rr and len(ll)+len(rr)==len(ls) and tree(l,ll,h-1) and tree(r,rr,h-1):return True
        return False
    require(tree(d,frozenset(leaves),depth),'PARTITION_TREE');total=area(d);require(sum(areas.values())==total,'AREA_TOTAL');return counts,[str(areas['INSIDE']),str(total-areas['OUTSIDE'])],areas['UNKNOWN']/total

def replay(j):
    fields(j,'scope python platform analytic_area analytic_fraction rows');require(j['scope']=='Jordan exact geometry, R30 direct 5 repetitions per case','SCOPE');require(all(type(j[x]) is str and 0<len(j[x])<=512 for x in ('python','platform')),'ENVIRONMENT');finite(j['analytic_area']);finite(j['analytic_fraction']);require(abs(j['analytic_area']-17*math.pi/4)<1e-12 and abs(j['analytic_fraction']-17*math.pi/144)<1e-12,'HISTORICAL_FULL_CIRCLE')
    require(type(j['rows']) is list and len(j['rows'])==len(ROSTER),'ROW_ROSTER');ncert=visits=0;out=[]
    for row,(d,k) in zip(j['rows'],ROSTER):
        fields(row,'depth budget quality target events frontier median_ms min_ms max_ms raw_ms checkpoint_bytes');require((integer(row['depth'],0,6),integer(row['budget'],1,128))==(d,k),'ROW_ROSTER');integer(row['events'],0,1538);integer(row['checkpoint_bytes'],1,2097152)
        p=optimize(Q,d,k);expected=[[str(n),str(u/36)] for n,u in p];require(row['frontier']==expected,'FRONT_MISMATCH')
        quality=min(p,key=lambda x:(x[1],x[0]));target=next((x for x in p if x[1]/36<=F(1,3)),None)
        for key,choice in [('quality',quality),('target',target)]:
            c=row[key];require((c is None)==(choice is None),'TARGET_AVAILABILITY')
            if c is None:continue
            fields(c,'counts bounds unknown boxes');fields(c['counts'],'INSIDE OUTSIDE UNKNOWN');require(all(type(v) is int and v>=0 for v in c['counts'].values()),'COUNT_TYPE');require(type(c['bounds']) is list and len(c['bounds'])==2,'BOUNDS_SHAPE');l,h=map(rat,c['bounds']);u0=rat(c['unknown']);counts,bounds,u=partition(Q,c['boxes'],d,k);require(counts==c['counts'] and bounds==c['bounds'] and u==u0,'RECEIPT_MISMATCH');require((sum(counts.values()),u*36)==choice,'OBJECTIVE_MISMATCH');a,b=clipped_bounds();require(l<=a<=b<=h,'ANALYTIC_ENCLOSURE');ncert+=1;visits+=sum(counts.values())
        raw=row['raw_ms'];require(type(raw) is list and len(raw)==5,'TIMING_COUNT');raw=list(map(finite,raw));require([finite(row[x]) for x in ('min_ms','median_ms','max_ms')]==[min(raw),statistics.median(raw),max(raw)],'TIMING_SUMMARY');out.append({'depth':d,'budget':k,'front':expected})
    return {'certificate_count':ncert,'leaf_visits':visits,'fronts':len(out),'timing_summaries':len(out),'rows':out,'analytic_clipped_interval':[str(x) for x in clipped_bounds()]}

def main():
    try:
        b=read_bounded(ROOT/'r30_fixture.json');require(digest(b)==PIN,'FIXTURE_PIN');r=replay(strict_load(b));r.update({'schema':'cg-assurance-receipt-v1','scope':'R30 stored Jordan fixture, independent exact 2x2 reference','math_status':'PASS_SCOPED','release':'HOLD','provenance':'LOCAL_BYTE_PIN_NOT_AUTHENTICATED','lean':'NOT_RUN','flint':'NOT_RUN','r30_runtime':'NOT_RUN','fixture_sha256':digest(b),'code_sha256':{x:digest((ROOT/x).read_bytes()) for x in ('cg_math.py','cg_replay.py')},'python':platform.python_version(),'platform':platform.platform()});print(json.dumps(r,indent=2,allow_nan=False));return 0
    except (Invalid,OSError,OverflowError,TypeError,KeyError) as e:print(json.dumps({'schema':'cg-assurance-receipt-v1','math_status':'FAIL','release':'HOLD','reason':str(e)}),file=sys.stderr);return 2
if __name__=='__main__':sys.exit(main())
