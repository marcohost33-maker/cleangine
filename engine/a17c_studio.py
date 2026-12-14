"""A17b Studio plus a sequential scientific experiment tab."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
import a17b_studio as U
import a17c_sweep as S
import a17c_report as R
from cg_contract import load
class Studio(U.Studio):
    def __init__(self,root):
        super().__init__(root);root.title('Cleangine Studio A17c · Scientific Modeling');self.report=None
        for panel in root.winfo_children():
            for widget in panel.winfo_children():
                if isinstance(widget,ttk.Label) and widget.cget('text')=='Cleangine Studio  /  A17b':widget.configure(text='Cleangine Studio  /  A17c')
        self.sweep=ttk.Frame(self.tabs,padding=14);self.tabs.add(self.sweep,text='04  Experiment & Vergleich');self.build_sweep()
    def build_sweep(self):
        p=self.sweep;ttk.Label(p,text='Scientific Modeling · A17c',style='Metric.TLabel').pack(anchor='w');ttk.Label(p,text='Unabhängige Modellbudgets · exakte Epsilon-Schachtelung · historische Nachweise',style='Small.TLabel').pack(anchor='w',pady=(0,8))
        f=ttk.Frame(p);f.pack(fill='x');self.smodels=tk.StringVar(value='diagonal jordan companion-4');self.seps=tk.StringVar(value='1/4 1/2 1');self.sepoch=tk.StringVar(value='1');self.swork=tk.StringVar(value='17');self.entry(f,'Vorlagen (Leerzeichen)',self.smodels,0,width=42);self.entry(f,'Epsilon-Werte (Brüche)',self.seps,1,width=42);self.entry(f,'Epochen je Fall (1–3)',self.sepoch,2);self.entry(f,'Zellprüfungen (1–129)',self.swork,3);f.columnconfigure(1,weight=1)
        self.seditor=tk.BooleanVar(value=False);ttk.Checkbutton(f,text='Statt Vorlagen: aktuelles Editormodell verwenden',variable=self.seditor).grid(row=4,columnspan=2,sticky='w',pady=4)
        b=ttk.Frame(p);b.pack(fill='x',pady=8);self.btn(b,'Plan prüfen',self.preview).pack(side='left');self.btn(b,'Experiment starten',self.start_sweep).pack(side='left',padx=6);self.btn(b,'Historischen Report öffnen',self.open_report).pack(side='left',padx=6);self.btn(b,'HTML exportieren',self.export_sweep).pack(side='left')
        self.snote=tk.StringVar(value='Max. 12 Fälle. Sequenziell, Stopp an Epochengrenze. Keine automatische Wiederaufnahme.');ttk.Label(p,textvariable=self.snote,wraplength=850,style='Small.TLabel').pack(anchor='w',pady=4)
        t=ttk.Frame(p);t.pack(fill='both',expand=True);self.stree=ttk.Treeview(t,columns=('state','raw','derived','gain'),show='tree headings',height=10);self.stree.heading('#0',text='Modell');self.stree.column('#0',width=230);self.stree.heading('state',text='Status');self.stree.heading('raw',text='Original [L; U]');self.stree.heading('derived',text='Abgeleitet [L; U]');self.stree.heading('gain',text='Gewinn');self.stree.column('state',width=100);self.stree.column('raw',width=120);self.stree.column('derived',width=135);self.stree.column('gain',width=70);self.stree.pack(side='left',fill='both',expand=True);sb=ttk.Scrollbar(t,orient='vertical',command=self.stree.yview);sb.pack(side='right',fill='y');self.stree.configure(yscrollcommand=sb.set)
    def get_plan(self):
        names=self.smodels.get().split();models=[('Editor',self.get_model())] if self.seditor.get() else [(n,S.B.template(n)) for n in names];return S.plan(models,self.seps.get().split(),int(self.sepoch.get()),int(self.swork.get()))
    def preview(self):
        try:p=self.get_plan();self.snote.set(f'{len(p["cases"])} Fälle · geplante Reservierung: {p["total"]} · kein globales Supervisor-Budget')
        except Exception as e:messagebox.showerror('Plan ungültig',str(e))
    def start_sweep(self):
        try:p=self.get_plan()
        except Exception as e:messagebox.showerror('Plan ungültig',str(e));return
        d=filedialog.askdirectory(title='Übergeordneten Experimentordner wählen')
        if not d:return
        n=simpledialog.askstring('Experiment','Neuer Ordnername:',initialvalue='cg-experiment')
        if not n:return
        if Path(n).name!=n or n in ('.','..'):messagebox.showerror('Ordner','Einfacher Ordnername erforderlich');return
        if not messagebox.askyesno('Experiment starten?',f'{len(p["cases"])} Fälle, reservierte Obergrenze:\n{p["total"]}\nUnabhängige Sitzungen; Pins separat sichern.'):return
        self.report=None;self.start('Experiment läuft',lambda:S.run(p,Path(d)/n,self.stop),self.show_report)
        if self.busy:self.stop_button.configure(state='normal')
    def show_report(self,r):
        S.validate_report(r);self.report=r;self.stree.delete(*self.stree.get_children());by={x['id']:x for x in r['comparison']['rows']};rs={x['id']:x for x in r['records']}
        for c in r['plan']['cases']:
            x=by.get(c['id']);v=rs.get(c['id']);self.stree.insert('','end',text=c['label'],values=(v['outcome'] if v else 'OFFEN','; '.join(x['raw']) if x else '—','; '.join(x['derived']) if x else '—',x['gain'] if x else '—'))
        self.snote.set(f'{len(rs)} / {len(r["plan"]["cases"])} gestartet · abgeleitete Schranken, kein frischer Replay · Report {r["report_sha256"][:16]}… · HOLD');self.tabs.select(self.sweep)
        def note():
            if not self.busy and self.report is r:self.status_text.set('Experimentstatus: '+('vollständig' if len(rs)==len(r['plan']['cases']) and all(v['outcome']=='COMPLETE' for v in rs.values()) else 'unvollständig / HOLD')+' · Fall-Pins im Report separat sichern · RELEASE HOLD')
        self.root.after_idle(note)
    def open_report(self):
        p=filedialog.askopenfilename(filetypes=[('JSON','*.json')])
        if not p:return
        try:self.show_report(load(S.B.D.S.B.regular_read(p,S.MAX_REPORT),S.MAX_REPORT))
        except Exception as e:messagebox.showerror('Report ungültig',str(e))
    def export_sweep(self):
        if self.report is None:return
        p=filedialog.asksaveasfilename(defaultextension='.html')
        if p:
            try:S.B.publish_new(p,R.render(self.report).encode())
            except Exception as e:messagebox.showerror('Export',str(e))
if __name__=='__main__':
    root=tk.Tk();Studio(root);root.mainloop()
