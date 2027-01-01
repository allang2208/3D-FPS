"""Ninth source round. The historical Round8 IO module is reused in this process only."""
from pathlib import Path
import sys,os,hashlib,struct,ctypes as ct,json,time,zipfile,shutil
HERE=Path(__file__).resolve().parent
EIGHT=HERE.parent/'Round8'
sys.path.insert(1,str(EIGHT))
import r8
from r8 import ROOT,D,F,LIB,require,plain,files,sha,digest,alloc,ident,streams,now,dump,load,locked,savecopy,k
BATCH='Consolidation-20261231-1316'
NAS=Path('Y:/备份/FPSGAME_Consolidation-20261231_1316')
REC=F.parent/'StorageLayout'/BATCH
WORK=ROOT/'Work'/BATCH
r8.BATCH=BATCH;r8.NAS=NAS;r8.REC=REC;r8.WORK=WORK
archive=r8.archive
ARMS=['AKMReloadPolish20260911','AKMIntegration20260910','AKMGripReturn20260911','AKMDrumFreeDrop20260920','AKMBridgeRefine20260911','AKMAttachments20260911','AKMArmSupport20260911']
MOTION=['AKMA762GripTwist20260925','ExtMagContact20260919','RifleQuickMelee20260919','RifleTacticalSprint20260915']
STOCKS=sorted(k for n in ['Stocks','Grips'] for k,v in load(D/LIB/'Editions'/(n+'Collection_20261229.json'))['held'].items() if v=='AKM branch')
GROUPS={'Core':ARMS,'Motion':MOTION,'Furniture':sorted({k.split('/')[0]for k in STOCKS}),'Lance':['Weapons/AKMIronSturgeon']}
NAMES={'Core':'AKMCore','Motion':'AKMHandChannels','Furniture':'AKMFurniture','Lance':'AKMFireLance'}
def edition(g):return NAMES[g]+'Collection_20261231'
def base(g):return F if g=='Lance' else D
def indexfile(g):return LIB+'/Editions/'+edition(g)+'.json'
def primary(g):
    root=base(g)
    ignored={}
    def fail(err):raise err
    for folder in GROUPS[g]:
        require(plain(root/folder),folder)
        for sub,ds,fs in os.walk(root/folder,onerror=fail):
            for name in list(ds):
                path=Path(sub)/name
                if path.lstat().st_file_attributes&1024:
                    require(path.name=='Content' and path.parent.name=='ImportHost',path)
                    ignored[str(path)]=str(os.readlink(path))
                    ds.remove(name)
            for name in sorted(fs):
                path=Path(sub)/name
                require(not path.lstat().st_file_attributes&1024,path)
                yield path.relative_to(root).as_posix(),path
    inventory=REC/g/'junctions.json'
    if inventory.is_file():require(load(inventory)==ignored,'new or changed junctions')
    else:dump(inventory,ignored)
def selected(g,rel):
    if not rel.endswith('.blend'):return False
    items=Path(rel).parts
    if g=='Furniture':return rel in STOCKS
    if g=='Motion':
        if items[0]==MOTION[0]:return items[1:3]==('v4','AKM')
        if items[0]==MOTION[1]:return items[-1].startswith(('A_AKM_ExtContact_', 'Pose_A_AKM_ExtContact_'))
        return items[1]=='AKM'
    return not any(s.lower() in {'original','backup','before','vendor','reference','references'} for s in items)
if __name__=='__main__':
    for g in sys.argv[1:]:
        require(g in GROUPS,g)
        require(NAS.parent.is_dir(),'NAS is not available')
        src=dict(primary(g))
        print(g,len(src),'scenes to review',sum(selected(g,n) for n in src),now(),flush=True)
        archive(g,'Originals',src)
