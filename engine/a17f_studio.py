"""Offline A17f workspace console. Explicit external heads; no automatic adoption.
Tk widgets only on UI thread. One action per click, no force cancellation.
"""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import queue, threading, json
import a17f_resume as F
from cg_contract import load, need

ACTIONS=('Init workspace','Reserve case','Start case','Status','Reserve / perform next','Finalize case','Inspect completed','Discover session pin','Reconcile session','Discover workspace head','Export proof','Verify proof','Abandon case')
class Studio(tk.Tk):
    def __init__(self):
        super().__init__();self.title('Cleangine A17f · Scientific Workspace');self.geometry('1120x780');self.minsize(900,640);self.configure(bg='#102032');self.busy=False;self.q=queue.Queue();self.result=None;self.result_inputs=None
        sty=ttk.Style(self);sty.theme_use('clam');sty.configure('TFrame',background='#f4f7fa');sty.configure('TLabel',background='#f4f7fa',foreground='#172c40');sty.configure('TButton',padding=7);sty.configure('Title.TLabel',font=('TkDefaultFont',17,'bold'));sty.configure('Hint.TLabel',foreground='#476075')
        main=ttk.Frame(self,padding=16);main.pack(fill='both',expand=True);main.columnconfigure(1,weight=1);main.rowconfigure(10,weight=1)
        ttk.Label(main,text='CLEANGINE  /  SCIENTIFIC WORKSPACE',style='Title.TLabel').grid(row=0,column=0,columnspan=3,sticky='w',pady=(0,8));ttk.Label(main,text='Lokale Forschung · exakte Arithmetik · RELEASE HOLD',style='Hint.TLabel').grid(row=1,column=0,columnspan=3,sticky='w',pady=(0,10))
        self.vars={};self.controls=[]
        for i,(name,label,kind) in enumerate([('root','Workspace-Ordner','dir'),('key','Externe Schlüsseldatei','file'),('plan','Experimentplan (JSON)','file'),('head','Workspace-Head',''),('pin','Sitzungs-Pin',''),('observed','Bestätigter Authority-Head',''),('dest','Evidenz-Ziel / -Ordner','dir')],2):
            ttk.Label(main,text=label).grid(row=i,column=0,sticky='w',padx=(0,12),pady=3);v=tk.StringVar();self.vars[name]=v;e=ttk.Entry(main,textvariable=v,width=74);e.grid(row=i,column=1,sticky='ew',pady=3);self.controls.append(e)
            if kind:
                b=ttk.Button(main,text='Wählen',command=lambda n=name,k=kind:self.choose(n,k));b.grid(row=i,column=2,padx=(6,0));self.controls.append(b)
        bar=ttk.Frame(main);bar.grid(row=9,column=0,columnspan=3,sticky='ew',pady=10);self.action=tk.StringVar(value='Status');self.combo=ttk.Combobox(bar,textvariable=self.action,values=ACTIONS,state='readonly',width=28);self.combo.pack(side='left');self.go=ttk.Button(bar,text='Ausführen',command=self.run);self.go.pack(side='left',padx=8);self.copy=ttk.Button(bar,text='Neuen Pin übernehmen',command=self.adopt);self.copy.pack(side='left');self.msg=ttk.Label(bar,text='Bereit');self.msg.pack(side='right');self.controls.extend([self.combo,self.go,self.copy])
        out=ttk.Frame(main);out.grid(row=10,column=0,columnspan=3,sticky='nsew');out.rowconfigure(0,weight=1);out.columnconfigure(0,weight=1);self.text=tk.Text(out,wrap='word',bg='#102032',fg='#e5eef8',insertbackground='white',font=('TkFixedFont',10),padx=12,pady=10,state='disabled');self.text.grid(row=0,column=0,sticky='nsew');sb=ttk.Scrollbar(out,command=self.text.yview);sb.grid(row=0,column=1,sticky='ns');self.text.configure(yscrollcommand=sb.set)
        ttk.Label(main,text='Pins unabhängig sichern. Discovery zeigt nur einen Kandidaten; keine automatische Freigabe. Schliessen während eines Schritts gesperrt.',style='Hint.TLabel',wraplength=1000).grid(row=11,column=0,columnspan=3,sticky='w',pady=(8,0));self.protocol('WM_DELETE_WINDOW',self.close)
    def choose(self,n,k):
        p=filedialog.askdirectory() if k=='dir' else filedialog.askopenfilename()
        if p:self.vars[n].set(p)
    def close(self):
        if self.busy: self.msg.configure(text='Laufender Schritt – bitte nicht unterbrechen');return
        self.destroy()
    def display(self,obj):
        self.text.configure(state='normal');self.text.delete('1.0','end');self.text.insert('1.0',json.dumps(obj,indent=2,ensure_ascii=False));self.text.configure(state='disabled')
    def adopt(self):
        if self.busy or not self.result:return
        if any(self.vars[k].get()!=self.result_inputs[k] for k in ('root','key','head','pin')):
            self.msg.configure(text='Eingaben geändert – Ergebnis nicht übernommen');return
        # Discovered candidates are deliberately not adopted by this control.
        if self.result.get('scope','').startswith('OPERATOR_APPROVAL_REQUIRED'):self.msg.configure(text='Kandidaten separat prüfen und manuell eintragen');return
        if self.result.get('session_pin'):self.vars['pin'].set(self.result['session_pin'])
        if self.result.get('head'):self.vars['head'].set(self.result['head'])
        self.msg.configure(text='Übernommen – separat sichern')
    def run(self):
        if self.busy:return
        action=self.action.get()
        if action=='Abandon case' and not messagebox.askyesno('Fall aufgeben','Reservierte Ressourcen bleiben verbucht. Fall unwiderruflich im Ledger aufgeben?'):return
        a={k:v.get() for k,v in self.vars.items()};self.busy=True;self.result=None;self.result_inputs=a;self.msg.configure(text='Schritt läuft …');
        for w in self.controls:w.configure(state='disabled')
        def worker():
            try:self.q.put((True,execute(action,a)))
            except Exception as exc:self.q.put((False,{'error':type(exc).__name__,'detail':str(exc)[:250],'release':'HOLD'}))
        threading.Thread(target=worker,daemon=False).start();self.after(40,self.poll)
    def poll(self):
        try:ok,obj=self.q.get_nowait()
        except queue.Empty:self.after(40,self.poll);return
        self.busy=False;self.result=obj if ok else None;self.display(obj);self.msg.configure(text=(obj.get('next','Schritt abgeschlossen') if ok else 'HOLD – prüfen'));
        for w in self.controls:w.configure(state='readonly' if w is self.combo else 'normal')

def execute(action,a):
    if action=='Verify proof':return F.Evidence.verify(Path(a['dest']),a['head'])
    root=Path(a['root']);key=Path(a['key']);need(not key.resolve().is_relative_to(root.resolve()),'EXTERNAL_KEY_REQUIRED');k=F.D.S.key_read(key);h=a['head'];p=a['pin']
    if action=='Init workspace':return F.W.init(root,k,load(F.D.S.B.regular_read(Path(a['plan']),65536)))
    if action=='Reserve case':return F.W.reserve(root,k,h)
    if action=='Start case':return F.start(root,k,h)
    if action=='Status':return F.status(root,k,h,p) if p else F.W.inspect(root,k,h)
    if action=='Reserve / perform next':return F.step(root,k,h,p,F.status(root,k,h,p)['next'])
    if action=='Finalize case':return F.finalize(root,k,h,p)
    if action=='Inspect completed':return F.Transfer.inspect_workspace(root,k,h)
    if action=='Discover session pin':return F.recovery_candidate(root,k,h,p)
    if action=='Reconcile session':return F.reconcile(root,k,h,p,a['observed'])
    if action=='Discover workspace head':return F.workspace_recovery_candidate(root,k,h)
    if action=='Export proof':return F.Evidence.export(root,k,h,Path(a['dest']))
    if action=='Abandon case':return F.W.abandon(root,k,h)
    raise ValueError('UNKNOWN_ACTION')
if __name__=='__main__':Studio().mainloop()
