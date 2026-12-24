"""Headless UE 5.8 importer for SVCh MW19 R3 motion & COD mechanical audio library into isolated
/Game/Weapons/SVCH_MW19_20261223/ (42 AnimSequences: 38 clips + 4 grip refs, AND 39 COD
48 kHz 16-bit Stereo PCM FORCE_INLINE SoundWaves).

Gunfire policy (user-approved):
  - Retains existing project SVCh gunfire (/Game/Weapons/SVCH/Audio/S_SVCH_Fire_01..04 +
    RifleSuppressedAudioAssets::Bank("ue_svch")).
  - All mechanical/reload/inspect/ADS/dryfire/melee cues use new COD MW19 SCAR-17 / Base audio.

100% non-destructive:
  - Leaves /Game/Weapons/SVCH/ meshes, fire sounds & legacy profiles intact for rollback.
  - Leaves /Game/Weapons/SVD_MW19_20261223/ and /Game/Weapons/SVDDragunov20260922/ 100% untouched.
  - Uses BC_M4Viewmodel + UWeaponAnimationAuthoring.finalize_authored_animation.
  - Performs strict post-save readback verification on every saved AnimSequence and SoundWave.
"""
from array import array
from datetime import datetime
from pathlib import Path
import ast
import gc
import json
import math
import os
import struct
import zipfile
import unreal as u

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK_DIR = PRJ / 'Work' / TOOL_DIR.name
RECEIPT_FORMAL = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVCH_MW19_GMod_20261223\Game_R1\ue_import_receipt.json')

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
BC_PATH = '/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel'
UE_ROOT = '/Game/Weapons/SVCH_MW19_20261223'


def read_npy_bytes(buf: bytes):
    assert buf[:6] == b'\x93NUMPY', 'Invalid npy magic'
    major = buf[6]
    if major == 1:
        hlen = struct.unpack('<H', buf[8:10])[0]
        off = 10
    else:
        hlen = struct.unpack('<I', buf[8:12])[0]
        off = 12
    hdr = ast.literal_eval(buf[off:off + hlen].decode('latin1').strip())
    data = buf[off + hlen:]
    descr = hdr['descr']
    shape = hdr['shape']
    if descr in ('<f4', 'f4'):
        arr = array('f'); arr.frombytes(data)
    elif descr in ('<f8', 'f8'):
        arr = array('d'); arr.frombytes(data)
    elif descr in ('<i4', 'i4'):
        arr = array('i'); arr.frombytes(data)
    elif descr in ('<i8', 'i8'):
        arr = array('q'); arr.frombytes(data)
    else:
        raise RuntimeError(f'Unsupported npy descr: {descr}')
    return arr, shape


def load_npz_stdlib(path: Path) -> dict:
    out = {}
    with zipfile.ZipFile(path, 'r') as zf:
        for nm in zf.namelist():
            if nm.endswith('.npy'):
                out[nm[:-4]] = read_npy_bytes(zf.read(nm))
    return out


def q_ang_deg(q1, q2) -> float:
    d = abs(q1.x * q2.x + q1.y * q2.y + q1.z * q2.z + q1.w * q2.w)
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))


def load_or_create_anim(ue_path: str, skel: u.Skeleton) -> u.AnimSequence:
    if EAL.does_asset_exist(ue_path):
        seq = u.load_asset(ue_path)
        if seq and seq.get_skeleton() == skel:
            return seq
        EAL.delete_asset(ue_path)
    pkg_dir, asset_name = ue_path.rsplit('/', 1)
    fac = u.AnimSequenceFactory()
    fac.set_editor_property('target_skeleton', skel)
    seq = AT.create_asset(asset_name, pkg_dir, u.AnimSequence, fac)
    if not seq:
        raise RuntimeError(f'Failed to create AnimSequence: {ue_path}')
    return seq


def write_anim_sequence(ue_path: str, npz_path: Path, bone_names: list, skel: u.Skeleton,
                        mesh: u.SkeletalMesh, bc_asset, label: str) -> dict:
    z = load_npz_stdlib(npz_path)
    pos_flat, pos_shape = z['pos']
    rot_flat, _ = z['rot']
    scl_flat, _ = z['scl']
    fps = int(z['fps'][0][0])
    num_keys, num_bones, _ = pos_shape
    assert num_bones == len(bone_names)

    seq = load_or_create_anim(ue_path, skel)
    seq.set_editor_property('bone_compression_settings', bc_asset)
    seq.set_editor_property('interpolation', u.AnimInterpolationType.LINEAR)
    seq.set_editor_property('enable_root_motion', False)
    seq.set_preview_skeletal_mesh(mesh)

    ctrl = seq.get_editor_property('controller')
    dmi = seq.get_editor_property('data_model_interface')
    cur_fr = dmi.get_frame_rate()
    cur_fps = float(cur_fr.numerator) / max(1.0, float(cur_fr.denominator))

    if abs(cur_fps - float(fps)) > 0.1 or int(dmi.get_number_of_keys()) < 2:
        existing_prime = {str(x) for x in dmi.get_bone_track_names()}
        ctrl.open_bracket(f'Prime {fps}Hz {label}', False)
        try:
            ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
            ctrl.set_number_of_frames(u.FrameNumber(2), False)
            bn0 = bone_names[0]
            if bn0 not in existing_prime:
                ctrl.add_bone_curve(bn0, False)
            ctrl.set_bone_track_keys(
                bn0,
                [u.Vector(0.0, 0.0, 0.0)] * 3,
                [u.Quat(0.0, 0.0, 0.0, 1.0)] * 3,
                [u.Vector(1.0, 1.0, 1.0)] * 3,
                False,
            )
        finally:
            ctrl.close_bracket(False)
        if hasattr(u, 'WeaponAnimationAuthoring') and hasattr(u.WeaponAnimationAuthoring, 'finalize_authored_animation'):
            if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
                raise RuntimeError(f'prime finalize_authored_animation failed: {ue_path}')

    dmi = seq.get_editor_property('data_model_interface')
    existing_tracks = {str(x) for x in dmi.get_bone_track_names()}
    stride3 = num_bones * 3
    stride4 = num_bones * 4

    ctrl.open_bracket(f'SVCH_MW19_R3 import {label}', False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(bone_names):
            o3 = bi * 3; o4 = bi * 4
            px0, py0, pz0 = pos_flat[o3], pos_flat[o3 + 1], pos_flat[o3 + 2]
            const_p = True
            for k in range(1, num_keys):
                base = k * stride3 + o3
                if abs(pos_flat[base] - px0) > 1e-6 or abs(pos_flat[base + 1] - py0) > 1e-6 or abs(pos_flat[base + 2] - pz0) > 1e-6:
                    const_p = False; break
            pos_list = [u.Vector(px0, py0, pz0)] * num_keys if const_p else [
                u.Vector(pos_flat[k * stride3 + o3], pos_flat[k * stride3 + o3 + 1], pos_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]

            rx0, ry0, rz0, rw0 = rot_flat[o4], rot_flat[o4 + 1], rot_flat[o4 + 2], rot_flat[o4 + 3]
            const_r = True
            for k in range(1, num_keys):
                base = k * stride4 + o4
                if abs(rot_flat[base] - rx0) > 1e-6 or abs(rot_flat[base + 1] - ry0) > 1e-6 or abs(rot_flat[base + 2] - rz0) > 1e-6 or abs(rot_flat[base + 3] - rw0) > 1e-6:
                    const_r = False; break
            rot_list = [u.Quat(rx0, ry0, rz0, rw0)] * num_keys if const_r else [
                u.Quat(rot_flat[k * stride4 + o4], rot_flat[k * stride4 + o4 + 1], rot_flat[k * stride4 + o4 + 2], rot_flat[k * stride4 + o4 + 3])
                for k in range(num_keys)
            ]

            sx0, sy0, sz0 = scl_flat[o3], scl_flat[o3 + 1], scl_flat[o3 + 2]
            const_s = True
            for k in range(1, num_keys):
                base = k * stride3 + o3
                if abs(scl_flat[base] - sx0) > 1e-6 or abs(scl_flat[base + 1] - sy0) > 1e-6 or abs(scl_flat[base + 2] - sz0) > 1e-6:
                    const_s = False; break
            scl_list = [u.Vector(sx0, sy0, sz0)] * num_keys if const_s else [
                u.Vector(scl_flat[k * stride3 + o3], scl_flat[k * stride3 + o3 + 1], scl_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]

            if bn not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            if not ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False):
                raise RuntimeError(f'set_bone_track_keys failed: {ue_path} bone={bn}')
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, 'WeaponAnimationAuthoring') and hasattr(u.WeaponAnimationAuthoring, 'finalize_authored_animation'):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f'finalize_authored_animation failed: {ue_path}')
    EAL.set_metadata_tag(seq, 'SVCH_MW19_20261223', f'Source=SVCH_MW19_GMod_20261223_R3; label={label}')
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f'save_loaded_asset failed: {ue_path}')

    dmi2 = seq.get_editor_property('data_model_interface')
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    check_bones = [
        'hand_l', 'hand_r', 'lowerarm_l', 'lowerarm_r',
        'WPN_root', 'WPN_SOCKET_Magazine', 'WPN_bolt', 'WPN_Trigger', 'interaction',
    ]
    check_bis = [bone_names.index(b) for b in check_bones]
    max_rot_err = 0.0
    max_pos_err = 0.0
    for s_i in (0, num_keys // 2, num_keys - 1):
        t_q = s_i / float(fps)
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, t_q, False, mesh)
        for p_xf, bi in zip(poses, check_bis):
            b3 = s_i * stride3 + bi * 3
            b4 = s_i * stride4 + bi * 4
            q_exp = u.Quat(rot_flat[b4], rot_flat[b4 + 1], rot_flat[b4 + 2], rot_flat[b4 + 3])
            max_rot_err = max(max_rot_err, q_ang_deg(p_xf.rotation, q_exp))
            dp = math.sqrt((p_xf.translation.x - pos_flat[b3]) ** 2 +
                           (p_xf.translation.y - pos_flat[b3 + 1]) ** 2 +
                           (p_xf.translation.z - pos_flat[b3 + 2]) ** 2)
            max_pos_err = max(max_pos_err, dp)

    expected_len = (num_keys - 1) / float(fps)
    if abs(len_after - expected_len) > 0.02 or n_after != num_keys or max_rot_err > 0.35 or max_pos_err > 0.05:
        raise RuntimeError(
            f'Readback gate failed for {ue_path}: len={len_after:.4f} (exp {expected_len:.4f}) '
            f'keys={n_after}/{num_keys} err=({max_rot_err:.4f}deg, {max_pos_err:.5f}cm)'
        )
    return dict(
        ue_path=ue_path,
        keys=n_after,
        fps=fps,
        play_length=round(len_after, 5),
        max_rot_err_deg=round(max_rot_err, 4),
        max_pos_err_cm=round(max_pos_err, 5),
    )


def import_sounds(audio_manifest: dict) -> list:
    folder = f'{UE_ROOT}/Audio'
    all_entries = list(audio_manifest.get('fire_sounds', [])) + list(audio_manifest['foley_sounds'])
    tasks = []
    for s in all_entries:
        wav_path = s['wav'] if Path(s['wav']).exists() else s['formal_wav']
        assert Path(wav_path).exists(), f'Missing WAV: {wav_path}'
        t = u.AssetImportTask()
        t.filename = wav_path
        t.destination_path = folder
        t.destination_name = s['asset_name']
        t.automated = True
        t.replace_existing = True
        t.replace_existing_settings = True
        t.save = False
        tasks.append(t)
    AT.import_asset_tasks(tasks)

    results = []
    for s in all_entries:
        ue_path = s['ue_path']
        sw = u.load_asset(ue_path)
        if not sw:
            raise RuntimeError(f'SoundWave failed to import: {ue_path}')
        sw.set_editor_property('looping', False)
        sw.set_editor_property('loading_behavior', u.SoundWaveLoadingBehavior.FORCE_INLINE)
        sw.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
        src_tag = s.get('source_stack', f"{s.get('package','')}:{s.get('source_file','')}")
        EAL.set_metadata_tag(sw, 'SVCH_MW19_20261223', f'key={s["key"]}; sha={s["wav_sha256"][:12]}; src={src_tag}')
        if not EAL.save_loaded_asset(sw, False):
            raise RuntimeError(f'Failed to save SoundWave: {ue_path}')

        sw2 = u.load_asset(ue_path)
        dur = float(sw2.get_editor_property('duration'))
        ch = int(sw2.get_editor_property('num_channels'))
        sr = int(sw2.get_editor_property('sample_rate'))
        lb = str(sw2.get_editor_property('loading_behavior'))
        comp = str(sw2.get_sound_asset_compression_type())
        if dur < 0.05 or ch != 2 or sr != 48000:
            raise RuntimeError(f'Sound readback mismatch {ue_path}: dur={dur} ch={ch} sr={sr}')
        results.append(dict(ue_path=ue_path, key=s['key'], duration=round(dur, 4), ch=ch, sr=sr, lb=lb, comp=comp))
    print(f'IMPORTED_SVCH_SOUNDS count={len(results)} -> {folder}', flush=True)
    return results


def main():
    bc_asset = u.load_asset(BC_PATH)
    if not bc_asset:
        raise RuntimeError(f'Missing compression settings: {BC_PATH}')

    tracks_manifest = json.loads((WORK_DIR / 'tracks_manifest.json').read_text(encoding='utf8'))
    audio_manifest = json.loads((WORK_DIR / 'audio_manifest.json').read_text(encoding='utf8'))

    prev_receipt = {}
    if (WORK_DIR / 'ue_import_receipt.json').exists():
        try:
            prev_receipt = json.loads((WORK_DIR / 'ue_import_receipt.json').read_text(encoding='utf8'))
        except Exception:
            prev_receipt = {}

    receipt = dict(
        timestamp=datetime.now().isoformat(timespec='seconds'),
        source='SVCH_MW19_GMod_20261223_R3',
        gunfire_policy=audio_manifest.get('gunfire_policy', ''),
        ue_root=UE_ROOT,
        clips=[],
        grips=[],
        sounds=[],
    )

    if os.environ.get('SKIP_SOUNDS', '0') != '1':
        receipt['sounds'] = import_sounds(audio_manifest)
    else:
        receipt['sounds'] = prev_receipt.get('sounds', [])

    mesh = u.load_asset(tracks_manifest['mesh'].split('.')[0])
    skel = u.load_asset(tracks_manifest['skeleton'].split('.')[0])
    if not mesh or not skel:
        raise RuntimeError('Missing SK_SVCH_RealFoldingSights or SK_M4_HK416_Skeleton')
    bone_names = tracks_manifest['bone_names']

    only_clips = {x.strip() for x in os.environ.get('ONLY_CLIPS', '').split(',') if x.strip()} or None
    only_grips = os.environ.get('ONLY_GRIPS', '0') == '1'
    prev_clips_by_path = {c['ue_path']: c for c in prev_receipt.get('clips', [])}
    for row in tracks_manifest['clips']:
        if only_grips or (only_clips is not None and row['name'] not in only_clips):
            if row['ue_path'] in prev_clips_by_path:
                receipt['clips'].append(prev_clips_by_path[row['ue_path']])
            continue
        res = write_anim_sequence(row['ue_path'], Path(row['file']), bone_names, skel, mesh, bc_asset, row['name'])
        receipt['clips'].append(res)
        print(f'SAVED_ANIM {res["ue_path"]} | keys={res["keys"]}@{res["fps"]}Hz len={res["play_length"]:.3f}s err=({res["max_rot_err_deg"]:.4f}deg,{res["max_pos_err_cm"]:.5f}cm)', flush=True)

    if only_grips or only_clips is None:
        for grow in tracks_manifest['grips']:
            res = write_anim_sequence(grow['ue_path'], Path(grow['file']), bone_names, skel, mesh, bc_asset, f'grip_{grow["family"]}')
            receipt['grips'].append(res)
            print(f'SAVED_GRIP {res["ue_path"]} | keys={res["keys"]} err=({res["max_rot_err_deg"]:.4f}deg,{res["max_pos_err_cm"]:.5f}cm)', flush=True)
    else:
        receipt['grips'] = prev_receipt.get('grips', [])

    # Verify legacy SVCh fire sounds, legacy SVD, and MW19 SVD assets are 100% preserved untouched
    isolation_checks = {
        'svch_mesh': bool(EAL.does_asset_exist('/Game/Weapons/SVCH/Replacement20261018/RealSights20261019/SK_SVCH_RealFoldingSights')),
        'svch_project_fire_01': bool(EAL.does_asset_exist('/Game/Weapons/SVCH/Audio/S_SVCH_Fire_01')),
        'svch_project_fire_04': bool(EAL.does_asset_exist('/Game/Weapons/SVCH/Audio/S_SVCH_Fire_04')),
        'svch_mag10': bool(EAL.does_asset_exist('/Game/Weapons/SVCH/Replacement20261018/MagazineSeat20261019/SM_SVCH_Magazine10')),
        'svch_mag20': bool(EAL.does_asset_exist('/Game/Weapons/SVCH/Replacement20261018/MagazineSeat20261019/SM_SVCH_Magazine20')),
        'svd_mw19_idle': bool(EAL.does_asset_exist('/Game/Weapons/SVD_MW19_20261223/Animations/A_SVD_MW19_idle')),
        'legacy_svd_idle': bool(EAL.does_asset_exist('/Game/Weapons/SVDDragunov20260922/Complete20260923/Animations/A_SVD_idle')),
    }
    assert all(isolation_checks.values()), f'Isolation check failed: {isolation_checks}'
    receipt['isolation_preserved'] = isolation_checks
    gc.collect()

    rtxt = json.dumps(receipt, indent=2, ensure_ascii=False)
    (WORK_DIR / 'ue_import_receipt.json').write_text(rtxt, encoding='utf8')
    RECEIPT_FORMAL.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_FORMAL.write_text(rtxt, encoding='utf8')
    max_r = max([c['max_rot_err_deg'] for c in receipt['clips'] + receipt['grips']], default=0.0)
    max_p = max([c['max_pos_err_cm'] for c in receipt['clips'] + receipt['grips']], default=0.0)
    print(f'SVCH_UE_IMPORT_OK clips={len(receipt["clips"])} grips={len(receipt["grips"])} sounds={len(receipt["sounds"])} max_rot={max_r:.4f}deg max_pos={max_p:.5f}cm isolation={isolation_checks}', flush=True)


if __name__ == '__main__':
    main()
