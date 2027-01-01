"""Per-item inventories for the rifle ledger. Never follow project junctions."""
from pathlib import Path
import sys,os,re,json,time,ctypes as ct,hashlib,shutil,collections,csv,zipfile,zlib
HERE=Path(__file__).resolve().parent
T=HERE.parent
sys.path.insert(1,str(T/'Round8'))
sys.path.insert(2,str(T/'Round14'))
import r8
from r8 import ROOT,D,F,LIB,require,plain,files,sha,digest,alloc,ident,streams,now,dump,load,locked,savecopy,k
BATCH='Retirement-20261231-1832'
ROOT_F=F.parents[1]
ARCH=ROOT_F/'RetiredSources/待转存NAS/武器/自动步枪'
REC=F.parent/'StorageLayout'/BATCH
WORK=ROOT/'Work'/BATCH
TRASH=ROOT/'trash'/BATCH
UE=ROOT_F/'Content'
LEDGER=ROOT/'Docs/Production/outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx'
OLD=REC.parent/'Retirement-20261231-1733/RifleGrip'
PREV=REC.parent/'VersionRetirementReview-20261231-1633'
ED=D/LIB/'Editions'
A=D/'AKMGripReturn20260911'
K=D/'M4QuickMeleeRefine20260919K'
N=D/'M4QuickMeleeRefine20260919N'
COMMON=D/'RifleQuickMeleeShared'
POLISH=D/'AKMReloadPolish20260911'
ATT=D/'AKMAttachments20260911'
ARM=D/'AKMArmSupport20260911'
GUN={'B-03':'B-03_AKM回握','B-07':'B-07_M4A1快速近战'}
PROFILES=['Base','Angled','Canted','Drum','Prism','Vertical']
READERS=[D/n for n in ('HK416QuickMelee20261008/author_motion.py','PKMLowpoly20260922/Melee24/author_melee.py',
    'QBZ191QuickMeleeGrip20260919O/author.py','RifleQuickMelee20260924/prepare.py','RifleQuickMelee20260924/author.py',
    'RifleQuickMelee20260919/author_rifles.py','SVDCompletion20260923/tactical_actions.py')]
def scope(g):
    require(g in GUN,g)
    return 'AKMCoreCollection_20261231'if g=='B-03'else 'M4Collection_20261229'
def index(g):return ED/(scope(g)+'.json')
def active(g):return A/'Final' if g=='B-03'else N
def plan(g):return WORK/g/'Stage'
def profile(g):return active(g)/'production.json'
def saved(g):return ARCH/GUN[g]/BATCH
def rel(p):
    if p.is_relative_to(ROOT):return p.relative_to(ROOT).as_posix()
    if p.is_relative_to(ROOT_F):return 'ExternalF/'+p.relative_to(ROOT_F).as_posix()
    raise ValueError(p)
def targets(g):
    with (PREV/'retirement-files.csv').open(encoding='utf-8-sig')as f:
        return {Path(v['物理文件']):v for v in csv.DictReader(f)if v['编号']==g}
def archive(g,stem,sources):
    r8.BATCH=BATCH;r8.NAS=ARCH/GUN[g];r8.REC=REC/g
    require(shutil.disk_usage(ARCH).free>sum(p.stat().st_size for p in sources.values())+5*2**30,g)
    r8.archive(BATCH,stem,sources)
def record(g):return REC/g/BATCH
def roots(g):
    if g=='B-03':return [A,ATT,ARM,POLISH]
    return [K,N,*dict.fromkeys(p.parent for p in READERS)]
def walk(g):
    for root in roots(g):
        for p in root.iterdir():
            if p.name in ('ImportHost','__pycache__') or p.suffix=='.pyc':continue
            for q in files(p):
                if '__pycache__'not in q.parts and q.suffix!='.pyc':yield q
def photos(g):
    w=UE/'Weapons'
    folders=[w/'AKM_MW19_R1',w/'SVD_MW19_20261223', w/'A762']
    if g=='B-03':folders.extend([w/'AKMIntegration/SovietFab'])
    else:folders.extend([w/'M4QuickMeleeReplica20260919',w/'M4A1_MW19_R8'])
    return [p for folder in folders for p in files(folder) if p.suffix in ('.uasset','.uexp','.ubulk')]
def donor_files():
    ref=load(OLD/'links-after.json')['rifles']
    a=D/'A762Meshy20260920/Integration/authoring.json'
    b=D/'A762Meshy20260920/Accessories05/animations.json'
    actual={**{'base/'+key:r for key,r in load(a)['animations'].items()},**{'grips/'+key:r for key,r in load(b).items()}}
    require(ref['consumer_map']==actual and len(actual)==61,'consumer change')
    paths={Path(v['source'])for v in actual.values()}
    require(len(paths)==46 and {p.relative_to(D).as_posix():sha(p) for p in paths}==ref['a762_sources'],'donor drift')
    require(not paths.intersection(targets('B-03')|targets('B-07')),'target is a donor')
    return {a,b,*paths}
def support(out):
    scenes={p.relative_to(D).as_posix()for p in out if p.is_relative_to(D)and p.suffix=='.blend'}
    for idx in ED.glob('*.json'):
        obj=load(idx)
        for n,r in obj.get('sources',{}).items():
            if n not in scenes or not r.get('recipe'):continue
            p=D/r['recipe']
            require(sha(p)==r['recipe_sha256']and sha(D/n)==r['sha256'],n)
            out.update([p,idx])
            for _,im,_,_ in json.loads(zlib.decompress(p.read_bytes()))['images']:out.add(D/im)
            for dep in r['dependencies']:
                origin=obj['shared'][dep]
                require(sha(D/origin['source'])==origin['sha256'],dep)
                out.add(D/origin['source'])
                if origin['source']!=dep:out.add(D/dep)
def inventory(g):
    out=set(walk(g))
    if g=='B-07':
        out.update([Path(v['source']) for v in load(K/'authoring.json')['profiles'].values()])
        out.add(D/'RifleStockMelee20260918/author_quickcombat.py')
        require(not COMMON.exists(),COMMON)
    out.update(donor_files())
    out.update([OLD/'links-after.json',PREV/'retirement-files.csv',LEDGER,index(g),T/'rebuild.py',T/'checkout.py',T/'restore_collection.py'])
    out.update(photos(g))
    support(out)
    return {rel(p):p for p in out}
def original(g):
    require(not any(q.exists()for q in (saved(g),record(g),WORK/g,TRASH/g)),g)
    take=inventory(g);scope0=targets(g);idx=load(index(g))
    require(len(scope0)==(7 if g=='B-03'else 6),g)
    for p,r in scope0.items():
        require(rel(p)in take and sha(p)==r['当前SHA256']==idx['sources'][p.relative_to(D).as_posix()]['sha256']and p.drive+ident(p)['id']==r['卷和文件ID']and not streams(p)and ident(p)['links']==1,p)
    if g=='B-03':
        keep,=targets('P-03')
        require(set((A/'Baked').rglob('*.blend'))==set(scope0)|{keep}and keep.relative_to(D).as_posix()in idx['primary'],keep)
    else:require(set(K.rglob('*.blend'))==set(scope0),'K')
    print(now(),g,len(take),sum(p.stat().st_size for p in take.values()),flush=True)
    if 'backup' in sys.argv:archive(g,'Originals',take)
if __name__=='__main__':original(sys.argv[1])
