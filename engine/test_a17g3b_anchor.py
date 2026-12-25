import contextlib,http.server,multiprocessing,os,queue,subprocess,tempfile,threading,time,unittest
from pathlib import Path
from unittest import mock
import a17g3b_anchor as A
from a17g3b_anchor import GitAnchor,LocalAnchor,Unknown
from cg_contract import Invalid

H=['%064x'%i for i in range(1,9)]
def git(*a,**kw):return subprocess.run(['git',*map(str,a)],check=True,capture_output=True,text=True,**kw).stdout
def server(d,name='server.git',strict=True,form='sha1'):
    p=Path(d)/name;git('init','--quiet','--bare','--object-format='+form,p)
    if strict:git('-C',p,'config','receive.denyNonFastForwards','true');git('-C',p,'config','receive.denyDeletes','true')
    return p
def says_head(h):return f'cg-a17g3b-anchor-v1 {h} '+'0'*32
def plain_push(d,repo,branch,*messages):
    """What anybody with the right to push can do: ordinary commits on top, an ordinary push. No force and no key."""
    work=tempfile.mkdtemp(dir=d);git('clone','--quiet','--branch',branch,repo,work)
    for m in messages:git('-C',work,'-c','user.name=x','-c','user.email=x@invalid','commit','--quiet','--allow-empty','-m',m)
    git('-C',work,'push','--quiet','origin','HEAD:refs/heads/'+branch)
def racer(make,args,new,gate,out):
    gate.wait()
    try:out.put((new,make(*args).advance(H[0],new)))
    except Exception as e:out.put((new,type(e).__name__+':'+str(e)))

def says(a,old,new):
    """What advance answers: True, False, or the kind of the exception."""
    try:return a.advance(old,new)
    except Invalid as e:return type(e).__name__

class Contract:
 """What every anchor must do."""
 parallel=multiprocessing.get_context('fork')
 def test_a_step_to_the_same_head_is_no_step(self):
    a=self.make();a.advance(None,H[0])
    with self.assertRaisesRegex(Invalid,'^ANCHOR_REPEATS_A_HEAD$'):a.advance(H[0],H[0])
    self.assertEqual(a.read(),H[0]);self.assertFalse(a.advance(H[1],H[1]));self.assertTrue(a.advance(H[0],H[1]))
 def test_steps(self):
    a=self.make();self.assertIsNone(a.read());self.assertFalse(a.advance(H[0],H[1]));self.assertIsNone(a.read());self.assertIs(a.advance(None,H[0]),True);self.assertEqual(a.read(),H[0])
    self.assertIs(a.advance(None,H[1]),False);self.assertIs(a.advance(H[1],H[2]),False);self.assertEqual(a.read(),H[0]);self.assertIs(a.advance(H[0],H[1]),True);self.assertIs(a.advance(H[0],H[2]),False);self.assertEqual(self.make().read(),H[1])
 def test_second_attempt_does_not_win(self):
    a=self.make();a.advance(None,H[0]);self.assertIs(a.advance(H[0],H[1]),True);self.assertIs(a.advance(H[0],H[1]),False)
 def test_head_format(self):
    a=self.make()
    for bad in ('x',None,'A'*64,H[0]+'\n'):self.assertRaises(Invalid,a.advance,None,bad)
    self.assertIsNone(a.read())
 def test_one_winner_between_processes(self):
    ctx=self.parallel
    for _ in range(self.rounds):
        self.fresh();self.make().advance(None,H[0]);gate=ctx.Barrier(3);out=ctx.Queue();ps=[ctx.Process(target=racer,args=(type(self.make()),self.args,h,gate,out)) for h in H[1:4]]
        for p in ps:p.start()
        got=[out.get(timeout=60) for _ in ps]
        for p in ps:p.join()
        won=[h for h,r in got if r is True];self.assertEqual(len(won),1,got);self.assertEqual(self.make().read(),won[0]);self.assertTrue(all(r is True or r is False or r=='Invalid:CHECKPOINT_BUSY' for _,r in got),got)

class Local(Contract,unittest.TestCase):
 rounds=20
 def setUp(self):t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=Path(t.name).resolve();self.n=0;self.fresh()
 def fresh(self):self.n+=1;self.args=(self.d/f'anchor-{self.n}.json',)
 def make(self):return LocalAnchor(*self.args)
 def test_says_that_it_does_not_protect(self):self.assertEqual(self.make().identity()['protection'],'NO_ROLLBACK_PROTECTION')
 def test_failed_write_is_no_answer(self):
    a=self.make();a.advance(None,H[0])
    with mock.patch.object(A.D.A9,'atomic',side_effect=OSError('disk')):self.assertRaises(Unknown,a.advance,H[0],H[1])
 def test_content(self):
    for raw in (b'{}',b'{"head":"x","schema":"cg-a17g3b-local-anchor-v1"}',b'{"head":"'+H[0].encode()+b'","schema":"other"}'):self.args[0].write_bytes(raw);self.assertRaises(Invalid,self.make().read)

class Git(Contract,unittest.TestCase):
 rounds=4;form='sha1'
 def setUp(self):t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=Path(t.name).resolve();self.n=0;self.fresh()
 def fresh(self):self.n+=1;self.repo=self.server(f'{self.n}.git');self.args=(self.url(self.repo),'anchor/main')
 def server(self,name,strict=True):return server(self.d,name,strict,self.form)
 def url(self,repo):return 'file://'+str(repo)
 def make(self,**kw):return GitAnchor(*self.args,**kw)
 def tip(self):return git('-C',self.repo,'rev-parse','refs/heads/anchor/main').strip()
 def test_history_is_kept(self):
    a=self.make();a.advance(None,H[0]);a.advance(H[0],H[1]);a.advance(H[1],H[2]);self.assertEqual([x.split()[1] for x in git('-C',self.repo,'log','--format=%s','anchor/main').splitlines()],[H[2],H[1],H[0]])
 def test_exact_predecessor(self):
    """The branch moves between reading and pushing. Also when it stands at an ancestor, a plain push would succeed."""
    self.repo=self.server('open.git',strict=False);self.args=(self.url(self.repo),'anchor/main');a=self.make();a.advance(None,H[0]);first=self.tip();a.advance(H[0],H[1]);push=a.push
    def late(*x):git('-C',self.repo,'update-ref','refs/heads/anchor/main',first);return push(*x)
    with mock.patch.object(a,'push',late):self.assertRaises(Unknown,a.advance,H[1],H[2])   # refused; but this server forgets, so what it has now proves nothing
    self.assertEqual(a.read(),H[0])
 def test_only_the_lease_refuses(self):
    """Races on a server that accepts everything, so that nothing but the lease is left."""
    self.repo=self.server('open.git',strict=False);self.args=(self.url(self.repo),'anchor/main');a=self.make();b=self.make();push=a.push
    def late(*x):b.advance(None,H[1]);return push(*x)
    with mock.patch.object(a,'push',late):self.assertIs(a.advance(None,H[0]),False)
    self.assertEqual(a.read(),H[1])
    def deleted(*x):git('-C',self.repo,'update-ref','-d','refs/heads/anchor/main');return push(*x)
    with mock.patch.object(a,'push',deleted):self.assertRaises(Unknown,a.advance,H[1],H[2])
    self.assertIsNone(a.read())
 def test_failed_local_step(self):
    a=self.make();run=a.git
    with mock.patch.object(a,'git',lambda repo,*x:(1,'') if x[0]=='commit-tree' else run(repo,*x)):
        with self.assertRaisesRegex(Invalid,'^GIT_LOCAL_STEP$') as e:a.advance(None,H[0])
    self.assertNotIsInstance(e.exception,Unknown);self.assertIsNone(a.read())
 def test_genesis_race(self):
    a=self.make();b=self.make();push=a.push
    def late(*x):b.advance(None,H[1]);return push(*x)
    with mock.patch.object(a,'push',late):self.assertIs(a.advance(None,H[0]),False)
    self.assertEqual(a.read(),H[1])
 def test_same_commit_is_not_a_win(self):
    """git reports success for a commit that is there already. It must not count."""
    a=self.make();push=a.push
    with mock.patch.object(a,'push',lambda *x:(push(*x),push(*x))[1]):self.assertRaises(Unknown,a.advance,None,H[0])
    self.assertEqual(a.read(),H[0])
 def test_commits_are_unique(self):
    tips=set()
    for _ in range(2):self.fresh();self.make().advance(None,H[0]);tips.add(self.tip())
    self.assertEqual(len(tips),2)
 def test_unreachable(self):
    a=GitAnchor(self.args[0].replace('1.git','nowhere'),'anchor')
    self.assertRaises(Unknown,a.read);self.assertRaises(Unknown,a.advance,None,H[0])
 def test_unreachable_after_reading(self):
    a=self.make();a.advance(None,H[0]);push=a.push
    def gone(*x):
        self.repo.rename(self.d/'away')
        try:return push(*x)
        finally:(self.d/'away').rename(self.repo)
    with mock.patch.object(a,'push',gone):self.assertRaises(Unknown,a.advance,H[0],H[1])
    self.assertEqual(a.read(),H[0])
 def test_answer_lost_after_success(self):
    a=self.make();push=a.push
    for new,lost in zip(H,((128,''),(1,'garbage'),(0,''))):
        old=a.read()
        with mock.patch.object(a,'push',lambda *x:(push(*x),lost)[1]):self.assertRaises(Unknown,a.advance,old,new)
        self.assertEqual(a.read(),new)
 def test_server_refuses(self):
    a=self.make();a.advance(None,H[0]);hook=self.repo/'hooks'/'pre-receive';hook.parent.mkdir(exist_ok=True);hook.write_text('#!/bin/sh\nexit 1\n');hook.chmod(0o755)
    with self.assertRaisesRegex(Invalid,'ANCHOR_REFUSED_BY_SERVER') as e:a.advance(H[0],H[1])
    self.assertNotIsInstance(e.exception,Unknown);self.assertEqual(a.read(),H[0])
 def test_server_refuses_the_first_head(self):
    a=self.make();hook=self.repo/'hooks'/'pre-receive';hook.parent.mkdir(exist_ok=True);hook.write_text('#!/bin/sh\nexit 1\n');hook.chmod(0o755)
    with self.assertRaisesRegex(Invalid,'ANCHOR_REFUSED_BY_SERVER'):a.advance(None,H[0])
    self.assertIsNone(a.read())
 REFUSALS=('[rejected] (stale info)','[remote rejected] (incorrect old value provided)')
 def refusal(self,a,text,then=lambda:None,push=True):
    """The push is carried out (or not), then something happens, and the client hears of a refusal only."""
    real=a.push
    def f(repo,commit,before):
        if push:real(repo,commit,before)
        then();return 1,f'To x\n!\t{commit}:{a.ref}\t{text}\nDone\n'
    return mock.patch.object(a,'push',f)
 def test_refusal_after_the_own_success(self):
    """git may send a push twice. The second one is refused because the first one arrived."""
    for text in self.REFUSALS:
        self.fresh();a=self.make();b=self.make()
        for old,new in ((None,H[0]),(H[0],H[1])):
            with self.refusal(a,text):self.assertIs(says(a,old,new),True)
            self.assertEqual(a.read(),new)
        with self.refusal(a,text,lambda:(b.advance(H[2],H[3]),b.advance(H[3],H[4]))):self.assertIs(says(a,H[1],H[2]),True)
        self.assertEqual(a.read(),H[4])
 def test_refusal_and_somebody_else_has_moved_on(self):
    for text in self.REFUSALS:
        self.fresh();a=self.make();b=self.make()
        with self.refusal(a,text,lambda:b.advance(None,H[1]),push=False):self.assertIs(says(a,None,H[0]),False)
        with self.refusal(a,text,lambda:(b.advance(H[1],H[2]),b.advance(H[2],H[3])),push=False):self.assertIs(says(a,H[1],H[4]),False)
        self.assertEqual(a.read(),H[3])
 def test_refusal_that_cannot_be_checked(self):
    """The history is out of reach, gone, or not ours: no answer, whatever the push had done."""
    for text in self.REFUSALS:
        for push in (True,False):
            for harm in ('away','deleted','reset','foreign'):
                with self.subTest(text=text,push=push,harm=harm):
                    self.fresh();self.repo=self.server(f'{self.n}-open.git',strict=False);self.args=(self.url(self.repo),'anchor/main');a=self.make();a.advance(None,H[0]);first=self.tip();a.advance(H[0],H[1]);away=self.d/f'{self.n}-away'
                    def then():
                        if harm=='away':self.repo.rename(away)
                        elif harm=='deleted':git('-C',self.repo,'update-ref','-d',a.ref)
                        elif harm=='reset':git('-C',self.repo,'update-ref',a.ref,first)
                        else:git('-C',self.repo,'update-ref',a.ref,git('-C',self.repo,'-c','user.name=x','-c','user.email=x@invalid','commit-tree',self.tip()+'^{tree}','-m','x').strip())
                    with self.refusal(a,text,then,push):self.assertEqual(says(a,H[1],H[2]),'Unknown')
 def test_time_limit(self):
    a=self.make(seconds=2);a.advance(None,H[0]);hook=self.repo/'hooks'/'pre-receive';hook.parent.mkdir(exist_ok=True);hook.write_text('#!/bin/sh\nsleep 30\n');hook.chmod(0o755);t=time.monotonic();self.assertRaises(Unknown,a.advance,H[0],H[1]);self.assertLess(time.monotonic()-t,20)
 def test_verdict_table(self):
    a=self.make();a.advance(None,H[0]);c='c'*40;row=lambda flag,text,ref=a.ref:f'To x\n{flag}\t{c}:{ref}\t{text}\nDone\n'
    for code,out,want in ((0,row(' ','a..b'),True),(0,row('*','[new branch]'),True),(1,row('!','[rejected] (stale info)'),False),(1,row('!','[remote rejected] (x)'),False)):self.assertIs(a.verdict(code,out,c),want)
    for code,out in ((1,row(' ','a..b')),(0,row('=','[up to date]')),(0,row('+','a...b (forced update)')),(1,row('!','[remote failure]')),(0,row(' ','a..b',a.ref+'x')),(0,row(' ','a..b')*2),(0,'')):self.assertRaises(Unknown,a.verdict,code,out,c)
 def test_foreign_branch(self):
    work=self.d/'work';git('init','--quiet','--object-format='+self.form,work);git('-C',work,'-c','user.name=x','-c','user.email=x@invalid','commit','--quiet','--allow-empty','-m','cg-a17g3b-anchor-v1 '+H[0]);git('-C',work,'push','--quiet',self.args[0],'HEAD:refs/heads/anchor/main')
    with self.assertRaisesRegex(Invalid,'ANCHOR_CONTENT'):self.make().read()
    self.assertRaises(Invalid,self.make().advance,H[0],H[1])
 def test_local_duplicate_never_changes_history(self):
    a=self.make()
    self.assertTrue(a.advance(None,H[0]))
    self.assertTrue(a.advance(H[0],H[1]))
    before=self.tip()
    for duplicate in (H[1],H[0]):
        with self.assertRaisesRegex(Invalid,'^ANCHOR_REPEATS_A_HEAD$'):
            a.advance(H[1],duplicate)
        self.assertEqual(self.tip(),before)
        self.assertEqual(a.read(),H[1])
    self.assertFalse(a.advance(H[0],H[1]))
    self.assertTrue(a.advance(H[1],H[2]))
 def test_an_old_head_pushed_again(self):
    """A strict server accepts it: it is a fast-forward. The head stands at the tip again, so the tip alone says nothing."""
    for more in ((),(H[3],)):
        with self.subTest(more=len(more)):
            self.fresh();a=self.make()
            for old,new in ((None,H[0]),(H[0],H[1]),(H[1],H[2])):a.advance(old,new)
            plain_push(self.d,self.repo,'anchor/main',*map(says_head,(H[0],*more)))
            for f in (a.read,lambda:a.advance(H[0],H[4]),lambda:a.advance(H[2],H[4]),lambda:a.advance(H[3],H[4])):
                with self.assertRaisesRegex(Invalid,'^ANCHOR_REPEATS_A_HEAD$') as e:f()
                self.assertNotIsInstance(e.exception,Unknown)
 def test_the_whole_history_is_one_chain_of_heads(self):
    a=self.make();a.advance(None,H[0]);a.advance(H[0],H[1]);plain_push(self.d,self.repo,'anchor/main','note',says_head(H[2]))
    with self.assertRaisesRegex(Invalid,'^ANCHOR_CONTENT$'):a.read()
    self.fresh();a=self.make();a.advance(None,H[0]);first=self.tip();a.advance(H[0],H[1])
    merge=git('-C',self.repo,'-c','user.name=x','-c','user.email=x@invalid','commit-tree',first+'^{tree}','-p',self.tip(),'-p',first,'-m',says_head(H[2])).strip();git('-C',self.repo,'update-ref','refs/heads/anchor/main',merge)
    with self.assertRaisesRegex(Invalid,'^ANCHOR_CONTENT$'):a.read()
 def test_default_object_format_does_not_matter(self):
    """git can be told, and a later version will by itself, to make new repositories with SHA-256."""
    a=self.make()
    with mock.patch.dict(os.environ,GIT_DEFAULT_HASH='sha256'):self.assertIs(says(a,None,H[0]),True);self.assertIs(says(a,H[0],H[1]),True);self.assertEqual(a.read(),H[1])
 def test_branch_whose_name_ends_the_same(self):
    """git compares the ends of names, also for the target of a push. The other branch is neither read nor moved."""
    for both in (False,True):
        with self.subTest(both=both):
            self.fresh();a=self.make();other=GitAnchor(self.args[0],'refs/heads/anchor/main')
            if both:a.advance(None,H[0])
            other.advance(None,H[5])
            for f in (a.read,*(lambda x=x:a.advance(x,H[1]) for x in (None,H[0],H[5]))):self.assertRaisesRegex(Invalid,'^ANCHOR_BRANCH_AMBIGUOUS$',f)
            self.assertIs(other.advance(H[5],H[6]),True);self.assertEqual(other.read(),H[6])
 def test_strict_server_keeps_the_history(self):
    """Not a property of this code but of the settings the README asks for."""
    a=self.make();a.advance(None,H[0]);first=self.tip();a.advance(H[0],H[1])
    for spec in (f'+{first}:{a.ref}',f':{a.ref}'):self.assertNotEqual(subprocess.run(['git','-C',str(self.repo),'push',self.args[0],spec],capture_output=True).returncode,0)
    self.assertEqual(a.read(),H[1])
 # What `git rev-parse --local-env-vars` (2.39, 2.54) calls local to a repository, without the four that carry settings
 # (GIT_CONFIG, GIT_CONFIG_PARAMETERS, GIT_CONFIG_COUNT, GIT_NO_REPLACE_OBJECTS), and GIT_NAMESPACE. Written out here: a
 # list taken from the class would lose a name together with it.
 AROUND='GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_COMMON_DIR GIT_DIR GIT_GRAFT_FILE GIT_IMPLICIT_WORK_TREE GIT_INDEX_FILE GIT_NAMESPACE GIT_OBJECT_DIRECTORY GIT_PREFIX GIT_REPLACE_REF_BASE GIT_SHALLOW_FILE GIT_WORK_TREE'.split()
 def test_surrounding_repository_is_ignored(self):
    other=server(self.d,'other.git');popen=subprocess.Popen;seen=[]
    def spy(a,**kw):seen.append(set(kw['env']));return popen(a,**kw)
    with mock.patch.dict(os.environ,{k:str(other) for k in self.AROUND},GIT_SSH_COMMAND='kept'),mock.patch.object(A.subprocess,'Popen',spy):a=self.make();self.assertIs(says(a,None,H[0]),True);self.assertEqual(a.read(),H[0])
    self.assertEqual(git('-C',other,'count-objects').split()[0],'0');self.assertGreater(len(seen),5)
    for names in seen:self.assertEqual(names&set(self.AROUND),set());self.assertIn('GIT_SSH_COMMAND',names)
 def test_arguments(self):
    for url in ('','-x','--upload-pack=x','ext::sh -c x','a b','https://u:p@example.org/x','https://token@example.org/x','https://example.org/x?token=t','https://example.org/x#t','x\ny',None):self.assertRaises(Invalid,GitAnchor,url,'b')
    for branch in ('','-x','a..b','a b','a/','/a','a:b','+a','a.lock','a\n',None):self.assertRaises(Invalid,GitAnchor,'file:///x',branch)
    GitAnchor('ssh://git@example.org/x','a/b-c_1');GitAnchor('git@example.org:x','a');self.assertRaises(Invalid,GitAnchor,'x','b',0)
 def test_identity(self):
    a=self.make().identity();self.assertNotIn(str(self.repo),str(a));self.assertNotEqual(a,GitAnchor(self.args[0],'other').identity());self.assertEqual(a,self.make().identity())

class Sha256(Git):
 """All of it again with a server that names its objects with SHA-256, as new repositories will by default from git 3.0 on."""
 rounds=2;form='sha256'
 def test_an_empty_server_and_one_with_other_branches(self):
    for form in ('sha1','sha256'):
        for other in (False,True):
            with self.subTest(form=form,other=other):
                self.form=form;self.fresh()
                if other:git('-C',self.repo,'update-ref','refs/heads/x',git('-C',self.repo,'-c','user.name=x','-c','user.email=x@invalid','commit-tree',git('-C',self.repo,'hash-object','-t','tree','-w','/dev/null').strip(),'-m','x').strip())
                a=self.make();run=a.git;steps=[]
                with mock.patch.object(a,'git',lambda repo,*x:(steps.append(x[0]),run(repo,*x))[1]):self.assertIsNone(a.read());self.assertIs(says(a,None,H[0]),True);self.assertIs(says(a,H[0],H[1]),True);self.assertEqual(a.read(),H[1])
                self.assertEqual(len(self.tip()),{'sha1':40,'sha256':64}[form]);self.assertEqual(steps.count('clone'),0 if other else 1)     # nothing is copied where a name tells it
 def test_the_server_is_gone_before_its_format_is_known(self):
    a=self.make();run=a.git
    for lost in (('ls-remote',a.url),('clone',)):
        with self.subTest(lost=lost),mock.patch.object(a,'git',lambda repo,*x:(128,'') if x[0]==lost[0] and (len(lost)==1 or x[-1]==lost[1]) else run(repo,*x)):self.assertEqual(says(a,None,H[0]),'Unknown')
    self.assertIsNone(a.read())
 def test_a_name_of_another_length(self):
    a=self.make()
    for f in (lambda d:a.fit(d,'c'*50+'\trefs/heads/x\n'),lambda d:a.fit(d,'\n')):
        with a.scratch() as d,self.assertRaisesRegex(Invalid,'^ANCHOR_OBJECT_FORMAT$') as e:f(d)
        self.assertNotIsInstance(e.exception,Unknown)
 # The same code whatever the format.
 test_surrounding_repository_is_ignored=test_arguments=test_verdict_table=test_time_limit=test_identity=None

class Threads:
 """In place of processes, because a fork beside the threads of the server could hang."""
 Barrier=threading.Barrier;Queue=queue.Queue;Process=threading.Thread

class Backend(http.server.BaseHTTPRequestHandler):
 """git's own http-backend behind a small server. The connection stays open between requests, as with real servers: only
 then does the client send a request again by itself when the answer is missing. plan: for each push to come (cut, act).
 cut 'before': closed without an answer, nothing done. 'after': carried out, act() called, closed without an answer.
 '': act() called, then carried out and answered."""
 protocol_version='HTTP/1.1'
 def log_message(self,*a):pass
 def do_GET(self):self.do_POST()
 def do_POST(self):
    path,_,query=self.path.partition('?');body=self.rfile.read(int(self.headers.get('Content-Length') or 0));push=path.endswith('/git-receive-pack')
    cut,act=self.server.plan.pop(0) if push and self.server.plan else ('',None)
    if act and not cut:act()
    if cut=='before':self.close_connection=True;return
    env=dict(os.environ,GIT_PROJECT_ROOT=str(self.server.root),GIT_HTTP_EXPORT_ALL='1',PATH_INFO=path,QUERY_STRING=query,REQUEST_METHOD=self.command,CONTENT_TYPE=self.headers.get('Content-Type',''),CONTENT_LENGTH=str(len(body)),REMOTE_USER='x',GIT_PROTOCOL=self.headers.get('Git-Protocol',''))
    if self.headers.get('Content-Encoding'):env['HTTP_CONTENT_ENCODING']=self.headers['Content-Encoding']
    out=subprocess.run(['git','http-backend'],input=body,env=env,capture_output=True).stdout;head,_,rest=out.partition(b'\r\n\r\n');rows=dict(x.split(': ',1) for x in head.decode().split('\r\n'))
    if cut:
        if act:act()
        self.close_connection=True;return
    self.send_response(int(rows.pop('Status','200').split()[0]));self.send_header('Content-Length',str(len(rest)))
    for k,v in rows.items():self.send_header(k,v)
    self.end_headers();self.wfile.write(rest)

@contextlib.contextmanager
def web(d):
    """A server for the repositories in d. Plain http is allowed for the anchors in here, and nowhere else."""
    s=http.server.ThreadingHTTPServer(('127.0.0.1',0),Backend);s.plan=[];s.root=d;s.handle_error=lambda *a:None;popen=subprocess.Popen
    def allow(a,**kw):
        if kw.get('env',{}).get('GIT_ALLOW_PROTOCOL'):kw['env'].update(GIT_ALLOW_PROTOCOL='http',NO_PROXY='127.0.0.1',no_proxy='127.0.0.1')
        return popen(a,**kw)
    threading.Thread(target=s.serve_forever,daemon=True).start()
    try:
        with mock.patch.object(A.subprocess,'Popen',allow):yield s
    finally:s.shutdown();s.server_close()
def address(s,repo):git('-C',repo,'config','http.receivepack','true');return f'http://127.0.0.1:{s.server_port}/{repo.name}'

class OverHttp(Git):
 """The same over the network protocol that a hosted repository uses. Plain http is allowed here only."""
 rounds=2;parallel=Threads
 def setUp(self):
    self.popen=subprocess.Popen;self.web=self.enterContext(web(None));super().setUp();self.web.root=self.d
 def url(self,repo):return address(self.web,repo)
 def test_plain_http_is_refused(self):
    """The server is there and answers; without the exception made for these tests the address is not used."""
    a=self.make();a.advance(None,H[0])
    with mock.patch.object(A.subprocess,'Popen',self.popen),mock.patch.dict(os.environ,NO_PROXY='127.0.0.1',no_proxy='127.0.0.1'):self.assertRaises(Unknown,a.read)
    self.assertEqual(a.read(),H[0])
 def test_connection_cut(self):
    """However often the client tries, no answer comes. Also with a server that closes after every request."""
    for version in ('HTTP/1.1','HTTP/1.0'):
        self.fresh();a=self.make();a.advance(None,H[0])
        for cut,after in (('before',H[0]),('after',H[1])):
            with mock.patch.object(Backend,'protocol_version',version):
                self.web.plan=[(cut,None)]*20;self.assertRaises(Unknown,a.advance,H[0],H[1]);self.assertLess(len(self.web.plan),20)
            self.web.plan=[];self.assertEqual(a.read(),after)
 def once(self,a,old,new,cut,act=None):
    """One disturbed push. Returns what advance says, and the texts of the refusals that git reported."""
    push=a.push;told=[]
    def f(*x):r=push(*x);told.append(r[1]);return r
    self.web.plan=[(cut,act)]
    with mock.patch.object(a,'push',f):r=says(a,old,new)
    self.assertEqual((self.web.plan,len(told)),([],1));return r,'[remote rejected]' in told[0]
 def test_one_answer_is_lost(self):
    """The client sends the push again by itself and is refused, because the first one arrived. It has won all the same."""
    a=self.make();b=self.make();self.assertEqual(self.once(a,None,H[0],'after'),(True,True));self.assertEqual(a.read(),H[0]);self.assertEqual(self.once(a,H[0],H[1],'after'),(True,True));self.assertEqual(a.read(),H[1])
    self.assertEqual(self.once(a,H[1],H[2],'before'),(True,False));self.assertEqual(self.once(a,H[2],H[3],'after',lambda:b.advance(H[3],H[4])),(True,True));self.assertEqual(a.read(),H[4])
 def test_one_answer_is_lost_with_sha256(self):self.form='sha256';self.fresh();self.test_one_answer_is_lost();self.assertEqual(len(self.tip()),64)
 def test_another_client_is_faster(self):
    """The other push arrives after this client has looked at the branch, so that the server refuses, not the client."""
    a=self.make();b=self.make();self.assertEqual(self.once(a,None,H[0],'',lambda:b.advance(None,H[1])),(False,True));self.assertEqual(self.once(a,H[1],H[2],'',lambda:b.advance(H[1],H[3])),(False,True));self.assertEqual(a.read(),H[3])
 # These do not touch the network, or need an address without a server.
 test_surrounding_repository_is_ignored=test_arguments=test_verdict_table=None

if __name__=='__main__':unittest.main()
