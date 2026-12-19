from pathlib import Path
import unreal as u,json,os
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
out=job/('Revised' if (job/'changed.json').exists() else 'Baseline');out.mkdir(exist_ok=True)
G=u.GeometryScript_AssetUtils;B=u.GeometryScript_BoneWeights;Q=u.GeometryScript_MeshQueries;P=u.AnimPoseExtensions
def xyz(v):return [v.x,v.y,v.z]
def pack(t):return xyz(t.translation)+xyz(t.rotation)+[t.rotation.w]+xyz(t.scale3d)
def read(key,model,path,stem,side):
    asset=u.load_asset('/Game/'+model)
    dm,status=G.copy_mesh_from_skeletal_mesh(asset,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    _,bones=B.get_all_bones_info(dm)
    _,vectors,_=Q.get_all_vertex_positions(dm,False);positions=u.GeometryScript_List.convert_vector_list_to_array(vectors)
    _,indices,_=Q.get_all_triangle_indices(dm,False);triangles=u.GeometryScript_List.convert_triangle_list_to_array(indices)
    weights=[]
    for vi in range(len(positions)):
        _,bindings,valid=B.get_vertex_bone_weights(dm,vi)
        weights.append([[w.bone_index,w.weight] for w in bindings if w.weight>0])
    names=[str(b.name) for b in bones]
    info=dict(source=model,sk=asset.skeleton.get_path_name(),v=[xyz(v) for v in positions],f=[xyz(t) for t in triangles],w=weights,slots=[str(m.material_slot_name) for m in asset.materials],
        ids=[u.GeometryScript_Materials.get_triangle_material_id(dm,i)[0] for i in range(len(triangles))],
        names=names,parents=[b.parent_index for b in bones],ref=[pack(b.world_transform) for b in bones])
    (out/(key+'.json')).write_text(json.dumps(info,separators=(',',':')))
    print('FIT_STAGE',key,len(positions),flush=True)
for k,v in json.loads((job/'garments.json').read_text()).items():read(k,v,'','','')
