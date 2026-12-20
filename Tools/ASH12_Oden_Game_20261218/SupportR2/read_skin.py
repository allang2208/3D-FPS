"""Read ASH-12 arm skin/sleeve weights, not other gameplay assets."""
import gzip,hashlib,json,math
from pathlib import Path
import unreal as u
P=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
O=P/'Work/ASH12_Oden_Game_20261218/SupportR2'
def pack(t):
    p,q,s=t.translation,t.rotation,t.scale3d
    return [p.x,p.y,p.z,q.x,q.y,q.z,q.w,s.x,s.y,s.z]
def load(path):
    a=u.load_asset(path)
    if not a: raise RuntimeError('Missing '+path)
    return a
def digest(path):
    return hashlib.sha256((P/'Content'/(path.split('.')[0].removeprefix('/Game/')+'.uasset')).read_bytes()).hexdigest()
def write(name,data):
    with gzip.open(O/name,'wt',encoding='utf-8') as f:json.dump(data,f,separators=(',',':'))

config=json.loads((P/'Content/ColdSteelData/modular_outfits.json').read_text(encoding='utf-8-sig'))
native='/Game/Weapons/ASH12/Surface20260919/SK_ASH12_Surface'
profile=config['profiles'][native+'.SK_ASH12_Surface']
paths={'native':native,'skin':profile['native_bare_skin'],'sleeve':profile['shirt'],'gloves':profile['gloves'],
       'chain':config['items']['ue_chainmail_shirt']['rig_meshes']['ASH12']}
Q=u.GeometryScript_MeshQueries;G=u.GeometryScript_AssetUtils;B=u.GeometryScript_BoneWeights
meshes={}
for key,path in paths.items():
    asset=load(path)
    dm,status=G.copy_mesh_from_skeletal_mesh(asset,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
    if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Read mesh '+path)
    _,pv,_=Q.get_all_vertex_positions(dm,False);ps=u.GeometryScript_List.convert_vector_list_to_array(pv)
    _,tv,_=Q.get_all_triangle_indices(dm,False);ts=u.GeometryScript_List.convert_triangle_list_to_array(tv)
    _,bones=B.get_all_bones_info(dm);names={b.index:str(b.name) for b in bones}
    data={'path':asset.get_path_name(),'sha256':digest(path),
          'positions':[[v.x,v.y,v.z] for v in ps],'triangles':[[t.x,t.y,t.z] for t in ts],
          'rest':{str(b.name):pack(b.world_transform) for b in bones},
          'parents':{str(b.name):names.get(b.parent_index) for b in bones},'weights':[],
          'materials':[str(m.material_slot_name) for m in asset.materials],
          'triangle_materials':[u.GeometryScript_Materials.get_triangle_material_id(dm,i)[0] for i in range(len(ts))]}
    for i in range(len(ps)):
        _,ws,ok=B.get_vertex_bone_weights(dm,i)
        if not ok:raise RuntimeError('Invalid weights '+key+':'+str(i))
        data['weights'].append({names[w.bone_index]:w.weight for w in ws if w.weight>0})
    print('ODEN_SURFACE',key,len(ps),len(ts),data['materials'])
    write(key+'.json.gz',data)
