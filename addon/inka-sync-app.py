import base64, json, os, re, sys, threading, time, urllib.request, urllib.error, webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import keyring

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
    if decode(old).get("timestamp",0)>=d["timestamp"]: return
    research=decode(request("research.json",token))
    allowed={str(x[k]) for x in research.get("items",[]) for k in ("id","epicId") if x.get(k)}
    allowed.update(("20559","20560","20558","274895"))
    d=dict(d); d["bags"]={k:v for k,v in (d.get("bags") or {}).items() if k in allowed}
    if d.get("bank"): d["bank"]={**d["bank"],"items":{k:v for k,v in (d["bank"].get("items") or {}).items() if k in allowed}}
    request("addon-snapshot.json",token,{"message":"Sync Inka PvP character snapshot","sha":old["sha"],"content":base64.b64encode(json.dumps(d,ensure_ascii=False).encode()).decode()})
def credential():
    try: return keyring.get_password(SERVICE,REPO) or ""
    except Exception: return ""
class App:
    def __init__(self):
        self.root=tk.Tk(); self.root.title("INKA · PvP Sync"); self.root.geometry("570x365"); self.root.minsize(520,345)
        self.wow=tk.StringVar(value=load_config().get("wow","")); self.token=tk.StringVar(value=credential())
        self.status=tk.StringVar(value="Выберите папку игры и подключите GitHub."); self.active=False; self.busy=False; self.last=0; self.session=None
        f=ttk.Frame(self.root,padding=18); f.pack(fill="both",expand=True)
        ttk.Label(f,text="INKA / Синхронизация",font=("Segoe UI",18,"bold")).pack(anchor="w")
        ttk.Label(f,text="Папка WoW Forever (с папками Interface и WTF)").pack(anchor="w",pady=(14,4))
        row=ttk.Frame(f); row.pack(fill="x"); ttk.Entry(row,textvariable=self.wow).pack(side="left",fill="x",expand=True); ttk.Button(row,text="Обзор",command=self.browse).pack(side="right",padx=(8,0))
        ttk.Label(f,text="GitHub: токен только для bankowskii/Inka (Contents: Read and write)").pack(anchor="w",pady=(12,4))
        ttk.Entry(f,textvariable=self.token,show="*").pack(fill="x")
        ttk.Button(f,text="Создать токен GitHub",command=lambda:webbrowser.open("https://github.com/settings/personal-access-tokens/new")).pack(anchor="w",pady=5)
        ttk.Label(f,text="В игре: /reload после установки. Помощник проверяет снимок каждую минуту.",wraplength=520).pack(anchor="w",pady=(6,8))
        row=ttk.Frame(f); row.pack(fill="x")
        ttk.Button(row,text="Начать синхронизацию",command=self.start).pack(side="left")
        ttk.Button(row,text="Открыть сайт",command=lambda:webbrowser.open(SITE)).pack(side="right")
        ttk.Label(f,textvariable=self.status,wraplength=520).pack(anchor="w",pady=12)
        self.root.after(500,self.tick)
        if self.wow.get() and self.token.get(): self.root.after(1000,self.start)
    def browse(self):
        p=filedialog.askdirectory(title="Папка WoW Forever")
        if p: self.wow.set(p)
    def start(self):
        wow=self.wow.get().strip().strip('"'); token=self.token.get().strip()
        if not (Path(wow)/"WTF").is_dir(): self.status.set("Папка WTF не найдена. Выберите папку клиента."); return
        if not token: self.status.set("Нужен токен владельца репозитория. Не отправляйте его в чат."); return
        try:
            CONFIG.parent.mkdir(parents=True,exist_ok=True); CONFIG.write_text(json.dumps({"wow":wow},ensure_ascii=False),encoding="utf-8")
            keyring.set_password(SERVICE,REPO,token)
        except Exception: pass
        self.session=(wow,token); self.active=True; self.last=0; self.status.set("Проверяем данные…"); self.check()
    def check(self):
        if not self.active or self.busy: return
        self.busy=True; wow,token=self.session
        def worker():
            try:
                d=read_snapshot(wow)
                if not d: msg="Нет снимка. Зайдите на Пивную Фею и введите /reload."
                elif d["timestamp"]<=self.last: msg="Синхронизация активна · ожидаем новый /reload."
                else:
                    publish(d,token); self.last=d["timestamp"]; msg="Данные переданы · "+time.strftime("%H:%M:%S")
            except urllib.error.HTTPError as e: msg="GitHub: HTTP "+str(e.code)+". Проверьте права токена и доступ к репозиторию."
            except Exception as e: msg="Ошибка синхронизации: "+type(e).__name__
            self.root.after(0,lambda:self.finish(msg))
        threading.Thread(target=worker,daemon=True).start()
    def finish(self,msg): self.busy=False; self.status.set(msg)
    def tick(self):
        self.check(); self.root.after(60000,self.tick)
    def run(self): self.root.mainloop()
if __name__=="__main__": App().run()
