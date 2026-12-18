"""Offline UE import for the V5 cosmetic set. Never resave source meshes, skeleton or map."""
from pathlib import Path
import unreal as u,json,hashlib,re,os
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
work=root/'Work/QBZ191ObsidianUE_20261216'
base=Path(os.environ.get('OBS_ART','F:/FPSGAMEData/ArtProduction/QBZ191Obsidian_20261215'))
fbx=base/'UE_20261216/Exports'
# The current appearance revision overrides the main mesh and atlas only.
# Original V5 files remain available independently for rollback.
revision=base/'V5_1'
use_revision=(revision/'ue_result.json').is_file()
textures=(revision if use_revision else base/'V5')/'PBR'
dest='/Game/Weapons/QBZ191/Obsidian20261216'
E=u.EditorAssetLibrary; A=u.AssetToolsHelpers.get_asset_tools(); L=u.MaterialEditingLibrary
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ST=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
report={'packages':[],'meshes':{},'materials':{}}
def persist(obj):
 if not obj.get_path_name().startswith(dest+'/'):raise RuntimeError('Outside assigned destination')
 obj.modify()
 if not E.save_loaded_asset(obj,False):raise RuntimeError('Save failed '+obj.get_name())
 report['packages'].append(obj.get_path_name())
def read(path):
 return u.load_asset(path) if E.does_asset_exist(path) else None
def ingest(source,directory,opts=None):
 name=source.stem;path=directory+'/'+name;stamp=hashlib.sha256(source.read_bytes()).hexdigest()
 asset=read(path)
 if asset and E.get_metadata_tag(asset,'ObsidianFile')==stamp:return asset,False
 task=u.AssetImportTask();task.automated=True;task.filename=str(source);task.destination_path=directory;task.destination_name=name
 task.replace_existing=True;task.replace_existing_settings=True;task.save=False
 if opts:task.options=opts
 A.import_asset_tasks([task]);asset=u.load_asset(path)
 if not asset:raise RuntimeError('Import failed '+str(source))
 E.set_metadata_tag(asset,'ObsidianFile',stamp)
 return asset,True
def tex(a,k):
 x,changed=ingest(textures/('T_OBS_'+a+'_'+k+'.png'),dest+'/Textures')
 if changed:
  normal=k=='NormalDX'; masks=k in ('ORM','Finish','Opacity')
  x.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP if normal else u.TextureCompressionSettings.TC_MASKS if masks else u.TextureCompressionSettings.TC_DEFAULT)
  x.set_editor_property('srgb',k=='BaseColor')
  x.set_editor_property('never_stream',False);x.set_editor_property('virtual_texture_streaming',False)
  x.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP if normal else u.TextureGroup.TEXTUREGROUP_WEAPON)
  persist(x)
 else:report['packages'].append(x.get_path_name())
 return x
def prop(key):
 target='MP'+key.replace('_','').upper()
 return getattr(u.MaterialProperty,next(n for n in dir(u.MaterialProperty) if n.replace('_','').upper()==target))
def material(letter,glass=False):
 name='M_Obsidian_'+('Glass' if glass else letter);di=dest+'/Materials'
 m=read(di+'/'+name) or A.create_asset(name,di,u.Material,u.MaterialFactoryNew())
 L.delete_all_material_expressions(m)
 if glass:
  m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
  m.set_editor_property('translucency_lighting_mode',u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
  m.set_editor_property('two_sided',False)
 else:m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_CLEAR_COAT)
 if letter in ('A','B'):L.set_material_usage(m,u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
 def node(kind,x,y):return L.create_material_expression(m,kind,x,y)
 attr=None
 if not glass:
  m.set_editor_property('use_material_attributes',True)
  attr=node(u.MaterialExpressionMakeMaterialAttributes,-221,0)
  if not L.connect_material_property(attr,'',u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):raise RuntimeError('Attributes connection failed')
 def mp(n,channel,key):
  if attr:
   field={'CUSTOM_DATA_0':'ClearCoat','CUSTOM_DATA_1':'ClearCoatRoughness'}.get(key,key)
   pin=next((str(pin) for pin in L.get_material_expression_input_names(attr) if str(pin).replace(' ','').replace('_','').lower()==field.replace('_','').lower()),field)
   if not L.connect_material_expressions(n,channel,attr,pin):raise RuntimeError('Cannot wire '+pin+' '+str(L.get_material_expression_input_names(attr)))
   return
  if not L.connect_material_property(n,channel,prop(key)):raise RuntimeError('Cannot bind '+key+' on '+name)
 def pair(a,port,b,key):
  if not L.connect_material_expressions(a,port,b,key):raise RuntimeError('Link failed '+str(key))
 def sample(k,y):
  x=node(u.MaterialExpressionTextureSample,-940,y)
  x.texture=maps[(letter,k)]
  x.sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL if k=='NormalDX' else u.MaterialSamplerType.SAMPLERTYPE_COLOR if k=='BaseColor' else u.MaterialSamplerType.SAMPLERTYPE_MASKS
  return x
 bc=sample('BaseColor',-620);orm=sample('ORM',-320);normal=sample('NormalDX',0);fin=sample('Finish',310)
 mp(bc,'RGB','BASE_COLOR');mp(normal,'RGB','NORMAL');mp(orm,'B','METALLIC')
 if glass:
  opa=sample('Opacity',625);mp(opa,'R','OPACITY')
  mix=node(u.MaterialExpressionLinearInterpolate,-420,226)
  pair(orm,'G',mix,'A');pair(fin,'G',mix,'B');pair(fin,'R',mix,'Alpha');mp(mix,'','ROUGHNESS')
  spec=node(u.MaterialExpressionMultiply,-416,420);spec.set_editor_property('const_b',.72)
  pair(fin,'R',spec,'A');mp(spec,'','SPECULAR')
 else:
  mp(orm,'G','ROUGHNESS');mp(orm,'R','AMBIENT_OCCLUSION')
  mp(fin,'R','CUSTOM_DATA_0');mp(fin,'G','CUSTOM_DATA_1')
  mp(fin,'B','ANISOTROPY')
  spec=node(u.MaterialExpressionConstant,-492,-106)
  spec.set_editor_property('r',{'A':.46,'B':.433,'C':.267,'D':.183}[letter])
  mp(spec,'','SPECULAR')
 L.recompile_material(m);persist(m);report['materials'][name]=m.get_path_name()
 return m
def ensure_lod_settings() -> u.SkeletalMeshLODSettings:
    policy_path = f"{dest}/DA_QBZ191_Obsidian_LODSettings"
    if E.does_asset_exist(policy_path):
        policy = u.load_asset(policy_path)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset("DA_QBZ191_Obsidian_LODSettings", dest, u.SkeletalMeshLODSettings, factory)
    levels = []
    # Safe far-distance LODs: LOD0 100% stays active for 1P/Gunsmith/close-mid 3P, far 3P drops cleanly 50%/22%/10%
    for screen, tri_pct, max_dev in (
        (1.00, 1.00, 0.00),
        (0.18, 0.50, 0.00),
        (0.08, 0.22, 0.25),
        (0.03, 0.10, 0.50),
    ):
        grp = u.SkeletalMeshLODGroupSettings()
        rs = grp.get_editor_property("reduction_settings")
        for field, val in (
            ("base_lod", 0),
            ("num_of_triangles_percentage", float(tri_pct)),
            ("num_of_vert_percentage", 1.0),
            ("max_deviation_percentage", float(max_dev)),
            ("max_bones_per_vertex", 8),
            ("enforce_bone_boundaries", True),
            ("merge_coincident_vert_bones", False),
            ("welding_threshold", 0.0),
            ("recalc_normals", False),
            ("lock_edges", True),
        ):
            try:
                rs.set_editor_property(field, val)
            except Exception as ex:
                u.log_warning(f"LODSettings {field}: {ex}")
        grp.set_editor_property("screen_size", u.PerPlatformFloat(default=float(screen)))
        grp.set_editor_property("reduction_settings", rs)
        levels.append(grp)
    policy.set_editor_property("lod_groups", levels)
    persist(policy)
    return policy



factory=u.load_asset('/Game/Weapons/QBZ191/RearGrip20260913/SK_QBZ191_Manny')
if not factory:raise RuntimeError('Source character mesh unavailable')
bindings={str(slot.material_slot_name):slot.material_interface for slot in factory.materials}
(work/'base_slots.json').write_text(json.dumps({k:v.get_path_name() if v else '' for k,v in bindings.items()},indent=2))
maps={}
for a in 'ABCD':
 for k in ('BaseColor','NormalDX','ORM','Finish'):maps[(a,k)]=tex(a,k)
maps[('C','Opacity')]=tex('C','Opacity')
for a in 'ABCD':
 bindings['M_Obsidian_'+a]=material(a)
bindings['M_Obsidian_Glass']=material('C',True)
def load_mesh(path):
 sk=path.name.startswith('SK_')
 opt=u.FbxImportUI();opt.automated_import_should_detect_type=False
 opt.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if sk else u.FBXImportType.FBXIT_STATIC_MESH
 opt.import_as_skeletal=sk;opt.import_mesh=True;opt.import_animations=False;opt.import_materials=False;opt.import_textures=False;opt.create_physics_asset=False
 if sk:
  opt.skeleton=factory.skeleton
  im=opt.skeletal_mesh_import_data
  im.set_editor_property('update_skeleton_reference_pose',False);im.set_editor_property('use_t0_as_ref_pose',False)
 else:
  im=opt.static_mesh_import_data;im.combine_meshes=True;im.auto_generate_collision=False
  im.set_editor_property('generate_lightmap_u_vs',False)
 im.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
 mesh,changed=ingest(path,dest,opt)
 if sk and mesh.skeleton!=factory.skeleton:raise RuntimeError('Cannot share original animation rig')
 slots=list(mesh.materials if sk else mesh.static_materials)
 names=[]
 for i,slot in enumerate(slots):
  key=re.sub(r'[._]\d{3}$','',str(slot.material_slot_name))
  mat=bindings.get(key)
  if not mat:raise RuntimeError('Unmapped slot '+key+' from '+path.name+' available '+str(list(bindings)))
  slot.material_interface=mat;slot.material_slot_name=key
  slots[i]=slot;names.append(key)
 mesh.set_editor_property('materials' if sk else 'static_materials',slots)
 sys=S if sk else ST
 if sk:mesh.set_editor_property('physics_asset',None)
 if changed:
  if sk:
   b=S.get_lod_build_settings(mesh,0)
   for attr,v in [('recompute_normals',False),('recompute_tangents',True),('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True)]:b.set_editor_property(attr,v)
   S.set_lod_build_settings(mesh,0,b)
   mesh.set_editor_property('lod_settings',ensure_lod_settings())
   if not S.regenerate_lod(mesh,4,True,False):raise RuntimeError('Cannot generate skeletal LODs')
  else:
   red=u.StaticMeshReductionOptions();red.auto_compute_lod_screen_size=False
   red.reduction_settings=[u.StaticMeshReductionSettings(percent_triangles=f,screen_size=sc) for f,sc in [(1.,1.),(.52,.23),(.235,.092),(.10,.035)]]
   ST.set_lods(mesh,red)
   ns=mesh.get_editor_property('nanite_settings');ns.set_editor_property('enabled',False);mesh.set_editor_property('nanite_settings',ns)
   ST.remove_collisions(mesh)
  for index in range(int(sys.get_lod_count(mesh))):
   b=sys.get_lod_build_settings(mesh,index)
   for attr,v in [('recompute_normals',False),('recompute_tangents',True),('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True)]:b.set_editor_property(attr,v)
   sys.set_lod_build_settings(mesh,index,b)
 persist(mesh)
 report['meshes'][path.stem]=dict(package=mesh.get_path_name(),slots=names,lods=int(sys.get_lod_count(mesh)))
 (work/'mesh_progress.json').write_text(json.dumps(report,indent=2))
 u.log('OBSIDIAN_SAVED '+str(path.stem)+' '+str(names))
flag='Interchange.FeatureFlags.Import.FBX'
prev=u.SystemLibrary.get_console_variable_int_value(flag)
try:
 u.SystemLibrary.execute_console_command(None,flag+' 0')
 for path in sorted(fbx.glob('*.fbx')):
  if path.stem=='SM_QBZ191_OBS_StockBare':continue
  source=revision/'Exports'/path.name if use_revision and path.name=='SK_QBZ191_Obsidian_Manny.fbx' else path
  load_mesh(source)
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(prev))
(work/'saved.json').write_text(json.dumps(report,indent=2))
u.log('OBSIDIAN_ASSETS_SAVED')
