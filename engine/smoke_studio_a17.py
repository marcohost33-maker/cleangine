"""Real Tk/X11 UI smoke test; dialogs patched to choose temporary local files only."""
import tempfile,time,json
from pathlib import Path
from unittest.mock import patch
import tkinter as tk
from a17_studio import Studio
from a17_studio_core import validate_partition,canonical,sha
from PIL import ImageGrab
ROOT=Path(__file__).resolve().parent

def check(v,why):
    if not v:raise RuntimeError(why)
def pump(app,root,seconds=45):
    deadline=time.monotonic()+seconds;ticks=0
    while app.busy and time.monotonic()<deadline:root.update();ticks+=1;time.sleep(.01)
    root.update();check(not app.busy,'UI_TIMEOUT');check(not app.status_text.get().startswith('HOLD ·'),'UI_FAILED '+app.status_text.get());return ticks

def run():
    with tempfile.TemporaryDirectory() as d:
        d=Path(d);root=tk.Tk();app=Studio(root);root.update();app.tabs.select(app.modeltab);root.update();ImageGrab.grab().save(ROOT/'A17_matrix_editor.png')
        with patch('a17_studio.filedialog.askdirectory',return_value=str(d)),patch('a17_studio.simpledialog.askstring',return_value='run'):app.create()
        t0=pump(app,root);check(app.session is not None,'NO_SESSION');app.tabs.select(app.modeltab);root.update();app.compute();t1=pump(app,root);check(app.current is not None,'NO_PARTITION');first=app.current;check(app.metric.get()=='Flächenintervall  [9/2; 36]','INTERVAL');check(len(app.tree.get_children())==len(first['data']['cells']),'TREE');app.tree.selection_set(app.tree.get_children()[0]);root.update();check(bool(app.selected.get()),'CELL_SELECTION');app.compute();t2=pump(app,root);check(app.current is not None,'NO_SECOND_PARTITION');r=app.current;check(r['data']['area']['interval']==['45/4','36'],'INTERVAL_2');root.update();ImageGrab.grab().save(ROOT/'A17_result.png')
        with patch('a17_studio.filedialog.asksaveasfilename',return_value=str(ROOT/'A17_Companion_Ergebnis.html')):app.export()
        check((ROOT/'A17_Companion_Ergebnis.html').exists(),'HTML_EXPORT');(ROOT/'A17_demo_result.json').write_bytes(canonical({'claim':app.session.claim,'response':r}));app.tabs.select(app.runtab);root.update();ImageGrab.grab().save(ROOT/'A17_resources.png')
        with patch('a17_studio.filedialog.asksaveasfilename',return_value=str(d/'backup.sqlite')):app.backup()
        t3=pump(app,root);check((d/'backup.sqlite').exists(),'BACKUP');dg=sha((d/'backup.sqlite').read_bytes());
        with patch('a17_studio.filedialog.askopenfilename',return_value=str(d/'backup.sqlite')),patch('a17_studio.simpledialog.askstring',return_value=dg),patch('a17_studio.filedialog.asksaveasfilename',return_value=str(d/'restore.sqlite')),patch('a17_studio.messagebox.askyesno',return_value=True):app.restore()
        t4=pump(app,root);check((d/'restore.sqlite').exists(),'RESTORE');check(app.session.status()['register']['generation']==1,'GENERATION');app.query();t5=pump(app,root);check(app.current['data']==r['data'],'RECOVERED_DATA');pin=app.session.pin;app.close();
        return {'ui':'TK_X11_REAL_WIDGETS_DIALOG_SELECTIONS_PATCHED','checks':['create','compute1','compute2','cell_selection','html_export','backup','activate','query_after_restore'],'interval':r['data']['area']['interval'],'unknown_fraction':r['data']['area']['unknown_fraction'],'event_loop_polls':[t0,t1,t2,t3,t4,t5],'release':'HOLD'}
if __name__=='__main__':
    z=run();(ROOT/'A17_ui_smoke.json').write_text(json.dumps(z,indent=2)+'\n');print(json.dumps(z))
