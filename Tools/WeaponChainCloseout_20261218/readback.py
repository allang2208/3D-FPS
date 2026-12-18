"""Read saved packages in a fresh Unreal commandlet. Writes JSON only."""
import unreal as u, json, traceback, os
from pathlib import Path
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
out=root/'Work/WeaponChainCloseout_20261218'
folders=['HK416/HeavyHydraulic_20261214','HK416/SilentHunter_20261214','QBZ191/Obsidian20261216','QBZ191/Argent20261217','QBZ191/Skeleton20261218','SkeletonFamily20261218','PolymerMagazine191201_20261216']
R=u.AssetRegistryHelpers.get_asset_registry()
R.wait_for_completion()
st=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
sk=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
mats={};tex={};meshes={};errors={}
def get(o,k,default=None):
 try:return o.get_editor_property(k)
 except Exception:return default
def path(o):return o.get_path_name().split('.')[0] if o else None
def readmat(m):
 if not m:return None
 p=path(m)
 if p in mats:return p
 b=m
 while get(b,'parent'):b=get(b,'parent')
 mats[p]=dict(parent=path(b),blend=str(get(b,'blend_mode')),nano=get(b,'used_with_nanite'),skeletal=get(b,'used_with_skeletal_mesh'),textures=[path(get(v,'parameter_value')) for v in get(m,'texture_parameter_values',[])])
 return p
for folder in folders:
 for item in R.get_assets_by_path('/Game/Weapons/'+folder,recursive=True):
  p=str(item.package_name);kind=str(item.asset_class_path.asset_name)
  if kind not in ['Texture2D','StaticMesh','SkeletalMesh','Material','MaterialInstanceConstant']:continue
  try:
   obj=item.get_asset()
   if not obj:raise ValueError(p)
   if kind=='Texture2D':
    tex[p]=dict(size=[obj.blueprint_get_size_x(),obj.blueprint_get_size_y()],compression=str(get(obj,'compression_settings')),srgb=get(obj,'srgb'),never=get(obj,'never_stream'),mips=str(get(obj,'mip_gen_settings')),group=str(get(obj,'lod_group')),bias=get(obj,'lod_bias'))
   elif kind.startswith('Material'):readmat(obj)
   else:
    rig=kind=='SkeletalMesh';sub=sk if rig else st;n=sub.get_lod_count(obj)
    row=meshes[p]=dict(type=kind,nanite=get(get(obj,'nanite_settings'),'enabled'),lods=n,tri=[],verts=[],screen=[],slots=[],collision=None)
    if rig:
     row.update(skeleton=path(get(obj,'skeleton')),physics=path(get(obj,'physics_asset')))
     row['slots']=[readmat(get(v,'material_interface')) for v in obj.materials]
     for i in range(n):
      row['verts'].append(sk.get_num_verts(obj,i))
      dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False,request_tangents=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=i))
      row['tri'].append(dm.get_triangle_count())
     row['screen']=[str(get(x,'screen_size')) for x in get(obj,'lod_info',[])]
    else:
     row['slots']=[readmat(get(v,'material_interface')) for v in obj.static_materials]
     body=get(obj,'body_setup');g=get(body,'agg_geom')
     row.update(collision=[len(get(g,k,[])) for k in ('box_elems','sphere_elems','sphyl_elems','convex_elems')],trace=str(get(body,'collision_trace_flag')),rt=get(obj,'support_ray_tracing'))
     row['tri']=[obj.get_num_triangles(i) for i in range(n)]
     row['verts']=[st.get_number_verts(obj,i) for i in range(n)]
     row['screen']=list(st.get_lod_screen_sizes(obj))
  except Exception:errors[p]=traceback.format_exc()
(out/(os.getenv('WCA_PHASE','initial')+'.json')).write_text(json.dumps(dict(meshes=meshes,textures=tex,materials=mats,errors=errors),indent=2,default=str),encoding='utf8')
u.log('WCA counts '+str([len(v) for v in [meshes,tex,mats,errors]]))
