"""Author the approved game mesh and its matching magazine in a private UE host."""
import unreal as u,os,json,math,gc
from pathlib import Path
from array import array
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART']);B=Path(os.environ['S12K_R3'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(B/'Native').resolve():raise RuntimeError('Use the private game package host')
E=u.EditorAssetLibrary;AT=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary;G=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries;LS=u.GeometryScript_List;ED=u.GeometryScript_MeshEdits;BW=u.GeometryScript_BoneWeights;MT=u.GeometryScript_Materials
read=lambda f:json.loads(f.read_text('utf8'))
folder='/Game/Weapons/Saiga12K/Photo07'
receipt=read(O/'mesh_saved.json')
def load(p):
 a=u.load_asset(p)
 if not a:raise RuntimeError('Missing '+p)
 return a
def save(a):
 if not E.save_loaded_asset(a,False):raise RuntimeError(a.get_path_name())
 receipt[a.get_path_name()]=True
 (O/'mesh_saved.json').write_text(json.dumps(receipt,indent=1),'utf8')
 print('V7_SAVED',a.get_name(),flush=True)
byname={'Magazine':load(folder+'/MI_Saiga12K_Magazine')}
def apply(dm,src,mats,weights):
 data=array('f');data.frombytes((O/src).read_bytes())
 count=len(data)//36
 u.GeometryScript_UVs.set_num_uv_sets(dm,max(3,Q.get_num_uv_sets(dm)))
 batch=11000
 for lo in range(0,count,batch):
  hi=min(count,lo+batch)
  vs=[u.Vector(data[i],data[i+1],data[i+2])for i in range(lo*36,hi*36,12)]
  _,idx=ED.add_vertices_to_mesh(dm,LS.convert_array_to_vector_list(vs),True);idx=list(LS.convert_index_list_to_array(idx))
  if weights:
   for i,j in enumerate(idx):BW.set_vertex_bone_weights(dm,j,weights[tags[lo+i//3]])
  _,ti=ED.add_triangles_to_mesh(dm,LS.convert_array_to_triangle_list([u.IntVector(*idx[i:i+3])for i in range(0,len(idx),3)]),0,True)
  for fi,id in enumerate(LS.convert_index_list_to_array(ti),lo):
   if id<0:raise RuntimeError('Rejected triangle '+str(fi))
   if mats:MT.set_triangle_material_id(dm,id,mats[parts[fi]],True)
   base=fi*36
   ns=[u.Vector(data[i],data[i+1],data[i+2])for i in range(base+3,base+36,12)]
   u.GeometryScript_Normals.set_mesh_triangle_normals(dm,id,u.GeometryScriptTriangle(vector0=ns[0],vector1=ns[1],vector2=ns[2]),True)
   for ch in range(3):
    uv=[u.Vector2D(data[i],data[i+1]) for i in range(base+6+ch*2,base+36,12)]
    u.GeometryScript_UVs.set_mesh_triangle_u_vs(dm,ch,id,u.GeometryScriptUVTriangle(uv0=uv[0],uv1=uv[1],uv2=uv[2]),True)
  print('V7_GEOMETRY',hi,count,flush=True)
drop=load('/Game/Weapons/DroppedMagazines_20261218/SM_DropMag_saiga12k')
em=u.DynamicMesh();apply(em,'drop.bin',None,None)
basis=array('f');basis.frombytes((O/'basis.bin').read_bytes())
def column(h):return LS.convert_array_to_vector_list([u.Vector(*basis[i:i+3])for i in range(h,len(basis),6)])
u.GeometryScript_Normals.set_mesh_per_vertex_tangents(em,column(0),column(3))
_,rc=G.copy_mesh_to_static_mesh(em,drop,u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=False),u.GeometryScriptMeshWriteLOD())
if rc!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Drop mesh')
drop.set_editor_property('static_materials',[u.StaticMaterial(material_interface=byname['Magazine'],material_slot_name='Saiga12K_Magazine')])
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
opt=u.StaticMeshReductionOptions();opt.auto_compute_lod_screen_size=False;opt.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=p,screen_size=s)for p,s in [(1.,1.),(.41,.20),(.14,.084)]]
sm.set_lods(drop,opt)
for i in range(sm.get_lod_count(drop)):
 s=sm.get_lod_build_settings(drop,i);s.generate_lightmap_u_vs=False;s.recompute_normals=False;s.recompute_tangents=False;s.use_high_precision_tangent_basis=True;s.use_full_precision_u_vs=True;sm.set_lod_build_settings(drop,i,s)
save(drop)
