"""Publish a V9 surface based on the fixed first-person rig in a private UE host."""
import unreal as u,os,json,math,gc
from pathlib import Path
from array import array
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART']);B=Path(os.environ['S12K_BATCH'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(B/'Native').resolve():raise RuntimeError('Use the private game package host')
E=u.EditorAssetLibrary;AT=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary;G=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries;LS=u.GeometryScript_List;ED=u.GeometryScript_MeshEdits;BW=u.GeometryScript_BoneWeights;MT=u.GeometryScript_Materials
read=lambda f:json.loads(f.read_text('utf8'))
folder='/Game/Weapons/Saiga12K/Finish10'
receipt={}
def load(p):
 a=u.load_asset(p)
 if not a:raise RuntimeError('Missing '+p)
 return a
def save(a):
 if not E.save_loaded_asset(a,False):raise RuntimeError(a.get_path_name())
 receipt[a.get_path_name()]=True
 (O/'mesh_saved.json').write_text(json.dumps(receipt,indent=1),'utf8')
 print('F10_SAVED',a.get_name(),flush=True)
parts=read(O/'slots.json')
byname={k:load(r['path']) for k,r in read(O/'materials.json').items()}
def extract(s):
 dm,r=G.copy_mesh_from_skeletal_mesh(s,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
 if r!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Read source')
 return dm
def binary(k,typ):
 a=array(typ);a.frombytes((O/k).read_bytes());return a
def apply(dm,mats,bone):
 data=binary('corner.bin','f');v=binary('vertices.bin','f');ix=binary('index.bin','i')
 if len(data)!=27*len(parts) or len(ix)!=3*len(parts):raise RuntimeError('Incomplete split corner data')
 u.GeometryScript_UVs.set_num_uv_sets(dm,max(3,Q.get_num_uv_sets(dm)))
 coords=[u.Vector(*v[i:i+3])for i in range(0,len(v),3)]
 weights=[u.GeometryScriptBoneWeight(bone_index=bone,weight=1.)]
 def points(positions):
  _,idx=ED.add_vertices_to_mesh(dm,LS.convert_array_to_vector_list(positions),True)
  verts=list(LS.convert_index_list_to_array(idx))
  for j in verts:BW.set_vertex_bone_weights(dm,j,weights)
  return verts
 ids=points(coords)
 batch=8192
 for lo in range(0,len(parts),batch):
  hi=min(len(parts),lo+batch)
  faces=[u.IntVector(ids[ix[i]],ids[ix[i+1]],ids[ix[i+2]])for i in range(lo*3,hi*3,3)]
  _,ti=ED.add_triangles_to_mesh(dm,LS.convert_array_to_triangle_list(faces),0,True)
  tids=list(LS.convert_index_list_to_array(ti))
  if len(tids)!=len(faces):raise RuntimeError('Append map lost face correspondence')
  for fi,tid in enumerate(tids,lo):
   if tid<0:
    vs=points([coords[i] for i in ix[fi*3:fi*3+3]])
    _,retry=ED.add_triangles_to_mesh(dm,LS.convert_array_to_triangle_list([u.IntVector(*vs)]),0,True)
    tid=LS.convert_index_list_to_array(retry)[0]
    if tid<0:raise RuntimeError('Invalid surface at '+str(fi))
   MT.set_triangle_material_id(dm,tid,mats[parts[fi]],True)
   start=fi*27
   ns=[u.Vector(*data[i:i+3])for i in range(start,start+27,9)]
   u.GeometryScript_Normals.set_mesh_triangle_normals(dm,tid,u.GeometryScriptTriangle(vector0=ns[0],vector1=ns[1],vector2=ns[2]),True)
   for ch in range(3):
    uv=[u.Vector2D(data[i],data[i+1]) for i in range(start+3+ch*2,start+27,9)]
    u.GeometryScript_UVs.set_mesh_triangle_u_vs(dm,ch,tid,u.GeometryScriptUVTriangle(uv0=uv[0],uv1=uv[1],uv2=uv[2]),True)
  print('F10_SURFACE',hi,len(parts),flush=True)
mesh=load('/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny')
dm=extract(mesh);sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem);lods=sk.get_lod_count(mesh)
slots=list(mesh.materials);mats=[s.material_interface for s in slots];names=[str(s.material_slot_name)for s in slots];replace={}
for k,m in byname.items():
 i=names.index('Saiga12K_'+k);replace[k]=i;mats[i]=m
if not all(mats):raise RuntimeError('Incomplete original slots')
tids=list(LS.convert_index_list_to_array(next(x for x in Q.get_all_triangle_i_ds(dm) if isinstance(x,u.GeometryScriptIndexList))))
remove={replace[k]for k in set(parts)};ED.delete_triangles_from_mesh(dm,LS.convert_array_to_index_list([t for t in tids if MT.get_triangle_material_id(dm,t)[0]in remove]),True)
_,bi=BW.get_all_bones_info(dm);bones={str(bb.name):bb.index for bb in bi}
apply(dm,replace,bones['WPN_root'])
opt=u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=True,replace_materials=True,new_materials=mats,new_material_slot_names=names,bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON)
_,rc=G.copy_mesh_to_skeletal_mesh(dm,mesh,opt,u.GeometryScriptMeshWriteLOD())
if rc!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Native model')
s=sk.get_lod_build_settings(mesh,0);s.recompute_normals=False;s.recompute_tangents=True;s.use_full_precision_u_vs=True;s.use_high_precision_tangent_basis=True;s.remove_degenerates=False;sk.set_lod_build_settings(mesh,0,s)
sk.regenerate_lod(mesh,lods,True,False)
payload=read(A/'v9.json')
def key(x):return tuple(round(e,4)for e in x)
wanted={key(row[:3])for rows in payload.values()for row in rows};index={}
_,a,_=Q.get_all_vertex_positions(extract(mesh),False)
for vi,v in enumerate(LS.convert_vector_list_to_array(a)):
 k=key([v.x,v.y,v.z])
 if k in wanted:index.setdefault(k,[]).append(vi)
print('F10_CORRECTIVE_KEYS',len(index),len(wanted),flush=True)
if len(index)!=len(wanted):raise RuntimeError('Lost vertices for corrective')
for n,rows in payload.items():
 md=extract(mesh)
 for row in rows:
  for j in index[key(row[:3])]:ED.set_vertex_position(md,j,u.Vector(*row[3:]),True)
 _,rc=G.copy_morph_target_to_skeletal_mesh(md,mesh,n,u.GeometryScriptCopyMorphTargetToAssetOptions(overwrite_existing_target=True,emit_transaction=False,defer_mesh_post_edit_change=False,copy_normals=False),u.GeometryScriptMeshWriteLOD())
 if rc!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(n)
 print('F10_CORRECTIVE',n,flush=True)
 del md
 gc.collect();u.SystemLibrary.collect_garbage()
E.set_metadata_tag(mesh,'S12K_Finish10','Photo09 contours / continuous cover normals / satin coatings / AKM_R2 / V9 arms')
save(mesh)
(O/'mesh_binding.json').write_text(json.dumps(dict(model=mesh.get_path_name(),slots=names,changed=replace,lods=lods,morph_targets=list(payload),root=bones['WPN_root'],preserved=[n for n in names if n not in ['Saiga12K_'+k for k in set(parts)]],geometry=sorted(set(parts))),indent=2),'utf8')
