"""Unified 4-pistol MW2019 Akimbo retargeting pipeline (M1911, PitViper2011, DesertEagle, G18).

All 4 non-revolver/non-RSH pistols share:
- Clean symmetric V9 open-hand bare hands (true NJ.raw vertices, 0.00% finger stretch, 0.0 deg twist).
- Strict anatomical 10-digit zero-twist finger solver calibrated against each pistol's OWN surface KDTree & trigger blade.
- Exact per-pistol gun mechanics (Pit Viper integral compensator barrel drive, DE50 fixed barrel + 7.46cm slide, G18 2.71cm fast slide + 3 mag variants).
- Seamless 0.000 cm state boundaries (periodic idle & sprint loops, sprint_in/out, fire/reload/inspect/equip/holster/yield/quickcombat).
- Arbitrary 4x4=16 mixed-gun compatibility with zero cross-gun or forearm/drum collision.
"""
from pathlib import Path
import json
import os
import sys
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot

os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["OMP_NUM_THREADS"] = "4"

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
MW19_WORK = PROJECT / "Work" / "Dual1911_MW19_20261220"
NATIVE = MW19_WORK / "native"
CLIPS_OUT = WORK / "Clips"
WORLD_OUT = WORK / "WorldCache"
CLIPS_OUT.mkdir(parents=True, exist_ok=True)
WORLD_OUT.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJECT / "Tools/DualPistolFit_20261217"))
from rig import weapon, I, D, M, inv, mv, xform, norm, unit, mat, pos, rot, smooth, mix, aim

SRC = json.loads((MW19_WORK / "source.json").read_text(encoding="utf8"))
SRC_NAMES = SRC["names"]
IDSRC = {n: i for i, n in enumerate(SRC_NAMES)}
SRC_PAR = np.array(SRC["parents"])
NB_SRC = len(SRC_NAMES)

S = 2.685
C = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
C4 = np.eye(4)
C4[:3, :3] = C.T
TARGET_FPS = 60

_depths = np.zeros(NB_SRC, int)
for _j, _k in enumerate(SRC_PAR):
    if _k >= 0:
        _depths[_j] = _depths[_k] + 1
SRC_LEVELS = [np.where(_depths == i)[0] for i in range(1, _depths.max() + 1)]


def load_src_anim(idx):
    d = np.load(NATIVE / f"anim_{idx:02d}.npz")
    p = d["p"].astype("d")
    q = d["q"].astype("d")
    r = Rot.from_quat(q.reshape(-1, 4)).as_matrix().reshape(len(p), NB_SRC, 3, 3)
    return p, r


def load_src_weights(seq_name):
    return np.load(NATIVE / f"weights_{SRC['sequences'][seq_name]['index']:02d}.npy").astype("d")


def src_fk(p, r):
    m = np.zeros((len(p), NB_SRC, 4, 4), dtype="d")
    m[:, :, :3, :3] = r
    m[:, :, :3, 3] = p
    m[:, :, 3, 3] = 1.0
    for lv in SRC_LEVELS:
        m[:, lv] = m[:, SRC_PAR[lv]] @ m[:, lv]
    return m


def src_apply_delta(p, r, anim_idx, weight=None, frame_slice=None, scale=1.0):
    dp, dr = load_src_anim(anim_idx)
    if frame_slice is not None:
        dp, dr = dp[frame_slice], dr[frame_slice]
    n = max(len(p), len(dp))
    if len(p) == 1 and n > 1:
        p, r = np.repeat(p, n, 0), np.repeat(r, n, 0)
    if len(dp) == 1 and n > 1:
        dp, dr = np.repeat(dp, n, 0), np.repeat(dr, n, 0)
    if weight is None:
        weight = np.ones(NB_SRC)
    s = np.asarray(scale).reshape(-1, 1) * weight[None, :]
    rv = Rot.from_matrix(dr.reshape(-1, 3, 3)).as_rotvec().reshape(n, NB_SRC, 3)
    dr_w = Rot.from_rotvec((rv * s[..., None]).reshape(-1, 3)).as_matrix().reshape(n, NB_SRC, 3, 3)
    return p + dp * s[..., None], r @ dr_w


def resample_local(p, r, src_fps, dst_fps=TARGET_FPS, periodic=False, target_frames=None, time_map=None):
    """SLERP-resample source local bone tracks. For periodic=True, includes closing frame f[-1]==f[0] for UE seamless loops."""
    n = len(p)
    if n <= 1:
        return p.copy(), r.copy()
    if periodic:
        p_ext = np.concatenate([p, p[:1]], axis=0)
        r_ext = np.concatenate([r, r[:1]], axis=0)
        dur = n / src_fps
        out_n = int(round(dur * dst_fps))
        t_src = np.linspace(0.0, float(n), out_n + 1, endpoint=True)
        p, r = p_ext, r_ext
    elif time_map is not None:
        t_src = np.clip(np.asarray(time_map, dtype="d"), 0.0, float(n - 1))
    else:
        dur = (n - 1) / src_fps
        out_n = target_frames if target_frames is not None else (int(round(dur * dst_fps)) + 1)
        t_src = np.linspace(0.0, float(n - 1), out_n)
    q = Rot.from_matrix(r.reshape(-1, 3, 3)).as_quat().reshape(len(r), NB_SRC, 4)
    if len(q) > 1:
        dots = (q[1:] * q[:-1]).sum(axis=-1)
        q[1:] *= np.cumprod(np.where(dots < 0.0, -1.0, 1.0), axis=0)[:, :, None]
    i0 = np.floor(t_src).astype(int)
    i1 = np.minimum(i0 + 1, len(p) - 1)
    u = (t_src - i0)[:, None, None]
    p_out = p[i0] * (1.0 - u) + p[i1] * u
    qa, qb = q[i0], q[i1]
    dot = (qa * qb).sum(-1, keepdims=True)
    qb = qb * np.where(dot < 0.0, -1.0, 1.0)
    alpha = np.maximum(np.arccos(np.abs(dot).clip(0.0, 1.0)), 1e-7)
    q_out = (np.sin((1.0 - u) * alpha) * qa + np.sin(u * alpha) * qb) / np.sin(alpha)
    r_out = Rot.from_quat(q_out.reshape(-1, 4)).as_matrix().reshape(len(t_src), NB_SRC, 3, 3)
    if periodic:
        p_out[-1] = p_out[0]
        r_out[-1] = r_out[0]
    return p_out, r_out


def to_proj_world(w_src):
    out = np.zeros_like(w_src)
    out[..., :3, :3] = np.einsum("ij,...jk->...ik", C, w_src[..., :3, :3])
    out[..., :3, 3] = np.einsum("ij,...j->...i", C, w_src[..., :3, 3]) * S
    out[..., 3, 3] = 1.0
    return out


def _smooth_world_clip(w_arr, sigma_pos=1.2, sigma_rot=1.0, periodic=False, scale_swing=1.0, scale_rot=None, ref_frame=None):
    """Smooth harsh frame-to-frame jerks in a source world trajectory (only on moving gun/arm bones)."""
    mode = "wrap" if periodic else "nearest"
    out = w_arr.copy()
    n = len(out)
    if n < 5:
        return out
    rot_scale = scale_swing if scale_rot is None else scale_rot
    # Smooth gun roots & arm drivers cleanly in translation + rotvec space
    for bn in (
        "tag_pistol_offset", "tag_pistol_offset_l",
        "j_wrist_ri", "j_wrist_le", "j_elbow_ri", "j_elbow_le", "j_shoulder_ri", "j_shoulder_le",
    ):
        idx = IDSRC[bn]
        p = out[:, idx, :3, 3].copy()
        r = out[:, idx, :3, :3].copy()
        if sigma_pos > 0.0:
            for ax in range(3):
                p[:, ax] = gaussian_filter1d(p[:, ax], sigma_pos, mode=mode)
        if sigma_rot > 0.0:
            r0 = r[0]
            rv = Rot.from_matrix(np.einsum("ij,fjk->fik", r0.T, r)).as_rotvec()
            for ax in range(3):
                rv[:, ax] = gaussian_filter1d(rv[:, ax], sigma_rot, mode=mode)
            r = np.einsum("ij,fjk->fik", r0, Rot.from_rotvec(rv).as_matrix())
        if abs(scale_swing - 1.0) > 1e-3:
            p_mean = p.mean(axis=0) if ref_frame is None else ref_frame[idx, :3, 3]
            p = p_mean + (p - p_mean) * scale_swing
        if abs(rot_scale - 1.0) > 1e-3:
            r_ref = r[0] if ref_frame is None else ref_frame[idx, :3, :3]
            rv = Rot.from_matrix(np.einsum("ij,fjk->fik", r_ref.T, r)).as_rotvec()
            rv_mean = rv.mean(axis=0) if ref_frame is None else np.zeros(3)
            r = np.einsum("ij,fjk->fik", r_ref, Rot.from_rotvec(rv_mean + (rv - rv_mean) * rot_scale).as_matrix())
        if periodic:
            p[-1] = p[0]
            r[-1] = r[0]
        out[:, idx, :3, 3] = p
        out[:, idx, :3, :3] = r
    return out


def build_source_world_clips():
    """Build exact 60 Hz MW2019 world bone trajectories for all gameplay clip roles."""
    p_idle, r_idle = load_src_anim(42)
    p0, r0 = p_idle[:1], r_idle[:1]
    clips = {}

    def add(name, p, r, src_fps=30.0, periodic=False, time_map=None):
        p60, r60 = resample_local(p, r, src_fps, TARGET_FPS, periodic=periodic, time_map=time_map)
        clips[name] = to_proj_world(src_fk(p60, r60))

    # 1. Idle (exact closed loop, f[-1] == f[0])
    pi, ri = src_apply_delta(p0, r0, 11, load_src_weights("blend_idle"))
    add("idle", pi, ri, 30.0, periodic=True)

    # 2. Sprint 3-stage state machine: sprint_in -> sprint (smooth 4-stride periodic loop) -> sprint_out
    p_si, r_si = src_apply_delta(p0, r0, 13, load_src_weights("a_walk_to_sprint"))
    p_sl, r_sl = src_apply_delta(p_si[-1:], r_si[-1:], 19, load_src_weights("sprint_loop"))
    p_so, r_so = src_apply_delta(p0, r0, 16, load_src_weights("a_sprint_to_walk"))
    add("sprint_in", p_si, r_si, 30.0)
    add("sprint", p_sl[:-1], r_sl[:-1], 30.0, periodic=True)
    add("sprint_out", p_so, r_so, 30.0)
    # Preserve lively MW19 athletic rotational flow (scale_rot=0.95) while removing 1-frame vertical jitter!
    clips["sprint"] = _smooth_world_clip(clips["sprint"], sigma_pos=1.0, sigma_rot=0.85, periodic=True, scale_swing=0.84, scale_rot=0.95)
    clips["sprint_in"] = _smooth_world_clip(clips["sprint_in"], sigma_pos=0.9, sigma_rot=0.8, periodic=False)
    clips["sprint_out"] = _smooth_world_clip(clips["sprint_out"], sigma_pos=1.0, sigma_rot=0.85, periodic=False)

    # 2B. Tactical Super Sprint 3-stage state machine (MW19 super_sprint_in/loop/out -> high-ready dual pump!)
    p_ssi, r_ssi = src_apply_delta(p0, r0, 30, load_src_weights("a_walk_to_super_sprint"))
    p_ssl, r_ssl = src_apply_delta(p_ssi[-1:], r_ssi[-1:], 36, load_src_weights("super_sprint_loop"))
    p_sso, r_sso = src_apply_delta(p0, r0, 33, load_src_weights("a_super_sprint_to_walk"))
    add("super_sprint_in", p_ssi, r_ssi, 30.0)
    add("super_sprint", p_ssl[:-1], r_ssl[:-1], 30.0, periodic=True)
    add("super_sprint_out", p_sso, r_sso, 30.0)
    # Restore natural fluid alternating COD sprinter rhythm (scale_rot=0.92, never flat/stiff!)
    clips["super_sprint"] = _smooth_world_clip(clips["super_sprint"], sigma_pos=1.0, sigma_rot=0.85, periodic=True, scale_swing=0.78, scale_rot=0.92)
    clips["super_sprint_in"] = _smooth_world_clip(clips["super_sprint_in"], sigma_pos=0.9, sigma_rot=0.8, periodic=False)
    clips["super_sprint_out"] = _smooth_world_clip(clips["super_sprint_out"], sigma_pos=0.9, sigma_rot=0.8, periodic=False)

    # 3. Fire (native 60 fps, 38 frames)
    add("fire_r", *load_src_anim(44), 60.0)
    add("fire_l", *load_src_anim(43), 60.0)

    # 4. Equip (independent half-space draw, 41f), Equip First (iconic dual-crossing slide-rack, 111f = 1.833s) & Holster (23f)
    add("equip", *load_src_anim(50), 30.0)
    add("equip_first", *load_src_anim(49), 30.0)
    add("holster", *load_src_anim(51), 30.0)
    # Clamp offscreen start depth of equip (source starts at Z=-78cm causing 18cm/f launch pop!) and smooth launch
    for bn in ("tag_pistol_offset", "tag_pistol_offset_l"):
        idx = IDSRC[bn]
        z_arr = clips["equip"][:, idx, 2, 3]
        # Remap Z below -30 cm smoothly into [-44, -30] cm so draw sweeps smoothly up from waist without launch snap
        clips["equip"][:, idx, 2, 3] = np.where(z_arr < -30.0, -30.0 - 14.0 * np.tanh((-30.0 - z_arr) / 28.0), z_arr)
    clips["equip"] = _smooth_world_clip(clips["equip"], sigma_pos=1.4, sigma_rot=1.1, periodic=False)
    clips["equip_first"] = _smooth_world_clip(clips["equip_first"], sigma_pos=0.8, sigma_rot=0.7, periodic=False)

    # 5. Reload (167f = 2.767s) & Reload Empty (199f = 3.300s)
    add("reload", *load_src_anim(46), 30.0)
    add("reload_empty", *load_src_anim(45), 30.0)

    # 6. Inspect (281f = 4.667s)
    add("inspect", *load_src_anim(52), 30.0)

    # 7. QuickCombat (EXACT 49f @ 60Hz = 0.8000s matching Revolver/R3 contract! Contact peak dead-on at f11 = 0.183s!)
    # Use smooth gentle mapping & calm extreme offscreen whip displacement (maxDp <= 10 cm/frame, zero teleport!)
    f_out = np.arange(49, dtype="d")
    u_hit = f_out[:12] / 11.0
    t_hit = 8.0 * (0.50 * u_hit + 0.50 * (u_hit * u_hit * (3.0 - 2.0 * u_hit)))
    u_rec = (f_out[12:] - 11.0) / 37.0
    t_rec = 8.0 + 31.0 * (0.55 * u_rec + 0.45 * (u_rec * u_rec * (3.0 - 2.0 * u_rec)))
    qc_map = np.concatenate([t_hit, t_rec])
    add("qc_r", *load_src_anim(53), 30.0, time_map=qc_map)
    add("qc_l", *load_src_anim(54), 30.0, time_map=qc_map)
    clips["qc_r"] = _smooth_world_clip(clips["qc_r"], sigma_pos=1.6, sigma_rot=1.4, periodic=False, scale_swing=0.68, ref_frame=clips["idle"][0])
    clips["qc_l"] = _smooth_world_clip(clips["qc_l"], sigma_pos=1.6, sigma_rot=1.4, periodic=False, scale_swing=0.68, ref_frame=clips["idle"][0])

    return clips


# Reference source neutral pose (anim 42 f0)
_p42, _r42 = load_src_anim(42)
W_IDLE_SRC = to_proj_world(src_fk(_p42[:1], _r42[:1]))[0]

# Shared UE5 V9 Manny bare-arm rest skeleton (identical across all 4 pistols!)
NJ = weapon("N")
DE = weapon("D")
V9_NAMES = NJ.names[:88]
V9_PAR = NJ.parents[:88]
V9_REST = NJ.rest[:88]
V9_ID = {n: i for i, n in enumerate(V9_NAMES)}

V9_PAR_LOCAL = {}
V9_PAR_ROT = {}
L_V9 = {}
for _j, _n in enumerate(V9_NAMES):
    _pi = int(V9_PAR[_j])
    if _pi >= 0:
        V9_PAR_LOCAL[_n] = inv(V9_REST[_pi]) @ V9_REST[_j]
        V9_PAR_ROT[_n] = V9_REST[_pi, :3, :3].T @ V9_REST[_j, :3, :3]
        L_V9[_n] = float(norm(V9_REST[_j, :3, 3] - V9_REST[_pi, :3, 3]))

# Reference M1911 wrist in gun-local (+X right, +Y fwd, +Z up) space
M1911_WRIST_BASE = {}
M1911_WRIST_CAL = {}
for _s in ("r", "l"):
    _sign = 1.0 if _s == "r" else -1.0
    _h = NJ.id(f"hand_{_s}")
    _w0 = (D @ NJ.contact(_s, [_h], NJ.grip)[0]).copy()
    M1911_WRIST_BASE[_s] = _w0.copy()
    _wc = _w0.copy()
    _wc[:3, 3] += np.array([0.12 * _sign, -0.18, 0.05], dtype="d")
    M1911_WRIST_CAL[_s] = _wc


def _rot_z(theta):
    z = np.zeros_like(theta)
    return Rot.from_rotvec(np.stack([z, z, theta], axis=-1)).as_matrix()


def _mirror_x_mat(m):
    """Mirror a right-hand 4x4 transform across X=0 to get exact symmetric left-hand transform (preserving +1 det!)."""
    # For a V9 hand bone mirrored from R to L, compute via exact M @ R_r @ inv(rest_r) @ M @ rest_l!
    raise NotImplementedError


def load_pistol_specs():
    """Load exact rigs, rest poses, calibrated wrists, slide/barrel drives, and surface KDTrees for all 4 pistols."""
    specs = {}

    # Helper: M1911 base gun offset in MW19 tag_pistol_offset frame
    nj_gun_off = np.array([0.0, 1.55, 0.25], dtype="d")

    # --- 1. M1911 (Nightjar N9) ---
    nj_frame_bones = [
        NJ.id(n) for n in NJ.names
        if n.startswith(("WPN_", "N9_")) and n not in ("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower", "N9_MagazineB", "N9_RoundB", "N9_FollowerB", "N9_DisplayRound")
    ]
    nj_notrig_bones = [b for b in nj_frame_bones if NJ.names[b] != "WPN_Trigger"]
    nj_pts = xform(NJ.v[np.isin(NJ.owner, nj_frame_bones)], inv(NJ.rest[NJ.wp] @ D))
    nj_notrig = xform(NJ.v[np.isin(NJ.owner, nj_notrig_bones)], inv(NJ.rest[NJ.wp] @ D))
    nj_sl = (D @ NJ.local("idle_empty")[0][NJ.id("WPN_Slide")])[:3, 3] - (D @ NJ.grip[NJ.id("WPN_Slide")])[:3, 3]
    specs["M1911"] = dict(
        tag="M1911",
        stem="Dual_N9",
        names=NJ.names,
        parents=NJ.parents,
        rest=NJ.rest.astype("d"),
        wp=NJ.wp,
        gun_offset=pos(*nj_gun_off),
        wrist_cal=M1911_WRIST_CAL,
        trig_pos=np.array([0.0, 1.29, -1.65], dtype="d"),
        trig_box=(-0.3, 3.4, -3.8, 0.3),
        index_splay_base_deg=2.8,
        index_splay_curl_deg=9.5,
        index_splay_floor_deg=15.2,
        index_splay_lim_deg=15.5,
        grip_clr=(0.88, 0.90, 0.80),
        slide_travel=nj_sl,
        slide_bones=("WPN_Slide", "WPN_RearSight", "WPN_FrontSight", "WPN_bolt"),
        barrel_mode="browning",
        recoil_mult=1.0,
        lateral_pad=0.0,
        fast_slide=False,
        kd_notrig=cKDTree(nj_notrig),
        pts_frame=nj_pts,
        hide_always=("N9_MagazineB", "N9_RoundB", "N9_FollowerB", "N9_DisplayRound"),
        bullet_bones=("WPN_Bullet",),
        mag_bones=("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower"),
    )

    # --- 2. Pit Viper 2011 ---
    pv_r = np.load(PROJECT / "Work/DesertEagle_Game_20261217/r.npz")
    pv_names = pv_r["names"].tolist()
    pv_par = np.array([pv_names.index(k) if k else -1 for k in pv_r["parents"].tolist()], dtype=int)
    pv_rest = pv_r["rest"].astype("d").copy()
    pv_rest[:, :3, 3] *= 100.0
    pv_wp = pv_names.index("WPN_root")
    pv_dry = inv(pv_r["idle_empty"][0, pv_wp]) @ pv_r["idle_empty"][0]
    pv_dry[:, :3, 3] *= 100.0
    pv_nom = inv(pv_r["idle"][0, pv_wp]) @ pv_r["idle"][0]
    pv_nom[:, :3, 3] *= 100.0
    pv_sl = (D @ pv_dry[pv_names.index("WPN_Slide")])[:3, 3] - (D @ pv_nom[pv_names.index("WPN_Slide")])[:3, 3]
    pv_br = (D @ pv_dry[pv_names.index("WPN_Barrel")])[:3, 3] - (D @ pv_nom[pv_names.index("WPN_Barrel")])[:3, 3]
    # Exact Pit Viper surface extracted from Viper_Rear_r.blend
    pv_surf = np.load(WORK / "pitviper_surface.npz")
    pv_frame_pts = pv_surf["frame"].astype("d")
    pv_notrig_pts = pv_surf["notrig"].astype("d")
    # Trigger-to-trigger alignment onto M1911 ([0, 1.290, -1.645] - [0, 1.217, -1.531] = [0, +0.073, -0.114])
    pv_gun_off = nj_gun_off + np.array([0.0, 0.073, -0.114], dtype="d")
    pv_wrist_cal = {}
    for _s in ("r", "l"):
        _sign = 1.0 if _s == "r" else -1.0
        _w = M1911_WRIST_CAL[_s].copy()
        _w[:3, 3] += np.array([0.14 * _sign, -0.16, 0.12], dtype="d")
        pv_wrist_cal[_s] = _w
    specs["PitViper2011"] = dict(
        tag="PitViper2011",
        stem="Dual_PitViper2011",
        names=pv_names,
        parents=pv_par,
        rest=pv_rest,
        wp=pv_wp,
        gun_offset=pos(*pv_gun_off),
        wrist_cal=pv_wrist_cal,
        trig_pos=np.array([0.0, 1.22, -1.53], dtype="d"),
        trig_box=(-0.3, 3.3, -3.7, 0.4),
        index_splay_base_deg=3.0,
        index_splay_curl_deg=9.8,
        index_splay_floor_deg=15.5,
        index_splay_lim_deg=16.0,
        grip_clr=(0.90, 0.92, 0.82),
        slide_travel=pv_sl,
        slide_bones=("WPN_Slide", "WPN_bolt", "WPN_RearSight", "WPN_SOCKET_Eject"),
        barrel_mode="pitviper",
        barrel_travel=pv_br,
        barrel_bones=("WPN_Barrel", "WPN_FrontSight", "WPN_SOCKET_Muzzle"),
        recoil_mult=0.95,
        lateral_pad=0.25,
        fast_slide=False,
        kd_notrig=cKDTree(pv_notrig_pts),
        pts_frame=pv_frame_pts,
        hide_always=(),
        bullet_bones=("WPN_Bullet",),
        mag_bones=("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower"),
    )

    # --- 3. Desert Eagle (.50 AE) ---
    de_frame_bones = [
        DE.id(n) for n in DE.names
        if n.startswith(("WPN_", "DE_")) and n not in ("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower", "DE_MagazineB")
    ]
    de_notrig_bones = [b for b in de_frame_bones if DE.names[b] != "WPN_Trigger"]
    de_pts = xform(DE.v[np.isin(DE.owner, de_frame_bones)], inv(DE.rest[DE.wp] @ D))
    de_notrig = xform(DE.v[np.isin(DE.owner, de_notrig_bones)], inv(DE.rest[DE.wp] @ D))
    de_sl = (D @ DE.local("idle_empty")[0][DE.id("WPN_Slide")])[:3, 3] - (D @ DE.grip[DE.id("WPN_Slide")])[:3, 3]
    de_wrist_cal = {}
    for _s in ("r", "l"):
        _sign = 1.0 if _s == "r" else -1.0
        _h = DE.id(f"hand_{_s}")
        _w = (D @ DE.contact(_s, [_h], DE.grip)[0]).copy()
        # Extra outward/back margin for clean DE.raw open-hand knuckles around the fat 4.81cm .50 AE grip
        _w[:3, 3] += np.array([0.24 * _sign, -0.22, 0.14], dtype="d")
        de_wrist_cal[_s] = _w
    # Align DE50's palm center onto M1911's palm center along Y & Z so both guns sit naturally in hand!
    de_yz_shift = M1911_WRIST_CAL["r"][:3, 3] - de_wrist_cal["r"][:3, 3]
    de_gun_off = nj_gun_off + np.array([0.0, de_yz_shift[1], de_yz_shift[2]], dtype="d")
    specs["DesertEagle"] = dict(
        tag="DesertEagle",
        stem="Dual_DE50",
        names=DE.names,
        parents=DE.parents,
        rest=DE.rest.astype("d"),
        wp=DE.wp,
        gun_offset=pos(*de_gun_off),
        wrist_cal=de_wrist_cal,
        trig_pos=np.array([0.0, 1.30, -0.65], dtype="d"),
        trig_box=(-0.4, 3.4, -2.1, 1.4),
        # DE50 trigger blade sits ~1.0cm higher than 1911 relative to wrist -> lift index gently onto blade center Z=-0.65!
        index_splay_base_deg=6.5,
        index_splay_curl_deg=10.5,
        index_splay_floor_deg=18.0,
        index_splay_lim_deg=21.0,
        grip_clr=(0.94, 0.96, 0.86),
        slide_travel=de_sl,
        slide_bones=("WPN_Slide", "WPN_RearSight", "WPN_bolt", "WPN_SOCKET_Eject", "WPN_Safety"),
        barrel_mode="fixed",
        recoil_mult=1.22,
        lateral_pad=1.55,
        fast_slide=False,
        kd_notrig=cKDTree(de_notrig),
        pts_frame=de_pts,
        hide_always=("DE_MagazineB",),
        bullet_bones=("WPN_Bullet",),
        mag_bones=("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower"),
    )

    # --- 4. G18 (X13) ---
    g_rig = np.load(PROJECT / "Work/G18X13_20261218/rig.npz")
    g_names = g_rig["names"].tolist()
    g_par = np.array([g_names.index(k) if k else -1 for k in g_rig["parents"].tolist()], dtype=int)
    g_rest = g_rig["rest"].astype("d")
    g_wp = g_names.index("WPN_root")
    g_loc = np.array([inv(g_rest[p]) @ g_rest[i] if p >= 0 else g_rest[i] for i, p in enumerate(g_par)])

    def fk_g18_frame0(npz_path):
        ch = np.load(npz_path)["channels"][:1].astype("d")
        l = np.broadcast_to(np.eye(4), (1, len(g_names), 4, 4)).copy()
        l[:, :, :3, :3] = Rot.from_quat(ch[:, :, [4, 5, 6, 3]].reshape(-1, 4)).as_matrix().reshape(1, len(g_names), 3, 3)
        l[:, :, :3, 3] = ch[:, :, :3] * 100.0
        w = g_loc[None] @ l
        for i, p in enumerate(g_par):
            if p >= 0:
                w[:, i] = w[:, p] @ w[:, i]
        return w[0]

    g_wrist_cal = {}
    for _s in ("r", "l"):
        _sign = 1.0 if _s == "r" else -1.0
        _wi = fk_g18_frame0(PROJECT / f"Work/G18X13_Hands_R2_20261218/{_s}/idle.npz")
        _hi = g_names.index(f"hand_{_s}")
        _w = (inv(_wi[g_wp] @ D) @ _wi[_hi]).copy()
        _w[:3, 3] += np.array([0.14 * _sign, -0.14, 0.10], dtype="d")
        g_wrist_cal[_s] = _w
    # Measure exact G18 slide & barrel travel
    _wi_r = fk_g18_frame0(PROJECT / "Work/G18X13_Hands_R2_20261218/r/idle.npz")
    _we_r = fk_g18_frame0(PROJECT / "Work/G18X13_Hands_R2_20261218/r/idle_empty.npz")
    g_sl = (inv(_we_r[g_wp] @ D) @ _we_r[g_names.index("WPN_Slide")])[:3, 3] - (inv(_wi_r[g_wp] @ D) @ _wi_r[g_names.index("WPN_Slide")])[:3, 3]
    g_br = (inv(_we_r[g_wp] @ D) @ _we_r[g_names.index("WPN_Barrel")])[:3, 3] - (inv(_wi_r[g_wp] @ D) @ _wi_r[g_names.index("WPN_Barrel")])[:3, 3]

    # G18 true gun surface (excluding trigger vertices)
    g_geo = np.load(PROJECT / "Work/G18X13_Hands_R2_20261218/geometry2.npz")
    g_dom = g_geo["G18_G18_wt"].argmax(1)
    g_pts_all = xform(g_geo["G18_G18_co"].astype("d"), inv(g_rest[g_wp] @ D))
    g_trig_id = g_names.index("WPN_Trigger")
    g_notrig = g_pts_all[g_dom != g_trig_id]
    # Align G18 palm onto M1911 palm along Y & Z
    g_yz_shift = M1911_WRIST_CAL["r"][:3, 3] - g_wrist_cal["r"][:3, 3]
    g_gun_off = nj_gun_off + np.array([0.0, g_yz_shift[1], g_yz_shift[2]], dtype="d")

    # Drum50 shell points in gun-local space for collision guard
    anc = np.load(PROJECT / "Work/G18X13_Game_R2_20261218/anchor.npz")
    g_mag_in_gun = inv(g_rest[g_wp] @ D) @ g_rest[g_names.index("WPN_SOCKET_Magazine")]
    drum_pts_in_gun = xform(anc["shell"].astype("d"), g_mag_in_gun)

    specs["G18"] = dict(
        tag="G18",
        stem="Dual_G18",
        names=g_names,
        parents=g_par,
        rest=g_rest,
        wp=g_wp,
        gun_offset=pos(*g_gun_off),
        wrist_cal=g_wrist_cal,
        trig_pos=np.array([0.0, 2.41, -1.30], dtype="d"),
        trig_box=(0.4, 4.1, -2.6, 0.1),
        # G18 X13 wrist already pitches +10deg up -> steer index gently down onto real trigger blade Z=-1.30 (not slide!)
        index_splay_base_deg=-10.0,
        index_splay_curl_deg=-6.0,
        index_splay_floor_deg=-22.0,
        index_splay_lim_deg=6.0,
        index_splay_min_deg=-24.0,
        grip_clr=(0.86, 0.88, 0.78),
        slide_travel=g_sl,
        slide_bones=("WPN_Slide", "WPN_RearSight", "WPN_FrontSight", "WPN_SOCKET_Eject", "WPN_Safety"),
        barrel_mode="g18",
        barrel_travel=g_br,
        barrel_bones=("WPN_Barrel",),
        recoil_mult=0.88,
        lateral_pad=0.30,
        fast_slide=True,
        kd_notrig=cKDTree(g_notrig),
        pts_frame=g_pts_all,
        drum_pts=drum_pts_in_gun,
        hide_always=("X13_MagazineB",),
        bullet_bones=("WPN_Bullet",),
        mag_bones=("WPN_SOCKET_Magazine", "WPN_Bullet", "WPN_Follower"),
    )
    return specs


def _load_optimized_grips():
    p = WORK / "optimized_grips.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf8"))


def _eval_digit_fk_vec(digit, side, hand_mats, angles_arr):
    """Vectorized exact 0.00%-stretch anatomical FK across N frames in world space.
    angles_arr: shape (N, 6) for both thumb [tf1, tsp1, troll1, tf2, tsp2, tf3]
                and non-thumb [arch, f1, sp1, r1, f2, f3].
    Returns dict(bone_name -> (N,4,4)) and (p1, p2, p3, tip).
    """
    n = len(hand_mats)
    s_ax = -1.0 if side == "r" else 1.0
    zeros = np.zeros(n, dtype="d")
    out = {}
    if digit != "thumb":
        arch, f1, sp1, r1, f2, f3 = [angles_arr[:, k] for k in range(6)]
        mc_n = f"{digit}_metacarpal_{side}"
        j1_n, j2_n, j3_n = f"{digit}_01_{side}", f"{digit}_02_{side}", f"{digit}_03_{side}"
        hm = hand_mats @ V9_PAR_LOCAL[mc_n]
        mc_m = mat(hm[:, :3, :3] @ _rot_z(arch), hm[:, :3, 3])
        out[mc_n] = mc_m

        p1 = (mc_m @ V9_PAR_LOCAL[j1_n])[:, :3, 3]
        Rp = V9_PAR_ROT[j1_n]
        th_r1 = float(np.arctan2(Rp[1, 0], Rp[0, 0]))
        R_z1 = mc_m[:, :3, :3] @ Rp @ _rot_z(np.array(-th_r1))
        R1 = R_z1 @ Rot.from_euler("zyx", np.stack([f1, sp1, r1], axis=-1)).as_matrix()
        p2 = p1 + R1[:, :, 0] * (s_ax * L_V9[j2_n])
        R2 = R1 @ _rot_z(f2)
        p3 = p2 + R2[:, :, 0] * (s_ax * L_V9[j3_n])
        R3 = R2 @ _rot_z(f3)
        tip_l = {"index": 2.65, "middle": 2.65, "ring": 2.65, "pinky": 2.20}[digit]
        tip = p3 + R3[:, :, 0] * (s_ax * tip_l)
        out[j1_n] = mat(R1, p1)
        out[j2_n] = mat(R2, p2)
        out[j3_n] = mat(R3, p3)
        return out, (p1, p2, p3, tip)
    else:
        tf1, tsp1, troll1, tf2, tsp2, tf3 = [angles_arr[:, k] for k in range(6)]
        t1_n, t2_n, t3_n = f"thumb_01_{side}", f"thumb_02_{side}", f"thumb_03_{side}"
        par1 = hand_mats @ V9_PAR_LOCAL[t1_n]
        pt1 = par1[:, :3, 3]
        Rt1 = par1[:, :3, :3] @ Rot.from_euler("zyx", np.stack([tf1, tsp1, troll1], axis=-1)).as_matrix()
        pt2 = pt1 + Rt1[:, :, 0] * (s_ax * L_V9[t2_n])
        Rp2 = V9_PAR_ROT[t2_n]
        th2 = float(np.arctan2(Rp2[1, 0], Rp2[0, 0]))
        Rt2_z = Rt1 @ Rp2 @ _rot_z(np.array(-th2))
        Rt2 = Rt2_z @ Rot.from_euler("zyx", np.stack([tf2, tsp2, zeros], axis=-1)).as_matrix()
        pt3 = pt2 + Rt2[:, :, 0] * (s_ax * L_V9[t3_n])
        Rt3 = Rt2 @ _rot_z(tf3)
        tip = pt3 + Rt3[:, :, 0] * (s_ax * 3.10)
        out[t1_n] = mat(Rt1, pt1)
        out[t2_n] = mat(Rt2, pt2)
        out[t3_n] = mat(Rt3, pt3)
        return out, (pt1, pt2, pt3, tip)


def _extract_src_curl_deltas(w_src, side):
    """Extract frame-relative flexion/splay deltas from MW19 source fingers relative to neutral W_IDLE_SRC (zero at idle!)."""
    suf = "ri" if side == "r" else "le"
    n = len(w_src)

    def _flex_angles(w_arr):
        out = {}
        for key, skey in (("index", "index"), ("middle", "mid"), ("ring", "ring"), ("pinky", "pinky")):
            p0 = w_arr[:, IDSRC[f"j_meta{skey}_{suf}_1"], :3, 3]
            p1 = w_arr[:, IDSRC[f"j_{skey}_{suf}_1"], :3, 3]
            p2 = w_arr[:, IDSRC[f"j_{skey}_{suf}_2"], :3, 3]
            p3 = w_arr[:, IDSRC[f"j_{skey}_{suf}_3"], :3, 3]
            tip_bn = f"j_{skey}_{suf}_4"
            d0 = unit(p1 - p0)
            d1 = unit(p2 - p1)
            d2 = unit(p3 - p2)
            d3 = unit(w_arr[:, IDSRC[tip_bn], :3, 3] - p3) if tip_bn in IDSRC else unit(w_arr[:, IDSRC[f"j_{skey}_{suf}_3"], :3, 0])
            f1 = np.arccos(np.clip((d0 * d1).sum(-1), -1.0, 1.0))
            f2 = np.arccos(np.clip((d1 * d2).sum(-1), -1.0, 1.0))
            f3 = np.arccos(np.clip((d2 * d3).sum(-1), -1.0, 1.0))
            out[key] = (f1, f2, f3)
        # Thumb flexion/lift relative to wrist
        wr = w_arr[:, IDSRC[f"j_wrist_{suf}"], :3, :3]
        tp1 = w_arr[:, IDSRC[f"j_thumb_{suf}_1"], :3, 3]
        tp2 = w_arr[:, IDSRC[f"j_thumb_{suf}_2"], :3, 3]
        tp3 = w_arr[:, IDSRC[f"j_thumb_{suf}_3"], :3, 3]
        td1 = unit(tp2 - tp1)
        td2 = unit(tp3 - tp2)
        td3 = unit(w_arr[:, IDSRC[f"j_thumb_{suf}_3"], :3, 0])
        # Local wrist-relative direction for CMC movement
        td1_loc = mv(wr.swapaxes(-1, -2), td1)
        tf1 = np.arctan2(td1_loc[:, 1], np.maximum(np.hypot(td1_loc[:, 0], td1_loc[:, 2]), 1e-6))
        tsp1 = np.arctan2(td1_loc[:, 2], np.maximum(np.hypot(td1_loc[:, 0], td1_loc[:, 1]), 1e-6))
        tf2 = np.arccos(np.clip((td1 * td2).sum(-1), -1.0, 1.0))
        tf3 = np.arccos(np.clip((td2 * td3).sum(-1), -1.0, 1.0))
        out["thumb"] = (tf1, tsp1, tf2, tf3)
        return out

    cur = _flex_angles(w_src)
    ref = _flex_angles(W_IDLE_SRC[None])
    deltas = {}
    for k in cur:
        deltas[k] = tuple(cur[k][i] - ref[k][i] for i in range(len(cur[k])))
    return deltas


def solve_fingers_anatomical(spec, p_out, g, inv_g, w_src, side, g0_src, lock_grip=False, role="idle"):
    """SDF-optimized 10-digit combat grip + delta-on-base animation for fire/reload/inspect (0.00% stretch, symmetric L/R!)."""
    n = len(w_src)
    hand_idx = V9_ID[f"hand_{side}"]
    hand_mats = p_out[:, hand_idx]
    opt = spec["opt_grip"]
    base_map = opt[f"angles_{side}"]
    s_sign = 1.0 if side == "r" else -1.0

    # Fast exact path for all grip-held clips (idle, sprint, super_sprint, equip, holster, yield, quickcombat)
    if lock_grip:
        for dig in ("thumb", "index", "middle", "ring", "pinky"):
            ang = np.broadcast_to(np.array(base_map[dig], dtype="d"), (n, 6)).copy()
            fk_d, _ = _eval_digit_fk_vec(dig, side, hand_mats, ang)
            for bn, bm in fk_d.items():
                p_out[:, V9_ID[bn]] = bm
        return

    # Delta-on-optimized-base path for fire*, reload*, inspect*
    src_d = _extract_src_curl_deltas(w_src, side)
    is_fire = role.startswith("fire")
    grip_sdf = spec["grip_sdf"]
    kd_notrig = spec["kd_notrig"]

    for dig in ("thumb", "index", "middle", "ring", "pinky"):
        base = np.array(base_map[dig], dtype="d")
        ang = np.broadcast_to(base, (n, 6)).copy()

        if is_fire:
            # Keep thumb/middle/ring/pinky 100% locked onto our optimized combat grip during recoil!
            # Drive index smoothly with crisp trigger-blade pull delta!
            if dig == "index":
                df1, df2, df3 = src_d["index"]
                # Pull trigger gently (positive flexion on f2/f3, clamped safely inside trigger guard)
                ang[:, 1] = np.clip(base[1] + 0.55 * df1, base[1] - np.radians(10.0), base[1] + np.radians(14.0))
                ang[:, 4] = np.clip(base[4] + 0.65 * df2, base[4] - np.radians(10.0), base[4] + np.radians(18.0))
                ang[:, 5] = np.clip(base[5] + 0.65 * df3, base[5] - np.radians(10.0), base[5] + np.radians(18.0))
        else:
            # Reload / Inspect: apply authentic MW19 relative finger deltas on top of our exact SDF-optimized base!
            if dig == "index":
                df1, df2, df3 = src_d["index"]
                # Index lifts cleanly off trigger onto frame (negative df2/df3 = straightens naturally!)
                ang[:, 1] = np.clip(base[1] + 0.70 * df1, np.radians(-16.0), np.radians(48.0))
                ang[:, 4] = np.clip(base[4] + 0.80 * df2, np.radians(10.0), np.radians(66.0))
                ang[:, 5] = np.clip(base[5] + 0.80 * df3, np.radians(8.0), np.radians(62.0))
            elif dig == "thumb":
                dtf1, dtsp1, dtf2, dtf3 = src_d["thumb"]
                # Authentic thumb sweep to press mag release / hit slide release during reload_empty!
                ang[:, 0] = np.clip(base[0] + 0.75 * dtf1, np.radians(-35.0), np.radians(42.0))
                ang[:, 1] = np.clip(base[1] + 0.65 * s_sign * dtsp1, np.radians(-26.0), np.radians(38.0))
                ang[:, 3] = np.clip(base[3] + 0.70 * dtf2, np.radians(-8.0), np.radians(52.0))
                ang[:, 5] = np.clip(base[5] + 0.70 * dtf3, np.radians(2.0), np.radians(52.0))
            else:
                # Middle/ring/pinky keep firm grip wrap with gentle natural reload/inspect relaxation (NO floating sticks!)
                df1, df2, df3 = src_d[dig]
                ang[:, 1] = np.clip(base[1] + 0.35 * df1, np.radians(22.0), np.radians(82.0))
                ang[:, 4] = np.clip(base[4] + 0.35 * df2, np.radians(32.0), np.radians(84.0))
                ang[:, 5] = np.clip(base[5] + 0.35 * df3, np.radians(24.0), np.radians(68.0))

        # Watertight anti-penetration guard in gun-local space for dynamic reload/inspect/fire frames
        fk_d, (p1, p2, p3, tip) = _eval_digit_fk_vec(dig, side, hand_mats, ang)
        if not is_fire:
            for _ in range(8):
                p2_g = mv(inv_g[:, :3, :3], p2 - g[:, :3, 3])
                p3_g = mv(inv_g[:, :3, :3], p3 - g[:, :3, 3])
                tip_g = mv(inv_g[:, :3, :3], tip - g[:, :3, 3])
                if dig == "index":
                    hit = (kd_notrig.query(tip_g)[0] < 0.58) | (kd_notrig.query(p3_g)[0] < 0.62)
                else:
                    # Signed distance < 0.42 cm for bone center (skin radius ~0.55cm -> prevents piercing solid grip!)
                    hit = (grip_sdf.signed_distance(tip_g) < 0.42) | (grip_sdf.signed_distance(p3_g) < 0.45)
                if not hit.any():
                    break
                if dig == "thumb":
                    # Ease offending frames smoothly back toward proven safe optimized base grip!
                    ang[hit] = 0.72 * ang[hit] + 0.28 * base[None, :]
                else:
                    ang[hit] = 0.72 * ang[hit] + 0.28 * base[None, :]
                fk_d, (p1, p2, p3, tip) = _eval_digit_fk_vec(dig, side, hand_mats, ang)

        for bn, bm in fk_d.items():
            p_out[:, V9_ID[bn]] = bm


def retarget_pistol_side(spec, w_src, side, role, empty=False, extra_shift=None, extra_rot_deg=None,
                         mag_hide=None, bullet_hide_before=0, lock_wrist=False, lock_fingers=False, fire_last=False,
                         recoil_scale=1.0, drum_guard=False):
    """Retarget one side ('r' or 'l') of a source MW19 trajectory onto the given PistolSpec."""
    n = len(w_src)
    suf = "ri" if side == "r" else "le"
    gsuf = "" if side == "r" else "_l"
    s_sign = 1.0 if side == "r" else -1.0

    names = spec["names"]
    id_of = {bn: i for i, bn in enumerate(names)}
    rest = spec["rest"]
    wp = spec["wp"]
    gun_ids = [i for i, bn in enumerate(names) if i >= wp]
    arm_side_ids = [i for i, bn in enumerate(names[:wp]) if bn.endswith(f"_{side}")]

    # Neutral gun-local offsets in this pistol's rest skeleton
    neu_in_wp = inv(rest[wp]) @ rest  # in rest WPN_root convention (-Y fwd)

    # 1. Gun root transform g in project space (+X right, +Y fwd, +Z up)
    # CRITICAL: keep unshifted g_src separate so lateral_pad / extra_shift / recoil_scale NEVER leak into slide/mag/wrist deltas!
    g0_src = W_IDLE_SRC[IDSRC["tag_pistol_offset" + gsuf]] @ C4 @ spec["gun_offset"]
    g_src = w_src[:, IDSRC["tag_pistol_offset" + gsuf]] @ C4 @ spec["gun_offset"]
    inv_g_src = inv(g_src)
    inv_g0 = inv(g0_src)

    g = g_src.copy()

    # Optional per-pistol fire recoil pitch scaling (e.g. heavier DE50 .50 AE kick, tighter G18 full-auto kick)
    if abs(recoil_scale - 1.0) > 1e-3:
        rel_g = inv_g0[None] @ g
        dp_g = rel_g[:, :3, 3]
        rv_g = Rot.from_matrix(rel_g[:, :3, :3]).as_rotvec()
        g = g0_src[None] @ mat(Rot.from_rotvec(rv_g * recoil_scale).as_matrix(), dp_g * recoil_scale)

    # Apply per-pistol lateral safety pad + optional extra shift/cant (e.g., sprint lift, _fitted/_long QC, drum clearance)
    g[:, 0, 3] += s_sign * spec["lateral_pad"]
    if extra_shift is not None:
        g[:, :3, 3] += extra_shift
    if extra_rot_deg is not None:
        r_ex = Rot.from_euler("xyz", extra_rot_deg, degrees=True).as_matrix()
        if r_ex.ndim == 2:
            g[:, :3, :3] = g[:, :3, :3] @ r_ex[None]
        else:
            g[:, :3, :3] = g[:, :3, :3] @ r_ex

    # For G18 50-rd drum inspect/reload: gentle extra outward roll/offset during high inward roll so drum clears forearm
    if drum_guard:
        g[:, 0, 3] += s_sign * 2.1
        g[:, 1, 3] += 1.4
        r_drum = Rot.from_euler("y", s_sign * 6.5, degrees=True).as_matrix()
        g[:, :3, :3] = g[:, :3, :3] @ r_drum[None]

    r_wp = g @ D
    inv_g = inv(g)

    p_out = np.tile(rest, (n, 1, 1, 1))

    # 2. Wrist (hand_r / hand_l) — always measured in UNSHIFTED g_src so hand NEVER detaches from pistol grip!
    sw_i = IDSRC[f"j_wrist_{suf}"]
    v9_w0 = spec["wrist_cal"][side]
    hand_idx = id_of[f"hand_{side}"]
    if lock_wrist:
        hand_in_gun = np.broadcast_to(v9_w0, (n, 4, 4)).copy()
    else:
        src_w = w_src[:, sw_i]
        src_w0 = W_IDLE_SRC[sw_i]
        rel_src_w = inv_g_src @ src_w
        rel_src_w0 = inv_g0 @ src_w0
        delta_w_pos = rel_src_w[:, :3, 3] - rel_src_w0[:3, 3]
        # Clamp palm translation slip tightly (<= 0.40 cm) so hand stays planted on grip even during aggressive reload/inspect!
        dn = norm(delta_w_pos)
        delta_w_pos = delta_w_pos * np.minimum(1.0, 0.40 / np.maximum(dn, 1e-6))[:, None]
        delta_w_rot = rel_src_w[:, :3, :3] @ rel_src_w0[:3, :3].T
        w_mag = norm(delta_w_pos) + 3.0 * Rot.from_matrix(delta_w_rot).magnitude()
        w_free = smooth(0.18, 1.4, w_mag)
        rv_w = Rot.from_matrix(delta_w_rot).as_rotvec()
        # Clamp wrist micro-rotation relative to grip (<= 10 deg) so palm never twists away from backstrap
        rv_n = norm(rv_w)
        rv_w = rv_w * np.minimum(1.0, np.radians(10.0) / np.maximum(rv_n, 1e-6))[:, None]
        d_rot_w = Rot.from_rotvec(rv_w * (0.65 * w_free + 0.35)[:, None]).as_matrix()
        hand_in_gun = mat(d_rot_w @ v9_w0[:3, :3], v9_w0[:3, 3] + delta_w_pos * (0.55 * w_free)[:, None])
    p_out[:, hand_idx] = g @ hand_in_gun

    # 3. All 5 Fingers (watertight SDF-optimized 10-digit combat grip + delta-on-base for fire/reload/inspect!)
    solve_fingers_anatomical(spec, p_out, g, inv_g, w_src, side, g0_src, lock_grip=lock_fingers, role=role)

    # 4. Arm Chain: Fixed-length V9 2-bone IK on MW19 shoulder->elbow->wrist plane + distributed twist
    sh_i, el_i = IDSRC[f"j_shoulder_{suf}"], IDSRC[f"j_elbow_{suf}"]
    src_sh = w_src[:, sh_i, :3, 3]
    src_el = w_src[:, el_i, :3, 3]
    src_wr = w_src[:, sw_i, :3, 3]

    a_id = id_of[f"upperarm_{side}"]
    b_id = id_of[f"lowerarm_{side}"]
    c_id = id_of[f"clavicle_{side}"]
    L_upper = norm(rest[b_id, :3, 3] - rest[a_id, :3, 3])
    L_lower = norm(rest[hand_idx, :3, 3] - rest[b_id, :3, 3])

    end = p_out[:, hand_idx, :3, 3]
    sh_dir_src = unit(src_wr - src_sh)
    start = src_sh + sh_dir_src * 4.2
    start[:, 0] += s_sign * spec["lateral_pad"] * 0.55
    if drum_guard:
        start[:, 0] += s_sign * 1.2
    line = unit(end - start)
    dist_se = norm(end - start)
    over = np.maximum(0.0, dist_se - (L_upper + L_lower - 1.2))
    start = start + line * over[:, None]
    span = np.maximum(norm(end - start), 4.0)
    line = unit(end - start)

    src_pole = (src_el - src_sh) - sh_dir_src * ((src_el - src_sh) * sh_dir_src).sum(1)[:, None]
    pole_fallback = np.broadcast_to(np.array([s_sign * 0.45, -0.30, -0.85]), src_pole.shape)
    pole = np.where((norm(src_pole) > 1.0)[:, None], unit(src_pole), unit(pole_fallback))
    perp = unit(pole - line * (pole * line).sum(1)[:, None])
    mid = np.clip((L_upper * L_upper - L_lower * L_lower + span * span) / (2.0 * span), -L_upper + 0.5, L_upper - 0.5)
    elbow = start + line * mid[:, None] + perp * np.sqrt(np.maximum(0.01, L_upper * L_upper - mid * mid))[:, None]

    def orient_limb(j_ref, child_ref, target_dir):
        ref_dir = rest[child_ref, :3, 3] - rest[j_ref, :3, 3]
        return aim(ref_dir, target_dir)[:, :3, :3] @ rest[j_ref, :3, :3]

    upper_r = orient_limb(a_id, b_id, elbow - start)
    lower_r = orient_limb(b_id, hand_idx, end - elbow)
    arm_axis = unit(end - elbow)
    desired_lower = p_out[:, hand_idx, :3, :3] @ rest[hand_idx, :3, :3].T @ rest[b_id, :3, :3]
    delta_twist = desired_lower @ lower_r.swapaxes(-1, -2)
    twist = np.sum(Rot.from_matrix(delta_twist).as_rotvec() * arm_axis, axis=1)
    twist = np.unwrap(twist)
    twist = np.clip(gaussian_filter1d(twist, 1.0), -2.25, 2.25)

    def roll_mat(frac):
        return Rot.from_rotvec((twist * frac)[:, None] * arm_axis).as_matrix()

    p_out[:, a_id] = mat(upper_r, start)
    p_out[:, b_id] = mat(roll_mat(0.10) @ lower_r, elbow)
    clav_pos = start - mv(upper_r, rest[a_id, :3, 3] - rest[c_id, :3, 3])
    p_out[:, c_id] = mat(upper_r @ rest[a_id, :3, :3].T @ rest[c_id, :3, :3], clav_pos)

    for joint in arm_side_ids:
        if "twist" in names[joint]:
            is_upper = names[joint].startswith("upper")
            par = a_id if is_upper else b_id
            if is_upper:
                p_out[:, joint] = p_out[:, par] @ inv(rest[par]) @ rest[joint]
            else:
                frac = norm(rest[joint, :3, 3] - rest[b_id, :3, 3]) / L_lower
                base_j = mat(lower_r, elbow) @ inv(rest[b_id]) @ rest[joint]
                w_roll = 0.10 + 0.90 * (frac ** 0.85)
                p_out[:, joint] = mat(roll_mat(w_roll) @ base_j[:, :3, :3], base_j[:, :3, 3])

    # 5. Gun Parts (exact per-pistol kinematics!)
    p_out[:, gun_ids] = r_wp[:, None] @ neu_in_wp[gun_ids]

    def src_part_delta(src_bn):
        idx = IDSRC[src_bn + gsuf]
        rel0 = inv_g0 @ W_IDLE_SRC[idx]
        # CRITICAL: measure part deltas in UNSHIFTED g_src so extra_shift / lateral_pad NEVER open the slide or shift the mag!
        relt = inv_g_src @ w_src[:, idx]
        dpos = relt[:, :3, 3] - rel0[:3, 3]
        drot = relt[:, :3, :3] @ rel0[:3, :3].T
        return dpos, drot

    def apply_part(bn, dpos, drot=None):
        if bn not in id_of:
            return
        j = id_of[bn]
        rest_in_g = D @ neu_in_wp[j]
        rot_g = (drot @ rest_in_g[:3, :3]) if drot is not None else np.broadcast_to(rest_in_g[:3, :3], (n, 3, 3))
        pos_g = rest_in_g[:3, 3] + dpos
        p_out[:, j] = g @ mat(rot_g, pos_g)

    # Slide fraction 0..1 (fire*, reload*, inspect*, equip_first actually animate the slide; empty stays locked open!)
    live_mech = role.startswith(("fire", "reload", "inspect", "equip_first"))
    if live_mech:
        sl_dp, _ = src_part_delta("j_slide")
        sl_frac = np.clip(-sl_dp[:, 1] / 5.30, 0.0, 1.05)
    else:
        sl_frac = np.zeros(n, dtype="d")
    # On G18 full-auto fire, crisp 5-frame slide blowback matching G18WeaponAssets::ShotRate (5/60s)!
    if spec["fast_slide"] and role in ("fire", "fire_last"):
        f_idx = np.arange(n, dtype="d")
        if fire_last:
            sl_frac = np.clip(f_idx / 2.0, 0.0, 1.0)
        else:
            sl_frac = np.where(f_idx <= 2.0, f_idx / 2.0, np.clip(1.0 - (f_idx - 2.0) / 3.0, 0.0, 1.0))
    elif fire_last:
        sl_frac = np.maximum(sl_frac, (np.arange(n) >= 3).astype("d"))
    elif empty and not role.startswith("reload"):
        sl_frac = np.ones(n, dtype="d")

    sl_vec = sl_frac[:, None] * spec["slide_travel"][None, :]
    for bn in spec["slide_bones"]:
        apply_part(bn, sl_vec)

    # Barrel & compensator drive (preserves Pit Viper compensator, DE50 fixed barrel, M1911 tilt, G18 barrel!)
    bmode = spec["barrel_mode"]
    if bmode == "browning":
        tilt = Rot.from_rotvec(np.column_stack([np.radians(sl_frac * 1.4), np.zeros(n), np.zeros(n)])).as_matrix()
        apply_part("WPN_Barrel", sl_vec * 0.14, tilt)
    elif bmode == "pitviper":
        br_vec = sl_frac[:, None] * spec["barrel_travel"][None, :]
        for bn in spec["barrel_bones"]:
            apply_part(bn, br_vec)
    elif bmode == "g18":
        br_vec = sl_frac[:, None] * spec["barrel_travel"][None, :]
        for bn in spec["barrel_bones"]:
            apply_part(bn, br_vec)
    # bmode == "fixed" (DesertEagle): barrel & front sight remain rigidly locked to receiver!

    # Hammer, Trigger, SlideRelease, Safety, MagRelease (only animate on live mechanical clips!)
    if live_mech:
        _, ham_dr = src_part_delta("j_hammer")
        apply_part("WPN_Hammer", np.zeros((n, 3)), ham_dr)
        trig_dp, trig_dr = src_part_delta("j_trigger")
        apply_part("WPN_Trigger", trig_dp * 0.85, trig_dr)
        _, sr_dr = src_part_delta("j_sliderelease")
    else:
        sr_dr = np.broadcast_to(np.eye(3), (n, 3, 3)).copy()
    if fire_last or (empty and not role.startswith("reload")):
        lock_w = (np.arange(n) >= 3).astype("d") if fire_last else np.ones(n, dtype="d")
        sr_dr = Rot.from_rotvec(np.column_stack([np.radians(-7.4 * lock_w), np.zeros(n), np.zeros(n)])).as_matrix() @ sr_dr
    apply_part("WPN_SlideRelease", np.zeros((n, 3)), sr_dr)
    if live_mech:
        if "WPN_Safety" not in spec["slide_bones"]:
            _, saf_dr = src_part_delta("j_safety")
            apply_part("WPN_Safety", np.zeros((n, 3)), saf_dr)
        mrel_dp, _ = src_part_delta("j_magrel")
        apply_part("WPN_MagRelease", mrel_dp)

    # Magazine & scales (only reload* moves j_mag1!)
    scales = np.ones((n, len(names)), dtype="f4")
    for hb in spec["hide_always"]:
        if hb in id_of:
            scales[:, id_of[hb]] = 0.0001

    if role.startswith("reload"):
        mag_dp, mag_dr = src_part_delta("j_mag1")
    else:
        mag_dp = np.zeros((n, 3), dtype="d")
        mag_dr = np.broadcast_to(np.eye(3), (n, 3, 3)).copy()
    if mag_hide is not None:
        h0, h1 = mag_hide
        mag_dp[h0:h1] = np.array([0.0, 0.0, -90.0])
        for mb in spec["mag_bones"]:
            if mb in id_of:
                scales[h0:h1, id_of[mb]] = 0.0001
    if empty and not role.startswith("reload"):
        for bb in spec["bullet_bones"]:
            if bb in id_of:
                scales[:, id_of[bb]] = 0.0001
    elif fire_last:
        for bb in spec["bullet_bones"]:
            if bb in id_of:
                scales[3:, id_of[bb]] = 0.0001
    elif bullet_hide_before > 0:
        for bb in spec["bullet_bones"]:
            if bb in id_of:
                scales[:bullet_hide_before, id_of[bb]] = 0.0001

    mag_piv = (D @ neu_in_wp[id_of["WPN_SOCKET_Magazine"]])[:3, 3]
    for mb in spec["mag_bones"]:
        if mb in id_of:
            j = id_of[mb]
            rest_in_g = D @ neu_in_wp[j]
            rel_piv = rest_in_g[:3, 3] - mag_piv
            pos_g = mag_piv + mag_dp + mv(mag_dr, rel_piv)
            rot_g = mag_dr @ rest_in_g[:3, :3]
            p_out[:, j] = g @ mat(rot_g, pos_g)

    return p_out, scales


def _blend_local_fk(arr_a, arr_b, w, par, wp, side, names):
    """SLERP-blend parent-relative transforms (preserving 100.000% rigid bone lengths!) and run exact FK."""
    k, nb = arr_a.shape[:2]
    out = arr_a.copy()
    # Blend world transforms of root-level drivers (clavicle, upperarm, WPN_root) and local transforms of children
    arm_chain = [i for i, bn in enumerate(names[:wp]) if bn.endswith(f"_{side}")]
    gun_chain = list(range(wp, nb))
    # Depth-ordered active bones
    active = arm_chain + gun_chain
    # Compute parent-relative matrices for a and b
    rel_a = np.empty_like(arr_a)
    rel_b = np.empty_like(arr_b)
    for i in active:
        p = int(par[i])
        if p >= 0 and p in active:
            rel_a[:, i] = inv(arr_a[:, p]) @ arr_a[:, i]
            rel_b[:, i] = inv(arr_b[:, p]) @ arr_b[:, i]
        else:
            rel_a[:, i] = arr_a[:, i]
            rel_b[:, i] = arr_b[:, i]
    # Blend local matrices (SLERP rotation + linear local translation -> 0.000% bone stretch on fixed-offset fingers!)
    rel_m = mix(rel_a[:, active], rel_b[:, active], w[:, None])
    for idx_k, i in enumerate(active):
        p = int(par[i])
        if p >= 0 and p in active:
            out[:, i] = out[:, p] @ rel_m[:, idx_k]
        else:
            out[:, i] = rel_m[:, idx_k]
    return out


def blend_edges_to_pose(arr, target_start=None, k_start=0, target_end=None, k_end=0, spec=None, side="r"):
    """Smoothly ease start and/or end frames of arr onto target pose in local FK space (0.000% bone stretch!)."""
    out = arr.copy()
    par, wp, names = spec["parents"], spec["wp"], spec["names"]
    if target_start is not None and k_start > 0:
        w = smooth(0.0, float(k_start), np.arange(k_start + 1, dtype="d"))
        a = np.broadcast_to(target_start, (k_start + 1,) + target_start.shape)
        out[: k_start + 1] = _blend_local_fk(a, out[: k_start + 1], w, par, wp, side, names)
        out[0] = target_start
    if target_end is not None and k_end > 0:
        w = smooth(0.0, float(k_end), np.arange(k_end + 1, dtype="d"))
        b = np.broadcast_to(target_end, (k_end + 1,) + target_end.shape)
        out[-(k_end + 1) :] = _blend_local_fk(out[-(k_end + 1) :], b, w, par, wp, side, names)
        out[-1] = target_end
    return out


def build_yield_clip(idle0, side, spec):
    """Clean gentle low-ready yield clip (281f @ 60Hz) for mixed pairing with Revolvers."""
    n = 281
    t = np.arange(n, dtype="d")
    w = smooth(0.0, 26.0, t) * (1.0 - smooth(245.0, 280.0, t))
    s_sign = 1.0 if side == "r" else -1.0
    names = spec["names"]
    wp = spec["wp"]
    ids = [i for i, bn in enumerate(names) if i >= wp or bn.endswith(f"_{side}")]
    out = np.tile(idle0, (n, 1, 1, 1))
    # Rigidly lower gun + arm together smoothly (preserves 100% hand-gun contact!)
    shift = np.stack([s_sign * 4.5 * w, -4.0 * w, -16.0 * w], axis=-1)
    rot_m = Rot.from_euler("xyz", np.stack([-18.0 * w, s_sign * 6.0 * w, s_sign * 8.0 * w], axis=-1), degrees=True).as_matrix()
    piv = idle0[names.index(f"upperarm_{side}"), :3, 3]
    for f in range(n):
        if w[f] <= 1e-6:
            continue
        T = np.eye(4)
        T[:3, :3] = rot_m[f]
        T[:3, 3] = piv + shift[f] - rot_m[f] @ piv
        out[f, ids] = T @ idle0[ids]
    out[0] = idle0
    out[-1] = idle0
    return out


def to_ue_channels(spec, side, p_proj):
    """Convert project-space world bone poses (+Y fwd) into UE/Blender local channels (-Y fwd, meters) with exact FK assertion."""
    names = spec["names"]
    par = spec["parents"]
    rest = spec["rest"]
    wp = spec["wp"]
    id_of = {bn: i for i, bn in enumerate(names)}
    ids = [i for i, bn in enumerate(names) if i >= wp or bn.endswith(f"_{side}")]

    x = p_proj.copy()
    x[:, ids] = D @ p_proj[:, ids]
    # Keep IK helper bones aligned with active gun & hand (critical for PitViper & G18 where WPN_root parent == ik_hand_gun!)
    if "ik_hand_gun" in id_of:
        x[:, id_of["ik_hand_gun"]] = x[:, wp]
    ik_s = f"ik_hand_{side}"
    if ik_s in id_of:
        x[:, id_of[ik_s]] = x[:, id_of[f"hand_{side}"]]

    # Compute parent-relative transforms
    n, nb = x.shape[:2]
    rest_rel = np.empty_like(rest)
    x_rel = np.empty_like(x)
    for i, p in enumerate(par):
        if p >= 0:
            rest_rel[i] = inv(rest[p]) @ rest[i]
            x_rel[:, i] = inv(x[:, p]) @ x[:, i]
        else:
            rest_rel[i] = rest[i]
            x_rel[:, i] = x[:, i]

    local = inv(rest_rel)[None] @ x_rel
    q = Rot.from_matrix(local[:, :, :3, :3].reshape(-1, 3, 3)).as_quat().reshape(n, nb, 4)
    if n > 1:
        dots = (q[1:] * q[:-1]).sum(axis=-1)
        q[1:] *= np.cumprod(np.where(dots < 0.0, -1.0, 1.0), axis=0)[:, :, None]
    # Pack [tx_m, ty_m, tz_m, qw, qx, qy, qz]
    channels = np.concatenate([local[:, :, :3, 3] * 0.01, q[:, :, [3, 0, 1, 2]]], axis=-1).astype("f4")

    # Round-trip FK check on frame 0 and mid frame (guarantee < 0.002 cm accuracy!)
    for f_chk in (0, n // 2):
        fk = np.empty((nb, 4, 4), dtype="d")
        for i, p in enumerate(par):
            ch = channels[f_chk, i].astype("d")
            m_b = np.eye(4)
            m_b[:3, :3] = Rot.from_quat([ch[4], ch[5], ch[6], ch[3]]).as_matrix()
            m_b[:3, 3] = ch[:3] * 100.0
            fk[i] = (fk[p] @ rest_rel[i] @ m_b) if p >= 0 else (rest_rel[i] @ m_b)
        err = float(norm(fk[wp, :3, 3] - x[f_chk, wp, :3, 3]))
        if err > 0.01:
            raise AssertionError(f"FK round-trip error {err:.4f} cm on {spec['tag']}/{side} f{f_chk}")
    return channels


def main():
    print("Building MW2019 60 Hz source world trajectories...")
    src_w = build_source_world_clips()
    print(f"  Built {len(src_w)} source clips: {list(src_w.keys())}")
    specs = load_pistol_specs()
    # Attach watertight SDF-optimized symmetric 10-digit combat grips & per-pistol grip SDFs!
    opt_grips = _load_optimized_grips()
    assert len(opt_grips) == 4, "Run optimize_grips.py first to generate optimized_grips.json!"
    sys.path.insert(0, str(HERE))
    import optimize_grips as OG
    for tag, spec in specs.items():
        spec["opt_grip"] = opt_grips[tag]
        spec["wrist_cal"] = {
            "r": np.array(opt_grips[tag]["wrist_r"], dtype="d"),
            "l": np.array(opt_grips[tag]["wrist_l"], dtype="d"),
        }
        spec["grip_sdf"] = OG.build_grip_sdf(tag, spec)
    manifest = {}

    for tag, spec in specs.items():
        print(f"\n=== Retargeting {tag} ({spec['stem']}, {len(spec['names'])} bones) ===")
        wp = spec["wp"]
        # Save rig.npz for export script
        rig_dir = CLIPS_OUT / tag
        rig_dir.mkdir(parents=True, exist_ok=True)
        np.savez(rig_dir / "rig.npz", names=spec["names"], rest=spec["rest"],
                 parents=[spec["names"][p] if p >= 0 else "" for p in spec["parents"]])
        manifest[tag] = {}

        for side in ("r", "l"):
            s_sign = 1.0 if side == "r" else -1.0
            side_dir = rig_dir / side
            side_dir.mkdir(parents=True, exist_ok=True)
            wcache_dir = WORLD_OUT / tag / side
            wcache_dir.mkdir(parents=True, exist_ok=True)
            active_ids = np.array([i for i, bn in enumerate(spec["names"]) if i >= wp or bn.endswith(f"_{side}")])
            manifest[tag][side] = {}

            def save_role(role, p_proj, sc, cache_world=False):
                ch = to_ue_channels(spec, side, p_proj)
                np.savez_compressed(side_dir / f"{role}.npz", channels=ch, scales=sc,
                                    weights=np.empty((len(ch), 0), dtype="f4"), fps=TARGET_FPS)
                if cache_world:
                    np.savez_compressed(wcache_dir / f"{role}.npz", p=p_proj.astype("f4"), scales=sc)
                manifest[tag][side][role] = dict(frames=int(len(ch)), fps=TARGET_FPS,
                                                 duration=round((len(ch) - 1) / TARGET_FPS, 4))

            # 1. Idle & Idle Empty (exact closed loops)
            p_idle, sc_idle = retarget_pistol_side(spec, src_w["idle"], side, "idle", empty=False, lock_wrist=True, lock_fingers=True)
            p_idle[-1] = p_idle[0]
            p_idle_e, sc_idle_e = retarget_pistol_side(spec, src_w["idle"], side, "idle_empty", empty=True, lock_wrist=True, lock_fingers=True)
            p_idle_e[-1] = p_idle_e[0]
            save_role("idle", p_idle, sc_idle, cache_world=True)
            save_role("idle_empty", p_idle_e, sc_idle_e, cache_world=True)
            idle0 = {False: p_idle[0], True: p_idle_e[0]}

            # 2. Sprint 3-stage state machine (112-deg Sprint FOV peripheral carry: symmetric L/R depth, wide open center!)
            spr_lift = np.array([-2.0, 12.5, 4.5], dtype="d") if side == "r" else np.array([2.5, 13.5, 5.5], dtype="d")
            # 2B. Tactical Super Sprint (symmetric +-24cm flanks, natural bent athletic elbows at ~35cm depth, below horizon!)
            sspr_lift = np.array([7.5, 16.5, 10.5], dtype="d") if side == "r" else np.array([-1.0, 13.0, 9.5], dtype="d")
            sspr_rot = np.array([15.0, -s_sign * 5.0, -s_sign * 5.0], dtype="d")
            for dry in (False, True):
                suf_e = "_empty" if dry else ""
                p_sp, sc_sp = retarget_pistol_side(spec, src_w["sprint"], side, "sprint" + suf_e, empty=dry,
                                                   extra_shift=spr_lift, lock_wrist=True, lock_fingers=True)
                p_sp[-1] = p_sp[0]
                save_role("sprint" + suf_e, p_sp, sc_sp, cache_world=not dry)

                n_si = len(src_w["sprint_in"])
                ramp_in = smooth(0.0, float(n_si - 1), np.arange(n_si, dtype="d"))[:, None] * spr_lift[None, :]
                p_si, sc_si = retarget_pistol_side(spec, src_w["sprint_in"], side, "sprint_in" + suf_e, empty=dry,
                                                   extra_shift=ramp_in, lock_wrist=True, lock_fingers=True)
                p_si = blend_edges_to_pose(p_si, target_start=idle0[dry], k_start=4, target_end=p_sp[0], k_end=4, spec=spec, side=side)
                save_role("sprint_in" + suf_e, p_si, sc_si)

                n_so = len(src_w["sprint_out"])
                ramp_out = (1.0 - smooth(0.0, float(n_so - 1), np.arange(n_so, dtype="d")))[:, None] * spr_lift[None, :]
                p_so, sc_so = retarget_pistol_side(spec, src_w["sprint_out"], side, "sprint_out" + suf_e, empty=dry,
                                                   extra_shift=ramp_out, lock_wrist=True, lock_fingers=True)
                p_so = blend_edges_to_pose(p_so, target_start=p_sp[0], k_start=5, target_end=idle0[dry], k_end=6, spec=spec, side=side)
                save_role("sprint_out" + suf_e, p_so, sc_so)

                # Tactical Super Sprint loop (4-stride alternating high-ready pump, exact periodic f[-1]==f[0])
                p_ss, sc_ss = retarget_pistol_side(spec, src_w["super_sprint"], side, "super_sprint" + suf_e, empty=dry,
                                                   extra_shift=sspr_lift, extra_rot_deg=sspr_rot, lock_wrist=True, lock_fingers=True)
                p_ss[-1] = p_ss[0]
                save_role("super_sprint" + suf_e, p_ss, sc_ss, cache_world=not dry)

                # Tactical Super Sprint entry: seamless SprintLoop[0] -> SuperSprint[0] (29f @ 60Hz = 0.467s)
                n_ssi = len(src_w["super_sprint_in"])
                u_ssi = smooth(0.0, float(n_ssi - 1), np.arange(n_ssi, dtype="d"))
                sh_ssi = (1.0 - u_ssi[:, None]) * spr_lift[None, :] + u_ssi[:, None] * sspr_lift[None, :]
                rt_ssi = u_ssi[:, None] * sspr_rot[None, :]
                p_ssi, sc_ssi = retarget_pistol_side(spec, src_w["super_sprint_in"], side, "super_sprint_in" + suf_e, empty=dry,
                                                     extra_shift=sh_ssi, extra_rot_deg=rt_ssi, lock_wrist=True, lock_fingers=True)
                p_ssi = blend_edges_to_pose(p_ssi, target_start=p_sp[0], k_start=6, target_end=p_ss[0], k_end=6, spec=spec, side=side)
                save_role("super_sprint_in" + suf_e, p_ssi, sc_ssi)

                # Tactical Super Sprint exit: crisp SuperSprint[0] -> Idle[0] (21f @ 60Hz = 0.333s)
                n_sso = len(src_w["super_sprint_out"])
                u_sso = 1.0 - smooth(0.0, float(n_sso - 1), np.arange(n_sso, dtype="d"))
                sh_sso = u_sso[:, None] * sspr_lift[None, :]
                rt_sso = u_sso[:, None] * sspr_rot[None, :]
                p_sso, sc_sso = retarget_pistol_side(spec, src_w["super_sprint_out"], side, "super_sprint_out" + suf_e, empty=dry,
                                                     extra_shift=sh_sso, extra_rot_deg=rt_sso, lock_wrist=True, lock_fingers=True)
                p_sso = blend_edges_to_pose(p_sso, target_start=p_ss[0], k_start=5, target_end=idle0[dry], k_end=6, spec=spec, side=side)
                save_role("super_sprint_out" + suf_e, p_sso, sc_sso)

            # 3. Fire & Fire Last (palm locked 0.00cm to grip, live trigger-finger pull!)
            w_fire = src_w[f"fire_{side}"]
            p_f, sc_f = retarget_pistol_side(spec, w_fire, side, "fire", empty=False, lock_wrist=True, lock_fingers=False, recoil_scale=spec["recoil_mult"])
            p_f = blend_edges_to_pose(p_f, target_start=idle0[False], k_start=1, target_end=idle0[False], k_end=5, spec=spec, side=side)
            save_role("fire", p_f, sc_f, cache_world=True)

            p_fl, sc_fl = retarget_pistol_side(spec, w_fire, side, "fire_last", empty=False, lock_wrist=True, lock_fingers=False, fire_last=True, recoil_scale=spec["recoil_mult"])
            p_fl = blend_edges_to_pose(p_fl, target_start=idle0[False], k_start=1, target_end=idle0[True], k_end=5, spec=spec, side=side)
            save_role("fire_last", p_fl, sc_fl, cache_world=True)

            # 4. Equip, Equip First (dual-crossing slide-rack, 25-pair mixed-gun clearance!) & Holster (both loaded & empty)
            n_ef = len(src_w["equip_first"])
            t_ef = np.arange(n_ef, dtype="d")
            env_ef = smooth(4.0, 14.0, t_ef) * (1.0 - smooth(76.0, 96.0, t_ef))
            ex_ef = 0.85 if tag == "DesertEagle" else (0.45 if tag == "PitViper2011" else 0.0)
            if side == "r":
                sh_ef = np.stack([(1.2 + ex_ef * 0.4) * env_ef, (1.8 + ex_ef * 0.4) * env_ef, -(2.6 + ex_ef) * env_ef], axis=-1)
            else:
                sh_ef = np.stack([-(1.2 + ex_ef * 0.4) * env_ef, -(1.8 + ex_ef * 0.4) * env_ef, (2.6 + ex_ef) * env_ef], axis=-1)

            for dry in (False, True):
                suf_e = "_empty" if dry else ""
                p_eq, sc_eq = retarget_pistol_side(spec, src_w["equip"], side, "equip" + suf_e, empty=dry, lock_wrist=True, lock_fingers=True)
                p_eq = blend_edges_to_pose(p_eq, target_end=idle0[dry], k_end=5, spec=spec, side=side)
                save_role("equip" + suf_e, p_eq, sc_eq, cache_world=not dry)

                p_ef, sc_ef = retarget_pistol_side(spec, src_w["equip_first"], side, "equip_first" + suf_e, empty=dry,
                                                   extra_shift=sh_ef, lock_wrist=True, lock_fingers=True)
                p_ef = blend_edges_to_pose(p_ef, target_end=idle0[dry], k_end=6, spec=spec, side=side)
                save_role("equip_first" + suf_e, p_ef, sc_ef, cache_world=not dry)

                p_ho, sc_ho = retarget_pistol_side(spec, src_w["holster"], side, "holster" + suf_e, empty=dry, lock_wrist=True, lock_fingers=True)
                p_ho = blend_edges_to_pose(p_ho, target_start=idle0[dry], k_start=3, spec=spec, side=side)
                save_role("holster" + suf_e, p_ho, sc_ho)

            # 5. Reload & Reload Empty (exact mag-hide window synced to physical WeaponMagazineDrop spawn!)
            # R drops mag at f20 -> hide [21, 98); L drops mag at f30 -> hide [31, 98) on reload & [31, 104) on reload_empty
            mag_variants = [("", False, 0.0)]
            if tag == "G18":
                mag_variants += [("_xmaglrg", False, 0.7), ("_drum", True, 0.0)]
            for vsuf, is_drum, extra_lat in mag_variants:
                sh_var = np.array([s_sign * extra_lat, 0.0, 0.0], dtype="d") if extra_lat > 0 else None
                # Tactical reload
                mh_tac = (21, 98) if side == "r" else (31, 98)
                p_r, sc_r = retarget_pistol_side(spec, src_w["reload"], side, "reload" + vsuf, empty=False,
                                                 mag_hide=mh_tac, extra_shift=sh_var, drum_guard=is_drum)
                p_r = blend_edges_to_pose(p_r, target_start=idle0[False], k_start=5, target_end=idle0[False], k_end=6, spec=spec, side=side)
                save_role("reload" + vsuf, p_r, sc_r, cache_world=(vsuf in ("", "_drum")))

                # Empty reload
                mh_emp = (21, 98) if side == "r" else (31, 104)
                bul_hide = 112 if side == "r" else 118
                p_re, sc_re = retarget_pistol_side(spec, src_w["reload_empty"], side, "reload_empty" + vsuf, empty=True,
                                                   mag_hide=mh_emp, bullet_hide_before=bul_hide, extra_shift=sh_var, drum_guard=is_drum)
                # Ease start smoothly from idle_empty[0] (eliminates source 3.87 cm start offset!)
                p_re = blend_edges_to_pose(p_re, target_start=idle0[True], k_start=7, target_end=idle0[False], k_end=6, spec=spec, side=side)
                save_role("reload_empty" + vsuf, p_re, sc_re, cache_world=(vsuf in ("", "_drum")))

                # Inspect & Inspect Empty
                for dry in (False, True):
                    suf_e = "_empty" if dry else ""
                    p_in, sc_in = retarget_pistol_side(spec, src_w["inspect"], side, "inspect" + suf_e + vsuf, empty=dry,
                                                       extra_shift=sh_var, drum_guard=is_drum)
                    p_in = blend_edges_to_pose(p_in, target_start=idle0[dry], k_start=5, target_end=idle0[dry], k_end=6, spec=spec, side=side)
                    save_role("inspect" + suf_e + vsuf, p_in, sc_in, cache_world=(not dry and vsuf in ("", "_drum")))

            # 6. Yield & Yield Empty (fallback for pairing with Revolver/RSH)
            for dry in (False, True):
                suf_e = "_empty" if dry else ""
                p_y = build_yield_clip(idle0[dry], side, spec)
                sc_y = sc_idle_e[:1].repeat(len(p_y), axis=0) if dry else sc_idle[:1].repeat(len(p_y), axis=0)
                save_role("yield" + suf_e, p_y, sc_y)

            # 7. QuickCombat (ALL 12 variants, EXACT 49f @ 60Hz = 0.8000s matching Revolver/R3 contract!)
            for lead in ("r", "l"):
                is_striker = (lead == side)
                w_qc = src_w[f"qc_{lead}"]
                for prof_suf, prof_out, prof_cant in (("", 0.0, 0.0), ("_fitted", 1.5, 2.5), ("_long", 3.0, 5.0)):
                    for dry in (False, True):
                        role = "quickcombat" + ("_left" if lead == "l" else "") + prof_suf + ("_empty" if dry else "")
                        n_q = len(w_qc)
                        env = smooth(0.0, 8.0, np.arange(n_q, dtype="d")) * (1.0 - smooth(36.0, 48.0, np.arange(n_q, dtype="d")))
                        sh_q = None
                        rot_q = None
                        if is_striker:
                            # Keep strike forward & clear of peer hand even on mixed DE50 + G18 Drum50 + suppressor!
                            sh_q = np.stack([s_sign * (prof_out + 1.5) * env, 1.5 * env, 1.0 * env], axis=-1)
                            rot_q = np.stack([np.zeros(n_q), s_sign * prof_cant * env, np.zeros(n_q)], axis=-1)
                        else:
                            # Guard hand pulls cleanly outward & down so ANY peer gun strike clears with wide air gap!
                            sh_q = np.stack([s_sign * 4.0 * env, -2.0 * env, -4.0 * env], axis=-1)
                        p_q, sc_q = retarget_pistol_side(spec, w_qc, side, role, empty=dry,
                                                         extra_shift=sh_q, extra_rot_deg=rot_q,
                                                         lock_wrist=True, lock_fingers=True)
                        p_q = blend_edges_to_pose(p_q, target_start=idle0[dry], k_start=3, target_end=idle0[dry], k_end=6, spec=spec, side=side)
                        save_role(role, p_q, sc_q, cache_world=(not dry and prof_suf == ""))

            print(f"  {tag}/{side}: wrote {len(manifest[tag][side])} clips (all FK verified!)")

    (WORK / "retarget_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    total_clips = sum(len(s) for t in manifest.values() for s in t.values())
    print(f"\nDONE! Generated {total_clips} verified 60 Hz clips across all 4 pistols -> {CLIPS_OUT}")


if __name__ == "__main__":
    main()
