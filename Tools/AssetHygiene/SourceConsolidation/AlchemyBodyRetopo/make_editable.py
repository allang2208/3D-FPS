"""Four editable layers rebuilt from emitted triangles, normals, AO corners and R2 material slots."""
import bpy, sys, json
import numpy as np
from pathlib import Path
base,mother,output=map(Path,sys.argv[-3:])
order=json.loads((base/'policy.json').read_bytes())['slots']
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
with bpy.data.libraries.load(str(mother),link=False)as (source,dest):
    missing=set(order)-set(source.materials)
    if missing:raise ValueError(('missing materials',missing))
    dest.materials=order[:]
mats=[bpy.data.materials[key]for key in order]
# Restore only registered R2 texture files, never search project folders for name matches.
tex=mother.parent.parent/'Textures'
for img in bpy.data.images:
    if img.source!='FILE':continue
    if img.packed_file:continue
    exact=tex/Path(img.filepath).name
    if exact.exists():
        img.filepath=str(exact)
        img.reload()
        img.pack()
    else:
        raise ValueError(('missing author texture',img.filepath))
for level in range(4):
    z=np.load(base/('edit%d.npz'%level))
    key='SM_AlchemyBody_LOD'+str(level)
    me=bpy.data.meshes.new(key)
    p=z['Vertices'].astype('f4')
    f=z['PolygonVertexIndex'].astype('i4').reshape(-1,3);f[:,2]=~f[:,2]
    me.from_pydata(p.tolist(),[],f.tolist())
    obj=bpy.data.objects.new(key,me);scene.collection.objects.link(obj)
    obj['purpose']='Potion workbench R3 body only; rotor and hinged lid remain in their own production packages'
    obj['source_corners']='FBX vertices and AO in local centimetres'
    for material in mats:me.materials.append(material)
    me.polygons.foreach_set('material_index',z['Materials'].astype('i4'))
    me.polygons.foreach_set('use_smooth',z['Smoothing'].astype('bool'))
    uv=me.uv_layers.new(name='UVMap')
    uv.data.foreach_set('uv',z['UV'][z['UVIndex']].astype('f4').ravel())
    ao=me.color_attributes.new(name='Col',type='BYTE_COLOR',domain='CORNER')
    ao.data.foreach_set('color_srgb',z['Colors'][z['ColorIndex']].astype('f4').ravel())
    me.normals_split_custom_set(z['Normals'][z['NormalsIndex']].astype('f4').tolist())
    me.update()
    if level:obj.hide_set(True);obj.hide_render=True
    else:obj.select_set(True);bpy.context.view_layer.objects.active=obj
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(output),compress=True,check_existing=False)
print('EDITABLE_ALCHEMY_BODY',str(output))

bpy.ops.object.select_all(action='DESELECT')
for level in range(4):
    key='SM_AlchemyBody_LOD'+str(level)
    obj=bpy.data.objects[key]
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active=obj
    dest=output.parent/(key+'.fbx')
    if dest.exists():raise ValueError(dest)
    bpy.ops.export_scene.fbx(
        filepath=str(dest),use_selection=True,object_types={'MESH'},apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_UNITS',axis_forward='-Y',axis_up='Z',
        mesh_smooth_type='FACE',use_tspace=True,colors_type='SRGB',add_leaf_bones=False,
        bake_anim=False,path_mode='STRIP')
    obj.select_set(False)
