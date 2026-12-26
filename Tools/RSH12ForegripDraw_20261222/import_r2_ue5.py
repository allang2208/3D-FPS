"""Headless UE 5.8 importer for RSH12ForegripDraw R2 (Reversed Basilisk Holster -> A_RSH12_foregrip_draw).

Updates ONLY /Game/Weapons/RSH12/ForegripDraw20261222/Animations/A_RSH12_foregrip_draw:
  - 180 Hz, 91 samples (0.5000 s), SK_DW715_Manny_Skeleton, BC_M4Viewmodel, enable_root_motion=False
  - Re-adds all 3 DW715_Index_{Seat,Press,Cocked} float curves
  - Leaves existing Lift/Catch 48 kHz FORCE_INLINE SoundWaves untouched!
"""
from pathlib import Path
import hashlib
import json
import sys
import unreal as u

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import paths as P

work_r2 = P.project / 'Work' / here.name / 'R2'
assets_r2 = P.production / 'SourceAssets' / 'Weapons' / here.name / 'R2'
fbx_path = assets_r2 / 'FBX' / 'Animations' / f'{P.clip_name}.fbx'
curves_path = work_r2 / 'curves.json'

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()


def load(path):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError('Missing asset: ' + str(path))
    return obj


def install_r2():
    if not fbx_path.is_file():
        raise RuntimeError('Missing FBX: ' + str(fbx_path))
    sk = load('/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny')
    compression = load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
    meta = json.loads(curves_path.read_text(encoding='utf8'))
    fps = float(meta['fps'])
    info = meta['clips'][P.clip_name]
    folder = info['target_folder']
    values = info['weights']

    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opt.import_as_skeletal = True
    opt.import_mesh = False
    opt.import_animations = True
    opt.import_materials = False
    opt.import_textures = False
    opt.create_physics_asset = False
    opt.skeleton = sk.skeleton
    imp = opt.anim_sequence_import_data
    imp.set_editor_property('use_default_sample_rate', False)
    imp.set_editor_property('custom_sample_rate', int(fps))
    imp.set_editor_property('animation_length', u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = folder
    task.destination_name = P.clip_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opt
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])

    clip = load(folder + '/' + P.clip_name)
    clip.set_editor_property('bone_compression_settings', compression)
    clip.set_editor_property('enable_root_motion', False)
    clip.set_preview_skeletal_mesh(sk)

    # Refresh the 3 DW715_Index_* float curves cleanly
    times = [i / fps for i in range(len(values))]
    for k, name in enumerate(meta['names']):
        try:
            u.AnimationLibrary.remove_curve(clip, name)
        except Exception:
            pass
        u.AnimationLibrary.add_curve(clip, name)
        u.AnimationLibrary.add_float_curve_keys(clip, name, times, [float(row[k]) for row in values])

    if not u.EditorLoadingAndSavingUtils.save_packages([clip.get_outermost()], False):
        raise RuntimeError('Failed to save: ' + clip.get_path_name())

    dur = round(float(clip.get_play_length()), 6)
    n_keys = int(u.AnimationLibrary.get_num_frames(clip))
    receipt = dict(
        version='RSH12ForegripDraw R2',
        clip=clip.get_path_name(),
        duration_s=dur,
        sampled_keys=n_keys,
        fps=int(fps),
        fbx_sha256=hashlib.sha256(fbx_path.read_bytes()).hexdigest(),
        curves=meta['names'],
    )
    (work_r2 / 'ue_import_receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf8')
    (assets_r2 / 'ue_import_receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf8')
    u.log('RSH12_FG_R2_IMPORT_DONE ' + json.dumps(receipt))


flag = 'Interchange.FeatureFlags.Import.FBX'
old = u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None, flag + ' 0')
    install_r2()
finally:
    u.SystemLibrary.execute_console_command(None, flag + ' ' + str(old))
