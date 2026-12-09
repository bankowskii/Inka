#!/usr/bin/env python3
"""Watch only InkaSync SavedVariables; publish a snapshot via authenticated gh CLI."""
import argparse, pathlib, re, json, subprocess, base64, time, sys
from datetime import datetime, timezone
p=argparse.ArgumentParser()
p.add_argument("wtf",type=pathlib.Path,help="Path to WoW Forever WTF directory")
p.add_argument("--once",action="store_true")
a=p.parse_args()
if not (a.wtf / "Account").is_dir():
    p.error("WTF/Account not found. Specify the actual WoW Forever WTF directory.")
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
            try:
                d=json.loads(bytes.fromhex(m.group(1)).decode("utf-8"))
                if d.get("schema")==1 and d.get("name")=="Пивная Фея" and d.get("gear") and type(d.get("timestamp")) is int and d["timestamp"]>0:
                    results.append(d)
            except (ValueError, TypeError) as e:
                print("Skipping invalid SavedVariables:", f, str(e)[:160], flush=True)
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
    if remote.get("timestamp",0)>=d["timestamp"]: return False
    body={"message":"Sync Inka PvP character snapshot","content":base64.b64encode(json.dumps(d,ensure_ascii=False).encode()).decode(),"sha":old["sha"]}
    subprocess.run(["gh","api","--method","PUT",path,"--input","-"],input=json.dumps(body),text=True,encoding="utf-8",check=True,stdout=subprocess.DEVNULL)
    return True
print("Inka Sync: public PvP snapshot only. Ctrl+C to stop.", flush=True)
print("WTF:", a.wtf.resolve(), flush=True)
print("Destination: https://github.com/bankowskii/Inka/blob/main/addon-snapshot.json", flush=True)
while True:
    try:
        d=read()
        if d and d["timestamp"]>last:
            published=push(d)
            last=d["timestamp"]
            stamp=datetime.fromtimestamp(last, timezone.utc).astimezone().isoformat(timespec="seconds")
            print(("Published:" if published else "Already published or newer snapshot exists:") + " " + stamp, flush=True)
        elif not d:
            print("No saved character snapshot. Log in as Пивная Фея and use /reload out of combat.", flush=True)
            if a.once: sys.exit(2)
    except Exception as e:
        print("Sync unavailable:",str(e)[:500], flush=True)
        if isinstance(e, subprocess.CalledProcessError) and e.stderr:
            print(str(e.stderr)[:500], flush=True)
        if a.once: sys.exit(1)
    if a.once: break
    time.sleep(60)
