from pathlib import Path
import json,re,hashlib
root=Path('Work/OutpostCombatCloseout_20261231')
world='Source/FPSGAME/WorldGeneration/'
from collections import Counter
import math
p=Path('Content/ColdSteelData')
data=lambda f:json.loads(f.read_text('utf-8-sig'))
scrolls=data(p/'enhancement.json')['scrolls'];catalog=data(p/'items.json')
expected={'sharp':('sword','critRate',[.05,.1,.15,.2,.3,.4]),'wellMaintained':('weaponOrEquipment','enhancedFormulaMultiplier',[1+i*.02 for i in range(1,7)]),'lightweight':('melee','meleeAttackSpeedBonus',[i*.03 for i in range(1,7)]),'nimble':('firearm','firearmReloadSpeedBonus',[i*.03 for i in range(1,7)]),'swift':('boots','moveSpeedPercent',[i*.02 for i in range(1,7)]),'farsighted':('firearmOrBow','effectiveRangeBonus',[.1+i*.05 for i in range(6)]),'manaRich':('staffOrSpellbook','equippedSpellCooldownPercent',[-.04*i for i in range(1,7)])}
tiers=['common','uncommon','rare','epic','mythic','legendary']
issues=[];result={}
for s in scrolls:
 item=catalog[s['item']];n=tiers.index(item['rarity'])
 if not(s['dust']==100*2**n and item['sell_souls']==item['price']==500*2**n):issues.append(s['id']+' economy')
for series,(res,attr,vals) in expected.items():
 xs=sorted([s for s in scrolls if s.get('series')==series],key=lambda s:s['rank'])
 if len(xs)!=6:issues.append(series+' incomplete')
 for i,s in enumerate(xs):
  if not(s['restriction']==res and s['slot']=='prefix' and s['rank']==i+1 and catalog[s['item']]['rarity']==tiers[i] and s['name'].endswith('（'+'ⅠⅡⅢⅣⅤⅥ'[i]+'）') and math.isclose(s['effects'].get(attr,0),vals[i])):issues.append(s['id']+' effect')
 result[series]=[s['effects'].get(attr) for s in xs]
def read(f):return Path(f).read_text('utf-8-sig')
vault=read('Source/FPSGAME/Dungeons/MineCavernVaultLoot.h')
chests={a:[int(b),int(c),*map(int,d.split(','))] for a,b,c,d in re.findall(r'constexpr FRewards (\w+)\s*=\s*\{\s*(\d+),\s*(\d+),\s*\{([^}]+)',vault)}
if chests!={'Standard':[5,200,50,30,20,0,0,0],'Construct':[10,400,20,30,40,10,0,0],'Loadbearer':[6,300,20,30,40,10,0,0],'Rootseer':[5,200,10,25,40,20,5,0],'HighPriest':[10,500,0,10,35,35,15,5]}:issues.append('vault')
chest=read('Source/FPSGAME/Dungeons/MineCavernRewardChest.cpp')
for s in ('search_forging_alloy_blank','search_laminated_strip','search_resin_adhesive','sunken_spring_iris'):
 if s not in catalog or s in chest or s in vault:issues.append('removed: '+s)
rr=read('Source/FPSGAME/Weapons/WeaponStatEvaluation.cpp')
dex=re.search(r'DexReloadSpeedPerPoint=([\d.]+);',read('Source/FPSGAME/Weapons/WeaponStatEvaluation.h'))[1]
if float(dex)!=.002 or not 'Base/ResolveFirearmReloadFactors(Item,Model).Total()' in rr:issues.append('reload')
repairs={k:[int(a),int(b),int(c)] for k,a,b,c in re.findall(r'\{\s*EOutpost::(\w+),\s*TEXT\("[^"]+"\),\s*(\d+),\s*(\d+),\s*(\d+)',read(world+'VillageOutpostRepairs.h'))}
if repairs!={'LumberMill':[2,2,0],'Quarry':[1,4,0],'IronMine':[3,6,0],'SulfurMine':[3,6,0],'HunterLodge':[5,4,300],'FishingCabin':[6,2,300],'WitchHut':[6,6,600],'SteamWorkshop':[8,10,800],'Observatory':[6,10,1000]}:issues.append('repairs')
files=[Path.home()/'Desktop/FPSGAME_游戏设计数据库.xlsx',Path('Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx')]
hashes=[hashlib.sha256(f.read_bytes()).hexdigest() for f in files]
if hashes[0]!=hashes[1]:issues.append('database mismatch')
sd=dict(scrolls=len(scrolls),prices=Counter(catalog[s['item']]['rarity'] for s in scrolls),families=result,tiers=tiers,weights=chests,dex=dex,repairs=repairs,hashes=hashes,issues=issues)
(root/'scope-current.json').write_text(json.dumps(sd,indent=2,ensure_ascii=False),'utf8')
print('scrolls',len(scrolls),'issues',issues,'database',hashes[0]==hashes[1])

if issues:raise SystemExit(1)
