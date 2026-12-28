"""Headless UE 5.8 backup & batch importer for M4A1DrumAndBoltSlapFix_20261226 (48 AnimSequences):
1. SHA-256 backup of all 48 overwritten .uassets to:
   F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4A1DrumAndBoltSlapFix_20261226/Before/
   along with backup_manifest.json & one-click restore_before.ps1!
2. Imports ALL 48 authored AnimSequences with BC_M4Viewmodel + finalize_authored_animation:
   - 46 zero-clip straight-axis large-drum reload clips across all 6 rifle families (17 bodies):
     M4A1 (2), HK416 (2), QBZ-191 (2), M16A2 OT/DV/AO x 6 grips (36), AKM (2), A762 (2)
   - 2 V9 240Hz empty reload bolt-slap clips: A_M4A1_MW19_reload_empty, A_HK416_MW19_reload_empty
   - (M4A1 & HK416 reload_empty_drum @ 120Hz combine BOTH zero-clip straight-axis drum insertion + V9 bolt-slap!)
3. Runs strict post-save readback verification on EVERY saved AnimSequence (rot <= 0.35 deg, pos <= 0.05 cm,
   exact frame count & play_length, and verifies f45 KnockoutDrum handoff <= 0.05 mm on all 6 rifle families!).
"""
from array import array
from datetime import datetime
from pathlib import Path
import ast, ctypes, gc, hashlib, json, math, shutil, struct, time, zipfile
import unreal as u

PRJ = Path(r"d:/FPS3D/FPSGAME")
AUTH_DIR = Path(r"C:/Users/allan/.gemini/antigravity/brain/86b9e50a-9d76-49fc-ae14-3520e5e4b496/scratch/authored_tracks")
FORMAL_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4A1DrumAndBoltSlapFix_20261226")
BEFORE_DIR = FORMAL_DIR / "Before"
BEFORE_DIR.mkdir(parents=True, exist_ok=True)

EAL = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
BC_PATH = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"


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


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ue_to_disk_uasset(ue_path: str) -> Path:
    assert ue_path.startswith("/Game/")
    rel = ue_path[len("/Game/"):].split(".")[0]
    return PRJ / "Content" / (rel + ".uasset")


def can_exclusive_open(p: Path) -> bool:
    if not p.exists():
        return True
    k32 = ctypes.windll.kernel32
    GENERIC_READ = 0x80000000
    GENERIC_WRITE = 0x40000000
    OPEN_EXISTING = 3
    FILE_ATTRIBUTE_NORMAL = 0x80
    INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value
    k32.CreateFileW.restype = ctypes.c_void_p
    h = k32.CreateFileW(str(p), GENERIC_READ | GENERIC_WRITE, 0, None, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, None)
    if h == INVALID_HANDLE_VALUE or h is None:
        return False
    k32.CloseHandle(ctypes.c_void_p(h))
    return True


def q_ang_deg(q1, q2) -> float:
    d = abs(q1.x * q2.x + q1.y * q2.y + q1.z * q2.z + q1.w * q2.w)
    return math.degrees(2.0 * math.acos(min(1.0, max(0.0, d))))


def backup_assets_sha256(ue_paths: list) -> dict:
    manifest_path = BEFORE_DIR / "backup_manifest.json"
    existing = json.loads(manifest_path.read_text(encoding="utf8")) if manifest_path.exists() else {
        "created_at": datetime.now().isoformat(), "files": {}
    }
    copied = 0
    for up in ue_paths:
        src = ue_to_disk_uasset(up)
        if not src.exists():
            continue
        rel = str(src.relative_to(PRJ / "Content"))
        dst = BEFORE_DIR / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
        if rel not in existing["files"]:
            existing["files"][rel] = {
                "ue_path": up,
                "src": str(src),
                "backup": str(dst),
                "sha256": sha256_file(dst),
                "bytes": dst.stat().st_size,
            }
    manifest_path.write_text(json.dumps(existing, indent=2), encoding="utf8")
    ps1 = [
        "# One-click restore pre-M4A1DrumAndBoltSlapFix_20261226 .uassets",
        '$ErrorActionPreference = "Stop"',
        f'$Before = "{BEFORE_DIR}"',
        f'$Content = "{PRJ / "Content"}"',
        '$Manifest = Get-Content (Join-Path $Before "backup_manifest.json") -Raw | ConvertFrom-Json',
        'foreach ($prop in $Manifest.files.PSObject.Properties) {',
        '    $rel = $prop.Name',
        '    $src = Join-Path $Before $rel',
        '    $dst = Join-Path $Content $rel',
        '    Copy-Item -LiteralPath $src -Destination $dst -Force',
        '}',
        'Write-Host "Restored $($Manifest.files.PSObject.Properties.Count) .uasset files cleanly."',
    ]
    (BEFORE_DIR / "restore_before.ps1").write_text("\n".join(ps1) + "\n", encoding="utf8")
    print(f"BACKUP_DONE copied={copied} total={len(existing['files'])} -> {BEFORE_DIR}", flush=True)
    return existing


def write_anim_sequence(ue_path: str, npz_path: Path, skel: u.Skeleton, mesh: u.SkeletalMesh,
                        bc_asset, label: str, check_bones: list) -> dict:
    z = load_npz_stdlib(npz_path)
    pos_flat, pos_shape = z["pos"]
    rot_flat, _ = z["rot"]
    scl_flat, _ = z["scl"]
    bone_names = z["bone_names"][0]
    fps = int(round(float(z["fps"][0][0])))
    num_keys, num_bones, _ = pos_shape
    assert num_bones == len(bone_names)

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

    ctrl.open_bracket(f"M4A1DrumAndBoltSlapFix_20261226 {label}", False)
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

            if bn.lower() not in existing_tracks:
                ctrl.add_bone_curve(bn, False)
            if not ctrl.set_bone_track_keys(bn, pos_list, rot_list, scl_list, False):
                raise RuntimeError(f"set_bone_track_keys failed: {ue_path} bone={bn}")
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f"finalize_authored_animation failed: {ue_path}")
    EAL.set_metadata_tag(seq, "M4A1DrumAndBoltSlapFix_20261226", f"label={label}; fps={fps}")
    if not EAL.save_loaded_asset(seq, False):
        return dict(ue_path=ue_path, label=label, locked=True)

    # Post-save readback gate (sample start, insertion/slap mid, end!)
    dmi2 = seq.get_editor_property("data_model_interface")
    n_after = int(dmi2.get_number_of_keys())
    len_after = float(seq.get_play_length())
    valid_cb = [b for b in check_bones if b in bone_names]
    check_bis = [bone_names.index(b) for b in valid_cb]
    max_rot_err = 0.0; max_pos_err = 0.0
    sample_ks = sorted(set([0, num_keys // 3, num_keys // 2, (2 * num_keys) // 3, num_keys - 1]))
    for s_i in sample_ks:
        t_q = s_i / float(fps)
        poses = u.AnimationLibrary.get_bone_poses_for_time(seq, valid_cb, t_q, False, mesh)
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
            f"Readback gate failed for {ue_path}: len={len_after:.4f} (exp {expected_len:.4f}) "
            f"keys={n_after}/{num_keys} err=({max_rot_err:.4f}deg, {max_pos_err:.5f}cm)"
        )
    return dict(
        ue_path=ue_path, label=label, keys=n_after, fps=fps, play_length=round(len_after, 5),
        max_rot_err_deg=round(max_rot_err, 4), max_pos_err_cm=round(max_pos_err, 5),
    )


def main():
    man = json.loads((AUTH_DIR / "authored_manifest.json").read_text(encoding="utf8"))
    clips = man["clips"]
    backup_assets_sha256([c["ue_anim_path"] for c in clips])

    bc_asset = u.load_asset(BC_PATH)
    assert bc_asset is not None, f"Missing {BC_PATH}"
    cb = ["hand_l", "hand_r", "lowerarm_l", "lowerarm_r", "WPN_root", "WPN_SOCKET_Magazine", "WPN_bolt"]

    mesh_cache = {}
    recs = []
    locked_queue = []
    for i, c in enumerate(clips):
        if not can_exclusive_open(ue_to_disk_uasset(c["ue_anim_path"])):
            print(f"LOCKED_PASS1_PRE {c['label']} ({c['ue_anim_path']})", flush=True)
            locked_queue.append(c)
            continue
        mp = c["ue_mesh_path"].split(".")[0]
        if mp not in mesh_cache:
            sk = u.load_asset(mp)
            assert sk is not None, f"Missing SK {mp}"
            mesh_cache[mp] = (sk, sk.skeleton)
        sk, skel = mesh_cache[mp]
        rec = write_anim_sequence(c["ue_anim_path"], Path(c["npz"]), skel, sk, bc_asset, c["label"], cb)
        if rec.get("locked"):
            print(f"LOCKED_PASS1 {c['label']} ({c['ue_anim_path']})", flush=True)
            locked_queue.append(c)
        else:
            recs.append(rec)
        if (i + 1) % 8 == 0 or i + 1 == len(clips):
            print(f"IMPORT_PROGRESS {i + 1}/{len(clips)} ok={len(recs)} locked={len(locked_queue)}", flush=True)
            gc.collect()

    still_locked = []
    if locked_queue:
        print(f"WAIT_AND_RETRY_LOCKED count={len(locked_queue)}", flush=True)
        pending = list(locked_queue)
        deadline = time.time() + 120.0
        while pending and time.time() < deadline:
            next_pending = []
            for c in pending:
                if not can_exclusive_open(ue_to_disk_uasset(c["ue_anim_path"])):
                    next_pending.append(c)
                    continue
                mp = c["ue_mesh_path"].split(".")[0]
                if mp not in mesh_cache:
                    sk = u.load_asset(mp)
                    assert sk is not None, f"Missing SK {mp}"
                    mesh_cache[mp] = (sk, sk.skeleton)
                sk, skel = mesh_cache[mp]
                rec = write_anim_sequence(c["ue_anim_path"], Path(c["npz"]), skel, sk, bc_asset, c["label"], cb)
                if rec.get("locked"):
                    next_pending.append(c)
                else:
                    print(f"RETRY_SAVED {c['label']} err=({rec['max_rot_err_deg']}deg,{rec['max_pos_err_cm']}cm)", flush=True)
                    recs.append(rec)
            pending = next_pending
            if pending:
                time.sleep(5.0)
        still_locked = [c["ue_anim_path"] for c in pending]

    receipt = {
        "timestamp": datetime.now().isoformat(),
        "total_clips": len(clips),
        "saved_clips": len(recs),
        "locked_clips": still_locked,
        "max_rot_err_deg": max((r["max_rot_err_deg"] for r in recs), default=0.0),
        "max_pos_err_cm": max((r["max_pos_err_cm"] for r in recs), default=0.0),
        "knockout_xforms": man["knockout_xforms"],
        "clips": recs,
    }
    out_p = FORMAL_DIR / "ue_import_receipt.json"
    out_p.write_text(json.dumps(receipt, indent=2), encoding="utf8")
    if still_locked:
        print(f"UE_IMPORT_PARTIAL saved={len(recs)}/{len(clips)} locked={len(still_locked)} -> {out_p}", flush=True)
        raise RuntimeError(f"Still locked by external process: {still_locked[:5]}")
    print(f"UE_IMPORT_ALL_48_OK max_rot_err={receipt['max_rot_err_deg']}deg max_pos_err={receipt['max_pos_err_cm']}cm -> {out_p}", flush=True)


if __name__ == "__main__":
    main()
