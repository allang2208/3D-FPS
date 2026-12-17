"""Evaluate the approved HM36 model, keeping the entire cut scale and pavement inlay."""
import bpy, os, json
import numpy as np
from pathlib import Path
base=Path(os.getenv('HM_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'))
src=base/'PlanA47'
out=src/'Meshes'
out.mkdir(parents=True,exist_ok=True)
origin=base/'PlanA36/HM36_ObsidianSundial.blend'
bpy.ops.wm.open_mainfile(filepath=str(origin),load_ui=False)
dg=bpy.context.evaluated_depsgraph_get()
names=['Rain limestone / '+x for x in ('block','grey','warm','seam')]+['Obsidian / inclusions',
       'Calibrated antique brass','Deep brass','Polished lip','Patinated bearing','Punch cut / oxidised']
name='SM_HM_A47_ObsidianSundial'
pieces=[]
stats={}
surface=bpy.data.materials.new('HM47_Sundial')
for ob in list(bpy.context.scene.objects):
    if ob.type!='MESH' or not ob.name.startswith('HM36_0'):continue
    obj=ob.evaluated_get(dg)
    me=bpy.data.meshes.new_from_object(obj,preserve_all_data_layers=True,depsgraph=dg)
    me.transform(obj.matrix_world)
    ids=np.empty(len(me.polygons),np.int32)
    lengths=ids.copy()
    me.polygons.foreach_get('material_index',ids)
    me.polygons.foreach_get('loop_total',lengths)
    mat=np.array([names.index(m.name.split('·')[-1].strip()) for m in me.materials],np.int32)
    typ=np.repeat(mat[ids],lengths)
    stats[ob.name]=int(sum(lengths-2))
    pos=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',pos)
    corners=np.empty(len(me.loops),np.int32);me.loops.foreach_get('vertex_index',corners)
    xyz=pos.reshape(-1,3)[corners]
    if ob.name.startswith('HM36_06'):
        # Keep the top of the brass inlay above the high spots of the chipped stone.
        pos[2::3]+=.006
        me.vertices.foreach_set('co',pos)
    # UV0 = authored metre projection, UV1 = alloy / stone and local height,
    # UV2 = object coordinates for the continuous quartz veins.
    for key,uv in [('Finish',np.stack((typ+.125,1.-xyz[:,2]),axis=1)),('LocalXY',np.stack((xyz[:,0],1.-xyz[:,1]),axis=1))]:
        me.uv_layers.new(name=key).data.foreach_set('uv',uv.astype('f').ravel())
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    me.materials.clear();me.materials.append(surface)
    me.polygons.foreach_set('material_index',np.zeros(len(ids),np.int32))
    me.update()
    part=bpy.data.objects.new('Part',me)
    bpy.context.scene.collection.objects.link(part);pieces.append(part)
if len(pieces)!=12:raise RuntimeError(str(stats))
bpy.ops.object.select_all(action='DESELECT')
for x in pieces:x.select_set(True)
bpy.context.view_layer.objects.active=pieces[0]
bpy.ops.object.join()
ob=bpy.context.object;ob.name=name;ob.data.name=name
bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,apply_unit_scale=True,
    apply_scale_options='FBX_SCALE_ALL',axis_forward='-Z',axis_up='Y',mesh_smooth_type='FACE',
    use_mesh_modifiers=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP')
(src/'kit.json').write_text(json.dumps(dict(name=name,source=str(origin),parts=stats,finish=names,triangles=sum(stats.values())),indent=2))
print('HM47 MODEL',name,sum(stats.values()))
