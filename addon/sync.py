#!/usr/bin/env python3
"""Watch only InkaSync SavedVariables; publish a snapshot via authenticated gh CLI."""
import argparse, pathlib, re, json, subprocess, base64, time
p=argparse.ArgumentParser()
p.add_argument("wtf",type=pathlib.Path,help="Path to WoW Forever WTF directory")
p.add_argument("--once",action="store_true")
a=p.parse_args()
repo="bankowskii/Inka"
last=0
def gh(*args):
    return subprocess.run(["gh",*args],check=True,capture_output=True,text=True,encoding="utf-8").stdout
def read():
    files=list(a.wtf.glob("Account/**/SavedVariables/InkaSync.lua"))
    results=[]
    for f in files:
        m=re.search(r'InkaExport\s*=\s*"([0-9a-fA-F]+)"',f.read_text(encoding="utf-8",errors="replace"))
        if m:
            d=json.loads(bytes.fromhex(m.group(1)).decode("utf-8"))
            if d.get("schema")==1 and d.get("name")=="Пивная Фея" and d.get("gear"):
                results.append(d)
    return max(results,key=lambda d:d["timestamp"],default=None)
def push(d):
    # Publish only PvP data, not the full inventory; keep local bag data private.
    d=dict(d)
    research=json.loads(base64.b64decode(json.loads(gh("api",f"repos/{repo}/contents/research.json"))["content"]))
    allowed={str(x["id"]) for x in research.get("items",[]) if x.get("id")}
    allowed.update(str(x["epicId"]) for x in research.get("items",[]) if x.get("epicId"))
    allowed.update({"20559","20560","20558","274895"})
    d["bags"]={k:v for k,v in d.get("bags",{}).items() if k in allowed}
    if d.get("bank"):
        d["bank"]={**d["bank"],"items":{k:v for k,v in d["bank"].get("items",{}).items() if k in allowed}}
    path=f"repos/{repo}/contents/addon-snapshot.json"
    old=json.loads(gh("api",path))
    remote=json.loads(base64.b64decode(old["content"]))
    if remote.get("timestamp",0)>=d["timestamp"]: return
    body={"message":"Sync Inka PvP character snapshot","content":base64.b64encode(json.dumps(d,ensure_ascii=False).encode()).decode(),"sha":old["sha"]}
    subprocess.run(["gh","api","--method","PUT",path,"--input","-"],input=json.dumps(body),text=True,encoding="utf-8",check=True,stdout=subprocess.DEVNULL)
print("Inka Sync: public PvP snapshot only. Ctrl+C to stop.")
while True:
    try:
        d=read()
        if d and d["timestamp"]>last:
            push(d);last=d["timestamp"];print("Synced:",last)
    except Exception as e: print("Sync unavailable:",str(e)[:200])
    if a.once: break
    time.sleep(60)
