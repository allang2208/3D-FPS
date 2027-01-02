"""Blender 5.1 headless. Rebuild centimetre meshes from staged, packed metre masters only."""
import bpy
from mathutils import Matrix,Vector
import json,hashlib,sys
from pathlib import Path

base=Path(__file__).resolve().parent
title=sys.argv[sys.argv.index('--')+1]
if title not in ('Bread','Baguette'):
    raise ValueError(title)
bpy.ops.wm.open_mainfile(filepath=str(base/(title+'_Authored.blend')),load_ui=False,use_scripts=False)
scene=bpy.context.scene
obj=bpy.data.objects['SM_'+title]
if obj.parent or not obj.matrix_world==Matrix.Identity(4) or scene.unit_settings.scale_length!=1:
    raise ValueError('Expected local metre mesh at the authored origin')
materials=[m.name for m in obj.data.materials]
if materials!=['Bread']:
    raise ValueError(materials)
packed={}
for node in obj.data.materials[0].node_tree.nodes:
    if node.type!='TEX_IMAGE':
        continue
    im=node.image
    if not im.packed_file:
        raise ValueError('Missing packed image '+im.name)
    b=bytes(im.packed_file.data)
    packed[im.name]=hashlib.sha256(b).hexdigest()
if len(packed)!=3:
    raise ValueError(packed)
obj.data.calc_loop_triangles()
info=dict(editorObjects=[obj.name],materials=materials,packed=packed,triangles=len(obj.data.loop_triangles),
          vertices=len(obj.data.vertices),camera=scene.camera.name,
          canvas=[scene.render.resolution_x,scene.render.resolution_y],blender=bpy.app.version_string)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=obj
obj.select_set(True)
bpy.context.view_layer.update()
points=[Vector(v)for v in obj.bound_box]
low=Vector(tuple(min(p[i]for p in points)for i in range(3)))
high=Vector(tuple(max(p[i]for p in points)for i in range(3)))
info['boundsCm']=[list(low*100),list(high*100)]
bpy.ops.mesh.primitive_cube_add(size=1, location=(low+high)*.5)
hull=bpy.context.object
hull.name='UCX_'+obj.name+'_00'
hull.dimensions=high-low
bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
bpy.ops.object.select_all(action='DESELECT')
for o in (obj,hull):
    o.select_set(True)
    o.data.transform(Matrix.Scale(100,4))
    o.location*=100
bpy.context.view_layer.objects.active=obj
scene.unit_settings.scale_length=.01
out=base/'Export'
out.mkdir()
file=out/(obj.name+'.fbx')
status=bpy.ops.export_scene.fbx(filepath=str(file),use_selection=True,object_types={'MESH'},
    global_scale=1,apply_unit_scale=True,apply_scale_options='FBX_SCALE_ALL',
    axis_forward='-Y',axis_up='Z',bake_space_transform=True,
    mesh_smooth_type='FACE',use_mesh_modifiers=True,path_mode='STRIP')
if 'FINISHED' not in status or not file.is_file():
    raise ValueError(status)
info.update(collision=hull.name,fbx=file.name,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
with (base/'production.json').open('x',encoding='utf-8')as f:
    json.dump(info,f,indent=2)
