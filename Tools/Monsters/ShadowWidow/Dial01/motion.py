"""Copy the accepted action, changing only the suspension rotation. All times are 60 Hz."""
from pathlib import Path
import os,bpy,math
from mathutils import Quaternion
r=Path(os.environ['SW_DIR']);base=Path(os.environ['SW_V11'])
bpy.ops.wm.open_mainfile(filepath=str(base/'Master/SW_Fitted.blend'))
bpy.context.preferences.filepaths.save_version=0
s=bpy.context.scene;a=bpy.data.objects['Armature']
ac=bpy.data.actions['SW_Cast01'].copy();ac.name='SW_Dial01';ac.use_fake_user=True
a.animation_data.action=ac;a.animation_data.action_slot=ac.slots[0]
bag=ac.layers[0].strips[0].channelbag(ac.slots[0]);path=a.pose.bones['SW_Plumb'].path_from_id('rotation_quaternion')
curves=sorted([f for f in bag.fcurves if f.data_path==path],key=lambda z:z.array_index)
def ease(f,i,j):
 u=max(0,min(1,(f-i)/(j-i)));return u*u*(3-2*u)
for i in range(187):
 q=Quaternion([fc.keyframe_points[i].co.y for fc in curves]).normalized()
 alpha=ease(i,9,28)*(1-ease(i,116,153))
 # The lower point points to her left as the gold edge approaches. Small recoil, damped return.
 theta=3.5*ease(i,8,30)-13.5*ease(i,30,67)
 if i>=84:theta=-10*math.cos(.167*(i-84))*math.exp(-.048*(i-84))
 swing=Quaternion((1,0,0),math.radians(-5.2*ease(i,13,62)*(1-ease(i,94,140))))@Quaternion((0,0,1),math.radians(theta))
 final=q.slerp(swing,alpha)
 for c,z in zip(curves,final):c.keyframe_points[i].co.y=z
for c in curves:c.update()
for name,f in [('First thread',12),('Tension',60),('Shadow wakes',84),('Shadow clears',150)]:ac.pose_markers.new(name).frame=f
s.frame_set(0)
bpy.ops.wm.save_as_mainfile(filepath=str(r/'Master/SW_Dial01.blend'))
