"""Headless UE 5.8 import for DW715_BasiliskFull_20261221 GameR2 in isolated stage:
  - /Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_speed_cod
  - /Game/Weapons/DanWesson715/BasiliskFullR1/Animations/A_DW715_inspect (fixed +77.6 deg LEFT swing)
  - /Game/Weapons/DanWesson715/BasiliskR2/Animations/A_DW715_draw_first (fixed +77.6 deg LEFT swing)
  - /Game/Weapons/DanWesson715/BasiliskFullR1/Audio/S_DW715_SpeedCOD_* (7 per-cue 48 kHz stereo WAVs)
"""
from pathlib import Path
import hashlib
import json
import os
import unreal as u

here = Path(__file__).resolve().parent
proj = here.parents[2]
job = proj / 'Work' / here.parent.name / here.name
art = Path(os.getenv('FPS_ART_PRODUCTION', 'F:/FPSGAMEData/ArtProduction')) / 'SourceAssets/Weapons' / here.parent.name / here.name
src_fbx = art / 'FBX' / 'Animations'
src_wav = art / 'Audio'
audio_target = '/Game/Weapons/DanWesson715/BasiliskFullR1/Audio'

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
receipt = job / 'ue_import.json'
state = json.loads(receipt.read_text(encoding='utf8')) if receipt.exists() else dict(saved={}, clips={}, sounds={})


def record():
    receipt.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf8')


def load(path):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError('Missing ' + str(path))
    return a


def save(obj, marker='1'):
    if not u.EditorLoadingAndSavingUtils.save_packages([obj.get_outermost()], False):
        raise RuntimeError(obj.get_path_name())
    state['saved'][obj.get_path_name().split('.')[0]] = marker
    record()


def existing(path, version='1'):
    return state['saved'].get(path) == version and E.does_asset_exist(path)


def import_file(path, folder, name, options=None):
    task = u.AssetImportTask()
    task.filename = str(path)
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options:
        task.options = options
        task.factory = u.FbxFactory()
    A.import_asset_tasks([task])
    return load(folder + '/' + name)


def fbx_options():
    o = u.FbxImportUI()
    o.automated_import_should_detect_type = False
    o.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    o.import_as_skeletal = True
    o.import_mesh = False
    o.import_animations = True
    o.import_materials = False
    o.import_textures = False
    o.create_physics_asset = False
    return o


def install():
    sk = load('/Game/Weapons/DanWesson715/Chrome20260914/SK_DW715_Manny')
    compression = load('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
    meta = json.loads((job / 'curves.json').read_text(encoding='utf8'))
    fps = float(meta['fps'])

    for key, info in meta['clips'].items():
        f = src_fbx / (key + '.fbx')
        if not f.is_file():
            raise RuntimeError('Missing FBX: ' + str(f))
        folder = info['target_folder']
        values = info['weights']
        sig = hashlib.sha256(f.read_bytes()).hexdigest()
        if existing(folder + '/' + key, sig):
            continue
        opt = fbx_options()
        opt.skeleton = sk.skeleton
        imp = opt.anim_sequence_import_data
        imp.set_editor_property('use_default_sample_rate', False)
        imp.set_editor_property('custom_sample_rate', int(fps))
        imp.set_editor_property('animation_length', u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        clip = import_file(f, folder, key, opt)
        clip.set_editor_property('bone_compression_settings', compression)
        clip.set_editor_property('enable_root_motion', False)
        clip.set_preview_skeletal_mesh(sk)
        times = [i / fps for i in range(len(values))]
        for k, name in enumerate(meta['names']):
            u.AnimationLibrary.add_curve(clip, name)
            u.AnimationLibrary.add_float_curve_keys(clip, name, times, [row[k] for row in values])
        state['clips'][key] = [clip.get_path_name(), round(float(clip.get_play_length()), 4)]
        save(clip, sig)
        print('GAME_R2_SAVED_CLIP', key, folder, round(float(clip.get_play_length()), 4), flush=True)

    for f in sorted(src_wav.glob('S_DW715_SpeedCOD_*.wav')):
        sig = hashlib.sha256(f.read_bytes()).hexdigest()
        if existing(audio_target + '/' + f.stem, sig):
            continue
        wav = import_file(f, audio_target, f.stem)
        wav.set_editor_property('looping', False)
        wav.set_editor_property('compression_quality', 95)
        dur = round(float(wav.get_editor_property('duration')), 4)
        state['sounds'][f.stem] = [wav.get_path_name(), dur]
        save(wav, sig)
        print('GAME_R2_SAVED_WAV', wav.get_name(), dur, flush=True)

    state['complete'] = True
    record()
    print('GAME_R2_INSTALL_DONE', len(state['clips']), len(state['sounds']), flush=True)


flag = 'Interchange.FeatureFlags.Import.FBX'
old = u.SystemLibrary.get_console_variable_int_value(flag)
try:
    u.SystemLibrary.execute_console_command(None, flag + ' 0')
    install()
finally:
    u.SystemLibrary.execute_console_command(None, flag + ' ' + str(old))
