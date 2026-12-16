"""Take modelling inputs directly from current mounted outfit meshes, including later fits."""
import json, gc
from pathlib import Path
from array import array
import unreal as u

P = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
R = Path("F:/FPSGAMEData/ArtProduction/BeltAtelier20261216")
D = P/"Content/ColdSteelData"
G,Q,L,M = u.GeometryScript_AssetUtils,u.GeometryScript_MeshQueries,u.GeometryScript_List,u.GeometryScript_Materials
items = json.loads((D/'items.json').read_text(encoding='utf-8-sig'))
outfit = json.loads((D/'modular_outfits.json').read_text(encoding='utf-8-sig'))
belts = dict(Tactical='ue_tactical_magazine_belt', Quiver='ue_leather_quiver_belt',
             Melee='ue_melee_combat_belt', Arcane='ue_arcane_conduit_belt')
jobs={}
for name,key in belts.items():
    paths = {items[key]['world_mesh']:'pickup'}
    for table in (outfit, *outfit['body_variants'].values()):
        item = table['items'][key]
        for fit in [item, *item.get('shirt_fit_meshes',{}).values(), *item.get('pants_fit_meshes',{}).values()]:
            for layer in ('rig_meshes','owner_body_meshes'):
                for body,asset in fit.get(layer,{}).items():
                    paths[asset]=body
    for path,body in paths.items():
        if '/BeltAtelier20261216/' in path:
            raise RuntimeError('Already published. Keep the original fitted inputs in Source and reuse sources.json.')
        stem = path.split('.')[-1]
        jobs[stem]=dict(path=path,body=body,family=name,item=key)
R.mkdir(exist_ok=True,parents=True)
for index,(stem,row) in enumerate(jobs.items()):
    path=row['path']
    dest=R/'Source'/stem
    dest.mkdir(exist_ok=True,parents=True)
    obj=u.load_asset(path)
    if not obj: raise RuntimeError(path)
    sk=isinstance(obj,u.SkeletalMesh)
    slots = obj.get_editor_property('materials' if sk else 'static_materials')
    row['slots']=[str(x.get_editor_property('material_slot_name')) for x in slots]
    row['materials']=[x.get_editor_property('material_interface').get_path_name() for x in slots]
    read=G.copy_mesh_from_skeletal_mesh if sk else G.copy_mesh_from_static_mesh
    for level in range(3):
        base=dest/str(level)
        if base.with_suffix('.mat').exists(): continue
        dm,status=read(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD(lod_index=level))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(str(base))
        _,pos,_=Q.get_all_vertex_positions(dm,False)
        _,tri,_=Q.get_all_triangle_indices(dm,False)
        _,mat,_=M.get_all_triangle_material_i_ds(dm)
        array('f',(c for p in L.convert_vector_list_to_array(pos) for c in (p.x,p.y,p.z))).tofile(base.with_suffix('.pos').open('wb'))
        array('i',(c for t in L.convert_triangle_list_to_array(tri) for c in (t.x,t.y,t.z))).tofile(base.with_suffix('.tri').open('wb'))
        array('i',L.convert_index_list_to_array(mat)).tofile(base.with_suffix('.mat').open('wb'))
        del dm,tri,pos,mat
    (R/'sources.json').write_text(json.dumps({k:v for k,v in jobs.items() if 'slots' in v},indent=2),encoding='utf-8')
    u.log('BELT SOURCE '+stem)
    del obj
    if index%6==5: gc.collect();u.SystemLibrary.collect_garbage()
u.log('ATELIER SOURCES '+str(len(jobs)))
