"""Read the approved drum geometry and the existing G18 palm-cup registration."""
import bpy,numpy as np,json
from pathlib import Path
t=Path(__file__).resolve().parent;root=t.parents[1];job=root/'Work'/t.name
old=root/'SourceAssets/G18Drum50_20261003';native=old/'Reload'
bpy.ops.wm.open_mainfile(filepath=str(native/'G18_Drum50_Reload_Editable.blend'),load_ui=False)
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
names=[b.name for b in rig.data.bones]
act=bpy.data.actions['G18_Drum50_reload']
rig.animation_data.action=act;rig.animation_data.action_slot=act.slots[0]
bpy.context.scene.frame_set(52);bpy.context.view_layer.update()
p=np.array([rig.pose.bones[n].matrix for n in names]);p[:,:3,3]*=100
grasp=np.linalg.inv(p[names.index('WPN_SOCKET_Magazine')])@p
rest=np.array([b.matrix_local for b in rig.data.bones]);rest[:,:3,3]*=100
bpy.ops.wm.open_mainfile(filepath=str(old/'G18_Drum50_Editable.blend'),load_ui=False)
data=dict(names=names,grasp=grasp,rest=rest)
for label,part in [('shell','Drum50_AuthoredBody'),('neck','Retained_G18_Feed_Neck')]:
    ob=bpy.data.objects[part]
    vs=np.array([ob.matrix_world@v.co for v in ob.data.vertices])*100
    pts=(np.linalg.inv(rest[names.index('WPN_SOCKET_Magazine')])@np.c_[vs,np.ones(len(vs))].T).T[:,:3]
    data[label]=pts
    print(label,len(pts),pts.min(0).round(2),pts.max(0).round(2),flush=True)
np.savez(job/'anchor.npz',**data)
