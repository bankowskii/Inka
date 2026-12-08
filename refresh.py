#!/usr/bin/env python3
"""Refresh the Forever item catalog, including offline icon assets. No credentials."""
import base64, datetime, html, json, pathlib, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
P=pathlib.Path(__file__).resolve().parent
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
def read(name, default=None):
    f=P/name
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default
def write(name,data):
    f=P/name; tmp=f.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding="utf-8")
    tmp.replace(f)
def request(url,accept):
    headers={'User-Agent':'Mozilla/5.0 (compatible; InkaPvP/1.1)','Accept':accept}
    with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=12) as r:
        return r.read(300000)
def valid_icon(s):
    return isinstance(s,str) and re.fullmatch(r'[a-z0-9_]+',s,re.I) is not None
def wowhead(i, locale=0):
    d=json.loads(request('https://nether.wowhead.com/forever/tooltip/item/'+str(i)+'?locale='+str(locale),'application/json'))
    if not isinstance(d,dict) or not valid_icon(d.get('icon')) or not d.get('name'):
        raise ValueError('Missing item metadata')
    h=d.get('tooltip','')
    m=re.search(r'<!--ilvl-->\s*(\d+)',h) or re.search(r'Item Level\s*(\d+)',h)
    q=re.search(r'<b[^>]*class=["\']q([0-7])["\']',h)
    quality=d.get('quality')
    if not isinstance(quality,int): quality=int(q.group(1)) if q else None
    # Keep tooltip as plain text, never execute upstream markup.
    t=re.sub(r'<(?:br|/tr|/p|/div)\b[^>]*>','\n',h,flags=re.I)
    t=re.sub(r'<[^>]+>','',t)
    t='\n'.join(x.strip() for x in html.unescape(t).splitlines() if x.strip())
    req=re.search(r'(?:Requires\s+Level|Требуется\s+уровень|Требуемый\s+уровень)\s*[:–—-]?\s*(\d+)',t,re.I)
    result={'id':i,'icon':d['icon'].lower(),'quality':quality,'ilvl':int(m.group(1)) if m else None,'requiredLevel':int(req.group(1)) if req else None}
    if locale==8:
        if re.search(r'[А-Яа-яЁё]',d['name']): result.update(nameRu=d['name'],tooltipRu=t,ruNameSource='Wowhead')
    else: result.update(name=d['name'],tooltipText=t,checkedAt=now())
    return result
def icon_bytes(icon):
    for url in ('https://wow.zamimg.com/images/wow/icons/large/'+icon+'.jpg','https://wow.zamimg.com/images/wow/icons/medium/'+icon+'.jpg'):
        try:
            b=request(url,'image/jpeg')
            if b.startswith(b'\xff\xd8\xff') and b.endswith(b'\xff\xd9') and 100<len(b)<100000:
                return 'data:image/jpeg;base64,'+base64.b64encode(b).decode('ascii')
        except Exception: pass
    return None
def main():
    old=read('armory.json',{}) or {}; research=read('research.json',{}) or {}
    bis=read('pvp-bis.json',{}) or {}; snapshot=read('addon-snapshot.json',{}) or {}
    notes=read('wowhead-notes.json',{}) or {}; catalog=read('items.json',{}) or {}
    all_items=research.get('items',[])+bis.get('items',[])+snapshot.get('gear',[])+old.get('gear',[])
    ids={int(x['id']) for x in all_items if x.get('id')}
    ids.update(int(x['epicId']) for x in research.get('items',[]) if x.get('epicId'))
    ids.update(int(k) for k in notes.get('entries',{}) if k.isdigit())
    ids.update(int(k) for k in (snapshot.get('bags') or {}) if k.isdigit())
    ids.update(int(k) for k in ((snapshot.get('bank') or {}).get('items') or {}) if k.isdigit())
    ids.update([20558,20559,20560,274895])
    names={str(x['id']):x.get('name') for x in all_items if x.get('id')}
    def item(i):
        d=dict(catalog.get(str(i),{})); d.setdefault('id',i)
        if names.get(str(i)): d.setdefault('name',names[str(i)])
        try:
            age=(datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(d.get('checkedAt','2000-01-01T00:00:00+00:00'))).total_seconds()
            if not d.get('icon') or not d.get('tooltipText') or d.get('quality') is None or age>86400:
                oldicon=d.get('icon'); new=wowhead(i)
                d.update({k:v for k,v in new.items() if v is not None})
                if oldicon!=d.get('icon'): d.pop('iconData',None)
        except Exception as e:
            print('Metadata unavailable',i,type(e).__name__,file=sys.stderr)
        if not d.get('nameRu') or not d.get('tooltipRu'):
            try:
                d.update({k:v for k,v in wowhead(i,8).items() if v is not None})
            except Exception as e:
                print('Russian metadata unavailable',i,type(e).__name__,file=sys.stderr)
        if valid_icon(d.get('icon')) and not d.get('iconData'):
            data=icon_bytes(d['icon'])
            if data: d['iconData']=data
        return str(i),d
    with ThreadPoolExecutor(max_workers=4) as pool:
        catalog.update(dict(pool.map(item,sorted(ids))))
    write('items.json',catalog)
    print('Icons:',sum(bool(catalog.get(str(i),{}).get('iconData')) for i in ids),'/',len(ids),'offline;',sum(bool(catalog.get(str(i),{}).get('icon')) for i in ids),'metadata')
if __name__=='__main__': main()
