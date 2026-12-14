from pathlib import Path
import tempfile,time,tkinter as tk,json
from unittest.mock import patch
from PIL import ImageGrab
import a17c_studio as U,a17c_sweep as S
from cg_contract import need
root=tk.Tk();root.geometry('1200x820+0+0');app=U.Studio(root);root.geometry('1200x820+0+0');app.tabs.select(app.sweep);app.smodels.set('diagonal');app.seps.set('1/4 1/2');app.sepoch.set('1');app.swork.set('9');root.update();app.preview();need('2 Fälle' in app.snote.get(),'PLAN_PREVIEW')
with tempfile.TemporaryDirectory() as d:
    with patch.object(U.filedialog,'askdirectory',return_value=d),patch.object(U.simpledialog,'askstring',return_value='run'),patch.object(U.messagebox,'askyesno',return_value=True):
        btn=next(b for b in app.buttons if b.cget('text')=='Experiment starten');btn.invoke()
    t=time.monotonic()+40
    while app.busy and time.monotonic()<t:root.update();time.sleep(.02)
    root.update();need(not app.busy and app.report is not None,'SWEEP_TIMEOUT');need(len(app.report['records'])==2 and all(x['outcome']=='COMPLETE' for x in app.report['records']),'REAL_SWEEP');need(len(app.stree.get_children())==2 and app.stree.winfo_ismapped() and app.stree.winfo_height()>100,'VISIBLE_TABLE')
    out=Path(d)/'report.html'
    with patch.object(U.filedialog,'asksaveasfilename',return_value=str(out)):app.export_sweep()
    need(out.exists(),'HTML_EXPORT');root.update();ImageGrab.grab(bbox=(root.winfo_rootx(),root.winfo_rooty(),root.winfo_rootx()+root.winfo_width(),root.winfo_rooty()+root.winfo_height())).save('A17c_studio.png')
    app.report=None
    with patch.object(U.filedialog,'askopenfilename',return_value=str(Path(d)/'run/report.json')):app.open_report()
    need(app.report is not None and len(app.stree.get_children())==2,'REOPEN_REPORT');root.update()
Path('A17c_UI.json').write_text(json.dumps(dict(plan_preview=True,actual_button=True,real_models=2,visible_table=True,html_export=True,historical_reopen=True),indent=2)+'\n');app.close();print('GUI: plan, actual button, 2 real cases, visible table, export, reopen PASS')
