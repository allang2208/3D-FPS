"""Authoring copy of the exact local bases and the original V10 reference matrices."""
import bpy,numpy as np,os
from pathlib import Path
r=Path(os.environ['SW_DIR'])/'Study';old=Path(os.environ['SW_V10'])
bpy.ops.wm.open_mainfile(filepath=str(old/'Master/SW_Vested.blend'))
a=bpy.data.objects['Armature'];sc=bpy.context.scene
for o in sc.objects:
 if o.type=='MESH':o.hide_set(True)
rig=np.load(r/'poses.npz');names=rig['names'].tolist();pb=[a.pose.bones[k] for k in names]
rest=np.array([v.bone.matrix_local for v in pb]);inv=np.linalg.inv(rest)
np.savez(r/'rig.npz',names=names,rest=rest,parents=rig['parents'])
clips={}
for ac in bpy.data.actions:
 if ac.name in ('SW_Robe_Walking','SW_Robe_Running','SW_Invocation'):continue
 a.animation_data.action=ac;a.animation_data.action_slot=ac.slots[0]
 values=[]
 for f in range(round(ac.frame_range[1])+1):
  sc.frame_set(f);values.append(np.array([x.matrix for x in pb])@inv)
 clips[ac.name]=np.asarray(values);print(ac.name,len(values),flush=True)
np.savez(r/'source.npz',**clips)
