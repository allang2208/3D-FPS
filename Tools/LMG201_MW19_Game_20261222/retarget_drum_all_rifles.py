"""Retarget approved QJB-201 Wave 2 R5 large-drum reloads (`reload_drum` & `reload_empty_drum`)
onto ALL 7 other large-drum weapons (58 UE 5.8 AnimSequences total) with:
  1. Exact geometric cylinder fitting to each weapon's actual seated drum mesh & DrumMount:
       - AKM, A762, M4A1, HK416, QBZ-191, M16A2: DrumV2_MW19 (R=6.02cm, Thk=8.47cm)
       - Saiga-12K: SM_Saiga12K_Drum20 (R=9.68cm, Thk=8.89cm -> +3.53cm radial clearance fit!)
  2. Pure drum-center rigid pivot (`T_mag_W = Trans(c_W + dp) @ Rot(R_m) @ Trans(-c_W)`):
       - 0.0000 mm seated magwell error at start & lock on every single rifle!
  3. Authentic per-platform charging / bolt-release ending:
       - AK-platform (AKM, A762, Saiga-12K x 6 AKM_R2 grip families):
           reload_drum (181f / 3.000s) + reload_empty_drum (249f / 4.133s, preserving authentic AK right-hand bolt rack!)
       - AR/QBZ-platform (M4A1, HK416, QBZ-191, M16A2 x 18 MW19_R1 body x grip profiles):
           reload_drum (181f / 3.000s) + reload_empty_drum (216f / 3.583s: R5 under-drum knockout f0..107
           + C2-quintic splice f108..126 + authentic left-hand AR/QBZ bolt-catch paddle slap f127..215!)
  4. Exact 0.0000 cm start/end seam into each weapon/profile's own UE `idle[0]` (including all 6 Saiga-12K
     foregrips and all 18 M16A2 body x grip profiles!), 0-deg 1-DOF elbow hinge + anatomical wrist-bend cap
     + smooth UE forearm twist, and exact 0.0000 mm `KnockoutDrumRelativeTransform` at f45!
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
OUT_DIR = OUT_WORK / "TracksDrumRifles"
OUT_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(R5_TOOL))
import motion, charge_rack
sys.path.append(str(M4_R8_TOOL))
import reload_toss
sys.path.append(str(TOOL_DIR))
import convert_tracks as CT

PROBE = json.loads((OUT_WORK / "ue_all_probe.json").read_text(encoding="utf8"))
SAIGA_R2 = json.loads((OUT_WORK / "saiga_r2_probe.json").read_text(encoding="utf8"))
EXISTING = OUT_WORK / "ExistingClips"

F_FLIP = np.diag([1.0, -1.0, 1.0, 1.0])
R_CONV = reload_toss._R_CONV
R_CONV_T = R_CONV.swapaxes(-1, -2)
M_WPN_UE_M_TO_BODY_CM = np.diag([-100.0, 100.0, 100.0, 1.0])
M_BODY_CM_TO_WPN_UE_M = np.linalg.inv(M_WPN_UE_M_TO_BODY_CM)

# Reference QJB-201 R5 drum cylinder parameters (in R5 Blender gun-local cm: +X right, +Y fwd, +Z up)
QJB_CYL_CTR = np.array([+0.03, +12.53, -10.20], dtype="d")
QJB_R = 6.145
QJB_THK = 9.70

LEFT_FINGER_SET = set(charge_rack._LEFT_FINGER_ORDER)
RIGHT_FINGER_SET = {b[:-2] + "_r" for b in charge_rack._LEFT_FINGER_ORDER}


def quintic(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def win_c2(t, a, b, c, d):
    return quintic((t - a) / max(b - a, 1e-6)) * (1.0 - quintic((t - c) / max(d - c, 1e-6)))


def make_mat4(pos, quat_xyzw, scl=(1.0, 1.0, 1.0)):
    M = np.eye(4, dtype="d")
    q = np.asarray(quat_xyzw, dtype="d")
    q = q / max(np.linalg.norm(q), 1e-12)
    M[:3, :3] = Rotation.from_quat(q).as_matrix() * np.asarray(scl, dtype="d")[None, :]
    M[:3, 3] = np.asarray(pos, dtype="d")
    return M


def blend_mat4_se3(A, B, w):
    """Exact SE(3) blend (lerp translation + slerp rotation, preserving scale of A/B)."""
    # A, B: (..., 4, 4); w: (...) in [0, 1]
    w_arr = np.asarray(w, dtype="d")
    orig_shape = A.shape[:-2]
    Af = A.reshape(-1, 4, 4)
    Bf = B.reshape(-1, 4, 4)
    wf = np.broadcast_to(w_arr, orig_shape).reshape(-1)
    tA = Af[:, :3, 3]; tB = Bf[:, :3, 3]
    sA = np.linalg.norm(Af[:, :3, :3], axis=1)
    sB = np.linalg.norm(Bf[:, :3, :3], axis=1)
    RA = Af[:, :3, :3] / np.maximum(sA[:, None, :], 1e-8)
    RB = Bf[:, :3, :3] / np.maximum(sB[:, None, :], 1e-8)
    Rm = motion.turn(RA, RB, wf)
    sm = sA * (1.0 - wf[:, None]) + sB * wf[:, None]
    tm = tA * (1.0 - wf[:, None]) + tB * wf[:, None]
    out = np.zeros_like(Af)
    out[:, :3, :3] = Rm * sm[:, None, :]
    out[:, :3, 3] = tm
    out[:, 3, 3] = 1.0
    return out.reshape(orig_shape + (4, 4))


def load_weapon_skel(mesh_info, idle0):
    names = mesh_info["all_bones"]
    idx = {n: i for i, n in enumerate(names)}
    parents = [idx[mesh_info["bones"][n]["parent"]] if mesh_info["bones"][n]["parent"] in idx else -1 for n in names]
    B = len(names)
    L_ref = np.zeros((B, 4, 4), dtype="d")
    G_ref = np.zeros((B, 4, 4), dtype="d")
    L_idle = np.zeros((B, 4, 4), dtype="d")
    G_idle = np.zeros((B, 4, 4), dtype="d")
    for i, n in enumerate(names):
        bdr = mesh_info["bones"][n]
        L_ref[i] = make_mat4(bdr["l_pos"], bdr["l_rot"], bdr["l_scl"])
        bdi = idle0["bones"][n]
        L_idle[i] = make_mat4(bdi["l_pos"], bdi["l_rot"], bdi["l_scl"])
        p = parents[i]
        G_ref[i] = L_ref[i] if p < 0 else (G_ref[p] @ L_ref[i])
        G_idle[i] = L_idle[i] if p < 0 else (G_idle[p] @ L_idle[i])
    return names, idx, parents, L_ref, G_ref, L_idle, G_idle


def compute_drum_cyl(mesh_info, G_ref, G_idle, idx, drum_sm, mount_mode):
    """Return exact seated drum cylinder center (in Blender gun-local cm), radius R, thickness Thk, and UE DrumMount."""
    bi_wpn = idx["WPN_root"]
    bi_mag = idx["WPN_SOCKET_Magazine"]
    Gw = G_idle[bi_wpn]
    Gm = G_idle[bi_mag]
    if mount_mode == "socket_001":
        M_mount = make_mat4([0, 0, 0], [0, 0, 0, 1], [0.01, 0.01, 0.01])
    elif mount_mode == "inv_bind_mag":
        M_mount = np.linalg.inv(G_ref[bi_mag])
    else:
        raise ValueError(mount_mode)

    M_sm_to_wpn_cm = np.diag([100.0, 100.0, 100.0, 1.0]) @ np.linalg.inv(Gw) @ Gm @ M_mount
    mn = np.array(drum_sm["min"], dtype="d")
    mx = np.array(drum_sm["max"], dtype="d")
    corners = np.array([[x, y, z, 1.0] for x in (mn[0], mx[0]) for y in (mn[1], mx[1]) for z in (mn[2], mx[2])])
    pts_wpn = (corners @ M_sm_to_wpn_cm.T)[:, :3]
    w_mn = pts_wpn.min(axis=0); w_mx = pts_wpn.max(axis=0); w_ctr = 0.5 * (w_mn + w_mx)
    # True cylinder radius from static mesh's own unrotated local width (size[0]/2) and thickness (size[1])
    R_drum = 0.5 * float(drum_sm["size"][0])
    Thk_drum = float(drum_sm["size"][1])
    # Cylinder center: X, Y = bbox center; Z = bottom tangent + R_drum (feed tower is on top!)
    cyl_wpn = np.array([w_ctr[0], w_ctr[1], w_mn[2] + R_drum], dtype="d")
    cyl_bl = np.array([-cyl_wpn[0], cyl_wpn[1], cyl_wpn[2]], dtype="d")
    return cyl_bl, R_drum, Thk_drum, M_mount


def load_existing_npz_60hz(npz_path, target_len=None):
    """Load dumped UE clip .npz and resample to 60 Hz local matrices (T, B, 4, 4)."""
    z = np.load(npz_path)
    meta = json.loads(z["meta.json"].decode("utf8"))
    pos = z["pos.npy"].astype("d")
    rot = z["rot.npy"].astype("d")
    scl = z["scl.npy"].astype("d")
    fps = float(meta["fps"])
    if abs(fps - 60.0) > 1.0:
        # Exact integer stride if 240Hz -> 60Hz, else nearest/linear
        stride = int(round(fps / 60.0))
        if abs(fps - 60.0 * stride) < 1e-2:
            pos = pos[::stride]
            rot = rot[::stride]
            scl = scl[::stride]
        else:
            n_out = target_len or int(round(float(meta["dur"]) * 60.0)) + 1
            idx_f = np.clip(np.round(np.linspace(0, len(pos) - 1, n_out)).astype(int), 0, len(pos) - 1)
            pos, rot, scl = pos[idx_f], rot[idx_f], scl[idx_f]
    T, B = pos.shape[:2]
    L = np.zeros((T, B, 4, 4), dtype="d")
    L[:, :, 3, 3] = 1.0
    for bi in range(B):
        q = rot[:, bi]
        q = q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
        R = Rotation.from_quat(q).as_matrix()
        L[:, bi, :3, :3] = R * scl[:, bi, None, :]
        L[:, bi, :3, 3] = pos[:, bi]
    return L, meta


def ue_global_to_bl_arms(G_ue, idx):
    """Convert UE 100x-scaled arm/hand global transforms (T, B, 4, 4) -> R5 Blender 54-bone array (T, 54, 4, 4)."""
    T = len(G_ue)
    dst = np.zeros((T, len(motion.bones), 4, 4), dtype="d")
    dst[:, :, 3, 3] = 1.0
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_ue = np.zeros((T, 4, 4), dtype="d"); M_ue[:, 3, 3] = 1.0
        # Normalize rotation columns (removes 100x scale cleanly)
        A = G_ue[:, bi, :3, :3]
        s = np.maximum(np.linalg.norm(A, axis=1, keepdims=True), 1e-12)
        M_ue[:, :3, :3] = A / s
        M_ue[:, :3, 3] = G_ue[:, bi, :3, 3]
        M_bl = np.einsum("ij,tjk,kl->til", F_FLIP, M_ue, F_FLIP)
        dst[:, j, :3, :3] = np.einsum("tij,jk->tik", M_bl[:, :3, :3], R_CONV[j])
        dst[:, j, :3, 3] = M_bl[:, :3, 3]
    return dst


def bl_arms_to_ue_global(dst_bl, G_ue_template, idx):
    """Write R5 Blender 54-bone arm/hand array (T, 54, 4, 4) back into UE 100x global array G_ue."""
    G_ue = G_ue_template.copy()
    T = len(dst_bl)
    for j, bn in enumerate(motion.bones):
        bi = idx[bn]
        M_bl = np.zeros((T, 4, 4), dtype="d"); M_bl[:, 3, 3] = 1.0
        M_bl[:, :3, :3] = np.einsum("tij,jk->tik", dst_bl[:, j, :3, :3], R_CONV_T[j])
        M_bl[:, :3, 3] = dst_bl[:, j, :3, 3]
        M_ue = np.einsum("ij,tjk,kl->til", F_FLIP, M_bl, F_FLIP)
        G_ue[:, bi, :3, :3] = M_ue[:, :3, :3] * 100.0
        G_ue[:, bi, :3, 3] = M_ue[:, :3, 3]
    return G_ue


def extract_r5_drum_source(clip_name):
    """Load approved QJB-201 R5 `reload_drum` or `reload_empty_drum` and precompute:
      - D_wpn_ue(t): SE(3) gun motion delta in UE world cm relative to R5 f0 (identity at f0 & f_end)
      - D_mag_bl(t): SE(3) drum motion delta in R5 Blender gun-local cm (for `reload_empty_drum`: f0..44=old seated, f45..end=new)
      - D_mag_hand_bl(t): SE(3) drum carried by left hand (`LMG201_Drum75` for tactical, `New_LMG201_Drum75` for empty!)
      - hl_in_drum_cyl(t): hand_l transform in QJB drum cylinder frame `F_drum_qjb(t)` (origin at QJB_CYL_CTR!)
      - el_in_wpn_bl(t): elbow hint position in R5 Blender gun-local cm
      - finger_l_local(t): dict of left-finger parent-local 3x3 rotations (exact R5 drum curls!)
    """
    z = np.load(R5_ANIM / "Poses" / f"{clip_name}.npz")
    bones = z["bones"].astype("d")
    actors = z["actors"].astype("d")
    t_arr = z["t"].astype("d") if "t" in z else (np.arange(len(bones), dtype="d") / 60.0)
    T = len(t_arr)

    body = actors[:, motion.PART_IDX["WPN_root"]]  # (T, 4, 4) in Blender cm
    inv_body = np.linalg.inv(body)

    # WPN_root motion delta in UE world cm (scale-free!)
    G_wpn_r5_ue_unit = np.einsum("ij,tjk,kl->til", F_FLIP, body, np.diag([-1.0, 1.0, 1.0, 1.0]))
    D_wpn_ue = G_wpn_r5_ue_unit @ np.linalg.inv(G_wpn_r5_ue_unit[0])[None]

    if clip_name == "reload_drum":
        a_sock = actors[:, motion.PART_IDX["LMG201_Drum75"]]
        a_hand = a_sock
    else:
        a_old = actors[:, motion.PART_IDX["LMG201_Drum75"]]
        a_new = actors[:, motion.PART_IDX["New_LMG201_Drum75"]]
        a_sock = a_old.copy()
        a_sock[45:] = a_new[45:]
        a_hand = a_new

    # Gun-local drum transform in R5 Blender cm: D_mag_bl(t) = inv(body(t)) @ a_drum(t)
    D_sock_bl = inv_body @ a_sock
    D_hand_bl = inv_body @ a_hand

    # QJB drum cylinder frame in world Blender cm: F_cyl_qjb(t) = a_hand(t) @ Translate(QJB_CYL_CTR)
    T_cyl_qjb = np.eye(4, dtype="d"); T_cyl_qjb[:3, 3] = QJB_CYL_CTR
    F_cyl_qjb = a_hand @ T_cyl_qjb[None]

    hl_bl = bones[:, motion.bidx["hand_l"]]
    hl_in_drum_cyl = np.linalg.inv(F_cyl_qjb) @ hl_bl

    # Also compute elbow hint in Blender gun-local cm and clavicle/shoulder reference
    el_w = bones[:, motion.bidx["lowerarm_l"], :3, 3]
    el_in_wpn_bl = np.einsum("tij,tj->ti", inv_body[:, :3, :3], el_w - body[:, :3, 3])
    er_w = bones[:, motion.bidx["lowerarm_r"], :3, 3]
    er_in_wpn_bl = np.einsum("tij,tj->ti", inv_body[:, :3, :3], er_w - body[:, :3, 3])

    # Left finger local rotations in Blender R5 space
    finger_l_loc = {}
    for bn in charge_rack._LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        finger_l_loc[bn] = np.einsum("tji,tjk->tik", bones[:, pj, :3, :3], bones[:, fj, :3, :3])

    # Camera rotation samples (from R5 actors[:, CAM_IDX]) for M4A1MW19Camera.inl
    cam_act = actors[:, motion.CAM_IDX]

    return {
        "T": T, "t": t_arr,
        "D_wpn_ue": D_wpn_ue,
        "D_sock_bl": D_sock_bl,
        "D_hand_bl": D_hand_bl,
        "hl_in_drum_cyl": hl_in_drum_cyl,
        "el_in_wpn_bl": el_in_wpn_bl,
        "er_in_wpn_bl": er_in_wpn_bl,
        "finger_l_loc": finger_l_loc,
        "cam_act": cam_act,
    }


def retarget_drum_clip_for_weapon(
    label, clip_name, platform, mesh_info, idle0, drum_sm, mount_mode,
    r5_src, existing_rde_npz=None,
):
    """Retarget approved R5 `reload_drum` or `reload_empty_drum` onto a target rifle/profile.
    platform: 'ak' (181f tactical / 249f empty w/ AK right-hand bolt rack)
           or 'ar' (181f tactical / 216f empty w/ AR/QBZ left-hand bolt-catch slap)
    """
    names, idx, parents, L_ref, G_ref, L_idle, G_idle = load_weapon_skel(mesh_info, idle0)
    B = len(names)
    bi_wpn = idx["WPN_root"]
    bi_mag = idx["WPN_SOCKET_Magazine"]
    bi_hl = idx["hand_l"]
    bi_hr = idx["hand_r"]

    cyl_W, R_W, Thk_W, M_mount = compute_drum_cyl(mesh_info, G_ref, G_idle, idx, drum_sm, mount_mode)

    # Load existing empty reload clip for Phase 2 authentic bolt rack / bolt-catch slap + open-bolt state
    L_ex = None
    G_ex = None
    if clip_name == "reload_empty_drum" and existing_rde_npz is not None:
        L_ex, _ = load_existing_npz_60hz(existing_rde_npz)
        G_ex = CT.fk_from_local(L_ex, parents)

    # Determine output frame count & R5 active range
    if clip_name == "reload_drum":
        T = 181  # 3.000s @ 60 Hz
        r5_len = 181
        splice_start = None
    elif platform == "ak":
        T = 249  # 4.133s @ 60 Hz (identical to existing AKM/A762/Saiga-12K!)
        r5_len = 249
        splice_start = 108  # blend R5 f108..128 -> existing AK f108..128 (AK bolt rack f168..183!)
        splice_end = 128
        ex_offset = 0
    else:  # platform == "ar" (M4A1, HK416, QBZ-191, M16A2)
        # Old clip: 284f (mag seated f176, bolt slap f211..216, end f283).
        # Splice R5 f0..107 + blend f108..126 into old f176..194 (offset = +68) + old f195..283 -> T = 216f (3.583s)!
        T = 216
        r5_len = 128
        splice_start = 108
        splice_end = 126
        ex_offset = 68  # new_f + 68 == old_f (so 108->176, 126->194, 145->213 bolt close, 215->283 idle!)

    t_arr = np.arange(T, dtype="d") / 60.0

    # --- 1. Build target weapon's R5-driven global poses for frames 0..min(T, r5_len)-1 ---
    # Starting from target weapon's exact idle[0] (G_idle)
    # Extract idle0 arm poses in Blender space (1, 54, 4, 4)
    dst_idle0 = ue_global_to_bl_arms(G_idle[None], idx)[0]
    finger_l_idle = {}
    for bn in charge_rack._LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        finger_l_idle[bn] = dst_idle0[pj, :3, :3].T @ dst_idle0[fj, :3, :3]
    finger_r_idle = {}
    for bn in charge_rack._LEFT_FINGER_ORDER:
        bn_r = bn[:-2] + "_r"
        fj = motion.bidx[bn_r]; pj = motion.bind_parents[fj]
        finger_r_idle[bn_r] = dst_idle0[pj, :3, :3].T @ dst_idle0[fj, :3, :3]

    # Target weapon's idle0 WPN_root (unit rotation, cm pos) in UE & Blender space
    Gw0_ue = G_idle[bi_wpn].copy()
    Gw0_ue_unit = np.eye(4, dtype="d")
    Gw0_ue_unit[:3, :3] = Gw0_ue[:3, :3] / 100.0
    Gw0_ue_unit[:3, 3] = Gw0_ue[:3, 3]
    # Note: WPN_root UE unit -> Blender gun body matrix: body_W_bl = F_FLIP @ Gw_ue_unit @ diag(-1,1,1,1)
    S_UE_TO_BL = np.diag([-1.0, 1.0, 1.0, 1.0])
    body_W0_bl = F_FLIP @ Gw0_ue_unit @ S_UE_TO_BL
    # Right hand locked to weapon pistol grip in Blender gun-local space
    hr_in_body_W0 = np.linalg.inv(body_W0_bl) @ dst_idle0[motion.bidx["hand_r"]]
    hl_in_body_W0 = np.linalg.inv(body_W0_bl) @ dst_idle0[motion.bidx["hand_l"]]
    el_in_body_W0 = (np.linalg.inv(body_W0_bl)[:3, :3] @ (dst_idle0[motion.bidx["lowerarm_l"], :3, 3] - body_W0_bl[:3, 3]))
    er_in_body_W0 = (np.linalg.inv(body_W0_bl)[:3, :3] @ (dst_idle0[motion.bidx["lowerarm_r"], :3, 3] - body_W0_bl[:3, 3]))

    # Active R5 window length
    K_r5 = min(T, len(r5_src["t"]))
    D_wpn_ue = r5_src["D_wpn_ue"][:K_r5]
    D_sock_bl = r5_src["D_sock_bl"][:K_r5]
    D_hand_bl = r5_src["D_hand_bl"][:K_r5]

    # Compute target weapon's WPN_root global transform across K_r5 frames
    Gw_W_ue_unit = D_wpn_ue @ Gw0_ue_unit[None]
    body_W_bl = np.einsum("ij,tjk,kl->til", F_FLIP, Gw_W_ue_unit, S_UE_TO_BL)

    # Pure drum-center rigid pivot mapping:
    # For each frame t, QJB drum cylinder center moves by dp_cyl = (R_m @ c_qjb + p_m) - c_qjb
    # Target weapon drum rotates by R_m around its OWN cylinder center c_W and translates by dp_cyl!
    def pivot_drum_delta(D_bl):
        Rm = D_bl[:, :3, :3]
        pm = D_bl[:, :3, 3]
        dp_cyl = np.einsum("tij,j->ti", Rm, QJB_CYL_CTR) + pm - QJB_CYL_CTR[None]
        T_out = np.zeros_like(D_bl)
        T_out[:, :3, :3] = Rm
        T_out[:, :3, 3] = (cyl_W[None] + dp_cyl) - np.einsum("tij,j->ti", Rm, cyl_W)
        T_out[:, 3, 3] = 1.0
        return T_out

    T_sock_W_bl = pivot_drum_delta(D_sock_bl)
    T_hand_W_bl = pivot_drum_delta(D_hand_bl)

    # Target weapon's carried drum cylinder frame in world Blender cm:
    T_cyl_W = np.eye(4, dtype="d"); T_cyl_W[:3, 3] = cyl_W
    F_cyl_W = body_W_bl @ T_hand_W_bl @ T_cyl_W[None]

    # Radial/thickness surface adjustment from QJB-201 (R=6.145, Thk=9.70) to target drum (R_W, Thk_W):
    dR = R_W - QJB_R
    dHalfT = 0.5 * (Thk_W - QJB_THK)
    t_r5 = t_arr[:K_r5]

    if clip_name == "reload_drum":
        # Smooth drum-engagement weights (0 at f0 & f180 -> exact 0.0000 cm seam to idle[0]!)
        w_drum = win_c2(t_r5, 0.06, 0.34, 2.02, 2.68)
        w_p1 = win_c2(t_r5, 0.30, 0.50, 0.94, 1.06)
        w_p2 = win_c2(t_r5, 1.00, 1.18, 1.92, 2.25)
    else:
        w_drum = win_c2(t_r5, 0.05, 0.32, 1.85, 2.12)
        w_p1 = np.zeros(K_r5, dtype="d")
        w_p2 = win_c2(t_r5, 0.25, 0.45, 1.82, 2.10)
    w_drum[0] = 0.0; w_drum[-1] = 0.0

    # Drum-local surface shift (in drum cylinder frame: +X right, +Y fwd, +Z up)
    if dR > 1.0:
        # Large 12-gauge drum (Saiga-12K, R=9.68cm, dR=+3.53cm):
        # Phase 1 (left-rear rim pull): shift outward -X and slightly -Z so palm hugs outer left rim cleanly
        surf_p1 = np.array([-0.88 * dR, -0.15 * dR + 0.5 * dHalfT, -0.35 * dR], dtype="d")
        # Phase 2 / Empty (under-drum cradle): shift downward -Z (bottom rim) and slightly -X (left wall)
        surf_p2 = np.array([-0.28 * dR, +0.40 * dHalfT, -0.95 * dR], dtype="d")
    else:
        # Standard DrumV2_MW19 (R=6.02cm, dR=-0.125cm, Thk=8.47cm, dHalfT=-0.615cm):
        # Gently pull fingers inward onto the slightly narrower Y face so zero air gap & zero clip!
        surf_p1 = np.array([-0.55 * dR, -0.45 * dHalfT, -0.30 * dR], dtype="d")
        surf_p2 = np.array([-0.30 * dR, -0.55 * dHalfT, -0.60 * dR], dtype="d")

    surf_shift = surf_p1[None] * w_p1[:, None] + surf_p2[None] * w_p2[:, None]

    # Target hand_l pose in Blender world cm during R5 drum choreography
    hl_in_cyl_adj = r5_src["hl_in_drum_cyl"][:K_r5].copy()
    hl_in_cyl_adj[:, :3, 3] += surf_shift
    hl_drum_w = F_cyl_W @ hl_in_cyl_adj
    hl_idle_w = body_W_bl @ hl_in_body_W0[None]
    hl_tgt = blend_mat4_se3(hl_idle_w, hl_drum_w, w_drum)

    # Smooth elbow hint blended from weapon idle[0] elbow -> R5 drum elbow (shifted with surf_shift)
    el_drum_w = body_W_bl[:, :3, 3] + np.einsum("tij,tj->ti", body_W_bl[:, :3, :3], r5_src["el_in_wpn_bl"][:K_r5])
    el_drum_w += np.einsum("tij,tj->ti", F_cyl_W[:, :3, :3], surf_shift * 0.65)
    el_idle_w = body_W_bl[:, :3, 3] + np.einsum("tij,j->ti", body_W_bl[:, :3, :3], el_in_body_W0)
    el_hint = el_idle_w * (1.0 - w_drum[:, None]) + el_drum_w * w_drum[:, None]

    # Cap wrist bend anatomically (<= 29 deg) during drum manipulation so wrist never pinches or kinks
    hl_tgt[:, :3, :3] = charge_rack.relax_wrist_bend(
        hl_tgt[:, :3, :3], hl_tgt[:, :3, 3] - el_hint, max_bend_deg=29.0, weight=w_drum,
    )

    # Blend left-hand finger curls cleanly: target weapon idle[0] foregrip/HG <-> approved R5 drum grasp curls!
    f_seq_l = {}
    for bn in charge_rack._LEFT_FINGER_ORDER:
        R_i = np.broadcast_to(finger_l_idle[bn], (K_r5, 3, 3))
        R_d = r5_src["finger_l_loc"][bn][:K_r5]
        f_seq_l[bn] = motion.turn(R_i, R_d, w_drum)

    # Right hand locked rigidly onto target weapon's pistol grip
    hr_tgt = body_W_bl @ hr_in_body_W0[None]
    er_hint = body_W_bl[:, :3, 3] + np.einsum("tij,j->ti", body_W_bl[:, :3, :3], er_in_body_W0)
    f_seq_r = {bn: np.broadcast_to(R_i, (K_r5, 3, 3)) for bn, R_i in finger_r_idle.items()}

    # Start from target weapon's idle0 torso/clavicle base and solve BOTH arms with exact 1-DOF elbow hinge IK!
    dst_r5 = np.broadcast_to(dst_idle0[None], (K_r5, len(motion.bones), 4, 4)).copy()
    dst_r5 = charge_rack.solve_arm_from_wrist(dst_r5, "r", hr_tgt, er_hint, charge_rack._fk_fingers(hr_tgt, f_seq_r, "r"))
    dst_r5 = charge_rack.solve_arm_from_wrist(dst_r5, "l", hl_tgt, el_hint, charge_rack._fk_fingers(hl_tgt, f_seq_l, "l"))
    dst_r5[0] = dst_idle0
    if clip_name == "reload_drum":
        dst_r5[-1] = dst_idle0

    # Convert R5 portion to UE 100x global G_ue_r5 and local L_ue_r5
    G_r5 = np.broadcast_to(G_idle[None], (K_r5, B, 4, 4)).copy()
    G_r5 = bl_arms_to_ue_global(dst_r5, G_r5, idx)
    G_r5[:, bi_wpn, :3, :3] = Gw_W_ue_unit[:, :3, :3] * 100.0
    G_r5[:, bi_wpn, :3, 3] = Gw_W_ue_unit[:, :3, 3]
    CT.enforce_ue_arm_twist(G_r5, idx, G_ref, "l")
    CT.enforce_ue_arm_twist(G_r5, idx, G_ref, "r")

    L_r5 = np.broadcast_to(L_idle[None], (K_r5, B, 4, 4)).copy()
    anim_indices = [idx[bn] for bn in motion.bones] + [bi_wpn]
    for bi in anim_indices:
        p = parents[bi]
        L_r5[:, bi] = G_r5[:, bi] if p < 0 else (np.linalg.inv(G_r5[:, p]) @ G_r5[:, bi])

    # Apply pure drum-center rigid pivot onto WPN_SOCKET_Magazine in UE WPN_root meters!
    D_sock_ue_m = np.einsum("ij,tjk,kl->til", M_BODY_CM_TO_WPN_UE_M, T_sock_W_bl, M_WPN_UE_M_TO_BODY_CM)
    L_r5[:, bi_mag] = np.einsum("tij,jk->tik", D_sock_ue_m, L_idle[bi_mag])

    # Preserve AR/QBZ open-bolt / engaged bolt-catch state at f0..K_r5-1 during empty reload Phase 1!
    if clip_name == "reload_empty_drum" and platform == "ar" and L_ex is not None:
        for bn in ("WPN_bolt", "WPN_BoltCatch", "WPN_ChargingHandle"):
            if bn in idx:
                L_r5[:, idx[bn]] = L_ex[0, idx[bn]][None]

    # --- 2. Assemble full clip (tactical = pure L_r5; empty = R5 Phase 1 + C2 splice into authentic Phase 2!) ---
    if clip_name == "reload_drum":
        L_out = L_r5
        L_out[0] = L_idle
        L_out[-1] = L_idle
    else:
        assert L_ex is not None and G_ex is not None
        L_out = np.zeros((T, B, 4, 4), dtype="d")
        L_out[:splice_start] = L_r5[:splice_start]
        # Pure existing Phase 2 tail (f = splice_end+1 .. T-1 -> old f = splice_end+1+ex_offset .. len(L_ex)-1)
        tail_n = T - (splice_end + 1)
        L_out[splice_end + 1:] = L_ex[splice_end + 1 + ex_offset: splice_end + 1 + ex_offset + tail_n]

        # Smooth C2-quintic SE(3) + exact 1-DOF arm IK splice over [splice_start .. splice_end]!
        # Why solve arms via IK over the splice instead of blindly blending local arm matrices?
        # Because blending wrist global poses + solving 1-DOF elbow IK guarantees ZERO bone length stretch
        # AND ZERO elbow twist pop across the splice!
        ns = splice_end - splice_start + 1
        alpha = quintic(np.linspace(0.0, 1.0, ns))

        G_r5_sp = CT.fk_from_local(L_r5[splice_start:splice_end + 1], parents)
        G_ex_sp = G_ex[splice_start + ex_offset: splice_end + 1 + ex_offset]

        # Blend WPN_root cleanly in UE global space
        G_sp = np.broadcast_to(G_idle[None], (ns, B, 4, 4)).copy()
        G_sp[:, bi_wpn] = blend_mat4_se3(G_r5_sp[:, bi_wpn], G_ex_sp[:, bi_wpn], alpha)

        # Convert both sides' arm/hand global poses to Blender space, SE(3)-blend hands + elbows + fingers + clavicles,
        # and solve exact 1-DOF elbow IK for BOTH arms!
        dst_a = ue_global_to_bl_arms(G_r5_sp, idx)
        dst_b = ue_global_to_bl_arms(G_ex_sp, idx)
        dst_sp = dst_a.copy()
        # Blend torso/clavicle roots cleanly
        for j, bn in enumerate(motion.bones):
            if bn in ("pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "clavicle_l", "clavicle_r"):
                dst_sp[:, j] = blend_mat4_se3(dst_a[:, j], dst_b[:, j], alpha)
        for side, f_list in (("l", charge_rack._LEFT_FINGER_ORDER), ("r", [b[:-2] + "_r" for b in charge_rack._LEFT_FINGER_ORDER])):
            jh = motion.bidx[f"hand_{side}"]
            je = motion.bidx[f"lowerarm_{side}"]
            ht = blend_mat4_se3(dst_a[:, jh], dst_b[:, jh], alpha)
            eh = dst_a[:, je, :3, 3] * (1.0 - alpha[:, None]) + dst_b[:, je, :3, 3] * alpha[:, None]
            f_seq = {}
            for bn in f_list:
                fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
                Ra = np.einsum("tji,tjk->tik", dst_a[:, pj, :3, :3], dst_a[:, fj, :3, :3])
                Rb = np.einsum("tji,tjk->tik", dst_b[:, pj, :3, :3], dst_b[:, fj, :3, :3])
                f_seq[bn] = motion.turn(Ra, Rb, alpha)
            dst_sp = charge_rack.solve_arm_from_wrist(dst_sp, side, ht, eh, charge_rack._fk_fingers(ht, f_seq, side))

        G_sp = bl_arms_to_ue_global(dst_sp, G_sp, idx)
        CT.enforce_ue_arm_twist(G_sp, idx, G_ref, "l")
        CT.enforce_ue_arm_twist(G_sp, idx, G_ref, "r")

        L_sp = L_ex[splice_start + ex_offset: splice_end + 1 + ex_offset].copy()
        for bi in anim_indices:
            p = parents[bi]
            L_sp[:, bi] = G_sp[:, bi] if p < 0 else (np.linalg.inv(G_sp[:, p]) @ G_sp[:, bi])
        # Magazine is already 100% seated at rest throughout [splice_start..end]
        L_sp[:, bi_mag] = L_idle[bi_mag][None]
        L_out[splice_start:splice_end + 1] = L_sp

        # Exact boundary pinning: f0 matches idle0 (with open bolt on AR!), f_end matches idle0!
        L_out[-1] = L_idle
        if platform == "ak":
            L_out[0] = L_idle
        else:
            L_out[0] = L_idle.copy()
            for bn in ("WPN_bolt", "WPN_BoltCatch", "WPN_ChargingHandle"):
                if bn in idx:
                    L_out[0, idx[bn]] = L_ex[0, idx[bn]]

    # --- 3. Audit full clip in UE global space & compute exact f45 KnockoutDrumRelativeTransform ---
    G_chk = CT.fk_from_local(L_out, parents)
    max_len_err = 0.0
    for side in ("l", "r"):
        bu = idx[f"upperarm_{side}"]; bl = idx[f"lowerarm_{side}"]; bh = idx[f"hand_{side}"]
        ru = np.linalg.norm(G_ref[bl, :3, 3] - G_ref[bu, :3, 3])
        rl = np.linalg.norm(G_ref[bh, :3, 3] - G_ref[bl, :3, 3])
        du = np.linalg.norm(G_chk[:, bl, :3, 3] - G_chk[:, bu, :3, 3], axis=-1)
        dl = np.linalg.norm(G_chk[:, bh, :3, 3] - G_chk[:, bl, :3, 3], axis=-1)
        max_len_err = max(max_len_err, float(np.max(np.abs(du - ru) / ru) * 100.0), float(np.max(np.abs(dl - rl) / rl) * 100.0))

    # Seam check against idle0 on WPN_root, hand_l, hand_r
    seam0 = max(float(np.linalg.norm(G_chk[0, idx[b], :3, 3] - G_idle[idx[b], :3, 3])) for b in ("WPN_root", "hand_l", "hand_r"))
    seam1 = max(float(np.linalg.norm(G_chk[-1, idx[b], :3, 3] - G_idle[idx[b], :3, 3])) for b in ("WPN_root", "hand_l", "hand_r"))
    # Max single-frame jump on hand_l (detects any splice snap!)
    hl_vel = np.linalg.norm(np.diff(G_chk[:, bi_hl, :3, 3], axis=0), axis=-1)
    max_step_hl = float(np.max(hl_vel))
    max_step_f = int(np.argmax(hl_vel))

    knockout_xf = None
    if clip_name == "reload_empty_drum":
        # Exact hand_l-local transform of incoming drum at f45:
        # G_ue[45, hand_l] @ M_knockout == G_ue[45, WPN_SOCKET_Magazine] @ M_mount
        M_k = np.linalg.inv(G_chk[45, bi_hl]) @ G_chk[45, bi_mag] @ M_mount
        pk, qk, sk = CT.mat4_to_trs(M_k)
        # Recompose and check round-trip handoff error in mm!
        M_k_rec = make_mat4(pk, qk, sk)
        err_mat = (G_chk[45, bi_hl] @ M_k_rec) - (G_chk[45, bi_mag] @ M_mount)
        handoff_err_mm = float(np.linalg.norm(err_mat[:3, 3]) * 10.0)
        assert handoff_err_mm < 0.01, f"{label} knockout handoff err={handoff_err_mm:.4f}mm"
        knockout_xf = {
            "pos": [round(float(x), 6) for x in pk],
            "quat_xyzw": [round(float(x), 6) for x in qk],
            "scl": [round(float(x), 6) for x in sk],
            "handoff_err_mm": round(handoff_err_mm, 5),
        }

    # Pack local transforms into float32 (pos, rot, scl)
    pos, rot, scl = CT.pack_local_mat4(L_out, f"{label}_{clip_name}")
    out_npz = OUT_DIR / f"{label}_{clip_name}.npz"
    np.savez_compressed(
        out_npz,
        pos=pos, rot=rot, scl=scl,
        bone_names=np.array(names),
        fps=np.float32(60.0),
        duration=np.float32((T - 1) / 60.0),
    )

    stats = {
        "label": label, "clip": clip_name, "platform": platform,
        "frames": T, "dur": round((T - 1) / 60.0, 4),
        "max_arm_len_err_pct": round(max_len_err, 5),
        "seam0_cm": round(seam0, 5), "seam1_cm": round(seam1, 5),
        "max_hl_step_cm": round(max_step_hl, 3), "max_hl_step_f": max_step_f,
        "npz": str(out_npz),
    }
    if knockout_xf:
        stats["knockout_xform"] = knockout_xf
    return stats


def build_m4_drum_camera(r5_rd, r5_rde):
    """Build updated 60Hz M4A1MW19Camera.inl ReloadDrum (181f) & ReloadEmptyDrum (216f) samples!
    Matches R5 ReloadDrum (181f) and R5 f0..107 + C2 splice f108..126 + M4 bolt-slap tail f195..283!
    """
    # Extract existing M4A1MW19Camera::ReloadEmptyDrum samples from M4A1MW19Camera.inl
    import re
    inl_txt = (PRJ / "Source" / "FPSGAME" / "Weapons" / "M4A1MW19Camera.inl").read_text(encoding="utf8")
    m = re.search(r"ReloadEmptyDrum\[\]\s*=\s*\{(.*?)\};", inl_txt, re.S)
    assert m, "Missing ReloadEmptyDrum in M4A1MW19Camera.inl"
    old_rde = np.array([[int(a), int(b), int(c)] for a, b, c in re.findall(r"\{(-?\d+),(-?\d+),(-?\d+)\}", m.group(1))], dtype="d")
    assert len(old_rde) in (216, 284), f"Expected 216 or 284 old M4 ReloadEmptyDrum camera samples, got {len(old_rde)}"
    off_tail = 68 if len(old_rde) == 284 else 0

    # Extract R5 QJB-201 camera samples from LMG201MW19Camera.inl (already exact UE Roll/Pitch/Yaw * 100 int16!)
    lmg_inl = (PRJ / "Source" / "FPSGAME" / "Weapons" / "LMG201MW19Camera.inl").read_text(encoding="utf8")
    def read_arr(txt, arr_name):
        mm = re.search(rf"{arr_name}\[\]\s*=\s*\{{(.*?)\}};", txt, re.S)
        assert mm, f"Missing {arr_name}"
        return np.array([[int(a), int(b), int(c)] for a, b, c in re.findall(r"\{(-?\d+),(-?\d+),(-?\d+)\}", mm.group(1))], dtype="d")

    new_rd = read_arr(lmg_inl, "ReloadDrum")
    r5_rde_cam = read_arr(lmg_inl, "ReloadEmptyDrum")
    assert len(new_rd) == 181

    # Splice M4 ReloadEmptyDrum (216 samples): f0..107 = R5, f108..126 = C2 blend into tail, f127..215 = bolt-slap tail
    new_rde = np.zeros((216, 3), dtype="d")
    new_rde[:108] = r5_rde_cam[:108]
    a = quintic(np.linspace(0.0, 1.0, 19))[:, None]
    new_rde[108:127] = r5_rde_cam[108:127] * (1.0 - a) + old_rde[108 + off_tail:127 + off_tail] * a
    new_rde[127:] = old_rde[127 + off_tail:216 + off_tail]
    new_rde[0] = 0.0; new_rde[-1] = 0.0
    return np.rint(new_rd).astype(int).tolist(), np.rint(new_rde).astype(int).tolist()


def main():
    print("Loading approved QJB-201 R5 drum sources...", flush=True)
    r5_rd = extract_r5_drum_source("reload_drum")
    r5_rde = extract_r5_drum_source("reload_empty_drum")

    manifest = {"clips": [], "knockout_xforms": {}, "m4_camera": {}}
    worst_len = 0.0
    worst_seam = 0.0

    def run_pair(label, platform, mesh_info, idle0, drum_sm, mount_mode, ue_rd_path, ue_rde_path, existing_rde_npz, sk_path, kxf_key=None):
        nonlocal worst_len, worst_seam
        for cname, r5_s, ue_p, ex_p in [
            ("reload_drum", r5_rd, ue_rd_path, None),
            ("reload_empty_drum", r5_rde, ue_rde_path, existing_rde_npz),
        ]:
            st = retarget_drum_clip_for_weapon(label, cname, platform, mesh_info, idle0, drum_sm, mount_mode, r5_s, ex_p)
            st["ue_anim_path"] = ue_p
            st["ue_mesh_path"] = sk_path
            manifest["clips"].append(st)
            worst_len = max(worst_len, st["max_arm_len_err_pct"])
            worst_seam = max(worst_seam, st["seam0_cm"], st["seam1_cm"])
            if cname == "reload_empty_drum" and kxf_key and kxf_key not in manifest["knockout_xforms"]:
                manifest["knockout_xforms"][kxf_key] = st["knockout_xform"]
            assert st["max_arm_len_err_pct"] < 0.08, f"Arm len err too high on {label}_{cname}: {st}"
            assert st["seam0_cm"] < 1e-3 and st["seam1_cm"] < 1e-3, f"Seam err on {label}_{cname}: {st}"

    # 1. AKM & A762 (AK platform)
    for rk, fam, uedef in [("akm", "AKM", "ue_akm"), ("a762", "A762", "ue_a762")]:
        r = PROBE["rifles"][rk]
        run_pair(
            rk, "ak", r["mesh"], r["idle0"], r["drum_sm"], "socket_001",
            f"/Game/Weapons/AKM_MW19_R1/{fam}/Animations/A_{fam}_MW19_reload_drum",
            f"/Game/Weapons/AKM_MW19_R1/{fam}/Animations/A_{fam}_MW19_reload_empty_drum",
            EXISTING / f"{rk}_reload_empty_drum.npz",
            r["mesh"]["mesh"], kxf_key=uedef,
        )
        print(f"  OK {rk:16s} (2 clips, kxf={manifest['knockout_xforms'][uedef]['pos']})", flush=True)

    # 2. Saiga-12K AKM_R2 (ALL 6 grip families -> 12 clips!)
    rs = PROBE["rifles"]["saiga12k"]
    for gf in ("base", "angled", "vertical", "tactical_vertical", "canted", "prism"):
        run_pair(
            f"saiga12k_{gf}", "ak", rs["mesh"], SAIGA_R2[gf]["idle0"], rs["drum_sm"], "socket_001",
            f"/Game/Weapons/Saiga12K/AKM_R2/{gf}/A_S12K_{gf}_reload_drum",
            f"/Game/Weapons/Saiga12K/AKM_R2/{gf}/A_S12K_{gf}_reload_empty_drum",
            EXISTING / f"saiga12k_r2_{gf}_reload_empty_drum.npz",
            rs["mesh"]["mesh"], kxf_key="ue_saiga12k" if gf == "base" else None,
        )
    print(f"  OK {'saiga12k (6x)':16s} (12 clips, kxf={manifest['knockout_xforms']['ue_saiga12k']['pos']})", flush=True)

    # 3. M4A1, HK416, QBZ-191 (AR/QBZ platform -> 6 clips!)
    for rk, fam, uedef, mm in [
        ("m4a1", "M4A1", "ue_m4a1", "inv_bind_mag"),
        ("hk416", "HK416", "ue_hk416", "inv_bind_mag"),
        ("qbz191", "QBZ191", "ue_qbz191", "socket_001"),
    ]:
        r = PROBE["rifles"][rk]
        run_pair(
            rk, "ar", r["mesh"], r["idle0"], r["drum_sm"], mm,
            f"/Game/Weapons/M4A1_MW19_R8/{fam}/Animations/A_{fam}_MW19_reload_drum",
            f"/Game/Weapons/M4A1_MW19_R8/{fam}/Animations/A_{fam}_MW19_reload_empty_drum",
            EXISTING / f"{rk}_reload_empty_drum.npz",
            r["mesh"]["mesh"], kxf_key=uedef,
        )
        print(f"  OK {rk:16s} (2 clips, kxf={manifest['knockout_xforms'][uedef]['pos']})", flush=True)

    # 4. M16A2 MW19_R1 (ALL 3 bodies x 6 grips = 18 profiles -> 36 clips!)
    m16_drum = PROBE["m16"]["drum_sm"]
    for bk in ("OT", "DV", "AO"):
        mi = PROBE["m16"]["bodies"][bk]
        for gk in ("base", "angled", "vertical", "tactical_vertical", "canted", "prism"):
            prof = f"{bk}_{gk}"
            run_pair(
                f"m16_{prof}", "ar", mi, PROBE["m16"]["profiles"][prof]["idle0"], m16_drum, "inv_bind_mag",
                f"/Game/Weapons/M16A2/MW19_R1/{prof}/A_M16_{prof}_reload_drum",
                f"/Game/Weapons/M16A2/MW19_R1/{prof}/A_M16_{prof}_reload_empty_drum",
                EXISTING / f"m16_{prof}_reload_empty_drum.npz",
                mi["mesh"], kxf_key=f"ue_m16a2_{bk}" if gk == "base" else None,
            )
    print(f"  OK {'m16a2 (18x)':16s} (36 clips, OT kxf={manifest['knockout_xforms']['ue_m16a2_OT']['pos']})", flush=True)

    # Build updated M4A1MW19Camera.inl drum camera tracks
    rd_cam, rde_cam = build_m4_drum_camera(r5_rd, r5_rde)
    manifest["m4_camera"] = {"ReloadDrum": rd_cam, "ReloadEmptyDrum": rde_cam}

    out_json = OUT_WORK / "drum_rifles_manifest.json"
    out_json.write_text(json.dumps(manifest, indent=2), encoding="utf8")

    # Summary audit
    max_step = max((c["max_hl_step_cm"], c["label"], c["clip"], c["max_hl_step_f"]) for c in manifest["clips"])
    print(f"\nALL_58_DRUM_CLIPS_DONE count={len(manifest['clips'])} worst_arm_len_err={worst_len:.5f}% "
          f"worst_seam={worst_seam:.5f}cm max_hl_step={max_step[0]:.2f}cm ({max_step[1]}_{max_step[2]}@f{max_step[3]})", flush=True)
    for k, v in manifest["knockout_xforms"].items():
        print(f"  KXF {k:14s}: pos={v['pos']} quat={v['quat_xyzw']} scl={v['scl']} err={v['handoff_err_mm']}mm", flush=True)


if __name__ == "__main__":
    main()
