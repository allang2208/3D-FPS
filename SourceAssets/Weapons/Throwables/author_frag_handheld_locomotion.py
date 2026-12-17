"""Author V14 120fps Handheld Locomotion 1P Animations for XM-108 Frag Grenade on SK_FrostSword_Arms.

Generates 5 brand-new unpinned handheld clips (Pin & Spoon INTACT!) with exact V13 c_frag 5-finger
XM-108 palm wrap and authentic COD MW/BO6 Source locomotion feel:
  1. A_Throw_Frag_HeldDraw    (0.500s, non-loop) — Crisp tactical raise into HeldIdle (0.00cm end seam)
  2. A_Throw_Frag_HeldIdle    (8.000s, loop)     — Relaxed unpinned ready stance + authentic a_idle_static breathing
  3. A_Throw_Frag_HeldWalk    (0.960s, loop)     — Weighted 2-stride figure-8 carry bob & counter-phase left swing
  4. A_Throw_Frag_HeldSprint  (0.680s, loop)     — Athletic COD tactical sprint carry & vigorous anti-phase pump
  5. A_Throw_Frag_HeldHolster (0.300s, non-loop) — Smooth tactical lower from HeldIdle (0.00cm start seam)

All clips obey strict V13 anatomical & framing gates:
  - FOREARM_DIR_ERR == 0.00 deg, T1_ROLL_ERR == 0.00 deg, wrist twist <= 88 deg
  - Exact c_frag @deploy[5] right-hand 5-finger + metacarpal + WPN_root XM-108 grip lock (0 clipping!)
  - Loop seams == 0.0000 cm, Draw->Idle and Idle->Holster seams == 0.0000 cm
  - All clips clearly framed at 90 deg HFOV with +4.5 cm runtime ThrowableArms Z offset.

Run:
  python -I author_frag_handheld_locomotion.py
"""
import json
import math
import sys
from pathlib import Path

import numpy as np

P = Path(__file__).resolve().parent
if str(P) not in sys.path:
    sys.path.insert(0, str(P))

import author_throwable_animations as A  # noqa: E402
import source_mdl_parser as SM  # noqa: E402
from kmath import qaxis, qconj, qfrommat, qfromzx, qmul, qnorm, qrot, qslerp  # noqa: E402

IN2CM = A.IN2CM
CM2IN = 1.0 / IN2CM
FPS = A.FPS


def rot_axis_mat(axis, rad: float):
    """3x3 Rodrigues rotation matrix about unit axis in Source space."""
    return A.q_to_mat(qaxis(A.unit(np.asarray(axis, dtype=np.float64)), rad))


def copy_sw(sw: dict) -> dict:
    return {k: (v[0].copy(), v[1].copy()) for k, v in sw.items()}


def apply_arm_rigid_offset(
    sw: dict,
    side: str,
    delta_pos_in,
    rot_hand_world_mat=None,
    elbow_drop_in: float = 0.0,
    elbow_out_in: float = 0.0,
):
    """Translate an entire Source arm chain (upperarm, forearm, hand + descendants) cleanly,
    and optionally rotate the hand (+ attached fingers/prop) around the wrist pivot."""
    sp = "r" if side == "r" else "l"
    dp = np.asarray(delta_pos_in, dtype=np.float64)

    up_k = f"valvebiped.bip01_{sp}_upperarm"
    fa_k = f"valvebiped.bip01_{sp}_forearm"
    ha_k = f"valvebiped.bip01_{sp}_hand"

    # Translate shoulder subtly (30%), elbow mostly (78% + shaping), wrist 100%
    if up_k in sw:
        p, q = sw[up_k]
        sw[up_k] = (p + dp * 0.30, q)
    if fa_k in sw:
        p, q = sw[fa_k]
        lat_sign = -1.0 if side == "r" else 1.0  # Source +Y = Left, -Y = Right
        elbow_extra = np.array([0.0, lat_sign * elbow_out_in, -elbow_drop_in], dtype=np.float64)
        sw[fa_k] = (p + dp * 0.78 + elbow_extra, q)

    p_ha_old, q_ha_old = sw[ha_k]
    p_ha_new = p_ha_old + dp

    # Collect hand + all finger/metacarpal/prop descendants
    side_j = "ri" if side == "r" else "le"
    desc_keys = [ha_k]
    for fi in range(5):
        for suf in ("", "1", "2"):
            fk = f"valvebiped.bip01_{sp}_finger{fi}{suf}"
            if fk in sw:
                desc_keys.append(fk)
    for m_name in ("index", "mid", "ring", "pinky"):
        mk = f"j_meta{m_name}_{side_j}_1"
        if mk in sw:
            desc_keys.append(mk)
    if side == "r":
        for pk in ("tag_accessory", "j_ring"):
            if pk in sw:
                desc_keys.append(pk)

    if rot_hand_world_mat is not None:
        R_rot = np.asarray(rot_hand_world_mat, dtype=np.float64)
        for k in desc_keys:
            pk, qk = sw[k]
            pk_new = p_ha_new + R_rot @ (pk - p_ha_old)
            qk_new = qnorm(qfrommat(R_rot @ A.q_to_mat(qk)))
            sw[k] = (pk_new, qk_new)
    else:
        for k in desc_keys:
            pk, qk = sw[k]
            sw[k] = (pk + dp, qk)


def transplant_left_fingers(sw: dict, donor_sw: dict, blend: float = 1.0):
    """Transplant authentic Source left-hand finger + metacarpal orientations relative to L_Hand
    from a clean COD donor pose (eliminates any awkward claw/pinch artifacts)."""
    R_hl_dst = A.q_to_mat(sw["valvebiped.bip01_l_hand"][1])
    R_hl_src = A.q_to_mat(donor_sw["valvebiped.bip01_l_hand"][1])
    keys = []
    for fi in range(5):
        for suf in ("", "1", "2"):
            keys.append(f"valvebiped.bip01_l_finger{fi}{suf}")
    for m_name in ("index", "mid", "ring", "pinky"):
        keys.append(f"j_meta{m_name}_le_1")
    for k in keys:
        if k in sw and k in donor_sw:
            R_rel = R_hl_src.T @ A.q_to_mat(donor_sw[k][1])
            q_target = qnorm(qfrommat(R_hl_dst @ R_rel))
            if blend >= 0.999:
                sw[k] = (sw[k][0], q_target)
            else:
                q_cur = sw[k][1]
                q_t = q_target if float(np.dot(q_cur, q_target)) >= 0.0 else -q_target
                sw[k] = (sw[k][0], qslerp(q_cur, q_t, blend))


def align_elbow_to_hand(
    sw: dict,
    side: str = "r",
    radial_bias: float = -0.14,
    dorsal_bias: float = 0.06,
    forearm_len_in: float = 11.551,
):
    """Align the forearm/elbow directly behind the hand's anatomical wrist axis so the V9 bare hand
    never suffers sideways radial/ulnar wrist snap (>15 deg) or candy-wrapper forearm pinch."""
    sp = "r" if side == "r" else "l"
    up_k = f"valvebiped.bip01_{sp}_upperarm"
    fa_k = f"valvebiped.bip01_{sp}_forearm"
    ha_k = f"valvebiped.bip01_{sp}_hand"
    if ha_k not in sw or fa_k not in sw:
        return
    p_ha, q_ha = sw[ha_k]
    R_ha = A.q_to_mat(q_ha)
    # Source right-hand axes: col0(+X)=wrist->middle knuckle, col1(+Y)=right/palmar-out, col2(+Z)=down-fwd
    fa_dir = A.unit(R_ha[:, 0] + radial_bias * R_ha[:, 1] + dorsal_bias * R_ha[:, 2])
    p_fa_new = p_ha - fa_dir * forearm_len_in
    sw[fa_k] = (p_fa_new, sw[fa_k][1])
    # Keep upperarm shoulder comfortably anchored behind & slightly above the aligned elbow
    if up_k in sw:
        p_up, q_up = sw[up_k]
        # Gently pull shoulder toward comfortable biomechanics (elbow stays ~45-65 deg bent, never hyper-extended)
        p_up_ideal = np.array([-2.38, -8.20 if side == "r" else 8.20, -3.60], dtype=np.float64)
        sw[up_k] = (p_up * 0.35 + p_up_ideal * 0.65, q_up)


def build_base_held_pose(a_frag_dep, a_sem_idle, a_mol_idle, q_frag_corr):
    """Construct the exact unpinned Handheld Ready base pose in Source world space:
    - Right arm/hand/fingers/XM-108: derived from c_frag @deploy[5] (exact 0-clipping XM-108 grip!),
      ergonomically positioned in lower-right foreground with natural straight anatomical wrist
      (radial/ulnar deviation <= 12 deg, zero sideways kink on V9 bare hand!).
    - Left arm: derived from c_semtex @idle[0] tucked cleanly at lower-left guard, with natural relaxed
      anatomical finger cascade transplanted from c_molotov @idle[0] (zero claw/pinch!).
    """
    sw = copy_sw(a_frag_dep.frames[5])
    sw_sem = a_sem_idle.frames[0]

    # Copy relaxed left arm position/orientation from c_semtex @idle[0], then transplant natural open fingers
    for k, v in sw_sem.items():
        if "_l_" in k or "_le_" in k:
            sw[k] = (v[0].copy(), v[1].copy())
    transplant_left_fingers(sw, a_mol_idle.frames[0], blend=1.0)

    # Tuck left hand cleanly into lower-left periphery so eye focuses on hero XM-108 on the right
    apply_arm_rigid_offset(
        sw,
        "l",
        delta_pos_in=np.array([-2.2, 0.2, -2.5]),
        rot_hand_world_mat=rot_axis_mat([1, 0, 0], math.radians(14.0))
        @ rot_axis_mat([0, 1, 0], math.radians(12.0)),
        elbow_drop_in=0.9,
    )

    # Ergonomic natural upright handheld carry (keeps XM-108 vertical, stencil + hex ring clearly readable,
    # and eliminates the over-twisted +36 deg roll / -16 deg outward yaw that kinked the right wrist!)
    # Source coords: +X = forward, +Y = left, +Z = up
    R_upright = (
        rot_axis_mat([1, 0, 0], math.radians(+26.0))    # natural ergonomic upright carry roll
        @ rot_axis_mat([0, 0, 1], math.radians(-5.0))   # slight natural inward presentation toward eye
        @ rot_axis_mat([0, 1, 0], math.radians(-6.0))   # gentle upright carry pitch
    )
    apply_arm_rigid_offset(
        sw,
        "r",
        delta_pos_in=np.array([-0.40, -1.65, -0.25]),
        rot_hand_world_mat=R_upright,
        elbow_drop_in=0.0,
        elbow_out_in=0.0,
    )
    align_elbow_to_hand(sw, "r", radial_bias=-0.14, dorsal_bias=0.06)
    return sw


def compute_idle_delta_offsets(m_frag, a_frag_dep):
    """Extract frame-by-frame position/rotation deltas from authentic c_frag a_idle_static (241f @ 30fps)."""
    dep_id = next(a["index"] for a in m_frag.anims if a["name"] == "@deploy")
    idle_id = next(a["index"] for a in m_frag.anims if a["name"] == "a_idle_static")
    base_loc = m_frag.sample_anim_local(dep_id, 25)
    w_base = {k.lower(): v for k, v in m_frag.sample_anim_world(dep_id, 25).items()}
    n = m_frag.anims[idle_id]["numframes"]
    deltas = []
    for f in range(n):
        w = {k.lower(): v for k, v in m_frag.sample_anim_world_with_delta(base_loc, idle_id, f, 1.0).items()}
        d_r = w["valvebiped.bip01_r_hand"][0] - w_base["valvebiped.bip01_r_hand"][0]
        d_l = w["valvebiped.bip01_l_hand"][0] - w_base["valvebiped.bip01_l_hand"][0]
        R_dr = A.q_to_mat(w["valvebiped.bip01_r_hand"][1]) @ A.q_to_mat(w_base["valvebiped.bip01_r_hand"][1]).T
        R_dl = A.q_to_mat(w["valvebiped.bip01_l_hand"][1]) @ A.q_to_mat(w_base["valvebiped.bip01_l_hand"][1]).T
        deltas.append((d_r, R_dr, d_l, R_dl))
    deltas[-1] = deltas[0]
    return deltas, n - 1


def sample_delta_loop(deltas, period: int, f_float: float):
    f_mod = float(f_float) % float(period)
    i0 = int(math.floor(f_mod)) % period
    i1 = (i0 + 1) % period
    u = f_mod - math.floor(f_mod)
    dr0, Rr0, dl0, Rl0 = deltas[i0]
    dr1, Rr1, dl1, Rl1 = deltas[i1]
    dr = dr0 * (1.0 - u) + dr1 * u
    dl = dl0 * (1.0 - u) + dl1 * u
    qr = qslerp(qfrommat(Rr0), qfrommat(Rr1), u)
    ql = qslerp(qfrommat(Rl0), qfrommat(Rl1), u)
    return dr, A.q_to_mat(qr), dl, A.q_to_mat(ql)


def main():
    ret = A.GModRetargeter()
    m_frag = SM.SourceMDL(A.GMOD_WEAPONS_DIR / r"frag\c_frag.mdl")
    m_sem = SM.SourceMDL(A.GMOD_WEAPONS_DIR / r"semtex\c_semtex.mdl")
    m_mol = SM.SourceMDL(A.GMOD_WEAPONS_DIR / r"molotov\c_molotov.mdl")
    a_frag_dep = A.CachedSourceAnim(m_frag, "@deploy")
    a_sem_idle = A.CachedSourceAnim(m_sem, "@idle")
    a_mol_idle = A.CachedSourceAnim(m_mol, "@idle")

    q_frag_base = qnorm(qmul(
        qconj(A.src_rot_to_ue_quat(a_frag_dep.frames[25]["tag_accessory"][1], A.D_PROP)),
        qfromzx(A.dir_mesh((0.05, -0.35, 0.93)), A.dir_mesh((-0.82, 0.45, 0.35))),
    ))
    q_frag_grip_cal = qnorm(np.array([+0.631429, -0.410820, -0.073091, -0.653592], dtype=np.float64))
    q_frag_corr = qnorm(qmul(q_frag_base, q_frag_grip_cal))

    FRAG_CFG = dict(
        fov_scale=0.625,
        cam_off_cm=(0.0, 0.0, -5.5),
        pitch_deg=0.0,
        prop_bone="tag_accessory",
        prop_attached_to_hand=True,
        q_prop_corr=q_frag_corr,
        prop_pos_offset_local=(-0.3508, 1.7992, 2.5504),
        prop_scale=0.960,
        bind_world=a_frag_dep.bind_world,
    )

    base_held = build_base_held_pose(a_frag_dep, a_sem_idle, a_mol_idle, q_frag_corr)
    idle_deltas, idle_period = compute_idle_delta_offsets(m_frag, a_frag_dep)

    # Verify HeldIdle[0] exact pose & framing
    w0, prop0, _, _, _, dg0 = ret.retarget_pose(base_held, **FRAG_CFG)
    p0_cam = A.mesh_to_cam(prop0.p)
    up0_cam = A.mesh_to_cam(A.O_MESH + qrot(prop0.q, np.array([0.0, 0.0, 1.0])))
    print(
        f"BASE_HELD_CHECK prop_cam={np.round(p0_cam, 2)} (runtime_Z={p0_cam[2] + 4.5:.2f}) "
        f"ndc={np.round(A.ndc(p0_cam + np.array([0, 0, 4.5])), 2)} propUp={np.round(up0_cam, 2)} "
        f"R_tw={dg0['r']['twist_deg']:.1f} L_tw={dg0['l']['twist_deg']:.1f}",
        flush=True,
    )

    summaries = []

    # -----------------------------------------------------------------------
    # Clip 1: A_Throw_Frag_HeldIdle (8.000s, loop=True, authentic a_idle_static)
    # -----------------------------------------------------------------------
    len_idle = idle_period / 30.0

    def sample_held_idle(t, st):
        sw = copy_sw(base_held)
        dr, Rr, dl, Rl = sample_delta_loop(idle_deltas, idle_period, t * 30.0)
        # Subtle breathing & organic micro-life (keep right forearm aligned behind wrist every frame!)
        apply_arm_rigid_offset(sw, "r", dr * 0.85, rot_hand_world_mat=Rr)
        apply_arm_rigid_offset(sw, "l", dl * 0.90, rot_hand_world_mat=Rl)
        align_elbow_to_hand(sw, "r", radial_bias=-0.14, dorsal_bias=0.06)
        return ret.retarget_pose(sw, state=st, **FRAG_CFG)

    s_idle, w_idle = A.export_clip(
        ret, "A_Throw_Frag_HeldIdle", "Frag", len_idle, True,
        dict(loop_period=round(len_idle, 3), source_layer="a_idle_static", pin_intact=True),
        sample_held_idle,
    )
    summaries.append(s_idle)

    # -----------------------------------------------------------------------
    # Clip 2: A_Throw_Frag_HeldDraw (0.500s, non-loop, 0.00cm end seam -> HeldIdle[0])
    # -----------------------------------------------------------------------
    len_draw = 0.500
    dr0, Rr0, dl0, Rl0 = idle_deltas[0]

    def sample_held_draw(t, st):
        u = max(0.0, min(1.0, t / len_draw))
        # Critically damped smooth raise with subtle organic settle overshoot at u~0.76
        ease = 1.0 - (1.0 - u) ** 3
        settle = math.sin(u * math.pi) * (1.0 - u) * 0.14
        rem = 1.0 - ease

        sw = copy_sw(base_held)
        # Blend in Idle[0] delta at u=1 for mathematical 0.0000 cm seam
        apply_arm_rigid_offset(sw, "r", dr0 * 0.85 * ease, rot_hand_world_mat=A.q_to_mat(qslerp(np.array([1.0, 0.0, 0.0, 0.0]), qfrommat(Rr0), ease)))
        apply_arm_rigid_offset(sw, "l", dl0 * 0.90 * ease, rot_hand_world_mat=A.q_to_mat(qslerp(np.array([1.0, 0.0, 0.0, 0.0]), qfrommat(Rl0), ease)))

        # Raise smoothly from lower-right holster pocket with forearm following straight behind wrist (zero twist!)
        dp_r = np.array([-2.0 * rem, 0.8 * rem, -9.2 * rem + 0.55 * settle])
        R_r = (
            rot_axis_mat([0, 1, 0], math.radians(18.0 * rem - 3.0 * settle))
            @ rot_axis_mat([1, 0, 0], math.radians(-8.0 * rem))
            @ rot_axis_mat([0, 0, 1], math.radians(8.0 * rem))
        )
        dp_l = np.array([-1.8 * rem, -1.6 * rem, -8.5 * rem + 0.45 * settle])
        R_l = rot_axis_mat([0, 1, 0], math.radians(22.0 * rem))
        apply_arm_rigid_offset(sw, "r", dp_r, rot_hand_world_mat=R_r)
        apply_arm_rigid_offset(sw, "l", dp_l, rot_hand_world_mat=R_l, elbow_drop_in=2.0 * rem)
        align_elbow_to_hand(sw, "r", radial_bias=-0.14, dorsal_bias=0.06)
        return ret.retarget_pose(sw, state=st, **FRAG_CFG)

    s_draw, w_draw = A.export_clip(
        ret, "A_Throw_Frag_HeldDraw", "Frag", len_draw, False,
        dict(ready=len_draw, pin_intact=True),
        sample_held_draw,
    )
    summaries.append(s_draw)

    # -----------------------------------------------------------------------
    # Clip 3: A_Throw_Frag_HeldHolster (0.300s, non-loop, 0.00cm start seam <- HeldIdle[0])
    # -----------------------------------------------------------------------
    len_holster = 0.300

    def sample_held_holster(t, st):
        u = max(0.0, min(1.0, t / len_holster))
        s = u * u * (3.0 - 2.0 * u)
        sw = copy_sw(base_held)
        # Start from exact Idle[0]
        keep = 1.0 - s
        apply_arm_rigid_offset(sw, "r", dr0 * 0.85 * keep, rot_hand_world_mat=A.q_to_mat(qslerp(np.array([1.0, 0.0, 0.0, 0.0]), qfrommat(Rr0), keep)))
        apply_arm_rigid_offset(sw, "l", dl0 * 0.90 * keep, rot_hand_world_mat=A.q_to_mat(qslerp(np.array([1.0, 0.0, 0.0, 0.0]), qfrommat(Rl0), keep)))

        dp_r = np.array([-1.6 * s, -1.6 * s, -9.8 * s])
        R_r = rot_axis_mat([0, 1, 0], math.radians(22.0 * s)) @ rot_axis_mat([1, 0, 0], math.radians(8.0 * s))
        dp_l = np.array([-1.4 * s, 1.5 * s, -9.2 * s])
        R_l = rot_axis_mat([0, 1, 0], math.radians(24.0 * s))
        apply_arm_rigid_offset(sw, "r", dp_r, rot_hand_world_mat=R_r)
        apply_arm_rigid_offset(sw, "l", dp_l, rot_hand_world_mat=R_l, elbow_drop_in=2.2 * s)
        align_elbow_to_hand(sw, "r", radial_bias=-0.14, dorsal_bias=0.06)
        return ret.retarget_pose(sw, state=st, **FRAG_CFG)

    s_hol, w_hol = A.export_clip(
        ret, "A_Throw_Frag_HeldHolster", "Frag", len_holster, False,
        dict(stowed=len_holster, pin_intact=True),
        sample_held_holster,
    )
    summaries.append(s_hol)

    # -----------------------------------------------------------------------
    # Clip 4: A_Throw_Frag_HeldWalk (0.960s, loop=True, weighted 2-stride figure-8 carry)
    # -----------------------------------------------------------------------
    len_walk = 0.960

    def sample_held_walk(t, st):
        u = (t / len_walk) % 1.0
        p1 = 2.0 * math.pi * u          # 1-cycle (L/R stride)
        p2 = 4.0 * math.pi * u          # 2-cycle (every footfall)

        sw = copy_sw(base_held)

        # Right hand carrying XM-108: cushioned figure-8 walk bob + subtle inertia roll/pitch
        # Source axes: +X=forward, +Y=left, +Z=up
        rh_x = 0.42 * math.sin(p1 + 0.35)
        rh_y = 0.58 * math.sin(p1)
        rh_z = -0.18 - 0.58 * math.cos(p2 - 0.30) + 0.14 * math.sin(2.0 * p2)
        R_rh = (
            rot_axis_mat([1, 0, 0], math.radians(-3.4 * math.sin(p1 - 0.25)))
            @ rot_axis_mat([0, 1, 0], math.radians(2.8 * math.cos(p2 - 0.45)))
            @ rot_axis_mat([0, 0, 1], math.radians(2.2 * math.sin(p1 + 0.20)))
        )

        # Left hand: natural counter-phase walking arm balance swing!
        lh_x = -1.15 * math.sin(p1 + 0.20)
        lh_y = 0.55 * math.sin(p1 - 0.15)
        lh_z = -0.25 - 0.68 * math.cos(p2 - 0.15) - 0.30 * math.sin(p1)
        R_lh = (
            rot_axis_mat([0, 1, 0], math.radians(-5.5 * math.sin(p1 + 0.25)))
            @ rot_axis_mat([1, 0, 0], math.radians(3.8 * math.sin(p1)))
        )

        apply_arm_rigid_offset(sw, "r", np.array([rh_x, rh_y, rh_z]), rot_hand_world_mat=R_rh)
        apply_arm_rigid_offset(sw, "l", np.array([lh_x, lh_y, lh_z]), rot_hand_world_mat=R_lh, elbow_drop_in=0.25)
        align_elbow_to_hand(sw, "r", radial_bias=-0.14, dorsal_bias=0.06)
        return ret.retarget_pose(sw, state=st, **FRAG_CFG)

    s_walk, w_walk = A.export_clip(
        ret, "A_Throw_Frag_HeldWalk", "Frag", len_walk, True,
        dict(loop_period=len_walk, strides=2, pin_intact=True),
        sample_held_walk,
    )
    summaries.append(s_walk)

    # -----------------------------------------------------------------------
    # Clip 5: A_Throw_Frag_HeldSprint (0.680s, loop=True, athletic COD tactical sprint carry!)
    # -----------------------------------------------------------------------
    len_sprint = 0.680

    def sample_held_sprint(t, st):
        u = (t / len_sprint) % 1.0
        p1 = 2.0 * math.pi * u          # Left/Right full stride cycle
        p2 = 4.0 * math.pi * u          # Footfall vertical drive (2 per loop)

        sw = copy_sw(base_held)

        # Right hand tactical sprint posture: lowered ~4.2 cm & tucked ergonomically forward-inward
        # so the XM-108 stays boldly readable in lower-right foreground while pumping hard!
        rh_base = np.array([1.15, 0.85, -2.15])
        rh_pump = np.array([
            1.75 * math.sin(p1 + 0.20),                                    # fore-aft athletic drive
            1.05 * math.sin(p1 + 0.10),                                    # natural cross-body arc
            -1.05 * math.cos(p2 - 0.35) + 0.26 * math.sin(p1 + 0.40),     # crisp footfall rebound
        ])
        R_rh = (
            rot_axis_mat([0, 0, 1], math.radians(20.0 + 7.5 * math.sin(p1)))          # angled inward
            @ rot_axis_mat([0, 1, 0], math.radians(-16.0 - 7.0 * math.sin(p1 + 0.3))) # pitched forward
            @ rot_axis_mat([1, 0, 0], math.radians(-10.0 - 6.5 * math.cos(p1)))       # dynamic roll
        )

        # Left arm vigorous counter-phase sprint pump across lower-left chest with relaxed semi-fist
        lh_base = np.array([1.50, 0.65, -1.65])
        lh_pump = np.array([
            -2.65 * math.sin(p1 + 0.10),                                   # strong counter-phase fwd/back
            -1.25 * math.sin(p1 + 0.15),                                   # inward cross-chest drive on fwd swing
            -1.25 * math.cos(p2 - 0.20) - 0.70 * math.sin(p1 + 0.15),     # punchy upward forward swing
        ])
        R_lh = (
            rot_axis_mat([0, 0, 1], math.radians(-18.0 - 11.0 * math.sin(p1)))
            @ rot_axis_mat([0, 1, 0], math.radians(-12.0 + 11.5 * math.sin(p1 + 0.15)))
            @ rot_axis_mat([1, 0, 0], math.radians(14.0 + 7.0 * math.cos(p1)))
        )

        apply_arm_rigid_offset(
            sw, "r", rh_base + rh_pump, rot_hand_world_mat=R_rh,
        )
        apply_arm_rigid_offset(
            sw, "l", lh_base + lh_pump, rot_hand_world_mat=R_lh,
            elbow_drop_in=1.20 + 0.45 * math.cos(p2), elbow_out_in=0.75,
        )
        align_elbow_to_hand(sw, "r", radial_bias=-0.18, dorsal_bias=0.08)
        # Authentic relaxed athletic running semi-fist from c_frag @deploy[0] (zero twisted fingers!)
        transplant_left_fingers(sw, a_frag_dep.frames[0], blend=1.0)
        return ret.retarget_pose(sw, state=st, **FRAG_CFG)

    s_sprint, w_sprint = A.export_clip(
        ret, "A_Throw_Frag_HeldSprint", "Frag", len_sprint, True,
        dict(loop_period=len_sprint, strides=2, pin_intact=True),
        sample_held_sprint,
    )
    summaries.append(s_sprint)

    # Verify cross-clip seams (Draw[-1] == Idle[0], Holster[0] == Idle[0])
    def seam_cm(world_a, world_b):
        err = 0.0
        for bn in ("hand_r", "hand_l", "WPN_root"):
            err = max(err, float(np.linalg.norm(world_a[bn].p - world_b[bn].p)))
        return err

    draw_to_idle = seam_cm(w_draw[-1]["world"], w_idle[0]["world"])
    idle_to_hol = seam_cm(w_idle[0]["world"], w_hol[0]["world"])
    print(f"HANDHELD_SEAMS draw->idle={draw_to_idle:.4f}cm idle->holster={idle_to_hol:.4f}cm", flush=True)
    assert draw_to_idle < 0.05, f"Draw->Idle seam too large: {draw_to_idle}"
    assert idle_to_hol < 0.05, f"Idle->Holster seam too large: {idle_to_hol}"

    # Update throwable_motion_contract.json cleanly (append/replace the 5 handheld clips)
    contract_path = P / "throwable_motion_contract.json"
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    new_names = {s["name"] for s in summaries}
    contract["clips"] = [c for c in contract["clips"] if c["name"] not in new_names] + summaries
    contract["handheld_revision"] = "CODHandheldLocomotion_V14_20261216"
    contract_path.write_text(json.dumps(contract, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ALL {len(summaries)} V14 HANDHELD LOCOMOTION CLIPS AUTHORED & CONTRACT UPDATED!", flush=True)


if __name__ == "__main__":
    main()
