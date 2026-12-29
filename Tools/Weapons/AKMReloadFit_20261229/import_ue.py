from pathlib import Path
import sys, json
project=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(project/'Tools/Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as u
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=project: raise RuntimeError('FPSGAME host required')
work=project/'Work'/Path(__file__).resolve().parent.name
work.mkdir(exist_ok=True,parents=True)
AU,Q,LU,ED=u.GeometryScript_AssetUtils,u.GeometryScript_MeshQueries,u.GeometryScript_List,u.GeometryScript_MeshEdits
SM=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
original='/Game/Weapons/ExtMagContinuity20260919/SM_ExtMag_AKM40_Continuous'
# Replace only the approved original shell, retaining the same package for all consumers.
import hashlib, shutil
root=(project/'Content').resolve().parent/'ArtProduction'
version=Path('AKM_MW19_20261218/ReloadFit_20261229')
source=root/'SourceAssets/Weapons'/version
receipt=root/version
receipt.mkdir(parents=True,exist_ok=True)
folder,name=original.rsplit('/',1)
before=project/'Content'/(original[len('/Game/'):] + '.uasset')
backup=receipt/'Before'/before.name
backup.parent.mkdir(exist_ok=True)
digest=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
oldhash='742a893c87ce2ab57e41e28876d8862fbfeef5c65bdf86c7e88f072b0dc4b18f'
if digest(before)!=oldhash: raise RuntimeError('AKM40 package changed, keep current work')
if not backup.exists(): shutil.copy2(before,backup)
if digest(backup)!=oldhash: raise RuntimeError('Backup mismatch')
fbx=source/(name+'.fbx')
if not fbx.is_file(): raise RuntimeError(str(fbx))
old=u.load_asset(original)
materials={str(s.material_slot_name):s.material_interface for s in old.static_materials}
old_count=SM.get_lod_count(old)
settings=SM.get_lod_build_settings(old,0)
nanite=old.get_editor_property('nanite_settings')
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
task=u.AssetImportTask()
task.filename=str(fbx)
task.destination_name=name
task.destination_path=folder
task.automated=True
task.replace_existing=True
task.replace_existing_settings=True
task.save=False
opts=u.FbxImportUI()
opts.automated_import_should_detect_type=False
opts.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
opts.import_materials=False
opts.import_textures=False
opts.import_animations=False
data=opts.static_mesh_import_data
data.combine_meshes=True
data.convert_scene_unit=False
data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
data.generate_lightmap_u_vs=False
data.auto_generate_collision=False
task.options=opts
task.factory=u.FbxFactory()
u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
if not task.imported_object_paths: raise RuntimeError('No AKM40 FBX import')
sm=u.load_asset(original)
slots=sm.get_editor_property('static_materials')
if set(materials)!={str(s.material_slot_name) for s in slots} or old_count!=SM.get_lod_count(sm):raise RuntimeError('Original slots or LOD count changed')
for j,slot in enumerate(slots):
    slot.material_interface=materials[str(slot.material_slot_name)]
    slots[j]=slot
sm.set_editor_property('static_materials',slots)
sm.set_editor_property('nanite_settings',nanite)
SM.set_lod_build_settings(sm,0,settings)
# Preserve the approved first-person shell and regenerate only the remote levels.
sys.path.insert(0,str(project/'Tools/Weapons/SessionCloseout_20261229'))
from mag_lods import apply_mag_lods
apply_mag_lods(u,SM,sm,True)
u.EditorAssetLibrary.set_metadata_tag(sm,'AKM40Fit','HRX8M-C / ReloadFit_20261229 / arc -26 mm')
if digest(before)!=oldhash: raise RuntimeError('On-disk package changed during preparation')
if not u.EditorAssetLibrary.save_loaded_asset(sm,False):raise RuntimeError('Save failed')
report=dict(weapon='ue_akm',package=sm.get_path_name(),source=str(fbx),fbx_sha256=digest(fbx),backup=str(backup),prior=oldhash,current=digest(before),lods=SM.get_lod_count(sm),materials={k:v.get_path_name() if v else None for k,v in materials.items()})
for d in [work,receipt]: (d/'installed.json').write_text(json.dumps(report,indent=2))
u.log('AKM40_FIT_SAVED '+sm.get_path_name())
