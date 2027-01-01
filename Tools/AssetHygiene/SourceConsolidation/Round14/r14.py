"""Fourteenth round: AKM and A762 magazine grip migration. The historical Round8 IO module is reused in this process only."""
from pathlib import Path
import sys,os,hashlib,struct,ctypes as ct,json,time,zipfile,shutil
HERE=Path(__file__).resolve().parent
EIGHT=HERE.parent/'Round8'
sys.path.insert(1,str(EIGHT))
import r8
from r8 import ROOT,D,F,LIB,require,plain,files,sha,digest,alloc,ident,streams,now,dump,load,locked,savecopy,k
BATCH='Retirement-20261231-1733'
NAS=Path('Y:/备份/FPSGAME_Retirement-20261231_1733')
REC=F.parent/'StorageLayout'/BATCH
WORK=ROOT/'Work'/BATCH
r8.BATCH=BATCH;r8.NAS=NAS;r8.REC=REC;r8.WORK=WORK
archive=r8.archive
import csv,zlib,collections,re
GROUP='RifleGrip'
NAME='RifleMagazineGrip20260922'
SRC=D/NAME
V4=SRC/'IndexClearanceV4'
INDEX=D/LIB/'Editions'/(NAME+'.json')
REVIEW=F.parent/'StorageLayout/VersionRetirementReview-20261231-1633'
UE=F.parents[1]/'Content'
OUT=REC/GROUP
HOME=WORK/GROUP
VAULT=ROOT/'trash'/BATCH/GROUP
def scoped():
    with (REVIEW/'retirement-files.csv').open(encoding='utf-8-sig')as f:
        return {Path(v['物理文件']).relative_to(D).as_posix():v for v in csv.DictReader(f) if v['编号']=='B-01'}
def old(k):return k.split('/')[0]==NAME and k.split('/')[1] in ('AKM','A762','ThumbOppositionV2','FingerContactV3')
def original():
    src={p.relative_to(D).as_posix():p for p in files(SRC)}
    src[INDEX.relative_to(D).as_posix()]=INDEX
    doc=load(INDEX)
    for n,r in doc['sources'].items():
        recipe=D/r['recipe']
        require(sha(recipe)==r['recipe_sha256'] and n in src,n)
        src[r['recipe']]=recipe
        info=json.loads(zlib.decompress(recipe.read_bytes()))
        for _,k,_,_ in info['images']:src[k]=D/k
        for dep in r['dependencies']:
            rec=doc['shared'][dep];src[rec['source']]=D/rec['source']
            if dep!=rec['source']:src[dep]=D/dep
    return src
def start():
    data=original();doc=load(INDEX);targets=scoped()
    require(not HOME.exists()and not OUT.exists()and not (NAS/GROUP).exists()and not VAULT.exists(),'existing batch')
    require(len(targets)==90 and {n for n in doc['sources']if old(n)}==set(targets),'scope')
    for n,v in targets.items():
        p=D/n;info=ident(p)
        require(plain(p)and info['links']==1 and not streams(p)and p.drive+info['id']==v['卷和文件ID'] and sha(p)==v['当前SHA256']==doc['sources'][n]['sha256'],n)
    require(len(doc['sources'])==120 and sum((D/n).is_relative_to(V4)for n in doc['sources'])==30,'unregistered revision')
    require(shutil.disk_usage(NAS.parent).free>sum(p.stat().st_size for p in data.values())+2**30,GROUP)
    archive(GROUP,'Originals',data)
if __name__=='__main__':start()
