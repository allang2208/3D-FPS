"""Paths and registration for non-firearm weapon sources. No game or ledger writes."""
from pathlib import Path
import sys,os,collections,hashlib,re,json,time,zipfile
HERE=Path(__file__).resolve().parent;T=HERE.parent
sys.path.insert(0,str(T/'Round8'))
import r8
from r8 import ROOT,D,F,LIB,plain,files,require,now,load,dump,sha,digest,alloc,streams,locked,ident,savecopy
RF=F.parents[1];P=F.parent;W=F/'Weapons';UE=RF/'Content';OW=UE/'Weapons'
RAW=UE/'ColdSteelData';C=ROOT/'Source/FPSGAME/Weapons'
BATCH='WeaponCloseout-20270101-0252'
WORK=ROOT/'Work'/BATCH
REC=P/'StorageLayout'/BATCH
NAS=RF/'RetiredSources'  # Exclude the entire archival tree from active inputs.
BASE=D/LIB/'WeaponEditions'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def rec(g):return REC/g
def stage(g):return WORK/'Central'/g/'Stage'
def fresh(g):return W/'WeaponEditions'/g
def edition(g):return BASE/(g+'.json')
def rel(p):
    if p.is_relative_to(ROOT):return p.relative_to(ROOT).as_posix()
    if p.is_relative_to(RF):return 'FData/'+p.relative_to(RF).as_posix()
    raise ValueError(p)
def actual(n):
    require(not Path(n).is_absolute() and not Path(n).drive and '..' not in Path(n).parts,n)
    p=RF/n[6:] if n.startswith('FData/')else ROOT/n
    return UE/p.relative_to(ROOT/'Content')if p.is_relative_to(ROOT/'Content')else p
CAT={
'SW01':('ue_rune_sword','AzureRunesword20260913','rune-sword','符文、长短握柄、检视与用户选定 V23 装备'),
'SW02':('ue_frost_crystal_sword','FrostCrystalSword20260915','frost-sword','魔晶、双层刃材、原厂与变体'),
'SW03':('ue_forged_steel_greatsword','ForgedSteelGreatsword20261120','forged-steel-greatsword','锻钢、实装剑柄及恢复后的母版'),
'SW04':('ue_highland_claymore','HighlandClaymore20260922','highland-claymore','高地双手剑专属装配与共享剑柄'),
'SW05':('ue_tang_dao','TangDao20261002','tang-dao','唐刀刀身、护手、握柄和配重'),
'SW06':('ue_xuanchi_zhenyue','XuanChiZhenYue20261004','xuanchi-zhenyue','玄螭镇岳专用部件与双手握点'),
'SW07':('ue_zhanmadao','Zhanmadao20261018','zhanmadao','斩马刀及破军重戟长柄，战锤动作供体单列'),
'HM01':('ue_steel_warhammer','SteelWarhammer20261014','warhammer','锻钢、重砸与专用锤头，保护第十三轮快击'),
'HM02':('ue_runebound_warhammer','RuneboundWarhammer20261022','runebound-warhammer','符文战锤、锤头座、符文及共用握柄'),
'HM03':('ue_thunder_god_hammer','ThunderGodHammer20261028','thunder-god-hammer','雷神之锤、嵌地和特殊锤头'),
'OH01':('ue_kukri','Kukri20261020','kukri','弯刀左右手、双持及混持'),
'OH02':('ue_tactical_hatchet','TacticalHatchet20261101','tactical-hatchet','战斧左右手、月牙刃与混持'),
'OH03':('ue_crystal_dagger','CrystalDagger20261206','crystal-dagger','晶牙匕首左右手与刃件'),
'OH04':('ue_wooden_torch','WoodenTorch20261122','','火把主手、副手和照明挂点'),
'SH01':('ue_wooden_buckler','Shields','wooden-buckler','小圆盾副手、盾芯、包边与绑带'),
'BW01':('bow_dark','DarkBow20260925','','猎手弓、箭台与原厂瞄具'),
'BW02':('bow_woodsteel','WoodSteelLongbow20261026','','高地弓、观峰镜与回声分支'),
'BW03':('bow_frontier_compound','FrontierCompoundBow','','复合弓、滑轮和持箭轴'),
'ST01':('ue_apprentice_staff','ApprenticeStaff20260927','','学徒长杖、杖冠、照明和尾坠'),
'BK01':('ue_alchemy_spellbook','SpellbookEvildeer20261009','','元素魔法书、左右手和保护项 V23 翻转'),
'TL01':('tool_axe','','axe','伐木斧与锤类共用动作及工具专属改造'),
'TL02':('tool_pickaxe','','pickaxe','矿镐与专属头部、握柄'),
'TL03':('tool_fishing_rod','','','装备槽竹竿、抛投与收线')}
def catalog(g):return {'ST':'staffs','TL':'production_tools','BW':'bows'}.get(g[:2],'items')
def gunsmith(g):
    if g in ('BK01','TL03','OH04'):return ''
    return CAT[g][2]+'-gunsmith' if g[:2]in ('OH','HM') else {'SW':'melee','ST':'staff','SH':'shield','BW':'bow','TL':'tool'}[g[:2]]+'-gunsmith'
def config(g):return [RAW/(k+'.json')for k in [catalog(g),gunsmith(g),CAT[g][2]+'-modules' if CAT[g][2]else'']if k]
def key(g):return 'WP-'+g+'-R01'
def title(g):return load(RAW/(catalog(g)+'.json'))[CAT[g][0]]['name']
