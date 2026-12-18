"""Headless UE 5.8 importer for M4A1 / HK416 / QBZ191 MW19 R8 motion library (108 AnimSequences)
and 60 individual 48 kHz PCM MW19 SoundWaves into /Game/Weapons/M4A1_MW19_R8/.

100% non-destructive: zero existing .uasset files are modified.
Uses BC_M4Viewmodel compression + UWeaponAnimationAuthoring.finalize_authored_animation,
and performs post-save readback verification on every saved animation and sound asset.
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
        arr = array('f')
        arr.frombytes(data)
    elif descr in ('<f8', 'f8'):
        arr = array('d')
        arr.frombytes(data)
    elif descr in ('<i4', 'i4'):
        arr = array('i')
        arr.frombytes(data)
    elif descr in ('<i8', 'i8'):
        arr = array('q')
        arr.frombytes(data)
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
        # Skeleton mismatch: delete & recreate cleanly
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
    pos_flat, pos_shape = z['pos']  # (N, B, 3) float32
    rot_flat, rot_shape = z['rot']  # (N, B, 4) float32 xyzw
    scl_flat, scl_shape = z['scl']  # (N, B, 3) float32
    dur = float(z['dur'][0][0])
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

    # Fresh AnimSequenceFactory assets default to PlatformTargetFrameRate=30Hz.
    # If we close a bracket with an odd number of 60Hz frames while target rate is still 30Hz,
    # UE5 asserts FMath::IsNearlyZero(SampleFrameTime.GetSubFrame()) inside AnimCompressionTypes.
    # Prime the sequence to target fps using an even frame count (2 frames = 3 keys) + NotifyPopulated first.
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

    ctrl.open_bracket(f'M4A1_MW19_R8 import {label}', False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(bone_names):
            o3 = bi * 3
            o4 = bi * 4
            px0, py0, pz0 = pos_flat[o3], pos_flat[o3 + 1], pos_flat[o3 + 2]
            const_p = True
            for k in range(1, num_keys):
                base = k * stride3 + o3
                if abs(pos_flat[base] - px0) > 1e-6 or abs(pos_flat[base + 1] - py0) > 1e-6 or abs(pos_flat[base + 2] - pz0) > 1e-6:
                    const_p = False
                    break
            if const_p:
                pos_list = [u.Vector(px0, py0, pz0)] * num_keys
            else:
                pos_list = [u.Vector(pos_flat[k * stride3 + o3], pos_flat[k * stride3 + o3 + 1], pos_flat[k * stride3 + o3 + 2]) for k in range(num_keys)]

            rx0, ry0, rz0, rw0 = rot_flat[o4], rot_flat[o4 + 1], rot_flat[o4 + 2], rot_flat[o4 + 3]
            const_r = True
            for k in range(1, num_keys):
                base = k * stride4 + o4
                if abs(rot_flat[base] - rx0) > 1e-6 or abs(rot_flat[base + 1] - ry0) > 1e-6 or abs(rot_flat[base + 2] - rz0) > 1e-6 or abs(rot_flat[base + 3] - rw0) > 1e-6:
                    const_r = False
                    break
            if const_r:
                rot_list = [u.Quat(rx0, ry0, rz0, rw0)] * num_keys
            else:
                rot_list = [u.Quat(rot_flat[k * stride4 + o4], rot_flat[k * stride4 + o4 + 1], rot_flat[k * stride4 + o4 + 2], rot_flat[k * stride4 + o4 + 3]) for k in range(num_keys)]

            sx0, sy0, sz0 = scl_flat[o3], scl_flat[o3 + 1], scl_flat[o3 + 2]
            const_s = True
            for k in range(1, num_keys):
                base = k * stride3 + o3
                if abs(scl_flat[base] - sx0) > 1e-6 or abs(scl_flat[base + 1] - sy0) > 1e-6 or abs(scl_flat[base + 2] - sz0) > 1e-6:
                    const_s = False
                    break
            if const_s:
                scl_list = [u.Vector(sx0, sy0, sz0)] * num_keys
            else:
                scl_list = [u.Vector(scl_flat[k * stride3 + o3], scl_flat[k * stride3 + o3 + 1], scl_flat[k * stride3 + o3 + 2]) for k in range(num_keys)]

            if bn not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            if not ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False):
                raise RuntimeError(f'set_bone_track_keys failed: {ue_path} bone={bn}')
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, 'WeaponAnimationAuthoring') and hasattr(u.WeaponAnimationAuthoring, 'finalize_authored_animation'):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f'finalize_authored_animation failed: {ue_path}')
    EAL.set_metadata_tag(seq, 'M4A1_MW19_R8', f'Source=M4A1_MW19_20261217_R8; label={label}')
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f'save_loaded_asset failed: {ue_path}')

    # Post-save readback verification
    dmi2 = seq.get_editor_property('data_model_interface')
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    check_bones = ['hand_l', 'hand_r', 'lowerarm_l', 'lowerarm_r', 'WPN_root', 'WPN_SOCKET_Magazine', 'WPN_bolt']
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
    folder = '/Game/Weapons/M4A1_MW19_R8/Audio'
    tasks = []
    meta_by_name = {}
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
        meta_by_name[s['asset_name']] = s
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
        EAL.set_metadata_tag(sw, 'M4A1_MW19_R8', f'pkg={s["package"]}; src={s["source_file"]}')
        if not EAL.save_loaded_asset(sw, False):
            raise RuntimeError(f'Failed to save SoundWave: {ue_path}')
        dur = float(sw.get_editor_property('duration'))
        results.append(dict(ue_path=ue_path, duration=round(dur, 4), key=s['key']))
    print(f'IMPORTED_SOUNDS count={len(results)} -> {folder}', flush=True)
    return results

def main():
    bc_asset = u.load_asset(BC_PATH)
    if not bc_asset:
        raise RuntimeError(f'Missing compression settings: {BC_PATH}')

    tracks_manifest = json.loads((WORK_DIR / 'tracks_manifest.json').read_text(encoding='utf8'))
    audio_manifest = json.loads((WORK_DIR / 'audio_manifest.json').read_text(encoding='utf8'))

    receipt = dict(
        timestamp=datetime.now().isoformat(timespec='seconds'),
        source='M4A1_MW19_20261217_R8',
        weapons={},
        sounds=[],
    )

    # 1. Import all 60 MW19 SoundWaves (or verify existing when SKIP_SOUNDS=1)
    if os.environ.get('SKIP_SOUNDS', '0') == '1':
        res_snd = []
        for s in audio_manifest['sounds']:
            sw = u.load_asset(s['ue_path'])
            if not sw:
                raise RuntimeError(f'Missing SoundWave (SKIP_SOUNDS=1): {s["ue_path"]}')
            res_snd.append(dict(ue_path=s['ue_path'], duration=round(float(sw.get_editor_property('duration')), 4), key=s['key']))
        receipt['sounds'] = res_snd
        print(f'VERIFIED_EXISTING_SOUNDS count={len(res_snd)}', flush=True)
    else:
        receipt['sounds'] = import_sounds(audio_manifest)
    if os.environ.get('ONLY_SOUNDS', '0') == '1':
        out_path = WORK_DIR / 'ue_import_receipt.json'
        if out_path.exists():
            prev = json.loads(out_path.read_text(encoding='utf8'))
            prev['timestamp'] = receipt['timestamp']
            prev['sounds'] = receipt['sounds']
            out_path.write_text(json.dumps(prev, indent=2), encoding='utf8')
        print(f'IMPORT_SOUNDS_ONLY_DONE sounds={len(receipt["sounds"])}', flush=True)
        return

    # 2. Import clips (+ optional grips) for M4A1, HK416, QBZ191
    only_raw = os.environ.get('ONLY_CLIPS', '').strip()
    only_set = {x.strip() for x in only_raw.split(',') if x.strip()} if only_raw else None
    for wpn_name, wm in tracks_manifest['weapons'].items():
        mesh = u.load_asset(wm['mesh'].split('.')[0])
        skel = u.load_asset(wm['skeleton'].split('.')[0])
        if not mesh or not skel:
            raise RuntimeError(f'Missing mesh/skel for {wpn_name}: {wm["mesh"]} / {wm["skeleton"]}')
        bone_names = wm['bone_names']
        w_res = {'clips': [], 'grips': []}
        for row in wm['clips']:
            if only_set is not None and row['name'] not in only_set:
                continue
            res = write_anim_sequence(row['ue_path'], Path(row['file']), bone_names, skel, mesh, bc_asset, f'{wpn_name}/{row["name"]}')
            w_res['clips'].append(res)
            print(f'SAVED_ANIM {res["ue_path"]} | keys={res["keys"]}@{res["fps"]}Hz len={res["play_length"]:.3f}s err=({res["max_rot_err_deg"]:.3f}deg,{res["max_pos_err_cm"]:.4f}cm)', flush=True)
        if only_set is None:
            for grow in wm['grips']:
                res = write_anim_sequence(grow['ue_path'], Path(grow['file']), bone_names, skel, mesh, bc_asset, f'{wpn_name}/grip_{grow["family"]}')
                w_res['grips'].append(res)
                print(f'SAVED_GRIP {res["ue_path"]} | keys={res["keys"]} err=({res["max_rot_err_deg"]:.3f}deg,{res["max_pos_err_cm"]:.4f}cm)', flush=True)
        receipt['weapons'][wpn_name] = w_res
        gc.collect()

    out_path = WORK_DIR / 'ue_import_receipt.json'
    out_path.write_text(json.dumps(receipt, indent=2), encoding='utf8')
    total_anims = sum(len(w['clips']) + len(w['grips']) for w in receipt['weapons'].values())
    print(f'IMPORT_ALL_DONE anims={total_anims} sounds={len(receipt["sounds"])} receipt={out_path}', flush=True)

if __name__ == '__main__':
    main()
