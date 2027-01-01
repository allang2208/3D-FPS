"""Thirteenth round: file-backed retirement of approved cohort A only. The historical Round8 IO module is reused in this process only."""
from pathlib import Path
import sys,os,hashlib,struct,ctypes as ct,json,time,zipfile,shutil
HERE=Path(__file__).resolve().parent
EIGHT=HERE.parent/'Round8'
sys.path.insert(1,str(EIGHT))
import r8
from r8 import ROOT,D,F,LIB,require,plain,files,sha,digest,alloc,ident,streams,now,dump,load,locked,savecopy,k
BATCH='Retirement-20261231-1701'
NAS=Path('Y:/备份/FPSGAME_Retirement_20261231_1701')
REC=F.parent/'StorageLayout'/BATCH
WORK=ROOT/'Work'/BATCH
r8.BATCH=BATCH;r8.NAS=NAS;r8.REC=REC;r8.WORK=WORK
archive=r8.archive
import csv,zlib,collections,re
FAMILIES={
 "Eagle": "Weapons/DesertEagleArt20261216",
 "LMG": "PKMLowpoly20260922/ArmHinge55",
 "Icons": "MeleeAttachmentIconsGray20260927",
 "Staff": "Weapons/ApprenticeStaff20260927",
 "Hammer": "WarhammerQuickReference20261107",
 "M4": "M4DrumGrip20260910"
}
REVIEW=REC.parent/'VersionRetirementReview-20261231-1633'
TAGS=dict(zip(FAMILIES,('A-01','A-02','A-03','A-04','A-05','A-06')))
COUNTS={'Eagle':3,'LMG':20,'Icons':260,'Staff':2,'Hammer':26,'M4':1}
UE=F.parents[1]/'Content'
CATS={'Eagle':'DesertEagleCollection_20261230','Staff':'ApprenticeStaffCollection_20261231','M4':'M4Collection_20261229','Hammer':'HammerCollection_20261229','Icons':'MeleeAttachmentIconsGray20260927'}
def base(g):return F if g in ('Eagle','Staff') else D
def folder(g):return base(g)/FAMILIES[g]
def idx(g):return base(g)/LIB/'Editions'/(CATS[g]+'.json')
def scope(g):
    with (REVIEW/'retirement-files.csv').open(encoding='utf-8-sig',newline='') as f:
        rows=[q for q in csv.DictReader(f) if q['编号']==TAGS[g]]
    out={}
    for row in rows:
        p=Path(row['物理文件'])
        n=p.relative_to(base(g)).as_posix()
        require(p.is_relative_to(folder(g)) and '..' not in p.parts and p.resolve()==p,n)
        out[n]=row
    require(len(out)==len(rows)==COUNTS[g],g)
    return out
def primary(g):
    return {p.relative_to(base(g)).as_posix():p for p in files(folder(g))}
def check(g):
    src=primary(g)
    require(not (NAS/g).exists() and not (REC/g).exists() and not (WORK/g).exists(),g)
    for n,r in scope(g).items():
        p=src[n];i=ident(p)
        require(i['links']==1 and not streams(p) and plain(p) and p.drive+i['id']==r['卷和文件ID'] and sha(p)==r['当前SHA256'],p)
    require(shutil.disk_usage(NAS.parent).free>sum(p.stat().st_size for p in src.values())+2**30,g)
    archive(g,'Originals',src)
if __name__=='__main__':
    for group in sys.argv[1:]:check(group)
