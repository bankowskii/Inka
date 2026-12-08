#!/usr/bin/env python3
"""Refresh the dashboard through Blizzard OAuth and Wowhead Forever tooltips."""
import os, json, re, base64, datetime, pathlib, urllib.request, urllib.parse, time, sys
from concurrent.futures import ThreadPoolExecutor
P=pathlib.Path(__file__).resolve().parent
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
def read(name, default=None):
    f=P/name
    return json.loads(f.read_text()) if f.exists() else default
def write(name,data):
    f=P/name; tmp=f.with_suffix('.tmp'); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n'); tmp.replace(f)
def request(url,headers=None,data=None):
    h={'User-Agent':'InkaPvPDashboard/1.0','Accept':'application/json',**(headers or {})}
    with urllib.request.urlopen(urllib.request.Request(url,headers=h,data=data),timeout=25) as r:
        return json.load(r)
def name(v):
    if isinstance(v,dict):
        n=v.get('name',v.get('en_US',''))
        return name(n)
    return str(v or '')
def num(v):
    if isinstance(v,dict):
        return next((v[k] for k in ('effective','value','total','rating','percentage','id') if isinstance(v.get(k),(int,float))),None)
    return v if isinstance(v,(int,float)) else None
def token():
    cid=os.environ.get('BLIZZARD_CLIENT_ID',''); sec=os.environ.get('BLIZZARD_CLIENT_SECRET','')
    if not cid or not sec: raise RuntimeError('Configure Blizzard credentials in repository Actions secrets')
    auth=base64.b64encode((cid+':'+sec).encode()).decode()
    return request('https://oauth.battle.net/token',{'Authorization':'Basic '+auth,'Content-Type':'application/x-www-form-urlencoded'},b'grant_type=client_credentials')['access_token']
def api(path,namespace='profile'):
    url='https://eu.api.blizzard.com'+path+'?'+urllib.parse.urlencode({'namespace':namespace+'-forever-eu','locale':'en_US'})
    return request(url,{'Authorization':'Bearer '+ACCESS})
BASE='/profile/wow/character/'+urllib.parse.quote('пивная-фея',safe='')
SLOTS={'HEAD':'Голова','NECK':'Шея','SHOULDER':'Плечи','BACK':'Плащ','CHEST':'Грудь','WRIST':'Наручи','HANDS':'Перчатки','WAIST':'Пояс','LEGS':'Штаны','FEET':'Сапоги','FINGER_1':'Кольцо 1','FINGER_2':'Кольцо 2','TRINKET_1':'Тринкет 1','TRINKET_2':'Тринкет 2','MAIN_HAND':'Оружие','OFF_HAND':'Левая рука','RANGED':'Жезл'}
def wowhead(i):
    d=request('https://nether.wowhead.com/forever/tooltip/item/'+str(i)+'?locale=0')
    h=d.get('tooltip',''); m=re.search(r'<!--ilvl-->\s*(\d+)',h) or re.search(r'Item Level\s*(\d+)',h)
    q=re.search(r'<b[^>]*class=["\']q([0-7])["\']',h)
    quality=d.get('quality')
    if not isinstance(quality,int): quality=int(q.group(1)) if q else None
    return {'id':i,'name':d.get('name'),'icon':d.get('icon'),'quality':quality,'ilvl':int(m.group(1)) if m else None,'checkedAt':now()}
def main():
    global ACCESS
    old=read('armory.json'); research=read('research.json',{})
    catalog=read('items.json',{})
    # Refresh the version-specific item catalog even without Battle.net credentials.
    def item(i):
        d=catalog.get(str(i),{})
        try:
            if d.get('quality') is None or not d.get('checkedAt') or (datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(d['checkedAt'])).total_seconds()>86400:
                d={**d,**wowhead(i)}
        except Exception: pass
        return str(i),d
    bis=read('pvp-bis.json',{})
    snapshot=read('addon-snapshot.json',{})
    ids={int(x['id']) for x in research.get('items',[])+bis.get('items',[])+snapshot.get('gear',[])+old.get('gear',[]) if x.get('id')}
    ids.update(int(x['epicId']) for x in research.get('items',[]) if x.get('epicId'))
    with ThreadPoolExecutor(max_workers=2) as pool:
        catalog.update(dict(pool.map(item,sorted(ids))))
    # No Blizzard credentials: the character snapshot comes from the in-game addon.
    write('items.json',catalog)
if __name__=='__main__': main()
