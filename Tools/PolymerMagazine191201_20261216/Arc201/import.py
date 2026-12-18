"""Import only the new shared appearance family. Run via the project bridge or PythonScript."""
from pathlib import Path
import unreal as u,json,shutil,hashlib,os
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
task='PolymerMagazine191201_20261216'
w=Path(os.environ.get('POLY_WORK',str(root/'Work'/task/'Arc201_20261217')))
prod=Path('F:/FPSGAMEData/ArtProduction')/task/'Arc201_20261217'
dest='/Game/Weapons/'+task
original='/Game/Weapons/QBZ191/Obsidian20261216/Materials'
L=u.MaterialEditingLibrary;E=u.EditorAssetLibrary;A=u.AssetToolsHelpers.get_asset_tools()
sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
level=u.get_editor_subsystem(u.LevelEditorSubsystem) if __name__=='polymer_appearance' else None
if level and level.is_in_play_in_editor():raise RuntimeError('PIE_ACTIVE')
if __name__=='polymer_appearance' and any(x.get_path_name().startswith(dest+'/') for x in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()):raise RuntimeError('Pending user edits')
def save(asset):
 asset.modify()
 if not E.save_loaded_asset(asset,False):raise RuntimeError(asset.get_path_name())
def mask():
 path=dest+'/M_PolymerCounter'
 if E.does_asset_exist(path):
  mat=u.load_asset(path)
  if E.get_metadata_tag(mat,'CountLayer')=='ordinal_uv1_v1':return mat
 else:mat=A.create_asset('M_PolymerCounter',dest,u.Material,u.MaterialFactoryNew())
 L.delete_all_material_expressions(mat)
 mat.set_editor_property('shading_model',u.MaterialShadingModel.MSM_CLEAR_COAT)
 mat.set_editor_property('use_material_attributes',True)
 attrs=L.create_material_expression(mat,u.MaterialExpressionMakeMaterialAttributes,-270,0)
 if not L.connect_material_property(attrs,'',u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):raise RuntimeError('Missing material output')
 for j,(kind,pins) in enumerate((('BaseColor',{'RGB':'BaseColor'}),('ORM',{'R':'AmbientOcclusion','G':'Roughness','B':'Metallic'}),('NormalDX',{'RGB':'Normal'}),('Finish',{'R':'ClearCoat','G':'ClearCoatRoughness','B':'Anisotropy'}))):
  node=L.create_material_expression(mat,u.MaterialExpressionTextureSample,-1080,300*j-480)
  node.texture=u.load_asset('/Game/Weapons/QBZ191/Obsidian20261216/Textures/T_OBS_C_'+kind)
  node.sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL if kind=='NormalDX' else u.MaterialSamplerType.SAMPLERTYPE_COLOR if kind=='BaseColor' else u.MaterialSamplerType.SAMPLERTYPE_MASKS
  for channel,prop in pins.items():
   pin=next((str(n) for n in L.get_material_expression_input_names(attrs) if str(n).replace(' ','').lower()==prop.lower()),prop)
   if not L.connect_material_expressions(node,channel,attrs,pin):raise RuntimeError(prop)
 mat.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
 mat.set_editor_property('opacity_mask_clip_value',.333)
 def node(kind,x,y,**kw):
  obj=L.create_material_expression(mat,kind,x,y)
  for key,value in kw.items():obj.set_editor_property(key,value)
  return obj
 def wire(a,b,pin):
  if not L.connect_material_expressions(a,'',b,pin):raise RuntimeError('Cannot wire '+pin)
 inp=node(u.MaterialExpressionScalarParameter,-1410,1030,parameter_name='VisibleRounds64',default_value=0.,use_custom_primitive_data=True,primitive_data_index=15)
 uv=node(u.MaterialExpressionTextureCoordinate,-1410,1230,coordinate_index=1)
 pick=node(u.MaterialExpressionComponentMask,-1200,1230,r=True,g=False,b=False,a=False)
 wire(uv,pick,'')
 subtr=node(u.MaterialExpressionSubtract,-960,1030)
 wire(inp,subtr,'A');wire(pick,subtr,'B')
 scale=node(u.MaterialExpressionMultiply,-750,1030,const_b=64.)
 wire(subtr,scale,'A');wire(scale,attrs,'OpacityMask')
 L.recompile_material(mat);E.set_metadata_tag(mat,'CountLayer','ordinal_uv1_v1');save(mat)
 return mat
def import_icon():
 files=[]
 for slot in ('magazine_qbz191_obsidian_magazine','magazine_polymer_extended_magazine'):
  for dr in ('AttachmentIcons20260913','AttachmentIcons20260913/FramedFirearms'):
   path=root/'Content/ColdSteelData'/dr/(slot+'.png')
   src=w/dr/(slot+'.png')
   path.parent.mkdir(exist_ok=True,parents=True)
   if path.exists() and path.read_bytes()!=src.read_bytes():raise RuntimeError('Conflicting icon '+slot)
   shutil.copyfile(src,path)
   target='/Game/ColdSteelData/'+dr
   if not E.does_asset_exist(target+'/'+slot):
    i=u.AssetImportTask();i.automated=True;i.filename=str(path);i.destination_name=slot;i.destination_path=target;i.save=False
    A.import_asset_tasks([i])
    tx=u.load_asset(target+'/'+slot)
    tx.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
    tx.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_EDITOR_ICON)
    tx.set_editor_property('never_stream',True);tx.set_editor_property('srgb',True)
    save(tx)
   files.append(target+'/'+slot)
 return files
def make_mesh(key):
 file=prod/'Exports'/(key+'.fbx')
 path=dest+'/'+key;sig=hashlib.sha256(file.read_bytes()).hexdigest()
 if E.does_asset_exist(path):
  old=u.load_asset(path)
  if E.get_metadata_tag(old,'PolymerFile')==sig:return old
 opt=u.FbxImportUI()
 opt.automated_import_should_detect_type=False;opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
 opt.import_as_skeletal=False;opt.import_mesh=True;opt.import_materials=False;opt.import_animations=False;opt.import_textures=False
 im=opt.static_mesh_import_data;im.combine_meshes=True;im.auto_generate_collision=False;im.set_editor_property('generate_lightmap_u_vs',False)
 im.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
 i=u.AssetImportTask();i.automated=True;i.replace_existing=True;i.replace_existing_settings=True;i.filename=str(file);i.destination_name=key;i.destination_path=dest;i.options=opt;i.save=False
 flag='Interchange.FeatureFlags.Import.FBX';prev=u.SystemLibrary.get_console_variable_int_value(flag)
 try:
  u.SystemLibrary.execute_console_command(None,flag+' 0')
  A.import_asset_tasks([i])
 finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(prev))
 asset=u.load_asset(path)
 if not asset:raise RuntimeError('Asset import failed '+key)
 mats={'M_PolymerShell':u.load_asset(original+'/M_Obsidian_C'),'M_PolymerWindow':u.load_asset(original+'/M_Obsidian_Glass'),'M_PolymerCounter':u.load_asset(dest+'/M_PolymerCounter')}
 slots=list(asset.static_materials)
 for j,sl in enumerate(slots):
  sl.material_interface=mats[str(sl.material_slot_name)]
  if not sl.material_interface:raise RuntimeError('Missing material')
  slots[j]=sl
 asset.set_editor_property('static_materials',slots)
 ns=asset.get_editor_property('nanite_settings');ns.set_editor_property('enabled',False)
 asset.set_editor_property('nanite_settings',ns)
 settings=u.StaticMeshReductionOptions()
 settings.auto_compute_lod_screen_size=False
 settings.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=a,screen_size=b) for a,b in ((1.,1.),(.53,.216),(.214,.086),(.092,.033))]
 sub.set_lods(asset,settings)
 for j in range(sub.get_lod_count(asset)):
  bs=sub.get_lod_build_settings(asset,j)
  for k,v in [('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True),('generate_lightmap_u_vs',False),('recompute_normals',False),('recompute_tangents',True),('use_mikk_t_space',True)]:bs.set_editor_property(k,v)
  sub.set_lod_build_settings(asset,j,bs)
 sub.remove_collisions(asset)
 E.set_metadata_tag(asset,'PolymerFile',sig);save(asset)
 return asset
def run(which):
 if which=='material':
  record={'material':mask().get_path_name(),'icons':import_icon()}
 else:
  sm=make_mesh(which)
  lod_flags=['recompute_tangents','recompute_normals','use_mikk_t_space','use_full_precision_u_vs','use_high_precision_tangent_basis','generate_lightmap_u_vs']
  readback=[{k:bool(sub.get_lod_build_settings(sm,j).get_editor_property(k)) for k in lod_flags} for j in range(sub.get_lod_count(sm))]
  record={'tangent_basis':readback,'asset':sm.get_path_name(),'layers':[m.material_interface.get_path_name() for m in sm.static_materials],'lods':sub.get_lod_count(sm)}
 (w/(which+'.json')).write_text(json.dumps(record,indent=2),encoding='utf8')
 print('POLYMER_SAVED',which,record,flush=True)
if __name__=='__main__':
 if not E.does_asset_exist(dest+'/M_PolymerCounter'):raise RuntimeError('Missing shared mask')
 for f in sorted((prod/'Exports').glob('SM_Polymer_*.fbx')):run(f.stem)
