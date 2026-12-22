"""Headless UE 5.8 batch importer for M870 MW19 full integration:
1. 31 authentic MW19 Model 680 + MW Base heavy melee 48 kHz PCM FORCE_INLINE SoundWaves
   -> /Game/Weapons/M870_MW19_20261222/Audio/
2. 27 60 Hz AnimSequences + 4 foregrip reference poses = 31 AnimSequences on SK_M870_V7_Skeleton (68 bones)
   -> /Game/Weapons/M870_MW19_20261222/{Animations,Grips}/ using BC_M4Viewmodel + finalize_authored_animation.
3. Full post-save readback verification on EVERY animation, grip ref, and SoundWave.
4. Writes formal receipt to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M870_MW19_GMod_20261221/Game_R1/.
   Legacy /Game/Weapons/M870/Tactical20261015/ and /Game/Weapons/M870/Speedloader20261016/ stay 100% untouched.
"""
from array import array
from datetime import datetime
from pathlib import Path
import ast, gc, json, math, os, struct, zipfile
import unreal as u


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


TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK_DIR = PRJ / 'Work' / TOOL_DIR.name
RECEIPT_FORMAL = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221\Game_R1')

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
BC_PATH = '/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel'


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
                [u.Vector(100.0, 100.0, 100.0)] * 3,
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

    ctrl.open_bracket(f'M870_MW19 import {label}', False)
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
    EAL.set_metadata_tag(seq, 'M870_MW19_20261222', f'Source=M870_MW19_GMod_20261221_R4; label={label}')
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f'save_loaded_asset failed: {ue_path}')

    dmi2 = seq.get_editor_property('data_model_interface')
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    check_bones = [
        'SK_M4_Infima', 'hand_l', 'hand_r', 'upperarm_twist_01_l', 'lowerarm_l', 'lowerarm_twist_01_l', 'lowerarm_r',
        'WPN_root', 'WPN_bolt', 'WPN_Load', 'WPN_Trigger',
        'WPN_Shell', 'WPN_SOCKET_Magazine',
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
            f'keys={n_after}/{num_keys} err=({max_rot_err:.4f}deg, {max_pos_err:.5f}m)'
        )
    return dict(
        ue_path=ue_path,
        keys=n_after,
        fps=fps,
        play_length=round(len_after, 5),
        max_rot_err_deg=round(max_rot_err, 4),
        max_pos_err_m=round(max_pos_err, 5),
    )


def import_sounds(audio_manifest: dict) -> list:
    folder = '/Game/Weapons/M870_MW19_20261222/Audio'
    tasks = []
    for s in audio_manifest['sounds']:
        t = u.AssetImportTask()
        t.filename = s['wav']
        t.destination_path = folder
        t.destination_name = s['asset_name']
        t.automated = True
        t.replace_existing = True
        t.replace_existing_settings = True
        t.save = False
        tasks.append(t)
    AT.import_asset_tasks(tasks)

    results = []
    for s in audio_manifest['sounds']:
        ue_path = s['ue_path']
        sw = u.load_asset(ue_path)
        if not sw:
            raise RuntimeError(f'SoundWave failed to import: {ue_path}')
        sw.set_editor_property('looping', False)
        sw.set_editor_property('loading_behavior', u.SoundWaveLoadingBehavior.FORCE_INLINE)
        sw.set_sound_asset_compression_type(u.SoundAssetCompressionType.PCM)
        EAL.set_metadata_tag(sw, 'M870_MW19_20261222', f'pkg={s["package"]}; src={s["source_file"][:160]}')
        if not EAL.save_loaded_asset(sw, False):
            raise RuntimeError(f'Failed to save SoundWave: {ue_path}')
        dur = float(sw.get_editor_property('duration'))
        results.append(dict(ue_path=ue_path, duration=round(dur, 4), key=s['key']))
    print(f'IMPORTED_M870_SOUNDS count={len(results)} -> {folder}', flush=True)
    return results


def main():
    bc_asset = u.load_asset(BC_PATH)
    if not bc_asset:
        raise RuntimeError(f'Missing compression settings: {BC_PATH}')

    tracks_manifest = json.loads((WORK_DIR / 'tracks_manifest.json').read_text(encoding='utf8'))
    audio_manifest = json.loads((WORK_DIR / 'audio_manifest.json').read_text(encoding='utf8'))

    receipt = dict(
        timestamp=datetime.now().isoformat(timespec='seconds'),
        source='M870_MW19_GMod_20261221_R4',
        target_package='/Game/Weapons/M870_MW19_20261222',
        clips=[],
        grips=[],
        sounds=[],
    )

    if os.environ.get('SKIP_SOUNDS', '0') == '1':
        res_snd = []
        for s in audio_manifest['sounds']:
            sw = u.load_asset(s['ue_path'])
            if not sw:
                raise RuntimeError(f'Missing SoundWave: {s["ue_path"]}')
            res_snd.append(dict(ue_path=s['ue_path'], duration=round(float(sw.get_editor_property('duration')), 4), key=s['key']))
        receipt['sounds'] = res_snd
    else:
        receipt['sounds'] = import_sounds(audio_manifest)

    wm = tracks_manifest['weapon']
    mesh = u.load_asset(wm['mesh'].split('.')[0])
    skel = u.load_asset(wm['skeleton'].split('.')[0])
    if not mesh or not skel:
        raise RuntimeError(f'Missing mesh/skeleton: {wm["mesh"]} / {wm["skeleton"]}')
    bone_names = wm['bone_names']

    for row in wm['clips']:
        res = write_anim_sequence(row['ue_path'], Path(row['file']), bone_names, skel, mesh, bc_asset, row['name'])
        receipt['clips'].append(res)
        print(f'SAVED_ANIM {res["ue_path"]} | keys={res["keys"]}@{res["fps"]}Hz len={res["play_length"]:.3f}s err=({res["max_rot_err_deg"]:.3f}deg,{res["max_pos_err_m"]:.5f}m)', flush=True)

    for grow in wm['grips']:
        res = write_anim_sequence(grow['ue_path'], Path(grow['file']), bone_names, skel, mesh, bc_asset, f'grip_{grow["family"]}')
        receipt['grips'].append(res)
        print(f'SAVED_GRIP {res["ue_path"]} | keys={res["keys"]} err=({res["max_rot_err_deg"]:.3f}deg,{res["max_pos_err_m"]:.5f}m)', flush=True)

    gc.collect()
    out_work = WORK_DIR / 'ue_import_receipt.json'
    out_work.write_text(json.dumps(receipt, indent=2), encoding='utf8')
    RECEIPT_FORMAL.mkdir(parents=True, exist_ok=True)
    out_formal = RECEIPT_FORMAL / 'ue_import_receipt.json'
    out_formal.write_text(json.dumps(receipt, indent=2), encoding='utf8')
    total_anims = len(receipt['clips']) + len(receipt['grips'])
    print(f'M870_IMPORT_DONE anims={total_anims} sounds={len(receipt["sounds"])} receipt={out_formal}', flush=True)


if __name__ == '__main__':
    main()
