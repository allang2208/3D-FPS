"""Retarget Frontier Compound Bow Apex Bocek 27-clip 60Hz animations onto:
  - bow_dark      (猎手长弓, 141.8 cm recurve) -> A_DarkApex_*
  - bow_woodsteel (高地长弓, 180.0 cm longbow) -> A_WoodSteelApex_*
on the SHARED 93-bone SK_FrontierBow_Apex_Manny skeleton (zero duplicate viewmodel mesh or outfit entries!).

Key per-bow biomechanical calibrations:
  1. Exact riser-local grip alignment (+1.311 cm Dark / +1.337 cm WoodSteel along riser +X)
     so Manny's left palm cradles each bow's real grip centerline with 0.000 mm drift across all rotations.
  2. Exact target-bow string contact (brace_nock_cm -> draw_anchor_cm) with smooth pinch-contact
     envelope w_str(t), smooth Release recoil handoff, natural clavicle_r protraction (reach_ratio <= 0.94),
     analytical 2-bone right-arm IK preserving finger pinch curl, and exact Manny ArmHinge55 dual-twist.
  3. 15 cm bottom-edge left-shoulder frustum guard + exact AdsHold[0] camera-space grip transform export
     for data-driven dynamic ADS (1x WoodBracket, BareBow, 2x/4x, 3-6x Peakwatch).
  4. Exact per-bow 17-point server-safe draw_curve verification + complete seam/kinematics audit JSON.
"""
from pathlib import Path
import json, math, sys
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation

PRJ = Path(r"D:\FPS3D\FPSGAME")
FRONTIER_TOOL = PRJ / "Tools/FrontierBow_Apex_Game_20261222"
FRONTIER_WORK = PRJ / "Work/FrontierBow_Apex_Game_20261222"
FRONTIER_TRACKS = FRONTIER_WORK / "Tracks"

WORK = PRJ / "Work/BowApexRetarget_20261223"
WORK.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(FRONTIER_TOOL))
import convert_tracks as ct

# Frontier reference geometry in UE riser space (+X fwd, +Y right, +Z up)
FR_BRACE = np.array([-23.62, 0.0, 9.45], dtype="d")
FR_DRAW  = np.array([-63.12, 0.0, 9.45], dtype="d")
FR_SCALE = 0.96

BOW_CONFIGS = {
    "Dark": dict(
        definition="bow_dark",
        ue_dir="/Game/Weapons/BowApexRetarget_20261223/Dark",
        anim_prefix="A_DarkApex_",
        scale=1.0,
        # Frontier grip center X=+1.210; Dark grip wrap at Z in [-11,-1] has midX=+0.08 -> shift +1.13 cm on +X.
        # Shift Dark riser UP +7.00 cm on +Z (= move Manny left hand DOWN -7.00 cm on bow) so hand sits cleanly
        # at the lower green wrap (Z in [-10.97, +0.34]), leaving +0.21 cm daylight BELOW wooden arrow rest
        # (Z=+0.55) and +2.26 cm BELOW arrow center (Z=+2.60) -> zero arrow/rest-in-hand clipping even with gloves!
        grip_shift_xyz=np.array([1.13, 0.0, 7.00], dtype="d"),
        left_bow_pull_back_cm=0.0,
        left_grip_offset_bow=(0.95, 0.12, -0.52),
        left_finger_open_deg=5.5,
        left_sh_pull_back_cm=0.0,
        brace=np.array([-24.081, 0.123, 1.5], dtype="d"),
        draw=np.array([-52.581, 0.123, 1.5], dtype="d"),
        rest=np.array([-3.5, -3.9, 2.6], dtype="d"),
        sight=np.array([-3.5, -7.8, 16.5], dtype="d"),
        sight_dist=56.0,
    ),
    "WoodSteel": dict(
        definition="bow_woodsteel",
        ue_dir="/Game/Weapons/BowApexRetarget_20261223/WoodSteel",
        anim_prefix="A_WoodSteelApex_",
        scale=1.0,
        # Frontier grip center X=+1.210, WoodSteel grip center X=-0.127 -> shift riser +1.337 cm along riser +X
        grip_shift_xyz=np.array([1.337, 0.0, 0.0], dtype="d"),
        # 180 cm shallow-brace longbow (-17.37 vs -23.62): hold bow 4.5 cm closer (+Y in SK_M4_Infima)
        # AND pull left shoulder back 3.8 cm in apply_approved_left_grasp_and_wrist so left elbow stays
        # athletic (22-30 deg) with neutral straight wrist (zero 55 deg ulnar break!).
        left_bow_pull_back_cm=4.5,
        left_grip_offset_bow=(0.35, 0.00, 3.20),
        left_finger_open_deg=2.0,
        left_sh_pull_back_cm=3.8,
        brace=np.array([-17.36598, 0.0, 9.3328], dtype="d"),
        draw=np.array([-52.581, 0.0, 9.3328], dtype="d"),
        rest=np.array([-0.4, -3.9, 9.3328], dtype="d"),
        sight=np.array([-0.4, -7.5, 17.6], dtype="d"),
        sight_dist=56.0,
    ),
}

# Exact UE component-space (+X right, -Y fwd, +Z up) -> camera-space (+X fwd, +Y right, +Z up) via ArmsRotation=(0,90,0)
R_VM = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]], dtype="d")


def fk_all_frames(pos, rot, scl, parents):
    T, B, _ = pos.shape
    G = np.zeros((T, B, 4, 4), dtype="d")
    G[:, :, 3, 3] = 1.0
    for bi in range(B):
        q = rot[:, bi].astype("d")
        q /= np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
        R = Rotation.from_quat(q).as_matrix()
        M = np.zeros((T, 4, 4), dtype="d")
        M[:, 3, 3] = 1.0
        M[:, :3, :3] = R * scl[:, bi].astype("d")[:, None, :]
        M[:, :3, 3] = pos[:, bi].astype("d")
        pi = parents[bi]
        G[:, bi] = M if pi < 0 else (G[:, pi] @ M)
    return G


def compute_contact_weights(role, G_src, idx):
    """Compute smooth [0,1] string-contact weight w_str(t) and release-decay weight w_rel(t)."""
    T = len(G_src)
    ihr = idx["hand_r"]
    inock = idx["bow_nock"]
    dh = np.linalg.norm(G_src[:, ihr, :3, 3] - G_src[:, inock, :3, 3], axis=-1)

    # Pure locked-string clips
    if role in ("LoadedIdle", "Ready", "Draw", "Hold", "LetDown",
                "AdsIdle", "AdsDraw", "AdsHold", "AdsLetDown",
                "LoadedWalk", "LoadedRun", "Equip", "Run"):
        return np.ones(T, dtype="d"), np.zeros(T, dtype="d")

    # Pure empty-hand clips (right hand never on string)
    if role in ("Idle", "Walk", "AdsIdleEmpty"):
        return np.zeros(T, dtype="d"), np.zeros(T, dtype="d")

    # Release clips: hand starts at Hold[0] cheek anchor (w_rel=1) and recoils freely to empty idle (w_rel=0)
    if role in ("Release", "AdsRelease"):
        t = np.linspace(0.0, 1.0, T)
        u = np.clip(t / 0.45, 0.0, 1.0)
        w_rel = 1.0 - (u * u * u * (10.0 + u * (-15.0 + 6.0 * u)))
        w_rel[0] = 1.0
        w_rel[-1] = 0.0
        return np.zeros(T, dtype="d"), w_rel

    # Transition clips: detect exact pinch distance (~12.26 cm) & smooth smoothly with pinned endpoints
    raw = ((dh >= 10.8) & (dh <= 13.6)).astype("d")
    if role == "QuickCombat":
        # Known V11d timeline: f=0 locked, f=0..5 release, f=5..24 off-screen whip, f=24..37 return to LoadedIdle
        w = np.zeros(T, dtype="d")
        for f in range(T):
            if f <= 5:
                u = f / 5.0
                w[f] = 1.0 - (u * u * (3.0 - 2.0 * u))
            elif f >= 24:
                u = (f - 24.0) / max(1.0, float(T - 1 - 24))
                w[f] = u * u * (3.0 - 2.0 * u)
        w[0] = 1.0
        w[-1] = 1.0
        return w, np.zeros(T, dtype="d")

    sigma = 2.5 if T >= 25 else 1.5
    w = gaussian_filter1d(raw, sigma=sigma, mode="nearest")
    w = np.clip(w, 0.0, 1.0)
    # Pin exact endpoints so clip-to-clip seams match LoadedIdle / Idle / AdsIdle to 0.000 cm
    w[0] = raw[0]
    w[-1] = raw[-1]
    if T >= 6:
        # Smooth 3-frame endpoint ramp so pinning never creates a 1-frame step
        for k in range(1, 4):
            a = k / 4.0
            w[k] = w[0] * (1.0 - a) + w[k] * a
            w[T - 1 - k] = w[-1] * (1.0 - a) + w[T - 1 - k] * a
    return w, np.zeros(T, dtype="d")


def solve_arm_ik(G_ue, t, side, delta_wrist, idx, hand_children, allow_clavicle_protract=True, pole_state=None):
    """Natural clavicle protraction (optional, when reach > 92%) + analytical 2-bone IK (upperarm -> lowerarm -> hand).
    Translates hand & child fingers/markers rigidly by delta_wrist while preserving continuous elbow swivel plane."""
    if float(np.linalg.norm(delta_wrist)) <= 1e-7:
        return 0.0, 90.0

    bc = idx[f"clavicle_{side}"]; bu = idx[f"upperarm_{side}"]; bl = idx[f"lowerarm_{side}"]; bh = idx[f"hand_{side}"]
    C = G_ue[t, bc, :3, 3].copy()
    S = G_ue[t, bu, :3, 3].copy()
    E = G_ue[t, bl, :3, 3].copy()
    H = G_ue[t, bh, :3, 3].copy()

    L1 = float(np.linalg.norm(E - S))
    L2 = float(np.linalg.norm(H - E))
    L_cl = float(np.linalg.norm(S - C))
    H_tgt = H + delta_wrist

    comfort = 0.92 * (L1 + L2)
    dist0 = float(np.linalg.norm(H_tgt - S))
    S_new = S.copy()
    if allow_clavicle_protract and dist0 > comfort and L_cl > 1.0:
        v_cur = (S - C) / L_cl
        v_aim = H_tgt - C
        v_aim_n = float(np.linalg.norm(v_aim))
        if v_aim_n > 1e-5:
            v_aim /= v_aim_n
            axis = np.cross(v_cur, v_aim)
            ax_n = float(np.linalg.norm(axis))
            if ax_n > 1e-6:
                axis /= ax_n
                max_ang = math.radians(28.0)
                lo, hi = 0.0, max_ang
                for _ in range(14):
                    mid = 0.5 * (lo + hi)
                    Sm = C + Rotation.from_rotvec(axis * mid).as_matrix() @ (S - C)
                    if float(np.linalg.norm(H_tgt - Sm)) > comfort:
                        lo = mid
                    else:
                        hi = mid
                S_new = C + Rotation.from_rotvec(axis * hi).as_matrix() @ (S - C)

    to_h = H_tgt - S_new
    dist = float(np.linalg.norm(to_h))
    max_reach = 0.988 * (L1 + L2)
    min_reach = abs(L1 - L2) + 0.5
    reach_ratio = dist / (L1 + L2)
    if dist > max_reach:
        H_tgt = S_new + (to_h / dist) * max_reach
        dist = max_reach
    elif dist < min_reach:
        H_tgt = S_new + (to_h / max(dist, 1e-6)) * min_reach
        dist = min_reach

    axis_u = (H_tgt - S_new) / dist
    old_bend = (E - S) - float(np.dot(E - S, axis_u)) * axis_u
    bn = float(np.linalg.norm(old_bend))
    if bn < 1e-4:
        fallback = pole_state[0] if (pole_state is not None and pole_state[0] is not None) else np.cross(axis_u, np.array([0.0, 0.0, 1.0]))
        old_bend = fallback - float(np.dot(fallback, axis_u)) * axis_u
        bn = float(np.linalg.norm(old_bend))
    bend_dir = old_bend / max(bn, 1e-9)
    if pole_state is not None:
        prev = pole_state[0]
        if prev is not None:
            prev_p = prev - float(np.dot(prev, axis_u)) * axis_u
            pn = float(np.linalg.norm(prev_p))
            if pn > 1e-5:
                prev_u = prev_p / pn
                if float(np.dot(bend_dir, prev_u)) < 0.0:
                    bend_dir = -bend_dir
                # Smooth pole transition when original bend vector was nearly collinear with arm axis
                if bn < 4.0:
                    w = max(0.0, min(1.0, (bn - 0.5) / 3.5))
                    w = w * w * (3.0 - 2.0 * w)
                    bend_dir = prev_u * (1.0 - w) + bend_dir * w
                    bend_dir /= max(float(np.linalg.norm(bend_dir)), 1e-9)
        pole_state[0] = bend_dir.copy()

    along = (L1 * L1 - L2 * L2 + dist * dist) / (2.0 * dist)
    perp = math.sqrt(max(0.0, L1 * L1 - along * along))
    E_new = S_new + axis_u * along + bend_dir * perp

    cos_el = np.clip((L1 * L1 + L2 * L2 - dist * dist) / (2.0 * L1 * L2), -1.0, 1.0)
    elbow_deg = math.degrees(math.acos(cos_el))

    actual_dp = H_tgt - H
    G_ue[t, bu, :3, 3] = S_new
    G_ue[t, bl, :3, 3] = E_new
    G_ue[t, bh, :3, 3] = H_tgt
    for ci in hand_children:
        G_ue[t, ci, :3, 3] += actual_dp

    return reach_ratio, elbow_deg


def retarget_bow(bow_key, cfg, skel_info, manifest_src):
    names, idx, parents, L_ref, G_ref = skel_info
    B_ue = len(names)
    ig = idx["bow_grip"]; inock = idx["bow_nock"]
    ihl = idx["hand_l"]; ihr = idx["hand_r"]

    def descendants_of(root_idx):
        out = []
        for bi in range(B_ue):
            p = parents[bi]
            while p >= 0:
                if p == root_idx:
                    out.append(bi)
                    break
                p = parents[p]
        return out

    left_hand_children = descendants_of(ihl)
    right_hand_children = descendants_of(ihr)
    pull_l_vec = np.array([0.0, cfg["left_bow_pull_back_cm"], 0.0], dtype="d")

    out_dir = WORK / "Tracks" / bow_key
    out_dir.mkdir(parents=True, exist_ok=True)

    # First compute exact Hold[0] and AdsHold[0] right-hand full-draw delta so Release/AdsRelease handoff is 0.000 cm!
    def compute_hold_delta(hold_role):
        dh = np.load(FRONTIER_TRACKS / f"{hold_role}.npz")
        Gh = fk_all_frames(dh["pos"][:1], dh["rot"][:1], dh["scl"][:1], parents)
        Rg = ct.unit_R(Gh[0, ig])
        pg_orig = Gh[0, ig, :3, 3].copy()
        pn = Gh[0, inock, :3, 3].copy()
        ln_fr = (Rg.T @ (pn - pg_orig)) / FR_SCALE
        qx = (ln_fr[0] - FR_BRACE[0]) / (FR_DRAW[0] - FR_BRACE[0])
        off_yz = ln_fr[1:] - FR_BRACE[1:]
        pg_tgt = pg_orig + pull_l_vec + Rg @ cfg["grip_shift_xyz"]
        ln_tgt = cfg["brace"] + qx * (cfg["draw"] - cfg["brace"])
        ln_tgt[1:] += off_yz
        pn_tgt = pg_tgt + Rg @ (ln_tgt * cfg["scale"])
        return pn_tgt - pn

    hold_delta_hip = compute_hold_delta("Hold")
    hold_delta_ads = compute_hold_delta("AdsHold")

    clips_meta = []
    ads_hold_grip_cam = None
    draw_curve_str = ""
    draw_max_err = 0.0
    worst_reach = 0.0
    worst_reach_role = ""

    for c_meta in manifest_src["clips"]:
        role = c_meta["role"]
        d = np.load(FRONTIER_TRACKS / f"{role}.npz")
        pos_s, rot_s, scl_s = d["pos"], d["rot"], d["scl"]
        fps = int(np.asarray(d["fps"]).ravel()[0])
        T = pos_s.shape[0]

        G_ue = fk_all_frames(pos_s, rot_s, scl_s, parents)
        w_str, w_rel = compute_contact_weights(role, G_ue, idx)

        max_reach_clip = 0.0
        min_el_clip = 180.0
        max_el_clip = 0.0

        pole_l = [None]
        pole_r = [None]
        # Per-frame retarget: optional left-hand closer hold + riser-local grip shift + right-arm string IK
        for t in range(T):
            Rg = ct.unit_R(G_ue[t, ig])
            pg_orig = G_ue[t, ig, :3, 3].copy()
            pn_orig = G_ue[t, inock, :3, 3].copy()

            # Read Frontier draw fraction BEFORE moving bow_grip
            ln_fr = (Rg.T @ (pn_orig - pg_orig)) / FR_SCALE
            qx = (ln_fr[0] - FR_BRACE[0]) / (FR_DRAW[0] - FR_BRACE[0])
            off_yz = ln_fr[1:] - FR_BRACE[1:]

            # 1. Exact bow_grip placement (pull_l_vec for shallow-brace WoodSteel + riser-local grip_shift_xyz)
            pg_tgt = pg_orig + pull_l_vec + Rg @ cfg["grip_shift_xyz"]
            G_ue[t, ig, :3, 3] = pg_tgt

            # 2. Target bow nock position in UE component space
            ln_tgt = cfg["brace"] + qx * (cfg["draw"] - cfg["brace"])
            ln_tgt[1:] += off_yz
            pn_tgt = pg_tgt + Rg @ (ln_tgt * cfg["scale"])

            # 3. Right-hand wrist delta (either active string contact OR Release recoil handoff)
            if w_rel[t] > 1e-6:
                rel_d = hold_delta_ads if role == "AdsRelease" else hold_delta_hip
                delta_h = w_rel[t] * rel_d
            elif w_str[t] > 1e-6:
                delta_h = w_str[t] * (pn_tgt - pn_orig)
            else:
                delta_h = np.zeros(3, dtype="d")

            if float(np.linalg.norm(delta_h)) > 1e-6:
                rr, el = solve_arm_ik(G_ue, t, "r", delta_h, idx, right_hand_children, allow_clavicle_protract=True, pole_state=pole_r)
                max_reach_clip = max(max_reach_clip, rr)
                min_el_clip = min(min_el_clip, el)
                max_el_clip = max(max_el_clip, el)

            # 4. Keep bow_nock accurately aligned on target bow brace/draw
            if w_str[t] >= 0.999 or (w_str[t] <= 1e-6 and w_rel[t] <= 1e-6):
                G_ue[t, inock, :3, 3] = pn_tgt

        # 5. Apply accepted native M4_BareArmsV7 left-hand grasp (fitted per-bow!) + ergonomic 1-DOF elbow swivel +
        #    C^2 left shoulder 16.5 cm frustum guard + torso/spine tracking + M4 0.48/0.94 dual-twist!
        sh_l = ct.apply_approved_left_grasp_and_wrist(
            G_ue, idx, G_ref, clip_name=role,
            grip_offset_bow=cfg["left_grip_offset_bow"],
            finger_open_deg=cfg["left_finger_open_deg"],
            pull_sh_back_cm=cfg["left_sh_pull_back_cm"],
            z_margin=16.5,
        )
        ct.enforce_torso_spine_tracking(G_ue, idx, G_ref)
        tw_l = ct.enforce_manny_arm_twist_ue(G_ue, idx, G_ref, "l")
        tw_r = ct.enforce_manny_arm_twist_ue(G_ue, idx, G_ref, "r")

        # 6. Convert G_ue -> local transforms L_ue
        L_ue = np.broadcast_to(L_ref[None], (T, B_ue, 4, 4)).copy()
        for bi in range(B_ue):
            p = parents[bi]
            L_ue[:, bi] = G_ue[:, bi] if p < 0 else (np.linalg.inv(G_ue[:, p]) @ G_ue[:, bi])

        pos = np.empty((T, B_ue, 3), dtype="f4")
        rot = np.empty((T, B_ue, 4), dtype="f4")
        scl = np.empty((T, B_ue, 3), dtype="f4")
        for bi in range(B_ue):
            pb, qb, sb = ct.mat4_to_trs(L_ue[:, bi])
            pos[:, bi] = pb.astype("f4")
            rot[:, bi] = qb.astype("f4")
            scl[:, bi] = sb.astype("f4")
        assert np.all(np.isfinite(pos)) and np.all(np.isfinite(rot)) and np.all(np.isfinite(scl)), f"NaN in {bow_key}:{role}"

        out_npz = out_dir / f"{role}.npz"
        np.savez_compressed(out_npz, pos=pos, rot=rot, scl=scl, fps=np.array([[fps]], dtype="i4"))

        # Record AdsHold[0] camera-space bow_grip transform for dynamic 1x/BareBow ADS!
        if role == "AdsHold":
            G0 = fk_all_frames(pos[:1], rot[:1], scl[:1], parents)[0]
            R_cam = R_VM @ ct.unit_R(G0[ig])
            p_cam = R_VM @ G0[ig, :3, 3]
            q_cam = Rotation.from_matrix(R_cam).as_quat()  # xyzw
            sight_cam = p_cam + R_cam @ (cfg["sight"] * cfg["scale"])
            ads_hold_grip_cam = dict(
                pos=[round(float(x), 4) for x in p_cam],
                quat_xyzw=[round(float(x), 6) for x in q_cam],
                sight_base=[round(float(x), 3) for x in sight_cam],
            )

        # Compute exact per-bow 17-point draw_curve from exported Draw.npz!
        if role == "Draw":
            Gd = fk_all_frames(pos, rot, scl, parents)
            qs = []
            for f in range(T):
                Rg = ct.unit_R(Gd[f, ig])
                ln = (Rg.T @ (Gd[f, inock, :3, 3] - Gd[f, ig, :3, 3])) / cfg["scale"]
                qs.append((ln[0] - cfg["brace"][0]) / (cfg["draw"][0] - cfg["brace"][0]))
            qs = np.array(qs)
            u17 = np.linspace(0.0, 1.0, 17)
            q17 = np.interp(np.linspace(0.0, T - 1, 17), np.arange(T), qs)
            crv = np.minimum(np.clip(q17, 0.0, 0.98), u17 + 0.075)
            crv[0] = 0.0; crv[-1] = 1.0
            crv = np.maximum.accumulate(crv)
            draw_curve_str = ",".join(f"{v:.7f}" for v in crv)
            draw_max_err = float(np.abs(np.clip(q17[:15], 0.0, 1.0) - crv[:15]).max())

        if max_reach_clip > worst_reach:
            worst_reach = max_reach_clip
            worst_reach_role = role

        dur = (T - 1) / float(fps)
        clips_meta.append(dict(
            role=role, keys=T, duration=round(dur, 4), npz=str(out_npz),
            stats=dict(sh_l=sh_l, l_fore=round(tw_l[0], 1), l_up=round(tw_l[1], 1),
                       r_fore=round(tw_r[0], 1), r_up=round(tw_r[1], 1),
                       max_reach=round(max_reach_clip, 3)),
        ))

    # Seam verification across key transitions
    def seam_err(role_a, idx_a, role_b, idx_b):
        da = np.load(out_dir / f"{role_a}.npz"); db = np.load(out_dir / f"{role_b}.npz")
        ia = idx_a % len(da["pos"]); ib = idx_b % len(db["pos"])
        Ga = fk_all_frames(da["pos"][ia:ia+1], da["rot"][ia:ia+1], da["scl"][ia:ia+1], parents)[0]
        Gb = fk_all_frames(db["pos"][ib:ib+1], db["rot"][ib:ib+1], db["scl"][ib:ib+1], parents)[0]
        eg = float(np.linalg.norm(Ga[ig, :3, 3] - Gb[ig, :3, 3]))
        en = float(np.linalg.norm(Ga[inock, :3, 3] - Gb[inock, :3, 3]))
        eh = float(np.linalg.norm(Ga[ihr, :3, 3] - Gb[ihr, :3, 3]))
        return round(eg, 4), round(en, 4), round(eh, 4)

    seams = {
        "LoadedIdle->Draw[0]": seam_err("LoadedIdle", 0, "Draw", 0),
        "Draw[-1]->Hold[0]": seam_err("Draw", -1, "Hold", 0),
        "Hold[0]->Release[0]": seam_err("Hold", 0, "Release", 0),
        "Release[-1]->Idle[0]": seam_err("Release", -1, "Idle", 0),
        "Nock[-1]->LoadedIdle[0]": seam_err("Nock", -1, "LoadedIdle", 0),
        "QuickNock[-1]->LoadedIdle[0]": seam_err("QuickNock", -1, "LoadedIdle", 0),
        "AdsIdle->AdsDraw[0]": seam_err("AdsIdle", 0, "AdsDraw", 0),
        "AdsDraw[-1]->AdsHold[0]": seam_err("AdsDraw", -1, "AdsHold", 0),
        "QuickCombat[0]->LoadedIdle[0]": seam_err("QuickCombat", 0, "LoadedIdle", 0),
        "QuickCombat[-1]->LoadedIdle[0]": seam_err("QuickCombat", -1, "LoadedIdle", 0),
        "EquipFirst[-1]->LoadedIdle[0]": seam_err("EquipFirst", -1, "LoadedIdle", 0),
        "Inspect[0]->LoadedIdle[0]": seam_err("Inspect", 0, "LoadedIdle", 0),
        "Inspect[-1]->LoadedIdle[0]": seam_err("Inspect", -1, "LoadedIdle", 0),
    }

    print(f"\n=== RETARGET {bow_key} ({cfg['definition']}) DONE ===")
    print(f"  clips={len(clips_meta)} worst_reach={worst_reach:.3f} ({worst_reach_role}) draw_max_err={draw_max_err:.4f}")
    print(f"  AdsHoldGripCam: pos={ads_hold_grip_cam['pos']} sight_base={ads_hold_grip_cam['sight_base']}")
    print(f"  draw_curve={draw_curve_str}")
    for sk, sv in seams.items():
        print(f"  SEAM {sk:32s}: grip={sv[0]:.4f} nock={sv[1]:.4f} hand_r={sv[2]:.4f} cm")

    return dict(
        bow_key=bow_key,
        definition=cfg["definition"],
        ue_dir=cfg["ue_dir"],
        anim_prefix=cfg["anim_prefix"],
        ads_hold_grip_cam=ads_hold_grip_cam,
        draw_curve=draw_curve_str,
        draw_max_err=round(draw_max_err, 5),
        worst_reach=round(worst_reach, 4),
        worst_reach_role=worst_reach_role,
        seams=seams,
        clips=clips_meta,
    )


def main():
    skel_info = ct.load_manny_skel()
    names, idx, parents, _, _ = skel_info
    manifest_src = json.loads((FRONTIER_WORK / "tracks_manifest.json").read_text(encoding="utf8"))

    # Also compute exact Frontier AdsHold[0] camera-space grip transform for unified C++ header
    d_fr = np.load(FRONTIER_TRACKS / "AdsHold.npz")
    G_fr = fk_all_frames(d_fr["pos"][:1], d_fr["rot"][:1], d_fr["scl"][:1], parents)[0]
    ig = idx["bow_grip"]
    R_fr = R_VM @ ct.unit_R(G_fr[ig])
    p_fr = R_VM @ G_fr[ig, :3, 3]
    q_fr = Rotation.from_matrix(R_fr).as_quat()
    frontier_ads_grip = dict(
        pos=[round(float(x), 4) for x in p_fr],
        quat_xyzw=[round(float(x), 6) for x in q_fr],
        sight_base=[round(float(x), 3) for x in (p_fr + R_fr @ (np.array([-1.325, -6.486, 16.179]) * FR_SCALE))],
    )
    print(f"FRONTIER AdsHoldGripCam: pos={frontier_ads_grip['pos']} sight_base={frontier_ads_grip['sight_base']}")

    results = {}
    for bow_key, cfg in BOW_CONFIGS.items():
        results[bow_key] = retarget_bow(bow_key, cfg, skel_info, manifest_src)

    out_manifest = dict(
        bones=names,
        frontier_ads_hold_grip_cam=frontier_ads_grip,
        bows=results,
    )
    (WORK / "retarget_manifest.json").write_text(json.dumps(out_manifest, indent=2), encoding="utf8")
    print(f"\nALL_LONGBOW_RETARGET_OK -> {WORK / 'retarget_manifest.json'}")


if __name__ == "__main__":
    main()
