"""Make an editable, dressed action from the same centimetre-space transforms as UE.
Blender bones use +Y tails. Solve the rest-space basis with the actual rolled bones.
The strap spring is a local post-skin hook, not a second skeleton.
"""
from pathlib import Path
import os,json
import bpy,numpy as np
from mathutils import Matrix
src=Path(os.environ['STAR'])
dest=src/'Masters'
d=np.load(src/'Tracks/Star.npz')
meta=json.loads((src/'action.json').read_bytes())
arm=bpy.data.objects['Kaitlin']
arm.hide_set(False)
arm.data.pose_position='POSE'
scene=bpy.context.scene
scene.render.fps=meta['rate']
scene.render.fps_base=1.
scene.frame_start=0
scene.frame_end=meta['intervals']
scene.use_preview_range=False
scene.sync_mode='FRAME_DROP'
scene.timeline_markers.clear()
for key,val in meta['cues'].items():scene.timeline_markers.new(key,frame=val)
names=d['joint_names'].tolist()
count=meta['intervals']+1
times=np.arange(count)
def space(T):
    a=np.diag([1.,-1.,1.])
    result=np.tile(np.eye(4),T.shape[:-2]+(1,1))
    result[...,:3,:3]=a@T[...,:3]@a
    result[...,:3,3]=(T[...,3]@a)*.01
    return result
def action(ob,label):
    ob.animation_data_clear()
    anim=ob.animation_data_create()
    a=bpy.data.actions.new(label)
    a.use_fake_user=True
    slot=a.slots.new('OBJECT',ob.name)
    layer=a.layers.new('Star')
    strip=layer.strips.new(type='KEYFRAME')
    anim.action=a
    anim.action_slot=slot
    return strip.channelbag(slot,ensure=True).fcurves
def add(curves,path,values):
    for k,y in enumerate(values.T):
        if np.ptp(y)<1.e-6:continue
        c=curves.new(data_path=path,index=k)
        points=c.keyframe_points
        points.add(count)
        points.foreach_set('co',np.column_stack([times,y]).astype(np.float32).ravel())
        for key in points:key.interpolation='LINEAR'
        c.update()
def write(curves,ob,M,path):
    ob.rotation_mode='QUATERNION'
    q=np.asarray([tuple(Matrix(r[:3,:3].tolist()).to_quaternion())for r in M])
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(1)<0,-1.,1.))[:,None]
    p=M[:,:3,3].copy()
    p[np.abs(p)<3.e-7]=0.
    ob.location=p[0].tolist()
    ob.rotation_quaternion=q[0].tolist()
    ob.scale=(1.,1.,1.)
    add(curves,path+'location',p)
    add(curves,path+'rotation_quaternion',q)
curves=action(arm,'午后  /  引星  •  60 fps')
skin=space(d['matrices'])
rest=np.asarray([np.asarray(arm.data.bones[n].matrix_local) for n in names])
pose=skin@rest
for j,parent in enumerate(d['parents']):
    b=arm.pose.bones[names[j]]
    M=pose[:,j] if parent<0 else rest[parent]@np.linalg.inv(pose[:,parent])@pose[:,j]
    write(curves,b,np.linalg.inv(rest[j])@M,b.path_from_id()+'.')
print('Kaitlin curves',len(curves),flush=True)
sling=bpy.data.objects.new('双点背带  /  480 Hz',None)
scene.collection.objects.link(sling)
sling.empty_display_size=.035
motion=space(d['carry'])
motion[:,:3,:3]+=np.eye(3)
write(action(sling,'午后  /  斜挎包'),sling,motion,'')
for ob in bpy.data.collections['Traveler'].all_objects:
    if ob.type=='MESH' and ob.vertex_groups.get('Sling influence'):
        mod=ob.modifiers.new('背带受力','HOOK')
        mod.object=sling
        mod.vertex_group='Sling influence'
        mod.falloff_type='NONE'
        mod.matrix_inverse=Matrix.Identity(4)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=arm
arm.select_set(True)
arm.show_in_front=False
scene.frame_set(48)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space3d=area.spaces.active
            space3d.overlay.show_overlays=False
            space3d.shading.type='SOLID'
            space3d.shading.color_type='TEXTURE'
            v=space3d.region_3d
            v.view_location=(0.,0.,1.)
            v.view_rotation=(.70710678,.70710678,0.,0.)
            v.view_distance=3.7
            v.view_perspective='ORTHO'
scene['Afternoon']='Tideline / 03 / R2   •   0–168 @ 60 fps'
scene['NativeTrack']=meta['content']
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'Afternoon_Star.blend'),compress=True)
