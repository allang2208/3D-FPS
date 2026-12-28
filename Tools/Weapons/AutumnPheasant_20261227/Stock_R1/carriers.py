"""Export the two stockless host bodies, preserving the original skeleton, arm keys and material order."""
import bpy,bmesh,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths725 import *
for name,f in zip(HOSTS,[ART/'Game_R1/Source/SK_725_Manny.blend',ART/'Short_R1/Source/SK_725_Manny_Short.blend']):
    bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False)
    ob=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    arm=ob.parent
    key=ob.vertex_groups['tag_stock_attach'].index
    bm=bmesh.new();bm.from_mesh(ob.data)
    weights=bm.verts.layers.deform.active
    remove=[v for v in bm.verts if v[weights].get(key,0)>.999]
    if not remove:raise RuntimeError('Missing original rear weight island')
    bmesh.ops.delete(bm,geom=remove,context='VERTS')
    bm.to_mesh(ob.data);bm.free();ob.data.update()
    ob.name=ob.data.name=name
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True);arm.select_set(True);bpy.context.view_layer.objects.active=arm
    bpy.ops.export_scene.fbx(filepath=str(OUT/'Meshes'/(name+'.fbx')),use_selection=True,object_types={'MESH','ARMATURE'},axis_forward='-Y',axis_up='Z',
        primary_bone_axis='Y',secondary_bone_axis='X',bake_anim=False,add_leaf_bones=False,mesh_smooth_type='FACE',use_mesh_modifiers=False,use_tspace=False,path_mode='STRIP')
    print('725 host',name,'detached',len(remove),'body verts',len(ob.data.vertices),'keys',len(ob.data.shape_keys.key_blocks),flush=True)
