"""Rescale the four live, already grounded render meshes and their UCX in the same local frame."""
import sys,json,bpy
from pathlib import Path
from mathutils import Matrix
root,out=map(Path,sys.argv[sys.argv.index('--')+1:])
result=[]
for slot in range(4):
    name=f'SM_LS_Rock_0{slot}A_Stone'
    key='GraniteSetABC_20261219' if slot else 'GraniteHarvest_20261219'
    path=root/key/('GraniteABC_Harvest.blend' if slot else 'Granite_Harvest.blend')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(path),link=False) as (lib,chosen):
        chosen.objects=[n for n in lib.objects if n==name or n.startswith('UCX_'+name+'_')]
    for ob in chosen.objects:
        bpy.context.scene.collection.objects.link(ob)
        ob.hide_render=False
        ob.hide_viewport=False
        ob.hide_set(False)
        ob.matrix_world=Matrix.Identity(4)
        ob.data.transform(Matrix.Scale(1.25,4))
        ob.data.update()
        ob.select_set(True)
    mesh=bpy.data.objects[name]
    bpy.context.view_layer.objects.active=mesh
    # Work from the original import record rather than the mutable live index. Rebuilding
    # should never multiply size metadata on top of the previous 1.25 release.
    expected=next(row for row in json.loads((root/key/'variants.json').read_text(encoding='utf-8-sig')) if row['name']==name)
    if expected['source_job']!=mesh.get('source_job',mesh.get('job')) or len(chosen.objects)-1!=[3,4,4,3][slot]:
        raise RuntimeError('Expected approved model and UCX for '+name)
    dest=out/'FBX'/(name+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,object_types={'MESH'},apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',use_tspace=True,add_leaf_bones=False,bake_anim=False,path_mode='STRIP',use_custom_props=False)
    expected.update(fbx=str(dest),size_cm=[v*1.25 for v in expected['size_cm']],min_z_cm=-45.,
        max_z_cm=expected['max_z_cm']*1.25,hulls=len(chosen.objects)-1,base_blend=str(path),uniform_scale=1.25)
    result.append(expected)
    print('RIVERHARVEST',name,len(chosen.objects)-1,flush=True)
(out/'variants.json').write_text(json.dumps(result,indent=2),encoding='utf8')
