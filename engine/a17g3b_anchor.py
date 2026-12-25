"""A17g3b: the register that only moves forward, changed by compare-and-swap (docs/ADR-006).

An anchor holds the head of the current project ledger and nothing else.
  read()             the anchored head, or None if there is none yet
  advance(old,new)   True: this call moved the anchor from old to new. False: it did not, and will not.
  Unknown            no answer. The anchor may have moved, or may still move. Only read() can tell.
Every other Invalid raised by advance means that this call had not moved the anchor when it was last looked at.
"""
import contextlib, os, re, secrets, shutil, signal, subprocess, tempfile
from pathlib import Path
from urllib.parse import urlsplit
import a17d_workspace as W
from cg_contract import Invalid, canonical, integer, keys, load, need, sha
D=W.D

class Unknown(Invalid):pass

class LocalAnchor:
    """A file on this machine. Orders parallel clients and survives a crash. Whoever restores this file
    together with the ledger restores the past, and nothing here notices it."""
    kind='LOCAL_FILE'; protection='NO_ROLLBACK_PROTECTION'

    def __init__(self,path):self.path=W.path(path)

    def identity(self):return dict(kind=self.kind,protection=self.protection,location=sha(str(self.path).encode()))

    def read(self):
        if not os.path.lexists(self.path):return None
        o=load(D.S.B.regular_read(self.path,4096),4096);keys(o,'schema head');need(o['schema']=='cg-a17g3b-local-anchor-v1','ANCHOR_CONTENT')
        return D.S.B.pin(o['head'])

    def advance(self,old,new):
        D.S.B.pin(new)
        with D.A9.lock(self.path):
            if self.read()!=old:return False
            need(new!=old,'ANCHOR_REPEATS_A_HEAD')                          # that would be no move; the file knows no older heads
            try:D.A9.atomic(self.path,canonical(dict(schema='cg-a17g3b-local-anchor-v1',head=new)))
            except Exception as e:raise Unknown('ANCHOR_NO_ANSWER') from e
            return True

class GitAnchor:
    """A branch of a git repository on another machine, one commit per head, the head in the message.

    The push names the exact commit it replaces (--force-with-lease=ref:commit). A plain push would not do: it
    also succeeds when the branch stands at any earlier ancestor. The exit code would not do either: a push of a
    commit that is already there reports success ("up to date"), whatever predecessor was named. So every commit
    is unique, and only the status of the ref in the porcelain output counts. And that status proves a win only, never a
    loss: over a connection that breaks, git sends the push again by itself, and the second one is refused because of
    the first. After a refusal the history of the branch decides.

    The whole history is read each time, not only the tip: whoever may push can put a commit with an old head on top, without
    force and without a key, and a restored copy would match the tip. So the history has to be one chain of heads, none twice.
    A branch that fails this stays unusable. Only the clients of the project should have the right to push.

    The rest of the protection is that of the server. It must refuse forced updates and the deletion of the branch, and its
    storage must not be restored together with the ledger. This class cannot check either.
    """
    kind='GIT_BRANCH'; protection='AS_FAR_AS_THE_SERVER_KEEPS_ITS_HISTORY'
    # One commit as rev-list shows it: its name, at most one parent, the message.
    FORMAT=re.compile(r'\n?commit ([0-9a-f]{40}|[0-9a-f]{64})\n(?:[0-9a-f]{40}|[0-9a-f]{64})?\ncg-a17g3b-anchor-v1 ([0-9a-f]{64}) [0-9a-f]{32}\n*')
    HASHES={40:'sha1',64:'sha256'}                                          # the length of a name tells the object format
    # Variables that point git to another repository or to another history. The rest stays: proxies, certificates, ssh, credentials.
    LOCATION=('GIT_DIR','GIT_WORK_TREE','GIT_INDEX_FILE','GIT_OBJECT_DIRECTORY','GIT_ALTERNATE_OBJECT_DIRECTORIES','GIT_COMMON_DIR','GIT_NAMESPACE',
              'GIT_SHALLOW_FILE','GIT_GRAFT_FILE','GIT_REPLACE_REF_BASE','GIT_PREFIX','GIT_IMPLICIT_WORK_TREE')

    def __init__(self,url,branch,seconds=60):
        need(type(url) is str and 1<=len(url)<=500 and url.isprintable() and ' ' not in url and not url.startswith('-') and '::' not in url,'ANCHOR_URL')
        if '://' in url:u=urlsplit(url);need(not u.query and not u.fragment,'ANCHOR_URL');need(u.password is None and (u.username is None or u.scheme=='ssh'),'ANCHOR_URL_HOLDS_CREDENTIALS')
        need(type(branch) is str and len(branch)<=100 and re.fullmatch(r'[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*',branch) is not None and not branch.startswith('-'),'ANCHOR_BRANCH')
        self.url=url;self.ref='refs/heads/'+branch;self.seconds=integer(seconds,1,600)

    def identity(self):return dict(kind=self.kind,protection=self.protection,location=sha(canonical([self.url,self.ref])))

    def git(self,repo,*args):
        """(exit code, output). Unknown after the time limit: a push may have arrived."""
        env={k:v for k,v in os.environ.items() if k not in self.LOCATION};who='cleangine-anchor'
        env.update(LC_ALL='C',GIT_TERMINAL_PROMPT='0',GIT_ALLOW_PROTOCOL='file:https:ssh',GIT_AUTHOR_NAME=who,GIT_AUTHOR_EMAIL='anchor@invalid',GIT_COMMITTER_NAME=who,GIT_COMMITTER_EMAIL='anchor@invalid')
        settings=('core.hooksPath=/dev/null','push.negotiate=false','push.followTags=false','push.gpgSign=false','push.recurseSubmodules=no','gc.auto=0')
        try:p=subprocess.Popen(['git','--git-dir',str(repo),*(x for s in settings for x in ('-c',s)),*args],env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True)
        except OSError as e:raise Invalid('GIT_NOT_AVAILABLE') from e
        try:out,_=p.communicate(timeout=self.seconds)
        except subprocess.TimeoutExpired as e:raise Unknown('ANCHOR_NO_ANSWER') from e
        finally:
            if p.returncode is None:
                try:os.killpg(p.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                p.communicate()
        return p.returncode,out.decode('utf-8','replace')

    def local(self,repo,*args):
        code,out=self.git(repo,*args);need(code==0,'GIT_LOCAL_STEP');return out

    def fetch(self,repo):
        """[(commit, head)] at the server, the newest first; [] without a branch. An unreachable server is Unknown, never "no branch"."""
        code,out=self.git(repo,'ls-remote','--exit-code','--refs',self.url,self.ref)
        if code not in (0,2):raise Unknown('ANCHOR_UNREACHABLE')
        names=[x.split('\t')[-1] for x in out.splitlines()]                 # also those that only end like this one: git would push
        need(names in ([],[self.ref]),'ANCHOR_BRANCH_AMBIGUOUS')            # to such a branch, or to neither
        if not names:return []
        self.fit(repo,out);code,_=self.git(repo,'fetch','--quiet','--no-tags',self.url,self.ref)
        if code!=0:raise Unknown('ANCHOR_UNREACHABLE')
        rows=[self.FORMAT.fullmatch(x) for x in self.local(repo,'rev-list','--encoding=UTF-8','--format=%P%n%B%x00','FETCH_HEAD').split('\0')[:-1]]
        need(rows and all(rows),'ANCHOR_CONTENT');rows=[m.groups() for m in rows];need(len({h for _,h in rows})==len(rows),'ANCHOR_REPEATS_A_HEAD');return rows

    @contextlib.contextmanager
    def scratch(self):
        """An empty repository. SHA-1 by name, because the default of git can be changed; fit makes it anew if the server differs."""
        with tempfile.TemporaryDirectory(prefix='cg-anchor-',ignore_cleanup_errors=True) as d:repo=os.path.join(d,'repo');self.make(repo,'sha1');yield repo

    def make(self,repo,form):self.local(repo,'init','--quiet','--bare','--object-format='+form)

    def fit(self,repo,listing):
        """The scratch repository in the object format of the server, told from the first name it lists. git moves nothing
        between SHA-1 and SHA-256."""
        form=self.HASHES.get(len(listing.split('\t')[0]));need(form is not None,'ANCHOR_OBJECT_FORMAT')
        if self.local(repo,'rev-parse','--show-object-format').strip()!=form:shutil.rmtree(repo);self.make(repo,form)

    def fit_without_branch(self,repo):
        """Before the first push there is no name to tell the format from. Another branch will do. An empty repository is
        cloned: the clone takes over the format."""
        code,out=self.git(repo,'ls-remote',self.url)
        if code!=0:raise Unknown('ANCHOR_UNREACHABLE')
        if out:return self.fit(repo,out)
        clone=repo+'-empty';code,_=self.git(repo,'clone','--quiet','--bare',self.url,clone)
        if code!=0:raise Unknown('ANCHOR_UNREACHABLE')
        form=self.local(clone,'rev-parse','--show-object-format').strip();shutil.rmtree(repo);self.make(repo,form)

    def history(self):
        """All heads, oldest first, from a single consistent fetch."""
        with self.scratch() as d:
            return tuple(head for _,head in reversed(self.fetch(d)))

    def read(self):
        heads=self.history()
        return heads[-1] if heads else None

    def advance(self,old,new):
        D.S.B.pin(new)
        with self.scratch() as d:
            rows=self.fetch(d)
            before,head=(rows or [(None,None)])[0]
            if head!=old:return False
            # Preserve the stale-writer result before checking a new value.
            # A successful write must never invalidate the next read.
            need(all(previous!=new for _,previous in rows),'ANCHOR_REPEATS_A_HEAD')
            if not rows:self.fit_without_branch(d)
            tree=self.local(d,'hash-object','-t','tree','-w','/dev/null').strip()
            commit=self.local(d,'commit-tree',tree,*(('-p',before) if before else ()),'-m',f'cg-a17g3b-anchor-v1 {new} {secrets.token_hex(16)}').strip()
            return self.verdict(*self.push(d,commit,before),commit) or self.arrived(d,commit,before)

    def push(self,repo,commit,before):return self.git(repo,'push','--porcelain',f'--force-with-lease={self.ref}:{before or ""}',self.url,f'{commit}:{self.ref}')

    def verdict(self,code,out,commit):
        """What the status line of the ref says. True: moved. False: refused, by this client or by the server, which is
        not yet a proof (see arrived). Anything that is not understood is no answer."""
        rows=[x.split('\t') for x in out.splitlines() if '\t' in x];rows=[x for x in rows if len(x)==3 and x[1]==f'{commit}:{self.ref}']
        if len(rows)!=1:raise Unknown('ANCHOR_NO_ANSWER')
        flag,_,text=rows[0]
        if code==0 and flag in (' ','*'):return True
        if flag=='!' and text.startswith(('[rejected]','[remote rejected]')):return False
        raise Unknown('ANCHOR_NO_ANSWER')

    def arrived(self,repo,commit,before):
        """After a refusal: did the branch take this commit all the same? No other call makes the same commit. If it is in
        the history, this call moved the anchor, also if others have moved on since. If the history went on from before
        without it, it never was there and never will be, because the push names before. Anything else proves nothing."""
        try:seen=[c for c,_ in self.fetch(repo)]
        except Invalid as e:raise Unknown('ANCHOR_NO_ANSWER') from e
        if commit in seen:return True
        need((seen or [None])[0]!=before,'ANCHOR_REFUSED_BY_SERVER')                       # it still stands there: the server forbids it
        if before not in (None,*seen):raise Unknown('ANCHOR_NO_ANSWER')
        return False
