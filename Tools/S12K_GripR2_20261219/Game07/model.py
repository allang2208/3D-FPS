"""Author the approved game mesh and its matching magazine in a private UE host."""
import unreal as u,os,json,math,gc
from pathlib import Path
from array import array
O=Path(os.environ['S12K_WORK']);A=Path(os.environ['S12K_ART']);B=Path(os.environ['S12K_R3'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=(B/'Native').resolve():raise RuntimeError('Use the private game package host')
E=u.EditorAssetLibrary;AT=u.AssetToolsHelpers.get_asset_tools();L=u.MaterialEditingLibrary;G=u.GeometryScript_AssetUtils;Q=u.GeometryScript_MeshQueries;LS=u.GeometryScript_List;ED=u.GeometryScript_MeshEdits;BW=u.GeometryScript_BoneWeights;MT=u.GeometryScript_Materials
read=lambda f:json.loads(f.read_text('utf8'))
folder='/Game/Weapons/Saiga12K/Photo07'
receipt={}
def load(p):
 a=u.load_asset(p)
 if not a:raise RuntimeError('Missing '+p)
 return a
def save(a):
 if not E.save_loaded_asset(a,False):raise RuntimeError(a.get_path_name())
 receipt[a.get_path_name()]=True
 (O/'mesh_saved.json').write_text(json.dumps(receipt,indent=1),'utf8')
 print('V7_SAVED',a.get_name(),flush=True)
def node(m,cls,**kw):
 n=L.create_material_expression(m,cls)
 for k,v in kw.items():n.set_editor_property(k,v)
 return n
def custom(m,label,code,pins,size):
 n=node(m,u.MaterialExpressionCustom,description=label,code=code,output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(size)))
 ins=[]
 for key in pins:
  x=u.CustomInput();x.set_editor_property('input_name',key);ins.append(x)
 n.set_editor_property('inputs',ins)
 for k,v in pins.items():
  if not L.connect_material_expressions(v,'',n,k):raise RuntimeError(k)
 return n
def matgraph():
 name='M_S12K_Stamped07'
 if E.does_asset_exist(folder+'/'+name):return load(folder+'/'+name)
 m=AT.create_asset(name,folder,u.Material,u.MaterialFactoryNew())
 m.set_editor_property('two_sided',True)
 m.set_editor_property('used_with_skeletal_mesh',True)
 m.set_editor_property('used_with_morph_targets',True) if hasattr(m,'used_with_morph_targets') else None
 coords=[node(m,u.MaterialExpressionTextureCoordinate,coordinate_index=i) for i in range(3)]
 tex=node(m,u.MaterialExpressionTextureObjectParameter,parameter_name='SurfaceGrain',texture=load('/Game/Weapons/WeaponSurface/Textures/T_WS_Grain'),sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
 def val(key,f):return node(m,u.MaterialExpressionScalarParameter,parameter_name=key,default_value=f)
 clr=node(m,u.MaterialExpressionVectorParameter,parameter_name='FinishColor',default_value=u.LinearColor(.031,.036,.041,1.))
 wet=val('WeaponWetness',0.);metal=val('Metallic',.71);rough=val('Roughness',.42)
 grain=custom(m,'Parkerized and moulded grain','return Texture2DSample(T,TSampler,U);',dict(T=tex,U=coords[0]),4)
 wear=custom(m,'Wear on the painted receiver',"""
float t=(YZ.y-1.173)/3.156;
float arcDistance=abs(YZ.x-8.036-.003*t+.256*(1.-t)*(1.-t)+(Gr.r-.5)*.011);
float gap=.021+(Gr.g-.5)*.03;
float aa=max(fwidth(arcDistance)*.72,.004);
return Flag.y*saturate(t*44)*saturate((1.-t)*30)*(1.-smoothstep(gap-aa,gap+aa,arcDistance))*(.18+Gr.g*1.18);
""",dict(YZ=coords[2],Flag=coords[1],Gr=grain),1)
 dx=custom(m,'Fine grain slopes',"""
float2 uv=U;
float h=Gr.r+.45*Gr.a;
float4 px=Texture2DSample(T,TSampler,uv+float2(.001,0));
float4 py=Texture2DSample(T,TSampler,uv+float2(0,.001));
return normalize(float3((float2(h,h)-float2(px.r+.45*px.a,py.r+.45*py.a))*(.50-.22*Met),1));
""",dict(U=coords[0],Gr=grain,T=tex,Met=metal),3)
 props={'BASE_COLOR':custom(m,'Oiled steel, polymer and impressions',"""
float3 tint=C.rgb*Data.x*(.705+.31*Gr.r+.28*Gr.g);
float polish=saturate(Gr.b*.21*Met+W);
return lerp(tint,float3(.184,.173,.152),polish)*(1.-.23*saturate(Wet));
""",dict(C=clr,Data=coords[1],Gr=grain,W=wear,Wet=wet,Met=metal),3),
 'NORMAL':dx,'ROUGHNESS':custom(m,'Satin and worn edges','return clamp(Rgh+(.48-Gr.r)*.18+(.5-Gr.g)*.16-.095*W-.085*Gr.b-.21*saturate(Wet),.16,.8);',dict(Gr=grain,Rgh=rough,W=wear,Wet=wet),1),'METALLIC':metal}
 for k,n in props.items():
  if not L.connect_material_property(n,'',getattr(u.MaterialProperty,'MP_'+k)):raise RuntimeError(k)
 L.layout_material_expressions(m)
 errors=L.recompile_material(m)
 if errors:raise RuntimeError('S12K material compilation failed: '+str(errors))
 save(m);return m
master=matgraph()
def material(part):
 clr,metal,rough={
 'Body':((.031,.034,.038),.59,.43),'Bolt':((.033,.037,.041),.79,.346),'Safety':((.031,.035,.039),.72,.402),
 'Fasteners':((.022,.024,.026),.77,.346),'LaserMark':((.024,.028,.032),.74,.47),'ReceiverInterior':((.012,.014,.016),.67,.44),
 'Magazine':((.0145,.0161,.0178),.016,.445),'Handguard':((.018,.019,.021),.024,.48)}[part]
 name='MI_Saiga12K_'+part
 mi=load(folder+'/'+name) if E.does_asset_exist(folder+'/'+name) else AT.create_asset(name,folder,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
 L.set_material_instance_parent(mi,master)
 L.set_material_instance_vector_parameter_value(mi,'FinishColor',u.LinearColor(*clr,1.))
 for k,v in [('Metallic',metal),('Roughness',rough)]:L.set_material_instance_scalar_parameter_value(mi,k,v)
 L.update_material_instance(mi);save(mi);return mi
parts,tags=read(O/'groups.json')
byname={k:material(k) for k in sorted(set(parts))}
def extract(s):
 dm,r=G.copy_mesh_from_skeletal_mesh(s,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(),u.GeometryScriptMeshReadLOD())
 if r!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Read source')
 return dm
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
_,rc=G.copy_mesh_to_static_mesh(em,drop,u.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=False,enable_recompute_tangents=True),u.GeometryScriptMeshWriteLOD())
if rc!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Drop mesh')
drop.set_editor_property('static_materials',[u.StaticMaterial(material_interface=byname['Magazine'],material_slot_name='Saiga12K_Magazine')])
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
opt=u.StaticMeshReductionOptions();opt.auto_compute_lod_screen_size=False;opt.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=p,screen_size=s)for p,s in [(1.,1.),(.41,.20),(.14,.084)]]
sm.set_lods(drop,opt)
for i in range(sm.get_lod_count(drop)):
 s=sm.get_lod_build_settings(drop,i);s.generate_lightmap_u_vs=False;s.recompute_normals=False;s.use_full_precision_u_vs=True;sm.set_lod_build_settings(drop,i,s)
save(drop)
mesh=load('/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny')
dm=extract(mesh);sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem);lods=sk.get_lod_count(mesh)
slots=list(mesh.materials);mats=[s.material_interface for s in slots];names=[str(s.material_slot_name)for s in slots];replace={}
for k,m in byname.items():
 i=names.index('Saiga12K_'+k);replace[k]=i;mats[i]=m
if not all(mats):raise RuntimeError('Incomplete original slots')
tids=list(LS.convert_index_list_to_array(next(x for x in Q.get_all_triangle_i_ds(dm) if isinstance(x,u.GeometryScriptIndexList))))
remove=set(replace.values());ED.delete_triangles_from_mesh(dm,LS.convert_array_to_index_list([t for t in tids if MT.get_triangle_material_id(dm,t)[0]in remove]),True)
_,bi=BW.get_all_bones_info(dm);bones={str(bb.name):bb.index for bb in bi}
def weight(k,v=1.):return u.GeometryScriptBoneWeight(bone_index=bones[k],weight=v)
weights={'bolt':[weight('WPN_bolt')],'mag':[weight('WPN_SOCKET_Magazine')],'fixed':[weight('WPN_root')],'shade':[weight('WPN_root',.472),weight('WPN_bolt',.528)]}
apply(dm,'surface.bin',replace,weights)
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
print('V7_CORRECTIVE_KEYS',len(index),len(wanted),flush=True)
if len(index)!=len(wanted):raise RuntimeError('Lost vertices for corrective')
for n,rows in payload.items():
 md=extract(mesh)
 for row in rows:
  for j in index[key(row[:3])]:ED.set_vertex_position(md,j,u.Vector(*row[3:]),True)
 _,rc=G.copy_morph_target_to_skeletal_mesh(md,mesh,n,u.GeometryScriptCopyMorphTargetToAssetOptions(overwrite_existing_target=True,emit_transaction=False,defer_mesh_post_edit_change=False,copy_normals=False),u.GeometryScriptMeshWriteLOD())
 if rc!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(n)
 print('V7_CORRECTIVE',n,flush=True)
 del md
 gc.collect();u.SystemLibrary.collect_garbage()
E.set_metadata_tag(mesh,'S12K_Photo07','Photo07; original V9 skeleton and arm correctives; AKM_R2; linked shade; V7 stock magazine')
save(mesh)
