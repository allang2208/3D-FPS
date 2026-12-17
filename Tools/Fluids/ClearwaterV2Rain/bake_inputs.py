from pathlib import Path
exec((Path(__file__).parent/'host.py').read_text(encoding='utf8'))
from catalog import *
from collections import Counter
import math
extra={}
for k in ['Roman','Lake','Brook','Terrace']:
    mi=must(plan[k]);m=mi.get_base_material()
    extra[k]=[mi.get_name(),m.get_name(),str(m.get_editor_property('shading_model')),textprop(m,'tangent_space_normal')]
    record(k,dict(parent=m.get_path_name(),nodes=graph(m)))
    print('CW2 donor',k,extra[k],flush=True)
record('additional',extra)
events='/Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_'
paths=[cave+'TransitionRooms/Meshes/SM_CAV_T_M3_Water',cave+'TransitionRooms/Meshes/SM_CAV_TUN_T06_Water',
       cave+'R12_MineBossArena/Meshes/SM_CAV_R12_MoatWater',cave+'ThemeRooms/Meshes/SM_CAV_TH_T2_PuddleWater',
       cave+'ThemeRooms/Meshes/SM_CAV_TH_T4_TailraceWater',events+'KarstMineralSpring_Water',events+'ResonantStalactite_Water']
inventory={}
for path in paths:
    mesh=must(path)
    lod=u.GeometryScriptMeshReadLOD()
    lod.set_editor_property('lod_type',u.GeometryScriptLODType.SOURCE_MODEL)
    lod.set_editor_property('lod_index',0)
    dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(mesh,u.new_object(u.DynamicMesh),u.GeometryScriptCopyMeshFromAssetOptions(),lod)
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(path)
    dm,vs,_=u.GeometryScript_MeshQueries.get_all_vertex_positions(dm,False)
    verts=[tuple(round(c,2) for c in v.to_tuple()) for v in u.GeometryScript_List.convert_vector_list_to_array(vs)]
    dm,ts,_=u.GeometryScript_MeshQueries.get_all_triangle_indices(dm,True)
    faces=[tuple(idx.to_tuple()) for idx in u.GeometryScript_List.convert_triangle_list_to_array(ts)]
    extent=[[min(a),max(a)] for a in zip(*verts)]
    srcfile=src/(mesh.get_name()+'.json')
    srcfile.write_text(json.dumps(dict(verts=verts,faces=faces),separators=(',',':')))
    inventory[path]=dict(bounds=extent,tris=len(faces),mat=mesh.get_material(0).get_path_name())
    print('CW2 baked',mesh.get_name(),len(verts),len(faces),extent,flush=True)
record('waterlines',inventory)
