"""What is wrong in the delivered stage A17g3, shown with its frozen code, and the same course with A17g3b (docs/ADR-003, rule 2).

Each test runs one course twice. The first answer is that of A17g3 and documents a defect; the frozen files must keep giving it.
"""
import json,os,shutil,tempfile,threading,unittest
from pathlib import Path
from unittest import mock
import test_a17g3 as Old
import test_a17g3b as New
from cg_contract import Invalid

def setUpModule():
    for m in (Old,New):m.setUpModule()
def answer(f,*a):
    """The name of the refusal, or 'DONE'. A wrong anchor can also end in an error of the system."""
    try:f(*a)
    except Invalid as e:return str(e)
    except OSError as e:return type(e).__name__
    return 'DONE'
def head_line(m,h):return ('cg-a17g3b' if m is New else 'cg-a17g3')+f'-anchor-v1 {h} '+'0'*32

class Erratum(unittest.TestCase):
 def both(self,course):return [course(m) for m in (Old,New)]
 def world(self,m,**kw):
    w=m.World(**kw);self.enterContext(w.counting());w.watch=False;w.create();return w
 def on_git(self,m,form='sha1'):
    d=Path(tempfile.mkdtemp(dir=New.BASE));repo=New.Net.server(d,form=form);return d,repo,m.GitAnchor('file://'+str(repo),'anchor')
 def test_an_old_head_pushed_on_top_lets_a_case_begin_twice(self):
    """Without force and without a key. The server keeps its history as asked, and a copy from before the case counts again."""
    def course(m):
        d,repo,anchor=self.on_git(m);w=self.world(m,anchor=anchor);old=w.activate(m.TWO)['head'];copies=[(x,w.dir/('copy-'+x.name)) for x in (w.root,w.dest(m.TWO))]
        for x,y in copies:shutil.copytree(x,y)
        w.run(m.TWO);New.Net.plain_push(d,repo,'anchor',head_line(m,old))
        for x,y in copies:shutil.rmtree(x);y.rename(x)
        return answer(w.run,m.TWO),len(w.starts),len(set(w.starts))
    self.assertEqual(self.both(course),[('DONE',2,1),('ANCHOR_REPEATS_A_HEAD',1,1)])
 def test_a_late_result_replaces_what_another_client_did(self):
    def course(m):
        w=self.world(m);w.activate(m.TWO);d=w.dest(m.TWO);shutil.copytree(d,w.dir/'copy');work=w.work;seen=[]
        def interrupted(plan,folder,stop):
            work(plan,folder,stop)
            if seen:return
            seen.append(None);d.rename(w.dir/'gone');(w.dir/'copy').rename(d);w.forfeit_case(m.TWO);w.run(m.TWO);seen.append(w.head(m.TWO))
        with mock.patch.object(m.W.S,'run',interrupted):got=answer(w.run,m.TWO)
        return got,w.head(m.TWO)==seen[1],[e['status'] for e in json.loads((d/'workspace.json').read_bytes())['state']['events']]
    self.assertEqual(self.both(course),[('DONE',False,['COMPLETE']),('WORKSPACE_REPLACED',True,['ABANDONED','COMPLETE'])])
 def test_a_start_is_spent_although_told_to_stop_before(self):
    def course(m):
        w=self.world(m);w.activate(m.ONE);stop=threading.Event();stop.set();got=answer(lambda:m.P.run_case(*w.base(),m.ONE['digest'],m.DK,w.head(m.ONE),stop));return got!='DONE',w.status()['activations'][0]['started']
    self.assertEqual([x[1] for x in self.both(course)],[1,0])
 def test_a_destination_without_hard_links_spends_the_decision(self):
    def course(m):
        w=self.world(m);far=w.dir/'far';far.mkdir();link=os.link
        def f(x,y,**kw):
            if Path(y).is_relative_to(far):raise PermissionError('links')
            return link(x,y,**kw)
        with mock.patch.object(os,'link',f):got=answer(w.activate,m.ONE,far/'ws')
        return got,w.status()['sequence'],answer(w.activate,m.ONE)
    self.assertEqual(self.both(course),[('PermissionError',1,'DECISION_ALREADY_USED'),('DESTINATION_WITHOUT_LINKS',0,'DONE')])
 def test_the_object_format_of_git_decides(self):
    """An existing project where git makes new repositories with SHA-256 by default, and a server that uses SHA-256."""
    def course(m):
        _,_,anchor=self.on_git(m);w=self.world(m,anchor=anchor)
        with mock.patch.dict(os.environ,GIT_DEFAULT_HASH='sha256'):got=answer(w.status)
        return got,answer(self.on_git(m,'sha256')[2].advance,None,'1'*64)
    self.assertEqual(self.both(course),[('ANCHOR_UNREACHABLE','ANCHOR_NO_ANSWER'),('DONE','DONE')])
 def test_a_step_to_the_same_head_ends_the_project(self):
    """A17g3 accepts it. Its own reader does not mind; the rule that closes the first defect here would."""
    def course(m):_,_,a=self.on_git(m);a.advance(None,'1'*64);return answer(a.advance,'1'*64,'1'*64)
    self.assertEqual(self.both(course),[('DONE'),('ANCHOR_REPEATS_A_HEAD')])

class Apart(unittest.TestCase):
 def test_neither_stage_reads_the_other(self):
    """A project of A17g3 is not continued by A17g3b, nor the other way round: other code, other rules, another anchor line."""
    for m,o in ((Old,New),(New,Old)):
        w=m.World()
        with w.counting():w.create()
        with self.assertRaises(Invalid):o.P.status(w.root,m.K,o.LocalAnchor(w.anchor.path))
        s=json.loads((w.root/'project.json').read_bytes())['state'];self.assertNotEqual(m.P.mac(m.K,s),o.P.mac(m.K,s))
        d=Path(tempfile.mkdtemp(dir=New.BASE));url='file://'+str(New.Net.server(d));m.GitAnchor(url,'anchor').advance(None,'1'*64)
        with self.assertRaisesRegex(Invalid,'^ANCHOR_CONTENT$'):o.GitAnchor(url,'anchor').read()

if __name__=='__main__':unittest.main()
