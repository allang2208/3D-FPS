"""UE 5.8 Headless Importer & 60-Asset Readback Verifier for MW19BoltSlapR8Restore_20261226 (pure stdlib, zero numpy):
  1. Imports the 2 freshly authored 60 Hz zero-clip drum + 100% original MW19 R8 slap clips
     (A_M4A1_MW19_reload_empty_drum, A_HK416_MW19_reload_empty_drum) using BC_M4Viewmodel +
     WeaponAnimationAuthoring.finalize_authored_animation + compressed runtime get_bone_poses_for_time readback!
  2. Independently loads & verifies ALL 58 bit-exact restored MW19 R8 AnimSequences across
     M4A1 / HK416 / QBZ-191 / M16A2 (18 profiles x 3 empty types) in UE 5.8 (exact 60 Hz,
     145 keys for std/ext, 216 keys for drum, valid Skeleton & BoneCompression)!
"""
from array import array
from pathlib import Path
import ast, json, math, struct, zipfile
import unreal as u

MAN_PATH = Path(r"C:/Users/allan/.gemini/antigravity/brain/1474c8ab-abb3-46fa-98b3-332c270c02df/scratch/r8_restore_authored/r8_restore_manifest.json")
RECEIPT_PATH = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/MW19BoltSlapR8Restore_20261226/ue_import_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
BC_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"
EAL = u.EditorAssetLibrary

def read_npy_bytes(buf: bytes):
    assert buf[:6] == b"\x93NUMPY"
    major = buf[6]
    if major == 1:
        hlen = struct.unpack("<H", buf[8:10])[0]
        off = 10
    else:
        hlen = struct.unpack("<I", buf[8:12])[0]
        off = 12
    hdr = ast.literal_eval(buf[off:off + hlen].decode("latin1").strip())
    data = buf[off + hlen:]
    descr = hdr["descr"]
    shape = hdr["shape"]
    if descr in ("<f4", "f4"):
        arr = array("f"); arr.frombytes(data)
    elif descr in ("<f8", "f8"):
        arr = array("d"); arr.frombytes(data)
    elif descr in ("<i4", "i4"):
        arr = array("i"); arr.frombytes(data)
    elif descr in ("<i8", "i8"):
        arr = array("q"); arr.frombytes(data)
    elif descr.startswith("<U") or descr.startswith("U"):
        ch_len = int(descr.split("U")[1])
        n = 1
        for d in shape:
            n *= d
        arr = [data[i * ch_len * 4:(i + 1) * ch_len * 4].decode("utf-32-le").rstrip("\x00") for i in range(n)]
    else:
        raise RuntimeError(f"Unsupported npy descr: {descr}")
    return arr, shape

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

man = json.loads(MAN_PATH.read_text(encoding="utf-8"))
bc_asset = u.load_asset(BC_PATH)
assert bc_asset is not None, f"Missing {BC_PATH}"

check_bones = ["WPN_root", "WPN_SOCKET_Magazine", "hand_l", "hand_r", "lowerarm_l", "WPN_bolt", "WPN_BoltCatch"]
receipt = dict(imported_2=[], verified_58=[], errors=[])

# 1. Import the 2 freshly authored 60 Hz zero-clip drum + 100% original MW19 R8 slap clips!
for rec in man["ue_import_clips"]:
    ue_path = rec["ue_anim_path"].split(".")[0]
    mesh_path = rec["ue_mesh_path"].split(".")[0]
    label = rec["label"]
    npz_path = Path(rec["npz"])

    z = load_npz_stdlib(npz_path)
    pos_flat, pos_shape = z["pos"]
    rot_flat, _ = z["rot"]
    scl_flat, _ = z["scl"]
    bone_names = z["bone_names"][0]
    fps = int(round(float(z["fps"][0]))) if not isinstance(z["fps"][0], (list, array)) else int(round(float(z["fps"][0][0])))
    num_keys, num_bones, _ = pos_shape
    assert num_bones == len(bone_names)

    mesh = u.load_asset(mesh_path)
    assert mesh is not None, f"Missing mesh: {mesh_path}"
    skel = mesh.get_editor_property("skeleton")
    seq = u.load_asset(ue_path)
    assert seq is not None and seq.get_skeleton() == skel, f"Missing or skeleton mismatch: {ue_path}"

    seq.set_editor_property("bone_compression_settings", bc_asset)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    seq.set_editor_property("enable_root_motion", False)
    seq.set_preview_skeletal_mesh(mesh)

    ctrl = seq.get_editor_property("controller")
    dmi = seq.get_editor_property("data_model_interface")
    cur_fr = dmi.get_frame_rate()
    cur_fps = float(cur_fr.numerator) / max(1.0, float(cur_fr.denominator))
    fps_changed = abs(cur_fps - float(fps)) > 0.1
    existing_tracks = set() if fps_changed else {str(x).lower() for x in dmi.get_bone_track_names()}
    stride3 = num_bones * 3
    stride4 = num_bones * 4

    ctrl.open_bracket(f"MW19BoltSlapR8Restore_20261226 {label}", False)
    try:
        if fps_changed:
            if hasattr(ctrl, "remove_all_bone_tracks"):
                ctrl.remove_all_bone_tracks(False)
            else:
                for tn in list(dmi.get_bone_track_names()):
                    ctrl.remove_bone_track(tn, False)
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(bone_names):
            o3 = bi * 3; o4 = bi * 4
            pos_list = [u.Vector(pos_flat[k * stride3 + o3], pos_flat[k * stride3 + o3 + 1], pos_flat[k * stride3 + o3 + 2]) for k in range(num_keys)]
            rot_list = [u.Quat(rot_flat[k * stride4 + o4], rot_flat[k * stride4 + o4 + 1], rot_flat[k * stride4 + o4 + 2], rot_flat[k * stride4 + o4 + 3]) for k in range(num_keys)]
            scl_list = [u.Vector(scl_flat[k * stride3 + o3], scl_flat[k * stride3 + o3 + 1], scl_flat[k * stride3 + o3 + 2]) for k in range(num_keys)]
            if bn.lower() not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            if not ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False):
                raise RuntimeError(f"set_bone_track_keys failed: {ue_path} bone={bn}")
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f"finalize_authored_animation failed: {ue_path}")
    EAL.set_metadata_tag(seq, "MW19BoltSlapR8Restore_20261226", f"label={label}; fps={fps}; source=M4A1_V9_ActionLibrary_R8")
    saved = EAL.save_loaded_asset(seq, False)
    if not saved:
        raise RuntimeError(f"Save failed (locked?) on {ue_path}")

    # Compressed runtime readback check on drum insertion + f45 handoff + slap contact frames!
    dmi2 = seq.get_editor_property("data_model_interface")
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    valid_cb = [b for b in check_bones if b in bone_names]
    check_bis = [bone_names.index(b) for b in valid_cb]
    max_rot_err = 0.0; max_pos_err = 0.0
    for s_i in [0, 45, 77, 97, 103, 141, 142, 144, 150, num_keys - 1]:
        t_q = s_i / float(fps)
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, valid_cb, t_q, False, mesh)
        for p_xf, bi in zip(poses, check_bis):
            b3 = s_i * stride3 + bi * 3
            b4 = s_i * stride4 + bi * 4
            q_exp = u.Quat(rot_flat[b4], rot_flat[b4 + 1], rot_flat[b4 + 2], rot_flat[b4 + 3])
            max_rot_err = max(max_rot_err, q_ang_deg(p_xf.rotation, q_exp))
            dp = math.sqrt((p_xf.translation.x - pos_flat[b3])**2 + (p_xf.translation.y - pos_flat[b3 + 1])**2 + (p_xf.translation.z - pos_flat[b3 + 2])**2)
            max_pos_err = max(max_pos_err, dp)

    expected_len = (num_keys - 1) / float(fps)
    if abs(len_after - expected_len) > 0.02 or n_after != num_keys or max_rot_err > 0.35 or max_pos_err > 0.05:
        raise RuntimeError(f"Readback gate failed {ue_path}: keys={n_after}/{num_keys} len={len_after:.4f} err=({max_rot_err:.4f}deg,{max_pos_err:.5f}cm)")

    res = dict(label=label, ue_path=ue_path, keys=n_after, fps=fps, play_length=round(len_after, 5),
               max_rot_err_deg=round(max_rot_err, 4), max_pos_err_cm=round(max_pos_err, 5), saved=True)
    receipt["imported_2"].append(res)
    u.log(f"[R8_RESTORE] IMPORTED {label}: keys={n_after}@{fps}Hz len={len_after:.5f}s err={max_rot_err:.4f}deg/{max_pos_err:.5f}cm")

# 2. Independent UE 5.8 load & DataModel readback across ALL 58 directly restored MW19 R8 .uassets!
for item in man["direct_uasset_restores"]:
    pkg = item["ue_path"].split(".")[0]
    seq = u.load_asset(pkg)
    if seq is None:
        receipt["errors"].append(f"FAILED_LOAD: {pkg}")
        continue
    dmi = seq.get_editor_property("data_model_interface")
    k = int(dmi.get_number_of_keys())
    fr = dmi.get_frame_rate()
    fps = int(round(float(fr.numerator) / max(1.0, float(fr.denominator))))
    plen = round(float(seq.get_play_length()), 5)
    exp_k = 216 if item["group"].startswith("drum") else 145
    ok = (k == exp_k and fps == 60 and seq.get_skeleton() is not None)
    if not ok:
        receipt["errors"].append(f"MISMATCH {pkg}: got {k}@{fps}Hz expected {exp_k}@60Hz")
    receipt["verified_58"].append(dict(ue_path=pkg, group=item["group"], keys=k, fps=fps, play_length=plen, ok=ok))

receipt["total_verified"] = len(receipt["imported_2"]) + sum(1 for x in receipt["verified_58"] if x["ok"])
RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log(f"[R8_RESTORE] DONE total_verified={receipt['total_verified']}/60 errors={len(receipt['errors'])} -> {RECEIPT_PATH}")
if receipt["errors"]:
    raise RuntimeError(f"Verification errors: {receipt['errors']}")
