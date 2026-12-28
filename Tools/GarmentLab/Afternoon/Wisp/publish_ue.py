"""Independent R14 assets and per-level material and triangle counts."""
from pathlib import Path
import runpy,unreal as u,json
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ctx=runpy.run_path(str(P/'Tools/GarmentLab/Afternoon/publish_ue.py'),init_globals={'wisp_batch':True})
receipt={}
S=ctx['S'];G=ctx['G']
for name in ('Hood','Traveler'):
    mesh=ctx['load'](ctx['dest']+'/SK_Afternoon_'+name+'_Wisp_Kaitlin')
    levels=[]
    for i in range(S.get_lod_count(mesh)):
        dm,status=G.copy_mesh_from_skeletal_mesh(mesh,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(
            apply_build_settings=False,request_tangents=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(name+' render section data')
        slots=[S.get_lod_material_slot(mesh,i,k) for k in range(S.get_num_sections(mesh,i))]
        levels.append(dict(level=i,triangles=dm.get_triangle_count(),vertices=dm.get_vertex_count(),material_ids=slots))
    receipt[name]=levels
    u.log('AFTERNOON_LEVELS '+name+' '+str(levels))
(ctx['batch']/'levels.json').write_text(json.dumps(receipt,indent=2))
