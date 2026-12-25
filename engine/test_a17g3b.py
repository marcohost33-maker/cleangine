"""Tests of the project ledger. The fault tests run the real code and stop, copy or interleave it at every step.

Only the work of a case is replaced there (S.run and verify_case): it counts its starts. test_end_to_end replaces nothing.
"""
import collections,contextlib,copy,io,itertools,json,os,shutil,subprocess,tempfile,unittest
from pathlib import Path
from unittest import mock
import a17g3b_project as P
import a17g3b_cli as Cli
from a17g3b_anchor import GitAnchor,LocalAnchor,Unknown
from cg_contract import Invalid,canonical
from test_a17g import budget,source
from test_a17c import c
from test_a17g import cand
import test_a17g3b_anchor as Net
G,W=P.G,P.W
K,SK,DK=b'p'*32,b'g'*32,b'n'*32
UNIT=G.S.budget(1,9)
VERIFY=W.verify_case
REPORT=dict(report_sha256='a'*64,records=[dict(register_pin='b'*64)])
REFUSALS={'PROJECT_STALE','ANCHOR_WENT_BACK','NOTHING_ANCHORED','ANCHOR_IN_USE'}
def done(folder):folder.mkdir();(folder/'report.json').write_bytes(canonical(REPORT))
def times(n):return {f:v*n for f,v in UNIT.items()}
class Crash(BaseException):pass

def setUpModule():
    global BASE,SOURCE,HEAD,ONE,TWO,OTHER
    t=tempfile.TemporaryDirectory();unittest.addModuleCleanup(t.cleanup);BASE=Path(t.name).resolve();SOURCE=BASE/'source';HEAD=source(SOURCE,SK)['head'];profiles=[dict(epochs=1,work=9)]
    ONE=G.decide(SOURCE,SK,HEAD,budget(1),profiles);OTHER=G.decide(SOURCE,SK,HEAD,budget(2),profiles);TWO=G.decide(SOURCE,SK,HEAD,budget(2),profiles,[cand(c('3/8')),cand(c('5/8'))])
    assert [len(x['selected']['plan']['cases']) for x in (ONE,OTHER,TWO)]==[1,1,2] and ONE['digest']!=OTHER['digest']

class World:
    """One project in its own directory, with work that only counts."""
    def __init__(self,limits=None,anchor=None):
        self.dir=Path(tempfile.mkdtemp(dir=BASE));self.root=self.dir/'project';self.anchor=anchor or LocalAnchor(self.dir/'anchor.json');self.limits=limits or times(4);self.starts=[];self.bad=[]
    def base(self):return self.root,K,self.anchor
    def create(self):return P.create(*self.base(),self.limits)
    def dest(self,x):return self.dir/('w-'+x['digest'][:8])
    def activate(self,x,dest=None):return P.activate(*self.base(),SOURCE,SK,HEAD,x,x['digest'],dest or self.dest(x),DK)
    def head(self,x):return json.loads((self.dest(x)/'workspace.json').read_bytes())['head']
    def run(self,x):return P.run_case(*self.base(),x['digest'],DK,self.head(x))
    def forfeit_case(self,x):return P.forfeit_case(*self.base(),x['digest'],DK,self.head(x))
    def latest_head(self,x,head,key=DK):return P.latest_head(*self.base(),x['digest'],key,head)
    def status(self):return P.status(*self.base())
    def anchored(self):return json.loads((self.root/'states'/f'{self.anchor.read()}.json').read_bytes())['state']
    def work(self,plan,folder,stop):
        """Stands for S.run. Notes every start and whether the anchored ledger permits it."""
        s=self.anchored() if self.watch else None;self.starts.append(str(folder))
        if self.watch:
            e=[e for e in P.activations(s) if e['destination']==str(folder.parent)];i=int(folder.name[-2:])-1
            if len(e)!=1 or e[0]['status']!=P.ACTIVE or i>=P.starts(s,e[0]['decision']):self.bad.append(str(folder))
        done(folder)
    watch=True
    @contextlib.contextmanager
    def counting(self):
        with mock.patch.object(W.S,'run',self.work),mock.patch.object(W,'verify_case',lambda root,*a:VERIFY(root,*a) if root==SOURCE else copy.deepcopy(REPORT)),mock.patch.object(os,'fsync',lambda fd:None):yield self
    def begin(self,xs):
        """The ordinary run of one client, without looking at anything."""
        self.create()
        for x in xs:
            self.activate(x)
            for _ in x['selected']['plan']['cases']:self.run(x)
    def finish(self,xs):
        """What a client does that finds this directory in an unknown condition. Ends, or raises a refusal."""
        if not (self.root/'project.json').exists() and self.anchor.read() is None:return 'NOT_CREATED'
        known={e['decision'] for e in self.status()['activations']}
        for x in xs:
            if x['digest'] not in known:self.activate(x)
            for _ in range(20):
                e=next(e for e in self.status()['activations'] if e['decision']==x['digest'])
                if e['status']==P.INTENT:
                    try:P.settle(*self.base(),x,DK)
                    except (Invalid,OSError):P.forfeit(*self.base(),x['digest'])
                elif e['status']==P.FORFEITED:break
                elif not (self.dest(x)/'workspace.json').exists():return 'NO_WORKSPACE'
                else:
                    w,_=W.read(self.dest(x),DK,self.head(x));n=len(w['events'])
                    if n<e['started'] or n and w['events'][-1]['status']=='RESERVED':self.forfeit_case(x)
                    elif n<e['cases']:self.run(x)
                    else:break
            else:raise AssertionError('no end')
        return 'DONE'
    def check(self,test,note):
        twice=[k for k,v in collections.Counter(self.starts).items() if v>1];test.assertEqual((twice,self.bad),([],[]),note)

class Steps:
    """Calls act(number, place) before and after each step of the real code."""
    TARGETS=((P.B,'publish_new'),(P.D.A9,'atomic'),(LocalAnchor,'advance'),(W,'init'),(P,'reserve'),(P,'perform'))
    def __init__(self,act):self.act=act;self.n=0;self.busy=False
    def tick(self,place):
        if self.busy:return
        self.n+=1;self.busy=True
        try:self.act(self.n,place)
        finally:self.busy=False
    def wrap(self,name,f):
        def g(*a,**kw):
            self.tick('before '+name);r=f(*a,**kw);self.tick('after '+name);return r
        return g
    @contextlib.contextmanager
    def on(self,world,more=()):
        with contextlib.ExitStack() as stack:
            for o,name in (*self.TARGETS,*more):stack.enter_context(mock.patch.object(o,name,self.wrap(name,getattr(o,name))))
            stack.enter_context(mock.patch.object(W.S,'run',self.wrap('run',W.S.run)));yield self

def crash_at(k):
    def act(n,place):
        if n==k:raise Crash(place)
    return Steps(act)
def count(xs):
    w=World();s=Steps(lambda n,p:None)
    with w.counting(),s.on(w):w.begin(xs)
    return s.n

def told(f,*a):
    """The name of the refusal, or None."""
    try:f(*a)
    except Invalid as e:return str(e)

class Rules(unittest.TestCase):
 def refused(self,name,f,*a):
    with self.assertRaisesRegex(Invalid,f'^{name}$'):f(*a)
 def name(self,f,*a):
    """What the call ends with, also if it is an error of the system instead of a refusal."""
    try:f(*a)
    except (Invalid,OSError) as e:return str(e) if isinstance(e,Invalid) else type(e).__name__
 def world(self,**kw):
    w=World(**kw);self.enterContext(w.counting());w.create();return w
 def test_decision_is_used_once(self):
    w=self.world();v=w.activate(ONE);self.assertEqual(v['activations'][0]['status'],'ACTIVE');self.assertEqual(v['charged'],UNIT);self.assertEqual(v['remaining'],times(3))
    self.refused('DECISION_ALREADY_USED',w.activate,ONE);self.refused('DECISION_ALREADY_USED',w.activate,ONE,w.dir/'elsewhere');self.assertFalse((w.dir/'elsewhere').exists());self.assertEqual(w.status()['head'],v['head'])
 def test_first_head_is_known_in_advance(self):
    w=self.world();v=w.activate(TWO);self.assertEqual(v['activations'][0]['workspace_head'],w.head(TWO));x=W.init(w.dir/'plain',DK,TWO['selected']['plan']);self.assertEqual(P.first_head(w.dir/'plain',DK,TWO['selected']['plan']),x['head'])
 def test_limit_is_reached_exactly(self):
    w=self.world(limits=times(3));w.activate(ONE);w.activate(TWO);self.assertEqual(w.status()['remaining'],times(0));self.refused('PROJECT_LIMIT',w.activate,OTHER)
 def test_limit_of_each_field_is_exceeded_by_one(self):
    for f in P.FIELDS:
        b=times(3);b[f]-=1;w=self.world(limits=b);w.activate(ONE);h=w.status()['head'];self.refused('PROJECT_LIMIT',w.activate,TWO);self.assertEqual(w.status()['head'],h);self.assertFalse(w.dest(TWO).exists())
 def test_decision_must_replay(self):
    w=self.world();x=copy.deepcopy(ONE);x['selected']['plan']['total']['probes']=0;self.refused('DECISION_PIN',w.activate,x);x['digest']=None
    y=copy.deepcopy(ONE);y['rows'][0]['label']='other';y['digest']=P.sha(b'CG-A17G-DECISION-V1\0'+canonical({a:b for a,b in y.items() if a!='digest'}));self.refused('DECISION_REPLAY',w.activate,y)
    self.refused('WORKSPACE_PIN',lambda:P.activate(*w.base(),SOURCE,SK,'0'*64,ONE,ONE['digest'],w.dest(ONE),DK));self.refused('DECISION_PIN',lambda:P.activate(*w.base(),SOURCE,SK,HEAD,ONE,'0'*64,w.dest(ONE),DK));self.assertEqual(w.status()['sequence'],0)
 def test_nothing_affordable(self):
    w=self.world();x=G.decide(SOURCE,SK,HEAD,times(0),[dict(epochs=1,work=9)]);self.refused('NO_AFFORDABLE_UNSAMPLED_CASE',w.activate,x)
 def test_source_that_moved_on(self):
    d=Path(tempfile.mkdtemp(dir=BASE));s=d/'source';v=W.init(s,SK,G.S.plan([('Diagonal',G.B.template('diagonal'))],['1/4','3/4','7/8'],1,9))
    from test_a17g import run_case
    for _ in range(2):v=run_case(s,SK,v['head'])
    x=G.decide(s,SK,v['head'],budget(1),[dict(epochs=1,work=9)]);old=v['head'];run_case(s,SK,old);w=World();w.create();self.refused('WORKSPACE_PIN',lambda:P.activate(*w.base(),s,SK,old,x,x['digest'],w.dest(x),DK))
 def test_destination(self):
    w=self.world();(w.dir/'there').mkdir()
    for d in (w.root/'inside',w.dir,SOURCE/'inside',SOURCE):self.refused('EXTERNAL_DESTINATION',w.activate,ONE,d)
    self.refused('DESTINATION_EXISTS',w.activate,ONE,w.dir/'there');self.refused('DESTINATION_EXISTS',w.activate,ONE,w.dir/'no'/'parent');self.assertEqual(w.status()['sequence'],0)
    w.activate(ONE,w.dir/'gone');shutil.rmtree(w.dir/'gone');self.refused('DESTINATION_TWICE',w.activate,TWO,w.dir/'gone')
 def test_destination_without_hard_links(self):
    """The workspace could not be written there. Refused before the decision is spent."""
    w=self.world();far=w.dir/'far';far.mkdir();link=os.link
    def f(x,y,**kw):
        if Path(y).is_relative_to(far):raise PermissionError('links')
        return link(x,y,**kw)
    with mock.patch.object(os,'link',f):self.assertEqual(self.name(w.activate,ONE,far/'ws'),'DESTINATION_WITHOUT_LINKS')
    self.assertEqual((list(far.iterdir()),w.status()['sequence']),([],0));w.activate(ONE,far/'ws');self.assertEqual([x.name for x in far.iterdir()],['ws'])
 def test_an_old_head_pushed_again_revives_no_copy(self):
    """Anybody who may push can put an old head on top of the anchor. A copy from that time must not count again."""
    d=Path(tempfile.mkdtemp(dir=BASE));repo=Net.server(d);w=self.world(anchor=GitAnchor('file://'+str(repo),'anchor'));old=w.activate(TWO)['head'];copies=[(x,w.dir/('copy-'+x.name)) for x in (w.root,w.dest(TWO))]
    for x,y in copies:shutil.copytree(x,y)
    w.run(TWO);Net.plain_push(d,repo,'anchor',Net.says_head(old));self.refused('ANCHOR_REPEATS_A_HEAD',w.status)
    for x,y in copies:shutil.rmtree(x);y.rename(x)
    self.refused('ANCHOR_REPEATS_A_HEAD',w.run,TWO);self.assertEqual(len(w.starts),1)
 def test_a_lost_attempt_pushed_by_hand_starts_no_case_again(self):
    """The server refuses an attempt, its prepared state stays. Later somebody puts that head on top with an ordinary push. It occurs once
    in the branch, so only its predecessor tells that it never followed the tip."""
    for lost in ('activation','case'):
        for left in ('copy','no project.json'):
            with self.subTest(lost=lost,left=left):
                d=Path(tempfile.mkdtemp(dir=BASE));repo=Net.server(d);w=self.world(anchor=GitAnchor('file://'+str(repo),'anchor'));w.activate(TWO);states=w.root/'states';before=set(states.iterdir())
                hook=repo/'hooks'/'pre-receive';hook.parent.mkdir(exist_ok=True);hook.write_text('#!/bin/sh\nexit 1\n');hook.chmod(0o755)
                self.refused('ANCHOR_REFUSED_BY_SERVER',*((w.activate,ONE) if lost=='activation' else (w.run,TWO)));hook.unlink();head,=set(states.iterdir())-before
                copies=[(x,w.dir/('copy-'+x.name)) for x in (w.root,w.dest(TWO))]
                for x,y in copies:shutil.copytree(x,y)
                w.run(TWO);self.assertEqual(len(w.starts),1);Net.plain_push(d,repo,'anchor',Net.says_head(head.stem))
                if left=='copy':
                    shutil.copytree(states,w.dir/'copy-project'/'states',dirs_exist_ok=True)
                    for x,y in copies:shutil.rmtree(x);y.rename(x)
                else:(w.root/'project.json').unlink()
                published=(w.root/'project.json').read_bytes() if left=='copy' else None
                for call in ((w.status,),(w.run,TWO),(w.activate,ONE)):self.refused('ANCHOR_PREDECESSOR',*call)
                self.assertEqual((len(w.starts),(w.root/'project.json').read_bytes() if left=='copy' else None),(1,published));self.assertEqual((w.root/'project.json').exists(),left=='copy')
 def test_destination_inside_another_record(self):
    """A folder in a workspace can take the place of its next case, and is restored together with it."""
    w=self.world();w.activate(TWO);v=self.world();h=v.status()['head']
    for d in (w.dest(TWO)/'case-01',w.dest(TWO)/'case-01'/'x',w.root/'states'/'x'):
        d.parent.mkdir(exist_ok=True);self.refused('EXTERNAL_DESTINATION',v.activate,ONE,d);self.refused('EXTERNAL_PROJECT',P.create,d,K,LocalAnchor(v.dir/'free.json'),times(1));self.refused('EXTERNAL_ANCHOR',P.create,v.dir/'new',K,LocalAnchor(d),times(1));self.assertFalse(d.exists())
    self.assertEqual((v.status()['head'],(v.dir/'new').exists(),(v.dir/'free.json').exists()),(h,False,False));(w.dest(TWO)/'case-01').rmdir();w.run(TWO);w.run(TWO);v.activate(ONE,w.dir/'beside')
 def test_keys(self):
    w=self.world();self.refused('PROJECT_KEY',P.status,w.root,b'x'*32,w.anchor);self.refused('KEY_LENGTH',P.create,w.dir/'new',b'short',LocalAnchor(w.dir/'a2'),times(1));self.assertFalse((w.dir/'new').exists())
 def test_creation(self):
    w=self.world();self.refused('ANCHOR_IN_USE',P.create,w.dir/'second',K,w.anchor,times(1));self.refused('EXTERNAL_ANCHOR',P.create,w.dir/'p',K,LocalAnchor(w.dir/'p'/'a'),times(1));self.refused('BUDGET_FIELDS',P.create,w.dir/'p',K,LocalAnchor(w.dir/'a3'),dict(probes=1))
    self.assertRaises(FileExistsError,P.create,w.root,K,LocalAnchor(w.dir/'a4'),times(1));self.assertEqual(w.status()['anchor']['protection'],'NO_ROLLBACK_PROTECTION');self.assertIn('STILL_FORKS',w.status()['scope'])
 def test_other_project_or_anchor(self):
    w=self.world();v=self.world();self.refused('ANOTHER_ANCHOR',P.status,w.root,K,v.anchor);self.refused('ANOTHER_ANCHOR',P.status,w.root,K,LocalAnchor(w.dir/'empty'))
    h=w.status()['head'];shutil.copytree(v.root/'states',w.root/'states',dirs_exist_ok=True);shutil.copy(v.root/'project.json',w.root/'project.json');self.refused('PROJECT_PROFILE',w.status);self.assertEqual(w.anchor.read(),h)
 def test_lost_anchor_stops_the_project(self):
    w=self.world();w.anchor.path.unlink();self.refused('NOTHING_ANCHORED',w.status);self.refused('NOTHING_ANCHORED',w.activate,ONE)
 def test_anchored_state_that_must_not_be_published(self):
    w=self.world();first=w.anchor.path.read_bytes();w.activate(ONE);last=w.anchor.path.read_bytes();s,h=P.read(w.root/'project.json',w.root,K)
    w.anchor.path.write_bytes(first);self.refused('ANCHOR_WENT_BACK',w.status);w.anchor.path.write_bytes(last)
    def anchored(state,name=None):
        new=name or P.mac(K,state);(w.root/'states'/f'{new}.json').write_bytes(canonical(dict(state=state,head=P.mac(K,state))));w.anchor.path.unlink();w.anchor.advance(None,new)
    later=dict(s,entries=s['entries']+[dict(kind='case',decision=ONE['digest'],index=0)],seq=3)
    anchored(dict(later,project='0'*32));self.refused('ANOTHER_PROJECT',w.status);anchored(later,'0'*64);self.refused('PREPARED_NAME',w.status)
    anchored(dict(later,anchor=dict(s['anchor'],location='0'*64)));self.refused('ANOTHER_ANCHOR',w.status);w.anchor.path.unlink();w.anchor.advance(None,'1'*64);self.refused('PROJECT_STALE',w.status)
    self.assertEqual(P.read(w.root/'project.json',w.root,K)[1],h);anchored(later);self.assertEqual(w.status()['sequence'],3)
 def test_unknown_decision(self):
    w=self.world();self.refused('DECISION_NOT_ACTIVATED',lambda:P.settle(*w.base(),ONE,DK));self.refused('DECISION_NOT_ACTIVATED',lambda:P.forfeit(*w.base(),ONE['digest']))
    for x in (None,{},[]):self.refused('DECISION_PIN',P.content,x)
 def test_no_project(self):
    w=World();self.refused('NO_PROJECT',w.status);self.refused('NO_PROJECT',w.activate,ONE);self.assertFalse(w.root.exists())
 def test_busy(self):
    w=self.world()
    with P.lock(w.root):self.refused('CHECKPOINT_BUSY',w.status);self.refused('CHECKPOINT_BUSY',w.activate,ONE)
 def test_cases(self):
    w=self.world();self.refused('DECISION_NOT_ACTIVATED',lambda:P.run_case(*w.base(),TWO['digest'],DK,'0'*64));w.activate(TWO);first=w.head(TWO);r=w.run(TWO);self.assertEqual(r['workspace']['events'][0]['status'],'COMPLETE');self.assertEqual(r['project']['activations'][0]['started'],1)
    self.refused('WORKSPACE_PIN',lambda:P.run_case(*w.base(),TWO['digest'],DK,first));self.refused('NO_INTERRUPTED_CASE',w.forfeit_case,TWO);w.run(TWO);self.refused('ALL_CASES_STARTED',w.run,TWO);self.assertEqual(len(w.starts),2);w.check(self,'')
 def test_case_outside_the_ledger(self):
    w=self.world();w.activate(TWO);W.reserve(w.dest(TWO),DK,w.head(TWO));self.refused('CASE_OUTSIDE_LEDGER',w.run,TWO);self.refused('CASE_OUTSIDE_LEDGER',w.forfeit_case,TWO)
 def test_case_left_reserved(self):
    w=self.world();w.activate(TWO)
    with mock.patch.object(P,'perform',side_effect=Crash):self.assertRaises(Crash,w.run,TWO)
    self.refused('CASE_ALREADY_STARTED',w.run,TWO);self.assertEqual(w.status()['activations'][0]['started'],1);self.assertEqual(w.starts,[]);w.forfeit_case(TWO);w.run(TWO)
 def test_workspace_with_another_plan(self):
    w=self.world();w.activate(TWO);shutil.rmtree(w.dest(TWO));W.init(w.dest(TWO),DK,ONE['selected']['plan']);self.refused('WORKSPACE_PLAN',w.run,TWO)
 def test_bindings(self):
    s=dict(x=1);self.assertNotEqual(P.mac(K,s),W.mac(K,s));h=P.code()
    for m in (P,P.Anchor):
        with mock.patch.object(m,'__file__',Cli.__file__):self.assertNotEqual(P.code(),h)
 def test_folder_of_the_case_exists(self):
    w=self.world();w.activate(ONE);(w.dest(ONE)/'case-01').mkdir();self.refused('CASE_PATH_EXISTS',w.run,ONE);self.assertEqual(w.status()['activations'][0]['started'],0)
 def reader(self,x,w,times):
    """Stands for a function of W: the first calls find the lock of the workspace taken."""
    def f(*a,**kw):
        f.calls+=1
        if f.calls>times:return x(*a,**kw)
        with P.D.A9.lock(w.dest(TWO)/'workspace.json'):return x(*a,**kw)
    f.calls=0;return f
 def test_a_reader_costs_no_case(self):
    """inspect and decide hold the lock of the workspace for a while. Before the start is recorded: refused, nothing spent.
    After that: the client waits."""
    w=self.world();w.activate(TWO);h=w.status()['head'];stop=P.threading.Event();stop.set()
    with P.D.A9.lock(w.dest(TWO)/'workspace.json'):self.refused('CHECKPOINT_BUSY',lambda:P.run_case(*w.base(),TWO['digest'],DK,w.head(TWO),stop))
    self.refused('STOPPED_BEFORE_START',lambda:P.run_case(*w.base(),TWO['digest'],DK,w.head(TWO),stop))
    self.assertEqual((w.status()['head'],w.starts),(h,[]))
    for i,(m,name) in enumerate(((P,'reserve'),(P,'perform'))):
        f=self.reader(getattr(m,name),w,2)
        with mock.patch.object(m,name,f):self.assertIsNone(told(w.run,TWO))
        self.assertEqual((f.calls,len(w.starts),w.status()['activations'][0]['started']),(3,i+1,i+1))
    w.check(self,'')
 def test_a_case_is_not_closed_while_the_workspace_is_in_use(self):
    """forfeit_case is refused and changes nothing. It must not wait: perhaps for the end of the very case that it is to close."""
    for m,name in ((P,'reserve'),(P,'perform')):
        w=self.world();w.activate(TWO)
        with mock.patch.object(m,name,side_effect=Crash):self.assertRaises(Crash,w.run,TWO)
        h=w.head(TWO)
        with P.D.A9.lock(w.dest(TWO)/'workspace.json'):self.assertEqual((told(w.forfeit_case,TWO),w.head(TWO)),('CHECKPOINT_BUSY',h))
        self.assertIsNone(told(w.forfeit_case,TWO));self.assertEqual([e['status'] for e in W.read(w.dest(TWO),DK,w.head(TWO))[0]['events']],['ABANDONED']);self.assertIsNone(told(w.latest_head,TWO,h));w.run(TWO);self.assertEqual(len(w.starts),1)
 def test_what_ends_the_wait(self):
    w=self.world();w.activate(TWO);stop=P.threading.Event();f=self.reader(P.perform,w,99);h=w.head(TWO)
    def g(*a):
        if f.calls==2:stop.set()
        return f(*a)
    with mock.patch.object(P,'perform',g):self.refused('STOPPED_AFTER_START',lambda:P.run_case(*w.base(),TWO['digest'],DK,h,stop))
    self.assertEqual((f.calls,w.starts,w.status()['activations'][0]['started']),(3,[],1));w.forfeit_case(TWO)
    with mock.patch.object(P,'reserve',side_effect=[Invalid('OTHER'),AssertionError('tried again')]):self.refused('OTHER',w.run,TWO)
 def meanwhile(self,change):
    """Client A works on the first case. Before it ends, change(w,copy) happens; copy is the workspace from before the case."""
    w=self.world();w.activate(TWO);w.watch=False;d=w.dest(TWO);copy_=w.dir/'copy';shutil.copytree(d,copy_);first=[1]
    def work(plan,folder,stop):
        w.work(plan,folder,stop)
        if first:first.pop();change(w,copy_)
    with mock.patch.object(W.S,'run',work):return w,told(w.run,TWO)
 def test_a_late_result_replaces_nothing(self):
    """An older workspace came back while A worked, and B went on in it. What B did has to stay."""
    seen=[]
    def folder(w,old):w.dest(TWO).rename(w.dir/'gone');old.rename(w.dest(TWO))
    def goes_on(w,old):folder(w,old);w.forfeit_case(TWO);w.run(TWO);seen.append(w.head(TWO))
    w,r=self.meanwhile(goes_on);self.assertEqual((r,w.head(TWO)),('WORKSPACE_REPLACED',seen[0]));self.assertEqual([e['status'] for e in W.read(w.dest(TWO),DK,seen[0])[0]['events']],['ABANDONED','COMPLETE']);self.assertEqual(len(w.starts),2)
    # nobody went on yet; only the file came back; the same state in another folder; another lock file; everything is gone
    def file(w,old):shutil.copy(old/'workspace.json',w.dest(TWO)/'workspace.json')
    def twin(w,old):shutil.copytree(w.dest(TWO),w.dir/'twin');w.dest(TWO).rename(w.dir/'gone');(w.dir/'twin').rename(w.dest(TWO))
    def lock(w,old):f=w.dir/'new';f.touch();f.rename(w.dest(TWO)/'workspace.json.lock')
    for f in (folder,file,twin,lock,lambda w,old:w.dest(TWO).rename(w.dir/'gone')):
        w,r=self.meanwhile(f);self.assertEqual(r,'WORKSPACE_REPLACED')
    w,r=self.meanwhile(twin);self.assertEqual(W.read(w.dest(TWO),DK,w.head(TWO))[0]['events'][0]['status'],'RESERVED')
    def back(w,old):w.dest(TWO).rename(w.dir/'gone');(w.dir/'gone').rename(w.dest(TWO))
    w,r=self.meanwhile(back);self.assertIsNone(r);w.run(TWO)
 def test_an_exchange_in_the_last_moment(self):
    """Between the last look at the path and the write another folder comes to stand there. The result goes to the folder that
    was worked in, the other one stays as it is, and no COMPLETE is reported for a path that does not hold it."""
    def older(w,d):shutil.copytree(w.copy,w.dir/'other')
    def linked(w,d):(w.dir/'other').mkdir();[os.link(d/n,w.dir/'other'/n) for n in ('workspace.json','workspace.json.lock')]
    for other in (older,linked,None):
        w=self.world();w.activate(TWO);w.watch=False;d=w.dest(TWO);w.copy=w.dir/'copy';shutil.copytree(d,w.copy);seen=[];real=P.D.A9.atomic
        def atomic(path,data):
            if b'"COMPLETE"' in data:
                if other:other(w,d)
                d.rename(w.dir/'gone')
                if other:(w.dir/'other').rename(d);seen.append({x.name:x.read_bytes() for x in d.iterdir()})
            return real(path,data)
        with mock.patch.object(P.D.A9,'atomic',atomic):self.assertEqual(told(w.run,TWO),'WORKSPACE_REPLACED')
        self.assertEqual([x['status'] for x in json.loads((w.dir/'gone'/'workspace.json').read_bytes())['state']['events']],['COMPLETE'])
        if other:self.assertEqual([{x.name:x.read_bytes() for x in d.iterdir()}],seen)
        else:self.assertFalse(d.exists())
 def test_the_folder_is_held_before_anything_is_booked(self):
    """Where the way through /proc does not exist, a case is refused while it costs nothing."""
    w=self.world();w.activate(TWO);d=w.dest(TWO);before=len(os.listdir('/proc/self/fd'));real=os.open
    def closed(path,*a,**kw):
        if str(path).startswith('/proc/'):raise FileNotFoundError(path)
        return real(path,*a,**kw)
    with mock.patch.object(os,'open',closed):self.assertRaises((Invalid,OSError),w.run,TWO)
    self.assertEqual((w.status()['activations'][0]['started'],w.starts,len(os.listdir('/proc/self/fd'))),(0,[],before));w.run(TWO)
 def test_perform_writes_what_the_delivered_one_writes(self):
    d=Path(tempfile.mkdtemp(dir=BASE))/'ws';heads=[]
    for f in (W.perform,P.perform):
        for work in (mock.Mock(side_effect=lambda plan,folder,stop:done(folder)),mock.Mock(side_effect=RuntimeError)):
            w=World();stop=P.threading.Event();v=W.reserve(d,DK,W.init(d,DK,ONE['selected']['plan'])['head'])
            with w.counting(),mock.patch.object(W.S,'run',work):heads.append(f(d,DK,v['head'],stop))
            work.assert_called_once_with(ONE['selected']['plan'],d/'case-01',stop);self.refused('NOT_RESERVED',f,d,DK,heads[-1]['head'],None);shutil.rmtree(d)
        v=W.reserve(d,DK,W.init(d,DK,ONE['selected']['plan'])['head']);(d/'case-01').mkdir();self.refused('UNCERTAIN_CASE_NO_RETRY',f,d,DK,v['head'],None);shutil.rmtree(d)
    self.assertEqual(heads[:2],heads[2:]);self.assertEqual([x['events'][0]['status'] for x in heads[:2]],['COMPLETE','FAILED'])
 def test_reserve_writes_what_the_delivered_one_writes(self):
    d=Path(tempfile.mkdtemp(dir=BASE))/'ws';seen=[]
    for f in (W.reserve,P.reserve):
        h=W.init(d,DK,TWO['selected']['plan'])['head'];(d/'case-01').mkdir();self.refused('CASE_PATH_EXISTS',f,d,DK,h);(d/'case-01').rmdir();v=f(d,DK,h);seen.append((v,(d/'workspace.json').read_bytes()))
        self.refused('PENDING',f,d,DK,v['head']);self.refused('WORKSPACE_PIN',f,d,DK,h);h=f(d,DK,W.abandon(d,DK,v['head'])['head'])['head'];h=W.abandon(d,DK,h)['head'];self.refused('ALL_CASES_RESERVED',f,d,DK,h);shutil.rmtree(d)
    self.assertEqual(*seen)
 def test_a_changed_state_under_its_old_head(self):
    d=Path(tempfile.mkdtemp(dir=BASE))/'ws';h=W.init(d,DK,TWO['selected']['plan'])['head'];o=json.loads((d/'workspace.json').read_bytes());o['state']['events']=[1];(d/'workspace.json').write_bytes(canonical(o))
    for f in (P.reserve,lambda *a:P.perform(*a,None)):self.refused('WORKSPACE_PIN',f,d,DK,h)
 def test_booked_is_not_worked_is_not_complete(self):
    def rows(w,h):a=w.latest_head(TWO,h)['account'];return [tuple(r.values())[:4] for r in a['cases']],(a['booked'],a['work_seen'],a['complete'])
    w=self.world();h=w.activate(TWO)['activations'][0]['workspace_head'];none=('case-02',False,False,'NOT_STARTED');self.assertEqual(rows(w,h),([('case-01',False,False,'NOT_STARTED'),none],(0,0,0)))
    for m,name,outcome in ((P,'reserve','NOT_RECORDED'),(P,'perform','RESERVED')):
        w=self.world();h=w.activate(TWO)['activations'][0]['workspace_head']
        with mock.patch.object(m,name,side_effect=Crash):self.assertRaises(Crash,w.run,TWO)
        self.assertEqual(rows(w,h),([('case-01',True,False,outcome),none],(1,0,0)))
    w=self.world();h=w.activate(TWO)['activations'][0]['workspace_head']
    with mock.patch.object(W,'verify_case',side_effect=Crash):self.assertRaises(Crash,w.run,TWO)
    self.assertEqual(rows(w,h),([('case-01',True,True,'RESERVED'),none],(1,1,0)));w.forfeit_case(TWO);h=w.head(TWO);self.assertEqual(rows(w,h)[0][0],('case-01',True,True,'ABANDONED'));w.run(TWO);self.assertEqual(rows(w,h),([('case-01',True,True,'ABANDONED'),('case-02',True,True,'COMPLETE')],(2,2,1)))
    shutil.rmtree(w.dest(TWO)/'case-02');self.assertEqual(rows(w,h)[0][1],('case-02',True,True,'COMPLETE'))
 def test_a_lost_case_is_asked_for_again_by_a_new_decision(self):
    """At most once is not exactly once. The way to the missing result is another decision, booked and charged again."""
    w=self.world();w.activate(ONE)
    with mock.patch.object(P,'perform',side_effect=Crash):self.assertRaises(Crash,w.run,ONE)
    w.forfeit_case(ONE);self.refused('ALL_CASES_STARTED',w.run,ONE);self.assertEqual(ONE['selected']['plan'],OTHER['selected']['plan']);w.activate(OTHER);self.assertEqual(w.run(OTHER)['workspace']['events'][0]['status'],'COMPLETE');self.assertEqual((w.status()['charged'],len(w.starts)),(times(2),1))
 def test_latest_head(self):
    """After an interruption the caller has the head from before the case. It leads to the present one, an earlier copy does not."""
    w=self.world();self.refused('DECISION_NOT_ACTIVATED',w.latest_head,TWO,'0'*64);v=w.activate(TWO);first=v['activations'][0]['workspace_head'];d=w.dest(TWO);old=w.dir/'old';shutil.copytree(d,old)
    def now(head):
        try:return w.latest_head(TWO,head)['workspace']['head']
        except Invalid as e:return str(e)
    self.assertEqual([now(x) for x in (first,None,'x',first+'\n','0'*64)],[first]+['EXTERNAL_PIN_REQUIRED']*3+['WORKSPACE_PIN'])
    with mock.patch.object(P,'perform',side_effect=Crash):self.assertRaises(Crash,w.run,TWO)
    reserved=now(first);self.assertEqual((reserved,now(reserved)),(w.head(TWO),)*2);self.refused('WORKSPACE_PIN',lambda:P.forfeit_case(*w.base(),TWO['digest'],DK,first))
    v=P.forfeit_case(*w.base(),TWO['digest'],DK,reserved);second=v['workspace']['head'];self.assertEqual([now(x) for x in (first,reserved,second)],[second]*3)
    w.run(TWO);r=w.latest_head(TWO,second);last=w.head(TWO);self.assertEqual((r['workspace']['head'],[e['status'] for e in r['workspace']['events']],r['project']),(last,['ABANDONED','COMPLETE'],w.status()))
    self.assertEqual([now(x) for x in (first,reserved)],['WORKSPACE_PIN']*2);self.refused('WORKSPACE_PIN',w.latest_head,TWO,last,SK)
    with P.D.A9.lock(d/'workspace.json'):self.assertEqual(now(last),'CHECKPOINT_BUSY')
    d.rename(w.dir/'newer');old.rename(d);self.assertEqual([now(x) for x in (reserved,second,last,first)],['WORKSPACE_PIN']*3+[first]);self.assertEqual(len(w.starts),1);self.refused('CASE_ALREADY_STARTED',w.run,TWO)
 def test_latest_head_two_cases_further(self):
    """Both cases open and closed in every way, without a client that noted the heads in between."""
    for a,b in itertools.product(('COMPLETE','FAILED'),repeat=2):
        w=self.world();h=w.activate(TWO)['activations'][0]['workspace_head']
        for x in (a,b):
            with mock.patch.object(W.S,'run',w.work if x=='COMPLETE' else mock.Mock(side_effect=RuntimeError)):r=w.run(TWO)
            self.assertEqual(r['workspace']['events'][-1]['status'],x);last=h;h=r['workspace']['head'];self.assertIsNone(told(w.latest_head,TWO,last));self.assertEqual(w.latest_head(TWO,last)['workspace']['head'],h)
        self.refused('WORKSPACE_PIN',w.latest_head,TWO,w.status()['activations'][0]['workspace_head'])
 def test_latest_head_outside_the_ledger(self):
    w=self.world();h=w.activate(TWO)['activations'][0]['workspace_head'];W.reserve(w.dest(TWO),DK,h);self.refused('CASE_OUTSIDE_LEDGER',w.latest_head,TWO,h)
 def test_failed_work_is_not_repeated(self):
    w=self.world();w.activate(ONE)
    with mock.patch.object(W.S,'run',side_effect=RuntimeError):self.assertEqual(w.run(ONE)['workspace']['events'][0]['status'],'FAILED')
    self.refused('ALL_CASES_STARTED',w.run,ONE)
 def test_restored_workspace(self):
    w=self.world();w.activate(TWO);shutil.copytree(w.dest(TWO),w.dir/'old');w.run(TWO);shutil.rmtree(w.dest(TWO));(w.dir/'old').rename(w.dest(TWO));self.refused('CASE_ALREADY_STARTED',w.run,TWO);v=w.forfeit_case(TWO);self.assertEqual([e['status'] for e in v['workspace']['events']],['ABANDONED']);w.run(TWO);w.check(self,'');self.assertEqual(len(w.starts),2)
 def test_foreign_workspace_at_the_destination(self):
    for kind in ('empty','used','other plan'):
        w=self.world()
        with mock.patch.object(W,'init',side_effect=Crash):self.assertRaises(Crash,w.activate,TWO)
        d=w.dest(TWO)
        if kind=='empty':d.mkdir()
        elif kind=='used':W.reserve(d,DK,W.init(d,DK,TWO['selected']['plan'])['head'])
        else:W.init(d,DK,ONE['selected']['plan'])
        with self.assertRaises((Invalid,OSError)):P.settle(*w.base(),TWO,DK)
        self.refused('ACTIVATION_NOT_ACTIVE',lambda:P.run_case(*w.base(),TWO['digest'],DK,'0'*64));v=P.forfeit(*w.base(),TWO['digest']);self.assertEqual(v['charged'],times(2));self.refused('DECISION_ALREADY_USED',w.activate,TWO,w.dir/'x');self.refused('ACTIVATION_FINAL',lambda:P.settle(*w.base(),TWO,DK));self.refused('ACTIVATION_FINAL',lambda:P.forfeit(*w.base(),TWO['digest']))
 def test_folder_without_a_workspace(self):
    """The client stopped between the folder and the file in it. The folder is removed by hand; then the activation can be finished."""
    w=self.world();publish=W.B.publish_new
    def f(path,raw):
        if Path(path).name=='workspace.json':raise Crash
        return publish(path,raw)
    with mock.patch.object(W.B,'publish_new',f):self.assertRaises(Crash,w.activate,ONE)
    self.assertEqual(list(w.dest(ONE).iterdir()),[]);self.assertEqual(self.name(P.settle,*w.base(),ONE,DK),'DESTINATION_INCOMPLETE');w.dest(ONE).rmdir();self.assertEqual(P.settle(*w.base(),ONE,DK)['activations'][0]['status'],'ACTIVE')
 def test_settle_needs_the_same_key(self):
    w=self.world()
    with mock.patch.object(W,'init',side_effect=Crash):self.assertRaises(Crash,w.activate,ONE)
    self.refused('DESTINATION_KEY',lambda:P.settle(*w.base(),ONE,b'z'*32));x=copy.deepcopy(ONE);x['selected']['plan']['cases'][0]['label']='y';self.refused('DECISION_PIN',lambda:P.settle(*w.base(),x,DK));self.assertFalse(w.dest(ONE).exists());self.assertEqual(P.settle(*w.base(),ONE,DK)['activations'][0]['status'],'ACTIVE')
 def test_room_for_what_must_still_be_written(self):
    """Once an activation is accepted, its cases and its end fit. Tightest cap that accepts it. The second time the
    sequence number gets its second digit between the two steps of the activation."""
    third=G.decide(SOURCE,SK,HEAD,budget(3),[dict(epochs=1,work=9)])
    def nine(w):
        for x in (ONE,OTHER):w.activate(x);w.run(x)
        with mock.patch.object(W,'init',side_effect=Crash):self.assertRaises(Crash,w.activate,third)
        self.assertEqual(P.forfeit(*w.base(),third['digest'])['sequence'],8)
    for before in (lambda w:None,nine):
        with self.subTest(before.__name__):self.tightest(before)
 def tightest(self,before):
    def accepted(cap):
        w=self.world(limits=times(5));before(w);h=w.anchor.read()
        with mock.patch.object(P,'CAP',cap):
            try:w.activate(TWO)
            except Invalid as e:self.assertEqual((str(e).replace('INPUT_SIZE','PROJECT_FULL'),w.anchor.read(),w.dest(TWO).exists()),('PROJECT_FULL',h,False));return None
        return w
    low,high=1000,8000;self.assertIsNone(accepted(low))
    while high-low>1:low,high=(low,mid) if accepted(mid:=(low+high)//2) else (mid,high)
    w=accepted(high)
    with mock.patch.object(P,'CAP',high):w.run(TWO);w.run(TWO)
    w=self.world(limits=times(5));before(w)
    with mock.patch.object(W,'init',side_effect=Crash),mock.patch.object(P,'CAP',high):self.assertRaises(Crash,w.activate,TWO);P.forfeit(*w.base(),TWO['digest'])
 def test_state_rules(self):
    w=self.world();w.activate(TWO);w.run(TWO);s,_=P.read(w.root/'project.json',w.root,K);P.validate(s,w.root)
    def bad(f):
        x=copy.deepcopy(s);f(x);self.assertRaises(Invalid,P.validate,x,w.root)
    a,b=s['entries'];bad(lambda x:x['entries'].append(copy.deepcopy(a)));bad(lambda x:x['entries'].reverse());bad(lambda x:x['entries'].append(copy.deepcopy(b)));bad(lambda x:x['entries'][1].update(index=1));bad(lambda x:x['entries'][1].update(index=False));bad(lambda x:x['entries'][0].update(status='INTENT'));bad(lambda x:x['entries'][0].update(status='FORFEITED'));bad(lambda x:x['entries'][0].update(cases=13));bad(lambda x:x['limits'].update(probes=0));bad(lambda x:x.update(seq=2));bad(lambda x:x.update(previous=None));bad(lambda x:x.update(code='0'*64));bad(lambda x:x.update(release='GO'));bad(lambda x:x.update(attempt='x'));bad(lambda x:x['entries'].append(None));bad(lambda x:x['entries'].extend([dict(b,index=1),dict(b,index=2)]) or x.update(seq=5))
    bad(lambda x:x.update(entries={},seq=0,previous=None));bad(lambda x:x.update(entries=[],seq=0));bad(lambda x:x['entries'].append(dict(a,destination='/x')) or x.update(seq=5));bad(lambda x:x.update(entries=[dict(a,status='X')],seq=2));bad(lambda x:x['entries'][1].update(kind='other'))
    P.validate(dict(s,entries=[],seq=0,previous=None),w.root);P.validate(dict(s,entries=[a],seq=2),w.root);twin=dict(a,decision='0'*64);bad(lambda x:x['entries'].append(twin) or x.update(seq=5));P.validate(dict(s,entries=s['entries']+[dict(twin,destination='/x')],seq=5),w.root)
 def test_every_head_is_new(self):
    """The same step from the same state twice: without the attempt key both would have the same head."""
    w=self.world();s,h=P.read(w.root/'project.json',w.root,K);heads=set()
    for _ in range(2):
        with mock.patch.object(LocalAnchor,'advance',return_value=False):self.refused('PROJECT_MOVED_ON',w.activate,ONE)
        with mock.patch.object(LocalAnchor,'advance',side_effect=Crash):self.assertRaises(Crash,w.activate,ONE)
    self.assertEqual(len(list((w.root/'states').iterdir())),3)

class Answers(unittest.TestCase):
 """The anchor does not answer. mode: did it move, and can it be read afterwards?"""
 def patched(self,w,moves,readable,late=False):
    advance,read=LocalAnchor.advance,LocalAnchor.read;self.pending=None
    def adv(a,old,new):
        if moves:advance(a,old,new)
        if late:self.pending=lambda:advance(a,old,new)
        if not readable:w.dark=True
        raise Unknown('ANCHOR_NO_ANSWER')
    def rd(a):
        if getattr(w,'dark',False):raise Unknown('ANCHOR_UNREACHABLE')
        return read(a)
    return mock.patch.multiple(LocalAnchor,advance=adv,read=rd)
 def test_start_of_a_case(self):
    for moves,readable,late,begun,started in ((1,1,0,1,1),(1,0,0,0,1),(0,1,0,0,0),(0,0,0,0,0),(0,1,1,0,1),(0,0,1,0,1)):
        with self.subTest(moves=moves,readable=readable,late=late):
            w=World()
            with w.counting():
                w.create();w.activate(ONE);w.watch=False
                with self.patched(w,moves,readable,late):
                    if begun:w.run(ONE)
                    else:self.assertRaises(Unknown if not readable else Invalid,w.run,ONE)
                if self.pending:self.pending()
                w.dark=False;self.assertEqual(len(w.starts),begun);self.assertEqual(w.status()['activations'][0]['started'],started);w.watch=True;w.finish([ONE]);self.assertEqual(len(w.starts),begun if started else 1);w.check(self,'')
 def test_activation(self):
    for moves,readable,late in ((1,0,0),(0,1,0),(0,0,0),(0,1,1)):
        w=World()
        with w.counting():
            w.create()
            with self.patched(w,moves,readable,late):self.assertRaises(Invalid,w.activate,ONE)
            self.assertFalse(w.dest(ONE).exists())
            if self.pending:self.pending()
            w.dark=False;w.finish([ONE]);v=w.status();self.assertEqual((v['charged'],len(w.starts)),(UNIT,1));w.check(self,'')
 def test_late_answer_after_another_change(self):
    """The lost push arrives when somebody else has moved on: the anchor must refuse it."""
    w=World()
    with w.counting():
        w.create()
        with self.patched(w,0,1,1):self.assertRaises(Invalid,w.activate,ONE)
        w.activate(TWO);self.assertIs(self.pending(),False);self.assertEqual([e['decision'] for e in w.status()['activations']],[TWO['digest']])

class Network(unittest.TestCase):
 """The git anchor over a connection that breaks, with the project above it. Net.Backend carries out the push, its answer
 is lost, and git sends it again by itself."""
 def setUp(self):
    self.w=w=World();self.repo=Net.server(w.dir);self.web=self.enterContext(Net.web(w.dir));w.anchor=GitAnchor(Net.address(self.web,self.repo),'anchor');self.enterContext(w.counting())
 def lost(self,f,*a,act=None,steps=1):
    """f changes the ledger in so many steps. Each of them loses its first answer, and the repeated push is answered."""
    self.web.plan=[('after',act),('',None)]*steps
    try:r=f(*a)
    except Invalid as e:self.fail(e)
    self.assertEqual(self.web.plan,[]);self.assertTrue((self.w.root/'states'/f'{self.w.anchor.read()}.json').exists());return r
 def test_every_change_survives_a_lost_answer(self):
    w=self.w;h=self.lost(w.create)['head'];self.assertEqual(w.status()['head'],h);self.assertEqual(self.lost(w.activate,TWO,steps=2)['activations'][0]['status'],'ACTIVE')
    for i in (1,2):r=self.lost(w.run,TWO);self.assertEqual((r['project']['head'],len(w.starts)),(w.status()['head'],i))
    self.refused('ALL_CASES_STARTED',w.run,TWO);w.check(self,'')
 refused=Rules.refused
 def test_and_somebody_else_has_moved_on(self):
    """The own start stands in the history below the change of another client. It is begun, once."""
    w=self.w;w.create();w.activate(TWO)
    with mock.patch.object(P,'lock',lambda root:contextlib.nullcontext()):r=self.lost(w.run,TWO,act=lambda:w.activate(ONE))
    self.assertEqual((len(w.starts),r['workspace']['events'][0]['status']),(1,'COMPLETE'));self.assertEqual([e['started'] for e in w.status()['activations']],[1,0]);w.finish([TWO,ONE]);self.assertEqual(len(w.starts),3);w.check(self,'')
 def test_a_loser_is_told_so(self):
    w=self.w;w.create();w.activate(TWO);n=len(list((w.root/'states').iterdir()))
    with mock.patch.object(P,'lock',lambda root:contextlib.nullcontext()):self.web.plan=[('',lambda:w.activate(ONE))];self.refused('PROJECT_MOVED_ON',w.run,TWO)
    self.assertEqual((w.starts,w.status()['activations'][0]['started'],len(list((w.root/'states').iterdir()))),([],0,n+2))

class Faults(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    """The replay reads the source only. It is computed once here; Rules and Whole compute it every time."""
    known={canonical([x['budget'],x['candidates']]):x for x in (ONE,OTHER,TWO)};cls.enterClassContext(mock.patch.object(G,'decide',lambda root,key,head,budget,profiles,candidates:copy.deepcopy(known[canonical([budget,candidates])])))
 XS=property(lambda self:[TWO,ONE])
 def test_crash_at_every_step(self):
    total=count(self.XS);self.assertGreater(total,60);places=set()
    for k in range(1,total+1):
        w=World()
        with w.counting():
            try:
                with crash_at(k).on(w):w.begin(self.XS)
                self.fail('no crash')
            except Crash as e:places.add(str(e));note=f'{k} {e}'
            r=w.finish(self.XS);w.check(self,note)
            if r=='DONE':self.assertEqual(w.status()['charged'],times(3),note);self.assertTrue(all(e['status']!='INTENT' and (e['status']=='FORFEITED' or e['started']==e['cases']) for e in w.status()['activations']),note)
            else:self.assertEqual(w.starts,[],note)
        shutil.rmtree(w.dir)
    self.assertEqual(len(places),2*(len(Steps.TARGETS)+1),places)
 def test_process_ends_at_every_step(self):
    """As above, but the process ends at once: nothing is cleaned up, no lock is given back by the code, no finally runs."""
    total=count(self.XS)
    for k in range(1,total+1):
        w=World()
        with w.counting():
            pid=os.fork()
            if pid==0:
                try:
                    def act(n,place):
                        if n==k:(w.dir/'starts').write_text(json.dumps([w.starts,w.bad]));os._exit(73)
                    with Steps(act).on(w):w.begin(self.XS)
                finally:os._exit(1)
            self.assertEqual(os.waitstatus_to_exitcode(os.waitpid(pid,0)[1]),73,k);w.starts,w.bad=json.loads((w.dir/'starts').read_text());r=w.finish(self.XS);w.check(self,k)
            if r!='DONE':self.assertEqual(w.starts,[],k)
        shutil.rmtree(w.dir)
 def test_second_crash_during_recovery(self):
    total=count([ONE])
    for k in range(1,total+1):
        for j in itertools.count(1):
            w=World()
            with w.counting():
                with contextlib.suppress(Crash),crash_at(k).on(w):w.begin([ONE])
                try:
                    with crash_at(j).on(w):w.finish([ONE])
                    crashed=False
                except Crash:crashed=True
                w.finish([ONE]);w.check(self,(k,j))
            shutil.rmtree(w.dir)
            if not crashed:break
 def exchanged(self,call,ready,goes_on):
    """At every step of the call an older copy of the workspace takes the place of the first one, and at every later step, or never, the
    first one comes back. goes_on(folder) is somebody else who works in the copy meanwhile. Returns the outcomes."""
    more=((W,'verify_case'),(P.D.S.B,'regular_read'));outcomes=collections.Counter()
    def world():
        w=World();w.watch=False;w.create();w.activate(TWO);ready(w);shutil.copytree(w.dest(TWO),w.dir/'older');return w
    with World().counting():
        w=world();places={}
        with w.counting(),Steps(places.__setitem__).on(w,more):call(w)
        total=max(n for n,x in places.items() if x!='after perform')        # that is after the last look, and nobody can see it from here
    for i in range(1,total+1):
        for j in (None,*range(i+1,total+1)):
            w=World()
            with w.counting():w=world()
            d=w.dest(TWO);theirs=[];note=(i,j)
            def act(n,place):
                if n==i:
                    d.rename(w.dir/'first');(w.dir/'older').rename(d)
                    if goes_on:goes_on(d);theirs.append((d/'workspace.json').read_bytes())
                if n==j:d.rename(w.dir/'older');(w.dir/'first').rename(d)
            with w.counting(),Steps(act).on(w,more):
                try:v=call(w)['workspace'];r='RETURNED'
                except Invalid as e:v=None;r=str(e)
            outcomes[r]+=1;copy_=w.dir/'older' if (w.dir/'older').exists() else d
            if theirs:self.assertEqual((copy_/'workspace.json').read_bytes(),theirs[0],note)
            if v:
                W.read(d,DK,v['head'])                                     # raises if the path does not hold what was reported
                for e in v['events']:self.assertTrue(e['status']!='COMPLETE' or (d/e['id']/'report.json').exists(),(note,e))
            shutil.rmtree(w.dir)
    return outcomes
 def test_an_exchange_at_every_step_of_a_case(self):
    def goes_on(d):v=W.reserve(d,DK,json.loads((d/'workspace.json').read_bytes())['head']);W.abandon(d,DK,v['head'])
    for f in (None,goes_on):
        o=self.exchanged(lambda w:w.run(TWO),lambda w:None,f)
        self.assertLessEqual(set(o),{'RETURNED','WORKSPACE_REPLACED','WORKSPACE_PIN','CASE_PATH_EXISTS'});self.assertGreater(min(o['RETURNED'],o['WORKSPACE_REPLACED']),0)
 def test_an_exchange_at_every_step_of_giving_up(self):
    def begun(w):
        with mock.patch.object(P,'perform',side_effect=Crash):self.assertRaises(Crash,w.run,TWO)
    def booked(w):
        with mock.patch.object(P,'reserve',side_effect=Crash):self.assertRaises(Crash,w.run,TWO)
    def closes(d):W.abandon(d,DK,json.loads((d/'workspace.json').read_bytes())['head'])
    def takes(d):W.reserve(d,DK,json.loads((d/'workspace.json').read_bytes())['head'])
    for ready,goes_on in ((begun,None),(begun,closes),(booked,None),(booked,takes)):
        o=self.exchanged(lambda w:w.forfeit_case(TWO),ready,goes_on)
        self.assertLessEqual(set(o),{'RETURNED','WORKSPACE_REPLACED','WORKSPACE_PIN'});self.assertGreater(min(o['RETURNED'],o['WORKSPACE_REPLACED']),0)
 def test_the_folder_goes_away_at_every_step(self):
    """Deleted, moved away, or moved away with a link to it left behind. Until the start is booked nothing is lost; afterwards the refusal
    has its name."""
    def deleted(w,d):shutil.rmtree(d)
    def moved(w,d):d.rename(w.dir/'away')
    def linked(w,d):moved(w,d);d.symlink_to(w.dir/'away')
    for away in (deleted,moved,linked):
        outcomes=collections.Counter()
        for i in itertools.count(1):
            w=World();w.watch=False;done_=[]
            def act(n,place):
                if n==i and place!='after perform':done_.append(place);away(w,w.dest(TWO))
            with w.counting():
                w.create();h=w.activate(TWO)['activations'][0]['workspace_head']
                with Steps(act).on(w,((W,'verify_case'),(P.D.S.B,'regular_read'))):
                    try:P.run_case(*w.base(),TWO['digest'],DK,h);r='RETURNED'
                    except (Invalid,OSError) as e:r=str(e) if type(e) is Invalid else type(e).__name__
                if not done_:self.assertEqual(r,'RETURNED');break
                outcomes[r]+=1
                if w.status()['activations'][0]['started']:self.assertEqual(r,'WORKSPACE_REPLACED',(i,done_))
            self.assertNotEqual(r,'RETURNED',(i,done_));shutil.rmtree(w.dir)
        self.assertGreater(outcomes['WORKSPACE_REPLACED'],9)
 def restored(self,parts,anchor=False):
    """Copies taken after every step come back after every later step, then a client continues. Returns the outcomes.
    Before a step the disk is as after the previous one, so those points are left out. The exception is a directory
    that is still empty, before publish_new: a copy can hold that too."""
    places={};s=Steps(places.__setitem__);w=World();seen=collections.Counter()
    with w.counting(),s.on(w):w.begin([TWO])
    after=[n for n,x in places.items() if x.startswith('after')]
    for i in (n for n,x in places.items() if n in after or x=='before publish_new'):
        if anchor and seen['TWICE']:break
        for j in (j for j in after if j>=i):
            w=World();saved=w.dir/'saved';names=[w.root.name if p=='ledger' else w.dest(TWO).name for p in parts]+([w.anchor.path.name] if anchor else [])
            def act(n,place):
                if n==i:
                    saved.mkdir()
                    for m in names:
                        if (w.dir/m).is_dir():shutil.copytree(w.dir/m,saved/m)
                        elif (w.dir/m).exists():shutil.copy(w.dir/m,saved/m)
                if n==j:
                    for m in names:
                        if (saved/m).exists():
                            shutil.rmtree(w.dir/m) if (w.dir/m).is_dir() else (w.dir/m).unlink(missing_ok=True);shutil.move(saved/m,w.dir/m)
                    raise Crash(place)
            with w.counting():
                with contextlib.suppress(Crash),Steps(act).on(w):w.begin([TWO])
                try:r=w.finish([TWO])
                except Invalid as e:r=str(e)
                if anchor:r='TWICE' if len(set(w.starts))<len(w.starts) else r
                else:w.check(self,(i,j,parts,r))
                seen[r]+=1
            shutil.rmtree(w.dir)
    return seen
 def test_restored_ledger(self):
    seen=self.restored(['ledger']);self.assertLessEqual(set(seen),REFUSALS|{'DONE','NOT_CREATED','NO_WORKSPACE'},seen);self.assertGreater(seen['PROJECT_STALE'],0)
 def test_restored_workspace(self):
    seen=self.restored(['workspace']);self.assertLessEqual(set(seen),{'DONE','NOT_CREATED','NO_WORKSPACE'},seen);self.assertGreater(seen['DONE'],100);self.assertGreater(seen['NO_WORKSPACE'],0)
 def test_restored_ledger_and_workspace(self):
    seen=self.restored(['ledger','workspace']);self.assertLessEqual(set(seen),REFUSALS|{'DONE','NOT_CREATED','NO_WORKSPACE'},seen);self.assertGreater(seen['PROJECT_STALE'],0)
 def test_restored_local_anchor_is_not_covered(self):
    """The stated limit of the local file, shown: with it restored as well, cases do begin twice."""
    self.assertGreater(self.restored(['ledger','workspace'],anchor=True)['TWICE'],0)
 def test_second_client_at_every_step(self):
    """At one step of the first client a second one does everything it can. The lock of the project is off (a client
    on another machine does not see it); the lock of the workspace and the anchor work."""
    for xs in ([TWO],[ONE,TWO]):
        total=count(xs);both=0
        for k in range(1,total+1):
            w=World();other=[]
            def act(n,place):
                if n==k:
                    try:other.append(w.finish(xs))
                    except (Invalid,OSError) as e:other.append(str(e))
            with w.counting(),mock.patch.object(P,'lock',lambda root:contextlib.nullcontext()):
                try:
                    with Steps(act).on(w):w.begin(xs)
                    first='DONE'
                except (Invalid,OSError) as e:first=str(e)
                r=w.finish(xs);w.check(self,(k,first,other));self.assertEqual(r,'DONE',(k,first,other));self.assertEqual(w.status()['charged'],times(sum(len(x['selected']['plan']['cases']) for x in xs)));both+=first!='DONE'
            shutil.rmtree(w.dir)
        self.assertGreater(both,0)

def job(i,world,gate,out):
    with world.counting():
        gate.wait()
        for _ in range(400):
            try:world.finish([TWO,ONE]);break
            except (Invalid,OSError):pass
        out.put(world.starts)

class HistoryContract(unittest.TestCase):
    def setUp(self):
        self.w=w=World()
        w.anchor=GitAnchor(Net.server(w.dir).as_uri(),'anchor')
        w.create()
        self.initial=(w.root/'project.json').read_bytes()
        w.activate(ONE)
        self.heads=w.anchor.history()
        self.assertEqual(len(self.heads),3)

    def test_clean_recovery_over_two_steps(self):
        w=self.w
        (w.root/'project.json').write_bytes(self.initial)
        self.assertEqual(w.status()['head'],self.heads[-1])
        (w.root/'project.json').unlink()
        self.assertEqual(w.status()['head'],self.heads[-1])

    def test_continuity_before_publication(self):
        w=self.w
        path=w.root/'project.json'
        published=path.read_bytes()
        for cache in (published,self.initial,None):
            if cache is None:path.unlink()
            else:path.write_bytes(cache)
            with mock.patch.object(w.anchor,'history',return_value=self.heads[::2]):
                with self.assertRaisesRegex(Invalid,'ANCHOR_PREDECESSOR'):w.status()
            self.assertEqual(path.read_bytes() if path.exists() else None,cache)

    def test_missing_intermediate_stops(self):
        w=self.w
        P.prepared(w.root,self.heads[1]).unlink()
        with self.assertRaisesRegex(Invalid,'PROJECT_STALE'):w.status()

    def test_sequence_and_immutable_profile(self):
        w=self.w
        for field,value,reason in [('seq',9,'ANCHOR_SEQUENCE'),('limits',times(3),'PROJECT_LIMITS_CHANGED'),
                                   ('project','other','ANOTHER_PROJECT'),('previous',None,'ANCHOR_PREDECESSOR')]:
            def decoded(path,root,key,read=P.read):
                state,h=read(path,root,key)
                if h==self.heads[1]:state[field]=value
                return state,h
            with self.subTest(field=field),mock.patch.object(P,'read',decoded):
                with self.assertRaisesRegex(Invalid,reason):w.status()

class Transitions(unittest.TestCase):
    def setUp(self):
        self.a=dict(kind='activation',decision='A',status=P.INTENT)
        self.b=dict(self.a,decision='B')
        self.ready=dict(self.a,status=P.ACTIVE)
        self.case=dict(kind='case',decision='A',index=0)

    def test_append(self):
        P.check_step([], [self.a])
        P.check_step([self.ready],[self.ready,self.case])

    def test_settle_nonlast_and_forfeit(self):
        P.check_step([self.a,self.b],[self.ready,self.b])
        P.check_step([self.a],[dict(self.a,status=P.FORFEITED)])

    def test_exactly_one_operation(self):
        for before,after in (([self.a],[]),([], [self.a,self.b]),([self.a],[self.a]),
                             ([self.a,self.b],[self.ready,dict(self.b,status=P.ACTIVE)])):
            with self.subTest(before=before,after=after),self.assertRaises(Invalid):
                P.check_step(before,after)

    def test_unchanged_metadata(self):
        with self.assertRaisesRegex(Invalid,'PROJECT_SETTLEMENT'):
            P.check_step([self.a],[dict(self.ready,decision='B')])

    def test_terminal_state(self):
        with self.assertRaisesRegex(Invalid,'PROJECT_SETTLEMENT'):
            P.check_step([self.ready],[dict(self.a,status=P.FORFEITED)])

    def test_append_keeps_prefix(self):
        with self.assertRaisesRegex(Invalid,'PROJECT_APPEND'):
            P.check_step([self.a],[self.b,self.a])
        with self.assertRaisesRegex(Invalid,'PROJECT_APPEND'):
            P.check_step([],[self.ready])

class Whole(unittest.TestCase):
 def test_processes(self):
    """Four real processes, all locks in place, all trying to do everything."""
    import multiprocessing
    ctx=multiprocessing.get_context('fork')
    for _ in range(5):
        w=World()
        with w.counting():w.create()
        gate=ctx.Barrier(4);out=ctx.Queue();ps=[ctx.Process(target=job,args=(i,w,gate,out)) for i in range(4)]
        for p in ps:p.start()
        starts=sum((out.get(timeout=120) for _ in ps),[])
        for p in ps:p.join()
        self.assertEqual(len(starts),len(set(starts)));self.assertEqual(w.status()['charged'],times(3))
 def test_end_to_end(self):
    """Nothing replaced: command line, git anchor, real cases, and the records can be used by A17g afterwards."""
    d=Path(tempfile.mkdtemp(dir=BASE));server=d/'server.git';subprocess.run(['git','init','--quiet','--bare',server],check=True)
    for n,k in (('k',K),('sk',SK),('dk',DK)):(d/n).write_bytes(k);(d/n).chmod(0o600)
    (d/'limits.json').write_bytes(canonical(times(2)));(d/'decision.json').write_bytes(canonical(TWO));common=[str(d/'project'),'--key',str(d/'k'),'--anchor-git','file://'+str(server),'--anchor-branch','anchor']
    def cli(action,*a):
        with contextlib.redirect_stdout(io.StringIO()) as o:Cli.main([action,*common,*map(str,a)])
        return json.loads(o.getvalue())
    v=cli('create','--limits',d/'limits.json');self.assertEqual(v['anchor']['kind'],'GIT_BRANCH');dest=['--dest-key',d/'dk'];pin=['--decision-pin',TWO['digest']]
    v=cli('activate','--decision',d/'decision.json',*pin,'--source',SOURCE,'--source-key',d/'sk','--source-head',HEAD,'--dest',d/'next',*dest);h=v['activations'][0]['workspace_head']
    for _ in range(2):v=cli('run-case',*pin,*dest,'--dest-head',h);h=v['workspace']['head']
    self.assertEqual([e['status'] for e in v['workspace']['events']],['COMPLETE']*2);self.assertEqual(v['workspace']['reserved'],times(2));s=cli('status');self.assertEqual((s['remaining'],s['activations'][0]['started']),(times(0),2));self.assertEqual(s['head'],GitAnchor('file://'+str(server),'anchor').read())
    self.assertEqual(int(subprocess.run(['git','-C',server,'rev-list','--count','anchor'],check=True,capture_output=True,text=True).stdout),s['sequence']+1);G.compare_rounds(SOURCE,SK,HEAD,d/'next',DK,h,TWO['candidates'])
    self.assertEqual(cli('latest-head',*pin,*dest,'--dest-head',v['workspace']['head'])['workspace'],v['workspace'])
    def seen():a=cli('latest-head',*pin,*dest,'--dest-head',h)['account'];return [r['evidence'] for r in a['cases']],a['complete'],a['verified']
    self.assertEqual(seen(),([True,True],2,2));report=d/'next'/'case-01'/'report.json';raw=report.read_bytes();other=(d/'next'/'case-02'/'report.json').read_bytes()
    for change in (lambda:report.write_bytes(raw[:-9]),lambda:report.write_bytes(other),report.unlink):change();self.assertEqual(seen(),([False,True],2,1))
    report.write_bytes(raw);report.chmod(0o600);self.assertEqual(seen(),([True,True],2,2))
    for a in (['forfeit',*pin],['settle','--decision',d/'decision.json',*dest],['forfeit-case',*pin,*dest,'--dest-head',h],['run-case',*pin,*dest,'--dest-head',h]):self.assertRaises(Invalid,cli,*a)
    with contextlib.redirect_stderr(io.StringIO()):self.assertRaises(SystemExit,cli,'activate')
    shutil.copy(d/'k',d/'project'/'k');common[2]=str(d/'project'/'k')
    with self.assertRaisesRegex(Invalid,'EXTERNAL_KEY_REQUIRED'):cli('status')

if __name__=='__main__':unittest.main()
