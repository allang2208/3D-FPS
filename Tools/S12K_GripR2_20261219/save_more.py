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
WORK_DIR=Path(os.environ['S12K_WORK'])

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
            prime=max(2,fps//30)
            ctrl.set_number_of_frames(u.FrameNumber(prime), False)
            bn0 = bone_names[0]
            if bn0 not in existing_prime:
                ctrl.add_bone_curve(bn0, False)
            ctrl.set_bone_track_keys(
                bn0,
                [u.Vector(0.0, 0.0, 0.0)] * (prime+1),
                [u.Quat(0.0, 0.0, 0.0, 1.0)] * (prime+1),
                [u.Vector(1.0, 1.0, 1.0)] * (prime+1),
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

    ctrl.open_bracket(f'S12K_AKM_R2 import {label}', False)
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
    EAL.set_metadata_tag(seq, 'S12K_AKM_R2', f'Source=S12K_AKM_R2; label={label}')
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f'save_loaded_asset failed: {ue_path}')

    dmi2 = seq.get_editor_property('data_model_interface')
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    return dict(path=ue_path,keys=n_after,seconds=len_after)


if PRJ.name!='Native' or not (PRJ/'FPSGAME.uproject').exists():raise RuntimeError('Wrong staging project')
catalog=json.loads((WORK_DIR/'additional.json').read_text('utf8'))
if not hasattr(u,'WeaponAnimationAuthoring'):raise RuntimeError('Need native 60 Hz animation finalizer')
receipt=WORK_DIR/'detail_final_saved.json'
saved=json.loads(receipt.read_text('utf8')) if receipt.exists() else {}
bc=u.load_asset(BC_PATH)
for group,bank in catalog.items():
    mesh=u.load_asset(bank['mesh'])
    if not mesh or not bc:raise RuntimeError(group)
    for item in bank['clips']:
        path=item['path']
        if path in saved:
            if saved[path]['source']!=item['sha256']:raise RuntimeError('Track changed '+path)
            continue
        if not path.startswith('/Game/Weapons/Saiga12K/AKM_R2/'):raise RuntimeError(path)
        record=write_anim_sequence(path,WORK_DIR/item['file'],bank['bones'],mesh.skeleton,mesh,bc,group+'_'+item['key'])
        record['source']=item['sha256']
        saved[path]=record
        temp=receipt.with_suffix('.tmp')
        temp.write_text(json.dumps(saved,separators=(',',':')),'utf8')
        temp.replace(receipt)
    print('S12K_SAVED',group,len(saved))
    gc.collect()
    u.SystemLibrary.collect_garbage()
