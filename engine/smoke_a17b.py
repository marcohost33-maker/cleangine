"""Real Tk test, local paths, dialog selections patched. Screenshots are actual UI."""
import tkinter as tk
import tempfile,time,json
from pathlib import Path
from unittest.mock import patch
from PIL import ImageGrab
from a17b_studio import Studio
from a17b_core import canonical,sha
ROOT=Path(__file__).resolve().parent

def check(v,why):
    if not v:raise RuntimeError(why)
def pump(a,r):
    t=time.monotonic()+40
    while a.busy and time.monotonic()<t:r.update();time.sleep(.01)
    r.update();check(not a.busy,'UI_TIMEOUT');check(not a.status_text.get().startswith('HOLD ·'),'UI '+a.status_text.get())
def main():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d);r=tk.Tk();a=Studio(r);r.geometry('980x680');r.update();check(a.model_scroll.bbox('all') is not None,'EDITOR_SCROLL');a.model_scroll.yview_moveto(1);a.control_scroll.yview_moveto(1);r.update();check(a.model_scroll.yview()[1]>.999 and a.control_scroll.yview()[1]>.999,'SCROLL_END');ImageGrab.grab().save(ROOT/'A17b_compact_editor.png');a.model_scroll.yview_moveto(0);a.control_scroll.yview_moveto(0);r.update()
        with patch('a17b_studio.filedialog.askdirectory',return_value=d),patch('a17b_studio.simpledialog.askstring',return_value='run'):a.create()
        pump(a,r);a.compute();a.request_stop();pump(a,r);check(a.outcome in ('STOPPED_BEFORE_COMPUTE','STOPPED_AFTER_COMMIT'),'STOP');out=a.outcome
        if out=='STOPPED_BEFORE_COMPUTE':a.compute();pump(a,r)
        else:a.query();pump(a,r)
        check(a.current['data']['area']['interval']==['9/2','36'],'INTERVAL');a.compute();pump(a,r);check(a.current['data']['area']['interval']==['45/4','36'],'INTERVAL2');q=a.current;check(a.plot is not None,'PLOT_CACHE');r.geometry('1240x850');r.update();check(a.tree.winfo_ismapped() and bool(a.tree.bbox(a.tree.get_children()[0])),'VISIBLE_TREE');a.tree.selection_set(a.tree.get_children()[0]);r.update();check(bool(a.selected.get()),'VISIBLE_SELECTION');ImageGrab.grab().save(ROOT/'A17b_result.png')
        with patch('a17b_studio.filedialog.asksaveasfilename',return_value=str(ROOT/'A17b_Companion_Ergebnis.html')):a.export()
        check((ROOT/'A17b_Companion_Ergebnis.html').exists(),'EXPORT')
        with patch('a17b_studio.filedialog.asksaveasfilename',return_value=str(p/'backup.sqlite')):a.backup()
        pump(a,r);digest=sha((p/'backup.sqlite').read_bytes());pin=a.session.pin;folder=a.session.folder;Path(a.session.status()['register']['active']).unlink();a.close()
        r=tk.Tk();a=Studio(r)
        with patch('a17b_studio.filedialog.askdirectory',return_value=str(folder)),patch('a17b_studio.simpledialog.askstring',return_value=pin):a.attach()
        pump(a,r);check(a.session.recovery_only,'RECOVERY_ONLY');a.refresh();pump(a,r);r.update();ImageGrab.grab().save(ROOT/'A17b_recovery.png')
        with patch('a17b_studio.filedialog.askopenfilename',return_value=str(p/'backup.sqlite')),patch('a17b_studio.simpledialog.askstring',return_value=digest),patch('a17b_studio.filedialog.asksaveasfilename',return_value=str(p/'restore.sqlite')),patch('a17b_studio.messagebox.askyesno',return_value=True):a.restore()
        pump(a,r);a.query();pump(a,r);check(a.current['data']==q['data'],'RECOVERED');a.close();return dict(stop=out,interval=q['data']['area']['interval'],checks=['create','stop','query_or_compute','second_compute','cached_plot','export','backup','missing_authority_attach','recovery_status','activate','query_after_restore'],release='HOLD')
if __name__=='__main__':
    o=main();(ROOT/'A17b_UI.json').write_text(json.dumps(o,indent=2)+'\n');print(o)
