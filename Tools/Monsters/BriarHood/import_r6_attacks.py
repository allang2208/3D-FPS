"""UE 5.8 -NullRHI importer for BriarHood R6 AttackClip & AttackFlurry on the existing 79-bone R5 skeleton.
Does NOT recreate SK_BriarHood, Skeleton, PhysicsAsset, Materials, or Audio.
"""
from pathlib import Path
import os, json
import unreal as u

src = Path(os.environ['BRIAR_R6_SRC'])
prod = Path(os.environ['BRIAR_R6_BATCH'])
path = '/Game/Monsters/BriarHood'
lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
u.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')

sk = lib.load_asset(path + '/SK_BriarHood')
if not sk:
    raise RuntimeError('Missing existing /Game/Monsters/BriarHood/SK_BriarHood')
skeleton = sk.get_editor_property('skeleton')
if not skeleton:
    raise RuntimeError('Missing skeleton on SK_BriarHood')

report = {'version': 'R6', 'root': path, 'saved': [], 'clips': {}, 'runtime_tested': False}


def import_anim(name):
    fbx_file = src / 'Export' / f'A_BriarHood_{name}.fbx'
    if not fbx_file.exists():
        raise FileNotFoundError(fbx_file)
    o = u.FbxImportUI()
    o.automated_import_should_detect_type = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    o.import_mesh = False
    o.import_as_skeletal = False
    o.import_animations = True
    o.import_textures = False
    o.import_materials = False
    o.skeleton = skeleton
    cfg = o.anim_sequence_import_data
    for k, v in dict(
        convert_scene=True, convert_scene_unit=True, import_uniform_scale=1.0,
        animation_length=u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME,
        use_default_sample_rate=False, custom_sample_rate=60,
        remove_redundant_keys=False, import_bone_tracks=True,
    ).items():
        cfg.set_editor_property(k, v)

    dest = path + '/Animations'
    asset_name = f'A_BriarHood_{name}'
    task = u.AssetImportTask()
    task.filename = str(fbx_file)
    task.destination_path = dest
    task.destination_name = asset_name
    task.automated = True
    task.save = False
    task.replace_existing = True
    task.replace_existing_settings = True
    task.options = o
    tools.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError('Empty import for ' + asset_name)
    clip = u.load_asset(f'{dest}/{asset_name}')
    if not clip:
        raise RuntimeError('Failed to load imported ' + asset_name)
    clip.set_editor_property('enable_root_motion', False)
    clip.set_editor_property('force_root_lock', True)
    try:
        clip.set_preview_mesh(sk)
    except AttributeError:
        pass
    if not lib.save_loaded_asset(clip, False):
        raise RuntimeError('Save failed for ' + asset_name)
    report['saved'].append(clip.get_path_name())
    report['clips'][name] = clip.get_play_length()
    print('BRIAR R6 SAVED', clip.get_path_name(), f'len={clip.get_play_length():.4f}s', flush=True)


for clip_name in ('AttackClip', 'AttackFlurry'):
    import_anim(clip_name)

prod.mkdir(parents=True, exist_ok=True)
(prod / 'import_r6.json').write_text(json.dumps(report, indent=2), encoding='utf8')
print('BRIAR R6 IMPORT FINISHED', flush=True)
