"""Save new, versioned ASH-12 AnimSequences. Never replace another package."""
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

PRJ = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
TOOL_DIR = PRJ / 'Tools/ASH12_Oden_Game_20261218'
WORK_DIR = PRJ / 'Work' / TOOL_DIR.name

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
BC_PATH = '/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel'

def q_ang_deg(q1, q2) -> float:
    d = abs(q1.x * q2.x + q1.y * q2.y + q1.z * q2.z + q1.w * q2.w)
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))

def load_or_create_anim(ue_path: str, skel: u.Skeleton) -> u.AnimSequence:
    if EAL.does_asset_exist(ue_path):
        raise RuntimeError("Refusing to overwrite "+ue_path)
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
    existing_tracks = {str(x).casefold() for x in dmi.get_bone_track_names()}
    stride3 = num_bones * 3
    stride4 = num_bones * 4

    ctrl.open_bracket(f'ASH12_Oden_R1 import {label}', False)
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

            if bn.casefold() not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            if not ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False):
                raise RuntimeError(f'set_bone_track_keys failed: {ue_path} bone={bn}')
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, 'WeaponAnimationAuthoring') and hasattr(u.WeaponAnimationAuthoring, 'finalize_authored_animation'):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f'finalize_authored_animation failed: {ue_path}')
    EAL.set_metadata_tag(seq, 'ASH12_Oden_R1', f'Source=ASH12_Oden_20261218_R1; label={label}')
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f'save_loaded_asset failed: {ue_path}')

    dmi2 = seq.get_editor_property('data_model_interface')
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    return dict(path=ue_path,keys=n_after,seconds=len_after)

def import_sounds(audio_manifest: dict) -> list:
    folder = '/Game/Weapons/ASH12/Oden_R1/Audio'
    tasks = []
    for s in audio_manifest['sounds']:
        t = u.AssetImportTask()
        t.filename = s['wav']
        t.destination_path = folder
        t.destination_name = s['asset_name']
        t.automated = True
        t.replace_existing = False
        t.replace_existing_settings = False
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
        EAL.set_metadata_tag(sw, 'ASH12_Oden_R1', f'pkg={s["package"]}; src={s["source_file"]}')
        if not EAL.save_loaded_asset(sw, False):
            raise RuntimeError(f'Failed to save SoundWave: {ue_path}')
        dur = float(sw.get_editor_property('duration'))
        results.append(dict(ue_path=ue_path, duration=round(dur, 4), key=s['key']))
    print(f'ODEN_SOUNDS count={len(results)} -> {folder}', flush=True)
    return results


def main():
    if PRJ.name!='FPSGAME' or not (WORK_DIR/'catalog.json').exists():raise RuntimeError('Wrong UE host')
    ed=u.get_editor_subsystem(u.UnrealEditorSubsystem)
    if ed and ed.get_game_world():raise RuntimeError("PIE active")
    assets=json.loads((WORK_DIR/'catalog.json').read_text('utf8'))
    bc=u.load_asset(BC_PATH)
    if not bc:raise RuntimeError(BC_PATH)
    receipt=WORK_DIR/'installed.json'
    saved=json.loads(receipt.read_text('utf8')) if receipt.exists() else {}
    # Short, resumable batches in a shared editor. Each destination is new.
    pending=[]
    for v,bank in assets.items():
        for k in bank['clips']:
            path=f'/Game/Weapons/ASH12/Oden_R1/{v}/A_ASH12_{v}_{k}'
            if path not in saved:
                pending.append((v,k,path))
    if not pending:
        audio=json.loads((WORK_DIR/'audio.json').read_text('utf8'))
        audio['sounds']=[r for r in audio['sounds'] if r['ue_path'] not in saved]
        if any(EAL.does_asset_exist(r['ue_path']) for r in audio['sounds']):raise RuntimeError('Existing sound at target')
        if audio['sounds']:
            for r in import_sounds(audio):saved[r['ue_path']]=r
            receipt.write_text(json.dumps(saved,indent=1),'utf8')
        print('ODEN_COMPLETE',len(saved))
        return
    for v,k,path in pending[:28]:
        bank=assets[v]
        mesh=u.load_asset(bank['mesh'])
        saved[path]=write_anim_sequence(path,WORK_DIR/'Tracks'/v/(k+'.npz'),bank['bones'],mesh.skeleton,mesh,bc,v+'_'+k)
        receipt.write_text(json.dumps(saved,indent=1),'utf8')
    print('ODEN_BATCH',len(saved),path)
main()
