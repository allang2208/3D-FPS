"""Isolated V2 asset family. Never overwrite a shared spider mesh or the V1 bat."""
from pathlib import Path
import json,os,unreal as u
src=Path(os.environ['CHOIR_SOURCE'])
batch=Path(os.environ['CHOIR_BATCH'])
base='/Game/Monsters/MineZombies/AbyssalChoirMatriarch'
ed=u.EditorAssetLibrary
al=u.AnimationLibrary
tools=u.AssetToolsHelpers.get_asset_tools()
out={}
def save(a):
    if not a or not ed.save_loaded_asset(a,False):raise RuntimeError(str(a))
    out[a.get_name()]=a.get_path_name()
    print('CHOIR_SAVED',a.get_path_name(),flush=True)
    (batch/'import.json').write_text(json.dumps(out,indent=2),encoding='utf8')
def load(path):
    a=u.load_asset(path)
    if not a:raise RuntimeError(path)
    return a
original=load(base+'/Meshes/SK_AbyssalChoirMatriarch')
skel=original.get_editor_property('skeleton')
def take(name,folder,kind,fbx=None):
    dest=base+'/'+folder
    ed.make_directory(dest)
    package=dest+'/'+name
    if ed.does_asset_exist(package):return load(package)
    a=u.FbxImportUI()
    a.automated_import_should_detect_type=False
    a.mesh_type_to_import=kind
    a.import_as_skeletal=kind==u.FBXImportType.FBXIT_SKELETAL_MESH
    a.import_mesh=kind!=u.FBXImportType.FBXIT_ANIMATION
    a.import_materials=False
    a.import_textures=False
    a.import_animations=kind==u.FBXImportType.FBXIT_ANIMATION
    a.create_physics_asset=False
    if kind==u.FBXImportType.FBXIT_SKELETAL_MESH:
        a.skeleton=skel
        d=a.skeletal_mesh_import_data
        d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        d.set_editor_property('use_t0_as_ref_pose',False)
    elif kind==u.FBXImportType.FBXIT_ANIMATION:
        a.skeleton=skel
        d=a.anim_sequence_import_data
        d.set_editor_property('animation_length',u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        d.set_editor_property('import_meshes_in_bone_hierarchy',False)
        d.set_editor_property('use_default_sample_rate',False)
        d.set_editor_property('custom_sample_rate',60)
    else:
        d=a.static_mesh_import_data
        d.combine_meshes=True
        d.auto_generate_collision=False
        d.vertex_color_import_option=u.VertexColorImportOption.REPLACE
        d.generate_lightmap_u_vs=False
        d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    d.convert_scene=True
    d.convert_scene_unit=False
    d.import_uniform_scale=1.
    task=u.AssetImportTask()
    task.filename=str(src/'FBX'/((fbx or name)+'.fbx'))
    task.destination_name=name;task.destination_path=dest
    task.automated=True;task.replace_existing=False;task.save=False
    task.options=a
    tools.import_asset_tasks([task])
    return load(package)

shard=take('SM_Choir_Shard','Volley',u.FBXImportType.FBXIT_STATIC_MESH)
crystal=load('/Game/Monsters/MineZombies/BlueCrystalOreSpider/Materials/MI_BlueCrystalSpider_CrystalShard')
for i in range(len(shard.get_editor_property('static_materials'))):shard.set_material(i,crystal)
save(shard)
for name,item in json.loads((batch/'actions.json').read_text()).items():
    if name=='WingVolley':
        continue  # The shipping volley is imported by import_storm_v3.py.
    seq=take(item['asset'],'Animations',u.FBXImportType.FBXIT_ANIMATION)
    if seq.get_editor_property('skeleton')!=skel:raise RuntimeError(name+' skeleton')
    seq.set_editor_property('enable_root_motion',False)
    seq.set_editor_property('force_root_lock',True)
    al.remove_all_animation_sync_markers(seq)
    try:al.add_animation_notify_track(seq,'CombatTiming')
    except Exception:pass
    ed.set_metadata_tag(seq,'AuthoringScript','Tools/Monsters/AbyssalChoirMatriarch/wing_and_fall.py')
    save(seq)
body=take('SK_Choir_V2','Meshes',u.FBXImportType.FBXIT_SKELETAL_MESH,'SK_Choir_V2_LOD0')
if body.get_editor_property('skeleton')!=skel:raise RuntimeError('V2 skeleton')
lod=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
for n in [1,2]:
    if lod.get_lod_count(body)<=n:
        if lod.import_lod(body,n,str(src/'FBX'/('SK_Choir_V2_LOD%d.fbx'%n)))<0:raise RuntimeError('LOD '+str(n))
slots=list(body.get_editor_property('materials'))
for slot in slots:slot.set_editor_property('material_interface',original.get_editor_property('materials')[0].get_editor_property('material_interface'))
body.set_editor_property('materials',slots)
body.set_editor_property('physics_asset',original.get_editor_property('physics_asset'))
save(body)
directory=base+'/CorpseV2'
ed.make_directory(directory)
corpse_path=directory+'/SK_Choir_Grounded'
corpse=load(corpse_path) if ed.does_asset_exist(corpse_path) else ed.duplicate_asset(body.get_path_name(),corpse_path)
folder=src/'Corpse'
folder.mkdir(exist_ok=True)
if not ed.does_asset_exist(directory+'/DA_Choir_Grounded'):
    if not u.M14SoftBodyData.export_surface(corpse,str(folder/'surface.bin'),[]):raise RuntimeError('surface export')
    save(corpse)
print('CHOIR_EXPORTED_SURFACE',flush=True)
