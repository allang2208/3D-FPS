"""Pistol-only paths and current ledger. No operation on the preceding rifle archives."""
from pathlib import Path
import sys,os,hashlib,zipfile,struct,contextlib,time,collections,shutil,re,json,subprocess,ctypes as ct
HERE=Path(__file__).resolve().parent;T=HERE.parent
sys.path.insert(0,str(T/'Round17'))
from r17 import r8,ROOT,D,F,LIB,plain,files,require,now,load,dump,sha,digest,alloc,streams,locked,ident,savecopy,k,LEDGER,RF,P,W,UE,TOOLS,U,C,ED,guard,table,rel,actual,jsontext,HAND,RAW,OW,add_shared
from paths19 import *
WORK=ROOT/'Work'/BATCH
REC=P/'StorageLayout'/BATCH
ARCH=RF/'RetiredSources/待转存NAS/武器/手枪'
BASE=D/LIB/'PistolEditions'
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def record(g):return REC/g
def saved(g):return ARCH/(g+'_'+GUN[g])/BATCH
def take(g):return WORK/'Harvest'/g
def work(g):return WORK/'Central'/g
def plan(g):return work(g)/'Stage'
def edition(g):return BASE/(GUN[g]+'.json')
def fresh(g):return W/'PistolEditions'/GUN[g]
def vault(g,drive):return (ROOT if drive=='D'else RF)/'trash'/BATCH/g
def code(p):return p.read_text(encoding='utf-8-sig')
def package(n):return UE/(n.split('.')[0].removeprefix('/Game/')+'.uasset')
def public(p):return '/Game/'+p.relative_to(UE).with_suffix('').as_posix()
def scope(g):
    require(g in GUN,g)
    v=load(WORK/g/'scope.json')
    require(v['id']==g,g)
    return v
def metadata():
    v=load(RAW/'items.json')
    require({n for n,t in v.items()if t.get('weaponType')=='pistol'or '手枪'in str(t.get('weaponTypeTag',''))}==set(GID.values()),'pistol roster')
    w={x['id']:x for x in load(RAW/'gunsmith.json')['weapons']}
    return {g:dict(item=n,name=DISPLAY[g],family=GUN[g],category=v[n]['weaponTypeTag'],focus=FOCUS[g],slots=w[n]['allowed'],branches={t['id']:t['name']for t in w[n]['options'].get('body',[])}or {'false':'原厂枪身'},archive=saved(g).as_posix(),receipt=(record(g)/'completed.json').as_posix(),source=edition(g).as_posix(),root=(OW/GUN[g]).as_posix())for g,n in GID.items()}
