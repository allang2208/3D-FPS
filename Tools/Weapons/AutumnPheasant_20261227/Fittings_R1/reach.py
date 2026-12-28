"""Build a swept hand/shell reference in the rotating local art frame for seat placement."""
import bpy,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from loc import *
import numpy as np
bpy.ops.wm.open_mainfile(filepath=str(MOTION),load_ui=False)
sc=bpy.context.scene
rig=sc.objects['AP • Motion rig']
arm=sc.objects['M4_BareArmsV6']
def array(mesh):
    a=np.empty(len(mesh.vertices)*3,'f')
    mesh.vertices.foreach_get('co',a)
    return a.reshape(-1,3)
def local(P,M):
    M=np.asarray(M)
    return (P@M[:3,:3].T+M[:3,3])*1000.
samples=[]
for t in read(MOTION.parent/'Timeline.json'):
    if not t['id'].startswith('reload'):continue
    for f in range(t['start'],t['end']+1):
        sc.frame_set(f)
        i=(rig.matrix_world@rig.pose.bones['tag_barrel_attach'].matrix@rig.data.bones['tag_barrel_attach'].matrix_local.inverted()).inverted()
        geo=arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        armpts=local(array(geo.data),i@geo.matrix_world)
        def gather(pos,name):
            x,y,z=pos.T
            pick=(abs(y)<38)&(((x>-182)&(x<85)&(z>79)&(z<175))|((x<-203)&(x>-333)&(z>-25)&(z<79)))
            if pick.any():samples.append(np.c_[pos[pick],np.full(pick.sum(),f),np.full(pick.sum(),name)])
        gather(armpts,0)
        for j,n in enumerate(['Live • A','Live • B','Ejected • A','Ejected • B']):
            o=sc.objects[n]
            if o.matrix_world.to_scale()[0]>.1:gather(local(array(o.data),i@o.matrix_world),j+1)
np.save(WORK/'sweep.npy',np.vstack(samples) if samples else np.zeros((0,5)))
print('SWEPT',len(samples))
