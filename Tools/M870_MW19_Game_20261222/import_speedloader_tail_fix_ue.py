"""Import fixed M870 MW19 Speedloader R6 tracks (`A_M870_MW19_loader_normal`, `A_M870_MW19_loader_empty`)
and fix `clavicle_l` axial roll parity on `A_M870_MW19_grip_vertical` (preserving `upperarm_l`..fingertips
component-space pose to 0.0000 cm / 0.0000 deg).

Works both inside a running UE 5.8 Editor (via `Tools/AssetPipeline/mcp_call_codex.ps1 -PythonScript`)
and headlessly via `UnrealEditor-Cmd.exe FPSGAME.uproject -ExecutePythonScript=...` when the editor is closed.
"""
from array import array
from pathlib import Path
import ast, json, math, struct, zipfile
import unreal as u

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK_UP = PRJ / "Work" / "M870_MW19_Game_20261222" / "PlanB_Upgrade"
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221")
BACKUP_DIR = SRC_ROOT / "Backup_SpeedloaderTailFix_20261226"
PROBE = json.loads((SRC_ROOT / "MannyRig" / "ue_m870_manny_probe.json").read_text(encoding="utf8"))

EAL = u.EditorAssetLibrary
SK_MANNY = u.load_asset("/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny")
SKEL_MANNY = u.load_asset("/Game/Weapons/M870_MW19_20261222/SK_M870_MW19_Manny_Skeleton")
BC_ASSET = u.load_asset("/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel")
IDLE_SEQ = u.load_asset("/Game/Weapons/M870_MW19_20261222/Animations/A_M870_MW19_idle")
assert SK_MANNY and SKEL_MANNY and BC_ASSET and IDLE_SEQ, "Missing Manny base assets"
BONE_NAMES = PROBE["all_bones"]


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


def q_norm(q):
    n = math.sqrt(q[0]*q[0] + q[1]*q[1] + q[2]*q[2] + q[3]*q[3])
    if n < 1e-12:
        return (0.0, 0.0, 0.0, 1.0)
    return (q[0]/n, q[1]/n, q[2]/n, q[3]/n)


def q_inv(q):
    q = q_norm(q)
    return (-q[0], -q[1], -q[2], q[3])


def q_mul(a, b):
    ax, ay, az, aw = a; bx, by, bz, bw = b
    return q_norm((
        aw*bx + ax*bw + ay*bz - az*by,
        aw*by - ax*bz + ay*bw + az*bx,
        aw*bz + ax*by - ay*bx + az*bw,
        aw*bw - ax*bx - ay*by - az*bz,
    ))


def q_rot(q, v):
    x, y, z, w = q; vx, vy, vz = v
    tx = 2.0 * (y*vz - z*vy); ty = 2.0 * (z*vx - x*vz); tz = 2.0 * (x*vy - y*vx)
    return (
        vx + w*tx + (y*tz - z*ty),
        vy + w*ty + (z*tx - x*tz),
        vz + w*tz + (x*ty - y*tx),
    )


def v_norm(v):
    n = math.sqrt(v[0]*v[0] + v[1]*v[1] + v[2]*v[2])
    return (v[0]/n, v[1]/n, v[2]/n) if n > 1e-12 else (1.0, 0.0, 0.0)


def q_find_between(a, b):
    a = v_norm(a); b = v_norm(b)
    d = max(-1.0, min(1.0, a[0]*b[0] + a[1]*b[1] + a[2]*b[2]))
    cx = a[1]*b[2] - a[2]*b[1]; cy = a[2]*b[0] - a[0]*b[2]; cz = a[0]*b[1] - a[1]*b[0]
    cn = math.sqrt(cx*cx + cy*cy + cz*cz)
    if cn < 1e-10:
        if d > 0.0:
            return (0.0, 0.0, 0.0, 1.0)
        ort = (1.0, 0.0, 0.0) if abs(a[0]) < 0.9 else (0.0, 1.0, 0.0)
        px = a[1]*ort[2] - a[2]*ort[1]; py = a[2]*ort[0] - a[0]*ort[2]; pz = a[0]*ort[1] - a[1]*ort[0]
        p = v_norm((px, py, pz))
        return (p[0], p[1], p[2], 0.0)
    ang = math.atan2(cn, d) * 0.5
    s = math.sin(ang) / cn
    return q_norm((cx*s, cy*s, cz*s, math.cos(ang)))


def q_angle_deg(qa, qb):
    dot = abs(qa[0]*qb[0] + qa[1]*qb[1] + qa[2]*qb[2] + qa[3]*qb[3])
    return math.degrees(2.0 * math.acos(min(1.0, max(-1.0, dot))))


def v_dist(a, b):
    return math.sqrt((a[0]-b[0])**2 + (a[1]-b[1])**2 + (a[2]-b[2])**2)


def trs_compose(child, parent):
    cp, cq, cs = child; pp, pq, ps = parent
    scaled = (cp[0]*ps[0], cp[1]*ps[1], cp[2]*ps[2])
    rp = q_rot(pq, scaled)
    return (
        (pp[0] + rp[0], pp[1] + rp[1], pp[2] + rp[2]),
        q_mul(pq, cq),
        (ps[0]*cs[0], ps[1]*cs[1], ps[2]*cs[2]),
    )


def trs_relative(child_cs, parent_cs):
    cp, cq, cs = child_cs; pp, pq, ps = parent_cs
    inv_pq = q_inv(pq)
    dp = (cp[0]-pp[0], cp[1]-pp[1], cp[2]-pp[2])
    lp_u = q_rot(inv_pq, dp)
    lp = (lp_u[0]/ps[0], lp_u[1]/ps[1], lp_u[2]/ps[2])
    lq = q_mul(inv_pq, cq)
    ls = (cs[0]/ps[0], cs[1]/ps[1], cs[2]/ps[2])
    return (lp, lq, ls)


def ue_to_trs(t):
    return (
        (float(t.translation.x), float(t.translation.y), float(t.translation.z)),
        q_norm((float(t.rotation.x), float(t.rotation.y), float(t.rotation.z), float(t.rotation.w))),
        (float(t.scale3d.x), float(t.scale3d.y), float(t.scale3d.z)),
    )


CHECK_BONES = [
    "clavicle_l", "upperarm_l", "lowerarm_l", "lowerarm_twist_02_l", "lowerarm_twist_01_l", "hand_l",
    "clavicle_r", "upperarm_r", "lowerarm_r", "lowerarm_twist_02_r", "lowerarm_twist_01_r", "hand_r",
    "WPN_root", "WPN_bolt",
]

def sample_frame_local(seq, bones, frame_idx, num_keys):
    dur = float(seq.get_play_length())
    t = 0.0 if num_keys <= 1 else dur * float(frame_idx) / float(num_keys - 1)
    poses = u.AnimationLibrary.get_bone_poses_for_time(seq, bones, t, False, SK_MANNY)
    return {bn: ue_to_trs(xf) for bn, xf in zip(bones, poses)}


idle_dmi = IDLE_SEQ.get_editor_property("data_model_interface")
idle0 = sample_frame_local(IDLE_SEQ, CHECK_BONES, 0, int(idle_dmi.get_number_of_keys()))


def measure_tail(seq):
    dmi = seq.get_editor_property("data_model_interface")
    nk = int(dmi.get_number_of_keys())
    fa = sample_frame_local(seq, CHECK_BONES, max(0, nk - 2), nk)
    fb = sample_frame_local(seq, CHECK_BONES, max(0, nk - 1), nk)
    max_step_deg, max_step_b = 0.0, ""
    max_idle_deg, max_idle_b = 0.0, ""
    for bn in CHECK_BONES:
        ta, tb = fa[bn], fb[bn]
        da = q_angle_deg(ta[1], tb[1])
        if da > max_step_deg:
            max_step_deg, max_step_b = da, bn
        if bn in idle0:
            di = q_angle_deg(tb[1], idle0[bn][1])
            if di > max_idle_deg:
                max_idle_deg, max_idle_b = di, bn
    return {
        "keys": nk,
        "len": round(float(seq.get_play_length()), 6),
        "tail_step_deg": round(max_step_deg, 4),
        "tail_step_bone": max_step_b,
        "end_vs_idle0_deg": round(max_idle_deg, 4),
        "end_vs_idle0_bone": max_idle_b,
    }


def import_anim_npz(ue_path: str, npz_path: Path, label: str) -> dict:
    z = load_npz_stdlib(npz_path)
    pos_f, pos_sh = z["pos"]; rot_f, _ = z["rot"]; scl_f, _ = z["scl"]
    fps = int(z["fps"][0][0])
    num_keys, num_bones, _ = pos_sh
    assert num_bones == len(BONE_NAMES)

    seq = u.load_asset(ue_path)
    assert seq and seq.get_skeleton() == SKEL_MANNY, f"Missing/mismatched seq: {ue_path}"
    before = measure_tail(seq)
    seq.set_editor_property("bone_compression_settings", BC_ASSET)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    seq.set_editor_property("enable_root_motion", False)
    seq.set_preview_skeletal_mesh(SK_MANNY)

    ctrl = seq.get_editor_property("controller")
    dmi = seq.get_editor_property("data_model_interface")
    existing = {str(x).strip().lower() for x in dmi.get_bone_track_names()}
    s3, s4 = num_bones * 3, num_bones * 4

    ctrl.open_bracket(f"M870 Speedloader TailFix {label}", False)
    try:
        ctrl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctrl.set_number_of_frames(u.FrameNumber(num_keys - 1), False)
        for bi, bn in enumerate(BONE_NAMES):
            o3, o4 = bi * 3, bi * 4
            pl = [u.Vector(pos_f[k * s3 + o3], pos_f[k * s3 + o3 + 1], pos_f[k * s3 + o3 + 2]) for k in range(num_keys)]
            rl = [u.Quat(rot_f[k * s4 + o4], rot_f[k * s4 + o4 + 1], rot_f[k * s4 + o4 + 2], rot_f[k * s4 + o4 + 3]) for k in range(num_keys)]
            sl = [u.Vector(scl_f[k * s3 + o3], scl_f[k * s3 + o3 + 1], scl_f[k * s3 + o3 + 2]) for k in range(num_keys)]
            has_track = (dmi.is_valid_bone_track_name(bn) if hasattr(dmi, "is_valid_bone_track_name") else (bn.lower() in existing))
            if not has_track and bn.lower() not in existing:
                ctrl.add_bone_curve(bn, False)
            ctrl.set_bone_track_keys(bn, pl, rl, sl, False)
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f"finalize_authored_animation failed: {ue_path}")
    seq.modify()
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"Save anim failed: {ue_path}")
    after = measure_tail(seq)
    assert after["keys"] == num_keys and after["tail_step_deg"] < 0.30 and after["end_vs_idle0_deg"] < 0.25, f"Verify failed: {after}"
    print(f"FIXED {label:14s} | BEFORE={before} -> AFTER={after}", flush=True)
    return {"ue_path": ue_path, "before": before, "after": after}


def fix_vertical_grip_clavicle():
    ue_path = "/Game/Weapons/M870_MW19_20261222/Grips/A_M870_MW19_grip_vertical"
    seq = u.load_asset(ue_path)
    assert seq and seq.get_skeleton() == SKEL_MANNY
    dmi = seq.get_editor_property("data_model_interface")
    nk = int(dmi.get_number_of_keys())
    idle_nk = int(idle_dmi.get_number_of_keys())

    idx = {n: i for i, n in enumerate(BONE_NAMES)}
    pars = [idx[PROBE["bones"][n]["parent"]] if PROBE["bones"][n]["parent"] in idx else -1 for n in BONE_NAMES]

    def get_cs(seq_obj, seq_nk, f_idx, bone_name):
        chain = []
        bi = idx[bone_name]
        while bi >= 0:
            chain.append(BONE_NAMES[bi])
            bi = pars[bi]
        chain.reverse()
        locs = sample_frame_local(seq_obj, chain, f_idx, seq_nk)
        cur = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0))
        for bn in chain:
            cur = trs_compose(locs[bn], cur)
        return cur

    def ref_cs(bone_name):
        chain = []
        bi = idx[bone_name]
        while bi >= 0:
            chain.append(BONE_NAMES[bi])
            bi = pars[bi]
        chain.reverse()
        cur = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0), (1.0, 1.0, 1.0))
        for bn in chain:
            bd = PROBE["bones"][bn]
            loc = (tuple(bd["l_pos"]), q_norm(tuple(bd["l_rot"])), tuple(bd["l_scl"]))
            cur = trs_compose(loc, cur)
        return cur

    cl_before_cs = get_cs(seq, nk, 0, "clavicle_l")
    cl_idle_cs = get_cs(IDLE_SEQ, idle_nk, 0, "clavicle_l")
    before_diff = q_angle_deg(cl_before_cs[1], cl_idle_cs[1])
    if before_diff < 25.0:
        print(f"GRIP_VERTICAL_ALREADY_OK clav_vs_idle={before_diff:.2f}deg", flush=True)
        return {"ue_path": ue_path, "changed": False, "before_clav_vs_idle_deg": round(before_diff, 3)}

    ref_cl = ref_cs("clavicle_l")
    ref_ua = ref_cs("upperarm_l")
    C0 = v_norm((ref_ua[0][0] - ref_cl[0][0], ref_ua[0][1] - ref_cl[0][1], ref_ua[0][2] - ref_cl[0][2]))

    cl_parent_name = BONE_NAMES[pars[idx["clavicle_l"]]]
    new_cl_p, new_cl_r, new_cl_s = [], [], []
    new_ua_p, new_ua_r, new_ua_s = [], [], []
    for k in range(nk):
        par_cs = get_cs(seq, nk, k, cl_parent_name)
        cl_cs = get_cs(seq, nk, k, "clavicle_l")
        ua_cs = get_cs(seq, nk, k, "upperarm_l")
        upper_f = q_mul(ua_cs[1], q_inv(ref_ua[1]))
        from_v = q_rot(upper_f, C0)
        to_v = (ua_cs[0][0] - cl_cs[0][0], ua_cs[0][1] - cl_cs[0][1], ua_cs[0][2] - cl_cs[0][2])
        clav_f = q_mul(q_find_between(from_v, to_v), upper_f)
        cl_new_rot = q_mul(clav_f, ref_cl[1])
        cl_new_cs = (cl_cs[0], cl_new_rot, cl_cs[2])

        cl_loc = trs_relative(cl_new_cs, par_cs)
        ua_loc = trs_relative(ua_cs, cl_new_cs)
        new_cl_p.append(u.Vector(*cl_loc[0])); new_cl_r.append(u.Quat(*cl_loc[1])); new_cl_s.append(u.Vector(*cl_loc[2]))
        new_ua_p.append(u.Vector(*ua_loc[0])); new_ua_r.append(u.Quat(*ua_loc[1])); new_ua_s.append(u.Vector(*ua_loc[2]))

    ua_before_cs = get_cs(seq, nk, 0, "upperarm_l")
    ctrl = seq.get_editor_property("controller")
    ctrl.open_bracket("M870 GripVertical ClavF parity fix", False)
    try:
        ctrl.set_bone_track_keys("clavicle_l", new_cl_p, new_cl_r, new_cl_s, False)
        ctrl.set_bone_track_keys("upperarm_l", new_ua_p, new_ua_r, new_ua_s, False)
    finally:
        ctrl.close_bracket(False)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f"finalize_authored_animation failed: {ue_path}")
    seq.modify()
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"Save anim failed: {ue_path}")

    cl_after_cs = get_cs(seq, nk, 0, "clavicle_l")
    ua_after_cs = get_cs(seq, nk, 0, "upperarm_l")
    after_diff = q_angle_deg(cl_after_cs[1], cl_idle_cs[1])
    ua_rot_drift = q_angle_deg(ua_after_cs[1], ua_before_cs[1])
    ua_pos_drift = v_dist(ua_after_cs[0], ua_before_cs[0])
    assert ua_rot_drift < 0.05 and ua_pos_drift < 0.02 and after_diff < 25.0, f"GripVertical verify failed: {after_diff}, {ua_rot_drift}, {ua_pos_drift}"
    print(f"FIXED grip_vertical  | clav_vs_idle: {before_diff:.2f}deg -> {after_diff:.2f}deg | upperarm_cs_drift=({ua_pos_drift:.5f}cm, {ua_rot_drift:.5f}deg)", flush=True)
    return {
        "ue_path": ue_path,
        "changed": True,
        "before_clav_vs_idle_deg": round(before_diff, 3),
        "after_clav_vs_idle_deg": round(after_diff, 3),
        "upperarm_cs_pos_drift_cm": round(ua_pos_drift, 5),
        "upperarm_cs_rot_drift_deg": round(ua_rot_drift, 5),
    }


def main():
    receipt = {"anims": []}
    receipt["anims"].append(import_anim_npz(
        "/Game/Weapons/M870_MW19_20261222/Animations/A_M870_MW19_loader_normal",
        WORK_UP / "A_M870_MW19_loader_normal.npz",
        "loader_normal",
    ))
    receipt["anims"].append(import_anim_npz(
        "/Game/Weapons/M870_MW19_20261222/Animations/A_M870_MW19_loader_empty",
        WORK_UP / "A_M870_MW19_loader_empty.npz",
        "loader_empty",
    ))
    receipt["grip_vertical"] = fix_vertical_grip_clavicle()

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    rc_path = BACKUP_DIR / "ue_tail_fix_receipt.json"
    rc_path.write_text(json.dumps(receipt, indent=2), encoding="utf8")
    print(f"M870_SPEEDLOADER_TAIL_FIX_DONE receipt={rc_path}", flush=True)


if __name__ == "__main__":
    main()
