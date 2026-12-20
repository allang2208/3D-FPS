"""Carry the original mesh sections and vertex channels to two distinct render paths."""
import sys,bpy,bmesh
from pathlib import Path
root=Path(sys.argv[-1])
source=bpy.data.objects['SM_BW_Plinth']
proxy=bpy.data.objects['UCX_SM_BW_Plinth_00']
proxy.hide_set(False)
for slot,name in [(0,'SM_HC_RavenBedding'),(1,'SM_HC_RavenPaving')]:
    ob=source.copy();ob.data=source.data.copy()
    ob.name=name;ob.data.name=name
    bpy.context.scene.collection.objects.link(ob)
    bm=bmesh.new();bm.from_mesh(ob.data)
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index!=slot],context='FACES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    for f in bm.faces:f.material_index=0
    bm.to_mesh(ob.data);bm.free()
    ob.data.materials.clear();ob.data.materials.append(source.data.materials[slot]);ob.data.update()
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True)
    bpy.context.view_layer.objects.active=ob
    if slot==0:
        proxy.name='UCX_'+name+'_00';proxy.data.name=proxy.name;proxy.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(root/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_tspace=True,bake_anim=False)
    print('Export',name,len(ob.data.polygons))
source.hide_set(True);source.hide_render=True;proxy.hide_set(True)
bpy.ops.wm.save_as_mainfile(filepath=str(root/'SplitPlinth.blend'))
