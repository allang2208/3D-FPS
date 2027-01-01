"""Eleventh source round. The historical Round8 IO module is reused in this process only."""
from pathlib import Path
import sys,os,hashlib,struct,ctypes as ct,json,time,zipfile,shutil
HERE=Path(__file__).resolve().parent
EIGHT=HERE.parent/'Round8'
sys.path.insert(1,str(EIGHT))
import r8
from r8 import ROOT,D,F,LIB,require,plain,files,sha,digest,alloc,ident,streams,now,dump,load,locked,savecopy,k
BATCH='Consolidation-20261231-1538'
NAS=Path('Y:/备份/FPSGAME_Consolidation-20261231_1538')
REC=F.parent/'StorageLayout'/BATCH
WORK=ROOT/'Work'/BATCH
r8.BATCH=BATCH;r8.NAS=NAS;r8.REC=REC;r8.WORK=WORK
archive=r8.archive
GROUPS={'A762':['A762EmptySupport20260922','A762RightCharge20260922','A762Meshy20260920']}
TARGETS=load(HERE/'scope.json')
def edition(g):
    require(g=='A762',g)
    return 'A762EmptyReloadCollection_20261231'
def base(g):
    require(g=='A762',g)
    return D
def indexfile(g):return LIB+'/Editions/'+edition(g)+'.json'
def primary(g):
    for folder in GROUPS[g]:
        for p in files(D/folder):yield p.relative_to(D).as_posix(),p
def check_scope(g,items):
    scope=set(TARGETS[g]);require(len(scope)==14 and scope<=set(items),g)
    for name in GROUPS[g][:2]:
        require(len([n for n in scope if n.startswith(name+'/') and n.endswith('.blend')])==7,name)
    require(not scope.intersection(load(REC.parent/'Consolidation-20261231-1316/routes-after.json')['a762_sources']),g)
    for idx in (D/LIB/'Editions').glob('*.json'):
        if idx==D/indexfile(g):continue
        doc=load(idx)
        for key in ('sources','shared','inputs','held','preserved'):
            require(not scope.intersection(doc.get(key,{})),(key,idx))
        require(not scope.intersection(v.get('source') for v in doc.get('shared',{}).values() if isinstance(v,dict)),idx)
if __name__=='__main__':
    g='A762'
    raw=dict(primary(g));check_scope(g,raw)
    require(not (D/indexfile(g)).exists() and not (NAS/g).exists() and not (REC/g).exists() and not WORK.exists(),g)
    require(shutil.disk_usage(NAS.parent).free>sum(p.stat().st_size for p in raw.values())+2**30,g)
    archive(g,'Originals',raw)
