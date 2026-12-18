"""Update just the V5.1 artwork on the existing project skeleton and two 4K textures."""
import json,os,hashlib
from pathlib import Path
import unreal as u
root=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
task='QBZ191Obsidian_20261215'
work=root/'Work'/task/'RearReview'
art=Path('F:/FPSGAMEData/ArtProduction')/task
revision=art/'V5_1'
folder='/Game/Weapons/QBZ191/Obsidian20261216'
name='SK_QBZ191_Obsidian_Manny'
base=root/'Content/Weapons/QBZ191/Obsidian20261216'
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
E=u.EditorAssetLibrary
L=u.AssetToolsHelpers.get_asset_tools()
S=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
def get(key):
 a=u.load_asset(folder+'/'+key)
 if not a:raise RuntimeError('Missing existing asset '+key)
 return a
def counts(a):
 return [int(S.get_num_verts(a,j)) for j in range(int(S.get_lod_count(a)))]
def material_list(a):
 return [(str(m.material_slot_name),m.material_interface.get_path_name()) for m in a.materials]
sk=get(name);source=revision/'Exports'/(name+'.fbx')
items={name:source}
for channel in ('BaseColor','ORM'):
 items['Textures/T_OBS_A_'+channel]=revision/'PBR'/('T_OBS_A_'+channel+'.png')
receipt={'files':{},'mesh':sk.get_path_name(),'before':counts(sk)}
signature=material_list(sk)
skeleton=sk.skeleton.get_path_name()
policy=sk.get_editor_property('lod_settings')
if not policy:raise RuntimeError('Missing artist LOD policy')
dirty={p.get_path_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
for key,path in items.items():
 package=base/(key+'.uasset')
 if folder+'/'+key in dirty:raise RuntimeError('Unsaved package '+key)
 asset=get(key)
 if sha(package)!=sha(revision/'UE_Before'/(key+'.uasset')) and E.get_metadata_tag(asset,'ObsidianFile')!=sha(path):
  raise RuntimeError('Concurrent edit '+key)
def import_asset(key,option=None):
 path=items[key];sig=sha(path)
 prev=get(key)
 if E.get_metadata_tag(prev,'ObsidianFile')==sig:return prev,False
 task=u.AssetImportTask()
 task.filename=str(path);task.destination_path=folder+('/Textures' if '/' in key else '')
 task.destination_name=path.stem;task.automated=True;task.replace_existing=True;task.replace_existing_settings=True;task.save=False
 if option is not None:task.options=option
 L.import_asset_tasks([task])
 a=get(key)
 if not list(task.imported_object_paths):raise RuntimeError('No object imported for '+key)
 return a,True
def save(key,ob,changed):
 if ob.get_path_name().split('.')[0]!=folder+'/'+key:raise RuntimeError('Unexpected package '+key)
 if changed:
  ob.modify();E.set_metadata_tag(ob,'ObsidianFile',sha(items[key]))
  if not E.save_loaded_asset(ob,False):raise RuntimeError('Save failed: '+key)
 receipt['files'][key]={'asset':ob.get_path_name(),'source_sha256':sha(items[key]),'package_sha256':sha(base/(key+'.uasset'))}
opt=u.FbxImportUI();opt.automated_import_should_detect_type=False
opt.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH
opt.import_as_skeletal=True;opt.import_mesh=True;opt.import_animations=False;opt.import_materials=False;opt.import_textures=False;opt.create_physics_asset=False
opt.skeleton=sk.skeleton
im=opt.skeletal_mesh_import_data
im.set_editor_property('update_skeleton_reference_pose',False)
im.set_editor_property('use_t0_as_ref_pose',False)
im.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
flag='Interchange.FeatureFlags.Import.FBX'
before=u.SystemLibrary.get_console_variable_int_value(flag)
try:
 u.SystemLibrary.execute_console_command(None,flag+' 0')
 result,changed=import_asset(name,opt)
finally:u.SystemLibrary.execute_console_command(None,flag+' '+str(before))
if result.skeleton.get_path_name()!=skeleton:raise RuntimeError('Different pose source')
if changed:
 slots=list(result.materials)
 if [str(s.material_slot_name) for s in slots]!=[k for k,x in signature]:raise RuntimeError('Slot order changed')
 for j,s in enumerate(slots):
  s.material_interface=u.load_asset(signature[j][1]);slots[j]=s
 result.set_editor_property('materials',slots)
 result.set_editor_property('physics_asset',None)
 if result.get_editor_property('lod_settings')!=policy:result.set_editor_property('lod_settings',policy)
 def quality(j):
  bs=S.get_lod_build_settings(result,j)
  edit=False
  for attr,v in [('recompute_normals',False),('recompute_tangents',True),('use_full_precision_u_vs',True),('use_high_precision_tangent_basis',True)]:
   if bs.get_editor_property(attr)!=v:
    bs.set_editor_property(attr,v);edit=True
  if edit:S.set_lod_build_settings(result,j,bs)
 quality(0)
 if not S.regenerate_lod(result,4,True,False):raise RuntimeError('LOD generation failed')
 for li in range(int(S.get_lod_count(result))):quality(li)
receipt['after']=counts(result)
receipt['bindings_preserved']=material_list(result)==signature
if changed and receipt['after'][0]>=receipt['before'][0]:raise RuntimeError('UE did not pick up the corrected FBX: '+str(receipt))
if not receipt['bindings_preserved'] or len(receipt['after'])!=4:raise RuntimeError('Lost a material or LOD')
save(name,result,changed)
for key in list(items)[1:]:
 tx,changed=import_asset(key)
 if changed:
  mask=key.endswith('_ORM')
  tx.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_MASKS if mask else u.TextureCompressionSettings.TC_DEFAULT)
  tx.set_editor_property('srgb',not mask);tx.set_editor_property('never_stream',False);tx.set_editor_property('virtual_texture_streaming',False)
  tx.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_WEAPON)
 save(key,tx,changed)
(work/'ue_result.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
(revision/'ue_result.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
u.log('OBS_REAR_SAVED '+str(receipt['before'])+' -> '+str(receipt['after']))
