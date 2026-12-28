from pathlib import Path
import sys,ast,math,struct,zipfile
from array import array
import unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
PROBE=read(SOURCE/'skeleton.json')
AT=u.AssetToolsHelpers.get_asset_tools()
EAL=u.EditorAssetLibrary
BONE_NAMES=PROBE['all_bones']
def read_npy_bytes(buf: bytes):
    assert buf[:6] == b"\x93NUMPY"
    major = buf[6]
    hlen = struct.unpack("<H", buf[8:10])[0] if major == 1 else struct.unpack("<I", buf[8:12])[0]
    off = 10 if major == 1 else 12
    hdr = ast.literal_eval(buf[off:off + hlen].decode("latin1").strip())
    data = buf[off + hlen:]
    tc = {"<f4": "f", "f4": "f", "<f8": "d", "f8": "d", "<i4": "i", "i4": "i", "<i8": "q", "i8": "q"}[hdr["descr"]]
    arr = array(tc); arr.frombytes(data)
    return arr, hdr["shape"]


def load_npz_stdlib(path: Path) -> dict:
    out = {}
    with zipfile.ZipFile(path, "r") as zf:
        for nm in zf.namelist():
            if nm.endswith(".npy"):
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
        raise ValueError("Existing sequence on another skeleton: "+ue_path)
    pkg_dir, asset_name = ue_path.rsplit("/", 1)
    fac = u.AnimSequenceFactory()
    fac.set_editor_property("target_skeleton", skel)
    seq = AT.create_asset(asset_name, pkg_dir, u.AnimSequence, fac)
    assert seq is not None, f"Failed to create AnimSequence: {ue_path}"
    return seq


def write_anim(ue_path: str, npz_path: Path, skel, mesh, bc_asset, label: str) -> dict:
    z = load_npz_stdlib(npz_path)
    pos_f, pos_sh = z["pos"]; rot_f, _ = z["rot"]; scl_f, _ = z["scl"]
    fps = int(z["fps"][0][0])
    num_keys, num_bones, _ = pos_sh
    assert num_bones == len(BONE_NAMES)

    seq = load_or_create_anim(ue_path, skel)
    seq.set_editor_property("bone_compression_settings", bc_asset)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    seq.set_editor_property("enable_root_motion", False)
    seq.set_preview_skeletal_mesh(mesh)

    ctrl = seq.get_editor_property("controller")
    dmi = seq.get_editor_property("data_model_interface")
    cur_fr = dmi.get_frame_rate()
    cur_fps = float(cur_fr.numerator) / max(1.0, float(cur_fr.denominator))

    if abs(cur_fps - float(fps)) > 0.1 or int(dmi.get_number_of_keys()) < 2:
        existing_prime = {str(x) for x in dmi.get_bone_track_names()}
        ctrl.open_bracket(f"Prime {fps}Hz {label}", False)
        try:
            ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
            ctrl.set_number_of_frames(u.FrameNumber(2), False)
            bn0 = BONE_NAMES[0]
            if bn0 not in existing_prime:
                ctrl.add_bone_curve(bn0, False)
            ctrl.set_bone_track_keys(bn0, [u.Vector(0, 0, 0)] * 3, [u.Quat(0, 0, 0, 1)] * 3, [u.Vector(100, 100, 100)] * 3, False)
        finally:
            ctrl.close_bracket(False)
        if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
            assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq)

    dmi = seq.get_editor_property("data_model_interface")
    existing = {str(x) for x in dmi.get_bone_track_names()}
    s3, s4 = num_bones * 3, num_bones * 4

    ctrl.open_bracket(f"725 import {label}", False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(BONE_NAMES):
            o3, o4 = bi * 3, bi * 4
            pl = [u.Vector(pos_f[k * s3 + o3], pos_f[k * s3 + o3 + 1], pos_f[k * s3 + o3 + 2]) for k in range(num_keys)]
            rl = [u.Quat(rot_f[k * s4 + o4], rot_f[k * s4 + o4 + 1], rot_f[k * s4 + o4 + 2], rot_f[k * s4 + o4 + 3]) for k in range(num_keys)]
            sl = [u.Vector(scl_f[k * s3 + o3], scl_f[k * s3 + o3 + 1], scl_f[k * s3 + o3 + 2]) for k in range(num_keys)]
            if bn not in existing:
                ctrl.add_bone_curve(bn, False)
            assert ctrl.set_bone_track_keys(bn, pl, rl, sl, False), f"set_bone_track_keys failed {ue_path} {bn}"
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq), f"finalize failed {ue_path}"
    EAL.set_metadata_tag(seq, "OverUnder725", f"Source=AutumnPheasant_Motion_R4; label={label}")
    assert EAL.save_loaded_asset(seq, False), f"save failed {ue_path}"


    return dict(name=label,path=ue_path,frames=num_keys,fps=fps)
mesh=u.load_asset(PROBE['mesh'])
skeleton=mesh.get_editor_property('skeleton')
bc=u.load_asset('/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel')
seqs=[]
for path in sorted(TRACKS.glob('*.npz')):
    seqs.append(write_anim(ROOT+'/Animations/A_725_'+path.stem,path,skeleton,mesh,bc,path.stem))
    print("AP725_ANIM",path.stem,flush=True)
write(SOURCE/'animations.json',seqs)
print("AP725_ANIM_SAVED",len(seqs),flush=True)
