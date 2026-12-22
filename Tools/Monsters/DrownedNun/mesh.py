"""Split six cloth display sections on the R10 skeleton. Keep the UE units of the signed-off clips."""
import bpy,bmesh,os
from pathlib import Path
from mathutils import Matrix
out=Path(os.environ['DN_GAME'])/'Meshes';out.mkdir(parents=True,exist_ok=True)
rig=bpy.data.objects['DN_Rig_R6'];sc=bpy.context.scene
def select(ob):
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
rig.animation_data_clear()
for b in rig.pose.bones:
    for c in list(b.constraints):b.constraints.remove(c)
    b.matrix_basis=Matrix.Identity(4)
rig.data.pose_position='REST'
for c in rig.data.collections:c.is_visible=True
select(rig)
bpy.ops.object.mode_set(mode='EDIT')
for b in list(rig.data.edit_bones):
    if b.name.startswith('CTRL_'):rig.data.edit_bones.remove(b)
bpy.ops.object.mode_set(mode='OBJECT');rig.name='Armature'
proxies=bpy.data.collections['04 | Physics cages - exclude from GLB'];proxies.hide_viewport=False
labels=['Gown','Surcoat','SleeveL','SleeveR','Cape','Veil']
source=[bpy.data.objects['DN5_DressedBody'],*bpy.data.collections['02 | Habit - double hems'].objects,*bpy.data.collections['03 | Iris, cord, bronze and frayed edges'].objects,bpy.data.objects['DN6_IrisChalice'],bpy.data.objects['DN6_Spring']]
sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=.01
scale=Matrix.Scale(100.,4);rig.data.transform(scale)
for ob in source:
    if ob.name in labels:ob.data.materials[0]=bpy.data.materials.new('DN_Panel_'+ob.name)
for ob in proxies.objects:
    ob.data.materials[0]=bpy.data.materials.new('DN_Cage_'+ob['piece'])
def export(name,items,cage):
    for obj in items:
        select(obj)
        for mod in list(obj.modifiers):obj.modifiers.remove(mod)
        for vg in list(obj.vertex_groups):
            if vg.name not in rig.data.bones:obj.vertex_groups.remove(vg)
        if cage:
            mod=obj.modifiers.new('Sim','DECIMATE')
            mod.ratio=min(1.,(1050 if obj['piece'] in ['Gown','Surcoat'] else 690)/len(obj.data.vertices))
            mod.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=mod.name)
            bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL',limit=4)
            bpy.ops.object.vertex_group_normalize_all(lock_active=False)
        if not cage and any(len(p.vertices)>4 for p in obj.data.polygons):
            bm=bmesh.new();bm.from_mesh(obj.data);bmesh.ops.triangulate(bm,faces=[p for p in bm.faces if len(p.verts)>4]);bm.to_mesh(obj.data);bm.free()
    ob=items[0];select(ob)
    for obj in items:obj.select_set(True)
    bpy.ops.object.join();ob.name=name;ob.data.name=name;ob.data.transform(scale)
    mod=ob.modifiers.new('Skin','ARMATURE');mod.object=rig;ob.parent=rig
    select(rig);ob.select_set(True);bpy.context.view_layer.update()
    for mat in ob.data.materials:mat.use_nodes=False
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,object_types={'ARMATURE','MESH'},
        use_mesh_modifiers=False,mesh_smooth_type='FACE',use_triangles=True,use_tspace=not cage,
        use_armature_deform_only=False,add_leaf_bones=False,apply_unit_scale=True,apply_scale_options='FBX_SCALE_UNITS',
        path_mode='STRIP',bake_anim=False)
    print(name,[m.name for m in ob.data.materials],flush=True)
export('SK_DrownedNun',source,False)
export('SK_DN_Cages',list(proxies.objects),True)
