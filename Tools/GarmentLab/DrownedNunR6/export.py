"""Deliver an independent font plus the equipped actor and the two 60 Hz game clips."""
import sys,os,bpy,bmesh,json
from pathlib import Path
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).parent))
from equip import rig,scene as sc,focus,a,w,e,activate
def glb(path,animated,skinned):
    bpy.ops.export_scene.gltf(filepath=str(e/(path+'.glb')),export_format='GLB',use_selection=True,
        export_apply=True,export_skins=skinned,export_animations=animated,export_animation_mode='ACTIONS',
        export_frame_range=False,export_force_sampling=True,export_frame_step=1,export_def_bones=False,export_tangents=True,export_yup=True)
def fbx(name,animated=False):
    bpy.ops.export_scene.fbx(filepath=str(e/(name+'.fbx')),use_selection=True,object_types={'ARMATURE','MESH'},
        use_mesh_modifiers=False,mesh_smooth_type='FACE',use_triangles=True,use_tspace=not animated,
        use_armature_deform_only=False,add_leaf_bones=False,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
        path_mode='STRIP',bake_anim=animated,bake_anim_use_all_bones=True,bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,bake_anim_force_startend_keying=True,bake_anim_step=1.,bake_anim_simplify_factor=0.)
stone=bpy.data.objects['DN6_IrisChalice'];spring=bpy.data.objects['DN6_Spring']
focus(rig)
if rig.animation_data:
    for f in list(rig.animation_data.drivers):rig.animation_data.drivers.remove(f)
for pb in rig.pose.bones:
    for c in list(pb.constraints):pb.constraints.remove(c)
rig.animation_data.action=None;rig.data.pose_position='REST'
for c in rig.data.collections:c.is_visible=True
bpy.ops.object.mode_set(mode='EDIT')
for b in list(rig.data.edit_bones):
    if b.name.startswith('CTRL_'):rig.data.edit_bones.remove(b)
bpy.ops.object.mode_set(mode='OBJECT')
rig.name='Armature'
def static(name,ob):
    copy=ob.copy();copy.data=ob.data.copy();sc.collection.objects.link(copy)
    copy.parent=None;copy.modifiers.clear();copy.vertex_groups.clear()
    copy.name=name;copy.data.name=name;return copy
stat=static('SM_IrisChalice_R6',stone);liquid=static('SM_FontWater_R6',spring)
focus(stat);liquid.select_set(True);glb('IrisChalice_R6',False,False)
labels=['DN5_00_Body','DN5_01_Fall','DN5_02_Habit','DN5_03_Mantle','M_DN_Limestone','M_DN_Spring']
source=[bpy.data.objects['DN5_DressedBody'],*bpy.data.collections['02 | Habit - double hems'].objects,*bpy.data.collections['03 | Iris, cord, bronze and frayed edges'].objects,stone,spring]
def join(items,k):
    obj=items[0];focus(obj)
    for ob in items:ob.select_set(True)
    if len(items)>1:bpy.ops.object.join()
    obj.name=k;obj.data.name=k
    return obj
obs=[];stats={}
for k in labels:
    pieces=[ob for ob in source if ob.data.materials[0].name==k]
    source=[ob for ob in source if ob not in pieces]
    for ob in pieces:
        for vg in list(ob.vertex_groups):
            if vg.name not in rig.data.bones:ob.vertex_groups.remove(vg)
        if k=='DN5_03_Mantle':
            bm=bmesh.new();bm.from_mesh(ob.data);caps=[f for f in bm.faces if len(f.verts)>4]
            for f in caps:f.smooth=False
            if caps:bmesh.ops.triangulate(bm,faces=caps,ngon_method='BEAUTY')
            bm.to_mesh(ob.data);bm.free();ob.data.update()
    obj=join(pieces,'R6_'+k)
    stats[k]=sum(len(poly.vertices)-2 for poly in obj.data.polygons)
    obs.append(obj)
rig.data.pose_position='POSE';activate('Idle')
focus(rig)
for ob in obs:ob.select_set(True)
glb('DrownedNun_Chalice_R6',True,True)
rig.animation_data.action=None;rig.data.pose_position='REST'
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
scale=Matrix.Scale(100.,4)
for mat in labels:bpy.data.materials[mat].use_nodes=False
stat.data.transform(scale);focus(stat);fbx('SM_IrisChalice_R6')
rig.data.transform(scale)
ob=join(obs,'SK_DrownedNun_Chalice_R6')
ob.data.transform(scale);focus(rig);ob.select_set(True)
bpy.context.view_layer.update()
fbx('SK_DrownedNun_Chalice_R6')
rig.data.pose_position='POSE'
motion={}
for label,length in [('Idle',240),('Move',120)]:
    action=bpy.data.actions['A_DrownedNun_'+label]
    for layer in action.layers:
        for strip in layer.strips:
            for channel in strip.channelbags:
                for fc in channel.fcurves:
                    if fc.data_path.endswith('.location'):
                        for kp in fc.keyframe_points:kp.co[1]*=100.
                        fc.update()
    activate(label)
    sc.frame_end=length+1
    focus(rig);fbx(action.name+'_R6',True)
    motion[label]=dict(seconds=length/60,fps=60,frames=length,terminal='plus one duplicate closing key',root_motion=False)
(a/'Motion.json').write_text(json.dumps(dict(motion=motion,sections=stats,triangles=sum(stats.values()),joints=len(rig.data.bones),
        speed_cm_s=42.05,reference='Stone anchored on chalice and water on spring. Overflow in Blender authoring master and review only.',ue='Not imported'),indent=2))
print(motion,stats,flush=True)
