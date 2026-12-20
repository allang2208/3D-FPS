"""Apply only the affected tracks; preserve the approved cast exactly."""
import bpy,numpy as np,os,sys
from pathlib import Path
from mathutils import Matrix
r=Path(os.environ['SW_DIR']);stash=r/'Study';master=r/'Master'
bpy.ops.wm.open_mainfile(filepath=str(master/'SW_Vested.blend'))
bpy.context.preferences.filepaths.save_version=0
a=bpy.data.objects['Armature'];sc=bpy.context.scene
rig=np.load(stash/'rig.npz');rest=rig['rest'];names=rig['names'].tolist()
for name,D in np.load(stash/'extra.npz').items():
 ac=bpy.data.actions[name];bag=ac.layers[0].strips[0].channelbag(ac.slots[0])
 for side in ['Left','Right']:
  for tag in ('0_0','0_1','1_0','1_1'):
   k=names.index(side+'Fold'+tag);bone=a.pose.bones[names[k]]
   L=np.linalg.inv(rest[k])@np.linalg.inv(D[:,0])@D[:,k]@rest[k]
   q=np.array([Matrix(m[:3,:3]).to_quaternion()[:] for m in L])
   q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(axis=1)<0,-1,1))[:,None]
   for prop,values in (('location',L[:,:3,3]),('rotation_quaternion',q)):
    for axis,v in enumerate(values.T):
     path=bone.path_from_id(prop)
     old=next((f for f in bag.fcurves if f.data_path==path and f.array_index==axis),None)
     if old:bag.fcurves.remove(old)
     f=bag.fcurves.new(data_path=path,index=axis)
     f.keyframe_points.add(count=len(v));f.keyframe_points.foreach_set('co',np.column_stack((np.arange(len(v)),v)).astype('f').ravel())
     f.keyframe_points.foreach_set('interpolation',np.ones(len(v),dtype='i'));f.update()
 print('Stitched',name,flush=True)
sc.frame_set(0)
bpy.ops.wm.save_as_mainfile(filepath=str(master/'SW_Fitted.blend'))
