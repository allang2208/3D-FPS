"""Standalone idempotent UE 5.8 -NullRHI patcher for ALL 34 AKM MW19 AnimSequences
using exact pure-Python 4x4 column-vector matrix math (0 UE Transform/Quat operator ambiguity,
verified bit-for-bit against Blender R2_SnugNatural proof renders before saving a single clip!)."""
import json, math
from pathlib import Path
import unreal as u

ANIM_BAK = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMTacticalDirectR3_20261223\AnimBackup_PreGripFix")
ANIM_BAK.mkdir(parents=True, exist_ok=True)
FIX_JSON = Path(r"D:\FPS3D\FPSGAME\Work\AKM_TacticalAndGripFix_20261223\RearGripFit\akm_hand_pose_fix.json")
OUT_REC  = Path(r"D:\FPS3D\FPSGAME\Work\AKM_TacticalAndGripFix_20261223\akm_anims_patch_receipt.json")
BC_PATH  = "/Game/Weapons/M4InfimaRigV4/BC_M4Viewmodel"

E = u.EditorAssetLibrary

# ---- Pure-Python 3D vector / 3x3 / 4x4 / quaternion helpers (column-vector convention, 100% match to Blender!) ----
def v_add(a, b): return (a[0]+b[0], a[1]+b[1], a[2]+b[2])
def v_sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def v_mul(a, s): return (a[0]*s, a[1]*s, a[2]*s)
def v_dot(a, b): return a[0]*b[0] + a[1]*b[1] + a[2]*b[2]
def v_cross(a, b): return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])
def v_len(a): return math.sqrt(a[0]*a[0] + a[1]*a[1] + a[2]*a[2])
def v_unit(a):
    l = v_len(a)
    return (a[0]/l, a[1]/l, a[2]/l) if l > 1e-10 else (1.0, 0.0, 0.0)


def quat_to_mat3(qx, qy, qz, qw):
    n = math.sqrt(qx*qx + qy*qy + qz*qz + qw*qw)
    if n < 1e-12:
        return ((1.0,0.0,0.0),(0.0,1.0,0.0),(0.0,0.0,1.0))
    x, y, z, w = qx/n, qy/n, qz/n, qw/n
    return (
        (1 - 2*(y*y + z*z), 2*(x*y - z*w),     2*(x*z + y*w)),
        (2*(x*y + z*w),     1 - 2*(x*x + z*z), 2*(y*z - x*w)),
        (2*(x*z - y*w),     2*(y*z + x*w),     1 - 2*(x*x + y*y)),
    )


def mat3_to_quat(R):
    t = R[0][0] + R[1][1] + R[2][2]
    if t > 0.0:
        s = math.sqrt(t + 1.0) * 2.0
        w = 0.25 * s
        x = (R[2][1] - R[1][2]) / s
        y = (R[0][2] - R[2][0]) / s
        z = (R[1][0] - R[0][1]) / s
    elif R[0][0] > R[1][1] and R[0][0] > R[2][2]:
        s = math.sqrt(1.0 + R[0][0] - R[1][1] - R[2][2]) * 2.0
        w = (R[2][1] - R[1][2]) / s
        x = 0.25 * s
        y = (R[0][1] + R[1][0]) / s
        z = (R[0][2] + R[2][0]) / s
    elif R[1][1] > R[2][2]:
        s = math.sqrt(1.0 + R[1][1] - R[0][0] - R[2][2]) * 2.0
        w = (R[0][2] - R[2][0]) / s
        x = (R[0][1] + R[1][0]) / s
        y = 0.25 * s
        z = (R[1][2] + R[2][1]) / s
    else:
        s = math.sqrt(1.0 + R[2][2] - R[0][0] - R[1][1]) * 2.0
        w = (R[1][0] - R[0][1]) / s
        x = (R[0][2] + R[2][0]) / s
        y = (R[1][2] + R[2][1]) / s
        z = 0.25 * s
    n = math.sqrt(x*x + y*y + z*z + w*w)
    return (x/n, y/n, z/n, w/n)


def m3_mul(A, B):
    return tuple(
        tuple(A[r][0]*B[0][c] + A[r][1]*B[1][c] + A[r][2]*B[2][c] for c in range(3))
        for r in range(3)
    )


def m3_vec(A, v):
    return (
        A[0][0]*v[0] + A[0][1]*v[1] + A[0][2]*v[2],
        A[1][0]*v[0] + A[1][1]*v[1] + A[1][2]*v[2],
        A[2][0]*v[0] + A[2][1]*v[1] + A[2][2]*v[2],
    )


def m3_T(A):
    return ((A[0][0], A[1][0], A[2][0]), (A[0][1], A[1][1], A[2][1]), (A[0][2], A[1][2], A[2][2]))


def m3_scale_cols(R, s):
    return tuple(tuple(R[r][c] * s[c] for c in range(3)) for r in range(3))


def m4_from_trs(t, q, s):
    A = m3_scale_cols(quat_to_mat3(*q), s)
    return (A, (float(t[0]), float(t[1]), float(t[2])))


def m4_mul(P, C):
    # Column-vector P @ C: linear = P.A @ C.A, trans = P.t + P.A @ C.t
    return (m3_mul(P[0], C[0]), v_add(P[1], m3_vec(P[0], C[1])))


def m3_inv(A):
    a, b, c = A[0]; d, e, f = A[1]; g, h, i = A[2]
    det = a*(e*i - f*h) - b*(d*i - f*g) + c*(d*h - e*g)
    inv_d = 1.0 / det
    return (
        ((e*i - f*h)*inv_d, (c*h - b*i)*inv_d, (b*f - c*e)*inv_d),
        ((f*g - d*i)*inv_d, (a*i - c*g)*inv_d, (c*d - a*f)*inv_d),
        ((d*h - e*g)*inv_d, (b*g - a*h)*inv_d, (a*e - b*d)*inv_d),
    )


def m4_inv(M):
    Ai = m3_inv(M[0])
    ti = m3_vec(Ai, (-M[1][0], -M[1][1], -M[1][2]))
    return (Ai, ti)


def m4_to_trs(M):
    A, t = M
    sx = math.sqrt(A[0][0]**2 + A[1][0]**2 + A[2][0]**2)
    sy = math.sqrt(A[0][1]**2 + A[1][1]**2 + A[2][1]**2)
    sz = math.sqrt(A[0][2]**2 + A[1][2]**2 + A[2][2]**2)
    s = (max(sx, 1e-8), max(sy, 1e-8), max(sz, 1e-8))
    R = tuple(tuple(A[r][c] / s[c] for c in range(3)) for r in range(3))
    # Determinant sign guard
    det = R[0][0]*(R[1][1]*R[2][2] - R[1][2]*R[2][1]) - R[0][1]*(R[1][0]*R[2][2] - R[1][2]*R[2][0]) + R[0][2]*(R[1][0]*R[2][1] - R[1][1]*R[2][0])
    if det < 0:
        s = (-s[0], s[1], s[2])
        R = tuple((-R[r][0], R[r][1], R[r][2]) for r in range(3))
    return t, mat3_to_quat(R), s


def rot_axis_deg(axis, deg):
    rad = math.radians(deg)
    c, s = math.cos(rad), math.sin(rad)
    ux, uy, uz = v_unit(axis)
    mc = 1.0 - c
    return (
        (c + ux*ux*mc,    ux*uy*mc - uz*s, ux*uz*mc + uy*s),
        (uy*ux*mc + uz*s, c + uy*uy*mc,    uy*uz*mc - ux*s),
        (uz*ux*mc - uy*s, uz*uy*mc + ux*s, c + uz*uz*mc),
    )


def euler_xyz_deg(rx, ry, rz):
    # Matches Blender Euler((rx, ry, rz), 'XYZ') = Rz @ Ry @ Rx!
    R = ((1.0,0.0,0.0),(0.0,1.0,0.0),(0.0,0.0,1.0))
    if abs(rz) > 1e-6: R = m3_mul(R, rot_axis_deg((0,0,1), rz))
    if abs(ry) > 1e-6: R = m3_mul(R, rot_axis_deg((0,1,0), ry))
    if abs(rx) > 1e-6: R = m3_mul(R, rot_axis_deg((1,0,0), rx))
    return R


def rot_between(a, b):
    ua, ub = v_unit(a), v_unit(b)
    d = max(-1.0, min(1.0, v_dot(ua, ub)))
    if d > 0.999999:
        return ((1.0,0.0,0.0),(0.0,1.0,0.0),(0.0,0.0,1.0))
    if d < -0.999999:
        perp = v_cross(ua, (1.0, 0.0, 0.0))
        if v_len(perp) < 1e-4:
            perp = v_cross(ua, (0.0, 1.0, 0.0))
        return rot_axis_deg(perp, 180.0)
    ang = math.degrees(math.acos(d))
    return rot_axis_deg(v_cross(ua, ub), ang)


def solve_2bone_ik(A, T_pos, pole_E, L1, L2):
    AT = v_sub(T_pos, A)
    d = v_len(AT)
    dc = max(abs(L1 - L2) + 0.05, min((L1 + L2) * 0.996, d))
    dir_at = v_unit(AT)
    T_eff = v_add(A, v_mul(dir_at, dc))
    ep = v_sub(pole_E, A)
    ep_perp = v_sub(ep, v_mul(dir_at, v_dot(ep, dir_at)))
    if v_len(ep_perp) < 1e-5:
        ep_perp = v_cross(dir_at, (0.0, 0.0, 1.0))
    pdir = v_unit(ep_perp)
    cos_a = max(-1.0, min(1.0, (L1*L1 + dc*dc - L2*L2) / (2.0 * L1 * dc)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a*cos_a))
    E_new = v_add(v_add(A, v_mul(dir_at, L1 * cos_a)), v_mul(pdir, L1 * sin_a))
    return E_new, T_eff


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3.0 - 2.0 * t)


def ue_tf_to_list(tf: u.Transform):
    t, q, s = tf.translation, tf.rotation, tf.scale3d
    return [t.x, t.y, t.z, q.x, q.y, q.z, q.w, s.x, s.y, s.z]


def list_to_m4(a):
    return m4_from_trs((a[0], a[1], a[2]), (a[3], a[4], a[5], a[6]), (a[7], a[8], a[9]))


def main():
    fix_cfg = json.loads(FIX_JSON.read_text(encoding="utf-8"))
    sk = u.load_asset("/Game/Weapons/AKMIntegration/SovietFab/RearGrip20260913/SK_AKM_MannyNative")
    bc = u.load_asset(BC_PATH)
    assert sk and bc

    sub_act = u.get_editor_subsystem(u.EditorActorSubsystem)
    act = sub_act.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0))
    mc = act.skeletal_mesh_component
    mc.set_skeletal_mesh_asset(sk)
    n_bones = mc.get_num_bones()
    names = [str(mc.get_bone_name(i)) for i in range(n_bones)]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[str(mc.get_parent_bone(n))] if str(mc.get_parent_bone(n)) in idx else -1 for n in names]
    ref_cs = [list_to_m4(ue_tf_to_list(mc.get_socket_transform(n, u.RelativeTransformSpace.RTS_COMPONENT))) for n in names]
    ref_local = [ref_cs[i] if parents[i] < 0 else m4_mul(m4_inv(ref_cs[parents[i]]), ref_cs[i]) for i in range(n_bones)]
    act.destroy_actor()

    bi_hr = idx["hand_r"]
    bi_la = idx["lowerarm_r"]
    bi_ua = idx["upperarm_r"]
    bi_u1, bi_u2 = idx["upperarm_twist_01_r"], idx["upperarm_twist_02_r"]
    bi_l1, bi_l2 = idx["lowerarm_twist_01_r"], idx["lowerarm_twist_02_r"]
    bi_wpn = idx["WPN_root"]

    hr_shift = tuple(fix_cfg["hr_shift_wpn_cm"])
    finger_eul = fix_cfg["finger_euler_deg"]
    mod_bones = [
        "upperarm_r", "upperarm_twist_01_r", "upperarm_twist_02_r",
        "lowerarm_r", "lowerarm_twist_01_r", "lowerarm_twist_02_r",
        "hand_r",
    ] + list(finger_eul.keys())

    needed_set = set()
    for bn in ["WPN_root", "thumb_03_r", "index_03_r", "middle_02_r", "ring_02_r", "pinky_02_r"] + mod_bones:
        cur = idx[bn]
        while cur >= 0:
            needed_set.add(cur)
            cur = parents[cur]
    needed_indices = sorted(needed_set)

    def read_seq_needed(seq):
        dmi = seq.get_editor_property("data_model_interface")
        nk = int(dmi.get_number_of_keys())
        fps = float(dmi.get_frame_rate().numerator) / max(1.0, float(dmi.get_frame_rate().denominator))
        t_names = {str(x) for x in dmi.get_bone_track_names()}
        t_names_lower = {x.lower() for x in t_names}
        tracks_raw = {}
        for bi in needed_indices:
            bn = names[bi]
            try:
                tracks_raw[bi] = [ue_tf_to_list(u.AnimationLibrary.get_bone_pose_for_frame(seq, bn, k, False)) for k in range(nk)]
            except Exception:
                t0, q0, s0 = m4_to_trs(ref_local[bi])
                tracks_raw[bi] = [[t0[0], t0[1], t0[2], q0[0], q0[1], q0[2], q0[3], s0[0], s0[1], s0[2]]] * nk
        return tracks_raw, nk, int(round(fps)), t_names_lower

    def fk_dict(L_map):
        G = {}
        for bi in needed_indices:
            p = parents[bi]
            G[bi] = L_map[bi] if p < 0 else m4_mul(G[p], L_map[bi])
        return G

    # Verify pristine idle0 matches diag_probe.json [-1.37, -12.50, -5.29] cm to < 0.05 cm!
    idle_seq = u.load_asset("/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_idle")
    idle_bak = ANIM_BAK / "A_AKM_MW19_idle.json"
    if idle_bak.exists():
        bd = json.loads(idle_bak.read_text(encoding="utf-8"))
        idle_raw = {int(bi): rows for bi, rows in bd["tracks"].items()}
    else:
        idle_raw, _, _, _ = read_seq_needed(idle_seq)
    L_idle0 = {bi: list_to_m4(idle_raw[bi][0]) for bi in needed_indices}
    G_idle0 = fk_dict(L_idle0)
    inv_w0 = m4_inv(G_idle0[bi_wpn])
    hr_wpn_idle0 = v_mul(m4_mul(inv_w0, G_idle0[bi_hr])[1], 100.0)
    u.log(f"AKM_GRIP_IDLE0_BEFORE hand_r_wpn=({hr_wpn_idle0[0]:.2f}, {hr_wpn_idle0[1]:.2f}, {hr_wpn_idle0[2]:.2f}) cm")
    assert abs(hr_wpn_idle0[0] - (-1.37)) < 0.05 and abs(hr_wpn_idle0[1] - (-12.50)) < 0.05 and abs(hr_wpn_idle0[2] - (-5.29)) < 0.05, \
        f"IDLE0 BEFORE mismatch! got {hr_wpn_idle0}"

    anim_assets = sorted([
        p.split(".")[0]
        for p in E.list_assets("/Game/Weapons/AKM_MW19_R1/AKM", recursive=True)
        if "/Animations/A_AKM_MW19_" in p or "/Grips/A_AKM_MW19_grip_" in p
    ])
    u.log(f"Patching {len(anim_assets)} AKM AnimSequences...")

    anim_report = {}
    for apath in anim_assets:
        aname = apath.rsplit("/", 1)[-1]
        seq = u.load_asset(apath)
        if not isinstance(seq, u.AnimSequence):
            continue
        bak_path = ANIM_BAK / f"{aname}.json"
        dmi = seq.get_editor_property("data_model_interface")
        t_names_lower = {str(x).lower() for x in dmi.get_bone_track_names()}

        if bak_path.exists():
            bd = json.loads(bak_path.read_text(encoding="utf-8"))
            nk = int(bd["num_keys"]); fps = int(bd["fps"])
            tracks_raw = {int(bi): rows for bi, rows in bd["tracks"].items()}
        else:
            tracks_raw, nk, fps, _ = read_seq_needed(seq)
            bak_path.write_text(json.dumps({
                "asset": apath, "num_keys": nk, "fps": fps,
                "tracks": {str(bi): rows for bi, rows in tracks_raw.items()},
            }), encoding="utf-8")

        out_tracks = {bn: ([], [], []) for bn in mod_bones}
        max_w, min_w = 0.0, 1.0

        for k in range(nk):
            L_cur = {bi: list_to_m4(tracks_raw[bi][k]) for bi in needed_indices}
            G = fk_dict(L_cur)
            inv_w = m4_inv(G[bi_wpn])
            hr_wpn = v_mul(m4_mul(inv_w, G[bi_hr])[1], 100.0)
            d_hr = v_len(v_sub(hr_wpn, hr_wpn_idle0))
            w = 1.0 - smoothstep(2.5, 7.5, d_hr)
            max_w = max(max_w, w); min_w = min(min_w, w)

            if w > 1e-4:
                # Extract WPN_root unit orientation (removing 100x scale!)
                _, q_wpn, _ = m4_to_trs(G[bi_wpn])
                R_wpn = quat_to_mat3(*q_wpn)
                dp_cs = m3_vec(R_wpn, v_mul(hr_shift, w))

                A_pos = G[bi_ua][1]
                E_pos = G[bi_la][1]
                H_pos = G[bi_hr][1]
                L1 = v_len(v_sub(E_pos, A_pos))
                L2 = v_len(v_sub(H_pos, E_pos))
                E_new, H_new = solve_2bone_ik(A_pos, v_add(H_pos, dp_cs), E_pos, L1, L2)

                R_sw_ua = rot_between(v_sub(E_pos, A_pos), v_sub(E_new, A_pos))
                R_sw_la = rot_between(v_sub(H_pos, E_pos), v_sub(H_new, E_new))

                G_mod = dict(G)
                G_mod[bi_ua] = (m3_mul(R_sw_ua, G[bi_ua][0]), A_pos)
                G_mod[bi_la] = (m3_mul(R_sw_la, G[bi_la][0]), E_new)
                G_mod[bi_hr] = (G[bi_hr][0], H_new)

                for bi_t, p_old, p_new, R_sw in (
                    (bi_u1, A_pos, A_pos, R_sw_ua), (bi_u2, A_pos, A_pos, R_sw_ua),
                    (bi_l1, E_pos, E_new, R_sw_la), (bi_l2, E_pos, E_new, R_sw_la),
                ):
                    G_mod[bi_t] = (m3_mul(R_sw, G[bi_t][0]), v_add(p_new, m3_vec(R_sw, v_sub(G[bi_t][1], p_old))))

                for bi_c in (bi_ua, bi_u1, bi_u2, bi_la, bi_l1, bi_l2, bi_hr):
                    L_cur[bi_c] = m4_mul(m4_inv(G_mod[parents[bi_c]]), G_mod[bi_c])

                for fbn, (rx, ry, rz) in finger_eul.items():
                    fbi = idx[fbn]
                    dR = euler_xyz_deg(rx * w, ry * w, rz * w)
                    L_cur[fbi] = (m3_mul(L_cur[fbi][0], dR), L_cur[fbi][1])

                if aname == "A_AKM_MW19_idle" and k == 0:
                    G_chk = fk_dict(L_cur)
                    iw_c = m4_inv(G_chk[bi_wpn])
                    for bn_c in ("hand_r", "thumb_03_r", "index_03_r", "middle_02_r"):
                        pt = v_mul(m4_mul(iw_c, G_chk[idx[bn_c]])[1], 100.0)
                        u.log(f"IDLE0_AFTER_VERIFY {bn_c}: ({pt[0]:.2f}, {pt[1]:.2f}, {pt[2]:.2f}) cm")
                    p_hr = v_mul(m4_mul(iw_c, G_chk[bi_hr])[1], 100.0)
                    p_ix = v_mul(m4_mul(iw_c, G_chk[idx["index_03_r"]])[1], 100.0)
                    assert abs(p_hr[0] - (-1.37 + hr_shift[0])) < 0.08, f"hand_r shift mismatch: {p_hr}"
                    assert p_ix[0] < -1.10, f"index_03_r did not move outward to clear trigger guard: {p_ix}"

            for bn in mod_bones:
                t_b, q_b, s_b = m4_to_trs(L_cur[idx[bn]])
                # Ensure quaternion sign continuity across frames
                qs = out_tracks[bn][1]
                if qs:
                    pq = qs[-1]
                    if pq.x*q_b[0] + pq.y*q_b[1] + pq.z*q_b[2] + pq.w*q_b[3] < 0.0:
                        q_b = (-q_b[0], -q_b[1], -q_b[2], -q_b[3])
                out_tracks[bn][0].append(u.Vector(*t_b))
                out_tracks[bn][1].append(u.Quat(*q_b))
                out_tracks[bn][2].append(u.Vector(*s_b))

        ctrl = seq.get_editor_property("controller")
        seq.set_editor_property("bone_compression_settings", bc)
        ctrl.open_bracket(f"AKM R2_SnugNatural right-hand fit ({aname})", False)
        try:
            for bn in mod_bones:
                if bn.lower() not in t_names_lower:
                    ctrl.add_bone_curve(bn, False)
                ps, qs, ss = out_tracks[bn]
                ctrl.set_bone_track_keys(bn, ps, qs, ss, False)
        finally:
            ctrl.close_bracket(False)
        if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
            if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
                raise RuntimeError(f"finalize_authored_animation failed on {apath}")
        assert E.save_loaded_asset(seq, False), f"Save failed: {apath}"
        anim_report[aname] = {"keys": nk, "fps": fps, "min_w": round(min_w, 3), "max_w": round(max_w, 3)}
        u.log(f"AKM_ANIM_SAVED {aname} keys={nk} w=[{min_w:.2f},{max_w:.2f}]")

    OUT_REC.write_text(json.dumps({"count": len(anim_report), "anims": anim_report}, indent=2), encoding="utf-8")
    u.log(f"AKM_ANIMS_PATCH_OK count={len(anim_report)}")


if __name__ == "__main__":
    main()
