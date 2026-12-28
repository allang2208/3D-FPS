"""Read the actual leather / skin boundary on fingerless glove followers."""
from pathlib import Path
import unreal as u
import json
W=Path(__file__).resolve().parents[2]/'Work/BareSkinV10_20261226'
Q=u.GeometryScript_MeshQueries
rows={}
for line in (W/'gloves.txt').read_text().splitlines():
    key,name=line.split()
    mesh=u.load_asset(name)
    slots={i for i,s in enumerate(mesh.materials) if s.material_interface and 'Fingerless' in s.material_interface.get_name()}
    dm,_=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(mesh,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    _,ps,_=Q.get_all_vertex_positions(dm,False);ps=u.GeometryScript_List.convert_vector_list_to_array(ps)
    _,ts,_=Q.get_all_triangle_indices(dm,False);ts=u.GeometryScript_List.convert_triangle_list_to_array(ts)
    ids=u.GeometryScript_List.convert_index_list_to_array(u.GeometryScript_Materials.get_all_triangle_material_i_ds(dm)[1])
    owned=set();leather=set()
    for ti,mid in enumerate(ids):
        t=ts[ti];(leather if mid in slots else owned).update((t.x,t.y,t.z))
    pos=lambda v: (round(ps[v].x,4),round(ps[v].y,4),round(ps[v].z,4))
    seam={pos(v) for v in leather}
    edge=sorted((owned&leather)|{v for v in owned if pos(v) in seam})
    rows[key]=dict(shared=[[ps[v].x,ps[v].y,ps[v].z] for v in edge],leather=len(leather))
    print('BARE10 rim',key,len(edge),len(leather),flush=True)
    dm=ts=ps=None
    if len(rows)%6==0:u.SystemLibrary.collect_garbage()
(W/'rims.json').write_text(json.dumps(rows))
