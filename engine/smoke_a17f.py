"""Real Tk widget workflow with synthetic models, no mocked engine."""
import tempfile,time,json,subprocess
from pathlib import Path
import a17f_studio as U
from cg_contract import canonical
import a17f_resume as F

def smoke():
 with tempfile.TemporaryDirectory() as t:
  t=Path(t);root=t/'workspace';key=t/'key';F.D.S.keygen(key);plan=t/'plan.json';plan.write_bytes(canonical(F.S.plan([('Diagonal',F.B.template('diagonal'))],['1/2'],1,9)));dest=t/'proof';u=U.Studio();u.update();u.vars['root'].set(str(root));u.vars['key'].set(str(key));u.vars['plan'].set(str(plan));u.vars['dest'].set(str(dest));n=0
  def act(a,adopt=True):
   nonlocal n
   u.action.set(a);u.go.invoke();end=time.monotonic()+60
   while u.busy and time.monotonic()<end:u.update();time.sleep(.01)
   if u.busy or u.result is None:raise RuntimeError(u.text.get('1.0','end'))
   r=u.result
   if adopt:u.copy.invoke()
   u.update();n+=1;return r
  act('Init workspace');act('Reserve case');act('Start case')
  for _ in range(4):act('Reserve / perform next')
  if u.result['next']!='FINALIZE':raise RuntimeError('not finalized')
  r=act('Finalize case');h=r['head'];u.vars['pin'].set('');r=act('Inspect completed',False)
  if len(r['result']['rows'])!=1:raise RuntimeError('missing row')
  # Verify the actual result widget has visible dimensions, not just data.
  if u.text.winfo_width()<400 or u.text.winfo_height()<120:raise RuntimeError('output not visible')
  from PIL import ImageGrab;ImageGrab.grab().save('A17f_studio.png')
  e=act('Export proof',False);u.vars['head'].set(e['digest']);v=act('Verify proof',False)
  if v['derived']!=e['derived']:raise RuntimeError('proof mismatch')
  u.vars['head'].set(h);u.destroy();print(json.dumps({'widget_actions':n,'proof_replay':'PASS','visible_output':True,'scope':'Linux Xvfb real Tk; supplied local paths'}))
if __name__=='__main__':smoke()
