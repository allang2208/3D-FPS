"""Per-gun retirement with one custodian of shared assets. Never sweep a junction or a UE host."""
from pathlib import Path
import sys,os,shutil,hashlib,collections,zipfile,json,re,ctypes as ct,contextlib,struct,subprocess,time
HERE=Path(__file__).resolve().parent;T=HERE.parent
sys.path.insert(0,str(T/'Round17'))
from r17 import r8,ROOT,D,F,LIB,plain,files,require,now,load,dump,sha,digest,alloc,streams,locked,ident,savecopy,k,LEDGER,RF,P,W,UE,TOOLS,U,C,ARCH,ED,guard,table,rel,actual,jsontext,HAND,RAW,OW,OLDREVIEW,add_shared
from paths18 import *
WORK=ROOT/'Work'/BATCH;REC=P/'StorageLayout'/BATCH
BASE=D/LIB/'RifleEditions';PRIOR=REC.parent/'RifleCloseout-20261231-2105'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
ACCEPTED=W/'M4FamilyReloadAndTossFix_20261229/Accepted_Final/accepted_manifest.json'
PLANA=W/'PlanA_M16QBZASH12SlapFix_20261226/ue_import_receipt.json'
SLAPR3=P/'MW19BoltSlapR8Restore_20261226'
def record(g):return REC/g
def saved(g):return ARCH/(g+'_'+GUN[g]+'整枪')/BATCH
def work(g):return WORK/'Central'/g
def take(g):return WORK/'Harvest'/g
def edition(g):return BASE/(GUN[g]+'.json')
def fresh(g):return W/'RifleEditions'/GUN[g]
def plan(g):return work(g)/'Stage'
def vault(g,drive):return (ROOT if drive=='D'else RF)/'trash'/BATCH/g
def code(p):return p.read_text(encoding='utf-8-sig')
def public(p):return '/Game/'+p.relative_to(UE).with_suffix('').as_posix()
def package(n):return UE/(n.split('.')[0].removeprefix('/Game/')+'.uasset')
def scope(g):
    require(g in GUN,g)
    a=load(WORK/g/'scope.json');require(a['id']==g,a['id'])
    return a
NO={'work','trash','retiredsources','.git','__pycache__','host','padstaging','intermediate','deriveddatacache','binaries','saved','node_modules'}
def allowed(p):return (p.is_relative_to(ROOT)or p.is_relative_to(P)or p.is_relative_to(UE))and not NO.intersection(x.lower()for x in p.parts)
def walk(d,skips):
    require(d.is_dir()and d not in (ROOT,P,RF,F,UE,W,OW,D,TOOLS,U)and plain(d)and allowed(d),d)
    for root,dirs,fns in os.walk(d,topdown=True,onerror=lambda e:require(False,str(e))):
        p=Path(root)
        if any(n.lower().endswith('.uproject')for n in fns):
            dirs.clear();skips.add(p);continue
        for n in dirs.copy():
            x=p/n
            if n.lower()in NO or x.lstat().st_file_attributes&1024:
                skips.add(x);dirs.remove(n)
        for n in fns:
            x=p/n
            if n.endswith(('.pyc','.lock')):continue
            require(not x.lstat().st_file_attributes&1024,x);yield x
def expand(g):
    a=scope(g);inc=set();skips=set()
    for d in map(Path,a['roots']):
        if not allowed(d) and NO.intersection(x.lower()for x in d.parts):skips.add(d);continue
        inc.update(walk(d,skips))
    for n in ('extras','protected','candidates'):
        for p in map(Path,a[n]):
            if not allowed(p) and NO.intersection(x.lower()for x in p.parts):
                if n=='candidates'and 'BeforeV10'in p.parts and p.suffix=='.pyc'and p.is_relative_to(P/'HK416HeavyHydraulic_20261214'):
                    require(plain(p),p);inc.add(p)
                else:skips.add(p)
                continue
            require(allowed(p)and p.is_file()and not p.lstat().st_file_attributes&1024,p)
            inc.add(p)
    inc.update(package('/Game/Weapons/'+p)for p in RIGS[g].values())
    inc.update(animation_files(g,OW));inc.update(sound_files(g,OW))
    inc.update([RAW/'items.json',RAW/'gunsmith.json',RAW/'modular_outfits.json',ACCEPTED,PLANA])
    inc.update([p for p in (RAW/'Icons').glob(GID[g]+'*.png')])
    return inc,skips
def summary(g):
    inc,skips=expand(g);tot=collections.Counter()
    for p in inc:
        n=rel(p);tot['/'.join(n.split('/')[:3 if n.startswith('FData/')else 2])]+=p.stat().st_size
    print(g,len(inc),round(sum(tot.values())/2**30,2),len(skips),[(n,round(v/2**30,2))for n,v in tot.most_common(5)],flush=True)
if __name__=='__main__':
    for g in sys.argv[1:]:summary(g)
