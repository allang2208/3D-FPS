"""Check the normal to each optic in the proposal against the full receiver, not just the fore-end crop."""
from pathlib import Path
import sys,numpy as np,json
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from rev_clear import new,full,layout,layouts,tree,geo,settings,fetch,result,rev,w,r3
from mathutils import Vector
sockets=json.loads((r3/'donors.json').read_text())
outcome={}
for i,slots in [(1,['EX_L','EX_R']),(2,['RL_L','RL_Nose','under'])]:
    host=tree(*geo(i));pool={}
    for name in slots:
        M=layout(name)[0] if name!='under' else settings(i,name)[0]
        for tag in sockets:
            if name=='under':clip=fetch('rose_under_'+tag);part=clip
            else:clip=new(name,tag);part=full(clip,new(name,'rail'))
            p,t=clip
            offset=p[0]-M@fetch(tag+'_bare')[0][0]
            head,target=[M@(np.array(sockets[tag]['sockets'][k])*10)+offset for k in ['Emitter','AimGuide']]
            direction=(target-head)/np.linalg.norm(target-head)
            pool[(name,tag)]=tree(*part),head,direction
    for (name,tag),(obj,h,d) in pool.items():
        ob={'receiver':host};info={}
        for (j,k),(o,_,_) in pool.items():
            if (i==1 and name!=j) or (i==2 and (name=='under')!=(j=='under')):ob[j+'_'+k]=o
        for key,T in ob.items():
            hit=T.ray_cast(Vector(h),Vector(d),1000.)
            if hit[0]!=None:info[key]=round(hit[3],3)
        outcome[name+'_'+tag]=info
print('CENTERLINES',len(outcome),[k for k in outcome if outcome[k]])
(result/'centerlines.json').write_text(json.dumps(outcome,indent=2))
