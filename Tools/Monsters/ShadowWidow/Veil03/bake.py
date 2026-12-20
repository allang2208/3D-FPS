"""Convert fitted component-space samples back to local animation channels."""
from pathlib import Path
import os,bpy,sys,numpy as np,json
from mathutils import Matrix,Quaternion
src=Path(os.environ['SW_V11']);r=Path(os.environ['SW_DIR']);study=r/'Study'
bpy.ops.wm.open_mainfile(filepath=str(src/'Master/SW_Fitted.blend'))
a=bpy.data.objects['Armature'];s=bpy.context.scene
bpy.context.preferences.filepaths.save_version=0
a.animation_data.action=None
for p in a.pose.bones:p.matrix_basis=Matrix.Identity(4)
rig=np.load(src/'Study/rig.npz');rest=rig['rest'].astype('d');invrest=np.linalg.inv(rest);parents=rig['parents'];bones=[a.pose.bones[str(n)] for n in rig['names']]
clips=dict(np.load(study/'reactions.npz'))
for old in bpy.data.actions:old.use_fake_user=True
s.render.fps=60

for name,D in clips.items():
 ac=bpy.data.actions.new(name);ac.use_fake_user=True
 slot=ac.slots.new('OBJECT',a.name)
 bag=ac.layers.new('Base').strips.new(type='KEYFRAME').channelbags.new(slot)
 S=np.concatenate((D,np.tile(np.eye(4),(len(D),1,1,1))),axis=1)
 transforms=invrest@np.linalg.inv(S[:,parents])@D@rest
 frame=np.arange(len(D),dtype='f')
 def curve(b,prop,values):
  for i,v in enumerate(values.T):
   fc=bag.fcurves.new(data_path=b.path_from_id(prop),index=i)
   fc.keyframe_points.add(count=len(v))
   fc.keyframe_points.foreach_set('co',np.column_stack((frame,v)).astype('f').ravel())
   fc.keyframe_points.foreach_set('interpolation',np.full(len(v),1,dtype='i'))
   fc.update()
 for i,b in enumerate(bones):
  L=transforms[:,i];p=L[:,:3,3].copy()
  p[np.abs(p)<1e-6]=0
  scale=np.linalg.norm(L[:,:3,:3],axis=1)
  q=np.array([Matrix(m).to_quaternion()[:] for m in (L[:,:3,:3]/scale[:,None,:])])
  q[1:]*=np.cumprod(np.where((q[:-1]*q[1:]).sum(axis=1)<0,-1,1))[:,None]
  curve(b,'location',p);curve(b,'rotation_quaternion',q)
  if b.name=='mixamorig:Hips' or b.name.startswith('Hem'):curve(b,'scale',scale)
 print(name,len(frame),flush=True)

 for k,f in [('Draw breath',12),('Catch right',18),('Catch left',24),('Lane fixed',33),('Span',60),('Gather',76),('Release',84),('Spire',134),('Trailing embers',181),('West threshold',228),('Idle',270)]:
  ac.pose_markers.new(k).frame=f
a.animation_data.action=bpy.data.actions['SW_Veil03'];a.animation_data.action_slot=a.animation_data.action.slots[0]
s.frame_start=0;s.frame_end=270;s.frame_set(0)
bpy.ops.wm.save_as_mainfile(filepath=str(r/'Master/SW_Veil03.blend'))
