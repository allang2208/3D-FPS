"""Headless UE 5.8 batch importer for Unified QJB-201 Standard Bipod Deployment Animations
across all 6 bipod-equipped weapons (QJB-201, PKM, M249, M24, SVD, SVCh).
- SHA-256 backups every existing overwritten .uasset to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BipodDeployAnimAndPhysics_20261227/Before/
- Writes all 12 60Hz AnimSequences with BC_M4Viewmodel + finalize_authored_animation
- Verifies post-save readback (frame count, play length, keyframe pos/rot accuracy)
"""
from array import array
from datetime import datetime
from pathlib import Path
import ast, hashlib, json, math, shutil, struct, zipfile
import unreal as u

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK_DIR = PRJ / "Work" / "BipodDeployAnimAndPhysics_20261227"
BEFORE_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BipodDeployAnimAndPhysics_20261227\Before")
BEFORE_DIR.mkdir(parents=True, exist_ok=True)

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
BC_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"


def read_npy_bytes(buf: bytes):
    assert buf[:6] == b"\x93NUMPY"
    major = buf[6]
    hlen = struct.unpack("<H", buf[8:10])[0] if major == 1 else struct.unpack("<I", buf[8:12])[0]
    off = 10 if major == 1 else 12
    hdr = ast.literal_eval(buf[off:off + hlen].decode("latin1").strip())
    data = buf[off + hlen:]
    descr, shape = hdr["descr"], hdr["shape"]
    if descr in ("<f4", "f4"):
        arr = array("f"); arr.frombytes(data)
    elif descr in ("<f8", "f8"):
        arr = array("d"); arr.frombytes(data)
    elif descr in ("<i4", "i4"):
        arr = array("i"); arr.frombytes(data)
    elif descr in ("<i8", "i8"):
        arr = array("q"); arr.frombytes(data)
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


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ue_to_disk_uasset(ue_path: str) -> Path:
    assert ue_path.startswith("/Game/")
    return PRJ / "Content" / (ue_path[len("/Game/"):].split(".")[0] + ".uasset")


def q_ang_deg(q1, q2) -> float:
    d = abs(q1.x * q2.x + q1.y * q2.y + q1.z * q2.z + q1.w * q2.w)
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))


def backup_existing(ue_paths: list):
    manifest_p = BEFORE_DIR / "backup_manifest.json"
    manifest = json.loads(manifest_p.read_text(encoding="utf-8")) if manifest_p.exists() else {"created_at": datetime.now().isoformat(), "files": {}}
    backed = 0
    for up in ue_paths:
        src = ue_to_disk_uasset(up)
        if not src.exists():
            continue
        rel = str(src.relative_to(PRJ)).replace("\\", "/")
        dst = BEFORE_DIR / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            backed += 1
        if rel not in manifest["files"]:
            manifest["files"][rel] = {"before_sha256": sha256_file(dst), "ue_path": up}
    manifest_p.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"BACKUP_OK newly_backed={backed} total_entries={len(manifest['files'])}", flush=True)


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


def import_one(entry: dict, bone_names: list, skel: u.Skeleton, mesh: u.SkeletalMesh, bc_asset) -> dict:
    ue_path = entry["ue_path"]
    z = load_npz_stdlib(Path(entry["file"]))
    pos_flat, pos_shape = z["pos"]
    rot_flat, _ = z["rot"]
    scl_flat, _ = z["scl"]
    fps = int(round(float(z["fps"][0][0])))
    num_keys, num_bones, _ = pos_shape
    assert num_bones == len(bone_names), f"Bone count mismatch {num_bones} vs {len(bone_names)}"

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
        existing_prime = {str(x).lower() for x in dmi.get_bone_track_names()}
        ctrl.open_bracket(f"Prime {fps}Hz {entry['name']}", False)
        try:
            ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
            ctrl.set_number_of_frames(u.FrameNumber(2), False)
            bn0 = bone_names[0]
            if bn0.lower() not in existing_prime:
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
        if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
            assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq), f"prime finalize failed: {ue_path}"

    dmi = seq.get_editor_property("data_model_interface")
    existing_tracks = {str(x).lower() for x in dmi.get_bone_track_names()}
    stride3 = num_bones * 3
    stride4 = num_bones * 4

    ctrl.open_bracket(f"Bipod201Std import {entry['name']}", False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(bone_names):
            o3 = bi * 3; o4 = bi * 4
            px0, py0, pz0 = pos_flat[o3], pos_flat[o3 + 1], pos_flat[o3 + 2]
            const_p = all(
                abs(pos_flat[k * stride3 + o3] - px0) <= 1e-6 and
                abs(pos_flat[k * stride3 + o3 + 1] - py0) <= 1e-6 and
                abs(pos_flat[k * stride3 + o3 + 2] - pz0) <= 1e-6
                for k in range(1, num_keys)
            )
            pos_list = [u.Vector(px0, py0, pz0)] * num_keys if const_p else [
                u.Vector(pos_flat[k * stride3 + o3], pos_flat[k * stride3 + o3 + 1], pos_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]
            rx0, ry0, rz0, rw0 = rot_flat[o4], rot_flat[o4 + 1], rot_flat[o4 + 2], rot_flat[o4 + 3]
            const_r = all(
                abs(rot_flat[k * stride4 + o4] - rx0) <= 1e-6 and
                abs(rot_flat[k * stride4 + o4 + 1] - ry0) <= 1e-6 and
                abs(rot_flat[k * stride4 + o4 + 2] - rz0) <= 1e-6 and
                abs(rot_flat[k * stride4 + o4 + 3] - rw0) <= 1e-6
                for k in range(1, num_keys)
            )
            rot_list = [u.Quat(rx0, ry0, rz0, rw0)] * num_keys if const_r else [
                u.Quat(rot_flat[k * stride4 + o4], rot_flat[k * stride4 + o4 + 1], rot_flat[k * stride4 + o4 + 2], rot_flat[k * stride4 + o4 + 3])
                for k in range(num_keys)
            ]
            sx0, sy0, sz0 = scl_flat[o3], scl_flat[o3 + 1], scl_flat[o3 + 2]
            const_s = all(
                abs(scl_flat[k * stride3 + o3] - sx0) <= 1e-6 and
                abs(scl_flat[k * stride3 + o3 + 1] - sy0) <= 1e-6 and
                abs(scl_flat[k * stride3 + o3 + 2] - sz0) <= 1e-6
                for k in range(1, num_keys)
            )
            scl_list = [u.Vector(sx0, sy0, sz0)] * num_keys if const_s else [
                u.Vector(scl_flat[k * stride3 + o3], scl_flat[k * stride3 + o3 + 1], scl_flat[k * stride3 + o3 + 2])
                for k in range(num_keys)
            ]
            if bn.lower() not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            assert ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False), f"set_bone_track_keys failed {ue_path} {bn}"
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        assert u.WeaponAnimationAuthoring.finalize_authored_animation(seq), f"finalize failed {ue_path}"
    EAL.set_metadata_tag(seq, "BipodDeployAnimAndPhysics_20261227", f"QJB201_Standard_6Weapon_Rollout; clip={entry['name']}")
    assert EAL.save_loaded_asset(seq, False), f"save failed {ue_path}"

    # Post-save readback gate
    dmi2 = seq.get_editor_property("data_model_interface")
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    check_bones = [b for b in ("WPN_root", "hand_l", "hand_r", "lowerarm_l", "lowerarm_r", "upperarm_l", "upperarm_r") if b in bone_names]
    check_bis = [bone_names.index(b) for b in check_bones]
    max_rot_err = 0.0
    max_pos_err = 0.0
    for s_i in (0, num_keys // 3, num_keys // 2, num_keys - 1):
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
    assert abs(len_after - expected_len) <= 0.02 and n_after == num_keys and max_rot_err <= 0.35 and max_pos_err <= 0.05, (
        f"Readback gate failed {ue_path}: len={len_after:.4f}/{expected_len:.4f} keys={n_after}/{num_keys} err=({max_rot_err:.4f}deg, {max_pos_err:.5f}cm)"
    )
    return {
        "ue_path": ue_path,
        "keys": n_after,
        "len": round(len_after, 4),
        "max_rot_err_deg": round(max_rot_err, 4),
        "max_pos_err_cm": round(max_pos_err, 5),
        "disk_sha256": sha256_file(ue_to_disk_uasset(ue_path)),
    }


def main():
    manifest = json.loads((WORK_DIR / "tracks_manifest.json").read_text(encoding="utf-8"))
    bc_asset = u.load_asset(BC_PATH)
    assert bc_asset is not None, f"Missing {BC_PATH}"

    all_paths = [c["ue_path"] for w in manifest["weapons"].values() for c in w["clips"]]
    backup_existing(all_paths)

    receipts = []
    for wkey, wdata in manifest["weapons"].items():
        mesh = u.load_asset(wdata["mesh"])
        skel = mesh.skeleton
        for clip in wdata["clips"]:
            r = import_one(clip, wdata["bone_names"], skel, mesh, bc_asset)
            r["weapon"] = wkey
            receipts.append(r)
            print(f"IMPORTED {wkey:6s} {clip['name']:10s} keys={r['keys']:2d} len={r['len']:.4f}s err=({r['max_rot_err_deg']:.4f}deg,{r['max_pos_err_cm']:.5f}cm)", flush=True)

    rec_p = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\BipodDeployAnimAndPhysics_20261227\import_receipt.json")
    rec_p.parent.mkdir(parents=True, exist_ok=True)
    rec_p.write_text(json.dumps({"imported_at": datetime.now().isoformat(), "clips": receipts}, indent=2), encoding="utf-8")
    print(f"ALL6_BIPOD_IMPORT_DONE total={len(receipts)} receipt={rec_p}", flush=True)


if __name__ == "__main__":
    main()
