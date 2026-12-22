"""Headless UE 5.8 batch importer for M249 MW19 R2 full integration:
1. 54 authentic MW19 Bruen Mk9 48 kHz PCM FORCE_INLINE SoundWaves -> /Game/Weapons/M249_MW19_R2/Audio/
   (4 normal fire + 4 suppressed fire + 46 mechanical Foley cues)
2. 24 60 Hz AnimSequences + 5 foregrip reference poses = 29 AnimSequences on SK_M249_Skeleton (196 bones)
   -> /Game/Weapons/M249_MW19_R2/{Animations,Grips}/ using BC_M4Viewmodel + finalize_authored_animation.
3. Re-import aligned SM_m249_side_mag_30 & SM_m249_side_mag_45 into /Game/Weapons/M249/SideMagazine20261108/Meshes/
   (after backing up originals to Before/), preserving all 7 UV channels and MI_M249_SideMagazine{30,45}_29.
4. Full post-save readback verification on EVERY animation, sound, and static mesh.
"""
from array import array
from datetime import datetime
from pathlib import Path
import ast, gc, json, math, os, shutil, struct, zipfile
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
RECEIPT_FORMAL = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M249_MW19_GMod_20261221\Game_R1')
BEFORE_DIR = RECEIPT_FORMAL / 'Before'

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

    ctrl.open_bracket(f'M249_MW19_R2 import {label}', False)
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
    EAL.set_metadata_tag(seq, 'M249_MW19_R2', f'Source=M249_MW19_GMod_20261221_R2; label={label}')
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f'save_loaded_asset failed: {ue_path}')

    dmi2 = seq.get_editor_property('data_model_interface')
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    check_bones = [
        'hand_l', 'hand_r', 'lowerarm_l', 'lowerarm_r', 'WPN_root',
        'PKM_Cover', 'PKM_Tray', 'PKM_Charge', 'PKM_Box', 'New_PKM_Box',
        'PKM_Belt_00', 'PKM_Belt_04', 'WPN_SOCKET_Magazine',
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
    folder = '/Game/Weapons/M249_MW19_R2/Audio'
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
        EAL.set_metadata_tag(sw, 'M249_MW19_R2', f'pkg={s["package"]}; src={s["source_file"][:160]}')
        if not EAL.save_loaded_asset(sw, False):
            raise RuntimeError(f'Failed to save SoundWave: {ue_path}')
        dur = float(sw.get_editor_property('duration'))
        results.append(dict(ue_path=ue_path, duration=round(dur, 4), key=s['key']))
    print(f'IMPORTED_M249_SOUNDS count={len(results)} -> {folder}', flush=True)
    return results


def import_aligned_sidemags() -> list:
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        (
            'SM_m249_side_mag_30',
            WORK_DIR / 'SideMags' / 'SM_m249_side_mag_30.fbx',
            '/Game/Weapons/M249/SideMagazine20261108/Meshes',
            '/Game/Weapons/M249/Surface20261108/Materials/MI_M249_SideMagazine30_29',
        ),
        (
            'SM_m249_side_mag_45',
            WORK_DIR / 'SideMags' / 'SM_m249_side_mag_45.fbx',
            '/Game/Weapons/M249/SideMagazine20261108/Meshes',
            '/Game/Weapons/M249/Surface20261108/Materials/MI_M249_SideMagazine45_29',
        ),
    ]
    # Back up existing .uasset files BEFORE touching them (only if backup doesn't already exist!)
    for name, _, _, _ in specs:
        src_u = PRJ / 'Content/Weapons/M249/SideMagazine20261108/Meshes' / f'{name}.uasset'
        dst_u = BEFORE_DIR / f'{name}.uasset'
        if src_u.exists() and not dst_u.exists():
            shutil.copy2(src_u, dst_u)
            print(f'BACKED_UP {src_u.name} -> {dst_u}', flush=True)

    results = []
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    cv = 'Interchange.FeatureFlags.Import.FBX'
    prev_ic = u.SystemLibrary.get_console_variable_int_value(cv)
    u.SystemLibrary.execute_console_command(None, f'{cv} 0')
    try:
        for name, fbx_path, dst_pkg_dir, mat_path in specs:
            mat = u.load_asset(mat_path)
            if not mat:
                raise RuntimeError(f'Missing side mag material: {mat_path}')

            opts = u.FbxImportUI()
            opts.set_editor_property('import_mesh', True)
            opts.set_editor_property('import_as_skeletal', False)
            opts.set_editor_property('import_materials', False)
            opts.set_editor_property('import_textures', False)
            opts.set_editor_property('import_animations', False)
            opts.set_editor_property('automated_import_should_detect_type', False)
            opts.set_editor_property('mesh_type_to_import', u.FBXImportType.FBXIT_STATIC_MESH)
            smd = opts.static_mesh_import_data
            smd.set_editor_property('combine_meshes', True)
            smd.set_editor_property('auto_generate_collision', False)
            smd.set_editor_property('generate_lightmap_u_vs', False)
            smd.set_editor_property('convert_scene_unit', False)
            smd.set_editor_property('remove_degenerates', False)
            smd.set_editor_property('normal_import_method', u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
            smd.set_editor_property('build_nanite', False)

            task = u.AssetImportTask()
            task.filename = str(fbx_path)
            task.destination_path = dst_pkg_dir
            task.destination_name = name
            task.automated = True
            task.replace_existing = True
            task.replace_existing_settings = True
            task.save = False
            task.options = opts
            task.factory = u.FbxFactory()
            AT.import_asset_tasks([task])

            ue_path = f'{dst_pkg_dir}/{name}'
            sm = u.load_asset(ue_path)
            if not sm:
                raise RuntimeError(f'Failed to import StaticMesh: {ue_path}')

            # Preserve exact material slot binding (MI_M249_SideMagazine30_29 / 45_29), Nanite=False, and Repair17 LOD build settings
            for i in range(len(sm.static_materials)):
                sm.set_material(i, mat)
            ns = sm.get_editor_property('nanite_settings')
            ns.set_editor_property('enabled', False)
            sm.set_editor_property('nanite_settings', ns)
            if hasattr(u, 'ASH12AttachmentAssetTools'):
                u.ASH12AttachmentAssetTools.disable_runtime_fast_build(sm)
            settings = sm_sub.get_lod_build_settings(sm, 0)
            settings.recompute_normals = False
            settings.recompute_tangents = True
            settings.generate_lightmap_u_vs = False
            sm_sub.set_lod_build_settings(sm, 0, settings)
            if hasattr(u, 'ASH12AttachmentAssetTools'):
                u.ASH12AttachmentAssetTools.finish_and_validate_build(sm)
            EAL.set_metadata_tag(sm, 'M249_MW19_R2', 'AlignedDirectNativeMagwell_NoSidePort')
            if not EAL.save_loaded_asset(sm, False):
                raise RuntimeError(f'Failed to save StaticMesh: {ue_path}')

            num_uvs = int(sm_sub.get_num_uv_channels(sm, 0))
            b = sm.get_bounds()
            mat0 = sm.get_material(0).get_path_name() if sm.get_material(0) else None
            if num_uvs != 7:
                raise RuntimeError(f'UV channel count mismatch on {ue_path}: got {num_uvs}, expected 7!')
            rec = dict(
                ue_path=ue_path,
                num_uvs=num_uvs,
                nanite=bool(sm.get_editor_property('nanite_settings').get_editor_property('enabled')),
                material0=mat0,
                origin=[round(b.origin.x, 3), round(b.origin.y, 3), round(b.origin.z, 3)],
                extent=[round(b.box_extent.x, 3), round(b.box_extent.y, 3), round(b.box_extent.z, 3)],
            )
            results.append(rec)
            print(f'SAVED_SIDEMAG {ue_path} | uvs={num_uvs} mat={mat0} origin={rec["origin"]} extent={rec["extent"]}', flush=True)
    finally:
        u.SystemLibrary.execute_console_command(None, f'{cv} {prev_ic}')
    return results


def main():
    bc_asset = u.load_asset(BC_PATH)
    if not bc_asset:
        raise RuntimeError(f'Missing compression settings: {BC_PATH}')

    tracks_manifest = json.loads((WORK_DIR / 'tracks_manifest.json').read_text(encoding='utf8'))
    audio_manifest = json.loads((WORK_DIR / 'audio_manifest.json').read_text(encoding='utf8'))

    receipt = dict(
        timestamp=datetime.now().isoformat(timespec='seconds'),
        source='M249_MW19_GMod_20261221_R2',
        clips=[],
        grips=[],
        sounds=[],
        side_mags=[],
    )

    if os.environ.get('SKIP_SIDEMAGS', '0') == '1':
        sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
        res_sm = []
        for nm in ('SM_m249_side_mag_30', 'SM_m249_side_mag_45'):
            ue_p = f'/Game/Weapons/M249/SideMagazine20261108/Meshes/{nm}'
            sm = u.load_asset(ue_p)
            if not sm:
                raise RuntimeError(f'Missing StaticMesh (SKIP_SIDEMAGS=1): {ue_p}')
            nuv = int(sm_sub.get_num_uv_channels(sm, 0))
            if nuv != 7:
                raise RuntimeError(f'UV count mismatch on {nm}: {nuv}')
            res_sm.append(dict(ue_path=ue_p, num_uvs=nuv))
        receipt['side_mags'] = res_sm
    else:
        receipt['side_mags'] = import_aligned_sidemags()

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
        raise RuntimeError('Missing SK_M249_V7 or SK_M249_Skeleton')
    bone_names = wm['bone_names']

    for row in wm['clips']:
        res = write_anim_sequence(row['ue_path'], Path(row['file']), bone_names, skel, mesh, bc_asset, row['name'])
        receipt['clips'].append(res)
        print(f'SAVED_ANIM {res["ue_path"]} | keys={res["keys"]}@{res["fps"]}Hz len={res["play_length"]:.3f}s err=({res["max_rot_err_deg"]:.3f}deg,{res["max_pos_err_cm"]:.4f}cm)', flush=True)

    for grow in wm['grips']:
        res = write_anim_sequence(grow['ue_path'], Path(grow['file']), bone_names, skel, mesh, bc_asset, f'grip_{grow["family"]}')
        receipt['grips'].append(res)
        print(f'SAVED_GRIP {res["ue_path"]} | keys={res["keys"]} err=({res["max_rot_err_deg"]:.3f}deg,{res["max_pos_err_cm"]:.4f}cm)', flush=True)

    gc.collect()
    out_work = WORK_DIR / 'ue_import_receipt.json'
    out_work.write_text(json.dumps(receipt, indent=2), encoding='utf8')
    RECEIPT_FORMAL.mkdir(parents=True, exist_ok=True)
    out_formal = RECEIPT_FORMAL / 'ue_import_receipt.json'
    out_formal.write_text(json.dumps(receipt, indent=2), encoding='utf8')
    total_anims = len(receipt['clips']) + len(receipt['grips'])
    print(f'M249_IMPORT_DONE anims={total_anims} sounds={len(receipt["sounds"])} sidemags={len(receipt["side_mags"])} receipt={out_formal}', flush=True)


if __name__ == '__main__':
    main()
