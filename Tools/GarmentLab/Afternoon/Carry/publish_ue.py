import runpy,json
from pathlib import Path
import unreal as u
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
ctx=runpy.run_path(str(P/'Tools/GarmentLab/Afternoon/publish_ue.py'),init_globals={'carry_batch':True})
S=ctx['S'];G=ctx['G'];sk=ctx['load'](ctx['dest']+'/SK_Afternoon_Traveler_Carry_Kaitlin')
info=[]
for i in range(S.get_lod_count(sk)):
    dm,status=G.copy_mesh_from_skeletal_mesh(sk,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(
      apply_build_settings=False,request_tangents=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
    ids=[S.get_lod_material_slot(sk,i,j) for j in range(S.get_num_sections(sk,i))]
    info.append(dict(level=i,triangles=dm.get_triangle_count(),materials=ids))
    if status!=u.GeometryScriptOutcomePins.SUCCESS or set(ids)!=set(range(4)):raise RuntimeError('Missing suspension section')
(ctx['batch']/'levels.json').write_text(json.dumps(info,indent=2))
u.log('AFTERNOON_CARRY_LEVELS '+str(info))
