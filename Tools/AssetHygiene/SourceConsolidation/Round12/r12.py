"""Twelfth source round. The historical Round8 IO module is reused in this process only."""
from pathlib import Path
import sys,os,hashlib,struct,ctypes as ct,json,time,zipfile,shutil
HERE=Path(__file__).resolve().parent
EIGHT=HERE.parent/'Round8'
sys.path.insert(1,str(EIGHT))
import r8
from r8 import ROOT,D,F,LIB,require,plain,files,sha,digest,alloc,ident,streams,now,dump,load,locked,savecopy,k
BATCH='Consolidation-20261231-1605'
NAS=Path('Y:/备份/FPSGAME_Consolidation-20261231_1605')
REC=F.parent/'StorageLayout'/BATCH
WORK=ROOT/'Work'/BATCH
r8.BATCH=BATCH;r8.NAS=NAS;r8.REC=REC;r8.WORK=WORK
archive=r8.archive
GROUPS={
 "Viper": [
  "Weapons/PitViperV2_20261218",
  "Weapons/ViperSlideRear_20261218",
  "Weapons/PistolBlade_20261218"
 ],
 "Eclipse": [
  "Weapons/ASH12EclipseX_20261215"
 ],
 "HK416": [
  "HK416Reworked20260930",
  "HK416CommonAttachments20260930"
 ],
 "Spellbook": [
  "SpellbookEvildeer20261009"
 ]
}
TARGETS=load(HERE/'scope.json')
NAMES={'Viper':'PitViperFit','Eclipse':'ASH12Eclipse','HK416':'HK416Attachments','Spellbook':'AlchemySpellbook'}
def edition(g):return NAMES[g]+'Collection_20261231'
def base(g):return F if g in ('Viper','Eclipse') else D
def indexfile(g):return LIB+'/Editions/'+edition(g)+'.json'
def primary(g):
    root=base(g)
    for folder in GROUPS[g]:
        for p in files(root/folder):yield p.relative_to(root).as_posix(),p
def check_scope(g,src):
    scope=set(TARGETS[g])
    require(len(scope)=={'Viper':12,'Eclipse':6,'HK416':15,'Spellbook':10}[g] and scope<=set(src),g)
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
    require(not (REC/g).exists() and not (NAS/g).exists() and not (WORK/g).exists(),g)
    archive(g,'Originals',src)
if __name__=='__main__':
    for g in sys.argv[1:]:backup(g)
