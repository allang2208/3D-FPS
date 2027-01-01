"""Tenth source round. The historical Round8 IO module is reused in this process only."""
from pathlib import Path
import sys,os,hashlib,struct,ctypes as ct,json,time,zipfile,shutil
HERE=Path(__file__).resolve().parent
EIGHT=HERE.parent/'Round8'
sys.path.insert(1,str(EIGHT))
import r8
from r8 import ROOT,D,F,LIB,require,plain,files,sha,digest,alloc,ident,streams,now,dump,load,locked,savecopy,k
BATCH='Consolidation-20261231-1504'
NAS=Path('Y:/备份/FPSGAME_Consolidation-20261231_1504')
REC=F.parent/'StorageLayout'/BATCH
WORK=ROOT/'Work'/BATCH
r8.BATCH=BATCH;r8.NAS=NAS;r8.REC=REC;r8.WORK=WORK
archive=r8.archive
GROUPS={
  "Dungeon": [
    "DungeonRuinEarthwork20260921",
    "DungeonDataArchive20260930",
    "DungeonAnatomyTheatre20261001",
    "DungeonFlueGasStation20261001",
    "DungeonCargoWarehouse20261001",
    "DungeonWallDamage20260923",
    "DungeonRouteRepairs20260922",
    "DungeonFinalReward20260923"
  ],
  "Belts": [
    "TacticalMagazineBelt20261024",
    "MeleeCombatBelt20261025",
    "CombatBeltsIntegration20261025",
    "BeltIcons20261025",
    "LeatherQuiverBelt20261025",
    "ArcaneConduitBelt20261025"
  ],
  "Lords": [
    "Monsters/AbyssalChoirMatriarch",
    "Monsters/ChestSerpentMimic"
  ],
  "Bow": [
    "Weapons/FrontierCompoundBow20261122"
  ]
}
NAMES={'Dungeon':'FacilityAnnex','Belts':'CombatBelts','Lords':'ChoirAndChestSerpent','Bow':'FrontierCompoundBow'}
TARGETS=load(HERE/'scope.json')
def edition(g):return NAMES[g]+'Collection_20261231'
def base(g):return F if g in ('Lords','Bow') else D
def indexfile(g):return LIB+'/Editions/'+edition(g)+'.json'
LINKS={'Dungeon':{'DungeonWallDamage20260923/Sources/FabOriginal':'Environment/DungeonWallDamage20260923/FabOriginal'},
       'Belts':{'TacticalMagazineBelt20261024/Delivery':'Equipment/TacticalMagazineBelt20261024/Delivery'},
       'Lords':{},'Bow':{'FrontierCompoundBow20261122':'Weapons/FrontierCompoundBow20261122'}}
def junctions(g):
    links={}
    for n,real in LINKS[g].items():
        link=D/n
        require(link.lstat().st_file_attributes&1024 and link.resolve(strict=True)==F/real and plain(F/real),link)
        links[str(link)]=dict(target=str(F/real),link=str(os.readlink(link)))
    return links
def primary(g):
    root=base(g)
    links=junctions(g)
    if (REC/g/'junctions.json').exists():require(load(REC/g/'junctions.json')==links,g)
    for folder in GROUPS[g]:
        require(plain(root/folder),folder)
        for h,ds,fs in os.walk(root/folder,onerror=lambda e:require(False,e)):
            ds.sort()
            for d in ds.copy():
                p=Path(h)/d
                if p.lstat().st_file_attributes&1024:
                    require(str(p) in links,p)
                    ds.remove(d)
            for n in sorted(fs):
                p=Path(h)/n
                require(not p.lstat().st_file_attributes&1024,p)
                yield p.relative_to(root).as_posix(),p
def check_scope(g,src):
    scope=set(TARGETS[g])
    require(len(scope)=={'Dungeon':17,'Belts':14,'Lords':19,'Bow':11}[g] and scope<=set(src),g)
    require(all(k.endswith('.blend') and not any(t in k.lower() for t in ['a762','akm','g18','railcart','belltail']) for k in scope),g)
    for idx in (base(g)/LIB/'Editions').glob('*.json'):
        if idx==base(g)/indexfile(g):continue
        d=load(idx)
        for key in ['sources','held','inputs','shared','preserved']:
            require(not scope.intersection(d.get(key,{})),(idx,key))
        require(not scope.intersection(item.get('source') for item in d.get('shared',{}).values() if isinstance(item,dict)),idx)
def backup(g):
    require(g in GROUPS and NAS.parent.is_dir(),g)
    src=dict(primary(g));check_scope(g,src)
    require(not (base(g)/indexfile(g)).exists(),g)
    require(shutil.disk_usage(NAS.parent).free>sum(p.stat().st_size for p in src.values())+2**30,g)
    dump(REC/g/'junctions.json',junctions(g))
    archive(g,'Originals',src)
if __name__=='__main__':
    for g in sys.argv[1:]:backup(g)
