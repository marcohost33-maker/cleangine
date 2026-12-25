"""A17g3: project ledger with single-use activation and one resource contract (docs/ADR-006).

A decision of A17g becomes a workspace at most once, all activations together stay within limits fixed at
creation, and each case begins at most once. Charges are never returned. This holds for clients that use this
module, as long as the anchor only moves forward. It binds nobody who holds the workspace key and calls
a17d_workspace or a17g_adaptive.initialize directly. Trusted local POSIX only, no sandbox.

Every change: write the next state under its own head, advance the anchor, publish. It has happened when the
anchor moved, not before and not after. Each attempt carries a random key, so no two attempts have the same head
and finding the own head in the anchor proves that this attempt moved it. The permission to begin a case exists
only in the running call of run_case. It is never read back from the ledger.
"""
import contextlib, copy, hashlib, hmac, os, re, secrets, tempfile, threading
from pathlib import Path
import a17g_adaptive as G
import a17g3_anchor as Anchor
from cg_contract import Invalid, canonical, integer, keys, load, need, sha
W=G.W; S=G.S; D=G.D; B=G.B; FIELDS=G.FIELDS
SCHEMA='cg-a17g3-project-v1'; CAP=512*1024; CASE_BYTES=160; SEQ_DIGITS=10
INTENT,ACTIVE,FORFEITED='INTENT','ACTIVE','FORFEITED'
SCOPE='SINGLE_USE_FOR_CLIENTS_OF_THIS_LEDGER_ONLY_A17G_INITIALIZE_STILL_FORKS'

def code():return sha(canonical([sha(Path(m).read_bytes()) for m in (__file__,Anchor.__file__)]))

def mac(k,s):
    need(type(k) is bytes and len(k)==32,'KEY_LENGTH');return hmac.new(k,b'CG-A17G3-PROJECT-V1\0'+canonical(s),hashlib.sha256).hexdigest()

def activations(s):return [e for e in s['entries'] if e['kind']=='activation']
def find(s,decision):return next((e for e in activations(s) if e['decision']==decision),None)
def starts(s,decision):return sum(e['kind']=='case' and e['decision']==decision for e in s['entries'])
def charged(s):return {f:sum(e['charge'][f] for e in activations(s)) for f in FIELDS}

def validate(s,root):
    keys(s,'schema root project code limits anchor entries attempt seq previous release')
    need(s['schema']==SCHEMA and s['root']==str(root) and s['code']==code() and s['release']=='HOLD','PROJECT_PROFILE')
    for x in (s['project'],s['attempt']):need(type(x) is str and re.fullmatch('[0-9a-f]{32}',x) is not None,'PROJECT_IDENTITY')
    G.validate_budget(s['limits']);keys(s['anchor'],'kind protection location');need(type(s['entries']) is list,'ENTRIES');seen={};places=set();seq=0
    for e in s['entries']:
        need(type(e) is dict,'ENTRY')
        if e.get('kind')=='activation':
            keys(e,'kind decision source plan_sha256 cases charge destination workspace_head status')
            for x in (e['decision'],e['source'],e['plan_sha256'],e['workspace_head']):D.S.B.pin(x)
            need(e['decision'] not in seen,'DECISION_TWICE');integer(e['cases'],1,S.MAX_CASES);G.validate_budget(e['charge'])
            need(type(e['destination']) is str and e['destination'] not in places,'DESTINATION_TWICE');places.add(e['destination'])
            need(e['status'] in (INTENT,ACTIVE,FORFEITED),'STATUS');seen[e['decision']]=[e,0];seq+=1 if e['status']==INTENT else 2
        else:
            keys(e,'kind decision index');need(e['kind']=='case' and e['decision'] in seen,'CASE_WITHOUT_ACTIVATION');a=seen[e['decision']]
            need(a[0]['status']==ACTIVE and type(e['index']) is int and e['index']==a[1]<a[0]['cases'],'CASE_ORDER');a[1]+=1;seq+=1
    total=charged(s);need(all(total[f]<=s['limits'][f] for f in FIELDS),'PROJECT_LIMIT');need(type(s['seq']) is int and s['seq']==seq,'SEQUENCE')
    if seq:D.S.B.pin(s['previous'])
    else:need(s['previous'] is None,'GENESIS')

def view(s,h):
    used=charged(s);rows=[dict(e,started=starts(s,e['decision'])) for e in copy.deepcopy(activations(s))]
    return dict(schema='cg-a17g3-status-v1',project=s['project'],head=h,sequence=s['seq'],limits=dict(s['limits']),charged=used,remaining={f:s['limits'][f]-used[f] for f in FIELDS},activations=rows,anchor=dict(s['anchor']),scope=SCOPE,release='HOLD')

def read(path,root,k):
    o=load(D.S.B.regular_read(path,CAP),CAP);keys(o,'state head');h=D.S.B.pin(o['head']);need(hmac.compare_digest(h,mac(k,o['state'])),'PROJECT_KEY');validate(o['state'],root);return o['state'],h

def prepared(root,h):return root/'states'/f'{h}.json'
def lock(root):need(root.is_dir(),'NO_PROJECT');return D.A9.lock(root/'project.json')

def current(root,k,anchor):
    """The anchored state. Publishes a state that was anchored but not published; refuses everything else that differs."""
    s=h=None;at=anchor.read()
    if os.path.lexists(root/'project.json'):
        s,h=read(root/'project.json',root,k);need(s['anchor']==anchor.identity(),'ANOTHER_ANCHOR')
        if h==at:return s,h
    need(at is not None,'NOTHING_ANCHORED');need(os.path.lexists(prepared(root,at)),'PROJECT_STALE')
    n,g=read(prepared(root,at),root,k);need(g==at,'PREPARED_NAME');need(n['anchor']==anchor.identity(),'ANOTHER_ANCHOR')
    if s is not None:need(n['project']==s['project'],'ANOTHER_PROJECT');need(n['seq']>s['seq'],'ANCHOR_WENT_BACK')
    D.A9.atomic(root/'project.json',canonical(dict(state=n,head=g)));return n,g

def commit(root,k,anchor,s,h):
    """Make s the successor of the state with head h, or raise. Returns only if this attempt moved the anchor."""
    # validate refuses a sum above a limit and a destination used before, before anything is written
    s['attempt']=secrets.token_hex(16);s['previous']=h;s['seq']+=h is not None;validate(s,root);new=mac(k,s);raw=canonical(dict(state=s,head=new))
    need(len(raw)+SEQ_DIGITS-len(str(s['seq']))+CASE_BYTES*sum(e['cases']-starts(s,e['decision']) for e in activations(s) if e['status']!=FORFEITED)<=CAP,'PROJECT_FULL')
    B.publish_new(prepared(root,new),raw)
    try:won=anchor.advance(h,new)
    except Anchor.Unknown:
        won=anchor.read()==new;need(won,'ANCHOR_ANSWER_LOST')               # the head is unique to this attempt; still no answer: an interruption
    if not won:prepared(root,new).unlink();need(False,'PROJECT_MOVED_ON')
    D.A9.atomic(root/'project.json',raw);return s,new

def outside(p,reason):
    """Not inside any workspace or project, whoever made it: there it could take the place of a case, and it would be
    restored together with the rest. They are recognized by the names of their files."""
    need(not any(os.path.lexists(a/name) for a in p.parents for name in ('workspace.json','project.json')),reason)

def linkable(folder):
    """A workspace is published with a hard link. Tried before the decision is spent, not after."""
    try:
        with tempfile.TemporaryDirectory(prefix='.cg-a17g3-',dir=folder) as d:x=Path(d)/'x';x.write_bytes(b'');os.link(x,Path(d)/'y')
    except OSError as e:raise Invalid('DESTINATION_WITHOUT_LINKS') from e

def create(root,k,anchor,limits):
    """A new project with limits that cannot be changed later. The anchor must be unused."""
    root=W.path(root);G.validate_budget(limits);mac(k,None);outside(root,'EXTERNAL_PROJECT')
    if isinstance(anchor,Anchor.LocalAnchor):need(not anchor.path.is_relative_to(root),'EXTERNAL_ANCHOR');outside(anchor.path,'EXTERNAL_ANCHOR')
    need(anchor.read() is None,'ANCHOR_IN_USE');root.mkdir(mode=0o700);(root/'states').mkdir(mode=0o700)
    with lock(root):return view(*commit(root,k,anchor,dict(schema=SCHEMA,root=str(root),project=secrets.token_hex(16),code=code(),limits={f:limits[f] for f in FIELDS},anchor=anchor.identity(),entries=[],attempt=None,seq=0,previous=None,release='HOLD'),None))

def status(root,k,anchor):
    root=W.path(root)
    with lock(root):return view(*current(root,k,anchor))

def first_head(dest,destkey,plan):
    """Head that a17d_workspace.init will give, known before the workspace exists."""
    s=dict(schema=W.SCHEMA,root=str(dest),code=sha(Path(W.__file__).read_bytes()),plan=plan,plan_sha256=S.digest(plan),events=[],seq=0,previous=None,release='HOLD');W.validate(s,dest);return W.mac(destkey,s)

def content(decision):
    """Digest of a decision, computed from its content."""
    need(type(decision) is dict and 'digest' in decision,'DECISION_PIN');h=sha(b'CG-A17G-DECISION-V1\0'+canonical({a:b for a,b in decision.items() if a!='digest'}));need(h==decision['digest'],'DECISION_PIN');return h

def activate(root,k,anchor,source,sourcekey,sourcehead,decision,expected,dest,destkey):
    """Charge the whole plan of a replayed decision, then create its workspace. Once per decision, for ever."""
    root=W.path(root);dest=W.path(dest);source=W.path(source);need(content(decision)==expected,'DECISION_PIN')
    with lock(root):
        s,h=current(root,k,anchor);need(find(s,expected) is None,'DECISION_ALREADY_USED')
        need(canonical(G.decide(source,sourcekey,sourcehead,decision['budget'],decision['profiles'],decision['candidates']))==canonical(decision),'DECISION_REPLAY');need(decision['selected'] is not None,'NO_AFFORDABLE_UNSAMPLED_CASE')
        outside(dest,'EXTERNAL_DESTINATION');need(not any(x.is_relative_to(dest) for x in (root,source)),'EXTERNAL_DESTINATION');need(dest.parent.is_dir() and not os.path.lexists(dest),'DESTINATION_EXISTS')
        linkable(dest.parent);plan=decision['selected']['plan']
        s['entries'].append(dict(kind='activation',decision=expected,source=sha(canonical(decision['source'])),plan_sha256=S.digest(plan),cases=len(plan['cases']),charge=dict(plan['total']),destination=str(dest),workspace_head=first_head(dest,destkey,plan),status=INTENT))
        s,h=commit(root,k,anchor,s,h);return complete(root,k,anchor,s,h,decision,destkey)

def complete(root,k,anchor,s,h,decision,destkey):
    e=find(s,decision['digest']);dest=Path(e['destination']);plan=decision['selected']['plan'];need(first_head(dest,destkey,plan)==e['workspace_head'],'DESTINATION_KEY')
    if not os.path.lexists(dest):W.init(dest,destkey,plan)
    need(os.path.lexists(dest/'workspace.json'),'DESTINATION_INCOMPLETE');W.read(dest,destkey,e['workspace_head']);e['status']=ACTIVE;return view(*commit(root,k,anchor,s,h))

def intent(s,digest):
    e=find(s,digest);need(e is not None,'DECISION_NOT_ACTIVATED');need(e['status']==INTENT,'ACTIVATION_FINAL');return e

def settle(root,k,anchor,decision,destkey):
    """Finish an interrupted activation: the same one, not a second one. The decision is not replayed again."""
    root=W.path(root);digest=content(decision)
    with lock(root):
        s,h=current(root,k,anchor);intent(s,digest);return complete(root,k,anchor,s,h,decision,destkey)

def forfeit(root,k,anchor,digest):
    """Give up an interrupted activation. The charge stays, and the decision stays used."""
    root=W.path(root)
    with lock(root):
        s,h=current(root,k,anchor);intent(s,digest)['status']=FORFEITED;return view(*commit(root,k,anchor,s,h))

def active(s,digest):
    e=find(s,digest);need(e is not None,'DECISION_NOT_ACTIVATED');need(e['status']==ACTIVE,'ACTIVATION_NOT_ACTIVE');return e

def usable(s,digest,destkey,head):
    """(activation, workspace state, cases recorded in the workspace, cases started in the ledger)."""
    e=active(s,digest);w,_=W.read(Path(e['destination']),destkey,head)
    need(w['plan_sha256']==e['plan_sha256'],'WORKSPACE_PLAN');n=len(w['events']);m=starts(s,digest);need(n<=m,'CASE_OUTSIDE_LEDGER');return e,w,n,m

def patiently(stop,f,*a):
    """f(*a) as soon as nobody reads the workspace. f takes the lock of the workspace before it does anything, so
    CHECKPOINT_BUSY means that nothing was done. The start is spent already: giving up would lose the case. Only stop ends the wait,
    and the answer then has a name of its own."""
    while True:
        try:return f(*a)
        except Invalid as e:
            if str(e)!='CHECKPOINT_BUSY':raise
            if stop.wait(.05):raise Invalid('STOPPED_AFTER_START') from e

@contextlib.contextmanager
def held(dest):
    """The lock of a workspace, and a way into the folder that has it. The way goes through the open folder, not through its name:
    it leads there also when the folder has been renamed or another one stands in its place."""
    fd=os.open(dest,os.O_RDONLY|os.O_DIRECTORY)
    try:
        inside=Path(f'/proc/self/fd/{fd}')
        with D.A9.lock(inside/'workspace.json'):yield inside
    finally:os.close(fd)

def same(ours,dest):
    """Does the path lead to the folder that is held, and is the lock file in it still the same?"""
    return all(os.path.samestat(a,os.stat(b)) for a,b in zip(ours,(dest,dest/'workspace.json.lock')))

def perform(dest,destkey,head,stop):
    """W.perform with a fence before the result is written. The work can take long, and meanwhile an older copy of the workspace
    can come back and somebody else can go on in it. The lock does not show that: it belongs to the folder that was there before.
    So the result is written only if folder and lock file are still the ones held here and the reservation is still the last
    state. It is written into the folder that is held, so one that comes in its place after that look is not touched either, and
    the path is looked at once more before anything is reported."""
    with held(dest) as inside:
        ours=[os.stat(inside),os.stat(inside/'workspace.json.lock')];w,h=W.read(dest,destkey,head);need(w['events'] and w['events'][-1]['status']=='RESERVED','NOT_RESERVED')
        i=len(w['events'])-1;e=w['events'][i];folder=dest/e['id'];need(not folder.exists(),'UNCERTAIN_CASE_NO_RETRY')
        try:W.S.run(W.one_plan(w,i),folder,stop);r=W.verify_case(dest,w,i);e.update(status='COMPLETE',report_sha256=r['report_sha256'],register_pin=r['records'][0]['register_pin'])
        except Exception:e['status']='FAILED'
        try:unchanged=same(ours,dest) and W.read(dest,destkey,h)[1]==h
        except (Invalid,OSError):unchanged=False
        need(unchanged,'WORKSPACE_REPLACED');v=put(inside,dest,destkey,w,h)
        try:unchanged=same(ours,dest)
        except OSError:unchanged=False
        need(unchanged,'WORKSPACE_REPLACED');return v

def put(inside,root,k,s,h):
    """W.write, except that the file goes through the folder that is held."""
    s['seq']+=1;s['previous']=h;W.validate(s,root);new=W.mac(k,s);raw=canonical(dict(state=s,head=new));need(len(raw)<=W.CAP,'WORKSPACE_CAP');D.A9.atomic(inside/'workspace.json',raw);return W.view(s,new)

def run_case(root,k,anchor,digest,destkey,head,stop=None):
    """Begin the next case and run it. A start that is in the ledger already is never begun again, whoever wrote it."""
    root=W.path(root);stop=stop or threading.Event()
    with lock(root):
        s,h=current(root,k,anchor);e,w,n,m=usable(s,digest,destkey,head);dest=Path(e['destination']);need(n==m and not (n and w['events'][-1]['status']=='RESERVED'),'CASE_ALREADY_STARTED');need(n<e['cases'],'ALL_CASES_STARTED')
        need(not os.path.lexists(dest/w['plan']['cases'][n]['id']),'CASE_PATH_EXISTS')
        with held(dest):pass                                               # in use, or no way in: refuse now, while it costs nothing
        need(not stop.is_set(),'STOPPED_BEFORE_START');s['entries'].append(dict(kind='case',decision=digest,index=n));s,h=commit(root,k,anchor,s,h)
    v=patiently(stop,W.reserve,dest,destkey,head);return dict(project=view(s,h),workspace=patiently(stop,perform,dest,destkey,v['head'],stop))

def forfeit_case(root,k,anchor,digest,destkey,head):
    """Close a case that was started and has no outcome in this workspace: interrupted, or the workspace is a restored copy.
    Stop the client that may still be working on it first: its work would be lost."""
    root=W.path(root)
    with lock(root):
        s,h=current(root,k,anchor);e,w,n,m=usable(s,digest,destkey,head);dest=Path(e['destination']);pending=bool(n) and w['events'][-1]['status']=='RESERVED';need(pending or n<m,'NO_INTERRUPTED_CASE')
        if pending:v=W.abandon(dest,destkey,head)                          # no patience: it might be the client that works on this case
        else:                                                              # not W.reserve: a restored copy may already hold the folder of the case
            with D.A9.lock(dest/'workspace.json'):
                w,at=W.read(dest,destkey,head);w['events'].append(dict(id=w['plan']['cases'][n]['id'],status='RESERVED',charge=S.budget(w['plan']['epochs'],w['plan']['work']),report_sha256=None,register_pin=None));at=W.write(dest,destkey,w,at)['head']
                w['events'][-1]['status']='ABANDONED';v=W.write(dest,destkey,w,at)
        return dict(project=view(s,h),workspace=v)

def follows(w,at,head,destkey):
    """Is the workspace state w, whose head is at, the state with this head or at most one case further? Every state names the
    head before it. Between a closed case and the state before the case lies the reservation, which can be computed."""
    r=copy.deepcopy(w);r.update(seq=w['seq']-1,previous=head)
    for e in r['events'][-1:]:e.update(status='RESERVED',report_sha256=None,register_pin=None)
    return head in (at,w['previous']) or W.mac(destkey,r)==w['previous']

def account(w,dest,started):
    """Three things that are easily taken for one another, for each case of the plan: is its start booked in the ledger, was work
    seen here, and what does the workspace record. A booked case may never have been worked on. No folder proves nothing: the
    workspace may be a copy from before the work. The report of a complete case is checked again against its record; if it is lost or
    changed, evidence is False and nothing is refused, because this is asked for when something went wrong."""
    rows=[]
    for i,c in enumerate(w['plan']['cases']):
        outcome=w['events'][i]['status'] if i<len(w['events']) else 'NOT_RECORDED' if i<started else 'NOT_STARTED'
        evidence=None
        if outcome=='COMPLETE':
            e=w['events'][i]
            try:W.verify_case(dest,w,i,e['report_sha256'],e['register_pin']);evidence=True
            except Exception:evidence=False
        rows.append(dict(id=c['id'],booked=i<started,work_seen=outcome=='COMPLETE' or os.path.lexists(dest/c['id']),outcome=outcome,evidence=evidence))
    return dict(cases=rows,booked=started,work_seen=sum(r['work_seen'] for r in rows),complete=sum(r['outcome']=='COMPLETE' for r in rows),verified=sum(r['evidence'] is True for r in rows))

def latest_head(root,k,anchor,digest,destkey,head):
    """The head of the workspace now, for a caller whose last call was interrupted and returned none. head is the last one the
    caller has, not one read from the workspace: a copy from before that head does not follow from it and is refused."""
    root=W.path(root);D.S.B.pin(head)
    with lock(root):
        s,h=current(root,k,anchor);f=Path(active(s,digest)['destination'])/'workspace.json'
        with D.A9.lock(f):                                                 # held as long as somebody works on a case
            o=load(D.S.B.regular_read(f,W.CAP),W.CAP);keys(o,'state head');_,w,_,m=usable(s,digest,destkey,o['head']);need(follows(w,o['head'],head,destkey),'WORKSPACE_PIN');return dict(project=view(s,h),workspace=W.view(w,o['head']),account=account(w,f.parent,m))
