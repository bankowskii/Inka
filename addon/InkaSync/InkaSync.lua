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
   if type(C_Container.GetContainerItemInfo)~="function" then return nil end
   local ok,x=pcall(C_Container.GetContainerItemInfo,bag,slot)
   if not ok then return nil end
   if x~=nil then
    if type(x)~="table" or not n(x.itemID) or not n(x.stackCount) then return nil end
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
local function isTarget()
 local first,last=safe(UnitName,"player"); local char=str(first); if char=="Пивная" or char=="пивная" then char=char.." "..(str(last) or "") end; if char~="Пивная Фея" and char~="Пивная-Фея" and char~="пивная фея" and char~="пивная-фея" then return false end
 return true
end

-- Appearance is separate from equipped stats. Export only applied, never pending transmog.
local visibleSlots={1,3,4,5,6,7,8,9,10,15,16,17,18,19}
local function collectAppearance()
 local _,_,race=safe(UnitRace,"player")
 local sex=n(safe(UnitSex,"player"))
 local result={race=n(race),sex=sex==3 and 1 or sex==2 and 0 or nil,slots={},choices={}}
 local complete=true
 local descriptors={[1]="HEADSLOT",[3]="SHOULDERSLOT",[4]="SHIRTSLOT",[5]="CHESTSLOT",[6]="WAISTSLOT",[7]="LEGSSLOT",[8]="FEETSLOT",[9]="WRISTSLOT",[10]="HANDSSLOT",[15]="BACKSLOT",[16]="MAINHANDSLOT",[17]="SECONDARYHANDSLOT",[18]="RANGEDSLOT",[19]="TABARDSLOT"}
 local appearanceType=Enum and Enum.TransmogType and Enum.TransmogType.Appearance
 local none=Enum and Enum.TransmogModification and Enum.TransmogModification.None
 local outfitID=n(safe(C_TransmogOutfitInfo and C_TransmogOutfitInfo.GetActiveOutfitID))
 result.outfitID=outfitID
 for _,slot in ipairs(visibleSlots) do
  local item=n(safe(GetInventoryItemID,"player",slot))
  local loc=safe(TransmogUtil and TransmogUtil.CreateTransmogLocation,descriptors[slot],appearanceType or 0,none or 0)
  local v=loc and safe(C_Transmog and C_Transmog.GetSlotVisualInfo,loc)
  local row={slot=slot,itemID=item,resolved=false}
  if type(v)=="table" then
   row.sourceID=n(v.appliedSourceID)
   row.visualID=n(v.appliedVisualID)
   row.baseSourceID=n(v.baseSourceID)
   row.hidden=valid(v.isHideVisual) and v.isHideVisual==true or false
   if loc and C_Transmog and C_Transmog.GetSlotInfo then
    local ok,_,_,_,_,_,_,hide=pcall(C_Transmog.GetSlotInfo,loc)
    if ok and valid(hide) and type(hide)=="boolean" then row.hidden=hide end
   end
   if row.hidden then row.resolved=true
   elseif row.sourceID and row.sourceID>0 then
    row.appearanceItemID=n(safe(C_Transmog.GetItemIDForSource,row.sourceID))
    if not row.appearanceItemID then local q=safe(C_TransmogCollection and C_TransmogCollection.GetSourceInfo,row.sourceID);if type(q)=="table" then row.appearanceItemID=n(q.itemID) end end
    row.resolved=row.appearanceItemID~=nil and row.appearanceItemID>0
   elseif row.sourceID==0 and (not outfitID or outfitID==0) then
    row.appearanceItemID=item;row.resolved=true
   end
  end
  -- Current item transmog is a fallback if the slot-based API did not return a usable source.
  if not row.resolved and item then
   local iloc=safe(ItemLocation and ItemLocation.CreateFromEquipmentSlot,ItemLocation,slot)
   local info=iloc and safe(C_Item and C_Item.GetCurrentItemTransmogInfo,iloc)
   if type(info)=="table" then
    local src=n(info.appearanceID)
    if src and src>0 then
     row.sourceID=src
     row.appearanceItemID=n(safe(C_Transmog and C_Transmog.GetItemIDForSource,src))
     row.resolved=row.appearanceItemID~=nil and row.appearanceItemID>0
    end
   end
  end
  if not row.resolved and item then complete=false end
  result.slots[#result.slots+1]=row
 end
 result.complete=complete
 return result
end
-- Per-match observations; no guessing past history from lifetime HK.
local BG_NAMES={["Arathi Basin"]="ab",["Низина Арати"]="ab",["Warsong Gulch"]="wsg",["Ущелье Песни Войны"]="wsg",["Alterac Valley"]="av",["Альтеракская долина"]="av",["Darkspear Islands"]="di",["Острова Черного Копья"]="di",["Острова Чёрного Копья"]="di"}
local function rankTotal()
 local rank=n(safe(C_MajorFactions and C_MajorFactions.GetCurrentRenownLevel,2800))
 if rank==nil then rank=n(safe(currency,3473)) end
 local data=safe(C_MajorFactions and C_MajorFactions.GetMajorFactionData,2800)
 local thresholds={[0]=0,750,1650,2700,3900,5250,6750,8400,10200,12150,14250,16600,19100,21750,24750}
 if rank and thresholds[rank] and type(data)=="table" then
  if rank==14 then return thresholds[rank] end
  local p=n(data.renownReputationEarned)
  if p and p>=0 and p<=thresholds[rank+1]-thresholds[rank] then return thresholds[rank]+p end
 end
end
local matchSaved=false
local matchRep
local function activeBattleground()
 local name,kind=safe(GetInstanceInfo)
 if kind=="pvp" then return BG_NAMES[str(name) or ""] end
end
local function matchFactionStanding(bg)
 local id=factions[bg]
 local x=id and safe(C_Reputation and C_Reputation.GetFactionDataByID,id)
 if type(x)~="table" then return end
 local value,standing=n(x.currentStanding),n(x.reaction)
 -- A capped sample would understate the rate, including if this match reached the cap.
 if value==nil or value%1~=0 or standing==nil or standing<1 or standing>=8 then return end
 return value
end
local function beginMatchRep()
 if not isTarget() or matchSaved or matchRep then return end
 local bg=activeBattleground()
 if not bg then return end
 local value=matchFactionStanding(bg)
 local started=n(safe(GetTime))
 if value==nil or started==nil then return end
 matchRep={bg=bg,value=value,started=started,rp=rankTotal()}
end
local function gainedMatchReputation(bg,seconds)
 local baseline=matchRep
 matchRep=nil
 if not baseline or baseline.bg~=bg or baseline.questTurnedIn then return nil end
 local now=n(safe(GetTime))
 -- Reject backfills/reloads: only comparable full matches count toward the time estimate.
 if not now or now-baseline.started+15<seconds then return nil end
 local value=matchFactionStanding(bg)
 if value~=nil and value>=baseline.value then return value-baseline.value end
end
local function rememberMatch(winner,duration)
 if not isTarget() or matchSaved then return end
 local name,kind=safe(GetInstanceInfo)
 local bg=BG_NAMES[str(name) or ""]
 if not bg or kind~="pvp" then return end
 local seconds=n(duration) or n(safe(C_PvP and C_PvP.GetActiveMatchDuration))
 if not seconds or seconds<60 or seconds>10800 then return end
 local guid=str(safe(UnitGUID,"player"))
 local score=guid and safe(C_PvP and C_PvP.GetScoreInfoByPlayerGuid,guid)
 local honor=type(score)=="table" and n(score.honorGained) or nil
 local faction=type(score)=="table" and n(score.faction) or nil
 if faction==nil then local f=str(safe(UnitFactionGroup,"player"));if f=="Horde" then faction=0 elseif f=="Alliance" then faction=1 end end
 if winner==nil then winner=safe(GetBattlefieldWinner) end
 local w=n(winner)
 local result={bg=bg,seconds=seconds,level=n(safe(UnitLevel,"player")),honor=honor,timestamp=n(safe(GetServerTime)) or time()}
 local previousRP=matchRep and not matchRep.questTurnedIn and matchRep.rp
 local nowRP=rankTotal()
 if previousRP and nowRP and nowRP>=previousRP and nowRP>previousRP then result.rankGained=nowRP-previousRP end
 result.repGained=gainedMatchReputation(bg,seconds)
 if (w==0 or w==1) and (faction==0 or faction==1) then result.win=w==faction end
 if type(InkaBGHistory)~="table" then InkaBGHistory={} end
 InkaBGHistory[#InkaBGHistory+1]=result
 while #InkaBGHistory>200 do table.remove(InkaBGHistory,1) end
 matchSaved=true
end
local BG_STATS={ab={hk=1114,wins=51,battles=55},di={hk=64180,wins=64176,battles=64179},av={hk=1113,wins=49,battles=53},wsg={hk=1115,wins=105,battles=52}}
local function statistic(id)
 local v=safe(GetStatistic,id)
 if v==nil then v=safe(C_AchievementInfo and C_AchievementInfo.GetStatistic,id) end
 if type(v)=="string" then v=tonumber((v:gsub("[%s,\194\160]",""))) end
 if type(v)=="number" and v>=0 and v%1==0 then return v end
end
local function collectBGStats()
 local data={}
 for bg,ids in pairs(BG_STATS) do
  local stats={}
  for k,id in pairs(ids) do stats[k]=statistic(id) end
  if next(stats) then data[bg]=stats end
 end
 return data
end
local function collect()
 if safe(InCombatLockdown) or not isTarget() then return end
 local d={schema=1,name="Пивная Фея",timestamp=n(safe(GetServerTime)) or time(),level=n(safe(UnitLevel,"player")),wallet={},rep={},gear={},talents={},stats={},bags={}}
 if not d.level or d.level<1 then return end
 d.money=n(safe(GetMoney))
 d.locale=str(safe(GetLocale))
 d.appearance=collectAppearance()
 d.bgHistory=InkaBGHistory or {}
 d.bgStats=collectBGStats()
 d.rankTotal=rankTotal()
 d.wallet.honor,d.honorCap=currency(1792)
 d.rankPoints,d.rankPointsCap=currency(3468)
 local rank= n(safe(C_MajorFactions and C_MajorFactions.GetCurrentRenownLevel,2800))
 if rank==nil then rank=n(safe(currency,3473)) end
 if rank and rank>=0 and rank<=14 and rank%1==0 then d.rank=rank end
 local renown=safe(C_MajorFactions and C_MajorFactions.GetMajorFactionData,2800)
 if type(renown)=="table" then
  d.rankProgress=n(renown.renownReputationEarned)
  d.rankProgressMax=n(renown.renownLevelThreshold)
 end
 local rp=safe(C_CurrencyInfo and C_CurrencyInfo.GetCurrencyInfo,3468)
 if type(rp)=="table" then d.rankPointsTotal=n(rp.totalEarned);d.rankPointsWeek=n(rp.quantityEarnedThisWeek) end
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
  local icon=n(safe(GetInventoryItemTexture,"player",slot))
  local ilvl=n(safe(C_Item and C_Item.GetDetailedItemLevelInfo,link or id))
  local _,_,itemQuality=safe(C_Item and C_Item.GetItemInfo,link or id)
  local quality=n(itemQuality) or n(safe(GetInventoryItemQuality,"player",slot))
  local equipLoc=nil
  if C_Item and C_Item.GetItemInfoInstant then local ok,_,_,_,loc=pcall(C_Item.GetItemInfoInstant,id); if ok then equipLoc=str(loc) end end
  local detail={}
  local stats=safe(C_Item and C_Item.GetItemStats,id) or safe(GetItemStats,id)
  local rawStats={}
  if type(stats)=="table" then
   for k,v in pairs(stats) do
    if type(k)=="string" and n(v) then
     rawStats[k]=v
     detail[#detail+1]=tostring(v).." "..tostring(_G[k] or k)
    end
   end
  end
  table.sort(detail)
  local tooltipLines={}
  local tip=safe(C_TooltipInfo and C_TooltipInfo.GetInventoryItem,"player",slot)
  if type(tip)=="table" and type(tip.lines)=="table" then
   for _,line in ipairs(tip.lines) do
    local left=str(line.leftText)
    if left and #left>0 then tooltipLines[#tooltipLines+1]=left:gsub("|c%x%x%x%x%x%x%x%x",""):gsub("|r","") end
   end
  end
  d.gear[#d.gear+1]={id=id,slot=label,name=nm or (link and link:match("%[(.-)%]")) or tostring(id),ilvl=ilvl,quality=quality,iconFileID=icon,equipLoc=equipLoc,detail=table.concat(detail," · "),itemTooltip=#tooltipLines>0 and table.concat(tooltipLines,"\n") or nil,itemStatsRaw=rawStats,itemStatsComplete=type(stats)=="table" and next(rawStats)~=nil}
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
 -- Legacy talent trees used by Classic/Forever clients.
 if #d.talents==0 then
  local tabs=n(safe(GetNumTalentTabs)) or 0
  local complete=tabs>=3
  local legacy={}
  for tab=1,math.min(tabs,3) do
   local count=n(safe(GetNumTalents,tab)) or 0
   if count==0 then complete=false end
   for idx=1,count do
    local name,icon,tier,column,rank,maxRank=safe(GetTalentInfo,tab,idx)
    if str(name) and n(rank) and n(tier) and n(column) then
     legacy[#legacy+1]={name=name,rank=rank,tab=tab,tier=tier,column=column}
    else complete=false end
   end
  end
  if complete then d.talents=legacy;d.talentsComplete=true;d.talentAPI="legacy" end
 else d.talentAPI="traits" end
 -- Inventory IDs and quantities only.
 local bagScan=scanContainers({0,1,2,3,4,5})
 d.bagsComplete=bagScan~=nil
 d.bags=bagScan or {}
 scanBank()
 d.bank=InkaBankCache
 d.marks={}
 for k,id in pairs(marks) do
  -- Keep the non-bank item API count on an incomplete scan. Only a
  -- successful scan can establish that an absent mark ID means zero.
  local bag=d.wallet[k]
  if bagScan then bag=bagScan[tostring(id)] or 0 end
  local bank=d.bank and d.bank.items and (d.bank.items[tostring(id)] or 0)
  d.wallet[k]=bag
  d.marks[k]={id=id,bags=bag,bank=bank,total=bank~=nil and bag~=nil and bag+bank or nil}
 end
 if #d.gear==0 then return end
 local raw=json(d)
 InkaExport=(raw:gsub(".",function(c)return string.format("%02x",c:byte())end))
 return raw
end
local box
local function show()
 local ok,raw=pcall(collect);if not ok or not raw then print("INKA.GG: данные недоступны. Выйди из боя и проверь персонажа.");return false end
 if not box then
  box=CreateFrame("Frame","InkaSyncWindow",UIParent,"BackdropTemplate")
  box:SetSize(560,350);box:SetPoint("CENTER");box:SetFrameStrata("DIALOG");box:SetClampedToScreen(true);box:EnableMouse(true);box:SetMovable(true);box:RegisterForDrag("LeftButton");box:SetScript("OnDragStart",box.StartMoving);box:SetScript("OnDragStop",box.StopMovingOrSizing)
  box:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8",edgeFile="Interface\\Buttons\\WHITE8X8",edgeSize=1});box:SetBackdropColor(.065,.055,.10,.98);box:SetBackdropBorderColor(.65,.49,.30,1)
  local accent=box:CreateTexture(nil,"ARTWORK");accent:SetColorTexture(.65,.49,.30,1);accent:SetPoint("TOPLEFT");accent:SetPoint("TOPRIGHT");accent:SetHeight(3)
  local title=box:CreateFontString(nil,"OVERLAY","GameFontNormalLarge");title:SetPoint("TOPLEFT",16,-16);title:SetText("|cffe5ba7bINKA|r|cffc3a1ff.GG|r  |  Экспорт персонажа")
  local hint=box:CreateFontString(nil,"OVERLAY","GameFontHighlightSmall");hint:SetPoint("TOPLEFT",16,-45);hint:SetPoint("TOPRIGHT",-38,-45);hint:SetJustifyH("LEFT");hint:SetText("Ctrl+C → сайт INKA.GG → Импорт из игры → Ctrl+V. Перезагрузка игры не нужна.")
  local close=CreateFrame("Button",nil,box,"UIPanelCloseButton");close:SetPoint("TOPRIGHT")
  local scroll=CreateFrame("ScrollFrame",nil,box,"UIPanelScrollFrameTemplate");scroll:SetPoint("TOPLEFT",16,-78);scroll:SetPoint("BOTTOMRIGHT",-32,58)
  local edit=CreateFrame("EditBox",nil,scroll);edit:SetMultiLine(true);edit:SetAutoFocus(false);edit:SetFontObject(ChatFontNormal);edit:SetWidth(500);scroll:SetScrollChild(edit);box.edit=edit
  edit:SetScript("OnEscapePressed",function()box:Hide()end)
  local select=CreateFrame("Button",nil,box,"UIPanelButtonTemplate");select:SetSize(190,28);select:SetPoint("BOTTOMLEFT",16,16);select:SetText("Выделить код (Ctrl+C)")
  select:SetScript("OnClick",function()edit:SetFocus();edit:HighlightText()end)
  local status=box:CreateFontString(nil,"OVERLAY","GameFontHighlightSmall");status:SetPoint("LEFT",select,"RIGHT",12,0);status:SetText("Код готов к копированию")
 end
 box:Show();box.edit:SetText(raw);box.edit:SetFocus();box.edit:HighlightText()
 return true
end
SLASH_INKASYNC1="/inka";SlashCmdList.INKASYNC=show

-- Three-hour reminder: never reload without an explicit click.
local PERIOD=3*60*60
local SNOOZE=15*60
local reminder
local function clock() return n(safe(GetServerTime)) or time() end
local function settings()
 if type(InkaReminderState)~="table" then InkaReminderState={} end
 return InkaReminderState
end
local minimapButton
local function createMinimapButton()
 if minimapButton or not Minimap then return end
 local b=CreateFrame("Button","InkaGGMinimapButton",Minimap)
 b:SetSize(32,32);b:SetFrameStrata("MEDIUM");b:SetFrameLevel(Minimap:GetFrameLevel()+8);b:RegisterForClicks("LeftButtonUp");b:RegisterForDrag("RightButton")
 local bg=b:CreateTexture(nil,"BACKGROUND");bg:SetSize(23,23);bg:SetPoint("CENTER");bg:SetColorTexture(.10,.065,.16,1)
 local mask=b:CreateMaskTexture();mask:SetSize(23,23);mask:SetPoint("CENTER");mask:SetTexture("Interface\\CHARACTERFRAME\\TempPortraitAlphaMask","CLAMPTOBLACKADDITIVE","CLAMPTOBLACKADDITIVE");bg:AddMaskTexture(mask)
 local border=b:CreateTexture(nil,"OVERLAY");border:SetTexture("Interface\\Minimap\\MiniMap-TrackingBorder");border:SetSize(52,52);border:SetPoint("TOPLEFT")
 local label=b:CreateFontString(nil,"ARTWORK","GameFontNormalSmall");label:SetPoint("CENTER",0,0);label:SetText("INK");label:SetTextColor(.90,.73,.48)
 local font=label:GetFont();if font then label:SetFont(font,10,"OUTLINE")end
 b:SetHighlightTexture("Interface\\Minimap\\UI-Minimap-ZoomButton-Highlight")
 local function place(angle)
  local rx=Minimap:GetWidth()/2+4;local ry=Minimap:GetHeight()/2+4
  b:ClearAllPoints();b:SetPoint("CENTER",Minimap,"CENTER",math.cos(angle)*rx,math.sin(angle)*ry)
 end
 place(tonumber(settings().minimapAngle) or 2.4)
 b:SetScript("OnClick",function()if box and box:IsShown() then box:Hide()else show()end end)
 b:SetScript("OnDragStart",function(self)
  self:SetScript("OnUpdate",function()
   local x,y=GetCursorPosition();local scale=Minimap:GetEffectiveScale();local cx,cy=Minimap:GetCenter();if not cx or not cy then return end
   local angle=math.atan2(y/scale-cy,x/scale-cx);settings().minimapAngle=angle;place(angle)
  end)
 end)
 b:SetScript("OnDragStop",function(self)self:SetScript("OnUpdate",nil)end)
 b:SetScript("OnEnter",function(self)GameTooltip:SetOwner(self,"ANCHOR_LEFT");GameTooltip:AddLine("INKA.GG",.90,.73,.48);GameTooltip:AddLine("ЛКМ: открыть экспорт персонажа",1,1,1);GameTooltip:AddLine("ПКМ + перетаскивание: переместить",.7,.7,.7);GameTooltip:Show()end)
 b:SetScript("OnLeave",function()GameTooltip:Hide()end)
 minimapButton=b
end
local function postpone(seconds)
 local state=settings()
 state.nextDue=clock()+seconds
 if reminder then reminder:Hide() end
end
local function createReminder()
 if reminder then return reminder end
 local r=CreateFrame("Frame","InkaSyncReminder",UIParent,"BackdropTemplate")
 r:SetSize(360,168);r:SetPoint("TOP",UIParent,"TOP",0,-180)
 r:SetFrameStrata("DIALOG");r:SetClampedToScreen(true);r:EnableMouse(true)
 r:SetBackdrop({bgFile="Interface\\Buttons\\WHITE8X8",edgeFile="Interface\\Buttons\\WHITE8X8",edgeSize=1})
 r:SetBackdropColor(.045,.075,.065,.98);r:SetBackdropBorderColor(.36,.67,.54,1)
 local accent=r:CreateTexture(nil,"ARTWORK");accent:SetColorTexture(.36,.67,.54,1);accent:SetPoint("TOPLEFT");accent:SetPoint("TOPRIGHT");accent:SetHeight(3)
 local title=r:CreateFontString(nil,"OVERLAY","GameFontNormalLarge");title:SetPoint("TOPLEFT",16,-16);title:SetText("INKA.GG  |  Обновление персонажа")
 local text=r:CreateFontString(nil,"OVERLAY","GameFontHighlight");text:SetPoint("TOPLEFT",16,-44);text:SetPoint("TOPRIGHT",-16,-44);text:SetJustifyH("LEFT");text:SetText("Прошло 3 часа. Открой код персонажа и скопируй его на сайт.")
 local sync=CreateFrame("Button",nil,r,"UIPanelButtonTemplate");sync:SetSize(190,28);sync:SetPoint("BOTTOMLEFT",14,15);sync:SetText("Открыть код")
 local later=CreateFrame("Button",nil,r,"UIPanelButtonTemplate");later:SetSize(135,28);later:SetPoint("LEFT",sync,"RIGHT",6,0);later:SetText("Через 15 мин.")
 later:SetScript("OnClick",function()postpone(SNOOZE)end)
 local close=CreateFrame("Button",nil,r,"UIPanelCloseButton");close:SetPoint("TOPRIGHT",0,0);close:SetScript("OnClick",function()postpone(SNOOZE)end)
 sync:SetScript("OnClick",function()
  if safe(InCombatLockdown) or not isTarget() then r:Hide();return end
  if show() then local state=settings();state.nextDue=clock()+PERIOD;r:Hide() end
 end)
 r:Hide();reminder=r;return r
end
local function checkReminder()
 if not isTarget() then if reminder then reminder:Hide() end;return end
 if safe(InCombatLockdown) then if reminder then reminder:Hide() end;return end
 local state=settings()
 if type(state.nextDue)~="number" then state.nextDue=clock()+PERIOD end
 local inInstance,kind=safe(IsInInstance)
 if inInstance and (kind=="pvp" or kind=="arena") then if reminder then reminder:Hide() end;return end
 if clock()>=state.nextDue then createReminder():Show() end
end
SLASH_INKAREMINDER1="/inkasync"
SlashCmdList.INKAREMINDER=function()
 if not isTarget() or safe(InCombatLockdown) then return end
 local inInstance,kind=safe(IsInInstance)
 if inInstance and (kind=="pvp" or kind=="arena") then return end
 createReminder():Show()
end

f:SetScript("OnEvent",function(_,event,...)
 if event=="PLAYER_LOGIN" or event=="PLAYER_ENTERING_WORLD" then pcall(createMinimapButton) end
 if event=="PVP_MATCH_COMPLETE" then pcall(rememberMatch,...);matchRep=nil
 elseif event=="PVP_MATCH_ACTIVE" then pcall(beginMatchRep)
 elseif event=="QUEST_TURNED_IN" and matchRep then matchRep.questTurnedIn=true
 elseif event=="PLAYER_ENTERING_WORLD" then matchSaved=false;matchRep=nil end
 if event=="BANKFRAME_OPENED" then bankOpen=true elseif event=="BANKFRAME_CLOSED" then bankOpen=false end
 if event=="PLAYER_LOGOUT" then local ok,raw=pcall(collect);if ok and raw then local state=settings();state.lastSaved=clock();state.nextDue=clock()+PERIOD end else
  if C_Timer then C_Timer.After(2,function()pcall(collect);pcall(checkReminder)end) end
 end
end)
for _,e in ipairs({"PLAYER_LOGIN","PLAYER_LOGOUT","PLAYER_ENTERING_WORLD","PLAYER_REGEN_DISABLED","PLAYER_REGEN_ENABLED","PLAYER_EQUIPMENT_CHANGED","BAG_UPDATE_DELAYED","CURRENCY_DISPLAY_UPDATE","UPDATE_FACTION","PLAYER_LEVEL_UP","TRAIT_CONFIG_UPDATED","BANKFRAME_OPENED","BANKFRAME_CLOSED","PLAYERBANKSLOTS_CHANGED","BANK_TABS_CHANGED","TRANSMOGRIFY_SUCCESS","TRANSMOGRIFY_UPDATE","TRANSMOGRIFY_ITEM_UPDATE","PVP_MATCH_ACTIVE","PVP_MATCH_COMPLETE","QUEST_TURNED_IN","TRANSMOG_DISPLAYED_OUTFIT_CHANGED"}) do pcall(f.RegisterEvent,f,e) end
if C_Timer then C_Timer.NewTicker(60,function()pcall(collect);pcall(checkReminder)end) end
