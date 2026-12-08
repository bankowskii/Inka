local f=CreateFrame("Frame")
local function safe(fn,...)
 if type(fn)~="function" then return nil end
 local ok,a,b,c,d,e=pcall(fn,...)
 if ok then return a,b,c,d,e end
end
local function valid(v)
 return not (issecretvalue and issecretvalue(v)) and v~=nil
end
local function n(v) if valid(v) and type(v)=="number" then return v end end
local function str(v) if valid(v) and type(v)=="string" then return v end end
local function quote(s)
 return '"'..s:gsub('[%z\1-\31\\"]',function(c)
 if c=='"' then return '\\"' elseif c=='\\' then return '\\\\' else return string.format("\\u%04x",c:byte()) end end)..'"'
end
local function json(v)
 local t=type(v)
 if t=="string" then return quote(v) elseif t=="number" then return tostring(v) elseif t=="boolean" then return tostring(v) elseif t~="table" then return "null" end
 local a={};local count=0;local array=true
 for k in pairs(v) do count=count+1;if type(k)~="number" or k<1 or k%1~=0 then array=false end end
 if count==0 then return "{}" end
 if array and count==#v then for i=1,#v do a[i]=json(v[i]) end;return "["..table.concat(a,",").."]" end
 for k,x in pairs(v) do a[#a+1]=quote(tostring(k))..":"..json(x) end
 table.sort(a);return "{"..table.concat(a,",").."}"
end
local bankOpen=false
local function scanContainers(ids)
 local items={}
 for _,bag in ipairs(ids) do
  local total=n(safe(C_Container and C_Container.GetContainerNumSlots,bag))
  if total==nil then return nil end
  for slot=1,total do
   local x=safe(C_Container.GetContainerItemInfo,bag,slot)
   if type(x)=="table" and n(x.itemID) and n(x.stackCount) then
    local k=tostring(x.itemID);items[k]=(items[k] or 0)+x.stackCount
   end
  end
 end
 return items
end
local function scanBank()
 if not bankOpen or not Enum or not Enum.BankType then return end
 local kind=Enum.BankType.Character
 if not safe(C_Bank and C_Bank.CanViewBank,kind) then return end
 local ids=safe(C_Bank.FetchPurchasedBankTabIDs,kind)
 if type(ids)~="table" or #ids==0 then return end
 local items=scanContainers(ids)
 if items then InkaBankCache={timestamp=n(safe(GetServerTime)) or time(),items=items} end
end
local marks={ab=20559,av=20560,wsg=20558,di=274895}
local factions={ab=510,av=729,wsg=889,di=2798}
local slots={[1]="Голова",[2]="Шея",[3]="Плечи",[5]="Грудь",[6]="Пояс",[7]="Штаны",[8]="Сапоги",[9]="Наручи",[10]="Перчатки",[11]="Кольцо 1",[12]="Кольцо 2",[13]="Тринкет 1",[14]="Тринкет 2",[15]="Плащ",[16]="Оружие",[17]="Левая рука",[18]="Жезл"}
local function currency(id)
 local c=safe(C_CurrencyInfo and C_CurrencyInfo.GetCurrencyInfo,id)
 if type(c)=="table" then return n(c.quantity),n(c.maxQuantity) end
end
local function collect()
 if safe(InCombatLockdown) then return end
 local first,last=safe(UnitName,"player"); local char=str(first); if char=="Пивная" or char=="пивная" then char=char.." "..(str(last) or "") end; if char~="Пивная Фея" and char~="Пивная-Фея" and char~="пивная фея" and char~="пивная-фея" then return end
 local d={schema=1,name="Пивная Фея",timestamp=n(safe(GetServerTime)) or time(),level=n(safe(UnitLevel,"player")),wallet={},rep={},gear={},talents={},stats={},bags={}}
 if not d.level or d.level<1 then return end
 d.wallet.honor,d.honorCap=currency(1792)
 d.rankPoints,d.rankPointsCap=currency(3468)
 -- Rank Points are not the PvP rank. Never infer one from the other.
 d.hk=n(safe(GetPVPLifetimeStats))
 for k,id in pairs(marks) do d.wallet[k]=n(safe(C_Item and C_Item.GetItemCount,id,false,false)) end
 for k,id in pairs(factions) do
  local x=safe(C_Reputation and C_Reputation.GetFactionDataByID,id)
  if type(x)=="table" then d.rep[k]={id=id,name=str(x.name),standing=n(x.reaction),value=n(x.currentStanding),min=n(x.currentReactionThreshold),max=n(x.nextReactionThreshold)} end
 end
 local function gearInfo(slot,label)
  local id=n(safe(GetInventoryItemID,"player",slot));local link=str(safe(GetInventoryItemLink,"player",slot))
  if not id then return end
  local nm=str(safe(C_Item and C_Item.GetItemNameByID,id))
  local ilvl=n(safe(C_Item and C_Item.GetDetailedItemLevelInfo,link or id))
  local _,_,itemQuality=safe(C_Item and C_Item.GetItemInfo,link or id)
  local quality=n(itemQuality) or n(safe(GetInventoryItemQuality,"player",slot))
  local equipLoc=nil
  if C_Item and C_Item.GetItemInfoInstant then local ok,_,_,_,loc=pcall(C_Item.GetItemInfoInstant,id); if ok then equipLoc=str(loc) end end
  local detail={}
  local stats=safe(C_Item and C_Item.GetItemStats,link or id)
  if type(stats)=="table" then for k,v in pairs(stats) do if n(v) then detail[#detail+1]=tostring(v).." "..tostring(_G[k] or k) end end end
  table.sort(detail)
  d.gear[#d.gear+1]={id=id,slot=label,name=nm or (link and link:match("%[(.-)%]")) or tostring(id),ilvl=ilvl,quality=quality,equipLoc=equipLoc,detail=table.concat(detail," · ")}
 end
 for i=1,18 do if slots[i] then gearInfo(i,slots[i]) end end
 local _,equipped=safe(GetAverageItemLevel);d.ilvl=n(equipped)
 d.stats.Health=n(safe(UnitHealthMax,"player"));d.stats.Mana=n(safe(UnitPowerMax,"player",0))
 local _,int=safe(UnitStat,"player",4);d.stats.Intellect=n(int)
 local _,sta=safe(UnitStat,"player",3);d.stats.Stamina=n(sta)
 d.stats["Spell power"]=n(safe(GetSpellBonusDamage,6));d.stats["Spell crit"]=n(safe(GetSpellCritChance,6))
 local cfg=safe(C_ClassTalents and C_ClassTalents.GetActiveConfigID)
 local ci=cfg and safe(C_Traits and C_Traits.GetConfigInfo,cfg)
 if type(ci)=="table" and type(ci.treeIDs)=="table" then
  for _,tree in ipairs(ci.treeIDs) do
   local nodes=safe(C_Traits.GetTreeNodes,tree)
   if type(nodes)=="table" then for _,node in ipairs(nodes) do
    local x=safe(C_Traits.GetNodeInfo,cfg,node)
    if type(x)=="table" and type(x.activeEntry)=="table" and (n(x.activeEntry.rank) or 0)>0 then
     local entry=safe(C_Traits.GetEntryInfo,cfg,x.activeEntry.entryID)
     local def=entry and safe(C_Traits.GetDefinitionInfo,entry.definitionID)
     local spell=def and n(def.spellID)
     d.talents[#d.talents+1]={tree=tree,node=node,spell=spell,name=spell and str(safe(C_Spell.GetSpellName,spell)),rank=n(x.activeEntry.rank)}
    end
   end end
  end
 end
 -- Inventory IDs and quantities only.
 d.bags=scanContainers({0,1,2,3,4,5}) or {}
 scanBank()
 d.bank=InkaBankCache
 d.marks={}
 for k,id in pairs(marks) do
  local bag=d.bags[tostring(id)] or 0
  local bank=d.bank and d.bank.items and (d.bank.items[tostring(id)] or 0)
  d.wallet[k]=bag
  d.marks[k]={id=id,bags=bag,bank=bank,total=bank and bag+bank or nil}
 end
 if #d.gear==0 then return end
 local raw=json(d)
 InkaExport=(raw:gsub(".",function(c)return string.format("%02x",c:byte())end))
 return raw
end
local box
local function show()
 local ok,raw=pcall(collect);if not ok or not raw then print("Inka: данные недоступны. Выйдите из боя и проверьте персонажа.");return end
 if not box then
  box=CreateFrame("Frame","InkaSyncWindow",UIParent,"BackdropTemplate")
  box:SetSize(560,330);box:SetPoint("CENTER");box:SetFrameStrata("DIALOG")
  box:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8",edgeFile="Interface\\Buttons\\WHITE8X8",edgeSize=1});box:SetBackdropColor(.08,.14,.12,.98);box:SetBackdropBorderColor(.3,.55,.45,1)
  local title=box:CreateFontString(nil,"OVERLAY","GameFontNormalLarge");title:SetPoint("TOPLEFT",16,-16);title:SetText("INKA · PvP Sync")
  local hint=box:CreateFontString(nil,"OVERLAY","GameFontHighlightSmall");hint:SetPoint("TOPLEFT",16,-45);hint:SetText("Ctrl+C → сайт Inka → Импорт. /reload сохраняет снимок на диск.")
  local close=CreateFrame("Button",nil,box,"UIPanelCloseButton");close:SetPoint("TOPRIGHT")
  local scroll=CreateFrame("ScrollFrame",nil,box,"UIPanelScrollFrameTemplate");scroll:SetPoint("TOPLEFT",16,-70);scroll:SetPoint("BOTTOMRIGHT",-32,16)
  local edit=CreateFrame("EditBox",nil,scroll);edit:SetMultiLine(true);edit:SetAutoFocus(false);edit:SetFontObject(ChatFontNormal);edit:SetWidth(500);scroll:SetScrollChild(edit);box.edit=edit
  edit:SetScript("OnEscapePressed",function()box:Hide()end)
 end
 box:Show();box.edit:SetText(raw);box.edit:SetFocus();box.edit:HighlightText()
end
SLASH_INKASYNC1="/inka";SlashCmdList.INKASYNC=show
f:SetScript("OnEvent",function(_,event)
 if event=="BANKFRAME_OPENED" then bankOpen=true elseif event=="BANKFRAME_CLOSED" then bankOpen=false end
 if event=="PLAYER_LOGOUT" then pcall(collect) else
  if C_Timer then C_Timer.After(2,function()pcall(collect)end) end
 end
end)
for _,e in ipairs({"PLAYER_LOGIN","PLAYER_LOGOUT","PLAYER_REGEN_ENABLED","PLAYER_EQUIPMENT_CHANGED","BAG_UPDATE_DELAYED","CURRENCY_DISPLAY_UPDATE","UPDATE_FACTION","PLAYER_LEVEL_UP","TRAIT_CONFIG_UPDATED","BANKFRAME_OPENED","BANKFRAME_CLOSED","PLAYERBANKSLOTS_CHANGED","BANK_TABS_CHANGED"}) do pcall(f.RegisterEvent,f,e) end
if C_Timer then C_Timer.NewTicker(60,function()pcall(collect)end) end
