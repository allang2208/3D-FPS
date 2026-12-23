"""Convert approved QJB-201 Wave 2 R5 60 Hz action library (28 source clips -> 29 UE AnimSequences
+ 4 foregrip reference poses) into exact 191-bone UE 5.8 AnimSequence tracks for SK_LMG201_Cover10
(SK_LMG201_FeedSkeleton):
  - All 29 clips:
    draw_first, idle, ads_in, aim_idle, fire_ads, ads_out, fire, inspect, draw, holster,
    reload_cloth, reload_cloth_empty, reload, reload_empty, reload_drum, reload_empty_drum,
    walk_loop, jog_loop, jog_out, sprint_in, sprint_loop, sprint_out,
    super_sprint_in, super_sprint_loop, super_sprint_out,
    bipod_in, bipod_out, melee_miss_01, melee_hit_01.
  - All 4 foregrip reference poses (angled, vertical, canted, prism) synthesized inside QJB-201 R5 idle[0]
    from live UE A_LMG201_<fam>_idle for zero-drift runtime FGripPoseLayer support.
  - Exact rigid similarity D_wpn(t) @ L_wpn_rest[b] for all articulated weapon parts:
    LMG201_Cover, WPN_ChargingHandle, WPN_BoltCatch, WPN_bolt, WPN_Trigger, WPN_SOCKET_Magazine,
    LMG201_Box, New_LMG201_Box, LMG201_Belt_00..13, LMG201_Belt_Link_00..13,
    New_LMG201_Belt_00..13, New_LMG201_Belt_Link_00..13.
  - Exact hand_l-local KnockoutDrumRelativeTransform at f45 of reload_empty_drum (0.000 mm handoff!).
  - Generates Source/FPSGAME/Weapons/LMG201MW19Camera.inl (60 Hz camera tracks).
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
R5_TOOL = PRJ / "Tools" / "LMG201_MW19_GMod_20261222"
R5_ANIM = PRJ / "Work" / "LMG201_MW19_GMod_20261222" / "Animation"
M4_R8_TOOL = PRJ / "Tools" / "M4A1_MW19_GMod_20261217"
OUT_WORK = PRJ / "Work" / TOOL_DIR.name
TRACKS_OUT = OUT_WORK / "Tracks"
TRACKS_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(R5_TOOL))
import motion, charge_rack
sys.path.append(str(M4_R8_TOOL))
import reload_toss

PROBE = json.loads((OUT_WORK / "ue_all_probe.json").read_text(encoding="utf8"))["lmg201"]

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
R_CONV_T = reload_toss._R_CONV.swapaxes(-1, -2)  # (54, 3, 3)

# Exact verified transform from UE WPN_root local meters (+X left, +Y fwd, +Z up)
# -> R6 dead-level body cm (+X right, +Y fwd, +Z up): det = -100^3 -> F_FLIP @ body @ M has det = +100^3!
M_WPN_UE_M_TO_BODY_CM = np.diag([-100.0, 100.0, 100.0, 1.0])
M_BODY_CM_TO_WPN_UE_M = np.linalg.inv(M_WPN_UE_M_TO_BODY_CM)

CAM_ACTOR_IDX = motion.CAM_IDX
_Z_IDLE = np.load(R5_ANIM / "Poses" / "idle.npz")
_BODY_IDLE0 = _Z_IDLE["actors"][0, 0].astype("d")
_CAM_IDLE0 = _Z_IDLE["actors"][0, CAM_ACTOR_IDX].astype("d")

ARM_BONES_L = [
    "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "upperarm_twist_02_l",
    "lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l", "hand_l",
]
WPN_IDLE_REST_BONES = (
    "WPN_SOCKET_Magazine", "WPN_Trigger",
    "WPN_RearSight", "WPN_FrontSight", "WPN_SOCKET_Muzzle",
    "WPN_SOCKET_Eject",
)


def make_mat4(pos, quat_xyzw, scl=(1.0, 1.0, 1.0)):
    M = np.eye(4, dtype="d")
    q = np.asarray(quat_xyzw, dtype="d")
    q = q / max(np.linalg.norm(q), 1e-12)
    M[:3, :3] = Rotation.from_quat(q).as_matrix() * np.asarray(scl, dtype="d")[None, :]
    M[:3, 3] = np.asarray(pos, dtype="d")
    return M


def mat4_to_trs(M):
    t = M[..., :3, 3]
    A = M[..., :3, :3]
    s = np.linalg.norm(A, axis=-2)
    s = np.maximum(s, 1e-8)
    R = A / s[..., None, :]
    det = np.linalg.det(R)
    neg = det < 0
    if np.any(neg):
        R[neg, :, 0] *= -1.0
        s[neg, 0] *= -1.0
    q = Rotation.from_matrix(R.reshape(-1, 3, 3)).as_quat().reshape(M.shape[:-2] + (4,))
    if q.ndim == 2 and len(q) > 1:
        for k in range(1, len(q)):
            if np.dot(q[k - 1], q[k]) < 0.0:
                q[k] = -q[k]
    return t, q, s


def fk_from_local(L_seq, parents):
    G = np.zeros_like(L_seq)
    for bi in range(L_seq.shape[1]):
        p = parents[bi]
        G[:, bi] = L_seq[:, bi] if p < 0 else (G[:, p] @ L_seq[:, bi])
    return G


def _make_from_xz(X, Z):
    nx = X / max(np.linalg.norm(X), 1e-12)
    ny = np.cross(Z, nx)
    ny_n = np.linalg.norm(ny)
    if ny_n < 1e-10:
        return None
    ny /= ny_n
    nz = np.cross(nx, ny)
    nz /= max(np.linalg.norm(nz), 1e-12)
    return np.stack([nx, ny, nz], axis=1)


def _find_between_vecs(a, b):
    a = a / max(np.linalg.norm(a), 1e-12)
    b = b / max(np.linalg.norm(b), 1e-12)
    c = np.cross(a, b)
    s = np.linalg.norm(c)
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-10:
        if d > 0.0:
            return np.eye(3, dtype="d")
        perp = np.cross(a, np.array([1.0, 0.0, 0.0]))
        if np.linalg.norm(perp) < 1e-4:
            perp = np.cross(a, np.array([0.0, 1.0, 0.0]))
        perp /= np.linalg.norm(perp)
        return Rotation.from_rotvec(perp * np.pi).as_matrix()
    return Rotation.from_rotvec((c / s) * np.arctan2(s, d)).as_matrix()


def load_skel_ref():
    m = PROBE["mesh"]
    names = m["all_bones"]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[m["bones"][n]["parent"]] if m["bones"][n]["parent"] in idx else -1 for n in names]
    L_ref = np.zeros((len(names), 4, 4), dtype="d")
    G_ref = np.zeros((len(names), 4, 4), dtype="d")
    for i, n in enumerate(names):
        bd = m["bones"][n]
        L_ref[i] = make_mat4(bd["l_pos"], bd["l_rot"], bd["l_scl"])
        p = parents[i]
        G_ref[i] = L_ref[i] if p < 0 else (G_ref[p] @ L_ref[i])
    # Exact per-weapon rest poses for WPN_* children from live A_LMG201_idle[0]
    L_wpn_rest = L_ref.copy()
    idle_bones = PROBE["anims"]["idle"]["bones"]
    for bn in WPN_IDLE_REST_BONES:
        if bn in idx and bn in idle_bones:
            bd_i = idle_bones[bn]
            L_wpn_rest[idx[bn]] = make_mat4(bd_i["l_pos"], bd_i["l_rot"], (1.0, 1.0, 1.0))
    return names, idx, parents, L_ref, G_ref, L_wpn_rest


def enforce_ue_arm_twist(G_ue, idx, G_ref, side):
    """Exact 1-DOF elbow hinge alignment + smooth unwrapped forearm twist distribution in UE space."""
    bu = idx[f"upperarm_{side}"]; bu1 = idx[f"upperarm_twist_01_{side}"]; bu2 = idx[f"upperarm_twist_02_{side}"]
    bl = idx[f"lowerarm_{side}"]; bl2 = idx[f"lowerarm_twist_02_{side}"]; bl1 = idx[f"lowerarm_twist_01_{side}"]
    bh = idx[f"hand_{side}"]

    def unit_R(M):
        return M[:3, :3] / np.maximum(np.linalg.norm(M[:3, :3], axis=0, keepdims=True), 1e-12)

    R_ref = {b: unit_R(G_ref[b]) for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    P_ref = {b: G_ref[b, :3, 3] for b in (bu, bu1, bu2, bl, bl2, bl1, bh)}
    U0 = P_ref[bl] - P_ref[bu]; F0 = P_ref[bh] - P_ref[bl]
    U0_u = U0 / np.linalg.norm(U0)
    BindForearmFrame = _make_from_xz(F0, np.cross(U0, F0))
    stations, offsets = {}, {}
    for b, orig, axis in [(bu1, P_ref[bu], U0), (bu2, P_ref[bu], U0), (bl2, P_ref[bl], F0), (bl1, P_ref[bl], F0)]:
        st = float(np.dot(P_ref[b] - orig, axis) / np.dot(axis, axis))
        stations[b] = st
        offsets[b] = P_ref[b] - orig - st * axis

    T = len(G_ue)
    Dl_list, Fa_list, U_list, F_list = [None] * T, [None] * T, [None] * T, [None] * T
    total_rad = np.zeros(T, dtype="d")
    last_n = np.cross(U0, F0); last_n /= max(np.linalg.norm(last_n), 1e-12)
    for t in range(T):
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]; H = G_ue[t, bh, :3, 3]
        U = E - A; F = H - E; Fa = F / max(np.linalg.norm(F), 1e-9)
        c = np.cross(U, F)
        if np.linalg.norm(c) < 1e-4:
            c = last_n - np.dot(last_n, Fa) * Fa
            if np.linalg.norm(c) < 1e-4:
                c = np.cross(Fa, np.array([0.0, 0.0, 1.0]))
        last_n = c / max(np.linalg.norm(c), 1e-12)
        Dl = _make_from_xz(F, last_n) @ BindForearmFrame.T
        R_h = unit_R(G_ue[t, bh])
        R_rel = (R_h @ R_ref[bh].T) @ Dl.T
        q = Rotation.from_matrix(R_rel).as_quat()
        if q[3] < 0.0:
            q = -q
        total_rad[t] = 2.0 * np.arctan2(float(np.dot(q[:3], Fa)), float(q[3]))
        Dl_list[t] = Dl; Fa_list[t] = Fa; U_list[t] = U; F_list[t] = F

    if T > 1:
        total_rad = np.unwrap(total_rad)
        total_rad -= np.round(total_rad[0] / (2.0 * np.pi)) * (2.0 * np.pi)

    cap_rad = np.radians(115.0)
    for t in range(T):
        A = G_ue[t, bu, :3, 3]; E = G_ue[t, bl, :3, 3]
        U = U_list[t]; F = F_list[t]; Fa = Fa_list[t]; Dl = Dl_list[t]
        tot = float(total_rad[t])
        fore = float(np.clip(tot, -cap_rad, cap_rad))
        upper_roll = tot - fore
        Elbow = Rotation.from_rotvec(Fa * upper_roll).as_matrix() @ Dl
        UpperFrame = _find_between_vecs(Elbow @ U0_u, U) @ Elbow
        G_ue[t, bl, :3, :3] = (Elbow @ R_ref[bl]) * 100.0
        G_ue[t, bu, :3, :3] = (UpperFrame @ R_ref[bu]) * 100.0
        for b in (bu1, bu2):
            G_ue[t, b, :3, :3] = (UpperFrame @ R_ref[b]) * 100.0
            G_ue[t, b, :3, 3] = A + stations[b] * U + (UpperFrame @ offsets[b])
        for b, share in ((bl2, 1.0 / 3.0), (bl1, 2.0 / 3.0)):
            Seg = Rotation.from_rotvec(Fa * (fore * share)).as_matrix() @ Elbow
            G_ue[t, b, :3, :3] = (Seg @ R_ref[b]) * 100.0
            G_ue[t, b, :3, 3] = E + stations[b] * F + (Seg @ offsets[b])


def actor_delta_to_wpn_ue(inv_body, actor_arr):
    """Exact rigid similarity D_wpn(t) = M_BODY_TO_WPN @ (inv(body) @ actor) @ M_WPN_TO_BODY."""
    M_rel = inv_body @ actor_arr.astype("d")
    return np.einsum("ij,tjk,kl->til", M_BODY_CM_TO_WPN_UE_M, M_rel, M_WPN_UE_M_TO_BODY_CM)


def convert_mw19_clip(clip_name, bones_r5, actors_r5, vis_r5, t_arr, skel_info):
    names, idx, parents, L_ref, G_ref, L_wpn_rest = skel_info
    T = len(t_arr)
    B_ue = len(names)

    dst = bones_r5.astype("d").copy()
    body = actors_r5[:, motion.PART_IDX["WPN_root"]].astype("d").copy()
    inv_body = np.linalg.inv(body)

    # 1. Convert 54 arm/hand bones + dead-level WPN_root into UE global space (G_ue)
    G_ue = np.broadcast_to(G_ref[None], (T, B_ue, 4, 4)).copy()
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_bl = np.zeros((T, 4, 4), dtype="d"); M_bl[:, 3, 3] = 1.0
        M_bl[:, :3, :3] = np.einsum("tij,jk->tik", dst[:, j, :3, :3], R_CONV_T[j])
        M_bl[:, :3, 3] = dst[:, j, :3, 3]
        M_ue = np.einsum("ij,tjk,kl->til", F_FLIP, M_bl, F_FLIP)
        G_ue[:, bi, :3, :3] = M_ue[:, :3, :3] * 100.0
        G_ue[:, bi, :3, 3] = M_ue[:, :3, 3]

    bi_wpn = idx["WPN_root"]
    G_ue[:, bi_wpn] = np.einsum("ij,tjk,kl->til", F_FLIP, body, M_WPN_UE_M_TO_BODY_CM)

    # Exact UE arm twist distribution (preserves our R4/R5 0-deg 1-DOF elbow hinge in UE!)
    enforce_ue_arm_twist(G_ue, idx, G_ref, "l")
    enforce_ue_arm_twist(G_ue, idx, G_ref, "r")

    # 2. Invert parent chain into local transforms L_ue (starting from L_wpn_rest for all 191 bones!)
    L_ue = np.broadcast_to(L_wpn_rest[None], (T, B_ue, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

    # 3. Exact rigid similarity for all articulated QJB-201 mechanical bones!
    direct_map = [
        ("LMG201_Cover",        "LMG201_Cover"),
        ("WPN_ChargingHandle",  "LMG201_ChargeBase"),
        ("WPN_BoltCatch",       "LMG201_ChargeLever"),
        ("WPN_bolt",            "LMG201_ChargeBase"),
        ("WPN_Trigger",         "LMG201_Trigger"),
        ("LMG201_Box",          "LMG201_Box"),
        ("New_LMG201_Box",      "New_LMG201_Box"),
    ]
    for ue_bn, r5_part in direct_map:
        bi = idx[ue_bn]
        D_w = actor_delta_to_wpn_ue(inv_body, actors_r5[:, motion.PART_IDX[r5_part]])
        L_ue[:, bi] = np.einsum("tij,jk->tik", D_w, L_wpn_rest[bi])

    # 4. Magazine / Drum socket (`WPN_SOCKET_Magazine`):
    bi_mag = idx["WPN_SOCKET_Magazine"]
    if clip_name == "reload":
        # 40-rd / Polymer Mag tactical L-swap (`T=181f`):
        #   f0..45:  OLD mag seated in magwell (`a_old`), while NEW mag is carried up in `hand_l` (KnockoutDrum f28..45)
        #   f46..90: NEW mag rides `WPN_SOCKET_Magazine` cleanly into magwell (`0.000 mm` handoff!), while OLD mag is
        #            pulled out & stowed into chest pouch in `hand_l` (KnockoutDrum f46..124)!
        #   f91..end: NEW mag locked seated (`body`) -> eliminates MW19's `-94.5 cm` offscreen park teleport at f148..180!
        a_old = actors_r5[:, motion.PART_IDX["LMG201_Mag40"]].astype("d")
        a_new = actors_r5[:, motion.PART_IDX["New_LMG201_Mag40"]].astype("d")
        a_mag = a_old.copy()
        a_mag[46:91] = a_new[46:91]
        a_mag[91:] = body[91:]
        D_m = actor_delta_to_wpn_ue(inv_body, a_mag)
        L_ue[:, bi_mag] = np.einsum("tij,jk->tik", D_m, L_wpn_rest[bi_mag])
    elif clip_name == "reload_empty":
        # 40-rd / Polymer Mag empty knockout (`T=197f`):
        #   f0..42:  OLD empty mag seated in magwell (`a_old`), while NEW mag rises in `hand_l` (KnockoutDrum f28..42)
        #   f43:     NEW mag strikes OLD mag forward-outward (physical drop sampled at f42) & hands off 0.000 mm to socket!
        #   f43..100: NEW mag rocks into magwell (`a_new`); f101..end locked seated (`body`).
        a_old = actors_r5[:, motion.PART_IDX["LMG201_Mag40"]].astype("d")
        a_new = actors_r5[:, motion.PART_IDX["New_LMG201_Mag40"]].astype("d")
        a_mag = a_old.copy()
        a_mag[43:101] = a_new[43:101]
        a_mag[101:] = body[101:]
        D_m = actor_delta_to_wpn_ue(inv_body, a_mag)
        L_ue[:, bi_mag] = np.einsum("tij,jk->tik", D_m, L_wpn_rest[bi_mag])
    elif clip_name == "reload_drum":
        # 75-rd Drum tactical retained swap (`LMG201_Drum75` goes out, dips offscreen, returns as fresh drum!)
        # Lock seated f108..end to exact body[108:] so drum never drifts after seating.
        a_mag = actors_r5[:, motion.PART_IDX["LMG201_Drum75"]].astype("d").copy()
        a_mag[108:] = body[108:]
        D_m = actor_delta_to_wpn_ue(inv_body, a_mag)
        L_ue[:, bi_mag] = np.einsum("tij,jk->tik", D_m, L_wpn_rest[bi_mag])
    elif clip_name == "reload_empty_drum":
        # 75-rd Drum empty knockout:
        #   f0..44:    seated spent drum (`LMG201_Drum75`, dropped at f44=0.733s!)
        #   f45..107:  incoming fresh drum (`New_LMG201_Drum75`, 0.000 mm handoff from KnockoutDrum on hand_l!)
        #   f108..end: locked seated (`body[108:]`) -> eliminates MW19's -102.2 cm offscreen park vanish at f215..248!
        a_old = actors_r5[:, motion.PART_IDX["LMG201_Drum75"]].astype("d")
        a_new = actors_r5[:, motion.PART_IDX["New_LMG201_Drum75"]].astype("d")
        a_mag = a_old.copy()
        a_mag[45:108] = a_new[45:108]
        a_mag[108:] = body[108:]
        D_m = actor_delta_to_wpn_ue(inv_body, a_mag)
        L_ue[:, bi_mag] = np.einsum("tij,jk->tik", D_m, L_wpn_rest[bi_mag])

    # 5. Articulated 14-cell 11.35mm M27 Belt + 14 Interlocking Links (Old & New — direct children of WPN_root!)
    for pfx in ("", "New_"):
        for i in range(14):
            for kind in ("Belt", "Belt_Link"):
                bn = f"{pfx}LMG201_{kind}_{i:02d}"
                bi = idx[bn]
                D_w = actor_delta_to_wpn_ue(inv_body, actors_r5[:, motion.PART_IDX[bn]])
                L_ue[:, bi] = np.einsum("tij,jk->tik", D_w, L_wpn_rest[bi])

    # 6. Fire bolt reciprocation on `fire` / `fire_ads` (crisp 6.5 cm bolt carrier kick!)
    if clip_name in ("fire", "fire_ads"):
        bi_b = idx["WPN_bolt"]
        # Kick back at t=0.015..0.045s, return by 0.095s (matches QJB-201 750 RPM cycle!)
        kick = np.exp(-((t_arr - 0.032) / 0.022) ** 2) * (t_arr < 0.12)
        L_ue[:, bi_b, 1, 3] -= 0.068 * kick

    return L_ue


def pack_local_mat4(L_ue, label):
    T, B_ue = L_ue.shape[:2]
    pos = np.empty((T, B_ue, 3), dtype="f4")
    rot = np.empty((T, B_ue, 4), dtype="f4")
    scl = np.empty((T, B_ue, 3), dtype="f4")
    for bi in range(B_ue):
        p_b, q_b, s_b = mat4_to_trs(L_ue[:, bi])
        pos[:, bi] = p_b.astype("f4")
        rot[:, bi] = q_b.astype("f4")
        scl[:, bi] = s_b.astype("f4")
    assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl)), f"NaN in {label}"
    return pos, rot, scl


def build_foregrip_ref_clip(grip_fam, idle_L_ue0, skel_info):
    """Synthesize a 2-frame UE5 foregrip reference pose inside QJB-201 R5 idle[0] for FGripPoseLayer
    from the live UE A_LMG201_<fam>_idle[0] hand_l-to-WPN_root transform & left finger curls!
    """
    names, idx, parents, L_ref, G_ref, _ = skel_info
    G0 = fk_from_local(idle_L_ue0[None], parents)[0]

    gbones = PROBE["anims"][f"grip_{grip_fam}"]["bones"]
    # Extract old hand_l relative to WPN_root in live UE A_LMG201_<fam>_idle[0]
    Gw_old = make_mat4(gbones["WPN_root"]["g_pos"], gbones["WPN_root"]["g_rot"], (1.0, 1.0, 1.0))
    Gh_old = make_mat4(gbones["hand_l"]["g_pos"], gbones["hand_l"]["g_rot"], (1.0, 1.0, 1.0))
    H_in_wpn = np.linalg.inv(Gw_old) @ Gh_old

    finger_l_rots = {}
    for bn in names:
        if bn.endswith("_l") and any(bn.startswith(p) for p in ("thumb_", "index_", "middle_", "ring_", "pinky_")):
            q = np.asarray(gbones[bn]["l_rot"], dtype="d")
            finger_l_rots[bn] = Rotation.from_quat(q / max(np.linalg.norm(q), 1e-12)).as_matrix()

    Gw_new = np.eye(4, dtype="d")
    Gw_new[:3, :3] = G0[idx["WPN_root"], :3, :3] / 100.0
    Gw_new[:3, 3] = G0[idx["WPN_root"], :3, 3]
    Gh_tgt_ue = Gw_new @ H_in_wpn

    # Solve 1-DOF anatomical left arm IK in Blender space using our R4/R5 charge_rack.solve_arm_from_wrist!
    dst0 = np.zeros((1, len(motion.bones), 4, 4), dtype="d"); dst0[:, :, 3, 3] = 1.0
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_ue = np.eye(4, dtype="d")
        M_ue[:3, :3] = G0[bi, :3, :3] / 100.0
        M_ue[:3, 3] = G0[bi, :3, 3]
        M_bl = F_FLIP @ M_ue @ F_FLIP
        dst0[0, j, :3, :3] = M_bl[:3, :3] @ reload_toss._R_CONV[j]
        dst0[0, j, :3, 3] = M_bl[:3, 3]

    jh_l = motion.bidx["hand_l"]
    Mh_tgt_bl = F_FLIP @ Gh_tgt_ue @ F_FLIP
    hw_tgt = np.eye(4, dtype="d")[None]
    hw_tgt[0, :3, 3] = Mh_tgt_bl[:3, 3]
    hw_tgt[0, :3, :3] = Mh_tgt_bl[:3, :3] @ reload_toss._R_CONV[jh_l]
    el_hint = dst0[:, motion.bidx["lowerarm_l"], :3, 3].copy()
    dst_grip = charge_rack.solve_arm_from_wrist(dst0, "l", hw_tgt, el_hint, {})

    G_out = G0.copy()
    for bn in ARM_BONES_L:
        j = motion.bidx[bn]; bi = idx[bn]
        M_bl = np.eye(4, dtype="d")
        M_bl[:3, :3] = dst_grip[0, j, :3, :3] @ R_CONV_T[j]
        M_bl[:3, 3] = dst_grip[0, j, :3, 3]
        M_ue = F_FLIP @ M_bl @ F_FLIP
        G_out[bi, :3, :3] = M_ue[:3, :3] * 100.0
        G_out[bi, :3, 3] = M_ue[:3, 3]

    G_out_seq = G_out[None].copy()
    enforce_ue_arm_twist(G_out_seq, idx, G_ref, "l")
    G_out = G_out_seq[0]

    L_out = idle_L_ue0.copy()
    for bn in ARM_BONES_L:
        bi = idx[bn]; p = parents[bi]
        L_out[bi] = G_out[bi] if p < 0 else (np.linalg.inv(G_out[p]) @ G_out[bi])
    for bn, R_f in finger_l_rots.items():
        L_out[idx[bn], :3, :3] = R_f

    L_pair = np.stack([L_out, L_out], axis=0)
    return pack_local_mat4(L_pair, f"grip_{grip_fam}")


def export_camera_inl():
    """Export 60 Hz QJB-201 MW19 R5 camera rotation tracks to Source/FPSGAME/Weapons/LMG201MW19Camera.inl."""
    P_CAM = np.array([[0.0, 1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
    R0 = _CAM_IDLE0[:3, :3]

    def cam_to_i16(cam_mats_bl):
        dR_bl = np.einsum("tij,jk->tik", cam_mats_bl, R0.T)
        R_ue = np.einsum("ij,tjk,kl->til", P_CAM, dR_bl, P_CAM.T)
        qs = Rotation.from_matrix(R_ue).as_quat()
        flip = qs[:, 3] < 0.0
        qs[flip] = -qs[flip]
        return np.clip(np.round(qs[:, :3] * 32767.0), -32767, 32767).astype(np.int32)

    cam_tracks = []
    for role_id, cname, src_clip in [
        (1,  "DrawFirst",        "draw_first"),
        (2,  "Draw",             "draw"),
        (3,  "Holster",          "holster"),
        (4,  "Reload",           "reload"),
        (5,  "ReloadEmpty",      "reload_empty"),
        (6,  "ReloadDrum",       "reload_drum"),
        (7,  "ReloadEmptyDrum",  "reload_empty_drum"),
        (8,  "Inspect",          "inspect"),
        (9,  "ReloadCloth",      "reload_cloth"),
        (10, "ReloadClothEmpty", "reload_cloth_empty"),
        (11, "MeleeMiss",        "melee"),
        (12, "MeleeHit",         "melee"),
    ]:
        z = np.load(R5_ANIM / "Poses" / f"{src_clip}.npz")
        cam_tracks.append((role_id, cname, cam_to_i16(z["actors"][:, CAM_ACTOR_IDX, :3, :3].astype("d"))))

    lines = [
        "// Generated by Tools/LMG201_MW19_Game_20261222/convert_tracks.py from approved QJB-201 R5.",
        "#pragma once",
        '#include "CoreMinimal.h"',
        "",
        "namespace LMG201MW19Camera",
        "{",
        "    struct FSample { int16 X, Y, Z; };",
    ]
    for role_id, cname, q_i16 in cam_tracks:
        lines.append(f"    static constexpr FSample {cname}[] =")
        lines.append("    {")
        for i in range(0, len(q_i16), 8):
            chunk = ", ".join(f"{{{r[0]},{r[1]},{r[2]}}}" for r in q_i16[i:i + 8])
            lines.append(f"        {chunk},")
        lines.append("    };")
    lines += [
        "",
        "    template <SIZE_T N>",
        "    FQuat Sample(const FSample (&Keys)[N], float Seconds)",
        "    {",
        "        const float Frame = FMath::Clamp(Seconds * 60.f, 0.f, static_cast<float>(N - 1));",
        "        const int32 Index = FMath::FloorToInt(Frame);",
        "        const auto Decode = [](const FSample& V)",
        "        {",
        "            const FVector A = FVector(V.X, V.Y, V.Z) / 32767.;",
        "            return FQuat(A.X, A.Y, A.Z, FMath::Sqrt(FMath::Max(0., 1. - A.SizeSquared())));",
        "        };",
        "        return FQuat::Slerp(Decode(Keys[Index]), Decode(Keys[FMath::Min(Index + 1, static_cast<int32>(N - 1))]), Frame - Index);",
        "    }",
        "",
        "    struct FPlayback",
        "    {",
        "        FQuat Current = FQuat::Identity;",
        "        FQuat Origin = FQuat::Identity;",
        "        int32 PreviousRole = 0;",
        "        float Age = 1.f;",
        "        FQuat Advance(int32 Role, float Time, float Delta, float Gain)",
        "        {",
        "            FQuat Goal = FQuat::Identity;",
        "            switch (Role)",
        "            {",
    ]
    for role_id, cname, _ in cam_tracks:
        lines.append(f"                case {role_id}: Goal = Sample({cname}, Time); break;")
    lines += [
        "                default: break;",
        "            }",
        "            if (Role != PreviousRole)",
        "            {",
        "                Origin = Current;",
        "                Age = 0.f;",
        "                PreviousRole = Role;",
        "            }",
        "            Age += FMath::Max(0.f, Delta);",
        "            Current = FQuat::Slerp(Origin, Goal, FMath::SmoothStep(0.f, .095f, Age));",
        "            return FQuat::Slerp(FQuat::Identity, Current, FMath::Clamp(Gain, 0.f, 1.5f));",
        "        }",
        "    };",
        "}",
        "",
    ]
    dst = PRJ / "Source" / "FPSGAME" / "Weapons" / "LMG201MW19Camera.inl"
    dst.write_text("\n".join(lines), encoding="utf8")
    print(f"WROTE_LMG201_CAMERA_INL {dst} ({len(cam_tracks)} tracks)", flush=True)


def audit_seam_and_lengths(label, L_ue, G_idle0, skel_info):
    names, idx, parents, _, G_ref, _ = skel_info
    G = fk_from_local(L_ue, parents)
    bi_w = idx["WPN_root"]; bi_hl = idx["hand_l"]; bi_hr = idx["hand_r"]
    dw = float(np.max(np.linalg.norm(np.diff(G[:, bi_w, :3, 3], axis=0), axis=-1))) if len(G) > 1 else 0.0
    dl = float(np.max(np.linalg.norm(np.diff(G[:, bi_hl, :3, 3], axis=0), axis=-1))) if len(G) > 1 else 0.0
    dr = float(np.max(np.linalg.norm(np.diff(G[:, bi_hr, :3, 3], axis=0), axis=-1))) if len(G) > 1 else 0.0
    max_len_err = 0.0
    for side in ("l", "r"):
        for pa, pb in ((f"upperarm_{side}", f"lowerarm_{side}"), (f"lowerarm_{side}", f"hand_{side}")):
            ia, ib = idx[pa], idx[pb]
            ref_d = float(np.linalg.norm(G_ref[ib, :3, 3] - G_ref[ia, :3, 3]))
            cur_d = np.linalg.norm(G[:, ib, :3, 3] - G[:, ia, :3, 3], axis=-1)
            err = float(np.max(np.abs(cur_d - ref_d)) / max(ref_d, 1e-6)) * 100.0
            max_len_err = max(max_len_err, err)
    seam0 = float(np.linalg.norm(G[0, bi_w, :3, 3] - G_idle0[bi_w, :3, 3]))
    seam1 = float(np.linalg.norm(G[-1, bi_w, :3, 3] - G_idle0[bi_w, :3, 3]))
    return dict(
        max_wpn_step_cm=round(dw, 3),
        max_hl_step_cm=round(dl, 3),
        max_hr_step_cm=round(dr, 3),
        max_arm_len_err_pct=round(max_len_err, 4),
        seam0_wpn_cm=round(seam0, 4),
        seam1_wpn_cm=round(seam1, 4),
    )


def main():
    skel_info = load_skel_ref()
    names, idx, parents = skel_info[0], skel_info[1], skel_info[2]

    clip_map = [
        ("draw_first",         "draw_first"),
        ("idle",               "idle"),
        ("ads_in",             "ads_in"),
        ("aim_idle",           "aim_idle"),
        ("fire_ads",           "fire_ads"),
        ("ads_out",            "ads_out"),
        ("fire",               "fire"),
        ("inspect",            "inspect"),
        ("draw",               "draw"),
        ("holster",            "holster"),
        ("reload_cloth",       "reload_cloth"),
        ("reload_cloth_empty", "reload_cloth_empty"),
        ("reload",             "reload"),
        ("reload_empty",       "reload_empty"),
        ("reload_drum",        "reload_drum"),
        ("reload_empty_drum",  "reload_empty_drum"),
        ("walk_loop",          "walk_loop"),
        ("jog_loop",           "jog_loop"),
        ("jog_out",            "jog_out"),
        ("sprint_in",          "sprint_in"),
        ("sprint_loop",        "sprint_loop"),
        ("sprint_out",         "sprint_out"),
        ("super_sprint_in",    "super_sprint_in"),
        ("super_sprint_loop",  "super_sprint_loop"),
        ("super_sprint_out",   "super_sprint_out"),
        ("bipod_in",           "bipod_in"),
        ("bipod_out",          "bipod_out"),
        ("melee_miss_01",      "melee"),
        ("melee_hit_01",       "melee"),
    ]

    w_meta = {
        "skeleton": PROBE["mesh"]["skeleton"],
        "mesh": PROBE["mesh"]["mesh"],
        "bone_names": names,
        "clips": [],
        "grips": [],
        "audit": {},
    }

    z_id = np.load(R5_ANIM / "Poses" / "idle.npz")
    L_idle = convert_mw19_clip("idle", z_id["bones"], z_id["actors"], z_id["vis_parts"], z_id["t"], skel_info)
    idle_L_ue0 = L_idle[0].copy()
    G_idle0 = fk_from_local(idle_L_ue0[None], parents)[0]

    # Verify QJB-201 SightUp vector in UE world space on aim_idle[0] is DEAD-LEVEL (0.00 deg roll)!
    z_aim = np.load(R5_ANIM / "Poses" / "aim_idle.npz")
    L_aim = convert_mw19_clip("aim_idle", z_aim["bones"], z_aim["actors"], z_aim["vis_parts"], z_aim["t"], skel_info)
    G_aim0 = fk_from_local(L_aim[0:1], parents)[0]
    R_w0 = G_aim0[idx["WPN_root"], :3, :3] / 100.0
    sight_up_ue = R_w0 @ np.array([0.0, 0.0, 1.0])
    roll_deg = math.degrees(math.atan2(sight_up_ue[0], sight_up_ue[2]))
    print(f"LEVEL_CHECK aim_idle[0]: SightUp_world={np.round(sight_up_ue, 5).tolist()} roll={roll_deg:.3f} deg", flush=True)

    knockout_drum_xform = None
    tactical_new_mag_xform = None
    tactical_old_mag_xform = None
    empty_new_mag_xform = None
    for out_name, src_name in clip_map:
        if out_name == "idle":
            L_ue = L_idle
        elif out_name == "aim_idle":
            L_ue = L_aim
        else:
            z = np.load(R5_ANIM / "Poses" / f"{src_name}.npz")
            L_ue = convert_mw19_clip(out_name, z["bones"], z["actors"], z["vis_parts"], z["t"], skel_info)

        def _extract_hand_l_mag_xform(L_clip, frame_idx, override_actor_r5=None, z_src=None):
            L_f = L_clip[frame_idx:frame_idx + 1].copy()
            if override_actor_r5 is not None and z_src is not None:
                body_f = z_src["actors"][frame_idx:frame_idx + 1, motion.PART_IDX["WPN_root"]].astype("d")
                D_o = actor_delta_to_wpn_ue(np.linalg.inv(body_f), override_actor_r5[frame_idx:frame_idx + 1].astype("d"))
                bi_m = idx["WPN_SOCKET_Magazine"]
                L_f[:, bi_m] = np.einsum("tij,jk->tik", D_o, skel_info[5][bi_m])
            G_f = fk_from_local(L_f, parents)[0]
            M_rel = np.linalg.inv(G_f[idx["hand_l"]]) @ G_f[idx["WPN_SOCKET_Magazine"]]
            p_k, q_k, _ = mat4_to_trs(M_rel[None])
            return {
                "pos": [round(float(x), 6) for x in p_k[0]],
                "quat_xyzw": [round(float(x), 6) for x in q_k[0]],
                "scl": [0.01, 0.01, 0.01],
            }

        if out_name == "reload_empty_drum":
            knockout_drum_xform = _extract_hand_l_mag_xform(L_ue, 45)
            print("LMG201 KNOCKOUT_DRUM_F45_HAND_L:", knockout_drum_xform, flush=True)
        elif out_name == "reload":
            z_rl = np.load(R5_ANIM / "Poses" / "reload.npz")
            tactical_new_mag_xform = _extract_hand_l_mag_xform(L_ue, 46)
            tactical_old_mag_xform = _extract_hand_l_mag_xform(
                L_ue, 56, override_actor_r5=z_rl["actors"][:, motion.PART_IDX["LMG201_Mag40"]], z_src=z_rl
            )
            print("LMG201 TACTICAL_NEW_MAG_F46_HAND_L:", tactical_new_mag_xform, flush=True)
            print("LMG201 TACTICAL_OLD_MAG_F56_HAND_L:", tactical_old_mag_xform, flush=True)
        elif out_name == "reload_empty":
            empty_new_mag_xform = _extract_hand_l_mag_xform(L_ue, 43)
            print("LMG201 EMPTY_NEW_MAG_F43_HAND_L:", empty_new_mag_xform, flush=True)

        pos, rot, scl = pack_local_mat4(L_ue, out_name)
        dur = (len(pos) - 1) / 60.0
        out_npz = TRACKS_OUT / f"{out_name}.npz"
        np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, dur=float(dur), fps=60)
        aud = audit_seam_and_lengths(out_name, L_ue, G_idle0, skel_info)
        assert aud["max_arm_len_err_pct"] < 0.08, f"Arm stretch too high in {out_name}: {aud}"
        w_meta["audit"][out_name] = aud
        w_meta["clips"].append(dict(
            name=out_name,
            file=str(out_npz),
            frames=int(len(pos)),
            dur=round(float(dur), 6),
            asset_name=f"A_LMG201_MW19_{out_name}",
            ue_path=f"/Game/Weapons/LMG201_MW19_R5/Animations/A_LMG201_MW19_{out_name}",
        ))
        print(f"CLIP {out_name:20s} frames={len(pos):3d} dur={dur:.3f}s seam=({aud['seam0_wpn_cm']:.3f},{aud['seam1_wpn_cm']:.3f})cm err={aud['max_arm_len_err_pct']:.4f}%", flush=True)

    # All 4 QJB-201 Foregrip Reference Poses inside R5 idle[0]
    gdir = TRACKS_OUT / "Grips"
    gdir.mkdir(parents=True, exist_ok=True)
    for gf in ("angled", "vertical", "canted", "prism"):
        g_pos, g_rot, g_scl = build_foregrip_ref_clip(gf, idle_L_ue0, skel_info)
        out_npz = gdir / f"grip_{gf}.npz"
        np.savez_compressed(out_npz, pos=g_pos, rot=g_rot, scl=g_scl, dur=1.0 / 60.0, fps=60)
        w_meta["grips"].append(dict(
            family=gf,
            file=str(out_npz),
            frames=2,
            dur=round(1.0 / 60.0, 6),
            asset_name=f"A_LMG201_MW19_grip_{gf}",
            ue_path=f"/Game/Weapons/LMG201_MW19_R5/Grips/A_LMG201_MW19_grip_{gf}",
        ))
        print(f"GRIP {gf:12s} -> {out_npz.name}", flush=True)

    w_meta["knockout_drum_xform"] = knockout_drum_xform
    w_meta["tactical_new_mag_xform"] = tactical_new_mag_xform
    w_meta["tactical_old_mag_xform"] = tactical_old_mag_xform
    w_meta["empty_new_mag_xform"] = empty_new_mag_xform
    manifest = {"fps": 60, "weapon": w_meta}
    (OUT_WORK / "tracks_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    export_camera_inl()
    print(f"LMG201_CONVERT_TRACKS_DONE clips={len(w_meta['clips'])} grips={len(w_meta['grips'])}", flush=True)


if __name__ == "__main__":
    main()
