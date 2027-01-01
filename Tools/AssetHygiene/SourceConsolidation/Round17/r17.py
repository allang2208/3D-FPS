"""Rifle ledger. One project at a time. Inventory never follows production junctions."""
from pathlib import Path
import sys,os,json,struct,ctypes as ct,contextlib,hashlib,csv,re,time,shutil,collections,zipfile,zlib
HERE=Path(__file__).resolve().parent;T=HERE.parent
sys.path[:0]=[str(T/n)for n in ('Round8','Round16','Round14')]
import r8
from r8 import ROOT,D,F,LIB,plain,files,require,now,load,dump,sha,digest,alloc,streams,locked,ident,savecopy,k
from r16 import LEDGER,RF,P,W,UE,TOOLS,U,C,ARCH,PREV,ED,guard,table,rel,actual,jsontext
BATCH='RifleCloseout-20261231-2105'
REC=P/'StorageLayout'/BATCH;WORK=ROOT/'Work'/BATCH
GUN={'AKM':'AR01_AKM整枪','A762':'AR02_A762整枪'}
ROOTS={'AKM':'AR01','A762':'AR02'}
BANK=UE/'Weapons/AKM_MW19_R1'
LIBRARY=W/'AKM_MW19_20261218'
MW=LIBRARY/'Game_R1/Receipts'
PREVIOUS=REC.parent/'Retirement-20261231-1733/RifleGrip'
R11=REC.parent/'Consolidation-20261231-1538/A762'
R16=REC.parent/'Retirement-20261231-1902/C-06'
R15=REC.parent/'Retirement-20261231-1832/B-03/Retirement-20261231-1832'
OLDREVIEW=REC.parent/'RifleReview-20261231-1944'
HAND=D/'BareSkinV10_20261226/Master'
RAW=UE/'ColdSteelData'
OW=UE/'Weapons'
def saved(g):return ARCH/GUN[g]/BATCH
def record(g):return REC/g
def plan(g):return WORK/g/'Stage'
def edition(g):return D/LIB/'RifleEditions'/(g+'.json')
def fresh(g):return W/'RifleEditions'/g
def vault(g,drive):return (ROOT if drive=='D'else RF)/'trash'/BATCH/g
def donor_files():
    old=load(PREVIOUS/'links-after.json')['rifles']
    a=D/'A762Meshy20260920/Integration/authoring.json';b=D/'A762Meshy20260920/Accessories05/animations.json'
    pairs={**{'base/'+key:r for key,r in load(a)['animations'].items()},**{'grips/'+key:r for key,r in load(b).items()}}
    require(pairs==old['consumer_map'] and len(pairs)==61,'A762 reader update')
    sources={Path(v['source'])for v in pairs.values()}
    require(len(sources)==46 and {p.relative_to(D).as_posix():sha(p)for p in sources}==old['a762_sources'],'donor change')
    return {a,b,*sources}
def prerequisites(g):
    links=load(PREVIOUS/'links-after.json')['rifles']
    require(links['bindings'][g]['bank']=={p.relative_to(UE).as_posix():sha(p)for p in files(BANK/g)if p.suffix=='.uasset'},'MW19 baseline differs')
    retained=[PREVIOUS/'links-after.json',PREVIOUS/'eligible.json',R15/'completed.json',R16/'completed.json',R11/'routes-after.json',R11/'accessories.json']
    for receipt in [PREVIOUS/'eligible.json',R15/'completed.json',R16/'completed.json']:
        r=load(receipt);v=r.get('details',r)
        require(v['pre']==v['post'],receipt)
        for p,h in v['published'].items():
            if p.endswith('README.md'):continue
            require(sha(Path(p))==h,p)
    return set(retained)
def roots(g):
    require(g in GUN,g)
    out=[]
    for d in (D,W,P,U,TOOLS,OW):
        for p in sorted(d.iterdir()):
            if not p.is_dir()or p.lstat().st_file_attributes&1024 or not p.name.startswith(g):continue
            if p==BANK:continue
            out.append(p)
    out.extend([BANK/g,BANK/'Audio',HAND,W/'RearGripUnifiedStandard_20261225/LowerSealAudit_20261229',OW/'RearGripUGR2/Grips'])
    if g=='AKM':
        out.extend([D/'RifleQuickMelee20260919/AKM',OW/'AttachmentFinish20260913/AKM'])
    else:
        out.extend([LIBRARY/'Game_R1/Receipts',U/'RailLock_20261219/Direct_R3'])
    return out
def walk(d):
    require(plain(d),d)
    for p in files(d):
        if '__pycache__'in p.parts or p.suffix in ('.pyc','.lock') :continue
        yield p
def source_refs(g):
    source=ROOT/'Source/FPSGAME'
    out={p for p in C.iterdir()if p.is_file()and p.name.startswith(('AKM','A762','LongGunAudio','LongGunReloadAudio','RailLock','WeaponMagazineDrop','RearGripStandardSRGI1','M4DrumVisual','ResonanceGripR2','TacticalDeviceComponent','RedLaserAssets','WeaponOwnershipPreload','PhantomRearGripVisual'))}
    out.update(p for p in files(source)if p.suffix in ('.cpp','.h','.inl')and p.stat().st_size<4*2**20 and any(t in p.name for t in ('SmartTurret','VillageGuard','GunsmithVisual','ThirdPersonWeapon','WeaponPickup','WeaponDrop','InventoryWeapon','CharacterInitialization')))
    return out
def extras(g):
    out={RAW/'gunsmith.json',RAW/'items.json',RAW/'combat-weapon-formulas.json',LEDGER,OLDREVIEW/'snapshot-files.csv',PREV/'retirement-files.csv',T/'rebuild.py',T/'checkout.py',T/'restore_collection.py'}
    out.update(donor_files());out.update(prerequisites(g));out.update(source_refs(g))
    other='A762'if g=='AKM'else 'AKM'
    out.update(files(BANK/other))
    out.add(OW/'M4HK416Replica/SK_M4_HK416_Skeleton.uasset')
    out.update([OW/'ExtMagContinuity20260919/SM_ExtMag_AKM40_Continuous.uasset',OW/'DroppedMagazines_20261218'/('SM_DropMag_'+g.lower()+'.uasset')])
    for n in ('ResonanceGrip_20261220','PrismHandstop_20261220','CantedGrip_20261220','VerticalGrips_20261220','TacticalDevices20260913','MuzzleBrakes_20261220','Suppressors_20261220','DroppedMagazines_20261218','GunAssemblyCatalog20260928'):
        d=OW/n
        if d.is_dir():out.update(p for p in files(d)if g.lower()in p.name.lower()or g in p.parts or p.stem=='SM_FL01_Direct_Std')
    for p in files(RAW):
        if p.suffix in ('.png','.uasset') and g.lower()in p.name.lower():out.add(p)
    for n in ('akm','a762'):
        d=UE/'Building/GunAssemblyCatalog20260928'/n
        if d.exists():out.update(files(d))
    if g=='A762':
        for n in ('AKM','AKMIronSturgeon/KineticV2/Audio'):
            out.update(p for p in files(OW/n)if 'Audio'in str(p))
        for x in load(R11/'accessories.json').values():out.add(Path(x['source']))
    return out
def add_shared(out):
    for root in (D,F):
        refs={p.relative_to(root).as_posix()for p in out if p.is_relative_to(root)and p.suffix=='.blend'}
        for idx in (root/LIB/'Editions').glob('*.json'):
            obj=load(idx)
            for n,r in obj.get('sources',{}).items():
                if n not in refs or not r.get('recipe'):continue
                recipe=root/r['recipe'];require(sha(recipe)==r['recipe_sha256']and sha(root/n)==r['sha256'],n)
                out.update([recipe,idx])
                for _,im,_,_ in json.loads(zlib.decompress(recipe.read_bytes()))['images']:out.add(root/im)
                for dep in r['dependencies']:
                    p=root/obj['shared'][dep]['source'];out.add(p)
                    if p!=root/dep:out.add(root/dep)
def inventory(g):
    out=set(p for d in roots(g)for p in walk(d));out.update(extras(g));add_shared(out)
    require(all(plain(p)and p.is_file()for p in out),'source location')
    return {rel(p):p for p in out}
def receipt(g,prefix=''):
    d=record(g);a=saved(g);n=prefix+'manifest.json';f=prefix+'verified.json'
    stamp=load(d/f)
    require(load(a/f)==stamp and stamp['batch']==BATCH and Path(stamp['archive']).parent==a and Path(stamp['archive']).stat().st_size==stamp['stored'],f)
    require(sha(d/n)==sha(a/n)==stamp['manifestSHA256'],n)
    return load(d/n)
def archive(g,kind,sources):
    require(saved(g).resolve()==saved(g),g)
    r8.BATCH=BATCH;r8.NAS=ARCH/GUN[g];r8.REC=record(g)/'transfer'
    require(shutil.disk_usage(ARCH).free>sum(p.stat().st_size for p in sources.values())+10*2**30,'space')
    class Status:
        def write(self,s):return sys.__stdout__.write(s.replace('reading back from Y','reading back from F'))
        def flush(self):sys.__stdout__.flush()
    with contextlib.redirect_stdout(Status()):r8.archive(BATCH,kind,sources)
    prefix={'Originals':'','Master':'master-','Inputs':'inputs-'}[kind]
    for suffix in ('manifest.json','verified.json'):
        p=record(g)/'transfer'/BATCH/(prefix+suffix)
        require(sha(p)==sha(saved(g)/p.name),p)
        p.rename(record(g)/p.name)
    receipt(g,prefix)
def first(g):
    if g=='A762':
        rr=record('AKM')
        require((rr/'completed.json').exists(),'AKM must be closed first')
        if not (rr/'ledger.json').exists():
            pending=load(rr/'ledger-pending.json')
            require(sha(Path(pending['staged']))==pending['after']and pending['group']=='AKM','reviewed tracker')
    require(not any(p.exists()for p in [saved(g),record(g),WORK/g,edition(g),fresh(g)]),'already started')
    manifest=inventory(g)
    print(now(),g,len(manifest),sum(p.stat().st_size for p in manifest.values())//2**20,flush=True)
    if 'backup'in sys.argv:archive(g,'Originals',manifest)
if __name__=='__main__':first(sys.argv[1])
