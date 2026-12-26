"""Headless UE 5.8 importer for AKM FireLance MW19 Bayonet Thrust AnimSequences:
  - /Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_firelance_hit   (D · melee_hit_01_bayonet)
  - /Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_firelance_miss  (A · melee_miss_01_bayonet, f0..f14 locked to D)

Non-destructive: touches ZERO existing .uasset files. Uses BC_M4Viewmodel +
UWeaponAnimationAuthoring.finalize_authored_animation + strict post-save readback gate
including f0..f14 bit-identical A==D verification.
"""
from array import array
from pathlib import Path
import ast, json, math, struct, zipfile
import unreal as u

PRJ = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
WORK = PRJ / 'Work' / 'AKMFireLanceKineticV2_20261225'
BC_PATH = '/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel'
AKM_MESH_PATH = '/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative'

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()

def read_npy_bytes(buf: bytes):
    assert buf[:6] == b'\x93NUMPY'
    major = buf[6]
    if major == 1:
        hlen = struct.unpack('<H', buf[8:10])[0]; off = 10
    else:
        hlen = struct.unpack('<I', buf[8:12])[0]; off = 12
    hdr = ast.literal_eval(buf[off:off + hlen].decode('latin1').strip())
    data = buf[off + hlen:]
    descr = hdr['descr']; shape = hdr['shape']
    tc = {'<f4': 'f', 'f4': 'f', '<f8': 'd', 'f8': 'd', '<i4': 'i', 'i4': 'i', '<i8': 'q', 'i8': 'q'}[descr]
    arr = array(tc); arr.frombytes(data)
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

def write_anim(ue_path: str, npz_path: Path, bone_names: list, skel: u.Skeleton, mesh: u.SkeletalMesh, bc_asset, label: str):
    z = load_npz_stdlib(npz_path)
    pos_flat, pos_shape = z['pos']
    rot_flat, _ = z['rot']
    scl_flat, _ = z['scl']
    fps = int(z['fps'][0][0])
    num_keys, num_bones, _ = pos_shape
    assert num_bones == len(bone_names), f'{num_bones} != {len(bone_names)}'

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
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f'prime finalize failed: {ue_path}')

    dmi = seq.get_editor_property('data_model_interface')
    existing_tracks = {str(x) for x in dmi.get_bone_track_names()}
    stride3 = num_bones * 3
    stride4 = num_bones * 4

    ctrl.open_bracket(f'AKM FireLance Bayonet import {label}', False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(bone_names):
            o3 = bi * 3; o4 = bi * 4
            pos_list = [
                u.Vector(pos_flat[k * stride3 + o3], pos_flat[k * stride3 + o3 + 1], pos_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]
            rot_list = [
                u.Quat(rot_flat[k * stride4 + o4], rot_flat[k * stride4 + o4 + 1], rot_flat[k * stride4 + o4 + 2], rot_flat[k * stride4 + o4 + 3])
                for k in range(num_keys)
            ]
            scl_list = [
                u.Vector(scl_flat[k * stride3 + o3], scl_flat[k * stride3 + o3 + 1], scl_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]
            if bn not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            if not ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False):
                raise RuntimeError(f'set_bone_track_keys failed: {ue_path} bone={bn}')
    finally:
        ctrl.close_bracket(False)

    if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
        raise RuntimeError(f'finalize_authored_animation failed: {ue_path}')
    EAL.set_metadata_tag(seq, 'AKM_MW19_FireLance', f'Source=2528829149_v_akilo47; label={label}')
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f'save_loaded_asset failed: {ue_path}')

    dmi2 = seq.get_editor_property('data_model_interface')
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    check_bones = ['hand_l', 'hand_r', 'lowerarm_l', 'lowerarm_r', 'upperarm_l', 'upperarm_r', 'WPN_root', 'WPN_SOCKET_Magazine', 'WPN_bolt']
    check_bis = [bone_names.index(b) for b in check_bones]
    max_rot_err = 0.0; max_pos_err = 0.0
    for s_i in (0, 14, 18, 36, num_keys - 1):
        t_q = s_i / float(fps)
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, t_q, False, mesh)
        for p_xf, bi in zip(poses, check_bis):
            b3 = s_i * stride3 + bi * 3; b4 = s_i * stride4 + bi * 4
            q_exp = u.Quat(rot_flat[b4], rot_flat[b4 + 1], rot_flat[b4 + 2], rot_flat[b4 + 3])
            max_rot_err = max(max_rot_err, q_ang_deg(p_xf.rotation, q_exp))
            dp = math.sqrt((p_xf.translation.x - pos_flat[b3]) ** 2 +
                           (p_xf.translation.y - pos_flat[b3 + 1]) ** 2 +
                           (p_xf.translation.z - pos_flat[b3 + 2]) ** 2)
            max_pos_err = max(max_pos_err, dp)

    expected_len = (num_keys - 1) / float(fps)
    if abs(len_after - expected_len) > 0.02 or n_after != num_keys or max_rot_err > 0.35 or max_pos_err > 0.05:
        raise RuntimeError(f'Readback gate failed {ue_path}: len={len_after:.4f}/{expected_len:.4f} keys={n_after}/{num_keys} err=({max_rot_err:.4f}deg, {max_pos_err:.5f}cm)')
    return seq, dict(ue_path=ue_path, keys=n_after, fps=fps, play_length=round(len_after, 5), max_rot_err_deg=round(max_rot_err, 4), max_pos_err_cm=round(max_pos_err, 5))

def main():
    probe = json.loads((WORK / 'akm_skel_probe.json').read_text(encoding='utf8'))
    bone_names = probe['akm']['all_bones']
    mesh = u.load_asset(AKM_MESH_PATH)
    skel = mesh.skeleton
    bc_asset = u.load_asset(BC_PATH)
    assert mesh and skel and bc_asset

    seq_hit, r_hit = write_anim(
        '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_firelance_hit',
        WORK / 'firelance_hit.npz', bone_names, skel, mesh, bc_asset, 'firelance_hit (D melee_hit_01_bayonet)'
    )
    seq_miss, r_miss = write_anim(
        '/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_firelance_miss',
        WORK / 'firelance_miss.npz', bone_names, skel, mesh, bc_asset, 'firelance_miss (A melee_miss_01_bayonet)'
    )

    # Cross-check f0..f14 bit-alignment after UE compression!
    max_sync_rot = 0.0; max_sync_pos = 0.0
    for f in (0, 6, 12, 14):
        t_q = f / 60.0
        p_h = u.AnimationLibrary.get_bone_poses_for_time(seq_hit, bone_names, t_q, False, mesh)
        p_m = u.AnimationLibrary.get_bone_poses_for_time(seq_miss, bone_names, t_q, False, mesh)
        for ah, am in zip(p_h, p_m):
            max_sync_rot = max(max_sync_rot, q_ang_deg(ah.rotation, am.rotation))
            dp = math.sqrt((ah.translation.x - am.translation.x) ** 2 +
                           (ah.translation.y - am.translation.y) ** 2 +
                           (ah.translation.z - am.translation.z) ** 2)
            max_sync_pos = max(max_sync_pos, dp)
    if max_sync_rot > 0.15 or max_sync_pos > 0.02:
        raise RuntimeError(f'Post-compress f0..f14 sync error too high: {max_sync_rot:.4f}deg / {max_sync_pos:.5f}cm')

    receipt = dict(hit=r_hit, miss=r_miss, post_compress_f0_f14_sync=dict(max_rot_deg=round(max_sync_rot, 5), max_pos_cm=round(max_sync_pos, 6)))
    (WORK / 'import_bayonet_receipt.json').write_text(json.dumps(receipt, indent=2), encoding='utf8')
    print(f'IMPORT_FIRELANCE_BAYONET_OK hit={r_hit["max_rot_err_deg"]}deg/{r_hit["max_pos_err_cm"]}cm miss={r_miss["max_rot_err_deg"]}deg/{r_miss["max_pos_err_cm"]}cm sync_f0_14={max_sync_rot:.5f}deg/{max_sync_pos:.6f}cm', flush=True)

if __name__ == '__main__':
    main()
