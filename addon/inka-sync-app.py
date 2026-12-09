import base64, json, os, re, sys, threading, time, urllib.request, urllib.error, webbrowser, queue
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import keyring
from keyring.backends.Windows import WinVaultKeyring
keyring.set_keyring(WinVaultKeyring())

REPO = "bankowskii/Inka"
SITE = "https://bankowskii.github.io/Inka/"
API = "https://api.github.com/repos/" + REPO + "/contents/"
SERVICE = "INKA PvP Sync"
CONFIG = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "InkaSync" / "config.json"
def load_config():
    try: return json.loads(CONFIG.read_text(encoding="utf-8"))
    except Exception: return {}
def request(name, token, body=None):
    req = urllib.request.Request(API + name, data=json.dumps(body).encode() if body else None, headers={"Authorization":"Bearer "+token,"Accept":"application/vnd.github+json","User-Agent":"INKA-Sync","X-GitHub-Api-Version":"2022-11-28","Content-Type":"application/json"}, method="PUT" if body else "GET")
    with urllib.request.urlopen(req, timeout=20) as res: return json.load(res)
def decode(obj): return json.loads(base64.b64decode(obj["content"]))
def read_snapshot(wow):
    snapshots = []
    for path in (Path(wow)/"WTF").glob("Account/**/SavedVariables/InkaSync.lua"):
        try:
            m=re.search(r'InkaExport\s*=\s*"([0-9a-fA-F]+)"',path.read_text(encoding="utf-8",errors="replace"))
            if not m: continue
            d=json.loads(bytes.fromhex(m.group(1)).decode("utf-8"))
            if d.get("schema")==1 and d.get("name")=="Пивная Фея" and d.get("gear") and d.get("timestamp",0)>0: snapshots.append(d)
        except (OSError,ValueError): continue
    return max(snapshots,key=lambda d:d["timestamp"],default=None)
def publish(d,token):
    old=request("addon-snapshot.json",token)
    remote=decode(old)
    if remote.get("timestamp",0)>=d["timestamp"] and remote.get("gear"):
        return remote["timestamp"]
    research=decode(request("research.json",token))
    allowed={str(x[k]) for x in research.get("items",[]) for k in ("id","epicId") if x.get(k)}
    allowed.update(("20559","20560","20558","274895"))
    d=dict(d); d["bags"]={k:v for k,v in (d.get("bags") or {}).items() if k in allowed}
    if d.get("bank"): d["bank"]={**d["bank"],"items":{k:v for k,v in (d["bank"].get("items") or {}).items() if k in allowed}}
    request("addon-snapshot.json",token,{"message":"Sync Inka PvP character snapshot","sha":old["sha"],"content":base64.b64encode(json.dumps(d,ensure_ascii=False).encode()).decode()})
    remote=decode(request("addon-snapshot.json",token))
    if remote.get("timestamp",0)<d["timestamp"] or not remote.get("gear"):
        raise RuntimeError("GitHub did not confirm the snapshot")
    return remote["timestamp"]
def credential():
    try: return keyring.get_password(SERVICE,REPO) or ""
    except Exception: return ""

BG="#100f18"; PANEL="#1a1927"; LINE="#343043"; TEXT="#f2ecf6"; MUTED="#a9a0b7"
GOLD="#e5ba7b"; VIOLET="#c3a1ff"; GREEN="#94e1b5"; RED="#e78b9e"; FIELD="#12101d"; ACCENT="#6847a0"
FONT="Segoe UI"
class App:
    def __init__(self):
        self.root=tk.Tk(); self.root.title("INKA · Sync"); self.root.geometry("680x720"); self.root.minsize(580,650)
        self.root.configure(bg=BG)
        self.root.option_add("*Font",(FONT,10))
        self.wow=tk.StringVar(value=load_config().get("wow","")); self.token=tk.StringVar(value=credential())
        self.active=False; self.busy=False; self.last=0; self.session=None; self.generation=0; self.results=queue.Queue(); self.next_check=0
        self.status=tk.StringVar(value="Ожидает подключения")
        self.detail=tk.StringVar(value="Укажите папку игры и подключите GitHub.")
        self.last_text=tk.StringVar(value="Последняя передача: —")
        self.storage=tk.StringVar(value="Ключ сохранён в Windows" if self.token.get() else "Ключ сохраняется только на этом компьютере")
        self.countdown=tk.StringVar(value="Проверка каждые 60 секунд")
        style=ttk.Style(self.root); style.theme_use("clam")
        style.configure("Inka.Horizontal.TProgressbar",background=VIOLET,troughcolor=FIELD,bordercolor=LINE,lightcolor=VIOLET,darkcolor=VIOLET,thickness=4)
        outer=tk.Frame(self.root,bg=BG); outer.pack(fill="both",expand=True,padx=24,pady=20)
        head=tk.Frame(outer,bg=BG); head.pack(fill="x")
        sigil=tk.Canvas(head,width=52,height=52,bg=BG,highlightthickness=0); sigil.pack(side="left",padx=(0,12))
        sigil.create_polygon(26,3,48,26,26,49,4,26,outline=GOLD,fill="",width=2)
        sigil.create_polygon(26,12,39,26,26,40,13,26,outline=VIOLET,fill="",width=1)
        sigil.create_oval(23,23,29,29,fill=GOLD,outline="")
        brand=tk.Frame(head,bg=BG); brand.pack(side="left",fill="x",expand=True)
        title=tk.Frame(brand,bg=BG); title.pack(anchor="w")
        self.label(title,"INKA",GOLD,23,"bold",BG).pack(side="left")
        self.label(title,"  SYNC",VIOLET,23,"bold",BG).pack(side="left")
        self.label(brand,"SHADOW PVP  /  WOW FOREVER",MUTED,9,"normal",BG).pack(anchor="w")
        self.button(head,"Открыть сайт",lambda:webbrowser.open(SITE)).pack(side="right")
        tk.Frame(outer,bg=LINE,height=1).pack(fill="x",pady=(14,12))
        status_card=self.card(outer)
        top=tk.Frame(status_card,bg=PANEL); top.pack(fill="x")
        self.dot=tk.Canvas(top,width=14,height=14,bg=PANEL,highlightthickness=0); self.dot.pack(side="left",padx=(0,7))
        self.dot_id=self.dot.create_oval(2,2,12,12,fill=GOLD,outline="")
        self.state_label=tk.Label(top,textvariable=self.status,bg=PANEL,fg=GOLD,font=(FONT,12,"bold"));self.state_label.pack(side="left")
        self.label(top,"ПИВНАЯ ФЕЯ",MUTED,9,"bold").pack(side="right")
        tk.Label(status_card,textvariable=self.detail,bg=PANEL,fg=MUTED,font=(FONT,10),wraplength=550,justify="left").pack(anchor="w",pady=(7,4))
        tk.Label(status_card,textvariable=self.last_text,bg=PANEL,fg=TEXT,font=(FONT,9)).pack(anchor="w")
        self.progress=ttk.Progressbar(status_card,style="Inka.Horizontal.TProgressbar",mode="determinate",maximum=60);self.progress.pack(fill="x",pady=(9,3))
        tk.Label(status_card,textvariable=self.countdown,bg=PANEL,fg=MUTED,font=(FONT,9)).pack(anchor="w")
        c1=self.card(outer);self.step(c1,"01","Папка игры","Выбери папку WoW Forever с Interface и WTF.")
        row=tk.Frame(c1,bg=PANEL); row.pack(fill="x",pady=(9,0))
        self.entry(row,self.wow).pack(side="left",fill="x",expand=True,ipady=7)
        self.button(row,"Обзор",self.browse).pack(side="right",padx=(8,0))
        c2=self.card(outer); self.step(c2,"02","Подключение GitHub","Доступ только к bankowskii/Inka · Contents: Read and write")
        row=tk.Frame(c2,bg=PANEL);row.pack(fill="x",pady=(9,0))
        self.token_entry=self.entry(row,self.token,show="*");self.token_entry.pack(side="left",fill="x",expand=True,ipady=7)
        self.reveal=self.button(row,"Показать",self.toggle_token);self.reveal.pack(side="right",padx=(8,0))
        tools=tk.Frame(c2,bg=PANEL);tools.pack(fill="x",pady=(8,0))
        self.button(tools,"Создать токен",lambda:webbrowser.open("https://github.com/settings/personal-access-tokens/new?name=INKA-Sync&target_name=bankowskii&expires_in=90&contents=write")).pack(side="left")
        tk.Label(tools,textvariable=self.storage,bg=PANEL,fg=MUTED,font=(FONT,9),wraplength=300,justify="right").pack(side="right")
        hint=tk.Frame(outer,bg=BG);hint.pack(fill="x",pady=(4,12))
        self.label(hint,"/reload",GOLD,11,"bold",BG).pack(side="left",padx=(0,12))
        self.label(hint,"В игре открой банк и введи команду. Оставь помощник запущенным.",MUTED,9,"normal",BG,wraplength=475).pack(side="left",fill="x",expand=True)
        actions=tk.Frame(outer,bg=BG);actions.pack(fill="x")
        self.start_btn=self.button(actions,"Начать синхронизацию",self.start,primary=True);self.start_btn.pack(side="left",fill="x",expand=True)
        self.stop_btn=self.button(actions,"Остановить",self.stop);self.stop_btn.pack(side="left",padx=8)
        self.now_btn=self.button(actions,"Проверить сейчас",self.check_now);self.now_btn.pack(side="right")
        self.stop_btn.configure(state="disabled");self.now_btn.configure(state="disabled")
        self.root.after(200,self.tick)
        if self.wow.get() and self.token.get(): self.root.after(700,self.start)
    def label(self,parent,text,color=TEXT,size=10,weight="normal",bg=PANEL,**kw):
        return tk.Label(parent,text=text,fg=color,bg=bg,font=(FONT,size,weight),anchor="w",justify="left",**kw)
    def card(self,parent):
        shell=tk.Frame(parent,bg=LINE);shell.pack(fill="x",pady=(0,10))
        inner=tk.Frame(shell,bg=PANEL,padx=14,pady=12);inner.pack(fill="both",expand=True,padx=1,pady=1)
        return inner
    def step(self,parent,n,title,desc):
        row=tk.Frame(parent,bg=PANEL);row.pack(fill="x")
        self.label(row,n,GOLD,17,"bold",FIELD,padx=9,pady=4).pack(side="left",padx=(0,12))
        col=tk.Frame(row,bg=PANEL);col.pack(side="left",fill="x",expand=True)
        self.label(col,title,TEXT,13,"bold").pack(anchor="w")
        self.label(col,desc,MUTED,9,wraplength=490).pack(anchor="w")
    def button(self,parent,text,command,primary=False):
        color=ACCENT if primary else "#282236"
        return tk.Button(parent,text=text,command=command,bg=color,fg="#ffffff" if primary else TEXT,activebackground="#8559bc" if primary else "#40314e",activeforeground=TEXT,disabledforeground=MUTED,relief="flat",bd=0,padx=12,pady=8,cursor="hand2",font=(FONT,10,"bold" if primary else "normal"))
    def entry(self,parent,var,show=""):
        return tk.Entry(parent,textvariable=var,show=show,bg=FIELD,fg=TEXT,insertbackground=TEXT,selectbackground=ACCENT,selectforeground=TEXT,highlightthickness=1,highlightbackground=LINE,highlightcolor=VIOLET,relief="flat",bd=5,font=(FONT,10))
    def toggle_token(self):
        reveal=self.token_entry.cget("show")!="";self.token_entry.configure(show="" if reveal else "*");self.reveal.configure(text="Скрыть" if reveal else "Показать")
    def browse(self):
        p=filedialog.askdirectory(title="Папка WoW Forever")
        if p: self.wow.set(p)
    def set_status(self,title,detail,color=GOLD):
        self.status.set(title);self.detail.set(detail);self.state_label.configure(fg=color);self.dot.itemconfigure(self.dot_id,fill=color)
    def start(self):
        if self.active:return
        wow=self.wow.get().strip().strip('"');token=self.token.get().strip()
        if not (Path(wow)/"WTF").is_dir() or not (Path(wow)/"Interface").is_dir():
            self.set_status("Папка игры не найдена","Выбери папку, содержащую Interface и WTF.",RED);return
        if not token:
            self.set_status("Нужен токен GitHub","Создай ключ только для INKA. Не передавай его другим.",RED);return
        try:
            CONFIG.parent.mkdir(parents=True,exist_ok=True);CONFIG.write_text(json.dumps({"wow":wow},ensure_ascii=False),encoding="utf-8")
            keyring.set_password(SERVICE,REPO,token);self.storage.set("Ключ сохранён в Windows")
        except Exception:
            self.storage.set("Не удалось сохранить ключ. Действует до закрытия.")
        self.generation+=1;self.session=(wow,token);self.active=True;self.last=0;self.next_check=0
        self.start_btn.configure(state="disabled");self.stop_btn.configure(state="normal");self.now_btn.configure(state="normal")
        self.check()
    def stop(self):
        self.active=False;self.generation+=1;self.session=None
        self.start_btn.configure(state="normal");self.stop_btn.configure(state="disabled");self.now_btn.configure(state="disabled")
        self.set_status("Синхронизация остановлена","Нажми «Начать синхронизацию», чтобы возобновить.");self.progress["value"]=0
    def check_now(self):
        if self.active:self.next_check=0;self.check()
    def check(self):
        if not self.active or self.busy:return
        self.busy=True;wow,token=self.session;gen=self.generation;last=self.last
        self.next_check=time.monotonic()+60
        self.set_status("Проверяем данные…","Читаем сохранённый снимок персонажа.",VIOLET)
        def worker():
            stamp=None
            try:
                d=read_snapshot(wow)
                if not d: title,detail,color="Ожидает снимок","Зайди на Пивную Фею и введи /reload.",GOLD
                else:
                    stamp=publish(d,token)
                    title,detail,color="Снимок подтверждён GitHub","Данные сохранены в общем файле addon-snapshot.json. Доступны на всех устройствах.",GREEN
            except urllib.error.HTTPError as e:
                hints={401:"Токен недействителен или истёк.",403:"Нет права Contents: Read and write либо достигнут лимит GitHub.",404:"Репозиторий или файл недоступен этому токену.",409:"Конфликт версии файла. Повторим автоматически.",422:"GitHub отклонил запись."}
                title,detail,color="Ошибка GitHub","HTTP "+str(e.code)+". "+hints.get(e.code,"Проверь подключение GitHub."),RED
            except Exception as e:
                title,detail,color="Ошибка синхронизации",type(e).__name__+". Запись не подтверждена. Следующая проверка через минуту.",RED
            self.results.put((gen,title,detail,color,stamp))
        threading.Thread(target=worker,daemon=True).start()
    def tick(self):
        while True:
            try:gen,title,detail,color,stamp=self.results.get_nowait()
            except queue.Empty:break
            self.busy=False
            if gen==self.generation and self.active:
                self.set_status(title,detail,color)
                if stamp:
                    self.last=stamp;self.last_text.set("Снимок из игры: "+time.strftime("%d.%m.%Y %H:%M",time.localtime(stamp)))
        if self.active:
            if time.monotonic()>=self.next_check and not self.busy:self.check()
            left=max(0,min(60,int(self.next_check-time.monotonic()+1)))
            self.progress["value"]=60-left
            self.countdown.set("Проверка выполняется…" if self.busy else "Следующая проверка через "+str(left)+" сек.")
        else:self.countdown.set("Проверка каждые 60 секунд")
        self.root.after(250,self.tick)
    def run(self):self.root.mainloop()
if __name__=="__main__":App().run()
