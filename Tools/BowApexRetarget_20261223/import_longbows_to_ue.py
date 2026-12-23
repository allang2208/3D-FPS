"""Headless UE 5.8 batch importer for retargeted Apex Bocek animations on bow_dark & bow_woodsteel:
- 27 x 60Hz AnimSequences -> /Game/Weapons/BowApexRetarget_20261223/Dark/A_DarkApex_*
- 27 x 60Hz AnimSequences -> /Game/Weapons/BowApexRetarget_20261223/WoodSteel/A_WoodSteelApex_*
All share SK_FrontierBow_Apex_Manny_Skeleton (93 bones) + BC_M4Viewmodel + WeaponAnimationAuthoring::finalize_authored_animation.
Full post-save readback gate: max_rot <= 0.35 deg, max_pos <= 0.05 m.
Writes formal receipt to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BowApexRetarget_20261223/ue_import_receipt.json.
"""
from array import array
from datetime import datetime
from pathlib import Path
import ast, json, math, os, struct, zipfile
import unreal as u

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/BowApexRetarget_20261223"
RECEIPT_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BowApexRetarget_20261223\ue_import_receipt.json")

MESH_PATH = "/Game/Weapons/FrontierBow_Apex_20261222/SK_FrontierBow_Apex_Manny"
BC_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()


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
        EAL.delete_asset(ue_path)
    pkg_dir, asset_name = ue_path.rsplit("/", 1)
    fac = u.AnimSequenceFactory()
    fac.set_editor_property("target_skeleton", skel)
    seq = AT.create_asset(asset_name, pkg_dir, u.AnimSequence, fac)
    assert seq is not None, f"Failed to create {ue_path}"
    return seq


def write_anim_sequence(ue_path: str, npz_path: Path, bone_names: list, skel: u.Skeleton, mesh: u.SkeletalMesh, bc_asset, tag_val: str) -> dict:
    z = load_npz_stdlib(npz_path)
    pos_flat, pos_shape = z["pos"]
    rot_flat, _ = z["rot"]
    scl_flat, _ = z["scl"]
    fps = int(z["fps"][0][0])
    num_keys, num_bones, _ = pos_shape
    assert num_bones == len(bone_names)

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
        ctrl.open_bracket(f"Prime {fps}Hz {tag_val}", False)
        try:
            ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
            ctrl.set_number_of_frames(u.FrameNumber(2), False)
            bn0 = bone_names[0]
            if bn0 not in existing_prime:
                ctrl.add_bone_curve(bn0, False)
            ctrl.set_bone_track_keys(bn0, [u.Vector(0, 0, 0)] * 3, [u.Quat(0, 0, 0, 1)] * 3, [u.Vector(100, 100, 100)] * 3, False)
        finally:
            ctrl.close_bracket(False)
        if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
            assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq)

    dmi = seq.get_editor_property("data_model_interface")
    existing_tracks = {str(x) for x in dmi.get_bone_track_names()}
    stride3 = num_bones * 3
    stride4 = num_bones * 4

    ctrl.open_bracket(f"BowApexRetarget import {tag_val}", False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(bone_names):
            o3 = bi * 3; o4 = bi * 4
            px0, py0, pz0 = pos_flat[o3], pos_flat[o3 + 1], pos_flat[o3 + 2]
            const_p = all(abs(pos_flat[k * stride3 + o3] - px0) <= 1e-6 and abs(pos_flat[k * stride3 + o3 + 1] - py0) <= 1e-6 and abs(pos_flat[k * stride3 + o3 + 2] - pz0) <= 1e-6 for k in range(1, num_keys))
            pos_list = [u.Vector(px0, py0, pz0)] * num_keys if const_p else [u.Vector(pos_flat[k * stride3 + o3], pos_flat[k * stride3 + o3 + 1], pos_flat[k * stride3 + o3 + 2]) for k in range(num_keys)]

            rx0, ry0, rz0, rw0 = rot_flat[o4], rot_flat[o4 + 1], rot_flat[o4 + 2], rot_flat[o4 + 3]
            const_r = all(abs(rot_flat[k * stride4 + o4] - rx0) <= 1e-6 and abs(rot_flat[k * stride4 + o4 + 1] - ry0) <= 1e-6 and abs(rot_flat[k * stride4 + o4 + 2] - rz0) <= 1e-6 and abs(rot_flat[k * stride4 + o4 + 3] - rw0) <= 1e-6 for k in range(1, num_keys))
            rot_list = [u.Quat(rx0, ry0, rz0, rw0)] * num_keys if const_r else [u.Quat(rot_flat[k * stride4 + o4], rot_flat[k * stride4 + o4 + 1], rot_flat[k * stride4 + o4 + 2], rot_flat[k * stride4 + o4 + 3]) for k in range(num_keys)]

            sx0, sy0, sz0 = scl_flat[o3], scl_flat[o3 + 1], scl_flat[o3 + 2]
            const_s = all(abs(scl_flat[k * stride3 + o3] - sx0) <= 1e-6 and abs(scl_flat[k * stride3 + o3 + 1] - sy0) <= 1e-6 and abs(scl_flat[k * stride3 + o3 + 2] - sz0) <= 1e-6 for k in range(1, num_keys))
            scl_list = [u.Vector(sx0, sy0, sz0)] * num_keys if const_s else [u.Vector(scl_flat[k * stride3 + o3], scl_flat[k * stride3 + o3 + 1], scl_flat[k * stride3 + o3 + 2]) for k in range(num_keys)]

            if bn not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            assert ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False), f"set_bone_track_keys failed {tag_val}:{bn}"
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq), f"finalize failed: {ue_path}"
    EAL.set_metadata_tag(seq, "BowApexRetarget_20261223", tag_val)
    assert EAL.save_loaded_asset(seq, False), f"save failed: {ue_path}"

    dmi2 = seq.get_editor_property("data_model_interface")
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    check_bones = ["SK_M4_Infima", "hand_l", "hand_r", "lowerarm_l", "lowerarm_r", "bow_grip", "bow_nock"]
    check_bis = [bone_names.index(b) for b in check_bones]
    max_rot, max_pos = 0.0, 0.0
    for s_i in (0, num_keys // 2, num_keys - 1):
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, check_bones, s_i / float(fps), False, mesh)
        for p_xf, bi in zip(poses, check_bis):
            b3 = s_i * stride3 + bi * 3; b4 = s_i * stride4 + bi * 4
            max_rot = max(max_rot, q_ang_deg(p_xf.rotation, u.Quat(rot_flat[b4], rot_flat[b4 + 1], rot_flat[b4 + 2], rot_flat[b4 + 3])))
            max_pos = max(max_pos, math.sqrt((p_xf.translation.x - pos_flat[b3]) ** 2 + (p_xf.translation.y - pos_flat[b3 + 1]) ** 2 + (p_xf.translation.z - pos_flat[b3 + 2]) ** 2))
    exp_len = (num_keys - 1) / float(fps)
    assert abs(len_after - exp_len) <= 0.02 and n_after == num_keys and max_rot <= 0.35 and max_pos <= 0.05, (
        f"Readback gate failed {ue_path}: len={len_after:.4f}/{exp_len:.4f} keys={n_after}/{num_keys} err=({max_rot:.4f}deg,{max_pos:.5f}m)"
    )
    return dict(ue_path=ue_path, keys=n_after, play_length=round(len_after, 5), max_rot_deg=round(max_rot, 4), max_pos_m=round(max_pos, 5))


def main():
    mesh = u.load_asset(MESH_PATH)
    assert mesh is not None, f"Missing mesh {MESH_PATH}"
    skel = mesh.get_editor_property("skeleton")
    bc = u.load_asset(BC_PATH)
    assert skel is not None and bc is not None

    manifest = json.loads((WORK / "retarget_manifest.json").read_text(encoding="utf8"))
    bone_names = manifest["bones"]
    only_bows_env = os.environ.get("BOW_RETARGET_ONLY", "").strip()
    only_bows = {b.strip() for b in only_bows_env.split(",") if b.strip()} if only_bows_env else None

    receipt_bows = {}
    all_rot, all_pos = [], []
    total_anims = 0

    for bow_key, bdata in manifest["bows"].items():
        if only_bows and bow_key not in only_bows:
            continue
        ue_dir = bdata["ue_dir"]
        prefix = bdata["anim_prefix"]
        anims_res = []
        for c in bdata["clips"]:
            role = c["role"]
            ue_path = f"{ue_dir}/{prefix}{role}"
            res = write_anim_sequence(ue_path, Path(c["npz"]), bone_names, skel, mesh, bc, f"{bdata['definition']}:{role}")
            res["role"] = role
            anims_res.append(res)
            all_rot.append(res["max_rot_deg"])
            all_pos.append(res["max_pos_m"])
            total_anims += 1
            print(f"ANIM_OK  [{bow_key:9s}] {role:12s} keys={res['keys']:3d} len={res['play_length']:6.3f}s rot={res['max_rot_deg']:.4f}deg pos={res['max_pos_m']:.5f}m", flush=True)
        receipt_bows[bow_key] = dict(
            definition=bdata["definition"],
            ue_dir=ue_dir,
            count=len(anims_res),
            max_rot_err_deg=max(r["max_rot_deg"] for r in anims_res),
            max_pos_err_m=max(r["max_pos_m"] for r in anims_res),
            animations=anims_res,
        )

    receipt = dict(
        timestamp=datetime.now().isoformat(),
        package_root="/Game/Weapons/BowApexRetarget_20261223",
        shared_mesh=MESH_PATH,
        shared_skeleton=skel.get_path_name(),
        total_animations=total_anims,
        max_rot_err_deg=max(all_rot) if all_rot else 0.0,
        max_pos_err_m=max(all_pos) if all_pos else 0.0,
        bows=receipt_bows,
    )
    RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(f"UE_LONGBOW_IMPORT_ALL_OK total={total_anims} max_rot={receipt['max_rot_err_deg']:.4f}deg -> {RECEIPT_OUT}", flush=True)


if __name__ == "__main__":
    main()
