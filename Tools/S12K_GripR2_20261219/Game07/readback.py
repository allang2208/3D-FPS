from pathlib import Path
import os,unreal as u,json
from array import array
O=Path(os.environ['S12K_WORK'])
P=u.AnimPoseExtensions
mesh=u.load_asset('/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny')
opt=u.AnimPoseEvaluationOptions()
opt.optional_skeletal_mesh=mesh
opt.evaluation_type=u.AnimDataEvalType.COMPRESSED
opt.should_retarget=True
opt.incorporate_root_motion_into_pose=False
def pack(t):
    return [getattr(t.translation,c) for c in 'xyz']+[getattr(t.rotation,c) for c in 'xyzw']+[getattr(t.scale3d,c) for c in 'xyz']

clip=u.load_asset('/Game/Weapons/Saiga12K/AKM_R2/base/A_S12K_base_idle')
pose=P.get_anim_pose_at_time(clip,0.,opt)
names=[str(n) for n in P.get_bone_names(pose)]
R=dict(names=names,reference={n:pack(P.get_ref_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)) for n in names})
G=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries;BW=u.GeometryScript_BoneWeights;LS=u.GeometryScript_List
dm,status=G.copy_mesh_from_skeletal_mesh(mesh,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Could not read actual native skin')
_,bones=BW.get_all_bones_info(dm)
R['bones']=[{'name':str(b.name),'parent':b.parent_index,'world':pack(b.world_transform)} for b in bones]
_,points,_=Q.get_all_vertex_positions(dm,False);points=list(LS.convert_vector_list_to_array(points))
_,triangles,_=Q.get_all_triangle_indices(dm,False);triangles=list(LS.convert_triangle_list_to_array(triangles))
left={i for i,b in enumerate(bones) if str(b.name).endswith('_l') and any(x in str(b.name) for x in ('hand','thumb','index','middle','ring','pinky','lowerarm','upperarm','clavicle'))}
vertices={};tris=[]
for ti,t in enumerate(triangles):
    mid,valid=u.GeometryScript_Materials.get_triangle_material_id(dm,ti)
    if str(mesh.materials[mid].material_slot_name).startswith('Saiga12K_'):continue
    ids=[t.x,t.y,t.z]
    for vi in ids:
        if vi in vertices:continue
        _,weights,valid=BW.get_vertex_bone_weights(dm,vi)
        ws=[[w.bone_index,w.weight] for w in weights if w.weight>0]
        if any(b in left for b,w in ws):vertices[vi]={'p':[getattr(points[vi],c) for c in 'xyz'],'w':ws}
    if all(vi in vertices for vi in ids):tris.append(ids)
R['skin']={'vertices':vertices,'triangles':tris}

(O/'final_skin.json').write_text(json.dumps(R,separators=(',',':')),'utf8')
print('R2_INPUT',len(vertices))
for k in ['angled','canted','prism','vertical','tactical_vertical','drum']:
 path='/Game/Weapons/Saiga12K/'+('Drum20261018/SM_Saiga12K_Drum20' if k=='drum' else 'Detail20261018/Attachments/SM_Saiga12K_'+k)
 grip=u.load_asset(path)
 dm,status=G.copy_mesh_from_static_mesh(grip,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL))
 if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(path)
 _,p,_=Q.get_all_vertex_positions(dm,False);p=list(LS.convert_vector_list_to_array(p))
 _,a,_=Q.get_all_triangle_indices(dm,False);a=list(LS.convert_triangle_list_to_array(a))
 obj=dict(path=path,positions=[[v.x,v.y,v.z] for v in p],triangles=[[v.x,v.y,v.z] for v in a])
 (O/(k+'.json')).write_text(json.dumps(obj,separators=(',',':')),'utf8')
 print('R2_INPUT',k,len(a))

def dump(asset,key,dst):
 clip=u.load_asset(asset)
 n=max(1,round(clip.get_play_length()*120)) if 'idle' not in key and not key.startswith('grip_') else 0
 buf=array('f')
 for i in range(n+1):
  pose=P.get_anim_pose_at_time(clip,min(i/120.,clip.get_play_length()),opt)
  for bn in names:
   tf=P.get_bone_pose(pose,bn,u.AnimPoseSpaces.LOCAL)
   p,q,t=tf.translation,tf.rotation,tf.scale3d
   buf.extend((p.x,p.y,p.z,q.x,q.y,q.z,q.w,t.x,t.y,t.z))
 dst.mkdir(exist_ok=True,parents=True)
 (dst/(key+'.bin')).write_bytes(buf.tobytes())
 print('R2_INPUT',key,n+1)


slots={str(x.material_slot_name): x.material_interface.get_path_name() if x.material_interface else '' for x in mesh.materials}
R={'slots':slots,'pose':{n:pack(P.get_bone_pose(pose,n,u.AnimPoseSpaces.WORLD)) for n in names if n.startswith('WPN')},'morphs':[str(m.get_name()) for m in mesh.get_editor_property('morph_targets')]}
(O/'final_native.json').write_text(json.dumps(R,indent=1),'utf8')
print('V7_MESH',len(slots))
for f,bank in json.loads((O/'catalog.json').read_text('utf8')).items():
 for c in bank['clips']:
  dump(c['path'],c['key'],O/'Installed'/f)
