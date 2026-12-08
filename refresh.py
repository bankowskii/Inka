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
    return {'id':i,'name':d.get('name'),'icon':d.get('icon'),'ilvl':int(m.group(1)) if m else None,'checkedAt':now()}
def main():
    global ACCESS
    old=read('armory.json'); research=read('research.json',{})
    catalog=read('items.json',{})
    # Refresh the version-specific item catalog even without Battle.net credentials.
    def item(i):
        d=catalog.get(str(i),{})
        try:
            if not d.get('checkedAt') or (datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(d['checkedAt'])).total_seconds()>86400:
                d={**d,**wowhead(i)}
        except Exception: pass
        return str(i),d
    ids={int(x['id']) for x in research.get('items',[]) if x.get('id')}
    with ThreadPoolExecutor(max_workers=2) as pool:
        catalog.update(dict(pool.map(item,sorted(ids))))
    try:
        ACCESS=token()
        p=api(BASE); eq=api(BASE+'/equipment')
        if not isinstance(p.get('level'),int) or not eq.get('equipped_items'):
            raise RuntimeError('Incomplete character response')
        gear=[]
        for x in eq['equipped_items']:
            slot=SLOTS.get(x.get('slot',{}).get('type'))
            if not slot: continue
            i=x.get('item',{}).get('id')
            if not i: raise RuntimeError('Missing equipped item ID')
            _,d=item(i); catalog[str(i)]=d
            # Static game data supplements the tooltip; some Forever items return 404.
            if not d.get('blizzardCheckedAt'):
                try:
                    v=api('/data/wow/item/'+str(i),'static')
                    d['blizzard']={k:v[k] for k in ('name','level','required_level','quality','inventory_type','purchase_price','sell_price') if k in v}
                    d['blizzardCheckedAt']=now()
                except Exception: pass
            detail=' · '.join(str(t.get('value',''))+' '+name(t.get('type')) for t in x.get('stats',[]) if t.get('value') is not None)
            gear.append({'slot':slot,'id':i,'name':name(x.get('name')) or d.get('name') or str(i),'ilvl':num(x.get('level')) or d.get('ilvl'),'detail':detail or 'См. Wowhead Forever'})
        if len(gear)<8 or len({g['slot'] for g in gear})!=len(gear): raise RuntimeError('Invalid equipped slots')
        data={**old,'level':p['level'],'guild':name(p.get('guild')),'gear':gear,'stats':{},'spec':None,'pvp':{},'ilvl':p.get('equipped_item_level') or p.get('average_item_level'),'status':'live','checkedAt':now(),'lastAttempt':now(),'api':{'source':'Blizzard Profile API · EU Forever','checkedAt':now(),'errors':[]}}
        data.pop('error',None)
        if p.get('last_login_timestamp'):
            data['lastOnline']=datetime.datetime.fromtimestamp(p['last_login_timestamp']/1000,datetime.timezone.utc).isoformat()
        def optional(path):
            try: return api(BASE+path)
            except Exception:
                data['api']['errors'].append(path)
                return {}
        st=optional('/statistics')
        for label,key in [('Health','health'),('Mana','power'),('Stamina','stamina'),('Intellect','intellect'),('Spirit','spirit'),('Armor','armor'),('Spell power','spell_power'),('Spell crit','spell_crit')]:
            v=num(st.get(key))
            if v is not None: data['stats'][label]=v
        talents=optional('/specializations')
        groups=talents.get('specialization_groups',[])
        active=next((x for x in groups if x.get('is_active')),None)
        if active:
            trees=active.get('specializations',[])
            data['api']['talents']=[{'name':name(t.get('specialization')) or name(t.get('specialization_name')),'points':t.get('spent_points'),'talents':[{'name':name(y.get('talent')) or name(y.get('name')),'rank':y.get('rank')} for y in t.get('talents',[])]} for t in trees]
            by={t['name'].lower():t['points'] for t in data['api']['talents']}
            if all(isinstance(by.get(k),int) for k in ('discipline','holy','shadow')): data['spec']=[by[k] for k in ('discipline','holy','shadow')]
        rep=optional('/reputations')
        data['api']['reputations']=[{'name':name(x.get('faction')),'standing':name(x.get('standing',{}).get('name')),'value':x.get('standing',{}).get('value'),'max':x.get('standing',{}).get('max')} for x in rep.get('reputations',[])]
        pv=optional('/pvp-summary'); data['api']['rank']=num(pv.get('pvp_rank')); hk=num(pv.get('honorable_kills'))
        if hk is not None: data['pvp']['hk']=hk
        media=optional('/character-media')
        assets={a.get('key'):a.get('value') for a in media.get('assets',[])}
        for k in ('main-raw','main-sd-raw','avatar'):
            url=assets.get(k,'')
            if url.startswith('https://render.worldofwarcraft.com/'): data['api']['media']=url; break
        if data['ilvl'] is None:
            counted=[g for g in gear if g['slot']!='Жезл']
            weapon=next((x for x in eq['equipped_items'] if x.get('slot',{}).get('type')=='MAIN_HAND'),{})
            two=weapon.get('inventory_type',{}).get('type') in ('TWOHWEAPON','TWO_HAND')
            if two and not any(g['slot']=='Левая рука' for g in counted):
                counted+= [g for g in counted if g['slot']=='Оружие']
            if counted and all(g['ilvl'] is not None for g in counted): data['ilvl']=round(sum(g['ilvl'] for g in counted)/16,2)
        write('armory.json',data)
    except Exception as e:
        print('Refresh unavailable:',type(e).__name__,str(e)[:160],file=sys.stderr)
        write('armory.json',{**old,'status':'error','lastAttempt':now(),'error':str(e)[:160]})
    write('items.json',catalog)
if __name__=='__main__': main()
