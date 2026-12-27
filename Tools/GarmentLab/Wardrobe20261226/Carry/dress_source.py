import sys,os,unreal as u
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from start27 import *
pb,mo,defs=read3('After')
issued={}
for sex in rigs:
    g=sets[7]
    selected=outfit(rigged(mo,sex),rigged(pb,sex),sex,g)
    for part in ['shirt','owner']:
        ref=selected[part]
        obj=u.load_asset(ref)
        file=temporary/(sex+'_'+part+'.source')
        flag=u.GuardPoseLibrary.contact_source(obj,str(file))
        if flag<0:raise RuntimeError((ref,flag))
        issued[sex+'_'+part]=dict(ref=ref,file=str(file),sha256=sha(disk(ref)),bindings=flag)
        u.log('CARRY_DRESS '+part+' '+sex+' '+str(flag))
save(stage/'dress_sources.json',issued)
