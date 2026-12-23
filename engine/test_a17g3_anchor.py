import http.server,multiprocessing,os,queue,subprocess,tempfile,threading,time,unittest
from pathlib import Path
from unittest import mock
import a17g3_anchor as A
from a17g3_anchor import GitAnchor,LocalAnchor,Unknown
from cg_contract import Invalid

H=['%064x'%i for i in range(1,9)]
def git(*a,**kw):return subprocess.run(['git',*map(str,a)],check=True,capture_output=True,text=True,**kw).stdout
def server(d,name='server.git',strict=True):
    p=Path(d)/name;git('init','--quiet','--bare',p)
    if strict:git('-C',p,'config','receive.denyNonFastForwards','true');git('-C',p,'config','receive.denyDeletes','true')
    return p
def racer(make,args,new,gate,out):
    gate.wait()
    try:out.put((new,make(*args).advance(H[0],new)))
    except Exception as e:out.put((new,type(e).__name__+':'+str(e)))

class Contract:
 """What every anchor must do."""
 parallel=multiprocessing.get_context('fork')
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
    for raw in (b'{}',b'{"head":"x","schema":"cg-a17g3-local-anchor-v1"}',b'{"head":"'+H[0].encode()+b'","schema":"other"}'):self.args[0].write_bytes(raw);self.assertRaises(Invalid,self.make().read)

class Git(Contract,unittest.TestCase):
 rounds=4
 def setUp(self):t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=Path(t.name).resolve();self.n=0;self.fresh()
 def fresh(self):self.n+=1;self.repo=server(self.d,f'{self.n}.git');self.args=(self.url(self.repo),'anchor/main')
 def url(self,repo):return 'file://'+str(repo)
 def make(self,**kw):return GitAnchor(*self.args,**kw)
 def tip(self):return git('-C',self.repo,'rev-parse','refs/heads/anchor/main').strip()
 def test_history_is_kept(self):
    a=self.make();a.advance(None,H[0]);a.advance(H[0],H[1]);a.advance(H[1],H[2]);self.assertEqual([x.split()[1] for x in git('-C',self.repo,'log','--format=%s','anchor/main').splitlines()],[H[2],H[1],H[0]])
 def test_exact_predecessor(self):
    """The branch moves between reading and pushing. Also when it stands at an ancestor, a plain push would succeed."""
    self.repo=server(self.d,'open.git',strict=False);self.args=(self.url(self.repo),'anchor/main');a=self.make();a.advance(None,H[0]);first=self.tip();a.advance(H[0],H[1]);push=a.push
    def late(*x):git('-C',self.repo,'update-ref','refs/heads/anchor/main',first);return push(*x)
    with mock.patch.object(a,'push',late):self.assertIs(a.advance(H[1],H[2]),False)
    self.assertEqual(a.read(),H[0])
 def test_only_the_lease_refuses(self):
    """Races on a server that accepts everything. By default git also refuses because the
    client's copy is shallow; shallowUpdate turns that off, so that nothing but the lease is left."""
    self.repo=server(self.d,'open.git',strict=False);git('-C',self.repo,'config','receive.shallowUpdate','true');self.args=(self.url(self.repo),'anchor/main');a=self.make();b=self.make();push=a.push
    def late(*x):b.advance(None,H[1]);return push(*x)
    with mock.patch.object(a,'push',late):self.assertIs(a.advance(None,H[0]),False)
    self.assertEqual(a.read(),H[1])
    def deleted(*x):git('-C',self.repo,'update-ref','-d','refs/heads/anchor/main');return push(*x)
    with mock.patch.object(a,'push',deleted):self.assertIs(a.advance(H[1],H[2]),False)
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
    for lost in ((128,''),(1,'garbage'),(0,'')):
        old=a.read();new=H[1] if old!=H[1] else H[2]
        with mock.patch.object(a,'push',lambda *x:(push(*x),lost)[1]):self.assertRaises(Unknown,a.advance,old,new)
        self.assertEqual(a.read(),new)
 def test_server_refuses(self):
    a=self.make();a.advance(None,H[0]);hook=self.repo/'hooks'/'pre-receive';hook.parent.mkdir(exist_ok=True);hook.write_text('#!/bin/sh\nexit 1\n');hook.chmod(0o755)
    with self.assertRaisesRegex(Invalid,'ANCHOR_REFUSED_BY_SERVER') as e:a.advance(H[0],H[1])
    self.assertNotIsInstance(e.exception,Unknown);self.assertEqual(a.read(),H[0])
 def test_time_limit(self):
    a=self.make(seconds=2);a.advance(None,H[0]);hook=self.repo/'hooks'/'pre-receive';hook.parent.mkdir(exist_ok=True);hook.write_text('#!/bin/sh\nsleep 30\n');hook.chmod(0o755);t=time.monotonic();self.assertRaises(Unknown,a.advance,H[0],H[1]);self.assertLess(time.monotonic()-t,20)
 def test_verdict_table(self):
    a=self.make();a.advance(None,H[0]);c='c'*40;row=lambda flag,text,ref=a.ref:f'To x\n{flag}\t{c}:{ref}\t{text}\nDone\n'
    for code,out,want in ((0,row(' ','a..b'),True),(0,row('*','[new branch]'),True),(1,row('!','[rejected] (stale info)'),False)):self.assertIs(a.verdict(code,out,c,H[0]),want)
    for code,out in ((1,row(' ','a..b')),(0,row('=','[up to date]')),(0,row('+','a...b (forced update)')),(1,row('!','[remote failure]')),(0,row(' ','a..b',a.ref+'x')),(0,row(' ','a..b')*2),(0,'')):self.assertRaises(Unknown,a.verdict,code,out,c,H[0])
    self.assertIs(a.verdict(1,row('!','[remote rejected] (x)'),c,H[1]),False)
    with self.assertRaisesRegex(Invalid,'ANCHOR_REFUSED_BY_SERVER'):a.verdict(1,row('!','[remote rejected] (x)'),c,H[0])
 def test_foreign_branch(self):
    work=self.d/'work';git('init','--quiet',work);git('-C',work,'-c','user.name=x','-c','user.email=x@invalid','commit','--quiet','--allow-empty','-m','cg-a17g3-anchor-v1 '+H[0]);git('-C',work,'push','--quiet',self.args[0],'HEAD:refs/heads/anchor/main')
    with self.assertRaisesRegex(Invalid,'ANCHOR_CONTENT'):self.make().read()
    self.assertRaises(Invalid,self.make().advance,H[0],H[1])
 def test_strict_server_keeps_the_history(self):
    """Not a property of this code but of the settings the README asks for."""
    a=self.make();a.advance(None,H[0]);first=self.tip();a.advance(H[0],H[1])
    for spec in (f'+{first}:{a.ref}',f':{a.ref}'):self.assertNotEqual(subprocess.run(['git','-C',str(self.repo),'push',self.args[0],spec],capture_output=True).returncode,0)
    self.assertEqual(a.read(),H[1])
 def test_surrounding_repository_is_ignored(self):
    other=server(self.d,'other.git')
    with mock.patch.dict(os.environ,{k:str(other) for k in GitAnchor.LOCATION}):a=self.make();self.assertTrue(a.advance(None,H[0]));self.assertEqual(a.read(),H[0])
    self.assertEqual(git('-C',other,'count-objects').split()[0],'0')
 def test_arguments(self):
    for url in ('','-x','--upload-pack=x','ext::sh -c x','a b','https://u:p@example.org/x','https://token@example.org/x','x\ny',None):self.assertRaises(Invalid,GitAnchor,url,'b')
    for branch in ('','-x','a..b','a b','a/','/a','a:b','+a','a.lock','a\n',None):self.assertRaises(Invalid,GitAnchor,'file:///x',branch)
    GitAnchor('ssh://git@example.org/x','a/b-c_1');GitAnchor('git@example.org:x','a');self.assertRaises(Invalid,GitAnchor,'x','b',0)
 def test_identity(self):
    a=self.make().identity();self.assertNotIn(str(self.repo),str(a));self.assertNotEqual(a,GitAnchor(self.args[0],'other').identity());self.assertEqual(a,self.make().identity())

class Threads:
 """In place of processes, because a fork beside the threads of the server could hang."""
 Barrier=threading.Barrier;Queue=queue.Queue;Process=threading.Thread

class Backend(http.server.BaseHTTPRequestHandler):
 """git's own http-backend behind a small server. drop: the push is carried out, its answer is cut off."""
 protocol_version='HTTP/1.0'
 def log_message(self,*a):pass
 def do_GET(self):self.do_POST()
 def do_POST(self):
    path,_,query=self.path.partition('?');body=self.rfile.read(int(self.headers.get('Content-Length') or 0));push=path.endswith('/git-receive-pack')
    if push and self.server.fail=='before':return
    env=dict(os.environ,GIT_PROJECT_ROOT=str(self.server.root),GIT_HTTP_EXPORT_ALL='1',PATH_INFO=path,QUERY_STRING=query,REQUEST_METHOD=self.command,CONTENT_TYPE=self.headers.get('Content-Type',''),CONTENT_LENGTH=str(len(body)),REMOTE_USER='x',GIT_PROTOCOL=self.headers.get('Git-Protocol',''))
    if self.headers.get('Content-Encoding'):env['HTTP_CONTENT_ENCODING']=self.headers['Content-Encoding']
    out=subprocess.run(['git','http-backend'],input=body,env=env,capture_output=True).stdout;head,_,rest=out.partition(b'\r\n\r\n');rows=dict(x.split(': ',1) for x in head.decode().split('\r\n'))
    if push and self.server.fail=='after':return
    self.send_response(int(rows.pop('Status','200').split()[0]))
    for k,v in rows.items():self.send_header(k,v)
    self.end_headers();self.wfile.write(rest)

class OverHttp(Git):
 """The same over the network protocol that a hosted repository uses. Plain http is allowed here only."""
 rounds=2;parallel=Threads
 def setUp(self):
    self.web=http.server.ThreadingHTTPServer(('127.0.0.1',0),Backend);self.web.fail=None;threading.Thread(target=self.web.serve_forever,daemon=True).start();self.addCleanup(self.web.server_close);self.addCleanup(self.web.shutdown)
    popen=subprocess.Popen
    def allow(a,**kw):
        if kw.get('env',{}).get('GIT_ALLOW_PROTOCOL'):kw['env'].update(GIT_ALLOW_PROTOCOL='http',NO_PROXY='127.0.0.1',no_proxy='127.0.0.1')
        return popen(a,**kw)
    self.popen=popen;self.enterContext(mock.patch.object(A.subprocess,'Popen',allow));super().setUp();self.web.root=self.d
 def url(self,repo):git('-C',repo,'config','http.receivepack','true');return f'http://127.0.0.1:{self.web.server_port}/{repo.name}'
 def test_plain_http_is_refused(self):
    """The server is there and answers; without the exception made for these tests the address is not used."""
    a=self.make();a.advance(None,H[0])
    with mock.patch.object(A.subprocess,'Popen',self.popen),mock.patch.dict(os.environ,NO_PROXY='127.0.0.1',no_proxy='127.0.0.1'):self.assertRaises(Unknown,a.read)
    self.assertEqual(a.read(),H[0])
 def test_connection_cut(self):
    a=self.make();a.advance(None,H[0])
    for fail,after in (('before',H[0]),('after',H[1])):
        self.web.fail=fail;self.assertRaises(Unknown,a.advance,H[0],H[1]);self.web.fail=None;self.assertEqual(a.read(),after)
 # These do not touch the network, or need an address without a server.
 test_surrounding_repository_is_ignored=test_arguments=test_verdict_table=None

if __name__=='__main__':unittest.main()
