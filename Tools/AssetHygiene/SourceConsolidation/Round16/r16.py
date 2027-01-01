"""Scoped backups for ledger C-06 and C-07. Read-only enumeration, no UE changes."""
from pathlib import Path
import sys,os,re,json,time,ctypes as ct,hashlib,shutil,collections,csv,zipfile,zlib
HERE=Path(__file__).resolve().parent
T=HERE.parent
sys.path[:0]=[str(T/n)for n in ('Round8','Round14')]
import r8
from r8 import ROOT,D,F,LIB,require,plain,files,sha,digest,alloc,ident,streams,now,dump,load,locked,savecopy,k
BATCH='Retirement-20261231-1902'
RF=F.parents[1];P=F.parent;W=F/'Weapons';UE=RF/'Content';TOOLS=ROOT/'Tools';U=TOOLS/'Weapons';C=ROOT/'Source/FPSGAME/Weapons'
ARCH=RF/'RetiredSources/待转存NAS/武器/自动步枪'
REC=P/'StorageLayout'/BATCH
WORK=ROOT/'Work'/BATCH
LEDGER=ROOT/'Docs/Production/outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx'
PREV=REC.parent/'VersionRetirementReview-20261231-1633'
GUN={'C-06':'C-06_AKM铁鲟装轨','C-07':'C-07_M16A2冲刺'}
IRO=W/'AKMIronSturgeon';R=IRO/'Meshy_EmberRailgun_20261223/V4_UE_Master';AK=R/'FBX/Backup_PreTacticalRail'
R25=U/'AKMFireLanceR25_20261223';RAIL=R25/'add_firelance_v4_tactical_rail.py'
LG='LegendaryIronSightAudit_20261225';V5=W/LG;UP=U/LG/'upgrade_firelance_and_dawn_blender.py'
M=D/'M16SprintDoorWrist20261002';SP=M/'Sprint';MS=SP/'BeforePackages';BASE=D/'M4TacticalSprint20260915'
MW='M16A2_MW19_20261218';TRACKS=W/MW/'Game_R1';HIST=P/MW/'Game_R1'
ED=D/LIB/'Editions'
ASM=D/'WeaponAnimationSharing20261001'
KIN='AKMFireLanceKineticV2_20261225'
def root(g):return AK if g=='C-06'else MS
def vault(g):return (RF if g=='C-06'else ROOT)/'trash'/BATCH/g
def saved(g):return ARCH/GUN[g]/BATCH
def record(g):return REC/g
def plan(g):return WORK/g/'Stage'
def profile(g):return (R25/'production_rail.json'if g=='C-06'else SP/'production_sprint.json')
def rel(p):
    if p.is_relative_to(ROOT):return p.relative_to(ROOT).as_posix()
    if p.is_relative_to(RF):return 'FData/'+p.relative_to(RF).as_posix()
    raise ValueError(p)
def actual(n):return RF/n[6:] if n.startswith('FData/')else ROOT/n
def targets(g):
    with (PREV/'retirement-files.csv').open(encoding='utf-8-sig')as f:
        return {Path(v['物理文件']):v for v in csv.DictReader(f)if v['编号']==g}
def table(p):return {q.relative_to(p).as_posix():q for q in files(p)}
def jsontext(d):return json.dumps(d,ensure_ascii=False,indent=1)+'\n'
def guard(p):
    require(plain(p)and p.is_file()and p.stat().st_nlink==1 and not streams(p)and not(p.stat().st_file_attributes&1),p)
    locked(p)
def receipt(g,prefix=''):
    r=record(g);folder=saved(g);p=prefix+'verified.json';n=prefix+'manifest.json'
    doc=load(r/p)
    require(load(folder/p)==doc and doc['batch']==BATCH and Path(doc['archive']).parent==folder and Path(doc['archive']).stat().st_size==doc['stored'],p)
    require(doc['manifestSHA256']==sha(r/n)==sha(folder/n),n)
    return load(r/n)
def archive(g,stem,sources):
    require(g in GUN and saved(g).resolve()==saved(g),g)
    r8.BATCH=BATCH;r8.NAS=ARCH/GUN[g];r8.REC=REC/g/'native'
    require(shutil.disk_usage(ARCH).free>sum(p.stat().st_size for p in sources.values())+3*2**30,g)
    # Round 8's generic step caption refers to its original NAS destination. Resolve here to the actual F receipt.
    import contextlib
    class Status:
        def write(self,s):return sys.__stdout__.write(s.replace('reading back from Y','reading back from F'))
        def flush(self):sys.__stdout__.flush()
    with contextlib.redirect_stdout(Status()):r8.archive(BATCH,stem,sources)
    tag={'Originals':'','Inputs':'inputs-','Master':'master-'}[stem]
    for name in ('manifest.json','verified.json'):
        p=record(g)/'native'/BATCH/(tag+name)
        require(sha(p)==sha(saved(g)/p.name),p)
        p.rename(record(g)/p.name)
    receipt(g,tag)
def roots(g):
    if g=='C-06':
        return [IRO,R25,U/LG,V5,U/KIN,W/KIN,W/'AKMTacticalDirectR3_20261223',UE/'Weapons/AKMIronSturgeon',UE/'Weapons/LegendaryIronSights_20261225',UE/'Weapons/AKM_MW19_R1']
    return [M,BASE,D/'M16UniversalAttachments20260920',D/'M16Gameplay20260919',ASM,TOOLS/MW,TRACKS,UE/'Weapons/M16A2',UE/'Weapons/AnimationProfiles20261001/ue_m16a2',U/'PlanA_M16QBZASH12SlapFix_20261226']
def scope(g):
    bucket={p for q in roots(g)for p in files(q)if '__pycache__'not in p.parts and p.suffix!='.pyc'}
    bucket.update([LEDGER,PREV/'retirement-files.csv',T/'rebuild.py',T/'checkout.py',T/'restore_collection.py',UE/'ColdSteelData/gunsmith.json'])
    if g=='C-06':
        bucket.update(C.glob('AKMFireLance*'));bucket.update([C/'AKMRedRidge.h',C/'AKMMW19Assets.h'])
        bucket.update(files(UE/'Weapons/AKMCrystalShield')if (UE/'Weapons/AKMCrystalShield').exists()else [])
        for n in ('A762Meshy20260920/Integration/authoring.json','A762Meshy20260920/Accessories05/animations.json'):bucket.add(D/n)
    else:
        bucket.update([C/'WeaponGripProfile.cpp',C/'WeaponGripProfile.h',C/'M16MW19.h',C/'M4TacticalSprintComponent.cpp',HIST/'published.json',HIST/'summary.json',ROOT/'Docs/Weapons/m16-sprint-door-wrist-20261002.md'])
        for folder in (M/'Wrist',D/'M16Repair20261002/NeutralBind',HIST/'Recipe',P/MW/'Review_R1/Recipe'):bucket.update(files(folder))
        bucket.update(x for x in HIST.iterdir()if x.is_file()and x.suffix=='.json')
        for folder in (UE/'Weapons/M4A1_MW19_R8',UE/'Weapons/AnimationProfiles20261001'):
            bucket.update(p for p in files(folder) if 'sprint'in p.name.lower() or p.stem.startswith('DA_'))
    base=F if g=='C-06'else D
    referenced={p.relative_to(base).as_posix()for p in bucket if p.is_relative_to(base)and p.suffix=='.blend'}
    for idx in (base/LIB/'Editions').glob('*.json'):
        obj=load(idx)
        for key,row in obj.get('sources',{}).items():
            if key not in referenced or not row.get('recipe'):continue
            p=base/row['recipe'];require(sha(p)==row['recipe_sha256']and sha(base/key)==row['sha256'],key)
            bucket.update([p,idx])
            for _,im,_,_ in json.loads(zlib.decompress(p.read_bytes()))['images']:bucket.add(base/im)
            for dep in row['dependencies']:
                r=obj['shared'][dep];p=base/r['source'];require(sha(p)==r['sha256'],p);bucket.add(p)
                if r['source']!=dep:bucket.add(base/dep)
    return {rel(p):p for p in bucket}
def first(g):
    require(g in GUN and not any(p.exists()for p in (WORK/g,saved(g),vault(g),record(g))),g)
    fileset=scope(g);expected=targets(g)
    require(set(files(root(g)))==set(expected)and len(expected)==(2 if g=='C-06'else 23),g)
    for p,v in expected.items():
        require(sha(p)==v['当前SHA256']and p.drive+ident(p)['id']==v['卷和文件ID']and rel(p)in fileset,p)
        guard(p)
    print(now(),g,len(fileset),sum(p.stat().st_size for p in fileset.values()),flush=True)
    if 'backup'in sys.argv:archive(g,'Originals',fileset)
if __name__=='__main__':first(sys.argv[1])
