"""Stage the new stock and its private material instances. No changes to the shared parents."""
import unreal as u, json, re
from pathlib import Path
host=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
assert (host/'StockLibrary.uproject').exists()
base=host.parent
dest='/Game/Weapons/SkeletonFamily20261218'
A=u.AssetToolsHelpers.get_asset_tools()
E=u.EditorAssetLibrary;L=u.MaterialEditingLibrary
ST=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
saved=[]
def save(obj):
 path=obj.get_path_name()
 if not (path.startswith(dest+'/') or path.startswith('/Game/ColdSteelData/AttachmentIcons20260913/')):raise RuntimeError(path)
 obj.modify()
 if not E.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+path)
 saved.append(path)
def ingest(path,folder,opts=None):
 task=u.AssetImportTask();task.automated=True;task.filename=str(path);task.destination_path=folder
 task.destination_name=path.stem;task.replace_existing=True;task.replace_existing_settings=True;task.save=False
 if opts:task.options=opts
 A.import_asset_tasks([task])
 obj=u.load_asset(folder+'/'+path.stem)
 if not obj or not task.imported_object_paths:raise RuntimeError('Missing '+str(path))
 return obj
def tex(name):
 img=ingest(base/'PBR'/('T_SKF_'+name+'.png'),dest+'/Textures')
 comp=u.TextureCompressionSettings
 img.set_editor_property('compression_settings',dict(NormalDX=comp.TC_NORMALMAP,SurfaceMask=comp.TC_MASKS,Roughness=comp.TC_GRAYSCALE,BaseColor=comp.TC_DEFAULT)[name])
 img.set_editor_property('srgb',name=='BaseColor')
 img.set_editor_property('virtual_texture_streaming',False)
 img.set_editor_property('never_stream',False)
 img.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP if name=='NormalDX' else u.TextureGroup.TEXTUREGROUP_WEAPON)
 save(img);return img
maps={param:tex(k) for param,k in [('SourceBaseColor','BaseColor'),('SourceRoughness','Roughness'),('SurfaceNormal','NormalDX'),('SurfaceMask','SurfaceMask')]}
bound={}
for label,pre,metal in [('Anodized','CleanAnodized',1),('Steel','CleanSatinSteel',1),('Polymer','CleanPolymer',0),('Rubber','Rubber',0)]:
 parent=u.load_asset('/Game/Weapons/WeaponSurface/Presets/MI_WS_'+pre)
 if not parent:raise RuntimeError(pre)
 n='MI_SKF_'+label;directory=dest+'/Materials'
 m=u.load_asset(directory+'/'+n) if E.does_asset_exist(directory+'/'+n) else A.create_asset(n,directory,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
 m.set_editor_property('parent',parent)
 for key,img in maps.items():L.set_material_instance_texture_parameter_value(m,key,img)
 for key,value in dict(SourceColorWeight=1.,SourceRoughnessWeight=1.,SourceRoughnessPivot=.5,Roughness=.5,Metallic=float(metal),
     EdgeMetallic=float(metal),GrainRoughness=.012,MottleColor=0.,MottleRoughness=0.,ScratchAmount=0.,EdgeWear=0.,
     HandlingPolish=.012,EdgeHighlight=.03,Stipple=.014 if label=='Rubber' else 0.,CavityDarken=.15,CavityRoughness=.02,MaskUVChannel=0.,AOStrength=1.).items():
  L.set_material_instance_scalar_parameter_value(m,key,value)
 L.update_material_instance(m);save(m);bound['M_SKF_'+label]=m
bound['M_SKF_NeckSteel']=u.load_asset('/Game/Weapons/WeaponSurface/Presets/MI_WS_CleanSatinSteel')
bound['M_SKF_NeckPolymer']=u.load_asset('/Game/Weapons/WeaponSurface/Presets/MI_WS_CleanPolymer')
def stage(label,row):
 opt=u.FbxImportUI();opt.automated_import_should_detect_type=False;opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
 opt.import_as_skeletal=False;opt.import_mesh=True;opt.import_animations=False;opt.import_materials=False;opt.import_textures=False;opt.create_physics_asset=False
 im=opt.static_mesh_import_data;im.combine_meshes=True;im.auto_generate_collision=False
 im.set_editor_property('generate_lightmap_u_vs',False)
 im.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
 flag='Interchange.FeatureFlags.Import.FBX'
 prev=u.SystemLibrary.get_console_variable_int_value(flag)
 try:
  u.SystemLibrary.execute_console_command(None,flag+' 0')
  mesh=ingest(base/row['file'],dest+'/'+label,opt)
 finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(prev))
 slots=list(mesh.static_materials)
 for i,slot in enumerate(slots):
  key=re.sub(r'[._]\d{3}$','',str(slot.material_slot_name))
  slot.material_interface=bound[key]
  slot.material_slot_name=key
  slots[i]=slot
 mesh.set_editor_property('static_materials',slots)
 ns=mesh.get_editor_property('nanite_settings');ns.set_editor_property('enabled',False);mesh.set_editor_property('nanite_settings',ns)
 ST.remove_collisions(mesh)
 lod=u.StaticMeshReductionOptions();lod.auto_compute_lod_screen_size=False
 lod.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=sc) for f,sc in [(1.,1.),(.51,.21),(.195,.094),(.071,.038)]]
 for i in [0]:
  b=ST.get_lod_build_settings(mesh,i)
  for k,v in [('recompute_normals',False),('recompute_tangents',True),('use_high_precision_tangent_basis',True),('use_full_precision_u_vs',True),('generate_lightmap_u_vs',False)]:b.set_editor_property(k,v)
  ST.set_lod_build_settings(mesh,i,b)
 ST.set_lods(mesh,lod)
 save(mesh)
 return dict(path=mesh.get_path_name(),slots=[str(x.material_slot_name) for x in mesh.static_materials],lods=int(ST.get_lod_count(mesh)))
catalog=json.loads((base/'profiles.json').read_text())
receipt=base/'saved.json'
info=json.loads(receipt.read_text()) if receipt.exists() else {'meshes':{},'packages':[]}
def commit():
 info['packages']=sorted(set(info['packages']+saved))
 receipt.write_text(json.dumps(info,indent=2))
requested=json.loads((host/'requested.json').read_text())
for label,row in catalog.items():
 if requested and label not in requested:continue
 info['meshes'][label]=stage(label,row)
 commit()
 u.log('STOCK_LIBRARY '+label+' saved')
for sub in ('AttachmentIcons20260913','AttachmentIcons20260913/FramedFirearms'):
 tx=ingest(host/'Content/ColdSteelData'/sub/'stock_skeleton.png','/Game/ColdSteelData/'+sub)
 tx.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
 tx.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
 tx.set_editor_property('never_stream',True);tx.set_editor_property('srgb',True)
 tx.modify();save(tx)
commit()
u.log('STOCKS_SAVED '+str(len(saved)))
