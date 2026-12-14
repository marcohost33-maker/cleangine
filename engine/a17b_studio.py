"""Cleangine Studio A17: local Tk desktop frontend. No listening sockets."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
import queue,threading,time
from a17b_core import *
BG='#132131';PANEL='#1e3043';FG='#e9f0f7';MUTED='#b9c9d8';ACCENT='#76c7b4';COL={'INSIDE':'#247c68','OUTSIDE':'#38668f','UNKNOWN':'#a2a9b3'}
class Studio:
    def __init__(self,root):
        self.root=root;self.session=None;self.busy=False;self.jobs=queue.Queue();self.buttons=[];self.current=None;self.closed=False;self.stop=threading.Event();self.plot=None;self.outcome=None
        root.title('Cleangine Studio A17b — Offline Assurance');root.geometry('1240x850');root.minsize(980,680);root.configure(bg=BG);root.protocol('WM_DELETE_WINDOW',self.close)
        st=ttk.Style(root);st.theme_use('clam');st.configure('.',background=BG,foreground=FG,font=('DejaVu Sans',10));st.configure('TFrame',background=BG);st.configure('TLabel',background=BG,foreground=FG);st.configure('TButton',padding=7,background='#324b61',foreground=FG);st.map('TButton',background=[('active','#456780'),('disabled','#263747')],foreground=[('disabled','#8596a6')]);st.configure('TEntry',fieldbackground=PANEL,foreground=FG,insertcolor=FG);st.configure('TCombobox',fieldbackground=PANEL,foreground=FG);st.map('TCombobox',fieldbackground=[('readonly',PANEL)],foreground=[('readonly',FG)]);st.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=FG,rowheight=25);st.configure('Treeview.Heading',background='#30475b',foreground=FG);st.configure('TNotebook',background=BG);st.configure('TNotebook.Tab',padding=(12,8),background=PANEL,foreground=FG);st.map('TNotebook.Tab',background=[('selected','#426179')]);st.configure('Title.TLabel',font=('DejaVu Sans',23,'bold'));st.configure('Metric.TLabel',font=('DejaVu Sans',22,'bold'),foreground=ACCENT);st.configure('Small.TLabel',foreground=MUTED,font=('DejaVu Sans',9))
        header=ttk.Frame(root,padding=(18,12));header.pack(fill='x');ttk.Label(header,text='Cleangine Studio  /  A17b',style='Title.TLabel').pack(side='left');ttk.Label(header,text='LOKAL  ·  EXAKT  ·  RELEASE HOLD',style='Small.TLabel').pack(side='right')
        bar=ttk.Frame(root,padding=(18,0,18,8));bar.pack(fill='x');self.status_text=tk.StringVar(value='Modell wählen oder bestehende Sitzung öffnen.');ttk.Label(bar,textvariable=self.status_text,wraplength=1160).pack(side='left',fill='x',expand=True);self.progress=ttk.Progressbar(bar,mode='indeterminate',length=100);self.progress.pack(side='right');self.stop_button=ttk.Button(bar,text='Nach Epoche stoppen',command=self.request_stop,state='disabled');self.stop_button.pack(side='right',padx=8)
        self.tabs=ttk.Notebook(root);self.tabs.pack(fill='both',expand=True,padx=18,pady=(0,12));self.modeltab=ttk.Frame(self.tabs,padding=14);self.resulttab=ttk.Frame(self.tabs,padding=14);self.runtab=ttk.Frame(self.tabs,padding=14);self.tabs.add(self.modeltab,text='01  Modell & Berechnung');self.tabs.add(self.resulttab,text='02  Ergebnis & Partition');self.tabs.add(self.runtab,text='03  Ressourcen & Recovery')
        self.build_model();self.build_result();self.build_runtime();self.fill_model(template('companion-4'));self.root.after(50,self.poll)
    def btn(self,parent,text,command):
        b=ttk.Button(parent,text=text,command=command);self.buttons.append(b);return b
    def entry(self,parent,label,var,row,col=0,width=22):
        ttk.Label(parent,text=label).grid(row=row,column=col,sticky='w',padx=4,pady=4);w=ttk.Entry(parent,textvariable=var,width=width);w.grid(row=row,column=col+1,sticky='ew',padx=4,pady=4);return w
    def build_model(self):
        p=self.modeltab;p.columnconfigure(0,weight=3,uniform='model');p.columnconfigure(1,weight=2,uniform='model');p.rowconfigure(0,weight=1)
        lh=ttk.Frame(p);lh.grid(row=0,column=0,sticky='nsew');lc=tk.Canvas(lh,bg=BG,highlightthickness=0);lc.pack(side='left',fill='both',expand=True);ls=ttk.Scrollbar(lh,orient='vertical',command=lc.yview);ls.pack(side='right',fill='y');lc.configure(yscrollcommand=ls.set);l=ttk.Frame(lc,padding=8);lw=lc.create_window((0,0),window=l,anchor='nw');l.bind('<Configure>',lambda e:lc.configure(scrollregion=lc.bbox('all')));lc.bind('<Configure>',lambda e:lc.itemconfigure(lw,width=e.width));self.model_scroll=lc;holder=ttk.Frame(p);holder.grid(row=0,column=1,sticky='nsew');cv=tk.Canvas(holder,bg=BG,highlightthickness=0);cv.pack(side='left',fill='both',expand=True);sb=ttk.Scrollbar(holder,orient='vertical',command=cv.yview);sb.pack(side='right',fill='y');cv.configure(yscrollcommand=sb.set);self.control_scroll=cv;r=ttk.Frame(cv,padding=8);win=cv.create_window((0,0),window=r,anchor='nw');r.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')));cv.bind('<Configure>',lambda e:cv.itemconfigure(win,width=e.width));ttk.Label(l,text='Matrixmodell',font=('DejaVu Sans',16,'bold')).pack(anchor='w');ttk.Label(l,text='Eine Zeile je Matrixzeile. Einträge als a oder a,b (Real-, Imaginärteil).\nExakte Brüche: 1/2, -3/4. Keine Dezimalzahlen.',style='Small.TLabel').pack(anchor='w',pady=8)
        pr=ttk.Frame(l);pr.pack(fill='x');self.preset=tk.StringVar(value='companion-4');ttk.Combobox(pr,textvariable=self.preset,values=('companion-4','companion-6','companion-8','householder-6','householder-8','diagonal','jordan'),state='readonly',width=19).pack(side='left');self.btn(pr,'Vorlage laden',lambda:self.fill_model(template(self.preset.get()))).pack(side='left',padx=5);self.btn(pr,'Claim importieren',self.import_claim).pack(side='left')
        self.matrix=tk.Text(l,height=5,width=35,wrap='none',bg=PANEL,fg=FG,insertbackground=FG,font=('DejaVu Sans Mono',14),undo=True,padx=12,pady=12);self.matrix.pack(fill='both',expand=True,pady=10);sc=ttk.Scrollbar(l,orient='horizontal',command=self.matrix.xview);sc.pack(fill='x');self.matrix.configure(xscrollcommand=sc.set)
        f=ttk.Frame(l);f.pack(fill='x');f.columnconfigure(1,weight=1);self.domain=tk.StringVar();self.eps=tk.StringVar();self.depth=tk.StringVar();self.budget=tk.StringVar();self.target=tk.StringVar();self.entry(f,'Gebiet x0 x1 y0 y1',self.domain,0);self.entry(f,'Epsilon',self.eps,1);self.entry(f,'Max. Tiefe (0–6)',self.depth,2);self.entry(f,'Max. Blätter (1–128)',self.budget,3);self.entry(f,'Ziel UNKNOWN-Anteil',self.target,4)
        ttk.Label(r,text='Sitzung und Ausführung',font=('DejaVu Sans',16,'bold')).pack(anchor='w');ttk.Label(r,text='Ein neu erstelltes Modell ist gebunden. Änderungen werden erst mit einer neuen Sitzung übernommen.',wraplength=360,style='Small.TLabel').pack(anchor='w',pady=8)
        b=ttk.Frame(r);b.pack(fill='x');self.btn(b,'Neue Sitzung aus Editor',self.create).pack(fill='x',pady=3);self.btn(b,'Sitzung öffnen + externer Pin',self.attach).pack(fill='x',pady=3);self.btn(b,'Aktives Modell anzeigen',self.active_model).pack(fill='x',pady=3)
        self.work=tk.StringVar(value='17');f=ttk.Frame(r);f.pack(fill='x',pady=10);self.entry(f,'Zellprüfungen je Epoche',self.work,0,width=8)
        self.btn(r,'Berechnen + Partition abfragen',self.compute).pack(fill='x',pady=3);self.btn(r,'Nur Partition abfragen',self.query).pack(fill='x',pady=3);self.btn(r,'Reservierte Epoche ausführen',self.perform).pack(fill='x',pady=3);self.btn(r,'Reservierte Epoche aufgeben',self.abandon).pack(fill='x',pady=3)
        ttk.Label(r,text='Berechnung: 3 Worker + historischer Replay.\nAbfrage: zusätzlich 2 s CPU- und 5 s Wall-Reserve.\nKeine automatische Wiederholung bei Fehlern.',wraplength=370,style='Small.TLabel').pack(anchor='w',pady=10)
        ttk.Label(r,text='Gesamtbudget für neue Sitzung',font=('DejaVu Sans',11,'bold')).pack(anchor='w');self.tot={k:tk.StringVar(value=str(v)) for k,v in TOTAL.items()};f=ttk.Frame(r);f.pack(fill='x');
        for i,(k,v) in enumerate(self.tot.items()):self.entry(f,k,v,i,width=12)
    def build_result(self):
        p=self.resulttab;p.columnconfigure(0,weight=3);p.columnconfigure(1,weight=2);p.rowconfigure(1,weight=1);self.metric=tk.StringVar(value='Kein Ergebnis');ttk.Label(p,textvariable=self.metric,style='Metric.TLabel').grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,8));self.canvas=tk.Canvas(p,bg='#e8eef5',highlightthickness=0);self.canvas.grid(row=1,column=0,sticky='nsew',padx=(0,12));self.canvas.bind('<Configure>',lambda e:self.draw());self.canvas.bind('<Button-1>',self.pick);right=ttk.Frame(p);right.grid(row=1,column=1,sticky='nsew');self.evidence=tk.StringVar(value='Noch keine abgefragte Partition.');ttk.Label(right,textvariable=self.evidence,wraplength=390,justify='left').pack(anchor='w',pady=(0,10));tf=ttk.Frame(right);tf.pack(fill='both',expand=True);self.tree=ttk.Treeview(tf,columns=('tag','box'),show='tree headings',height=12);self.tree.heading('#0',text='Pfad');self.tree.heading('tag',text='Status');self.tree.heading('box',text='Exakte Koordinaten');self.tree.column('#0',width=55,stretch=False);self.tree.column('tag',width=85,stretch=False);self.tree.column('box',width=225);self.tree.pack(side='left',fill='both',expand=True);sc=ttk.Scrollbar(tf,orient='vertical',command=self.tree.yview);sc.pack(side='right',fill='y');self.tree.configure(yscrollcommand=sc.set);self.selected=tk.StringVar(value='Zelle wählen, um exakte Grenzen zu sehen.');ttk.Label(right,textvariable=self.selected,wraplength=390).pack(anchor='w',pady=5);self.tree.bind('<<TreeviewSelect>>',self.select_cell);self.btn(right,'HTML-Ergebnis exportieren',self.export).pack(fill='x',pady=5);ttk.Label(p,text='INSIDE = enthalten  ·  OUTSIDE = ausgeschlossen  ·  UNKNOWN = offen.  Achsen proportional; keine Interpolation.',style='Small.TLabel').grid(row=2,column=0,columnspan=2,sticky='w',pady=8)
    def build_runtime(self):
        p=self.runtab;ttk.Label(p,text='Zustandsautorität und Ressourcen',font=('DejaVu Sans',16,'bold')).pack(anchor='w');self.runtime=tk.Text(p,height=15,bg=PANEL,fg=FG,wrap='word',font=('DejaVu Sans Mono',10),state='disabled',padx=10,pady=8);self.runtime.pack(fill='both',expand=True,pady=8);self.pinvar=tk.StringVar();ttk.Label(p,text='Aktueller Register-Pin — unabhängig sichern; nicht mit dem Schlüssel verwechseln.').pack(anchor='w');ttk.Entry(p,textvariable=self.pinvar,state='readonly').pack(fill='x',pady=4);b=ttk.Frame(p);b.pack(fill='x');self.btn(b,'Pin kopieren',self.copy_pin).pack(side='left');self.btn(b,'Status prüfen',self.refresh).pack(side='left',padx=5);self.btn(b,'Frischer Dual-Replay',self.replay).pack(side='left',padx=5);self.btn(b,'Offenen Übergang abgleichen',self.guided_reconcile).pack(side='left',padx=5);b=ttk.Frame(p);b.pack(fill='x',pady=8);self.btn(b,'Authority-Backup erstellen',self.backup).pack(side='left');self.btn(b,'Backup prüfen + aktivieren',self.restore).pack(side='left',padx=5);ttk.Label(p,text='Nur kooperierende lokale Clients. Bei unklarem Übergang: HOLD, A16d-Recovery-Anleitung.\nBackup enthält nicht Register oder Schlüssel. Die getrennte Sicherung bleibt erforderlich.',style='Small.TLabel').pack(anchor='w')
    def fill_model(self,o):
        parse(o);self.matrix.delete('1.0','end');self.matrix.insert('1.0',matrix_text(o));self.domain.set(' '.join(o['domain']));self.eps.set(o['epsilon']);self.depth.set(str(o['depth']));self.budget.set(str(o['budget']));self.target.set(o['target_unknown'])
    def get_model(self):return model(self.matrix.get('1.0','end'),self.domain.get(),self.eps.get(),int(self.depth.get()),int(self.budget.get()),self.target.get())
    def import_claim(self):
        p=filedialog.askopenfilename(filetypes=[('JSON','*.json')]);
        if p:
            try:self.fill_model(load(D.S.B.regular_read(p,65536)))
            except Exception as e:messagebox.showerror('Ungültiger Claim',str(e)[:200])
    def active_model(self):
        if self.session:self.fill_model(self.session.claim)
    def start(self,label,fn,done=None):
        if self.busy:return
        self.stop.clear();self.outcome=None;self.busy=True;self.status_text.set(label+' …');self.progress.start(12)
        for b in self.buttons:b.configure(state='disabled')
        def run():
            try:self.jobs.put((True,fn(),done))
            except Exception as e:self.jobs.put((False,f'{type(e).__name__}: {str(e)[:180]}',None))
        threading.Thread(target=run,daemon=False).start()
    def poll(self):
        try:ok,v,done=self.jobs.get_nowait()
        except queue.Empty:
            if not self.closed:self.root.after(50,self.poll)
            return
        self.busy=False;self.progress.stop();self.stop_button.configure(state='disabled')
        for b in self.buttons:b.configure(state='normal')
        try:
            if ok:
                if done:done(v)
                if not self.busy:self.status_text.set((self.outcome+' · ' if self.outcome else '')+'Abgeschlossen · aktuellen Register-Pin unter Ressourcen & Recovery unabhängig sichern · HOLD')
            else:self.current=None;self.show_partition();self.status_text.set('HOLD · '+v+' · aktuellen Pin separat prüfen');
            if self.session and not self.busy:self.pinvar.set(self.session.pin)
            if self.session and not self.busy and self.session.blocked:self.status_text.set(self.status_text.get()+' · Sitzung gesperrt; Pin nicht automatisch aktualisiert.')
        except Exception as e:self.status_text.set('HOLD · Anzeige: '+str(e)[:160])
        if not self.closed:self.root.after(50,self.poll)
    def create(self):
        try:o=self.get_model();t={k:int(v.get()) for k,v in self.tot.items()};D.S.J.limits(t)
        except Exception as e:messagebox.showerror('Modell/Budget ungültig',str(e));return
        parent=filedialog.askdirectory(title='Übergeordneten Ordner wählen');
        if not parent:return
        name=simpledialog.askstring('Neue Sitzung','Name (neuer Ordner):',initialvalue='cleangine-run');
        if not name:return
        if Path(name).name!=name or name in ('.','..'):messagebox.showerror('Ordner','Nur einfacher Ordnername.');return
        self.start('Sitzung erstellen',lambda:Session.create(Path(parent)/name,o,t),self.set_session)
    def attach(self):
        p=filedialog.askdirectory(title='Sitzungsordner');
        if not p:return
        pin=simpledialog.askstring('Externer Pin','Zuletzt unabhängig gesicherter Register-Pin:');
        if pin:self.start('Sitzung öffnen',lambda:Session.attach(p,pin.strip()),self.set_session)
    def set_session(self,s):self.session=s;self.current=None;self.fill_model(s.claim);self.show_partition();self.pinvar.set(s.pin);self.runtime_text('Sitzung geöffnet. Status prüfen oder berechnen.\n'+str(s.folder));self.tabs.select(self.runtab)
    def action(self,label,fn,done=None):
        if not self.session:messagebox.showinfo('Sitzung','Zuerst eine Sitzung öffnen oder erstellen.');return
        s=self.session;self.current=None;self.show_partition();self.start(label,lambda:fn(s),done or self.show_status)
    def compute(self):
        try:w=int(self.work.get());integer(w,1,769)
        except Exception as e:messagebox.showerror('Budget',str(e));return
        if self.session:
            try:need(self.get_model()==self.session.claim,'EDITOR_MODEL_DIFFERS_CREATE_NEW_SESSION')
            except Exception as e:messagebox.showerror('Modell',str(e));return
        self.action('Berechnung und budgetierte Abfrage',lambda s:s.compute_and_query(w,self.stop),self.show_compute);
        if self.busy:self.stop_button.configure(state='normal')
    def request_stop(self):
        self.stop.set();self.stop_button.configure(state='disabled');self.status_text.set('Stopp angefordert · laufende Epoche wird sicher abgeschlossen, Folgeabfrage entfällt sofern noch nicht begonnen.')
    def show_compute(self,v):
        self.outcome=v['outcome'];self.show_status(v['status']);self.current=v['response'];self.show_partition();self.tabs.select(self.resulttab if self.current is not None else self.runtab)
    def guided_reconcile(self):
        if not self.session:return
        self.start('Offenen Übergang prüfen',self.session.recovery_candidate,self.confirm_reconcile)
    def confirm_reconcile(self,c):
        if messagebox.askyesno('Expliziter Abgleich',f"Offener Übergang: {c['kind']}\nBeobachteter Head: {c['observed']}\nKeine Aktualitätsgarantie, kein frischer Replay. Nur nach unabhängiger Prüfung bestätigen."):self.action('Register abgleichen',lambda s:s.reconcile(c['observed']))
    def query(self):self.action('Partition abfragen',lambda s:(s.query(),s.status()),self.show_result)
    def perform(self):
        def run(s):
            z=s.op('perform');need(z['authority']['status']=='COMMITTED','OPERATION_NOT_COMMITTED');return s.status()
        self.action('Reservierte Operation ausführen',run)
    def abandon(self):
        if messagebox.askyesno('Aufgeben','Reservierung aufgeben? Keine Budgetrückerstattung.'):self.action('Reservierung aufgeben',lambda s:(s.op('abandon'),s.status())[1])
    def replay(self):self.action('Frischer Dual-Replay',lambda s:(s.replay(),s.status())[1])
    def refresh(self):self.action('Status prüfen',lambda s:s.status())
    def backup(self):
        p=filedialog.asksaveasfilename(defaultextension='.sqlite',title='Neue Authority-Backupdatei');
        if p:self.action('Vollständiges Backup',lambda s:(s.backup(p),s.status()),self.show_recovery)
    def restore(self):
        if not self.session:return
        p=filedialog.askopenfilename(title='Authority-Backup auswählen');
        if not p:return
        dg=simpledialog.askstring('Backup-Digest','Unabhängig gesicherter SHA-256 aus Backup-Beleg:');
        if not dg:return
        dest=filedialog.asksaveasfilename(defaultextension='.sqlite',title='Neue restaurierte Authority-Datei');
        if dest and messagebox.askyesno('Aktivierung','Geprüftes Backup als aktiven Pfad registrieren? Alte Datei bleibt erhalten.'):self.action('Restore und Aktivierung',lambda s:(s.activate(p,dg.strip(),dest),s.status()),self.show_recovery)
    def show_recovery(self,v):r,s=v;self.show_status(s);self.runtime_text(self.runtime.get('1.0','end')+'\nBackup SHA-256: '+r['database_sha256']+'\nNachweis: '+r['math']);self.tabs.select(self.runtab)
    def copy_pin(self):
        if self.session:self.root.clipboard_clear();self.root.clipboard_append(self.session.pin)
    def runtime_text(self,t):self.runtime.configure(state='normal');self.runtime.delete('1.0','end');self.runtime.insert('1.0',t);self.runtime.configure(state='disabled')
    def show_status(self,z):
        a=z['authority'];r=z['register'];
        if a is None:self.runtime_text('RECOVERY ONLY · keine Berechnungsfreigabe\n'+str(r['active'])+'\nPending: '+str(r['pending']));self.pinvar.set(self.session.pin);return
        lines=['Authority: '+a['status']+'   |   Generation: '+str(r['generation'])+'   |   Register pending: '+str(r['pending']),'Head: '+a['head'],'Aktiv: '+r['active'],'','Ressource                reserviert         verbleibend'];lines += [f'{k:24} {a["reserved"][k]:>12} {a["remaining"][k]:>18}' for k in a['reserved']];lines+=['','Separate Recovery-Bilanz:']+[f'{k:24} {r["reserved"][k]:>12} {r["remaining"][k]:>18}' for k in r['reserved']];self.runtime_text('\n'.join(lines));self.pinvar.set(self.session.pin)
    def show_result(self,v):self.current=v[0];self.show_status(v[1]);self.show_partition();self.tabs.select(self.resulttab)
    def show_partition(self):
        for i in self.tree.get_children():self.tree.delete(i)
        self.plot=None;self.selected.set('')
        if self.current is None:self.metric.set('Keine aktuelle Partition');self.evidence.set('Abfrage erforderlich. Keine aktuelle mathematische Aussage.');self.selected.set('');self.draw();return
        r=self.current;d=validate_partition(self.session.claim,r);self.plot=geometry(self.session.claim,r);a=d['area'];self.metric.set('Flächenintervall  ['+'; '.join(a['interval'])+']');self.evidence.set(f'UNKNOWN-Anteil: {a["unknown_fraction"]}\nINSIDE {a["inside_area"]}  |  OUTSIDE {a["outside_area"]}\n{len(d["cells"])} Rechtecke · ε = {r["epsilon"]}\nGespeicherter Dual-Replay, kein frischer Replay\nLean NOT_RUN · RELEASE HOLD\nZertifikat: {r["certificate_digest"][:16]}…');
        for c in d['cells']:self.tree.insert('','end',iid='p'+c['path'],text=c['path'] or 'root',values=(c['tag'],'  '.join(c['box'])))
        if r['result_is_previous_commit']:self.evidence.set(self.evidence.get()+'\nVorheriger mathematischer Commit')
        self.draw()
    def draw(self):
        c=self.canvas;c.delete('all');self.rects=[];w=max(c.winfo_width(),10);h=max(c.winfo_height(),10)
        if self.current is None:c.create_text(w/2,h/2,text='Noch keine Partition',fill='#34485c');return
        g=self.plot
        if g is None:return
        scale=max(1,min(w-80,h-70));x0=(w-g['width']*scale)/2;y0=(h-g['height']*scale)/2
        for cell in g['cells']:
            x=x0+scale*cell['x'];y=y0+scale*cell['y'];cw=scale*cell['w'];ch=scale*cell['h'];tag=cell['tag'];c.create_rectangle(x,y,x+cw,y+ch,fill=COL[tag],outline='#1c3042');self.rects.append((x,y,x+cw,y+ch,cell['path']))
            if cw>75 and ch>25:c.create_text(x+cw/2,y+ch/2,text=tag,fill='#172839' if tag=='UNKNOWN' else 'white',font=('DejaVu Sans',9,'bold'))
        b=self.current['domain'];c.create_text(w/2,h-12,text=f'Re(z)  [{b[0]}, {b[1]}]',fill='#213446');c.create_text(12,h/2,angle=90,text=f'Im(z)  [{b[2]}, {b[3]}]',fill='#213446')
    def pick(self,e):
        for x,y,x2,y2,p in getattr(self,'rects',[]):
            if x<=e.x<=x2 and y<=e.y<=y2:self.tree.selection_set('p'+p);self.tree.see('p'+p);break
    def select_cell(self,e=None):
        a=self.tree.selection();
        if a:self.selected.set(' · '.join(map(str,self.tree.item(a[0],'values'))))
    def export(self):
        if not self.session or not self.current:return
        p=filedialog.asksaveasfilename(defaultextension='.html');
        if p:
            try:self.session.export(p);self.status_text.set('Historische HTML-Ansicht exportiert.')
            except Exception as e:messagebox.showerror('Export',str(e))
    def close(self):
        if self.busy:self.request_stop();messagebox.showinfo('Berechnung läuft','Stopp an nächster sicherer Epochengrenze angefordert. Fenster nach Abschluss schliessen.');return
        self.closed=True;self.root.destroy()
if __name__=='__main__':
    root=tk.Tk();Studio(root);root.mainloop()
