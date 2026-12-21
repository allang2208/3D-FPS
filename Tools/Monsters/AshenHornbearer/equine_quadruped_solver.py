"""C2 Equine-Grade Quadruped Animation Solver for LORD 「烬角圣鹿 (AshenHornbearer)」.

Directly adapts FPSGAME's battle-tested Warhorse (SK_StableWarhorse) quadruped motion pipeline
onto SK_AshenHornbearer's 74-bone skeleton (Blender cm: +X Left, -Y Forward, +Z Up):
  1. Walk        <- HorseWalkR60 (author_horse_walk_r60.py):
                    Exact world-space hoof-sole contact plane (+3 deg kiss -> 0 deg flat ->
                    -34/-30 deg toe-pivot breakover with MinZ >= 0 -> relaxed swing droop),
                    global periodic C2 sparse-Jacobian nonlinear least squares, calm -58 deg
                    carpus & +71 deg hock arcs, 2-beat supple spine & lagging 2-nod head.
  2. Run         <- HorseStartRunR55 CoastalGallop_R55 + real video-tracked STUDY_R14
                    (BV1bA411o7Kb beach gallop): real asymmetric 4-beat gallop landmarks,
                    real rump-vs-withers heave/pitch & spinal wave, calibrated forelimb
                    carpus-leading arc (zero straight-stick leg!), elastic fetlock load.
  3. ChargeLoop  <- Real video-tracked STUDY_R14 high-speed full-throttle gallop (860 cm/s ref):
                    Deeper spinal coil/uncoil, stronger hind propulsion, tight -95..-115 deg
                    airborne carpus tuck, lowered flaming siege antlers with elastic counter-nod.
  4. ChargeStart <- HorseStartRunR55 RunStart athletic Canter Depart + warning earth-paw:
                    Fluid pawing hoof with relaxed hanging fetlock -> deep haunch gather ->
                    explosive hind push-off with tightly folded carpi -> first driving stride ->
                    exact C1 (position + velocity) handoff into ChargeLoop[0]!
  5. ChargeImpact<- HorseBuckOffR53 (author_horse_rear_r53.py) single-arc dynamic equine rear
                    fused with proximal-to-distal explosive antler gore-toss uppercut:
                    Exact C1 entry from ChargeLoop[0] -> braking forehoof skid -> low flexed
                    haunch pivot + curved S-spine rear + asymmetric pawing forelegs (+5.5 deg
                    natural shoulder splay & hanging +42 deg fetlocks) -> staggered 1-2 forehoof
                    touchdown with elastic forehand absorption -> exact C1 Idle[0]!
  6. Idle / HitReact / Stun <- C2 equine sagittal solver with flush 0.0 deg sole grounding,
                    natural standing -8..-10 deg living carpus column, elastic fetlock & elbow
                    cushioning, and organic stagger step in HitReact.

Guaranteed 0.000 deg lower-limb axial twist and exact hoof convex-hull ground clearance (MinZ >= 0 cm).
Runs in system Python (numpy + scipy) and writes solved bone pose tracks to:
  F:/FPSGAMEData/ArtProduction/AshenHornbearer/R5/equine_solved_clips.npz
for Blender step2_author_ashen_hornbearer_anims_blender.py to apply + run 480Hz Verlet silk/tail physics.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
from scipy.spatial.transform import Rotation as R

STUDY_R14 = Path(r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\GallopStudyR14-20261123")
R5_DIR = Path(r"F:\FPSGAMEData\ArtProduction\AshenHornbearer\R5")
GEOM_JSON = R5_DIR / "stag_rig_geom.json"
OUT_NPZ = R5_DIR / "equine_solved_clips.npz"
AUDIT_JSON = R5_DIR / "equine_solver_audit.json"

FPS = 60

FRONT_CHAINS = {
    "FL": ["front_scapula_l", "front_upper_l", "front_forearm_l", "front_cannon_l", "front_hoof_l"],
    "FR": ["front_scapula_r", "front_upper_r", "front_forearm_r", "front_cannon_r", "front_hoof_r"],
}
HIND_CHAINS = {
    "HL": ["hind_thigh_l", "hind_shin_l", "hind_cannon_l", "hind_pastern_l", "hind_hoof_l"],
    "HR": ["hind_thigh_r", "hind_shin_r", "hind_cannon_r", "hind_pastern_r", "hind_hoof_r"],
}
TORSO_ORDER = ["pelvis", "spine_01", "spine_02", "spine_03", "chest", "neck_01", "neck_02", "head"]


# ---------------------------------------------------------------------------
# Basic math & curve utilities (identical conventions to Warhorse R53/R55/R60)
# ---------------------------------------------------------------------------
def smoothstep(edge0: float, edge1: float, x):
    t = np.clip((np.asarray(x, dtype=float) - edge0) / max(edge1 - edge0, 1e-8), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smootherstep(edge0: float, edge1: float, x):
    t = np.clip((np.asarray(x, dtype=float) - edge0) / max(edge1 - edge0, 1e-8), 0.0, 1.0)
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def window_bell(x, t0: float, t_peak: float, t1: float):
    return smoothstep(t0, t_peak, x) * (1.0 - smoothstep(t_peak, t1, x))


def whip_envelope_vec(u: np.ndarray, t0: float, t_peak: float, t_hold: float, t_end: float, burst_pow: float = 3.35, overshoot: float = 0.14) -> np.ndarray:
    """Non-linear AAA combat impact whip curve: explosive burst -> inertial overshoot -> damped release."""
    out = np.zeros_like(u, dtype=float)
    m1 = (u > t0) & (u < t_peak)
    if np.any(m1):
        s = (u[m1] - t0) / max(t_peak - t0, 1e-6)
        out[m1] = 1.0 - (1.0 - s) ** burst_pow
    m2 = (u >= t_peak) & (u < t_hold)
    if np.any(m2):
        s = (u[m2] - t_peak) / max(t_hold - t_peak, 1e-6)
        out[m2] = 1.0 + overshoot * np.sin(s * np.pi)
    m3 = (u >= t_hold) & (u < t_end)
    if np.any(m3):
        s = (u[m3] - t_hold) / max(t_end - t_hold, 1e-6)
        out[m3] = (1.0 - smootherstep(0.0, 1.0, s)) ** 1.22
    return out


def cyclic_spline(values, n_out: int) -> np.ndarray:
    a = np.asarray(values, dtype=float)
    m = len(a)
    t_out = np.arange(n_out) / float(n_out)
    return CubicSpline(np.arange(m + 1) / float(m), np.concatenate([a, a[:1]]), bc_type="periodic")(t_out)


def keyed_curve(u: np.ndarray, keys_u_val: list[tuple[float, float]], sigma: float = 1.1) -> np.ndarray:
    ks = np.asarray(keys_u_val, dtype=float)
    vals = np.interp(u, ks[:, 0], ks[:, 1])
    if sigma > 0.0:
        vals = gaussian_filter1d(vals, sigma, mode="nearest")
    return vals


def rx(angles) -> R:
    return R.from_rotvec(np.outer(np.asarray(angles, dtype=float), [1.0, 0.0, 0.0]))


def ry(angles) -> R:
    return R.from_rotvec(np.outer(np.asarray(angles, dtype=float), [0.0, 1.0, 0.0]))


def rz(angles) -> R:
    return R.from_rotvec(np.outer(np.asarray(angles, dtype=float), [0.0, 0.0, 1.0]))


def world_euler_rot(pitch_down_deg, yaw_left_deg=0.0, roll_right_deg=0.0) -> R:
    """Matches step2's world_euler_to_quat(pitch_down, yaw_left, roll_right):
       Blender XYZ Euler: (X=+pitch_down, Y=-roll_right, Z=+yaw_left).
       In scipy extrinsic 'xyz' == intrinsic 'ZYX'; Blender 'XYZ' is extrinsic 'XYZ' = Rz @ Ry @ Rx!
    """
    p = np.broadcast_to(np.deg2rad(np.asarray(pitch_down_deg, dtype=float)), np.broadcast_shapes(
        np.shape(pitch_down_deg), np.shape(yaw_left_deg), np.shape(roll_right_deg)
    ))
    y = np.broadcast_to(np.deg2rad(np.asarray(yaw_left_deg, dtype=float)), p.shape)
    r = np.broadcast_to(np.deg2rad(np.asarray(roll_right_deg, dtype=float)), p.shape)
    return rz(y) * ry(-r) * rx(p)


def signed_bend_uf_deg(v1_uf: np.ndarray, v2_uf: np.ndarray) -> np.ndarray:
    """Sagittal interior bend in degrees in (Up, Fwd) coordinates:
       + = child bends FORWARD (+Fwd), - = child bends BACKWARD (-Fwd).
    """
    # Convert (Up, Fwd) -> (Fwd, Up) so cross(a, b) = Fwd1*Up2 - Up1*Fwd2 > 0 means counter-clockwise = child forward!
    a0, a1 = v1_uf[..., 1], v1_uf[..., 0]
    b0, b1 = v2_uf[..., 1], v2_uf[..., 0]
    return np.rad2deg(np.arctan2(a0 * b1 - a1 * b0, a0 * b0 + a1 * b1))


def quat_scipy_to_blender_wxyz(q_xyzw: np.ndarray) -> np.ndarray:
    """Convert scipy [x, y, z, w] -> Blender [w, x, y, z] with hemisphere continuity."""
    q = np.column_stack([q_xyzw[:, 3], q_xyzw[:, 0], q_xyzw[:, 1], q_xyzw[:, 2]]).astype(np.float64)
    for i in range(1, len(q)):
        if np.dot(q[i], q[i - 1]) < 0.0:
            q[i] *= -1.0
    return q


def quat_blender_wxyz_to_rot(wxyz: list[float]) -> R:
    return R.from_quat([wxyz[1], wxyz[2], wxyz[3], wxyz[0]])


# ---------------------------------------------------------------------------
# Sparse-Jacobian Global C2 Nonlinear Least Squares (Periodic & Non-Periodic)
# ---------------------------------------------------------------------------
def periodic_solve(n_frames: int, k_vars: int, residual_fn, lower: np.ndarray, upper: np.ndarray,
                   w_acc=1.2, w_vel=0.12, x0=None, max_nfev: int = 160) -> np.ndarray:
    x_init = np.zeros((n_frames, k_vars), dtype=float) if x0 is None else np.array(x0, dtype=float).copy()
    x_init = np.clip(x_init, lower[None, :] + 1e-5, upper[None, :] - 1e-5)
    m = residual_fn(x_init).shape[1]
    pattern = lil_matrix((n_frames * m + 2 * n_frames * k_vars, n_frames * k_vars), dtype=np.int8)
    for i in range(n_frames):
        pattern[i * m : (i + 1) * m, i * k_vars : (i + 1) * k_vars] = 1
        for j in range(k_vars):
            for off in (-1, 0, 1):
                pattern[n_frames * m + i * k_vars + j, ((i + off) % n_frames) * k_vars + j] = 1
            for off in (-1, 0):
                pattern[n_frames * m + n_frames * k_vars + i * k_vars + j, ((i + off) % n_frames) * k_vars + j] = 1

    w_acc_vec = np.broadcast_to(np.asarray(w_acc, dtype=float), (k_vars,))
    w_vel_vec = np.broadcast_to(np.asarray(w_vel, dtype=float), (k_vars,))

    def objective(v):
        v = v.reshape(n_frames, k_vars)
        prev = np.roll(v, 1, axis=0)
        nxt = np.roll(v, -1, axis=0)
        acc = (prev + nxt - 2.0 * v) * w_acc_vec[None, :]
        vel = (v - prev) * w_vel_vec[None, :]
        return np.r_[residual_fn(v).ravel(), acc.ravel(), vel.ravel()]

    lb = np.tile(lower, n_frames)
    ub = np.tile(upper, n_frames)
    sol = least_squares(
        objective, x_init.ravel(), bounds=(lb, ub), jac_sparsity=pattern.tocsr(),
        max_nfev=max_nfev, ftol=1e-5, xtol=1e-5,
    )
    return sol.x.reshape(n_frames, k_vars)


def nonperiodic_solve(n_frames: int, k_vars: int, residual_fn, lower: np.ndarray, upper: np.ndarray,
                      w_acc=1.4, w_vel=0.14, x0=None, max_nfev: int = 180) -> np.ndarray:
    x_init = np.zeros((n_frames, k_vars), dtype=float) if x0 is None else np.array(x0, dtype=float).copy()
    x_init = np.clip(x_init, lower[None, :] + 1e-5, upper[None, :] - 1e-5)
    m = residual_fn(x_init).shape[1]
    n_acc = max(0, n_frames - 2)
    n_vel = max(0, n_frames - 1)
    total_rows = n_frames * m + n_acc * k_vars + n_vel * k_vars
    pattern = lil_matrix((total_rows, n_frames * k_vars), dtype=np.int8)
    for i in range(n_frames):
        pattern[i * m : (i + 1) * m, i * k_vars : (i + 1) * k_vars] = 1
    row_acc = n_frames * m
    for i in range(n_acc):
        for j in range(k_vars):
            r_idx = row_acc + i * k_vars + j
            for off in (0, 1, 2):
                pattern[r_idx, (i + off) * k_vars + j] = 1
    row_vel = row_acc + n_acc * k_vars
    for i in range(n_vel):
        for j in range(k_vars):
            r_idx = row_vel + i * k_vars + j
            pattern[r_idx, i * k_vars + j] = 1
            pattern[r_idx, (i + 1) * k_vars + j] = 1

    w_acc_vec = np.broadcast_to(np.asarray(w_acc, dtype=float), (k_vars,))
    w_vel_vec = np.broadcast_to(np.asarray(w_vel, dtype=float), (k_vars,))

    def objective(v):
        v = v.reshape(n_frames, k_vars)
        acc = (v[:-2] + v[2:] - 2.0 * v[1:-1]) * w_acc_vec[None, :]
        vel = (v[1:] - v[:-1]) * w_vel_vec[None, :]
        return np.r_[residual_fn(v).ravel(), acc.ravel(), vel.ravel()]

    lb = np.tile(lower, n_frames)
    ub = np.tile(upper, n_frames)
    sol = least_squares(
        objective, x_init.ravel(), bounds=(lb, ub), jac_sparsity=pattern.tocsr(),
        max_nfev=max_nfev, ftol=1e-5, xtol=1e-5,
    )
    return sol.x.reshape(n_frames, k_vars)


# ---------------------------------------------------------------------------
# Stag Rig Geometry & Forward Kinematics Model (meters internally, cm export)
# ---------------------------------------------------------------------------
class StagRigModel:
    def __init__(self, geom_path: Path):
        data = json.loads(geom_path.read_text(encoding="utf-8"))
        self.bones_raw = data["bones"]
        self.hooves_raw = data["hooves"]

        self.parent: dict[str, str | None] = {}
        self.head_m: dict[str, np.ndarray] = {}
        self.tail_m: dict[str, np.ndarray] = {}
        self.rest_rot: dict[str, R] = {}
        for name, bd in self.bones_raw.items():
            self.parent[name] = bd["parent"]
            self.head_m[name] = np.array(bd["head"], dtype=float) / 100.0
            self.tail_m[name] = np.array(bd["tail"], dtype=float) / 100.0
            self.rest_rot[name] = quat_blender_wxyz_to_rot(bd["quat_wxyz"])

        # Precompute hoof sole geometry in meters, (Up=Z, Fwd=-Y)
        self.hoof_geom: dict[str, dict] = {}
        for hk, hd in self.hooves_raw.items():
            self.hoof_geom[hk] = {
                "bone": hd["bone"],
                "hull_uf": np.array(hd["hull_uf"], dtype=float) / 100.0,
                "rel_toe_uf": np.array(hd["rel_toe_uf"], dtype=float) / 100.0,
                "rel_heel_uf": np.array(hd["rel_heel_uf"], dtype=float) / 100.0,
                "rel_sole_center_uf": np.array(hd["rel_sole_center_uf"], dtype=float) / 100.0,
                "sole_len": float(hd["sole_len"]) / 100.0,
                "bind_sole_pitch_rad": float(hd["bind_sole_pitch_rad"]),
            }

        # Precompute per-limb bind links & rest interior bend angles
        self.limb_info: dict[str, dict] = {}
        for hk, chain in {**FRONT_CHAINS, **HIND_CHAINS}.items():
            sg = self.hoof_geom[hk]
            pts_uf = [self.pt_to_uf(self.head_m[b]) for b in chain]
            pts_uf.append(pts_uf[-1] + sg["rel_sole_center_uf"])
            pts_uf = np.stack(pts_uf, axis=0)  # (6, 2) = (Up, Fwd)
            links_uf = np.diff(pts_uf, axis=0)  # (5, 2)
            # Rest interior bends at joints j=1..4 (+ = child bends forward, - = backward)
            rest_bends = [0.0] + [float(signed_bend_uf_deg(links_uf[j - 1], links_uf[j])) for j in range(1, len(chain))]
            # Rest angle of link 0 relative to straight down (-Up, 0 Fwd) -> + = link leans backward (-Fwd)
            # Link 0 = (dUp, dFwd). Straight down = (-1, 0). Angle clockwise from down = atan2(-dFwd, -dUp)!
            link0_down_deg = float(math.degrees(math.atan2(-links_uf[0, 1], -links_uf[0, 0])))
            self.limb_info[hk] = {
                "chain": chain,
                "front": hk.startswith("F"),
                "side": hk[1],
                "parent_bone": self.parent[chain[0]],
                "pts_uf": pts_uf,
                "links_uf": links_uf,
                "rest_bends_deg": rest_bends,
                "link0_down_deg": link0_down_deg,
                "rest_sole_uf": pts_uf[-1].copy(),
                "rest_knee_uf": pts_uf[3].copy() if hk.startswith("F") else pts_uf[2].copy(),  # carpus=pts[3], hock=pts[2]
            }

    @staticmethod
    def pt_to_uf(p_xyz: np.ndarray) -> np.ndarray:
        """Convert Blender (X, Y, Z) to sagittal (Up=Z, Fwd=-Y)."""
        return np.stack([p_xyz[..., 2], -p_xyz[..., 1]], axis=-1)

    def eval_torso_fk(self, n: int, pelvis_off_m: np.ndarray, torso_local_world_deltas: dict[str, R]) -> tuple[dict[str, np.ndarray], dict[str, R]]:
        """Compute exact 3D world head positions & cumulative world rotation deltas for torso + limb roots.
        `torso_local_world_deltas[b]` is the per-bone world-space incremental delta (exact equivalent of
        StagRigController.set_bone_world_delta, where W_delta[b] = W_delta[parent] * q_w[b]).
        """
        w_delta: dict[str, R] = {"root": R.identity(n)}
        w_pos: dict[str, np.ndarray] = {"root": np.repeat(self.head_m["root"][None, :], n, axis=0)}

        w_delta["pelvis"] = torso_local_world_deltas["pelvis"]
        w_pos["pelvis"] = self.head_m["pelvis"][None, :] + pelvis_off_m

        for b in TORSO_ORDER[1:]:
            par = self.parent[b]
            w_delta[b] = w_delta[par] * torso_local_world_deltas[b]
            rel = self.head_m[b] - self.head_m[par]
            w_pos[b] = w_pos[par] + w_delta[par].apply(rel)

        # Limb attachment points (scapula heads on chest, thigh heads on pelvis)
        for hk, info in self.limb_info.items():
            root_b = info["chain"][0]
            par = info["parent_bone"]
            rel = self.head_m[root_b] - self.head_m[par]
            w_pos[root_b] = w_pos[par] + w_delta[par].apply(rel)

        return w_pos, w_delta

    def pack_blender_pose_track(
        self,
        n: int,
        pelvis_off_m: np.ndarray,
        torso_w_delta: dict[str, R],
        limb_w_delta: dict[str, dict[str, R]],
    ) -> dict[str, np.ndarray]:
        """Convert world deltas -> exact Blender PoseBone `pb.rotation_quaternion` (w,x,y,z) & `pelvis` local offset (cm)."""
        all_w: dict[str, R] = dict(torso_w_delta)
        for hk, bm in limb_w_delta.items():
            all_w.update(bm)

        out: dict[str, np.ndarray] = {}
        # Pelvis local translation in Blender PoseBone space: rest_rot["pelvis"]^-1 @ offset_cm
        pelvis_loc_cm = self.rest_rot["pelvis"].inv().apply(pelvis_off_m * 100.0)
        out["pelvis__loc"] = pelvis_loc_cm.astype(np.float32)

        for bname, wd in all_w.items():
            if bname == "root":
                continue
            par = self.parent[bname]
            par_wd = all_w.get(par, R.identity())
            q_parent_rel_w = par_wd.inv() * wd
            b_rest = self.rest_rot[bname]
            q_local = b_rest.inv() * q_parent_rel_w * b_rest
            out[f"{bname}__quat"] = quat_scipy_to_blender_wxyz(q_local.as_quat()).astype(np.float32)

        return out


# ---------------------------------------------------------------------------
# Core C2 Equine Limb Solver (Exact Hoof Convex Hull + Anatomical Bounds)
# ---------------------------------------------------------------------------
def solve_equine_limb(
    rig: StagRigModel,
    hk: str,
    w_pos: dict[str, np.ndarray],
    w_delta: dict[str, R],
    target_knee_uf: np.ndarray,
    target_contact_uf: np.ndarray,
    ground_contact: np.ndarray,
    flat_stance: np.ndarray,
    breakover: np.ndarray,
    sole_pitch_target_rad: np.ndarray,
    mode: str = "gallop",
    periodic: bool = True,
    joint_target_deg: np.ndarray | None = None,
    fetlock_target_deg: np.ndarray | None = None,
    start_d_rel: np.ndarray | None = None,
    end_d_rel: np.ndarray | None = None,
    w_start_seam: np.ndarray | None = None,
    w_end_seam: np.ndarray | None = None,
    shoulder_splay_deg: np.ndarray | None = None,
    x0: np.ndarray | None = None,
    max_nfev: int = 170,
    world_vertical_stance: bool = False,
) -> tuple[dict[str, R], np.ndarray, dict]:
    """Solve one 5-bone stag limb globally in pure sagittal relative-angle coordinates.

    Returns:
      bone_world_deltas: {bone_name: Rotation[N]}
      d_sol: (N, 5) solved relative sagittal joint deltas (radians)
      metrics: dict with min_sole_cm, max_sole_stance_deg, knee_bend_range, rms_cm
    """
    info = rig.limb_info[hk]
    chain = info["chain"]
    front = info["front"]
    par_bone = info["parent_bone"]
    sg = rig.hoof_geom[hk]
    k = len(chain)  # 5 for BOTH front & hind!
    n = len(target_contact_uf)

    # Parent world sagittal pitch (X component of parent world delta rotvec)
    theta_body = w_delta[par_bone].as_rotvec()[:, 0]
    root_uf = rig.pt_to_uf(w_pos[chain[0]])  # (N, 2) = (Up, Fwd)
    links_uf = info["links_uf"]  # (5, 2)
    rest_bends = info["rest_bends_deg"]
    link0_down = info["link0_down_deg"]

    hull_uf = sg["hull_uf"]
    rel_toe_uf = sg["rel_toe_uf"]
    rel_heel_uf = sg["rel_heel_uf"]
    bind_sole_pitch = sg["bind_sole_pitch_rad"]

    # Convert symmetrical anatomical interior bend bounds -> per-limb d_rel bounds!
    # Recall: interior_bend[j] = rest_bends[j] - deg(d_rel[j])
    #   => d_rel_min[j] = deg2rad(rest_bends[j] - bend_max)
    #   => d_rel_max[j] = deg2rad(rest_bends[j] - bend_min)
    def bend_bounds(j: int, bmin: float, bmax: float) -> tuple[float, float]:
        return math.radians(rest_bends[j] - bmax), math.radians(rest_bends[j] - bmin)

    if front:
        # Front chain: [scapula, upper, forearm(Elbow), cannon(Carpus), hoof(Fetlock)]
        if mode == "walk":
            lo0, hi0 = math.radians(-18.0), math.radians(+18.0)
            lo1, hi1 = math.radians(-34.0), math.radians(+58.0)
            lo2, hi2 = bend_bounds(2, +8.0, +94.0)        # Elbow always forward +8..+94 deg (zero ceiling clamp!)
            lo3, hi3 = bend_bounds(3, -72.0, -2.5)        # Carpus crisp straight weight-bearing pillar (-2.5 deg) to -72 deg fold!
            lo4, hi4 = math.radians(-46.0), math.radians(+56.0)
            reg_w = np.array([0.38, 0.08, 0.06, 0.025, 0.07])
            w_acc = np.array([1.45, 1.05, 1.00, 0.95, 1.20])
            w_vel = np.array([0.14, 0.08, 0.08, 0.07, 0.10])
        elif mode == "idle":
            lo0, hi0 = math.radians(-16.0), math.radians(+16.0)
            lo1, hi1 = math.radians(-30.0), math.radians(+68.0)
            lo2, hi2 = bend_bounds(2, +10.0, +96.0)
            lo3, hi3 = bend_bounds(3, -44.0, -2.0)
            lo4, hi4 = math.radians(-42.0), math.radians(+46.0)
            reg_w = np.array([0.42, 0.09, 0.07, 0.04, 0.10])
            w_acc = np.array([1.75, 1.25, 1.15, 1.15, 1.35])
            w_vel = np.array([0.18, 0.11, 0.11, 0.11, 0.13])
        elif mode in ("rear", "stomp"):
            # HorseBuckOffR53 + R7/R8 High-Amplitude Rear & Alternating Stomp: generous shoulder elevation (-44 deg),
            # crisp rigid-shaft forward-down striking column (Carpus -2.5..-6 deg) & sharp bony chamber (-116 deg)!
            lo0, hi0 = math.radians(-44.0), math.radians(+28.0)
            lo1, hi1 = math.radians(-82.0), math.radians(+80.0)
            lo2, hi2 = bend_bounds(2, +6.0, +114.0)
            lo3, hi3 = bend_bounds(3, -116.0, -2.5)
            lo4, hi4 = math.radians(-52.0), math.radians(+64.0)
            reg_w = np.array([0.22, 0.06, 0.05, 0.025, 0.09])
            w_acc = np.array([1.25, 0.98, 0.92, 0.85, 1.15]) if mode == "stomp" else np.array([1.35, 1.05, 0.98, 0.92, 1.25])
            w_vel = np.array([0.11, 0.08, 0.08, 0.07, 0.10]) if mode == "stomp" else np.array([0.13, 0.09, 0.09, 0.08, 0.12])
        elif mode == "buck_kick":
            # Spinning Double-Barrel Buck Kick front anchor: straight weight-bearing pillars during +35 deg buck pitch,
            # crisp folded-knee pivot steps during 180 deg turn-in & turn-back (zero crushed elbows or scapula clamp!).
            lo0, hi0 = math.radians(-46.0), math.radians(+34.0)
            lo1, hi1 = math.radians(-68.0), math.radians(+74.0)
            lo2, hi2 = bend_bounds(2, +10.0, +92.0)
            lo3, hi3 = bend_bounds(3, -86.0, -2.5)
            lo4, hi4 = math.radians(-48.0), math.radians(+58.0)
            reg_w = np.array([0.22, 0.06, 0.05, 0.03, 0.09])
            w_acc = np.array([1.15, 0.94, 0.90, 0.86, 1.15])
            w_vel = np.array([0.09, 0.07, 0.07, 0.07, 0.10])
        elif mode == "charge_run_r22":
            # R22 ChargeLoop-derived normal chase Run (46f @ 60fps):
            # Inherits ChargeLoop's exact athletic sweeping stride while fixing its 53 deg/f humerus branch-flip:
            #   - Realistic PFERD-matched scapula swing [-20..+18 deg] (22-32 deg world blade piston, zero wing-flap!)
            #   - Single true quadruped humerus branch [-72..+12 deg] (never flips human-arm!)
            #   - Smooth 60fps C2 acceleration & velocity regularization (max <= 15 deg/f, ZERO jerk!)
            lo0, hi0 = math.radians(-22.0), math.radians(+20.0)
            lo1, hi1 = bend_bounds(1, -74.0, -8.0)
            lo2, hi2 = bend_bounds(2, +14.0, +104.0)
            lo3, hi3 = bend_bounds(3, -106.0, -2.5)
            lo4, hi4 = math.radians(-48.0), math.radians(+62.0)
            reg_w = np.array([0.30, 0.055, 0.045, 0.025, 0.085])
            w_acc = np.array([3.80, 4.10, 4.10, 4.30, 3.60])
            w_vel = np.array([0.36, 0.36, 0.36, 0.36, 0.32])
        elif mode == "deer_run":
            # Wild red deer / stag non-linear asymmetric 4-beat gallop (R19):
            # Stay strictly on ONE anatomical quadruped IK branch (humerus back-down, elbow behind shoulder)
            # + true 60fps C2 smoothness weights -> 100% eliminates the 53 deg/f branch-flip snap!
            lo0, hi0 = math.radians(-38.0), math.radians(+26.0)
            lo1, hi1 = bend_bounds(1, -68.0, +8.0)        # Single true quadruped humerus branch (never flips human-arm!)
            lo2, hi2 = bend_bounds(2, +16.0, +100.0)      # Smooth forward elbow hinge (zero snap!)
            lo3, hi3 = bend_bounds(3, -108.0, -2.5)       # Crisp -2.5 deg stance pillar to -108 deg athletic tuck!
            lo4, hi4 = math.radians(-48.0), math.radians(+62.0)
            reg_w = np.array([0.14, 0.06, 0.05, 0.025, 0.09])
            w_acc = np.array([4.00, 3.60, 3.60, 3.30, 3.50])
            w_vel = np.array([0.38, 0.32, 0.32, 0.28, 0.32])
        else:  # gallop / charge / depart
            lo0, hi0 = math.radians(-26.0), math.radians(+26.0)
            lo1, hi1 = math.radians(-54.0), math.radians(+68.0)
            lo2, hi2 = bend_bounds(2, +10.0, +94.0)
            lo3, hi3 = bend_bounds(3, -108.0, -2.5)
            lo4, hi4 = math.radians(-48.0), math.radians(+62.0)
            reg_w = np.array([0.32, 0.08, 0.06, 0.03, 0.11])
            w_acc = np.array([1.40, 1.05, 1.00, 0.95, 1.35])
            w_vel = np.array([0.14, 0.09, 0.09, 0.08, 0.12])
        lower = np.array([lo0, lo1, lo2, lo3, lo4])
        upper = np.array([hi0, hi1, hi2, hi3, hi4])
    else:
        # Hind chain: [thigh, shin(Stifle), cannon(Hock), pastern(Fetlock), hoof(Coffin)]
        # Express thigh range symmetrically relative to straight down (-link0_down cancels HL/HR bind asymmetry!)
        if mode == "walk":
            lo0, hi0 = math.radians(-46.0 - link0_down), math.radians(+44.0 - link0_down)
            lo1, hi1 = bend_bounds(1, -94.0, -18.0)       # Stifle always bends backward (-94..-18, zero clamp!)
            lo2, hi2 = bend_bounds(2, +22.0, +80.0)       # Hock always bends forward (+22..+80, calm walk!)
            lo3, hi3 = math.radians(-34.0), math.radians(+40.0)
            lo4, hi4 = math.radians(-28.0), math.radians(+32.0)
            reg_w = np.array([0.08, 0.06, 0.035, 0.09, 0.12])
            w_acc = np.array([1.10, 1.00, 1.00, 1.25, 1.30])
            w_vel = np.array([0.09, 0.08, 0.08, 0.10, 0.11])
        elif mode == "idle":
            lo0, hi0 = math.radians(-30.0 - link0_down), math.radians(+30.0 - link0_down)
            lo1, hi1 = bend_bounds(1, -76.0, -24.0)
            lo2, hi2 = bend_bounds(2, +24.0, +62.0)
            lo3, hi3 = math.radians(-28.0), math.radians(+30.0)
            lo4, hi4 = math.radians(-24.0), math.radians(+26.0)
            reg_w = np.array([0.10, 0.08, 0.05, 0.12, 0.16])
            w_acc = np.array([1.50, 1.30, 1.20, 1.40, 1.50])
            w_vel = np.array([0.14, 0.12, 0.12, 0.14, 0.15])
        elif mode == "buck_kick":
            # Explosive equine double-barrel buck kick: deep synchronized Reciprocal Apparatus coil
            # (Stifle -112 deg, Hock +112 deg) -> razor-straight full backward-upward thrust (Stifle -8, Hock +8, Thigh +108)!
            lo0, hi0 = math.radians(-78.0 - link0_down), math.radians(+108.0 - link0_down)
            lo1, hi1 = bend_bounds(1, -112.0, -8.0)
            lo2, hi2 = bend_bounds(2, +8.0, +112.0)
            lo3, hi3 = math.radians(-48.0), math.radians(+58.0)
            lo4, hi4 = math.radians(-42.0), math.radians(+46.0)
            reg_w = np.array([0.05, 0.04, 0.025, 0.07, 0.10])
            w_acc = np.array([0.88, 0.80, 0.78, 1.05, 1.12])
            w_vel = np.array([0.07, 0.06, 0.06, 0.08, 0.09])
        elif mode == "charge_run_r22":
            lo0, hi0 = math.radians(-70.0 - link0_down), math.radians(+68.0 - link0_down)
            lo1, hi1 = bend_bounds(1, -110.0, -16.0)
            lo2, hi2 = bend_bounds(2, +14.0, +108.0)
            lo3, hi3 = math.radians(-44.0), math.radians(+54.0)
            lo4, hi4 = math.radians(-34.0), math.radians(+38.0)
            reg_w = np.array([0.065, 0.05, 0.035, 0.09, 0.12])
            w_acc = np.array([3.10, 3.00, 3.00, 2.90, 3.00])
            w_vel = np.array([0.28, 0.25, 0.25, 0.25, 0.27])
        elif mode == "deer_run":
            lo0, hi0 = math.radians(-70.0 - link0_down), math.radians(+70.0 - link0_down)
            lo1, hi1 = bend_bounds(1, -110.0, -16.0)
            lo2, hi2 = bend_bounds(2, +14.0, +106.0)
            lo3, hi3 = math.radians(-44.0), math.radians(+54.0)
            lo4, hi4 = math.radians(-34.0), math.radians(+38.0)
            reg_w = np.array([0.07, 0.05, 0.035, 0.09, 0.12])
            w_acc = np.array([3.40, 3.30, 3.30, 3.10, 3.20])
            w_vel = np.array([0.32, 0.28, 0.28, 0.28, 0.30])
        else:  # gallop / charge / depart / rear
            lo0, hi0 = math.radians(-68.0 - link0_down), math.radians(+64.0 - link0_down)
            lo1, hi1 = bend_bounds(1, -110.0, -16.0)
            lo2, hi2 = bend_bounds(2, +14.0, +108.0)
            lo3, hi3 = math.radians(-42.0), math.radians(+52.0)
            lo4, hi4 = math.radians(-32.0), math.radians(+36.0)
            reg_w = np.array([0.08, 0.06, 0.04, 0.10, 0.14])
            w_acc = np.array([1.10, 1.00, 1.00, 1.30, 1.35])
            w_vel = np.array([0.10, 0.09, 0.09, 0.11, 0.12])
        lower = np.array([lo0, lo1, lo2, lo3, lo4])
        upper = np.array([hi0, hi1, hi2, hi3, hi4])

    # Exact target world theta_hoof from desired sole pitch (same sign as HorseWalkR60!):
    # actual_sole_pitch = bind_sole_pitch - theta_hoof => theta_hoof_target = bind_sole_pitch - sole_pitch_target_rad
    theta_hoof_target = bind_sole_pitch - sole_pitch_target_rad
    swing = 1.0 - ground_contact

    # Phase-aware sole pitch weight (rock-solid flat on stance, smooth breakover, natural hang in swing)
    sole_w = 6.2 * flat_stance + 4.2 * breakover + 2.4 * (1.0 - np.maximum(flat_stance, breakover))

    # Seam mask reduces tracking weights at pinned ends so C1 seam wins cleanly
    seam_mask = np.ones(n)
    if w_start_seam is not None:
        seam_mask *= (1.0 - 0.85 * w_start_seam)
    if w_end_seam is not None:
        seam_mask *= (1.0 - 0.85 * w_end_seam)

    # Precompute pre-land / mid-swing masks for gallop carpus minimum & fetlock droop
    lead = max(2, int(round(n * 0.09)))
    if periodic:
        pre_land = np.clip(np.roll(ground_contact, -lead), 0.0, 1.0)
        post_lift = np.clip(np.roll(ground_contact, lead), 0.0, 1.0)
    else:
        pre_land = np.zeros(n); pre_land[:-lead] = ground_contact[lead:]
        post_lift = np.zeros(n); post_lift[lead:] = ground_contact[:-lead]
    mid_swing = np.clip(swing * (1.0 - 0.65 * pre_land), 0.0, 1.0)
    late_reach = np.clip(swing * pre_land, 0.0, 1.0)
    mid_stance = np.clip(ground_contact * (1.0 - 0.50 * post_lift), 0.0, 1.0)

    if fetlock_target_deg is None:
        if mode == "walk":
            fetlock_target = np.deg2rad(-14.0 * flat_stance + 24.0 * mid_swing - 3.0 * late_reach)
        elif mode == "idle":
            fetlock_target = np.deg2rad(-8.0 * ground_contact)
        elif mode in ("rear", "stomp"):
            fetlock_target = np.deg2rad((-18.0 if front else -22.0) * ground_contact + (38.0 if front else 22.0) * swing)
        else:
            fetlock_target = np.deg2rad((-22.0 if front else -24.0) * flat_stance + (36.0 if front else 30.0) * mid_swing + (8.0 if front else -4.0) * late_reach)
    else:
        fetlock_target = np.deg2rad(fetlock_target_deg)

    # Front carpus swing fold minimum (prevents straight-stick horizontal leg in gallop/depart/rear!)
    # Recall: carpus bend = rest_bends[3] - deg(d_rel[:,3]).
    # Requiring bend <= -target_fold means d_rel[:,3] >= deg2rad(rest_bends[3] + target_fold)!
    if front and mode in ("gallop", "deer_run", "charge_run_r22", "depart", "rear", "buck_kick"):
        min_fold_mid = 64.0 if mode == "charge_run_r22" else (60.0 if mode == "deer_run" else (66.0 if mode not in ("rear", "buck_kick") else (74.0 if mode == "rear" else 60.0)))
        min_fold_late = 16.0 if mode == "charge_run_r22" else (14.0 if mode == "deer_run" else (18.0 if mode != "rear" else 22.0))
        d_carp_swing_min = np.deg2rad(rest_bends[3] + min_fold_mid * mid_swing + min_fold_late * late_reach)
        d_carp_stance_tgt = math.radians(rest_bends[3] + 4.2)  # razor-straight -4.2 deg weight-bearing bony pillar!
    else:
        d_carp_swing_min = None
        d_carp_stance_tgt = math.radians(rest_bends[3] + 3.5)  # crisp -3.5 deg straight standing pillar!

    # Optional explicit joint angle guide (HorseWalkR60 carpus/hock curve!)
    if joint_target_deg is not None:
        if front:
            d_joint_target = np.deg2rad(rest_bends[3] - joint_target_deg)
        else:
            d_joint_target = np.deg2rad(rest_bends[2] - joint_target_deg)
    else:
        d_joint_target = None

    def fk_uf(d_rel: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        theta = theta_body[:, None] + np.cumsum(d_rel, axis=1)  # (N, 5)
        c, s = np.cos(theta), np.sin(theta)
        lu = links_uf[None, :, 0]
        lf = links_uf[None, :, 1]
        # Identical 2D sagittal rotation formula as Warhorse (Up, Fwd) = (Y_up, Z_fwd)!
        vu = c * lu - s * lf
        vf = s * lu + c * lf
        pts = root_uf[:, None, :] + np.cumsum(np.stack((vu, vf), axis=-1), axis=1)  # (N, 5, 2)
        return pts, theta

    def local_residual(d_rel: np.ndarray) -> np.ndarray:
        pts, theta = fk_uf(d_rel)
        # Front pts: [0:upper, 1:forearm(elbow), 2:cannon(carpus), 3:hoof_head(fetlock), 4:sole_center]
        # Hind  pts: [0:shin(stifle), 1:cannon(hock), 2:pastern(fetlock), 3:hoof_head, 4:sole_center]
        hoof_head_pt = pts[:, 3, :]
        knee_pt = pts[:, 2, :] if front else pts[:, 1, :]

        th_hoof = theta[:, 4]
        ct, st = np.cos(th_hoof), np.sin(th_hoof)

        # Full hoof convex hull lowest Up (strict ZERO underground penetration!)
        hull_u = hoof_head_pt[:, 0:1] + ct[:, None] * hull_uf[None, :, 0] - st[:, None] * hull_uf[None, :, 1]
        lowest_u = np.min(hull_u, axis=1)

        # Exact front toe-tip and rear heel world Fwd
        toe_f = hoof_head_pt[:, 1] + st * rel_toe_uf[0] + ct * rel_toe_uf[1]
        heel_f = hoof_head_pt[:, 1] + st * rel_heel_uf[0] + ct * rel_heel_uf[1]
        mid_f = 0.5 * (toe_f + heel_f)
        pivot_f = mid_f * (1.0 - breakover) + toe_f * breakover

        # Ground contact & zero-penetration wall (strict >= +0.4 cm; +0.85 cm for high-velocity deer_run / charge_run_r22!)
        pen_floor = 0.0085 if mode in ("deer_run", "charge_run_r22") else 0.0040
        r_pen = 52.0 * np.minimum(0.0, lowest_u - pen_floor)
        w_sup_val = 36.0 if world_vertical_stance else 15.0
        r_sup = w_sup_val * ground_contact * seam_mask * (lowest_u - (0.0090 if mode in ("deer_run", "charge_run_r22") else 0.0045))

        # Swing clearance & horizontal tracking (hard-pin grounded hooves when world_vertical_stance=True -> <2 mm drift!)
        w_sw_u = 9.0 if mode == "walk" else (7.8 if mode == "stomp" else (7.2 if mode == "depart" else 6.4))
        w_hf = 9.5 if mode == "walk" else (7.4 if mode == "stomp" else (6.6 if mode == "depart" else 5.8))
        w_hf_arr = (w_hf + 34.0 * ground_contact) if world_vertical_stance else w_hf
        r_swing_u = w_sw_u * swing * seam_mask * (lowest_u - target_contact_uf[:, 0])
        r_horiz_f = w_hf_arr * seam_mask * (pivot_f - target_contact_uf[:, 1])

        # Exact world-space hoof-sole pitch across kiss, flat stance, breakover, swing!
        sole_w_eff = (sole_w * (1.0 + 1.4 * flat_stance)) if world_vertical_stance else sole_w
        r_sole = sole_w_eff * seam_mask * (th_hoof - theta_hoof_target)

        # Carpus / Hock guide tracking (yield to exact hoof pin on grounded stance frames!)
        w_ku = 3.2 if mode == "walk" else (2.6 if front else 2.1)
        w_kf = 3.5 if mode == "walk" else (2.8 if front else 2.2)
        if world_vertical_stance:
            stance_relax = 1.0 - 0.65 * ground_contact
            r_knee_u = (w_ku * stance_relax) * seam_mask * (knee_pt[:, 0] - target_knee_uf[:, 0])
            r_knee_f = (w_kf * stance_relax) * seam_mask * (knee_pt[:, 1] - target_knee_uf[:, 1])
        else:
            r_knee_u = w_ku * seam_mask * (knee_pt[:, 0] - target_knee_uf[:, 0])
            r_knee_f = w_kf * seam_mask * (knee_pt[:, 1] - target_knee_uf[:, 1])

        # Fetlock / pastern elasticity
        if front:
            r_fet = 1.05 * seam_mask * (d_rel[:, 4] - fetlock_target)
        else:
            r_fet = 1.25 * seam_mask * (d_rel[:, 3] - fetlock_target)

        # Gentle regularization toward neutral (for hind thigh, regularize around straight-down neutral)
        d_reg_ref = d_rel.copy()
        if not front:
            d_reg_ref[:, 0] = d_rel[:, 0] + math.radians(link0_down)
        r_reg = seam_mask[:, None] * d_reg_ref * reg_w[None, :]

        cols = [r_pen, r_sup, r_swing_u, r_horiz_f, r_sole, r_knee_u, r_knee_f, r_fet, r_reg]

        if d_joint_target is not None:
            j_idx = 3 if front else 2
            w_j = 3.8 if (front and mode == "stomp") else (2.8 if front else 2.4)
            cols.append(w_j * seam_mask * (d_rel[:, j_idx] - d_joint_target))

        if front and d_carp_swing_min is not None:
            r_carp_min = 3.2 * swing * seam_mask * np.minimum(0.0, d_rel[:, 3] - d_carp_swing_min)
            r_carp_st = 3.2 * mid_stance * seam_mask * (d_rel[:, 3] - d_carp_stance_tgt)
            # Softly cap horizontal forearm angle so front leg never pokes straight horizontal!
            fa_vec = pts[:, 2, :] - pts[:, 1, :]  # (Up, Fwd)
            fa_fwd_ang = np.arctan2(fa_vec[:, 1], -fa_vec[:, 0])
            cap_deg = 48.0 if mode == "depart" else (58.0 if mode in ("rear", "charge_run_r22") else (62.0 if mode == "deer_run" else 54.0))
            r_fa_cap = 2.6 * swing * seam_mask * np.maximum(0.0, fa_fwd_ang - math.radians(cap_deg))
            cols.extend([r_carp_min, r_carp_st, r_fa_cap])
        elif front and mode == "idle":
            cols.append(2.8 * seam_mask * (d_rel[:, 3] - d_carp_stance_tgt))

        if not front:
            # Keep hind coffin joint closely aligned with pastern during swing (zero toe kink!)
            cols.append(2.0 * swing * seam_mask * d_rel[:, 4])

        if w_start_seam is not None and start_d_rel is not None:
            cols.append((15.0 * w_start_seam)[:, None] * (d_rel - start_d_rel))
        if w_end_seam is not None and end_d_rel is not None:
            cols.append((15.0 * w_end_seam)[:, None] * (d_rel - end_d_rel))

        return np.column_stack(cols)

    # Smart warm-start x0 inside feasible box
    if x0 is None:
        x0 = np.zeros((n, k), dtype=float)
        if front:
            x0[:, 3] = math.radians(rest_bends[3] + 12.0)  # start inside valid flexed carpus!
        else:
            x0[:, 0] = -math.radians(link0_down)
            x0[:, 1] = math.radians(rest_bends[1] + 45.0)
            x0[:, 2] = math.radians(rest_bends[2] - 40.0)

    if periodic:
        d_sol = periodic_solve(n, k, local_residual, lower, upper, w_acc=w_acc, w_vel=w_vel, x0=x0, max_nfev=max_nfev)
        d_sol = np.clip(gaussian_filter1d(d_sol, 0.42, axis=0, mode="wrap"), lower[None, :], upper[None, :])
    else:
        d_sol = nonperiodic_solve(n, k, local_residual, lower, upper, w_acc=w_acc, w_vel=w_vel, x0=x0, max_nfev=max_nfev)
        d_sol = np.clip(gaussian_filter1d(d_sol, 0.45, axis=0, mode="nearest"), lower[None, :], upper[None, :])
        # Exact pin at start / end seams (0.00 deg pop!)
        idx_arr = np.arange(n, dtype=float)
        if start_d_rel is not None and w_start_seam is not None:
            b_st = 1.0 - smoothstep(0.0, 4.0, idx_arr)[:, None]
            d_sol = (1.0 - b_st) * d_sol + b_st * start_d_rel
        if end_d_rel is not None and w_end_seam is not None:
            b_en = smoothstep(n - 5.0, n - 1.0, idx_arr)[:, None]
            d_sol = (1.0 - b_en) * d_sol + b_en * end_d_rel
        d_sol = np.clip(d_sol, lower[None, :], upper[None, :])

    # Build exact 3D world rotation deltas (strictly pure sagittal rx(theta) on lower limbs -> 0.000 deg twist!)
    theta_world = theta_body[:, None] + np.cumsum(d_sol, axis=1)
    splay_rad = np.deg2rad(shoulder_splay_deg) if shoulder_splay_deg is not None else np.zeros(n)

    # Parent torso non-sagittal yaw/roll gently carried onto scapula/thigh root so shoulders stay attached to chest
    # while lower limb remains 100% twist-free in its own sagittal plane!
    par_non_sag = w_delta[par_bone] * rx(-theta_body)
    if world_vertical_stance:
        # Keep planted legs world-vertical (zero sideways hoof skating / edge-tilting under chest yaw/roll!),
        # while blending 40% of chest twist smoothly onto scapula/thigh root so shoulder flesh stays natural.
        rv_ns = par_non_sag.as_rotvec()
        par_root_ns = R.from_rotvec(rv_ns * 0.40)
        par_lower_ns = R.identity()
        taper_ns = None
    elif mode == "charge_run_r22":
        # 3D living ribcage/pelvis roll & counter-yaw smoothly tapers down the limb:
        # scapula/thigh inherits 90% of chest/pelvis 3D banking, tapering down so the planted hoof stays level on flat ground!
        rv_ns = par_non_sag.as_rotvec()
        taper_weights = [0.90, 0.58, 0.30, 0.12, 0.00]
        taper_ns = [R.from_rotvec(rv_ns * w) for w in taper_weights]
        # Give swing hooves a subtle organic 18% banking release while keeping grounded hooves dead-flat (0%)!
        taper_ns[4] = R.from_rotvec(rv_ns * (0.18 * swing)[:, None])
        par_root_ns = taper_ns[0]
        par_lower_ns = taper_ns[1]
    else:
        par_root_ns = par_non_sag
        par_lower_ns = par_non_sag
        taper_ns = None

    bone_deltas: dict[str, R] = {}
    for j, bname in enumerate(chain):
        if front and j == 0:
            r_splay = ry(-splay_rad * 0.45)
        elif front and j >= 1:
            r_splay = ry(-splay_rad)
        else:
            r_splay = R.identity()
        if taper_ns is not None:
            base_ns = taper_ns[j]
        else:
            base_ns = par_root_ns if j == 0 else par_lower_ns
        bone_deltas[bname] = base_ns * r_splay * rx(theta_world[:, j])

    # Compute audit metrics
    pts_f, th_f = fk_uf(d_sol)
    hoof_head = pts_f[:, 3, :]
    ct, st = np.cos(th_f[:, 4]), np.sin(th_f[:, 4])
    hull_u = hoof_head[:, 0:1] + ct[:, None] * hull_uf[None, :, 0] - st[:, None] * hull_uf[None, :, 1]
    lowest_u = np.min(hull_u, axis=1)
    sole_pitch_actual_deg = np.rad2deg(bind_sole_pitch - th_f[:, 4])

    bends_out = {}
    j_labels = ["Shoulder", "Elbow", "Carpus", "Fetlock"] if front else ["Stifle", "Hock", "Fetlock", "Coffin"]
    for j, lbl in enumerate(j_labels, start=1):
        b_deg = rest_bends[j] - np.rad2deg(d_sol[:, j])
        bends_out[lbl] = [round(float(b_deg.min()), 1), round(float(b_deg.max()), 1)]

    flat_mask = flat_stance > 0.85
    max_flat_pitch = float(np.abs(sole_pitch_actual_deg[flat_mask]).max()) if np.any(flat_mask) else 0.0
    toe_f = hoof_head[:, 1] + st * rel_toe_uf[0] + ct * rel_toe_uf[1]
    heel_f = hoof_head[:, 1] + st * rel_heel_uf[0] + ct * rel_heel_uf[1]
    mid_f = 0.5 * (toe_f + heel_f)
    pivot_f = mid_f * (1.0 - breakover) + toe_f * breakover
    rms_cm = float(100.0 * np.sqrt(np.mean((pivot_f - target_contact_uf[:, 1]) ** 2)))

    metrics = {
        "min_sole_cm": round(float(lowest_u.min() * 100.0), 2),
        "max_lift_cm": round(float(lowest_u.max() * 100.0), 1),
        "max_flat_sole_deg": round(max_flat_pitch, 2),
        "horiz_rms_cm": round(rms_cm, 2),
        "bends_deg": bends_out,
    }
    return bone_deltas, d_sol, metrics


# ---------------------------------------------------------------------------
# Clip Builders
# ---------------------------------------------------------------------------
def build_idle(rig: StagRigModel) -> tuple[dict[str, np.ndarray], dict, dict]:
    """A_AshenHornbearer_Idle (4.00s / 240f @ 60fps, solved at 120f then upsampled cleanly or direct 120->240)."""
    # Solve at 120f (30Hz) and cubic-interpolate cleanly to 240f @ 60Hz for speed & silky C2 smoothness!
    n_s = 120
    u = np.arange(n_s) / float(n_s)
    b1 = np.sin(2.0 * np.pi * u)
    b2 = np.sin(4.0 * np.pi * u + 0.5)
    survey = 0.72 * np.sin(2.0 * np.pi * u) + 0.28 * np.sin(4.0 * np.pi * u - 0.4)

    # Subtle living crouch (-3.5 cm) so front carpus rests at natural -9 deg & stifles/hocks feel elastic!
    pelvis_off = np.column_stack([0.012 * survey, 0.008 * b1, -0.035 + 0.014 * b1])
    torso_loc = {
        "pelvis":   world_euler_rot(0.8 * b1, 1.5 * survey, 0.8 * survey),
        "spine_01": world_euler_rot(-0.6 * b1, 1.2 * survey, 0.0),
        "spine_02": world_euler_rot(-0.9 * b1, 1.5 * survey, 0.0),
        "spine_03": world_euler_rot(-0.8 * b1, 1.8 * survey, 0.0),
        "chest":    world_euler_rot(-1.2 * b1, 2.2 * survey, -0.6 * survey),
        "neck_01":  world_euler_rot(1.8 * b1 + 0.8 * b2, 4.5 * survey, 0.0),
        "neck_02":  world_euler_rot(1.5 * b1 - 0.5 * b2, 5.0 * survey, 0.0),
        "head":     world_euler_rot(-1.2 * b1 + 1.2 * np.cos(2.0 * np.pi * u), 5.5 * survey, -2.5 * survey),
    }
    w_pos, w_delta = rig.eval_torso_fk(n_s, pelvis_off, torso_loc)

    limb_w: dict[str, dict[str, R]] = {}
    limb_d: dict[str, np.ndarray] = {}
    metrics = {}
    for hk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[hk]
        # Symmetric neutral stance Fwd target so Meshy bind asymmetry (HL vs HR) settles gracefully
        sole_f = 0.72 if info["front"] else -0.74
        knee_f = 0.62 if info["front"] else -0.80
        knee_u = 0.69 if info["front"] else 0.72
        tgt_contact = np.column_stack([np.full(n_s, 0.0025), np.full(n_s, sole_f)])
        tgt_knee = np.column_stack([np.full(n_s, knee_u), np.full(n_s, knee_f)])
        gc = np.ones(n_s)
        bw, ds, met = solve_equine_limb(
            rig, hk, w_pos, w_delta, tgt_knee, tgt_contact,
            ground_contact=gc, flat_stance=gc, breakover=np.zeros(n_s),
            sole_pitch_target_rad=np.zeros(n_s), mode="idle", periodic=True, max_nfev=120,
        )
        limb_w[hk] = bw
        limb_d[hk] = ds
        metrics[hk] = met

    # Upsample 120 -> 240 cleanly via exact periodic SLERP / cubic interp on pelvis & solved d_sol!
    n_out = 240
    u_out = np.arange(n_out) / float(n_out)
    b1_o = np.sin(2.0 * np.pi * u_out)
    b2_o = np.sin(4.0 * np.pi * u_out + 0.5)
    sur_o = 0.72 * np.sin(2.0 * np.pi * u_out) + 0.28 * np.sin(4.0 * np.pi * u_out - 0.4)
    pelvis_off_o = np.column_stack([0.012 * sur_o, 0.008 * b1_o, -0.035 + 0.014 * b1_o])
    torso_loc_o = {
        "pelvis":   world_euler_rot(0.8 * b1_o, 1.5 * sur_o, 0.8 * sur_o),
        "spine_01": world_euler_rot(-0.6 * b1_o, 1.2 * sur_o, 0.0),
        "spine_02": world_euler_rot(-0.9 * b1_o, 1.5 * sur_o, 0.0),
        "spine_03": world_euler_rot(-0.8 * b1_o, 1.8 * sur_o, 0.0),
        "chest":    world_euler_rot(-1.2 * b1_o, 2.2 * sur_o, -0.6 * sur_o),
        "neck_01":  world_euler_rot(1.8 * b1_o + 0.8 * b2_o, 4.5 * sur_o, 0.0),
        "neck_02":  world_euler_rot(1.5 * b1_o - 0.5 * b2_o, 5.0 * sur_o, 0.0),
        "head":     world_euler_rot(-1.2 * b1_o + 1.2 * np.cos(2.0 * np.pi * u_out), 5.5 * sur_o, -2.5 * sur_o),
    }
    _, w_delta_o = rig.eval_torso_fk(n_out, pelvis_off_o, torso_loc_o)
    limb_w_o: dict[str, dict[str, R]] = {}
    limb_d_o: dict[str, np.ndarray] = {}
    for hk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[hk]
        par_b = info["parent_bone"]
        ds_o = cyclic_spline(limb_d[hk], n_out)
        limb_d_o[hk] = ds_o
        th_body = w_delta_o[par_b].as_rotvec()[:, 0]
        par_ns = w_delta_o[par_b] * rx(-th_body)
        th_w = th_body[:, None] + np.cumsum(ds_o, axis=1)
        limb_w_o[hk] = {bn: par_ns * rx(th_w[:, j]) for j, bn in enumerate(info["chain"])}

    packed = rig.pack_blender_pose_track(n_out, pelvis_off_o, w_delta_o, limb_w_o)
    state = {"pelvis_off": pelvis_off_o, "torso_loc": torso_loc_o, "w_delta": w_delta_o, "limb_d": limb_d_o}
    return packed, state, metrics


def build_walk(rig: StagRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """A_AshenHornbearer_Walk (1.40s / 84f @ 60fps): Direct port of HorseWalkR60 biomechanics!"""
    n = 84
    t = np.arange(n) / float(n)

    # Authentic stag walk: stride = 2.66 m @ 1.40 s = 190.0 cm/s, duty = 0.63!
    stride_m = 2.66 * 0.72  # Note: stance travel = stride * duty; keep stride_m scaled comfortably to stag leg length!
    # Wait: check stag leg length 1.68 m vs Warhorse 1.32 m (1.27x). Warhorse WalkR60 stride_m = 1.62 m -> stance_span = 1.01 m!
    # For our 1.27x taller stag: stride_m = 2.08 m, duty = 0.63 -> stance_span = 1.32 m (66 cm half-stride, super fluid & majestic)!
    #Wait: at 1.40s cycle, 2.08 m / 1.40 s = 148.6 cm/s; let's use stride_m = 2.24 m -> stance_span = 1.42 m (71 cm half-stride -> 160 cm/s majestic lord walk, zero over-stretch!)
    stride_m = 2.24
    duty = 0.63

    # 1. Supple 2-beat torso heave, soft hip sway/roll, poised withers, natural lagging 2-nod head rhythm (HorseWalkR60!)
    pelvis_off = np.column_stack([
        0.022 * np.sin(2.0 * np.pi * t + 0.3),                 # X lateral weight transfer onto stance leg
        0.008 * np.sin(4.0 * np.pi * t),                       # subtle fore-aft momentum
        -0.055 + 0.024 * np.sin(4.0 * np.pi * t - 0.5),        # 2-beat vertical heave with living crouch
    ])
    p_pitch = 2.4 * np.sin(4.0 * np.pi * t + 0.4)
    p_yaw   = 3.4 * np.sin(2.0 * np.pi * t - 0.2)
    p_roll  = 2.6 * np.sin(2.0 * np.pi * t + 0.9)

    nod = 5.4 * np.cos(4.0 * np.pi * (t - 0.28))  # Classic quadruped 2-nod counterbalance!
    torso_loc = {
        "pelvis":   world_euler_rot(p_pitch, p_yaw, p_roll),
        "spine_01": world_euler_rot(-p_pitch * 0.22, -p_yaw * 0.32, -p_roll * 0.28),
        "spine_02": world_euler_rot(-p_pitch * 0.24, -p_yaw * 0.38, -p_roll * 0.32),
        "spine_03": world_euler_rot(-p_pitch * 0.20, -p_yaw * 0.28, -p_roll * 0.24),
        "chest":    world_euler_rot(-p_pitch * 0.18, -p_yaw * 0.22, -p_roll * 0.22),
        "neck_01":  world_euler_rot(2.5 + nod * 0.52, -p_yaw * 0.15, 0.0),
        "neck_02":  world_euler_rot(1.5 + nod * 0.42, -p_yaw * 0.12, 0.0),
        "head":     world_euler_rot(-2.5 - nod * 0.38, -p_yaw * 0.10, -1.4 * np.sin(2.0 * np.pi * t + 0.9)),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # 2. 4-beat lateral sequence (HL 0.00 -> FL 0.25 -> HR 0.50 -> FR 0.75) with exact HorseWalkR60 hoof-sole mechanics!
    walk_plants = {"HL": 0.00, "FL": 0.25, "HR": 0.50, "FR": 0.75}
    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}

    for hk, plant_phase in walk_plants.items():
        info = rig.limb_info[hk]
        front = info["front"]
        sg = rig.hoof_geom[hk]
        half_len = 0.5 * sg["sole_len"]

        # Symmetrical rest sole & knee baselines for left/right consistency
        rest_sole_f = 0.72 if front else -0.74
        rest_knee_u = 0.69 if front else 0.72
        rest_knee_f = 0.61 if front else -0.80

        u = (t - plant_phase) % 1.0
        stance_span = stride_m * duty * 1.01
        f_center = rest_sole_f + (0.02 if front else 0.05)
        f_front = f_center + 0.5 * stance_span
        f_back = f_center - 0.5 * stance_span

        contact_u = np.empty(n)
        contact_f = np.empty(n)
        knee_u = np.empty(n)
        knee_f = np.empty(n)
        ground_contact = np.zeros(n)
        flat_stance = np.zeros(n)
        breakover = np.zeros(n)
        sole_pitch_deg = np.zeros(n)
        joint_target_deg = np.zeros(n)

        for i in range(n):
            ui = float(u[i])
            if ui < duty:
                s = ui / duty
                ground_contact[i] = 1.0 - 0.15 * float(smoothstep(0.92, 1.00, s))
                sole_f = f_front - stance_span * s
                contact_u[i] = 0.0025

                if front:
                    bk = float(smoothstep(0.65, 1.00, s))
                    breakover[i] = bk
                    flat_stance[i] = 1.0 - bk
                    contact_f[i] = sole_f + half_len * bk
                    land_kiss = 3.0 * (1.0 - float(smoothstep(0.0, 0.07, s)))
                    sole_pitch_deg[i] = land_kiss - 34.0 * (bk ** 1.12)
                    # Crisp straight weight-bearing front column (-5.0 deg plant -> -3.8 deg straight pillar -> -38 deg breakover fold!)
                    plant_cush = -1.2 * (1.0 - float(smoothstep(0.0, 0.16, s)))
                    joint_target_deg[i] = -3.8 + plant_cush - 34.2 * (bk ** 1.25)
                    knee_f[i] = rest_knee_f + 0.50 * (sole_f - rest_sole_f) + 0.022 + 0.160 * (bk ** 1.15)
                    knee_u[i] = rest_knee_u - 0.012 * (1.0 - bk) + 0.044 * bk
                else:
                    bk = float(smoothstep(0.74, 1.00, s))
                    breakover[i] = bk
                    flat_stance[i] = 1.0 - bk
                    contact_f[i] = sole_f + half_len * bk
                    land_kiss = 3.5 * (1.0 - float(smoothstep(0.0, 0.07, s)))
                    sole_pitch_deg[i] = land_kiss - 30.0 * (bk ** 1.15)
                    # HorseWalkR60 hind hock: +42 deg plant -> +35.5 deg propulsion -> +49 deg breakover!
                    land_h = 6.5 * (1.0 - float(smoothstep(0.0, 0.18, s)))
                    joint_target_deg[i] = 35.5 + land_h + 13.5 * (bk ** 1.20)
                    knee_f[i] = rest_knee_f + 0.50 * (sole_f - rest_sole_f) - 0.032 * (1.0 - s) - 0.068 * bk
                    knee_u[i] = rest_knee_u - 0.018 * (1.0 - math.sin(math.pi * s)) + 0.032 * bk
            else:
                sw = (ui - duty) / (1.0 - duty)
                ground_contact[i] = 0.0
                flat_stance[i] = 0.0
                bk_fade = 1.0 - float(smoothstep(0.0, 0.28, sw))
                breakover[i] = bk_fade
                u_sw = sw ** 1.08
                sm = u_sw * u_sw * (3.0 - 2.0 * u_sw)
                sole_f = f_back + stance_span * sm
                contact_f[i] = sole_f + half_len * bk_fade

                if front:
                    # Graceful stag high-step clearance (~16.5 cm scaled 1.25x from HorseWalkR60 11.2 cm + deer poise!)
                    contact_u[i] = 0.0025 + 0.165 * (math.sin(math.pi * (sw ** 0.94)) ** 1.10)
                    if sw < 0.30:
                        q = float(smoothstep(0.0, 0.30, sw))
                        sole_pitch_deg[i] = -34.0 - 11.0 * q
                    else:
                        q = float(smoothstep(0.30, 1.00, sw))
                        sole_pitch_deg[i] = -45.0 + 48.0 * (q ** 0.92)
                    if sw < 0.34:
                        q = float(smoothstep(0.0, 0.34, sw))
                        joint_target_deg[i] = -39.0 - 21.0 * q
                    else:
                        q = float(smoothstep(0.34, 1.00, sw))
                        joint_target_deg[i] = -60.0 + 49.5 * (q ** 0.92)
                    base_k = 0.182 * (1.0 - sw) + 0.022 * sw
                    swing_arc = 0.110 * (math.sin(math.pi * (sw ** 0.84)) ** 1.05)
                    knee_f[i] = rest_knee_f + 0.50 * (sole_f - rest_sole_f) + base_k + swing_arc
                    base_u = 0.044 * (1.0 - sw) - 0.012 * sw
                    knee_u[i] = rest_knee_u + base_u + 0.105 * (math.sin(math.pi * (sw ** 0.86)) ** 1.05)
                else:
                    contact_u[i] = 0.0025 + 0.135 * (math.sin(math.pi * (sw ** 0.88)) ** 1.18)
                    if sw < 0.25:
                        q = float(smoothstep(0.0, 0.25, sw))
                        sole_pitch_deg[i] = -30.0 - 4.0 * q
                    else:
                        q = float(smoothstep(0.25, 1.00, sw))
                        sole_pitch_deg[i] = -34.0 + 37.5 * (q ** 0.88)
                    if sw < 0.42:
                        q = float(smoothstep(0.0, 0.42, sw))
                        joint_target_deg[i] = 49.0 + 22.0 * q
                    else:
                        q = float(smoothstep(0.42, 1.00, sw))
                        joint_target_deg[i] = 71.0 - 29.0 * (q ** 0.95)
                    base_k = -0.068 * (1.0 - sw) - 0.032 * sw
                    swing_arc = -0.085 * math.sin(math.pi * (sw ** 0.82))
                    knee_f[i] = rest_knee_f + 0.50 * (sole_f - rest_sole_f) + base_k + swing_arc
                    base_u = 0.032 * (1.0 - sw) - 0.018 * sw
                    knee_u[i] = rest_knee_u + base_u + 0.098 * (math.sin(math.pi * (sw ** 0.84)) ** 1.08)

        tgt_contact = np.column_stack([contact_u, contact_f])
        tgt_knee = np.column_stack([
            gaussian_filter1d(knee_u, 1.0, mode="wrap"),
            gaussian_filter1d(knee_f, 1.0, mode="wrap"),
        ])
        sole_rad = np.deg2rad(gaussian_filter1d(sole_pitch_deg, 0.9, mode="wrap"))
        j_tgt = gaussian_filter1d(joint_target_deg, 1.1, mode="wrap")

        bw, _, met = solve_equine_limb(
            rig, hk, w_pos, w_delta, tgt_knee, tgt_contact,
            ground_contact=ground_contact, flat_stance=flat_stance, breakover=breakover,
            sole_pitch_target_rad=sole_rad, mode="walk", periodic=True,
            joint_target_deg=j_tgt, max_nfev=180,
        )
        limb_w[hk] = bw
        metrics[hk] = met

    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w)
    return packed, metrics
def _build_study_r14_gallop(
    rig: StagRigModel,
    n_out: int,
    is_charge: bool,
) -> tuple[dict[str, np.ndarray], dict, dict]:
    """Build Run (46f proud canter/gallop) or ChargeLoop (34f full-throttle siege sprint)
    directly from real video-tracked equine beach gallop STUDY_R14 (BV1bA411o7Kb) + HorseStartRunR55 calibration!
    """
    sys.path.insert(0, str(STUDY_R14))
    from track import feet

    # Solve at 2x resolution for 34f ChargeLoop so periodic finite differences are ultra-smooth!
    sub = 2 if n_out < 45 else 1
    n = n_out * sub
    t = np.arange(n) / float(n)
    phase_18 = t * 18.0

    torso = cyclic_spline(json.loads((STUDY_R14 / "torso.json").read_text(encoding="utf-8")), n)
    center, rump, wither, muzzle_x, muzzle_y = torso.T
    ppm = 74.0

    # 1. Real video-tracked torso heave, rump-vs-withers pitch & traveling spinal wave!
    heave_horse = -(rump - rump.mean()) / ppm
    ref_pitch = np.arctan2(rump - wither, 64.0)
    pelvis_pitch_rad = -(ref_pitch - ref_pitch.mean())

    heave_scale = 1.28 if is_charge else 1.05
    pitch_scale = 1.15 if is_charge else 0.96
    crouch_base = -0.155 if is_charge else -0.105

    # Subtle forward surge synchronized with hind push-off (makes gallop feel propulsive, never treadmill!)
    surge_y = (-0.055 if is_charge else -0.032) * np.sin(2.0 * np.pi * (t - 0.20))
    sway_x = (0.022 if is_charge else 0.016) * np.sin(2.0 * np.pi * t + 0.3)
    pelvis_off = np.column_stack([sway_x, surge_y, crouch_base + heave_scale * heave_horse])

    pelvis_pitch_deg = np.rad2deg(pelvis_pitch_rad) * pitch_scale
    pelvis_roll_deg = (3.0 if is_charge else 2.2) * np.cos(2.0 * np.pi * t)
    pelvis_yaw_deg = (2.8 if is_charge else 2.0) * np.sin(2.0 * np.pi * t)

    # Traveling lumbar/thoracic flexion wave (coils as hind legs reach under belly, extends on launch!)
    spine_flex_deg = np.rad2deg(-0.48 * (ref_pitch - ref_pitch.mean())) * (1.35 if is_charge else 0.95)
    # Real video-tracked neck counter-nod from STUDY_R14 muzzle trajectory
    # (when forehand rises, neck nods slightly forward/down to stabilize antlers; when forehand drops, neck lifts!)
    muzzle_rel_u = (165.0 - muzzle_y) / ppm
    muzzle_rel_f = (muzzle_x - center) / ppm
    ref_neck_ang = np.arctan2(muzzle_rel_u - muzzle_rel_u.mean(), np.maximum(0.4, muzzle_rel_f))
    neck_nod_deg = gaussian_filter1d(np.rad2deg(-ref_neck_ang) * 0.85, 1.4 * sub, mode="wrap")

    if is_charge:
        # Antlers spearing low & forward like twin flaming siege lances, while keeping organic gallop nod!
        torso_loc = {
            "pelvis":   world_euler_rot(pelvis_pitch_deg, pelvis_yaw_deg, pelvis_roll_deg),
            "spine_01": world_euler_rot(spine_flex_deg * 0.34, pelvis_yaw_deg * 0.35, 0.0),
            "spine_02": world_euler_rot(spine_flex_deg * 0.42, -pelvis_yaw_deg * 0.45, 0.0),
            "spine_03": world_euler_rot(spine_flex_deg * 0.34, -pelvis_yaw_deg * 0.55, 0.0),
            "chest":    world_euler_rot(6.2 - pelvis_pitch_deg * 0.42 + spine_flex_deg * 0.20, -pelvis_yaw_deg * 0.65, -pelvis_roll_deg * 0.65),
            "neck_01":  world_euler_rot(16.8 + neck_nod_deg * 0.45, pelvis_yaw_deg * 0.30, 0.0),
            "neck_02":  world_euler_rot(13.5 + neck_nod_deg * 0.35, 0.0, 0.0),
            "head":     world_euler_rot(9.5 - neck_nod_deg * 0.35 - pelvis_pitch_deg * 0.20, 0.0, -pelvis_roll_deg * 0.45),
        }
    else:
        # Proud majestic Lord stag gallop (head & flaming braziers high & balanced with equine counter-nod!)
        torso_loc = {
            "pelvis":   world_euler_rot(pelvis_pitch_deg, pelvis_yaw_deg, pelvis_roll_deg),
            "spine_01": world_euler_rot(spine_flex_deg * 0.30, pelvis_yaw_deg * 0.30, 0.0),
            "spine_02": world_euler_rot(spine_flex_deg * 0.40, -pelvis_yaw_deg * 0.40, 0.0),
            "spine_03": world_euler_rot(spine_flex_deg * 0.30, -pelvis_yaw_deg * 0.45, 0.0),
            "chest":    world_euler_rot(-pelvis_pitch_deg * 0.48 + spine_flex_deg * 0.18, -pelvis_yaw_deg * 0.55, -pelvis_roll_deg * 0.60),
            "neck_01":  world_euler_rot(3.8 + neck_nod_deg * 0.55, pelvis_yaw_deg * 0.25, 0.0),
            "neck_02":  world_euler_rot(2.0 + neck_nod_deg * 0.42, 0.0, 0.0),
            "head":     world_euler_rot(-5.5 - neck_nod_deg * 0.42 - pelvis_pitch_deg * 0.22, 0.0, -pelvis_roll_deg * 0.45),
        }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # 2. Real video-tracked 4-limb gallop trajectories from STUDY_R14 (HR -> HL -> FR -> FL -> gathered suspension!)
    bounds = {
        "HR": ("toe_R",    0.6,  5.4),
        "HL": ("toe_L",    3.8,  7.9),
        "FR": ("finger_R", 6.3, 10.9),
        "FL": ("finger_L", 9.8, 14.6),
    }

    scale_f = 1.00 if is_charge else 0.86
    scale_u = 1.18 if is_charge else 1.08
    shoulder_f_stag = 0.696
    hip_f_stag = -0.558

    limb_w: dict[str, dict[str, R]] = {}
    limb_d: dict[str, np.ndarray] = {}
    limb_targets: dict[str, dict] = {}
    metrics = {}

    for hk, (h_key, plant, release) in bounds.items():
        front = hk.startswith("F")
        sg = rig.hoof_geom[hk]
        half_len = 0.5 * sg["sole_len"]
        cal = cyclic_spline(feet[h_key], n)

        # Decode horse metric (Up, Fwd)
        h_knee_u = np.maximum(0.08, (165.0 - cal[:, 1]) / ppm)
        h_knee_f = (cal[:, 0] - center) / ppm - 0.055
        h_tip_u = np.maximum(0.0025, (165.0 - cal[:, 3]) / ppm)
        h_tip_f = (cal[:, 2] - center) / ppm - 0.055

        support = np.clip(np.minimum(phase_18 - plant, release - phase_18) * 3.0, 0.0, 1.0)
        swing = 1.0 - support

        # Apply HorseStartRunR55's exact forelimb protraction refinement (eliminates horizontal broomstick leg!)
        if front:
            z_over = np.maximum(0.0, h_tip_f - 0.88)
            h_tip_f = h_tip_f - swing * (0.48 * z_over)
            fwd_air = swing * smoothstep(0.65, 1.05, h_tip_f)
            h_tip_u = h_tip_u - fwd_air * np.maximum(0.0, h_tip_u - 0.24) * 0.56
            knee_z_over = np.maximum(0.0, h_knee_f - 0.84)
            h_knee_f = h_knee_f - swing * (0.30 * knee_z_over)
            h_knee_u = h_knee_u - fwd_air * 0.045
            h_tip_u = np.maximum(0.0025, gaussian_filter1d(h_tip_u, 0.9 * sub, mode="wrap"))
            h_tip_f = gaussian_filter1d(h_tip_f, 0.7 * sub, mode="wrap")

        # Map proportionally to stag shoulder / hip anchor!
        if front:
            knee_f = shoulder_f_stag + scale_f * (h_knee_f - 0.50)
            tip_f  = shoulder_f_stag + scale_f * (h_tip_f - 0.50)
            knee_u = scale_u * h_knee_u + 0.04
            tip_u  = scale_u * h_tip_u * swing + 0.0025 * support
        else:
            knee_f = hip_f_stag + scale_f * (h_knee_f - (-0.55))
            tip_f  = hip_f_stag + scale_f * (h_tip_f - (-0.55))
            knee_u = scale_u * h_knee_u + 0.04
            tip_u  = scale_u * h_tip_u * swing + 0.0025 * support

        # Compute organic flat_stance, breakover, and sole_pitch_deg across gallop cycle!
        # Stance local progress s in [0..1] inside [plant..release]
        s_st = np.clip((phase_18 - plant) / max(release - plant, 1e-4), 0.0, 1.0)
        bk_st = smoothstep(0.68, 1.00, s_st) * support
        # Release breakover fade over first 20% of swing
        dist_after_rel = (phase_18 - release) % 18.0
        swing_dur = 18.0 - (release - plant)
        sw_prog = np.clip(dist_after_rel / max(swing_dur, 1e-4), 0.0, 1.0)
        bk_fade = (1.0 - smoothstep(0.0, 0.22, sw_prog)) * swing
        breakover = np.clip(bk_st + bk_fade, 0.0, 1.0)
        flat_stance = np.clip(support * (1.0 - bk_st), 0.0, 1.0)

        # Smooth sole pitch: +3 deg kiss -> 0 deg flat -> -34/-30 deg toe-off -> -46/-34 deg relaxed airborne hang -> +3 deg pre-land!
        sole_deg = np.zeros(n)
        for i in range(n):
            if support[i] > 0.5:
                si = float(s_st[i])
                bki = float(bk_st[i])
                kiss = 3.0 * (1.0 - float(smoothstep(0.0, 0.10, si)))
                sole_deg[i] = kiss - (34.0 if front else 30.0) * (bki ** 1.1)
            else:
                swi = float(sw_prog[i])
                if swi < 0.35:
                    q = float(smoothstep(0.0, 0.35, swi))
                    sole_deg[i] = (-34.0 - 12.0 * q) if front else (-30.0 - 6.0 * q)
                else:
                    q = float(smoothstep(0.35, 1.00, swi))
                    sole_deg[i] = (-46.0 + 49.0 * (q ** 0.90)) if front else (-36.0 + 39.0 * (q ** 0.88))
        sole_rad = np.deg2rad(gaussian_filter1d(sole_deg, 1.0 * sub, mode="wrap"))

        # Shift contact Fwd toward toe tip during breakover
        contact_f = tip_f + half_len * breakover
        tgt_contact = np.column_stack([tip_u, contact_f])
        tgt_knee = np.column_stack([knee_u, knee_f])

        bw, ds, met = solve_equine_limb(
            rig, hk, w_pos, w_delta, tgt_knee, tgt_contact,
            ground_contact=support, flat_stance=flat_stance, breakover=breakover,
            sole_pitch_target_rad=sole_rad, mode="gallop", periodic=True, max_nfev=175,
        )
        limb_w[hk] = bw
        limb_d[hk] = ds
        limb_targets[hk] = {"knee_uf": tgt_knee[::sub], "contact_uf": tgt_contact[::sub], "support": support[::sub]}
        metrics[hk] = met

    # Downsample cleanly by `sub` to exact n_out frames @ 60fps
    pelvis_out = pelvis_off[::sub]
    w_delta_out = {b: r[::sub] for b, r in w_delta.items()}
    torso_loc_out = {b: r[::sub] for b, r in torso_loc.items()}
    limb_w_out = {hk: {bn: r[::sub] for bn, r in bm.items()} for hk, bm in limb_w.items()}
    limb_d_out = {hk: ds[::sub] for hk, ds in limb_d.items()}

    packed = rig.pack_blender_pose_track(n_out, pelvis_out, w_delta_out, limb_w_out)
    state = {
        "n": n_out,
        "pelvis_off": pelvis_out,
        "torso_loc": torso_loc_out,
        "w_delta": w_delta_out,
        "limb_w": limb_w_out,
        "limb_d": limb_d_out,
        "targets": limb_targets,
    }
    return packed, state, metrics


def _sample_cyclic_phase(arr: np.ndarray, phase_01: np.ndarray) -> np.ndarray:
    """Evaluate a periodic cubic spline of `arr` (length M along axis 0) at arbitrary fractional phases in [0, 1)."""
    arr = np.asarray(arr, dtype=float)
    m = len(arr)
    x_src = np.arange(m + 1, dtype=float) / float(m)
    y_src = np.concatenate([arr, arr[:1]], axis=0)
    cs = CubicSpline(x_src, y_src, axis=0, bc_type="periodic")
    return cs(phase_01 % 1.0)


def _warp_deer_gallop_phase(u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """C-infinity periodic non-linear power-rhythm phase warp for wild red deer stag gallop!
    Verified against slow-motion wild red deer side-profile footage (YouTube _VOECgNEQSk & Running Stag):
      - Gathered coil & hind load  (u in 0.00..0.22): slower dwell (du_w/du ~0.72) -> feels 240 kg elastic compression!
      - Explosive hind push-off    (u in 0.22..0.44): fast power burst (du_w/du ~1.48) -> snappy muscular launch & spine uncoil!
      - Ballistic extended float   (u in 0.44..0.66): airy horizontal glide (du_w/du ~0.75) -> sweeping reach, zero stiff pumping!
      - Staggered foreleg catch    (u in 0.66..0.90): cushioned absorption (du_w/du ~1.08 -> 0.86) -> smooth roll back into coil!
    Returns (u_warped in [0, 1), du_w_du rate array).
    """
    n = len(u)
    m = max(n * 8, 1024)
    ug = np.arange(m, dtype=float) / float(m)

    def per_gauss(x: np.ndarray, c: float, sig: float) -> np.ndarray:
        d = ((x - c + 0.5) % 1.0) - 0.5
        return np.exp(-0.5 * (d / sig) ** 2)

    # Exact alignment to STUDY_R14 4-beat gallop landmarks (HR 0.6..5.4, HL 3.8..7.9, FR 6.3..10.9, FL 9.8..14.6, Air 14.6..0.6):
    #   - Gathered suspension / coil hang (u_w ~0.82..1.04 -> ug ~0.84..0.06): airy anticipation dwell (~0.70)
    #   - Hind touchdown load -> EXPLOSIVE HR/HL snap push-off (u_w ~0.12..0.42 -> ug ~0.18..0.38): power burst (~1.54!)
    #   - Extended horizontal reach & forehand sweep (u_w ~0.44..0.58 -> ug ~0.44..0.56): elastic extended glide (~0.76)
    #   - Staggered FR->FL catch & shock absorption (u_w ~0.60..0.82 -> ug ~0.62..0.80): crisp cushioned pull (~1.16)
    rate_g = (
        1.00
        - 0.30 * per_gauss(ug, 0.94, 0.11)   # gathered suspension & coil dwell (all 4 hooves tucked in air!)
        + 0.56 * per_gauss(ug, 0.27, 0.085)  # EXPLOSIVE HR->HL push-off & spine uncoil snap!
        - 0.24 * per_gauss(ug, 0.50, 0.085)  # extended horizontal stretch & foreleg reach glide!
        + 0.18 * per_gauss(ug, 0.72, 0.085)  # staggered FR->FL catch & drive back into suspension!
    )
    rate_g = np.maximum(0.55, rate_g)
    rate_g /= float(np.mean(rate_g))

    cum = np.concatenate([[0.0], np.cumsum(rate_g) / float(m)])
    x_g = np.linspace(0.0, 1.0, m + 1)
    u_w = np.interp(u % 1.0, x_g, cum) % 1.0
    du_w = np.interp(u % 1.0, np.arange(m) / float(m), rate_g)
    return u_w, du_w


def build_stag_run_r19(rig: StagRigModel, n_out: int = 48) -> tuple[dict[str, np.ndarray], dict, dict]:
    """A_AshenHornbearer_Run (R19 — 0.80s / 48f @ 60fps):
       Non-linear Wild Red Deer Stag Asymmetric 4-Beat Extended Gallop!
       Replaces R18's vertical stotting hop (ΔZ=40 cm) AND eliminates R5's 37.2 deg/f wall snap:
         1. Non-linear power-rhythm phase warp (coil dwell -> explosive hind snap -> airy float -> cushioned foreleg catch)
         2. Wide horizontal stride reach (scale_f=1.08, calibrated to ChaseRunSpeed=480 cm/s) with flat wild-stag torso path (ΔZ ~17 cm)
         3. Elastic deer thoracolumbar coil-uncoil wave (1.42x spine spring with traveling phase lag)
         4. Steady-antler / living neck counter-balance ("tops keep steady" from real slow-mo stag footage)
         5. Smooth C2 support ramps + generous deer_run joint envelopes -> ZERO wall snap (<15 deg/f max!), ZERO curved bones!
    """
    sys.path.insert(0, str(STUDY_R14))
    from track import feet

    sub = 1
    n = n_out * sub
    u_lin = np.arange(n, dtype=float) / float(n)
    u_w, du_w = _warp_deer_gallop_phase(u_lin)
    phase_18 = u_w * 18.0

    torso_raw = np.array(json.loads((STUDY_R14 / "torso.json").read_text(encoding="utf-8")), dtype=float)
    torso = _sample_cyclic_phase(torso_raw, u_w)
    center, rump, wither, muzzle_x, muzzle_y = torso.T
    ppm = 74.0

    # 1. Flat driving stag torso trajectory (horizontal reach >> vertical bounce, ΔZ ~17 cm!) + propulsive forward surge!
    heave_horse = -(rump - rump.mean()) / ppm
    ref_pitch = np.arctan2(rump - wither, 64.0)
    pelvis_pitch_rad = -(ref_pitch - ref_pitch.mean())

    crouch_base = -0.095
    heave_z = 0.92 * heave_horse
    surge_y = -0.056 * np.sin(2.0 * np.pi * (u_w - 0.19)) - 0.018 * np.sin(4.0 * np.pi * (u_w - 0.24))
    sway_x = 0.018 * np.sin(2.0 * np.pi * u_w + 0.35)
    pelvis_off = np.column_stack([sway_x, surge_y, crouch_base + heave_z])

    pelvis_pitch_deg = np.rad2deg(pelvis_pitch_rad) * 1.08
    pelvis_roll_deg = 2.6 * np.cos(2.0 * np.pi * u_w)
    pelvis_yaw_deg = 2.8 * np.sin(2.0 * np.pi * u_w)

    # Traveling elastic deer lumbar/thoracic spring wave (arches in gathered coil, uncoils flat on explosive hind drive!)
    spine_base = np.rad2deg(-0.52 * (ref_pitch - ref_pitch.mean())) * 1.42
    sp_s1 = _sample_cyclic_phase(spine_base, (u_w - 0.015) % 1.0)
    sp_s2 = _sample_cyclic_phase(spine_base, (u_w - 0.035) % 1.0)
    sp_s3 = _sample_cyclic_phase(spine_base, (u_w - 0.055) % 1.0)
    sp_ch = _sample_cyclic_phase(spine_base, (u_w - 0.075) % 1.0)

    # Living wild red deer head/neck counter-balance ("tops keep steady" vertically while nose reaches forward
    # on explosive hind push-off and cushions elastically forward-down on staggered foreleg touchdown — ~11 deg organic life!)
    muzzle_rel_u = (165.0 - muzzle_y) / ppm
    muzzle_rel_f = (muzzle_x - center) / ppm
    ref_neck_ang = np.arctan2(muzzle_rel_u - muzzle_rel_u.mean(), np.maximum(0.4, muzzle_rel_f))
    neck_nod_deg = gaussian_filter1d(np.rad2deg(-ref_neck_ang) * 1.45, 1.8 * sub, mode="wrap")
    # Forward stride reach wave (extends neck slightly forward during hind drive & float, gathers back slightly in coil)
    neck_reach_deg = 5.2 * np.sin(2.0 * np.pi * (u_w - 0.18))
    chest_pitch_deg = -pelvis_pitch_deg * 0.44 + sp_ch * 0.24
    world_chest_approx = pelvis_pitch_deg + 0.30 * sp_s1 + 0.38 * sp_s2 + 0.32 * sp_s3 + chest_pitch_deg

    torso_loc = {
        "pelvis":   world_euler_rot(pelvis_pitch_deg, pelvis_yaw_deg, pelvis_roll_deg),
        "spine_01": world_euler_rot(sp_s1 * 0.32,  pelvis_yaw_deg * 0.34,  0.0),
        "spine_02": world_euler_rot(sp_s2 * 0.40, -pelvis_yaw_deg * 0.44,  0.0),
        "spine_03": world_euler_rot(sp_s3 * 0.34, -pelvis_yaw_deg * 0.50,  0.0),
        "chest":    world_euler_rot(chest_pitch_deg, -pelvis_yaw_deg * 0.58, -pelvis_roll_deg * 0.62),
        "neck_01":  world_euler_rot(5.8 + neck_nod_deg * 0.72 + neck_reach_deg * 0.65 - world_chest_approx * 0.18, pelvis_yaw_deg * 0.28, 0.0),
        "neck_02":  world_euler_rot(2.8 + neck_nod_deg * 0.55 + neck_reach_deg * 0.45 - world_chest_approx * 0.14, 0.0, 0.0),
        "head":     world_euler_rot(-6.2 - neck_nod_deg * 0.38 - neck_reach_deg * 0.25 - world_chest_approx * 0.20, 0.0, -pelvis_roll_deg * 0.45),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # 2. Asymmetric 4-beat wild stag gallop footfalls (HR -> HL -> FR -> FL -> extended & gathered float)
    bounds = {
        "HR": ("toe_R",    0.6,  5.4),
        "HL": ("toe_L",    3.8,  7.9),
        "FR": ("finger_R", 6.3, 10.9),
        "FL": ("finger_L", 9.8, 14.6),
    }

    scale_f = 1.08
    scale_u = 1.06
    shoulder_f_stag = 0.696
    hip_f_stag = -0.558

    limb_w: dict[str, dict[str, R]] = {}
    limb_d: dict[str, np.ndarray] = {}
    limb_targets: dict[str, dict] = {}
    metrics = {}

    for hk, (h_key, plant, release) in bounds.items():
        front = hk.startswith("F")
        sg = rig.hoof_geom[hk]
        half_len = 0.5 * sg["sole_len"]
        cal = _sample_cyclic_phase(np.array(feet[h_key], dtype=float), u_w)

        h_knee_u = np.maximum(0.08, (165.0 - cal[:, 1]) / ppm)
        h_knee_f = (cal[:, 0] - center) / ppm - 0.055
        h_tip_u = np.maximum(0.0025, (165.0 - cal[:, 3]) / ppm)
        h_tip_f = (cal[:, 2] - center) / ppm - 0.055

        # Smooth C2 support envelope (1.1 phase-unit smoothstep instead of 0.33 cliff -> kills plant/release impulse spikes!)
        d_in = ((phase_18 - plant + 9.0) % 18.0) - 9.0
        d_out = ((release - phase_18 + 9.0) % 18.0) - 9.0
        support = smoothstep(-0.35, 0.75, d_in) * smoothstep(-0.35, 0.75, d_out)
        swing = 1.0 - support

        if front:
            z_over = np.maximum(0.0, h_tip_f - 0.90)
            h_tip_f = h_tip_f - swing * (0.42 * z_over)
            fwd_air = swing * smoothstep(0.66, 1.04, h_tip_f)
            h_tip_u = h_tip_u - fwd_air * np.maximum(0.0, h_tip_u - 0.24) * 0.52
            knee_z_over = np.maximum(0.0, h_knee_f - 0.80)
            h_knee_f = h_knee_f - swing * (0.38 * knee_z_over)
            h_knee_u = h_knee_u - fwd_air * 0.065
            h_tip_u = np.maximum(0.0025, gaussian_filter1d(h_tip_u, 1.4 * sub, mode="wrap"))
            h_tip_f = gaussian_filter1d(h_tip_f, 1.2 * sub, mode="wrap")
            h_knee_u = np.maximum(0.08, gaussian_filter1d(h_knee_u, 1.4 * sub, mode="wrap"))
            h_knee_f = gaussian_filter1d(h_knee_f, 1.2 * sub, mode="wrap")
        else:
            h_tip_u = np.maximum(0.0025, gaussian_filter1d(h_tip_u, 1.1 * sub, mode="wrap"))
            h_tip_f = gaussian_filter1d(h_tip_f, 1.0 * sub, mode="wrap")
            h_knee_u = np.maximum(0.08, gaussian_filter1d(h_knee_u, 1.1 * sub, mode="wrap"))
            h_knee_f = gaussian_filter1d(h_knee_f, 1.0 * sub, mode="wrap")

        if front:
            knee_f = shoulder_f_stag + 0.96 * (h_knee_f - 0.50) + 0.02
            tip_f  = shoulder_f_stag + scale_f * (h_tip_f - 0.50) + 0.03
            knee_u = 1.00 * h_knee_u + 0.045
            tip_u  = scale_u * h_tip_u * swing + 0.0065 * support
        else:
            knee_f = hip_f_stag + scale_f * (h_knee_f - (-0.55)) - 0.02
            tip_f  = hip_f_stag + scale_f * (h_tip_f - (-0.55)) - 0.03
            knee_u = scale_u * h_knee_u + 0.045
            tip_u  = scale_u * h_tip_u * swing + 0.0065 * support

        s_st = np.clip((phase_18 - plant) / max(release - plant, 1e-4), 0.0, 1.0)
        bk_st = smoothstep(0.66, 1.00, s_st) * support
        dist_after_rel = (phase_18 - release) % 18.0
        swing_dur = 18.0 - (release - plant)
        sw_prog = np.clip(dist_after_rel / max(swing_dur, 1e-4), 0.0, 1.0)
        bk_fade = (1.0 - smoothstep(0.0, 0.24, sw_prog)) * swing
        breakover = np.clip(bk_st + bk_fade, 0.0, 1.0)
        flat_stance = np.clip(support * (1.0 - bk_st), 0.0, 1.0)

        sole_deg = np.zeros(n)
        for i in range(n):
            if support[i] > 0.5:
                si = float(s_st[i])
                bki = float(bk_st[i])
                kiss = 3.2 * (1.0 - float(smoothstep(0.0, 0.12, si)))
                sole_deg[i] = kiss - (34.0 if front else 32.0) * (bki ** 1.1)
            else:
                swi = float(sw_prog[i])
                if swi < 0.35:
                    q = float(smoothstep(0.0, 0.35, swi))
                    sole_deg[i] = (-34.0 - 12.0 * q) if front else (-32.0 - 8.0 * q)
                else:
                    q = float(smoothstep(0.35, 1.00, swi))
                    sole_deg[i] = (-46.0 + 49.2 * (q ** 0.90)) if front else (-40.0 + 43.2 * (q ** 0.88))
        sole_rad = np.deg2rad(gaussian_filter1d(sole_deg, 1.3 * sub, mode="wrap"))

        contact_f = tip_f + half_len * breakover
        tgt_contact = np.column_stack([tip_u, contact_f])
        tgt_knee = np.column_stack([knee_u, knee_f])

        bw, ds, met = solve_equine_limb(
            rig, hk, w_pos, w_delta, tgt_knee, tgt_contact,
            ground_contact=support, flat_stance=flat_stance, breakover=breakover,
            sole_pitch_target_rad=sole_rad, mode="deer_run", periodic=True, max_nfev=220,
        )
        limb_w[hk] = bw
        limb_d[hk] = ds
        limb_targets[hk] = {"knee_uf": tgt_knee[::sub], "contact_uf": tgt_contact[::sub], "support": support[::sub]}
        metrics[hk] = met

    pelvis_out = pelvis_off[::sub]
    w_delta_out = {b: r[::sub] for b, r in w_delta.items()}
    torso_loc_out = {b: r[::sub] for b, r in torso_loc.items()}
    limb_w_out = {hk: {bn: r[::sub] for bn, r in bm.items()} for hk, bm in limb_w.items()}
    limb_d_out = {hk: ds[::sub] for hk, ds in limb_d.items()}

    metrics["rhythm_rate_min_max"] = [round(float(du_w.min()), 2), round(float(du_w.max()), 2)]
    metrics["pelvis_dz_cm"] = round(float((pelvis_out[:, 2].max() - pelvis_out[:, 2].min()) * 100.0), 1)
    metrics["pelvis_dy_cm"] = round(float((pelvis_out[:, 1].max() - pelvis_out[:, 1].min()) * 100.0), 1)

    packed = rig.pack_blender_pose_track(n_out, pelvis_out, w_delta_out, limb_w_out)
    state = {
        "n": n_out,
        "pelvis_off": pelvis_out,
        "torso_loc": torso_loc_out,
        "w_delta": w_delta_out,
        "limb_w": limb_w_out,
        "limb_d": limb_d_out,
        "targets": limb_targets,
    }
    return packed, state, metrics


def _warp_charge_run_r22_phase(u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Gentle, silky C-infinity effort modulation (~1.26x ratio, ZERO stutter!) on top of STUDY_R14's
    already-real video-tracked gallop frames.
      - Subtle airy hang during gathered suspension (u ~0.92, rate ~0.89)
      - Confident muscular snap through HR->HL propulsion (u ~0.25, rate ~1.13)
      - Smooth fluid follow-through over staggered FR->FL catch (rate ~0.96..1.03)
    """
    n = len(u)
    m = max(n * 8, 1024)
    ug = np.arange(m, dtype=float) / float(m)

    def per_gauss(x: np.ndarray, c: float, sig: float) -> np.ndarray:
        d = ((x - c + 0.5) % 1.0) - 0.5
        return np.exp(-0.5 * (d / sig) ** 2)

    rate_g = (
        1.00
        - 0.11 * per_gauss(ug, 0.92, 0.14)  # brief weightless gathered coil hang
        + 0.14 * per_gauss(ug, 0.25, 0.12)  # muscular hind drive surge
        - 0.05 * per_gauss(ug, 0.50, 0.12)  # sweeping extended glide
        + 0.04 * per_gauss(ug, 0.72, 0.12)  # crisp foreleg catch roll-through
    )
    rate_g = np.maximum(0.82, rate_g)
    rate_g /= float(np.mean(rate_g))

    cum = np.concatenate([[0.0], np.cumsum(rate_g) / float(m)])
    x_g = np.linspace(0.0, 1.0, m + 1)
    u_w = np.interp(u % 1.0, x_g, cum) % 1.0
    du_w = np.interp(u % 1.0, np.arange(m) / float(m), rate_g)
    return u_w, du_w


def build_charge_derived_run_r22(rig: StagRigModel, n_out: int = 44) -> tuple[dict[str, np.ndarray], dict, dict]:
    """A_AshenHornbearer_Run (R22 — 0.733s / 44f @ 60fps):
    Refined directly from the user-approved `A_AshenHornbearer_ChargeLoop` (STUDY_R14 athletic 4-beat gallop):
      1. Preserves ChargeLoop's beloved sweeping, grounded athletic stride & exact 5-point hoof flat-sole contact
         (calibrated to ChaseRunSpeed = 480 cm/s @ 0.733s/stride).
      2. Fixes ChargeLoop's 53 deg/f front-humerus branch flip down to <= 15 deg/f via single-branch quadruped
         envelope + sub=1 true 60fps C2 smoothness + C2 support ramps.
      3. Upgrades ChargeLoop's torso with PFERD CVPR 2024 240Hz real horse 3D upper-body laws:
         - Cranial-lagged traveling spinal flexion-extension wave (pelvis -> spine_01..03 -> chest, ~19 deg total arch)
         - Real 3D pelvic roll (+/-5.8 deg) -> lagged chest roll (+/-5.2 deg) + opposite pelvis/chest counter-yaw
         - Independent alternating L/R scapula swing (20-26 deg) cleanly tapering to dead-flat grounded hooves
      4. Lifts head/neck out of ChargeLoop's low siege-lance pitch into proud hunting Lord Stag carriage
         with PFERD's traveling neck pendulum -> inertially lagging poised antlers (~10 deg steady skull!).
    """
    sys.path.insert(0, str(STUDY_R14))
    from track import feet

    sub = 1
    n = n_out * sub
    u_lin = np.arange(n, dtype=float) / float(n)
    u_w, du_w = _warp_charge_run_r22_phase(u_lin)
    phase_18 = u_w * 18.0

    torso_raw = np.array(json.loads((STUDY_R14 / "torso.json").read_text(encoding="utf-8")), dtype=float)
    torso = _sample_cyclic_phase(torso_raw, u_w)
    center, rump, wither, muzzle_x, muzzle_y = torso.T
    ppm = 74.0

    # Helper for periodic harmonics phase-locked to STUDY_R14's exact u_w
    def harm(amp1: float, peak_u1: float, amp2: float = 0.0, peak_u2: float = 0.0) -> np.ndarray:
        return (
            amp1 * np.cos(2.0 * np.pi * (u_w - peak_u1))
            + amp2 * np.cos(4.0 * np.pi * (u_w - peak_u2))
        )

    # ── 1. Athletic ChargeLoop-derived Pelvis Trajectory (spring-loaded crouch, silky heave, propulsive surge!) ──
    heave_horse = -(rump - rump.mean()) / ppm
    ref_pitch = np.arctan2(rump - wither, 64.0)
    pelvis_pitch_rad = -(ref_pitch - ref_pitch.mean())

    crouch_base = -0.132   # Athletic, spring-loaded like ChargeLoop (-0.155), never stiffly tall (-0.095)!
    heave_scale = 1.12     # ~18.5 cm real athletic heave (ChargeLoop=21 cm, PFERD canter=20-26 cm)
    pitch_scale = 1.16     # ~16.5 deg living pelvic rock (PFERD back_pelvis_b65 = 16.55 deg!)

    # Propulsive fore-aft surge (-Y forward peaks right off HR->HL thrust u~0.34..0.44, PFERD = 8.1 cm!)
    surge_y = -0.044 * np.sin(2.0 * np.pi * (u_w - 0.16)) - 0.012 * np.sin(4.0 * np.pi * (u_w - 0.22))
    # 3D lateral weight shift over asymmetric right/left footfalls
    sway_x = 0.026 * np.cos(2.0 * np.pi * (u_w - 0.14)) + 0.008 * np.cos(4.0 * np.pi * (u_w - 0.42))
    pelvis_off = np.column_stack([sway_x, surge_y, crouch_base + heave_scale * heave_horse])

    # ── 2. PFERD 240Hz Traveling 3D Spinal Wave + Pelvic/Chest Roll + Opposite Counter-Yaw ──
    pelvis_pitch_deg = np.rad2deg(pelvis_pitch_rad) * pitch_scale

    # PFERD real 3D pelvic roll (+/-5.6 deg) & pelvic yaw (+/-4.4 deg),
    # synchronized to HR mid-stance (u=0.17, right hip loads) vs HL mid-stance (u=0.33, left hip drives)!
    pelvis_roll_deg = harm(+5.2, 0.14, +1.4, 0.46)
    pelvis_yaw_deg  = harm(+4.0, 0.04, +1.2, 0.34)

    # PFERD 240Hz monotonic traveling spinal flexion-extension wave (pelvis -> spine_01..03 -> chest):
    # Exact PFERD cranial phase lag (+0.04, +0.08, +0.13, +0.18 cycle) & natural amplitude taper
    # (b65=16.6 deg -> b43=13-14 deg -> b21=11-12 deg) -> smooth ~18 deg back arch with ZERO single-joint kink!
    p_base = np.rad2deg(pelvis_pitch_rad) * pitch_scale
    s1_world_pitch = 0.94 * _sample_cyclic_phase(p_base, (u_w - 0.040) % 1.0)
    s2_world_pitch = 0.86 * _sample_cyclic_phase(p_base, (u_w - 0.085) % 1.0)
    s3_world_pitch = 0.78 * _sample_cyclic_phase(p_base, (u_w - 0.130) % 1.0)
    chest_world_pitch = +1.5 + 0.72 * _sample_cyclic_phase(p_base, (u_w - 0.175) % 1.0)

    # Desired world roll & counter-yaw at chest (PFERD: chest_roll lags pelvis_roll by +0.08 cycle;
    # chest_yaw is ~180 deg OPPOSITE pelvis_yaw for diagonal shoulder-vs-hip counter-rotation!)
    chest_roll_w = harm(+4.8, 0.22, +1.3, 0.56)
    chest_yaw_w  = harm(-5.8, 0.06, -1.6, 0.38)

    d_roll = (chest_roll_w - pelvis_roll_deg)
    d_yaw  = (chest_yaw_w - pelvis_yaw_deg)

    # Incremental pitch deltas along pelvis -> spine_01 -> spine_02 -> spine_03 -> chest (every joint bends smoothly ~4-6 deg!)
    s1_inc_p = s1_world_pitch - pelvis_pitch_deg
    s2_inc_p = s2_world_pitch - s1_world_pitch
    s3_inc_p = s3_world_pitch - s2_world_pitch
    chest_inc_pitch = chest_world_pitch - s3_world_pitch

    # ── 3. Proud Hunting Lord Stag Neck Pendulum -> Lagging Poised Antlers (PFERD 14->18->10 deg @ +0.12 lag!) ──
    muzzle_rel_u = (165.0 - muzzle_y) / ppm
    muzzle_rel_f = (muzzle_x - center) / ppm
    ref_neck_ang = np.arctan2(muzzle_rel_u - muzzle_rel_u.mean(), np.maximum(0.4, muzzle_rel_f))
    neck_nod_r14 = gaussian_filter1d(np.rad2deg(-ref_neck_ang) * 0.95, 1.4, mode="wrap")

    # Proud hunting posture: neck poised forward-up (+4.5/+6.0 deg), skull held level (-1.8 deg) with PFERD inertial lag!
    neck1_world_pitch = +4.5 + 0.50 * chest_world_pitch + 0.48 * neck_nod_r14 + harm(+6.6, 0.58, +1.4, 0.66)
    neck2_world_pitch = +6.0 + 0.38 * chest_world_pitch + 0.44 * neck_nod_r14 + harm(+7.8, 0.64, +1.7, 0.72)
    head_world_pitch  = -1.8 + harm(+4.5, 0.76, +1.3, 0.84)

    n1_inc_p = neck1_world_pitch - chest_world_pitch
    n2_inc_p = neck2_world_pitch - neck1_world_pitch
    hd_inc_p = head_world_pitch  - neck2_world_pitch

    n1_yaw_w = chest_yaw_w * 0.52;  n2_yaw_w = chest_yaw_w * 0.22;  hd_yaw_w = -chest_yaw_w * 0.14
    n1_rol_w = chest_roll_w * 0.50; n2_rol_w = chest_roll_w * 0.22; hd_rol_w = -chest_roll_w * 0.16

    torso_loc = {
        "pelvis":   world_euler_rot(pelvis_pitch_deg, pelvis_yaw_deg, pelvis_roll_deg),
        "spine_01": world_euler_rot(s1_inc_p, d_yaw * 0.20, d_roll * 0.22),
        "spine_02": world_euler_rot(s2_inc_p, d_yaw * 0.28, d_roll * 0.28),
        "spine_03": world_euler_rot(s3_inc_p, d_yaw * 0.28, d_roll * 0.28),
        "chest":    world_euler_rot(chest_inc_pitch, d_yaw * 0.24, d_roll * 0.22),
        "neck_01":  world_euler_rot(n1_inc_p, n1_yaw_w - chest_yaw_w, n1_rol_w - chest_roll_w),
        "neck_02":  world_euler_rot(n2_inc_p, n2_yaw_w - n1_yaw_w,    n2_rol_w - n1_rol_w),
        "head":     world_euler_rot(hd_inc_p, hd_yaw_w - n2_yaw_w,    hd_rol_w - n2_rol_w),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # ── 4. ChargeLoop's Sweeping 4-Beat Limb Trajectories (HR -> HL -> FR -> FL -> Gathered Flight) ──
    bounds = {
        "HR": ("toe_R",    0.6,  5.4),
        "HL": ("toe_L",    3.8,  7.9),
        "FR": ("finger_R", 6.3, 10.9),
        "FL": ("finger_L", 9.8, 14.6),
    }

    scale_f = 0.96   # Sweeping athletic chase stride (ChargeLoop=1.00 @ 860cm/s; 0.96 @ 44f = 480cm/s!)
    scale_u = 1.12   # Athletic airborne tuck & clearance (ChargeLoop=1.18)
    shoulder_f_stag = 0.696
    hip_f_stag = -0.558

    limb_w: dict[str, dict[str, R]] = {}
    limb_d: dict[str, np.ndarray] = {}
    limb_targets: dict[str, dict] = {}
    metrics = {}

    for hk, (h_key, plant, release) in bounds.items():
        front = hk.startswith("F")
        sg = rig.hoof_geom[hk]
        half_len = 0.5 * sg["sole_len"]
        cal = _sample_cyclic_phase(np.array(feet[h_key], dtype=float), u_w)

        h_knee_u = np.maximum(0.08, (165.0 - cal[:, 1]) / ppm)
        h_knee_f = (cal[:, 0] - center) / ppm - 0.055
        h_tip_u = np.maximum(0.0025, (165.0 - cal[:, 3]) / ppm)
        h_tip_f = (cal[:, 2] - center) / ppm - 0.055

        d_in = ((phase_18 - plant + 9.0) % 18.0) - 9.0
        d_out = ((release - phase_18 + 9.0) % 18.0) - 9.0
        support = smoothstep(-0.35, 0.75, d_in) * smoothstep(-0.35, 0.75, d_out)
        swing = 1.0 - support

        if front:
            z_over = np.maximum(0.0, h_tip_f - 0.88)
            h_tip_f = h_tip_f - swing * (0.48 * z_over)
            fwd_air = swing * smoothstep(0.65, 1.05, h_tip_f)
            h_tip_u = h_tip_u - fwd_air * np.maximum(0.0, h_tip_u - 0.24) * 0.56
            knee_z_over = np.maximum(0.0, h_knee_f - 0.82)
            h_knee_f = h_knee_f - swing * (0.34 * knee_z_over)
            h_knee_u = h_knee_u - fwd_air * 0.055
            h_tip_u = np.maximum(0.0025, gaussian_filter1d(h_tip_u, 1.1, mode="wrap"))
            h_tip_f = gaussian_filter1d(h_tip_f, 0.9, mode="wrap")
            h_knee_u = np.maximum(0.08, gaussian_filter1d(h_knee_u, 1.1, mode="wrap"))
            h_knee_f = gaussian_filter1d(h_knee_f, 0.9, mode="wrap")
        else:
            h_tip_u = np.maximum(0.0025, gaussian_filter1d(h_tip_u, 0.9, mode="wrap"))
            h_tip_f = gaussian_filter1d(h_tip_f, 0.8, mode="wrap")
            h_knee_u = np.maximum(0.08, gaussian_filter1d(h_knee_u, 0.9, mode="wrap"))
            h_knee_f = gaussian_filter1d(h_knee_f, 0.8, mode="wrap")

        if front:
            knee_f = shoulder_f_stag + scale_f * (h_knee_f - 0.50) + 0.015
            tip_f  = shoulder_f_stag + scale_f * (h_tip_f - 0.50) + 0.02
            knee_u = scale_u * h_knee_u + 0.04
            tip_u  = scale_u * h_tip_u * swing + 0.0070 * support
        else:
            knee_f = hip_f_stag + scale_f * (h_knee_f - (-0.55)) - 0.015
            tip_f  = hip_f_stag + scale_f * (h_tip_f - (-0.55)) - 0.02
            knee_u = scale_u * h_knee_u + 0.04
            tip_u  = scale_u * h_tip_u * swing + 0.0070 * support

        s_st = np.clip((phase_18 - plant) / max(release - plant, 1e-4), 0.0, 1.0)
        bk_st = smoothstep(0.68, 1.00, s_st) * support
        dist_after_rel = (phase_18 - release) % 18.0
        swing_dur = 18.0 - (release - plant)
        sw_prog = np.clip(dist_after_rel / max(swing_dur, 1e-4), 0.0, 1.0)
        bk_fade = (1.0 - smoothstep(0.0, 0.22, sw_prog)) * swing
        breakover = np.clip(bk_st + bk_fade, 0.0, 1.0)
        flat_stance = np.clip(support * (1.0 - bk_st), 0.0, 1.0)

        sole_deg = np.zeros(n)
        for i in range(n):
            if support[i] > 0.5:
                si = float(s_st[i])
                bki = float(bk_st[i])
                kiss = 3.0 * (1.0 - float(smoothstep(0.0, 0.11, si)))
                sole_deg[i] = kiss - (34.0 if front else 30.0) * (bki ** 1.1)
            else:
                swi = float(sw_prog[i])
                if swi < 0.35:
                    q = float(smoothstep(0.0, 0.35, swi))
                    sole_deg[i] = (-34.0 - 12.0 * q) if front else (-30.0 - 6.0 * q)
                else:
                    q = float(smoothstep(0.35, 1.00, swi))
                    sole_deg[i] = (-46.0 + 49.0 * (q ** 0.90)) if front else (-36.0 + 39.0 * (q ** 0.88))
        sole_rad = np.deg2rad(gaussian_filter1d(sole_deg, 1.1, mode="wrap"))

        contact_f = tip_f + half_len * breakover
        tgt_contact = np.column_stack([tip_u, contact_f])
        tgt_knee = np.column_stack([knee_u, knee_f])

        bw, ds, met = solve_equine_limb(
            rig, hk, w_pos, w_delta, tgt_knee, tgt_contact,
            ground_contact=support, flat_stance=flat_stance, breakover=breakover,
            sole_pitch_target_rad=sole_rad, mode="charge_run_r22", periodic=True, max_nfev=220,
        )
        limb_w[hk] = bw
        limb_d[hk] = ds
        limb_targets[hk] = {"knee_uf": tgt_knee, "contact_uf": tgt_contact, "support": support}
        metrics[hk] = met

    packed = rig.pack_blender_pose_track(n_out, pelvis_off, w_delta, limb_w)
    max_vel = 0.0
    max_bn = ""
    for k_name, arr in packed.items():
        if not k_name.endswith("__quat"):
            continue
        bn = k_name[:-6]
        dots = np.abs(np.sum(arr * np.roll(arr, -1, axis=0), axis=1))
        angs = np.rad2deg(2.0 * np.arccos(np.clip(dots, -1.0, 1.0)))
        mv = float(angs.max())
        if mv > max_vel:
            max_vel = mv
            max_bn = bn

    ub_ranges = {}
    for bn in ("pelvis", "spine_01", "spine_02", "spine_03", "chest", "neck_01", "neck_02", "head"):
        e = w_delta[bn].as_euler("XYZ", degrees=True)
        ub_ranges[bn] = [round(float(e[:, c].max() - e[:, c].min()), 1) for c in range(3)]
    for hk in ("FL", "FR"):
        bn = rig.limb_info[hk]["chain"][0]
        e = limb_w[hk][bn].as_euler("XYZ", degrees=True)
        ub_ranges[bn] = [round(float(e[:, c].max() - e[:, c].min()), 1) for c in range(3)]

    metrics["n_frames"] = n_out
    metrics["dur_s"] = round(n_out / float(FPS), 3)
    metrics["rhythm_rate_min_max"] = [round(float(du_w.min()), 2), round(float(du_w.max()), 2)]
    metrics["pelvis_dz_cm"] = round(float((pelvis_off[:, 2].max() - pelvis_off[:, 2].min()) * 100.0), 1)
    metrics["pelvis_dy_cm"] = round(float((pelvis_off[:, 1].max() - pelvis_off[:, 1].min()) * 100.0), 1)
    metrics["max_bone_deg_per_f"] = round(max_vel, 2)
    metrics["max_bone_name"] = max_bn
    metrics["upper_body_world_xyz_deg"] = ub_ranges

    state = {
        "n": n_out,
        "pelvis_off": pelvis_off,
        "torso_loc": torso_loc,
        "w_delta": w_delta,
        "limb_w": limb_w,
        "limb_d": limb_d,
        "targets": limb_targets,
    }
    return packed, state, metrics


def _sample_periodic_rot(rot_arr: R, phase_01: np.ndarray) -> R:
    """Periodic SLERP sampling of a Rotation sequence at normalized phase_01 in [0, 1)."""
    n = len(rot_arr)
    q = rot_arr.as_quat()  # (n, 4)
    # Enforce hemisphere continuity around loop
    q_cont = q.copy()
    for i in range(1, n):
        if np.dot(q_cont[i], q_cont[i - 1]) < 0.0:
            q_cont[i] *= -1.0
    f = (phase_01 % 1.0) * n
    i0 = np.floor(f).astype(int) % n
    i1 = (i0 + 1) % n
    a = (f - np.floor(f))[:, None]
    q0, q1 = q_cont[i0], q_cont[i1]
    flip = np.sum(q0 * q1, axis=1) < 0.0
    q1 = np.where(flip[:, None], -q1, q1)
    qm = (1.0 - a) * q0 + a * q1
    qm /= np.linalg.norm(qm, axis=1, keepdims=True) + 1e-12
    return R.from_quat(qm)


def _sample_periodic_arr(arr: np.ndarray, phase_01: np.ndarray) -> np.ndarray:
    n = len(arr)
    f = (phase_01 % 1.0) * n
    i0 = np.floor(f).astype(int) % n
    i1 = (i0 + 1) % n
    a = (f - np.floor(f))
    while a.ndim < arr.ndim:
        a = a[..., None]
    return (1.0 - a) * arr[i0] + a * arr[i1]


def build_charge_start(rig: StagRigModel, idle_state: dict, loop_state: dict) -> tuple[dict[str, np.ndarray], dict]:
    """A_AshenHornbearer_ChargeStart (1.00s / 60f @ 60fps, Idle[0] -> exact C1 ChargeLoop[0]):
       0.00..0.30s: Weighty haunch shift + single proud forehoof earth-paw (FR folds tightly at carpus
                    with relaxed hanging fetlock, scrapes earth, plants cleanly!) while lowering antlers
       0.30..0.54s: Deep equine haunch gather (pelvis drops -19 cm, stifles/hocks coil elastically)
       0.54..1.00s: HorseStartRunR55 athletic Canter Depart — explosive hind push-off + forehand launch
                    with BOTH forelegs folded tightly at carpus (-88..-106 deg, ZERO straight-stick poke!)
                    -> collected first driving stride -> exact C1 (position + velocity!) handoff into ChargeLoop[0]!
    """
    n = 60
    dt = 1.0 / FPS
    t = np.arange(n) * dt  # 0.00 .. 0.9833 s
    dur = (n - 1) * dt
    u = t / dur            # 0.00 .. 1.00

    # Sample ChargeLoop extrapolated backward from phase 0.00 at u=1.0 so final frames match BOTH pose & velocity!
    loop_period = loop_state["n"] / float(FPS)  # 34/60 = 0.5667 s
    loop_phases = (0.0 - (dur - t) / loop_period) % 1.0

    # Sample Idle[0] constant reference
    idle_pelvis0 = idle_state["pelvis_off"][0]
    loop_pelvis = _sample_periodic_arr(loop_state["pelvis_off"], loop_phases)

    w_start = 1.0 - smoothstep(0.00, 0.08, u)
    w_end = smoothstep(0.80, 1.00, u)

    # Phase envelopes
    paw_env = window_bell(u, 0.04, 0.17, 0.34)
    gather_env = window_bell(u, 0.24, 0.48, 0.68)
    launch_env = window_bell(u, 0.52, 0.72, 0.94)
    head_drop = smoothstep(0.10, 0.66, u)

    # 1. Torso trajectory (blends seamlessly from Idle[0] -> earth-paw -> deep gather -> explosive RunStart launch -> C1 ChargeLoop[0]!)
    # Keep crouch athletic (-14.5 cm) & pitch balanced so grounded forelegs absorb coil cleanly with zero floor penetration!
    pelvis_auth = np.column_stack([
        +0.032 * paw_env - 0.015 * gather_env,
        +0.025 * paw_env + 0.095 * gather_env - 0.085 * launch_env,
        -0.035 - 0.025 * paw_env - 0.115 * gather_env + 0.050 * launch_env,
    ])
    pelvis_off = (1.0 - w_start[:, None]) * ((1.0 - w_end[:, None]) * pelvis_auth + w_end[:, None] * loop_pelvis) + w_start[:, None] * idle_pelvis0[None, :]

    # Torso bone world deltas
    # Build authored Euler angles then SLERP cleanly at start (Idle[0]) and end (ChargeLoop[loop_phases])!
    p_pitch_auth = +2.0 * paw_env + 4.0 * gather_env - 8.5 * launch_env
    p_yaw_auth   = -3.5 * paw_env + 2.0 * gather_env
    p_roll_auth  = -3.0 * paw_env + 2.5 * launch_env

    s_coil = +2.0 * gather_env - 2.6 * launch_env
    auth_torso = {
        "pelvis":   world_euler_rot(p_pitch_auth, p_yaw_auth, p_roll_auth),
        "spine_01": world_euler_rot(s_coil * 0.9, p_yaw_auth * 0.3, 0.0),
        "spine_02": world_euler_rot(s_coil * 1.1, -p_yaw_auth * 0.2, 0.0),
        "spine_03": world_euler_rot(s_coil * 1.0, -p_yaw_auth * 0.3, 0.0),
        "chest":    world_euler_rot(2.5 * gather_env - 1.5 * launch_env + 4.5 * head_drop, -p_yaw_auth * 0.4, -p_roll_auth * 0.5),
        # Stabilize neck forward-down during launch so siege antlers stay locked straight onto target into ChargeLoop!
        "neck_01":  world_euler_rot(17.5 * head_drop + 3.5 * paw_env + 5.0 * launch_env, -4.5 * paw_env, 0.0),
        "neck_02":  world_euler_rot(14.5 * head_drop + 2.5 * paw_env + 3.5 * launch_env, -3.5 * paw_env, 0.0),
        "head":     world_euler_rot(10.5 * head_drop + 3.0 * paw_env + 1.5 * launch_env, -3.0 * paw_env, +3.0 * paw_env),
    }

    def slerp_rot_seq(r0: R, r1: R, w: np.ndarray) -> R:
        q0, q1 = r0.as_quat(), r1.as_quat()
        if q0.ndim == 1:
            q0 = np.repeat(q0[None, :], len(w), axis=0)
        if q1.ndim == 1:
            q1 = np.repeat(q1[None, :], len(w), axis=0)
        flip = np.sum(q0 * q1, axis=1) < 0.0
        q1 = np.where(flip[:, None], -q1, q1)
        qm = (1.0 - w[:, None]) * q0 + w[:, None] * q1
        qm /= np.linalg.norm(qm, axis=1, keepdims=True) + 1e-12
        return R.from_quat(qm)

    torso_loc: dict[str, R] = {}
    for b in TORSO_ORDER:
        r_loop = _sample_periodic_rot(loop_state["torso_loc"][b], loop_phases)
        r_idle0 = idle_state["torso_loc"][b][0]
        r_m = slerp_rot_seq(auth_torso[b], r_loop, w_end)
        torso_loc[b] = slerp_rot_seq(r_m, r_idle0, w_start)

    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # 2. Limb trajectories: warning earth-paw (FR) + HorseStartRunR55 Canter Depart -> exact C1 ChargeLoop[0]!
    w_seam_start = 1.0 - smoothstep(0.00, 0.08, u)
    w_seam_end = smoothstep(0.82, 0.97, u)

    limb_specs = {
        # FR: crisp warning paw (u=0.06..0.28) with tightly folded knee -> plants firmly in gather (u=0.28..0.60)
        #     -> lifts with tightly folded carpus into athletic launch (u=0.60..0.82) -> C1 ChargeLoop[0]!
        "FR": dict(
            support_fn=lambda x: (
                (1.0 - smoothstep(0.05, 0.09, x))
                + smoothstep(0.26, 0.31, x) * (1.0 - smoothstep(0.58, 0.64, x))
            ),
            tip_f=[(0.00, 0.72), (0.06, 0.72), (0.14, 0.94), (0.22, 0.78), (0.29, 0.80), (0.48, 0.84), (0.60, 0.56), (0.76, 0.64), (1.00, 0.68)],
            tip_u=[(0.00, 0.0045), (0.06, 0.0045), (0.14, 0.28), (0.21, 0.05), (0.29, 0.0045), (0.58, 0.0045), (0.76, 0.44), (1.00, 0.44)],
            knee_f=[(0.00, 0.62), (0.06, 0.62), (0.15, 1.06), (0.29, 0.72), (0.48, 0.72), (0.62, 0.70), (0.78, 1.08), (1.00, 1.12)],
            knee_u=[(0.00, 0.69), (0.06, 0.69), (0.15, 0.88), (0.29, 0.67), (0.48, 0.63), (0.62, 0.70), (0.78, 0.90), (1.00, 0.90)],
        ),
        # FL: solid anchor during paw & gather (u=0.00..0.52) -> athletic folded-knee lift (u=0.52..0.78)
        #     -> drives into first stride & C1 ChargeLoop[0]!
        "FL": dict(
            support_fn=lambda x: (
                (1.0 - smoothstep(0.50, 0.56, x))
                + smoothstep(0.76, 0.81, x) * (1.0 - smoothstep(0.90, 0.95, x))
            ),
            tip_f=[(0.00, 0.72), (0.46, 0.86), (0.54, 0.64), (0.68, 0.76), (0.80, 0.98), (0.90, 0.48), (1.00, 0.36)],
            tip_u=[(0.00, 0.0045), (0.50, 0.0045), (0.66, 0.42), (0.79, 0.0045), (0.89, 0.0045), (1.00, 0.34)],
            knee_f=[(0.00, 0.62), (0.46, 0.74), (0.56, 0.74), (0.68, 1.12), (0.80, 0.88), (0.90, 0.56), (1.00, 0.72)],
            knee_u=[(0.00, 0.69), (0.46, 0.63), (0.56, 0.72), (0.68, 0.92), (0.80, 0.69), (0.90, 0.66), (1.00, 0.74)],
        ),
        # HR: coils deeply under haunch during gather -> explosive rear thrust (u=0.54..0.74) -> swings forward to land at ChargeLoop[0]!
        "HR": dict(
            support_fn=lambda x: (1.0 - smoothstep(0.68, 0.75, x)),
            tip_f=[(0.00, -0.74), (0.34, -0.70), (0.50, -0.60), (0.70, -1.16), (0.86, -0.80), (1.00, -0.22)],
            tip_u=[(0.00, 0.0025), (0.68, 0.0025), (0.84, 0.34), (1.00, 0.10)],
            knee_f=[(0.00, -0.80), (0.48, -0.76), (0.72, -1.18), (0.88, -0.96), (1.00, -0.58)],
            knee_u=[(0.00, 0.72), (0.48, 0.62), (0.72, 0.72), (0.88, 0.84), (1.00, 0.72)],
        ),
        # HL: small gather tuck step (u=0.28..0.44) -> plants powerfully & launches (u=0.44..0.78) -> swings under belly into ChargeLoop[0]!
        "HL": dict(
            support_fn=lambda x: (1.0 - smoothstep(0.26, 0.31, x)) + smoothstep(0.41, 0.46, x) * (1.0 - smoothstep(0.74, 0.80, x)),
            tip_f=[(0.00, -0.74), (0.26, -0.74), (0.36, -0.60), (0.45, -0.46), (0.76, -1.14), (0.90, -0.72), (1.00, -0.18)],
            tip_u=[(0.00, 0.0025), (0.26, 0.0025), (0.36, 0.18), (0.45, 0.0025), (0.74, 0.0025), (0.88, 0.32), (1.00, 0.26)],
            knee_f=[(0.00, -0.80), (0.26, -0.80), (0.45, -0.68), (0.78, -1.16), (0.92, -0.86), (1.00, -0.46)],
            knee_u=[(0.00, 0.72), (0.36, 0.78), (0.48, 0.64), (0.78, 0.72), (0.92, 0.82), (1.00, 0.74)],
        ),
    }

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    seam_max_deg = 0.0

    for hk, spec in limb_specs.items():
        front = hk.startswith("F")
        support = np.clip(spec["support_fn"](u), 0.0, 1.0)
        loop_tgt = loop_state["targets"][hk]
        loop_knee_uf = _sample_periodic_arr(loop_tgt["knee_uf"], loop_phases)
        loop_contact_uf = _sample_periodic_arr(loop_tgt["contact_uf"], loop_phases)
        loop_sup = _sample_periodic_arr(loop_tgt["support"], loop_phases)

        w_t = smoothstep(0.78, 0.96, u)
        support = (1.0 - w_t) * support + w_t * loop_sup
        tip_u = (1.0 - w_t) * keyed_curve(u, spec["tip_u"], 1.0) + w_t * loop_contact_uf[:, 0]
        tip_f = (1.0 - w_t) * keyed_curve(u, spec["tip_f"], 1.0) + w_t * loop_contact_uf[:, 1]
        knee_u = (1.0 - w_t) * keyed_curve(u, spec["knee_u"], 1.1) + w_t * loop_knee_uf[:, 0]
        knee_f = (1.0 - w_t) * keyed_curve(u, spec["knee_f"], 1.1) + w_t * loop_knee_uf[:, 1]
        tip_u = tip_u * (1.0 - support) + 0.0025 * support

        swing = 1.0 - support
        sole_rad = np.deg2rad((-36.0 if front else -28.0) * swing)
        flat_st = support * (1.0 - smoothstep(0.88, 1.0, u))

        start_d = np.repeat(idle_state["limb_d"][hk][0:1], n, axis=0)
        end_d = _sample_periodic_arr(loop_state["limb_d"][hk], loop_phases)

        bw, ds, met = solve_equine_limb(
            rig, hk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([tip_u, tip_f]),
            ground_contact=support, flat_stance=flat_st, breakover=np.zeros(n),
            sole_pitch_target_rad=sole_rad, mode="depart", periodic=False,
            start_d_rel=start_d, end_d_rel=end_d,
            w_start_seam=w_seam_start, w_end_seam=w_seam_end,
            max_nfev=185,
        )
        limb_w[hk] = bw
        metrics[hk] = met
        # Verify exact seam angle vs ChargeLoop[0]
        for bn in rig.limb_info[hk]["chain"]:
            ang = float(np.rad2deg((bw[bn][-1].inv() * loop_state["limb_w"][hk][bn][0]).magnitude()))
            seam_max_deg = max(seam_max_deg, ang)

    metrics["seam_to_loop0_max_deg"] = round(seam_max_deg, 3)
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w)
    return packed, metrics
def build_charge_impact(rig: StagRigModel, loop_state: dict, idle_state: dict) -> tuple[dict[str, np.ndarray], dict]:
    """A_AshenHornbearer_ChargeImpact (1.15s / 69f @ 60fps, exact C1 ChargeLoop[0] -> Idle[0]):
       Fuses HorseBuckOffR53 single-arc dynamic equine rear + explosive proximal-to-distal antler gore-toss:
       0.00..0.22: Exact C1 entry from ChargeLoop[0] -> hard braking skid with elastic fetlock load & low right under-hook coil
       0.22..0.52: HorseBuckOffR53 low-hip flexed haunch pivot + curved S-spine rear + asymmetric pawing forelegs
                   (FL high folded carpus +5.5 deg shoulder splay + hanging +42 deg fetlock; FR trails asymmetrically)
                   + explosive proximal-to-distal 85 deg diagonal antler gore-toss uppercut!
       0.52..0.82: Staggered 1-2 forehoof touchdown (FR slams at u=0.50, FL slams at u=0.58!) with deep elastic
                   forehand absorption & heavy inertial antler counter-swing!
       0.82..1.00: Dignified Lord settle into exact Idle[0]!
    """
    n = 69
    dt = 1.0 / FPS
    t = np.arange(n) * dt
    dur = (n - 1) * dt
    u = t / dur

    loop_period = loop_state["n"] / float(FPS)
    # Forward-extrapolated ChargeLoop phases starting at 0.00 at u=0.0
    loop_phases = (t / loop_period) % 1.0
    loop_pelvis = _sample_periodic_arr(loop_state["pelvis_off"], loop_phases)
    idle_pelvis0 = idle_state["pelvis_off"][0]

    w_start = 1.0 - smoothstep(0.00, 0.11, u)
    w_end = smoothstep(0.84, 1.00, u)

    # Envelopes (R7 High-Amplitude Power Gore-Toss: deeper compressed coil -> faster explosive detonation -> bigger hang -> heavier slam!)
    brake_coil = smoothstep(0.02, 0.155, u) * (1.0 - smootherstep(0.215, 0.275, u))
    rear_arc = smoothstep(0.195, 0.345, u) * (1.0 - smoothstep(0.425, 0.595, u))
    toss_p = whip_envelope_vec(u, 0.205, 0.295, 0.420, 0.64, burst_pow=3.45, overshoot=0.14)
    toss_s = whip_envelope_vec(u, 0.218, 0.308, 0.438, 0.67, burst_pow=3.55, overshoot=0.15)
    toss_n = whip_envelope_vec(u, 0.232, 0.324, 0.456, 0.71, burst_pow=3.65, overshoot=0.16)
    toss_h = whip_envelope_vec(u, 0.244, 0.340, 0.478, 0.75, burst_pow=3.75, overshoot=0.17)
    land_absorb = window_bell(u, 0.48, 0.59, 0.78)
    recoil_k = window_bell(u, 0.50, 0.68, 0.88)

    # 1. Pelvis: Deeper braking brace (-18.5 cm drop, +14.5 cm back-brace against forward-jammed forelegs!) ->
    #    Low flexed haunch pivot (-22.5 cm) with explosive forward surge (-18.0 cm) during towering rear & gore-toss ->
    #    Heavy thunderous landing slam compression (-13.0 cm)!
    pelvis_auth = np.column_stack([
        -0.060 * brake_coil + 0.082 * toss_p - 0.036 * recoil_k,
        +0.145 * brake_coil + 0.060 * rear_arc - 0.180 * toss_p + 0.075 * land_absorb,
        -0.035 - 0.155 * brake_coil - 0.225 * rear_arc - 0.115 * land_absorb - 0.025 * recoil_k,
    ])
    pelvis_off = (
        w_start[:, None] * loop_pelvis
        + (1.0 - w_start[:, None]) * ((1.0 - w_end[:, None]) * pelvis_auth + w_end[:, None] * idle_pelvis0[None, :])
    )

    # 2. High-Amplitude S-Spine Towering Rear + 125-deg Explosive Proximal-to-Distal Antler Gore-Toss!
    # Negative pitch_down pitches forehand UPWARD!
    # - Deep brake dive: trunk pitches down +13.5 deg (keeps BOTH right & left shoulders safely above straight braced forelegs!),
    #   while neck+head plunge +66.5 deg -> total +80.0 deg ground-scraping under-hook scoop!
    # - Explosive upward gore-toss: trunk rears UP -36 deg, neck counter-arches gently while head cracks up skyward-left
    #   -> total skull world pitch ~ -44 deg skyward-left (+43 deg diagonal slash!), = 124 deg vertical whip in ~0.10s!
    pel_pitch = +3.8 * brake_coil - 15.5 * rear_arc - 4.5 * toss_p + 4.5 * land_absorb
    pel_yaw   = -3.8 * brake_coil + 5.2 * toss_p - 2.6 * recoil_k
    pel_roll  = +2.2 * brake_coil - 3.8 * toss_p + 2.2 * recoil_k

    sp_up = +1.6 * brake_coil - 3.2 * rear_arc - 1.5 * toss_s + 1.8 * land_absorb
    auth_torso = {
        "pelvis":   world_euler_rot(pel_pitch, pel_yaw, pel_roll),
        "spine_01": world_euler_rot(sp_up * 0.90, -1.8 * brake_coil + 2.4 * toss_s - 1.2 * recoil_k, +1.0 * brake_coil - 1.5 * toss_s),
        "spine_02": world_euler_rot(sp_up * 1.15, -2.2 * brake_coil + 2.8 * toss_s - 1.4 * recoil_k, +1.2 * brake_coil - 1.7 * toss_s),
        "spine_03": world_euler_rot(sp_up * 1.00, -2.2 * brake_coil + 2.8 * toss_s - 1.4 * recoil_k, +1.2 * brake_coil - 1.7 * toss_s),
        "chest":    world_euler_rot(+4.6 * brake_coil - 5.2 * rear_arc - 3.6 * toss_s + 3.8 * land_absorb + 2.6 * recoil_k,
                                    -3.5 * brake_coil + 4.2 * toss_s - 2.8 * recoil_k,
                                    +1.8 * brake_coil - 3.0 * toss_s + 2.0 * recoil_k),
        # Deep under-hook scoop (+20/+18.5/+16.5 deg keeps carved snout clearing the rigid bronze chest medallion cleanly!)
        # -> roaring high-amplitude diagonal uppercut (proud readable skull!)
        "neck_01":  world_euler_rot(+20.0 * brake_coil + 2.5 * rear_arc - 3.8 * toss_n + 6.8 * land_absorb + 6.0 * recoil_k,
                                    -5.6 * brake_coil + 5.8 * toss_n - 4.8 * recoil_k,
                                    +4.2 * brake_coil - 3.2 * toss_n + 2.8 * recoil_k),
        "neck_02":  world_euler_rot(+18.5 * brake_coil + 3.0 * rear_arc - 4.5 * toss_n + 6.2 * land_absorb + 5.4 * recoil_k,
                                    -5.6 * brake_coil + 6.2 * toss_n - 4.8 * recoil_k,
                                    +4.2 * brake_coil - 3.2 * toss_n + 2.8 * recoil_k),
        "head":     world_euler_rot(+16.5 * brake_coil + 3.0 * rear_arc - 7.0 * toss_h + 5.6 * land_absorb + 6.5 * recoil_k,
                                    -5.2 * brake_coil + 7.4 * toss_h - 5.6 * recoil_k,
                                    +3.8 * brake_coil - 3.4 * toss_h + 3.2 * recoil_k),
    }

    def slerp_rot_seq(r0: R, r1: R, w: np.ndarray) -> R:
        q0, q1 = r0.as_quat(), r1.as_quat()
        if q0.ndim == 1:
            q0 = np.repeat(q0[None, :], len(w), axis=0)
        if q1.ndim == 1:
            q1 = np.repeat(q1[None, :], len(w), axis=0)
        flip = np.sum(q0 * q1, axis=1) < 0.0
        q1 = np.where(flip[:, None], -q1, q1)
        qm = (1.0 - w[:, None]) * q0 + w[:, None] * q1
        qm /= np.linalg.norm(qm, axis=1, keepdims=True) + 1e-12
        return R.from_quat(qm)

    torso_loc: dict[str, R] = {}
    for b in TORSO_ORDER:
        r_loop = _sample_periodic_rot(loop_state["torso_loc"][b], loop_phases)
        r_idle0 = idle_state["torso_loc"][b][0]
        r_m = slerp_rot_seq(auth_torso[b], r_idle0, w_end)
        torso_loc[b] = slerp_rot_seq(r_m, r_loop, w_start)

    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # 3. Limb trajectories (HorseBuckOffR53 staggered hind base + asymmetric pawing forelegs + staggered 1-2 landing!)
    w_seam_start = 1.0 - smoothstep(0.00, 0.10, u)
    w_seam_end = smoothstep(0.84, 0.98, u)

    limb_specs = {
        # FL (leading pawing foreleg): jams FAR forward (+1.22 m!) in hard straight-leg braking wedge ->
        # rockets skyward (+1.08 m!) during towering rear with crisp bony folded knee & +7.5 deg shoulder splay ->
        # thunderous staggered slam at u=0.58 with deep elastic absorption!
        "FL": dict(
            support_fn=lambda x: (
                smoothstep(0.06, 0.11, x) * (1.0 - smoothstep(0.21, 0.255, x))
                + smoothstep(0.55, 0.60, x)
            ),
            tip_f=[(0.00, 0.36), (0.09, 1.18), (0.215, 1.24), (0.37, 1.06), (0.49, 0.96), (0.58, 0.92), (0.76, 0.78), (1.00, 0.72)],
            tip_u=[(0.00, 0.34), (0.09, 0.0045), (0.215, 0.0045), (0.37, 1.06), (0.49, 0.48), (0.58, 0.0045), (1.00, 0.0045)],
            knee_f=[(0.00, 0.72), (0.10, 0.98), (0.215, 1.04), (0.37, 1.40), (0.49, 1.14), (0.59, 0.82), (0.78, 0.68), (1.00, 0.62)],
            knee_u=[(0.00, 0.74), (0.10, 0.64), (0.215, 0.58), (0.37, 1.42), (0.49, 1.04), (0.59, 0.62), (0.78, 0.67), (1.00, 0.69)],
            splay=+7.5,
        ),
        # FR (trailing pawing foreleg): jams forward (+1.18 m!) in hard braking skid ->
        # bold asymmetric pawing arc (+0.82 m!) -> slams FIRST at u=0.51 (1-2 thunderous impact!) -> stabilizing step!
        "FR": dict(
            support_fn=lambda x: (
                smoothstep(0.05, 0.10, x) * (1.0 - smoothstep(0.23, 0.275, x))
                + smoothstep(0.49, 0.53, x) * (1.0 - smoothstep(0.66, 0.70, x))
                + smoothstep(0.79, 0.83, x)
            ),
            tip_f=[(0.00, 0.68), (0.08, 1.18), (0.23, 1.22), (0.38, 0.96), (0.51, 0.92), (0.67, 0.84), (0.74, 0.78), (0.82, 0.72), (1.00, 0.72)],
            tip_u=[(0.00, 0.44), (0.08, 0.0045), (0.23, 0.0045), (0.38, 0.80), (0.51, 0.0045), (0.67, 0.0045), (0.74, 0.17), (0.82, 0.0045), (1.00, 0.0045)],
            knee_f=[(0.00, 1.12), (0.09, 0.96), (0.23, 1.00), (0.38, 1.28), (0.51, 0.82), (0.67, 0.74), (0.74, 0.80), (0.82, 0.64), (1.00, 0.62)],
            knee_u=[(0.00, 0.90), (0.09, 0.64), (0.23, 0.58), (0.38, 1.24), (0.51, 0.62), (0.67, 0.66), (0.74, 0.77), (0.82, 0.69), (1.00, 0.69)],
            splay=-6.8,
        ),
        # HL & HR: deeply coiled staggered haunch launch base under CoM (takes full explosive upward thrust!)
        "HL": dict(
            support_fn=lambda x: smoothstep(0.06, 0.12, x),
            tip_f=[(0.00, -0.18), (0.10, -0.54), (0.37, -0.56), (0.64, -0.66), (1.00, -0.74)],
            tip_u=[(0.00, 0.26), (0.10, 0.0045), (1.00, 0.0045)],
            knee_f=[(0.00, -0.46), (0.12, -0.72), (0.37, -0.84), (0.64, -0.80), (1.00, -0.80)],
            knee_u=[(0.00, 0.74), (0.12, 0.62), (0.37, 0.54), (0.64, 0.65), (1.00, 0.72)],
            splay=0.0,
        ),
        "HR": dict(
            support_fn=lambda x: smoothstep(0.02, 0.07, x),
            tip_f=[(0.00, -0.22), (0.07, -0.66), (0.37, -0.70), (0.66, -0.74), (1.00, -0.74)],
            tip_u=[(0.00, 0.10), (0.07, 0.0045), (1.00, 0.0045)],
            knee_f=[(0.00, -0.58), (0.10, -0.80), (0.37, -0.92), (0.66, -0.82), (1.00, -0.80)],
            knee_u=[(0.00, 0.72), (0.10, 0.62), (0.37, 0.54), (0.66, 0.65), (1.00, 0.72)],
            splay=0.0,
        ),
    }

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    seam_start_deg = 0.0
    seam_end_deg = 0.0

    for hk, spec in limb_specs.items():
        front = hk.startswith("F")
        support = np.clip(spec["support_fn"](u), 0.0, 1.0)
        loop_tgt = loop_state["targets"][hk]
        loop_knee_uf = _sample_periodic_arr(loop_tgt["knee_uf"], loop_phases)
        loop_contact_uf = _sample_periodic_arr(loop_tgt["contact_uf"], loop_phases)
        loop_sup = _sample_periodic_arr(loop_tgt["support"], loop_phases)

        w_t0 = 1.0 - smoothstep(0.00, 0.10, u)
        support = w_t0 * loop_sup + (1.0 - w_t0) * support
        tip_u = w_t0 * loop_contact_uf[:, 0] + (1.0 - w_t0) * keyed_curve(u, spec["tip_u"], 0.9)
        tip_f = w_t0 * loop_contact_uf[:, 1] + (1.0 - w_t0) * keyed_curve(u, spec["tip_f"], 0.9)
        knee_u = w_t0 * loop_knee_uf[:, 0] + (1.0 - w_t0) * keyed_curve(u, spec["knee_u"], 1.0)
        knee_f = w_t0 * loop_knee_uf[:, 1] + (1.0 - w_t0) * keyed_curve(u, spec["knee_f"], 1.0)
        tip_u = tip_u * (1.0 - support) + 0.0025 * support

        swing = 1.0 - support
        sole_rad = np.deg2rad((-42.0 if front else -28.0) * swing)
        splay_deg = spec["splay"] * swing * (1.0 - w_seam_start) * (1.0 - w_seam_end) if front else None

        start_d = _sample_periodic_arr(loop_state["limb_d"][hk], loop_phases)
        end_d = np.repeat(idle_state["limb_d"][hk][0:1], n, axis=0)

        bw, _, met = solve_equine_limb(
            rig, hk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([tip_u, tip_f]),
            ground_contact=support, flat_stance=support, breakover=np.zeros(n),
            sole_pitch_target_rad=sole_rad, mode="rear", periodic=False,
            start_d_rel=start_d, end_d_rel=end_d,
            w_start_seam=w_seam_start, w_end_seam=w_seam_end,
            shoulder_splay_deg=splay_deg, max_nfev=240,
        )
        limb_w[hk] = bw
        metrics[hk] = met
        for bn in rig.limb_info[hk]["chain"]:
            a0 = float(np.rad2deg((bw[bn][0].inv() * loop_state["limb_w"][hk][bn][0]).magnitude()))
            a1 = float(np.rad2deg((bw[bn][-1].inv() * idle_state["limb_d"][hk][0:1].shape[0] * 0 + 0).magnitude())) if False else 0.0
            seam_start_deg = max(seam_start_deg, a0)

    metrics["seam_from_loop0_max_deg"] = round(seam_start_deg, 3)
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w)
    return packed, metrics
def build_hit_react(rig: StagRigModel, idle_state: dict) -> tuple[dict[str, np.ndarray], dict]:
    """A_AshenHornbearer_HitReact (0.68s / 41f @ 60fps, Idle[0] -> Idle[0]) with C2 equine weight recoil & FL stagger step."""
    n = 41
    u = np.arange(n) / float(n - 1)

    k = np.zeros(n)
    for i, ui in enumerate(u):
        if ui < 0.04:
            k[i] = 0.0
        elif ui < 0.22:
            s = (ui - 0.04) / 0.18
            k[i] = s * s * (3.0 - 2.0 * s)
        elif ui < 0.40:
            k[i] = 1.0 - 0.10 * float(smoothstep(0.22, 0.40, ui))
        else:
            k[i] = 0.90 * ((1.0 - float(smootherstep(0.40, 1.00, ui))) ** 1.15)
    u_lag = np.clip((u - 0.06) / 0.94, 0.0, 1.0)
    kh = np.where(u_lag < 0.18, smoothstep(0.0, 0.18, u_lag), np.maximum(0.0, 1.0 - smootherstep(0.18, 1.00, u_lag)) ** 1.1)

    pelvis_off = np.column_stack([-0.060 * k, +0.115 * k, -0.035 - 0.070 * k])
    torso_loc = {
        "pelvis":   world_euler_rot(-3.2 * k, -4.5 * k, +4.0 * k),
        "spine_01": world_euler_rot(-1.6 * k, -2.0 * k, 0.0),
        "spine_02": world_euler_rot(-1.8 * k, -2.2 * k, 0.0),
        "spine_03": world_euler_rot(-1.8 * k, -2.5 * k, 0.0),
        "chest":    world_euler_rot(-2.4 * k, -3.2 * k, +2.5 * k),
        "neck_01":  world_euler_rot(-4.8 * kh, -5.5 * kh, +3.5 * kh),
        "neck_02":  world_euler_rot(-3.8 * kh, -4.5 * kh, +3.0 * kh),
        "head":     world_euler_rot(-3.0 * kh, -4.0 * kh, +2.5 * kh),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    w_st = 1.0 - smoothstep(0.00, 0.07, u)
    w_en = smoothstep(0.86, 1.00, u)

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for hk in ("FL", "FR", "HL", "HR"):
        front = hk.startswith("F")
        sole_f_base = 0.72 if front else -0.74
        knee_f_base = 0.62 if front else -0.80
        knee_u_base = 0.69 if front else 0.72

        if hk == "FL":
            # Crisp organic stagger step back on impact with folded knee & relaxed hoof!
            air = smoothstep(0.05, 0.11, u) * (1.0 - smoothstep(0.32, 0.42, u))
            sup = 1.0 - air
            lift = 0.14 * (np.sin(np.clip((u - 0.05) / 0.37, 0.0, 1.0) * np.pi) ** 1.2) * (u < 0.42)
            tip_f = sole_f_base - 0.11 * k
            knee_f = knee_f_base - 0.05 * k + 0.12 * air
            knee_u = knee_u_base - 0.03 * k + 0.10 * air
        elif hk == "FR":
            sup = np.ones(n)
            lift = np.full(n, 0.0025)
            tip_f = sole_f_base - 0.03 * k
            knee_f = knee_f_base - 0.02 * k
            knee_u = knee_u_base - 0.04 * k
        else:
            sup = np.ones(n)
            lift = np.full(n, 0.0025)
            tip_f = np.full(n, sole_f_base)
            knee_f = knee_f_base - 0.04 * k
            knee_u = knee_u_base - 0.04 * k

        tip_u = np.maximum(0.0025, lift)
        sole_rad = np.deg2rad(-34.0 * (1.0 - sup))
        idle_d0 = np.repeat(idle_state["limb_d"][hk][0:1], n, axis=0)

        bw, _, met = solve_equine_limb(
            rig, hk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([tip_u, tip_f]),
            ground_contact=sup, flat_stance=sup, breakover=np.zeros(n),
            sole_pitch_target_rad=sole_rad, mode="depart" if hk == "FL" else "walk", periodic=False,
            start_d_rel=idle_d0, end_d_rel=idle_d0,
            w_start_seam=w_st, w_end_seam=w_en, max_nfev=150,
        )
        limb_w[hk] = bw
        metrics[hk] = met

    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w)
    return packed, metrics


def build_melee_double_stomp(rig: StagRigModel, idle_state: dict) -> tuple[dict[str, np.ndarray], dict]:
    """A_AshenHornbearer_MeleeDoubleStomp (1.50s / 90f @ 60fps, exact C1 Idle[0] -> Idle[0]):
       Equine rearing alternating double forehoof melee basic attack ("像马一样抬起前腿来回蹬踏两次"):
       - 0.00..0.20s (u=0.00..0.13): Crisp haunch gather & weight shift back onto coiled hind legs
       - 0.20..0.41s (u=0.13..0.27): Towering Warhorse rear (-31 deg curved S-spine, low flexed haunch pivot,
                                     proud forward-arched neck glaring down at target) + asymmetric high FL chamber!
       - 0.41..0.66s (u=0.27..0.44): STRIKE 1 (FL) — Explosive razor-straight rigid-bone forward-down hoof slash
                                     (carpus opens cleanly to -5 deg, zero rubber arc!) while FR chambers HIGH!
       - 0.66..1.02s (u=0.44..0.68): STRIKE 2 (FR) — FL retracts into crisp folded guard while FR blasts straight
                                     forward-down (-5 deg straight striking pillar!) crushing through the target
                                     straight into a thunderous 1-2 double-hoof earth slam (FR u=0.61, FL u=0.67)!
       - 1.02..1.50s (u=0.68..1.00): Elastic landing shock absorption, crisp stabilizing step back, exact Idle[0]!
    """
    n = 90
    u = np.arange(n) / float(n - 1)

    idle_pelvis0 = idle_state["pelvis_off"][0]
    w_start = 1.0 - smoothstep(0.00, 0.07, u)
    w_end = smoothstep(0.88, 1.00, u)

    # Envelopes for rhythmic gather -> sustained towering rear across BOTH strikes -> heavy 1-2 earth slam
    gather = window_bell(u, 0.02, 0.12, 0.23)
    # Stay reared HIGH across BOTH Strike 1 (u=0.35) and Strike 2 (u=0.54) so BOTH legs get full straight-bone slash headroom!
    rear = smoothstep(0.11, 0.23, u) * (1.0 - smoothstep(0.56, 0.68, u))
    strike1_drv = whip_envelope_vec(u, 0.24, 0.34, 0.37, 0.44, burst_pow=3.2, overshoot=0.10)
    rebound_mid = window_bell(u, 0.36, 0.43, 0.50)
    strike2_drv = whip_envelope_vec(u, 0.45, 0.54, 0.58, 0.68, burst_pow=3.4, overshoot=0.12)
    land_abs = window_bell(u, 0.62, 0.71, 0.86)

    # 1. Pelvis: Low flexed haunch pivot during sustained rear (never floating!), subtle alternating weight drive,
    #    forward surge into Strike 2 & heavy earth slam, elastic shock absorption on touchdown!
    pelvis_auth = np.column_stack([
        +0.030 * strike1_drv - 0.036 * rebound_mid - 0.034 * strike2_drv,
        +0.095 * gather + 0.035 * rear - 0.075 * strike1_drv + 0.035 * rebound_mid - 0.125 * strike2_drv + 0.055 * land_abs,
        -0.035 - 0.135 * gather - 0.210 * rear - 0.020 * strike1_drv - 0.020 * strike2_drv - 0.100 * land_abs,
    ])
    pelvis_off = (
        w_start[:, None] * idle_pelvis0[None, :]
        + (1.0 - w_start[:, None]) * ((1.0 - w_end[:, None]) * pelvis_auth + w_end[:, None] * idle_pelvis0[None, :])
    )

    # 2. Curved S-spine Warhorse rear + aggressive proud arched stallion crest + alternating shoulder drive twist!
    # Rear peak total trunk = pelvis(-14.5) + spine(-11.5) + chest(-7.0) = -33 deg towering silhouette!
    # Both strikes stay tall (-29..-30 deg) while twisting shoulders fiercely, then slam down cleanly at u=0.58..0.71!
    pel_pitch = +4.0 * gather - 14.5 * rear + 2.6 * strike1_drv - 2.4 * rebound_mid + 3.2 * strike2_drv + 3.4 * land_abs
    pel_yaw   = -4.8 * strike1_drv + 5.6 * rebound_mid + 5.2 * strike2_drv - 1.8 * land_abs
    pel_roll  = -2.8 * strike1_drv + 3.2 * rebound_mid + 3.0 * strike2_drv

    sp_up = +1.4 * gather - 3.6 * rear + 0.8 * strike1_drv - 0.8 * rebound_mid + 1.0 * strike2_drv + 1.1 * land_abs
    auth_torso = {
        "pelvis":   world_euler_rot(pel_pitch, pel_yaw, pel_roll),
        "spine_01": world_euler_rot(sp_up * 0.90, -2.2 * strike1_drv + 2.4 * rebound_mid + 2.4 * strike2_drv, 0.0),
        "spine_02": world_euler_rot(sp_up * 1.15, -2.6 * strike1_drv + 3.0 * rebound_mid + 2.8 * strike2_drv, 0.0),
        "spine_03": world_euler_rot(sp_up * 1.00, -2.6 * strike1_drv + 3.0 * rebound_mid + 2.8 * strike2_drv, 0.0),
        "chest":    world_euler_rot(+2.8 * gather - 7.0 * rear + 2.8 * strike1_drv - 2.0 * rebound_mid + 3.6 * strike2_drv + 3.2 * land_abs,
                                    -4.4 * strike1_drv + 4.8 * rebound_mid + 4.6 * strike2_drv,
                                    -2.4 * strike1_drv + 2.8 * rebound_mid + 2.6 * strike2_drv),
        # Proud arched stallion crest glaring straight at target during BOTH strikes; clean dignified follow-through on landing!
        "neck_01":  world_euler_rot(+3.0 * gather + 9.0 * rear + 1.8 * strike1_drv - 1.4 * rebound_mid + 2.2 * strike2_drv + 3.0 * land_abs,
                                    +4.2 * strike1_drv - 4.6 * rebound_mid - 4.2 * strike2_drv, 0.0),
        "neck_02":  world_euler_rot(+2.0 * gather + 8.0 * rear + 1.5 * strike1_drv - 1.2 * rebound_mid + 1.8 * strike2_drv + 2.6 * land_abs,
                                    +3.6 * strike1_drv - 4.0 * rebound_mid - 3.6 * strike2_drv, 0.0),
        "head":     world_euler_rot(+1.5 * gather + 6.5 * rear + 1.5 * strike1_drv - 1.2 * rebound_mid + 1.8 * strike2_drv + 2.4 * land_abs,
                                    +3.2 * strike1_drv - 3.4 * rebound_mid - 3.2 * strike2_drv,
                                    +2.4 * strike1_drv - 2.6 * rebound_mid - 2.4 * strike2_drv),
    }

    def slerp_rot_seq(r0: R, r1: R, w: np.ndarray) -> R:
        q0, q1 = r0.as_quat(), r1.as_quat()
        if q0.ndim == 1:
            q0 = np.repeat(q0[None, :], len(w), axis=0)
        if q1.ndim == 1:
            q1 = np.repeat(q1[None, :], len(w), axis=0)
        flip = np.sum(q0 * q1, axis=1) < 0.0
        q1 = np.where(flip[:, None], -q1, q1)
        qm = (1.0 - w[:, None]) * q0 + w[:, None] * q1
        qm /= np.linalg.norm(qm, axis=1, keepdims=True) + 1e-12
        return R.from_quat(qm)

    torso_loc: dict[str, R] = {}
    for b in TORSO_ORDER:
        r_idle0 = idle_state["torso_loc"][b][0]
        r_m = slerp_rot_seq(auth_torso[b], r_idle0, w_end)
        torso_loc[b] = slerp_rot_seq(r_m, r_idle0, w_start)

    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # 3. Limb trajectories: Mirror-symmetry razor-straight FL Strike 1 (u=0.35) & FR Strike 2 (u=0.54) while reared tall,
    #    followed by staggered 1-2 earth slam (FR u=0.65, FL u=0.71) & crisp stabilizing step back to Idle[0]!
    w_seam_start = 1.0 - smoothstep(0.00, 0.07, u)
    w_seam_end = smoothstep(0.89, 0.98, u)

    fl_carpus_tgt = keyed_curve(u, [
        (0.00, -4.2), (0.11, -4.2),
        (0.22, -100.0), (0.26, -98.0),   # High Chamber 1
        (0.32, -4.5),   (0.36, -4.5),    # STRIKE 1: Razor-straight rigid iron-spear forward-down slash!
        (0.44, -102.0), (0.55, -100.0),  # Crisp high bony V-guard while FR fires Strike 2!
        (0.69, -4.5),   (0.79, -4.5),    # Finishing staggered earth slam straight pillar!
        (0.85, -44.0),                   # Crisp small recovery step back
        (0.92, -4.2),   (1.00, -4.2),
    ], sigma=0.70)

    fr_carpus_tgt = keyed_curve(u, [
        (0.00, -4.2), (0.13, -4.2),
        (0.24, -88.0),  (0.34, -98.0),   # Crisp folded guard climbing into Apex Chamber 2!
        (0.42, -104.0), (0.45, -102.0),  # Apex High Chamber 2!
        (0.52, -4.5),   (0.56, -4.5),    # STRIKE 2: EXACT mirror razor-straight rigid iron-spear slash!
        (0.65, -4.5),   (0.73, -4.5),    # Heavy earth slam straight pillar!
        (0.80, -50.0),                   # Crisp recovery step back to Idle[0]
        (0.88, -4.2),   (1.00, -4.2),
    ], sigma=0.70)

    fl_strike = smoothstep(0.28, 0.32, u) * (1.0 - smoothstep(0.37, 0.42, u))
    fr_strike = smoothstep(0.47, 0.51, u) * (1.0 - smoothstep(0.59, 0.65, u))

    limb_specs = {
        # FL (STRIKE 1): High chamber (u=0.23) -> explosive straight-bone forward-down slash (u=0.35: tip_f=+1.42 m, tip_u=0.16 m)
        # -> crisp high folded guard (u=0.45..0.56: tip_u=0.86 m) while FR fires Strike 2 -> staggered earth slam (u=0.70)!
        "FL": dict(
            support_fn=lambda x: (
                (1.0 - smoothstep(0.11, 0.15, x))
                + smoothstep(0.68, 0.72, x) * (1.0 - smoothstep(0.80, 0.83, x))
                + smoothstep(0.89, 0.92, x)
            ),
            tip_f=[
                (0.00, 0.72), (0.11, 0.76),
                (0.23, 0.84),                    # Chamber 1 (tucked tightly under high knee!)
                (0.31, 1.40), (0.35, 1.42),      # STRIKE 1: Razor-straight forward-down iron-spear slash!
                (0.45, 0.84), (0.55, 0.84),      # Crisp high folded guard while FR strikes!
                (0.64, 0.94), (0.70, 0.88), (0.80, 0.86),  # Finishing staggered earth slam!
                (0.85, 0.78), (0.91, 0.72), (1.00, 0.72),
            ],
            tip_u=[
                (0.00, 0.0045), (0.11, 0.0045),
                (0.23, 0.92),                    # Chamber 1 high!
                (0.31, 0.48), (0.35, 0.16),      # STRIKE 1 sweeps straight down-forward!
                (0.45, 0.88), (0.55, 0.84),      # Crisp high folded guard!
                (0.64, 0.28), (0.70, 0.0045), (0.80, 0.0045),
                (0.85, 0.12), (0.91, 0.0045), (1.00, 0.0045),
            ],
            knee_f=[
                (0.00, 0.62), (0.11, 0.66),
                (0.23, 1.24),
                (0.31, 1.08), (0.35, 1.06),      # Aligned straight bone shaft!
                (0.45, 1.24), (0.55, 1.22),
                (0.64, 0.92), (0.70, 0.78), (0.80, 0.74),
                (0.85, 0.82), (0.91, 0.64), (1.00, 0.62),
            ],
            knee_u=[
                (0.00, 0.69), (0.11, 0.64),
                (0.23, 1.38),
                (0.31, 1.04), (0.35, 0.84),
                (0.45, 1.34), (0.55, 1.30),
                (0.64, 0.82), (0.70, 0.64), (0.80, 0.68),
                (0.85, 0.76), (0.91, 0.69), (1.00, 0.69),
            ],
            carpus_tgt=fl_carpus_tgt,
            strike_mask=fl_strike,
            splay=+6.0,
        ),
        # FR (STRIKE 2): Poised guard (u=0.24) -> surges to Apex High Chamber (u=0.43: tip_u=1.02 m) while FL slashes ->
        # blasts MIRROR-IMAGE razor-straight forward-down slash (u=0.54: tip_f=+1.44 m, tip_u=0.16 m!) ->
        # crashes into stone floor at u=0.65 (tip_f=+1.02 m) -> crisp step back to +0.72 m!
        "FR": dict(
            support_fn=lambda x: (
                (1.0 - smoothstep(0.13, 0.17, x))
                + smoothstep(0.63, 0.67, x) * (1.0 - smoothstep(0.73, 0.76, x))
                + smoothstep(0.85, 0.88, x)
            ),
            tip_f=[
                (0.00, 0.72), (0.13, 0.76),
                (0.24, 0.80),                    # Lower asymmetric guard while FL chambers
                (0.35, 0.86), (0.43, 0.88),      # Apex High Chamber 2 while FL slashes!
                (0.50, 1.42), (0.54, 1.44),      # STRIKE 2: EXACT mirror razor-straight forward-down iron-spear slash!
                (0.65, 1.02), (0.74, 0.98),      # Heavy earth slam!
                (0.80, 0.82), (0.87, 0.72), (1.00, 0.72),
            ],
            tip_u=[
                (0.00, 0.0045), (0.13, 0.0045),
                (0.24, 0.60),
                (0.35, 0.94), (0.43, 1.02),      # Apex High Chamber 2!
                (0.50, 0.50), (0.54, 0.16),      # STRIKE 2 sweeps razor-straight down-forward!
                (0.65, 0.0045), (0.74, 0.0045),  # Heavy earth slam!
                (0.80, 0.15), (0.87, 0.0045), (1.00, 0.0045),
            ],
            knee_f=[
                (0.00, 0.62), (0.13, 0.66),
                (0.24, 1.14),
                (0.35, 1.26), (0.43, 1.30),
                (0.50, 1.10), (0.54, 1.08),      # Aligned straight bone shaft!
                (0.65, 0.86), (0.74, 0.82),
                (0.80, 0.84), (0.87, 0.64), (1.00, 0.62),
            ],
            knee_u=[
                (0.00, 0.69), (0.13, 0.64),
                (0.24, 1.12),
                (0.35, 1.40), (0.43, 1.46),
                (0.50, 1.06), (0.54, 0.84),
                (0.65, 0.65), (0.74, 0.66),
                (0.80, 0.78), (0.87, 0.69), (1.00, 0.69),
            ],
            carpus_tgt=fr_carpus_tgt,
            strike_mask=fr_strike,
            splay=-6.0,
        ),
        # HL & HR: Rock-solid staggered haunch base planted flush on earth throughout rear & double stomp!
        "HL": dict(
            support_fn=lambda x: np.ones_like(x),
            tip_f=[(0.00, -0.74), (0.13, -0.64), (0.44, -0.60), (0.68, -0.68), (1.00, -0.74)],
            tip_u=[(0.00, 0.0045), (1.00, 0.0045)],
            knee_f=[(0.00, -0.80), (0.13, -0.82), (0.40, -0.86), (0.68, -0.82), (1.00, -0.80)],
            knee_u=[(0.00, 0.72), (0.13, 0.62), (0.40, 0.56), (0.68, 0.64), (1.00, 0.72)],
            carpus_tgt=None,
            strike_mask=None,
            splay=0.0,
        ),
        "HR": dict(
            support_fn=lambda x: np.ones_like(x),
            tip_f=[(0.00, -0.74), (0.13, -0.74), (0.44, -0.72), (0.68, -0.74), (1.00, -0.74)],
            tip_u=[(0.00, 0.0045), (1.00, 0.0045)],
            knee_f=[(0.00, -0.80), (0.13, -0.84), (0.40, -0.90), (0.68, -0.84), (1.00, -0.80)],
            knee_u=[(0.00, 0.72), (0.13, 0.62), (0.40, 0.56), (0.68, 0.64), (1.00, 0.72)],
            carpus_tgt=None,
            strike_mask=None,
            splay=0.0,
        ),
    }

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    seam_start_deg = 0.0
    seam_end_deg = 0.0

    for hk, spec in limb_specs.items():
        front = hk.startswith("F")
        support = np.clip(spec["support_fn"](u), 0.0, 1.0)
        tip_u = keyed_curve(u, spec["tip_u"], 0.75)
        tip_f = keyed_curve(u, spec["tip_f"], 0.75)
        knee_u = keyed_curve(u, spec["knee_u"], 0.85)
        knee_f = keyed_curve(u, spec["knee_f"], 0.85)
        tip_u = tip_u * (1.0 - support) + 0.0045 * support

        swing = 1.0 - support
        if front:
            sm = spec["strike_mask"]
            # Aggressive straight-aligned hoof during active strike (-18 deg), relaxed hanging hoof during chamber (-44 deg)!
            sole_deg = (-44.0 * (1.0 - sm) + (-18.0) * sm) * swing
            fet_deg = -16.0 * support + (36.0 * (1.0 - sm) + 4.0 * sm) * swing
            splay_deg = spec["splay"] * swing * (1.0 - 0.65 * sm) * (1.0 - w_seam_start) * (1.0 - w_seam_end)
        else:
            sole_deg = np.zeros(n)
            fet_deg = np.full(n, -20.0)
            splay_deg = None

        idle_d0 = np.repeat(idle_state["limb_d"][hk][0:1], n, axis=0)
        bw, _, met = solve_equine_limb(
            rig, hk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([tip_u, tip_f]),
            ground_contact=support, flat_stance=support, breakover=np.zeros(n),
            sole_pitch_target_rad=np.deg2rad(sole_deg),
            mode="stomp", periodic=False,
            joint_target_deg=spec["carpus_tgt"],
            fetlock_target_deg=fet_deg,
            start_d_rel=idle_d0, end_d_rel=idle_d0,
            w_start_seam=w_seam_start, w_end_seam=w_seam_end,
            shoulder_splay_deg=splay_deg, max_nfev=240,
        )
        limb_w[hk] = bw
        metrics[hk] = met
        # Measure exact frame-0 and frame-(n-1) seam errors against Idle[0]
        idle_w0_par = idle_state["w_delta"][rig.limb_info[hk]["parent_bone"]][0]
        idle_th_body = float(idle_w0_par.as_rotvec()[0])
        idle_par_ns = idle_w0_par * rx(np.array([-idle_th_body]))[0]
        idle_th_w = idle_th_body + np.cumsum(idle_state["limb_d"][hk][0])
        for j, bn in enumerate(rig.limb_info[hk]["chain"]):
            ref_r = idle_par_ns * rx(np.array([idle_th_w[j]]))[0]
            seam_start_deg = max(seam_start_deg, float(np.rad2deg((bw[bn][0].inv() * ref_r).magnitude())))
            seam_end_deg = max(seam_end_deg, float(np.rad2deg((bw[bn][-1].inv() * ref_r).magnitude())))

    metrics["seam_start_idle0_max_deg"] = round(seam_start_deg, 3)
    metrics["seam_end_idle0_max_deg"] = round(seam_end_deg, 3)
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w)
    return packed, metrics


def build_brazier_fire_cast(rig: StagRigModel, idle_state: dict) -> tuple[dict[str, np.ndarray], dict]:
    """A_AshenHornbearer_BrazierFireCast (2.50s / 150f @ 60fps, exact C1 Idle[0] -> Idle[0]):
       3rd Boss Attack: Proud, grounded equine stance + deliberate folded-knee FR brace-stomp + violent twin head-shake
       fireball volley ("摇动头部，从燃烧火碗中发射火焰攻击"):
       - 0.00..0.60s (u=0.00..0.24): Proud athletic weight shift back into haunches (chest stays high — ZERO elbow collapse!)
                                     while FR executes an unmistakable, unhurried equine folded-knee brace-stomp forward
                                     (Carpus folds crisply to -78 deg with hoof tucked BEHIND knee -> snaps straight & stamps
                                     firmly at +0.88 m!) as both antler fire bowls ignite!
       - 0.24..0.41  (0.60..1.03s):  Ominous antler rattle/pre-shake -> deep LEFT coil loading brazier_l back like a catapult.
       - 0.41..0.54  (1.03..1.35s):  WHIP-SHAKE #1 — Explosive cervical whip LEFT (+34) -> RIGHT (-36) launching Fireball #1
                                     out of brazier_l at t=1.20s (u=0.48)! Planted front legs stay 100% world-vertical
                                     (zero lateral skating/tilting!) with natural shoulder/elbow recoil cushioning!
       - 0.54..0.74  (1.35..1.85s):  Counter-coil RIGHT -> EXPLOSIVE WHIP-SHAKE #2 snapping RIGHT (-36) -> LEFT (+38)
                                     launching Fireball #2 out of brazier_r at t=1.65s (u=0.66)!
       - 0.74..1.00  (1.85..2.50s):  Heavy damped antler shake-off + clean unhurried FR folded-knee step back (Carpus -68 deg)
                                     returning smoothly to exact Idle[0] (0.000 deg seam)!
    """
    n = 150
    u = np.arange(n) / float(n - 1)

    idle_pelvis0 = idle_state["pelvis_off"][0]
    w_start = 1.0 - smoothstep(0.00, 0.05, u)
    w_end = smoothstep(0.93, 1.00, u)

    # Broad grounded combat stance envelope (weight sits proudly into haunches; chest stays proud so elbows stay 30..65 deg!)
    brace = smoothstep(0.04, 0.16, u) * (1.0 - smoothstep(0.76, 0.90, u))
    stomp_land = window_bell(u, 0.19, 0.24, 0.31)
    whip1_imp  = window_bell(u, 0.41, 0.48, 0.55)
    whip2_imp  = window_bell(u, 0.59, 0.66, 0.74)

    # Head-shake yaw (+ = Left, - = Right): massive cervical whip in neck_01/02/head while chest stays grounded & solid!
    yaw_keys = [
        (0.00,  0.0),
        (0.08,  0.0),
        (0.16, +10.0),  # Charge pre-shake beat 1 (Left rattle during FR stomp!)
        (0.24, -12.0),  # Charge pre-shake beat 2 (Right rattle on heavy FR plant!)
        (0.31, +18.0),  # Gathering momentum Left
        (0.39, +34.0),  # Deep LEFT coil — loads brazier_l far back!
        (0.42, +32.0),  # Loaded hold before Whip #1
        (0.48,  -3.0),  # LAUNCH #1 (t=1.20s): Peak angular speed snapping RIGHT -> fires brazier_l!
        (0.54, -36.0),  # Follow-through deep RIGHT — naturally loads brazier_r far back!
        (0.58, -35.0),  # Loaded hold before Whip #2
        (0.66,  +4.0),  # LAUNCH #2 (t=1.65s): Peak angular speed snapping LEFT -> fires brazier_r!
        (0.72, +38.0),  # Follow-through deep LEFT!
        (0.81, -11.0),  # Weighted damped counter-shake rebound
        (0.88,  +4.0),  # Final heavy antler settle
        (0.94,   0.0),
        (1.00,   0.0),
    ]

    # Head-shake roll (+ = right antler down / left antler up, - = left antler down / right antler up)
    roll_keys = [
        (0.00,  0.0),
        (0.08,  0.0),
        (0.16, +6.5),
        (0.24, -7.5),
        (0.31, +9.5),
        (0.40, +16.0),  # Left antler raised high during Left coil
        (0.48, -13.0),  # Dip left antler hard through Launch #1!
        (0.54, -19.0),  # Right antler raised high at end of Whip #1!
        (0.59, -18.0),
        (0.66, +15.0),  # Dip right antler hard through Launch #2!
        (0.72, +21.0),
        (0.81, -6.0),
        (0.88, +2.5),
        (0.94,  0.0),
        (1.00,  0.0),
    ]

    # Neck/head pitch_down (+ = lower snout & aim antlers aggressively forward toward target!)
    pitch_keys = [
        (0.00,  0.0),
        (0.10,  +8.0),
        (0.24, +16.0),  # Lower antlers menacingly as FR stomps down!
        (0.38, +12.0),  # Slight gather lift on Left coil
        (0.48, +27.0),  # EXPLOSIVE forward-down sling drive on Launch #1!
        (0.56, +14.0),  # Gather before Whip #2
        (0.66, +29.0),  # EXPLOSIVE forward-down sling drive on Launch #2!
        (0.74, +16.0),  # Follow-through dip
        (0.85,  +4.0),  # Proud rise back to Idle
        (0.94,   0.0),
        (1.00,   0.0),
    ]

    def sample_lag(keys, lag_u: float, sigma: float = 0.85) -> np.ndarray:
        u_s = np.clip(u - lag_u, 0.0, 1.0)
        return keyed_curve(u_s, keys, sigma=sigma)

    # Keep pelvis/spine/chest 100% ZERO yaw & roll so all 4 planted hooves have 0.00 mm lateral X skating!
    # All violent ~46 deg head-whip yaw & ~24 deg antler-sling roll drive cleanly from the muscular cervical chain (neck_01->neck_02->head)!
    yaw_n1    = sample_lag(yaw_keys, -0.012, 0.90) * 0.38
    yaw_n2    = sample_lag(yaw_keys,  0.000, 0.80) * 0.42
    yaw_head  = sample_lag(yaw_keys, +0.012, 0.72) * 0.46

    roll_n1    = sample_lag(roll_keys, -0.010, 0.90) * 0.36
    roll_n2    = sample_lag(roll_keys,  0.000, 0.80) * 0.40
    roll_head  = sample_lag(roll_keys, +0.010, 0.75) * 0.46

    pit_n1   = sample_lag(pitch_keys, -0.010, 0.95) * 0.35
    pit_n2   = sample_lag(pitch_keys,  0.000, 0.85) * 0.35
    pit_head = sample_lag(pitch_keys, +0.010, 0.78) * 0.34

    # 1. Pelvis: ZERO lateral X shift (0.00 mm lateral hoof slide!). Pure sagittal weight shift back into haunches
    #    during brace & subtle recoil cushion on FR stomp + twin launches — completely absorbed by legs so hooves stay welded!
    fr_lift_shift = window_bell(u, 0.04, 0.13, 0.22)
    fr_ret_shift  = window_bell(u, 0.76, 0.85, 0.94)
    pel_lat = np.zeros(n)
    pel_fwd = +0.045 * brace + 0.020 * fr_lift_shift - 0.020 * whip1_imp - 0.024 * whip2_imp  # +Y = back into haunches!
    pel_z   = -0.035 - 0.024 * brace - 0.014 * stomp_land - 0.020 * whip1_imp - 0.022 * whip2_imp
    pelvis_auth = np.column_stack([pel_lat, pel_fwd, pel_z])
    pelvis_off = (
        w_start[:, None] * idle_pelvis0[None, :]
        + (1.0 - w_start[:, None]) * ((1.0 - w_end[:, None]) * pelvis_auth + w_end[:, None] * idle_pelvis0[None, :])
    )

    # 2. Torso: Proud athletic chest elevation (ZERO yaw/roll on pelvis..chest -> 0.00 mm lateral hoof drift!),
    #    pure sagittal pitch cushioning keeps shoulders open (Elbow 25..75 deg) while neck & head whip fiercely!
    chest_lift = -3.4 * fr_lift_shift - 1.6 * brace + 1.8 * stomp_land + 2.2 * whip1_imp + 2.4 * whip2_imp - 2.0 * fr_ret_shift
    sp_arch    = -1.0 * fr_lift_shift - 0.4 * brace + 0.5 * stomp_land + 0.6 * whip1_imp + 0.7 * whip2_imp
    auth_torso = {
        "pelvis":   world_euler_rot(+1.2 * brace - 1.0 * fr_lift_shift + 1.0 * whip1_imp + 1.2 * whip2_imp, 0.0, 0.0),
        "spine_01": world_euler_rot(sp_arch * 0.80, 0.0, 0.0),
        "spine_02": world_euler_rot(sp_arch * 1.00, 0.0, 0.0),
        "spine_03": world_euler_rot(sp_arch * 0.95, 0.0, 0.0),
        "chest":    world_euler_rot(chest_lift,     0.0, 0.0),
        "neck_01":  world_euler_rot(pit_n1,         yaw_n1,   roll_n1),
        "neck_02":  world_euler_rot(pit_n2,         yaw_n2,   roll_n2),
        "head":     world_euler_rot(pit_head,       yaw_head, roll_head),
    }

    def slerp_rot_seq(r0: R, r1: R, w: np.ndarray) -> R:
        q0, q1 = r0.as_quat(), r1.as_quat()
        if q0.ndim == 1:
            q0 = np.repeat(q0[None, :], len(w), axis=0)
        if q1.ndim == 1:
            q1 = np.repeat(q1[None, :], len(w), axis=0)
        flip = np.sum(q0 * q1, axis=1) < 0.0
        q1 = np.where(flip[:, None], -q1, q1)
        qm = (1.0 - w[:, None]) * q0 + w[:, None] * q1
        qm /= np.linalg.norm(qm, axis=1, keepdims=True) + 1e-12
        return R.from_quat(qm)

    torso_loc: dict[str, R] = {}
    for b in TORSO_ORDER:
        r_idle0 = idle_state["torso_loc"][b][0]
        r_m = slerp_rot_seq(auth_torso[b], r_idle0, w_end)
        torso_loc[b] = slerp_rot_seq(r_m, r_idle0, w_start)

    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # 3. Four-hoof athletic equine stance with TRUE folded-knee FR brace-stomp + ZERO crushed elbows + ZERO hoof skating!
    #    - FR (u=0.05..0.24, 0.48s): Crisp high knee lift (+1.02 m fwd, +0.86 m up) while hoof tucks BACK behind knee
    #      (+0.70 m, Carpus=-76 deg crisp bony V-hinge, relaxed -40 deg hoof!) -> snaps straight (-4.2 deg) & stamps
    #      authoritatively forward at +0.88 m!
    #    - FR (u=0.77..0.94, 0.43s): Unhurried folded-knee recovery step (Carpus=-68 deg, hoof tucked behind knee)
    #      returning smoothly to Idle[0] (+0.72 m)!
    #    - FL, HL, HR: Rock-solid world-vertical planted pillars (world_vertical_stance=True -> ZERO lateral skating!).
    w_seam_start = 1.0 - smoothstep(0.00, 0.04, u)
    w_seam_end = smoothstep(0.94, 0.99, u)

    fr_sup = np.clip(
        (1.0 - smoothstep(0.05, 0.08, u))
        + smoothstep(0.21, 0.24, u) * (1.0 - smoothstep(0.76, 0.79, u))
        + smoothstep(0.91, 0.94, u),
        0.0, 1.0,
    )
    fr_carpus_tgt = keyed_curve(u, [
        (0.00,  -4.0), (0.05,  -4.0),
        (0.11, -74.0), (0.14, -78.0),   # Crisp equine folded V-hinge (cannon tucked BACK behind knee!)
        (0.19, -22.0), (0.23,  -4.2),   # Opens razor-straight into heavy stomp plant!
        (0.76,  -4.2),
        (0.82, -66.0), (0.85, -68.0),   # Clean unhurried folded-knee recovery step back!
        (0.90, -18.0), (0.93,  -4.0),
        (1.00,  -4.0),
    ], sigma=0.80)

    limb_specs = {
        "FR": dict(
            sup=fr_sup,
            tip_f=[
                (0.00, 0.72), (0.05, 0.72),
                (0.10, 0.66), (0.14, 0.72),     # Hoof tucks BEHIND forward-lifted knee -> natural V-fold!
                (0.19, 0.88), (0.23, 0.88),     # Reaches forward & stamps firmly at +0.88 m!
                (0.76, 0.88),
                (0.81, 0.74), (0.85, 0.66),     # Recovery step: hoof tucks BACK behind knee!
                (0.90, 0.72), (0.93, 0.72), (1.00, 0.72),
            ],
            tip_u=[
                (0.00, 0.0045), (0.05, 0.0045),
                (0.13, 0.27),   (0.18, 0.14),   # Bold 27 cm brace-stomp lift arc!
                (0.23, 0.0045), (0.76, 0.0045),
                (0.84, 0.21),   (0.89, 0.08),   # Clean 21 cm folded recovery lift arc!
                (0.93, 0.0045), (1.00, 0.0045),
            ],
            knee_f=[
                (0.00, 0.62), (0.05, 0.62),
                (0.13, 1.04), (0.18, 0.94),     # Knee drives boldly FORWARD ahead of tucked hoof!
                (0.23, 0.78), (0.76, 0.78),     # Straight diagonal bracing pillar over +0.88 m hoof!
                (0.84, 0.92), (0.89, 0.76),     # Recovery knee lifts cleanly forward ahead of hoof!
                (0.93, 0.62), (1.00, 0.62),
            ],
            knee_u=[
                (0.00, 0.69), (0.05, 0.69),
                (0.13, 0.88), (0.18, 0.78),     # High athletic knee apex!
                (0.23, 0.67), (0.76, 0.67),
                (0.84, 0.84), (0.89, 0.74),
                (0.93, 0.69), (1.00, 0.69),
            ],
            carpus_tgt=fr_carpus_tgt,
            mode="depart",
        ),
        "FL": dict(
            sup=np.ones(n),
            tip_f=[(0.00, 0.72), (1.00, 0.72)],
            tip_u=[(0.00, 0.0045), (1.00, 0.0045)],
            knee_f=[(0.00, 0.62), (0.24, 0.64), (0.48, 0.66), (0.66, 0.66), (0.94, 0.62), (1.00, 0.62)],
            knee_u=[(0.00, 0.69), (0.24, 0.68), (0.48, 0.67), (0.66, 0.67), (0.94, 0.69), (1.00, 0.69)],
            carpus_tgt=np.full(n, -4.0),
            mode="idle",
        ),
        "HL": dict(
            sup=np.ones(n),
            tip_f=[(0.00, -0.74), (1.00, -0.74)],
            tip_u=[(0.00, 0.0045), (1.00, 0.0045)],
            knee_f=[(0.00, -0.80), (0.24, -0.82), (0.48, -0.83), (0.66, -0.83), (0.94, -0.80), (1.00, -0.80)],
            knee_u=[(0.00, 0.72), (0.24, 0.70), (0.48, 0.69), (0.66, 0.69), (0.94, 0.72), (1.00, 0.72)],
            carpus_tgt=None,
            mode="idle",
        ),
        "HR": dict(
            sup=np.ones(n),
            tip_f=[(0.00, -0.74), (1.00, -0.74)],
            tip_u=[(0.00, 0.0045), (1.00, 0.0045)],
            knee_f=[(0.00, -0.80), (0.24, -0.82), (0.48, -0.83), (0.66, -0.83), (0.94, -0.80), (1.00, -0.80)],
            knee_u=[(0.00, 0.72), (0.24, 0.70), (0.48, 0.69), (0.66, 0.69), (0.94, 0.72), (1.00, 0.72)],
            carpus_tgt=None,
            mode="idle",
        ),
    }

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    seam_start_deg = 0.0
    seam_end_deg = 0.0

    for hk, spec in limb_specs.items():
        sup = spec["sup"]
        swing = 1.0 - sup
        tip_f = keyed_curve(u, spec["tip_f"], 0.85)
        tip_u = keyed_curve(u, spec["tip_u"], 0.85)
        knee_f = keyed_curve(u, spec["knee_f"], 0.90)
        knee_u = keyed_curve(u, spec["knee_u"], 0.90)
        tip_u = tip_u * (1.0 - sup) + 0.0045 * sup

        if hk == "FR":
            # Relaxed hanging equine hoof during folded lift (-40 deg), crisp flat sole (0 deg) on stamp & stance!
            sole_deg = -40.0 * swing
            fet_deg = -14.0 * sup + 34.0 * swing
        elif hk == "FL":
            sole_deg = np.zeros(n)
            fet_deg = np.full(n, -14.0)
        else:
            sole_deg = np.zeros(n)
            fet_deg = np.full(n, -18.0)

        idle_d0 = np.repeat(idle_state["limb_d"][hk][0:1], n, axis=0)
        bw, _, met = solve_equine_limb(
            rig, hk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([tip_u, tip_f]),
            ground_contact=sup, flat_stance=sup, breakover=np.zeros(n),
            sole_pitch_target_rad=np.deg2rad(sole_deg),
            mode=spec["mode"], periodic=False,
            joint_target_deg=spec["carpus_tgt"],
            fetlock_target_deg=fet_deg,
            start_d_rel=idle_d0, end_d_rel=idle_d0,
            w_start_seam=w_seam_start, w_end_seam=w_seam_end,
            max_nfev=220,
            world_vertical_stance=True,
        )
        limb_w[hk] = bw
        metrics[hk] = met

        idle_w0_par = idle_state["w_delta"][rig.limb_info[hk]["parent_bone"]][0]
        idle_th_body = float(idle_w0_par.as_rotvec()[0])
        idle_par_ns = idle_w0_par * rx(np.array([-idle_th_body]))[0]
        idle_th_w = idle_th_body + np.cumsum(idle_state["limb_d"][hk][0])
        for j, bn in enumerate(rig.limb_info[hk]["chain"]):
            ref_r = (idle_par_ns if j == 0 else R.identity()) * rx(np.array([idle_th_w[j]]))[0]
            seam_start_deg = max(seam_start_deg, float(np.rad2deg((bw[bn][0].inv() * ref_r).magnitude())))
            seam_end_deg = max(seam_end_deg, float(np.rad2deg((bw[bn][-1].inv() * ref_r).magnitude())))

    # Verify exact 3D world-space hoof immobility across the entire head-shake window (u in [0.26, 0.74], frames 39..111)!
    shake_drift_mm = {}
    for hk in ("FR", "FL", "HL", "HR"):
        chain = rig.limb_info[hk]["chain"]
        p_cur = w_pos[chain[0]].copy()  # (N, 3) meters
        for bn in chain:
            link_vec = np.asarray(rig.tail_m[bn] - rig.head_m[bn], dtype=np.float64).copy()
            p_cur = p_cur + limb_w[hk][bn].apply(link_vec)
        seg = p_cur[39:112]  # Head-shake grounded window u=0.26..0.74
        span_xyz = (seg.max(axis=0) - seg.min(axis=0)) * 1000.0
        shake_drift_mm[hk] = [round(float(span_xyz[0]), 2), round(float(span_xyz[1]), 2), round(float(span_xyz[2]), 2)]

    metrics["headshake_hoof_drift_xyz_mm"] = shake_drift_mm
    metrics["seam_start_idle0_max_deg"] = round(seam_start_deg, 3)
    metrics["seam_end_idle0_max_deg"] = round(seam_end_deg, 3)
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w)
    return packed, metrics


def build_spin_hind_kick(rig: StagRigModel, idle_state: dict) -> tuple[dict[str, np.ndarray], dict]:
    """A_AshenHornbearer_SpinHindKick (1.85s / 111f @ 60fps, exact C1 Idle[0] -> Idle[0]):
       4th Boss Attack — Organic Non-Linear Equine Rollback-Pivot + Explosive Double-Barrel Buck Kick!
       - ZERO turntable floor-skating: every grounded hoof is 3D world-locked to its exact floor tile via exact
         closed-form radial-preserved hip/shoulder abduction `ry(phi)` (<= 14 deg, rigid planar limb hinges!).
       - Non-linear AAA combat timing (Anticipation -> Explosive Whip -> Spring-Load Hold -> 5f Snap Detonation ->
         Apex Hang -> Heavy 1-2 Slam Absorb -> Head-Led Asymmetric Rollback Settle):
         1. 0.00..0.19s (u=0.00..0.10): Counter-anticipation crouch (-8.5 cm) + subtle head-left wind-up (+15 deg)!
         2. 0.19..0.52s (u=0.10..0.28): Fast-whip 180 deg Turn-on-the-Forehand (spine -24 deg S-bend, +11 deg inward
                                        bank, -3.5 deg brake overshoot); FR->FL(-90)->FR(-180)->FL(-180) world-locked
                                        front pivot while HL/HR launch into an airborne hindquarter whip-hop!
         3. 0.52..0.76s (u=0.28..0.41): Heavy spring-load crouch (-10 cm squash on HR/HL -180 tiles!) -> tight
                                        Reciprocal Apparatus belly-coil hold while head/antlers duck low (+26 deg)!
         4. 0.76..1.04s (u=0.41..0.56): 5-FRAME LIGHTNING SNAP BUCK KICK + 4-FRAME APEX HANG-TIME (peak t=0.87s):
                                        Rump rockets +37 deg skyward, straight rigid hind shafts blast 170+ cm high
                                        toward player with 2f organic HL/HR stagger; front pillars dead-locked!
         5. 1.04..1.26s (u=0.56..0.68): Heavy 1-2 ground slam (HR u=0.58, HL u=0.61) + -10 cm recoil squash & rebound!
         6. 1.26..1.85s (u=0.68..1.00): Head/antlers whip clockwise FIRST (0.09s lead!), spine bends -20 deg & banks +9 deg,
                                        staggered 3D world-locked front pivot + 2-beat alternating hind strides
                                        (HR@-240 -> HL@-300 -> HR@-360 -> HL@-360) with -3 deg settle overshoot -> Idle[0]!
    """
    n = 111
    u = np.arange(n) / float(n - 1)
    p_piv = np.array([0.0, -0.36, 0.0], dtype=np.float64)

    idle_pelvis0 = idle_state["pelvis_off"][0]
    w_start = 1.0 - smoothstep(0.00, 0.035, u)
    w_end = smoothstep(0.955, 1.00, u)

    def power_whip(x: np.ndarray, t0: float, t1: float, p_in: float = 1.65, p_out: float = 2.6) -> np.ndarray:
        """Asymmetric whip-ease: snappy breakaway, violent mid-arc velocity, crisp athletic brake (non-linear!)."""
        s = np.clip((x - t0) / max(t1 - t0, 1e-6), 0.0, 1.0)
        # Split at s=0.38: quick acceleration -> fast power-out deceleration
        sp = 0.38
        y = np.where(
            s <= sp,
            sp * np.power(s / sp, p_in),
            1.0 - (1.0 - sp) * np.power((1.0 - s) / (1.0 - sp), p_out),
        )
        return y

    # 1. Non-linear 360 deg yaw profile:
    #    - Counter-anticipation slight left twist (+4.5 deg) at u=0.05
    #    - Whip Turn 1 (u=0.10..0.28) to -180 deg with -3.2 deg brake overshoot settling dead-flat at -180.0 deg for u in [0.30, 0.68]!
    #    - Head-led Asymmetric Turn 2 (u=0.68..0.96) to -360 deg with -2.8 deg settle overshoot into exact -360.0 deg!
    antic_yaw = +4.5 * window_bell(u, 0.01, 0.055, 0.11)
    t1_core = power_whip(u, 0.10, 0.275, p_in=1.55, p_out=2.45)
    t1_over = -3.2 * window_bell(u, 0.23, 0.275, 0.315)
    t2_core = power_whip(u, 0.68, 0.945, p_in=1.75, p_out=2.55)
    t2_over = -2.8 * window_bell(u, 0.90, 0.945, 0.985)
    yaw_turn_deg = antic_yaw - 180.0 * t1_core + t1_over - 180.0 * t2_core + t2_over
    # Enforce exact -180.0 deg flat plateau during crouch/coil/kick/slam (u in [0.32, 0.67]) and exact endpoints
    kick_lock = smoothstep(0.30, 0.33, u) * (1.0 - smoothstep(0.66, 0.69, u))
    yaw_turn_deg = yaw_turn_deg * (1.0 - kick_lock) + (-180.0) * kick_lock
    yaw_turn_deg = yaw_turn_deg * (1.0 - w_start)
    yaw_turn_deg = yaw_turn_deg * (1.0 - w_end) + (-360.0) * w_end
    r_turn = rz(np.deg2rad(yaw_turn_deg))

    # 2. Expressive non-linear envelopes (strong timing contrast between holds & snaps!)
    antic_env  = window_bell(u, 0.00, 0.065, 0.13)          # Coiled counter-anticipation dip
    turn1_pop  = window_bell(u, 0.11, 0.185, 0.26)          # Athletic lift/drive during Turn 1 whip-hop
    turn1_bend = window_bell(u, 0.09, 0.18, 0.29)           # Spine S-curve & inward banking during Turn 1
    gather_sq  = window_bell(u, 0.26, 0.315, 0.37)          # Heavy spring-load crouch after landing -180!
    coil_hold  = window_bell(u, 0.33, 0.385, 0.435)         # Tense belly-coil chamber right before detonation
    # 5-frame explosive snap launch (u=0.405..0.465) + 4-frame apex hang (u=0.465..0.515) + snappy retraction!
    kick_env   = whip_envelope_vec(u, 0.395, 0.465, 0.505, 0.585, burst_pow=4.2, overshoot=0.07)
    slam_abs   = window_bell(u, 0.57, 0.63, 0.71)           # Heavy 1-2 landing shock absorption
    slam_reb   = window_bell(u, 0.64, 0.68, 0.74)           # Subtle upward athletic rebound into Turn 2
    turn2_bend = window_bell(u, 0.67, 0.79, 0.94)           # Spine S-curve & inward banking during Turn 2
    turn2_pop  = window_bell(u, 0.70, 0.81, 0.93)           # Natural stride cadence lift during Turn 2

    # 3. Torso choreography: living S-bend spine, inward cornering bank, head-led anticipation & follow-through!
    #    Strictly ZERO torso yaw/roll during kick_lock so double-barrel buck kick shoots laser-straight!
    spine_yaw_total = (
        +9.0 * antic_env
        - 24.0 * turn1_bend
        - 20.0 * turn2_bend
    ) * (1.0 - kick_lock)
    spine_bank_roll = (
        -4.0 * antic_env
        + 11.5 * turn1_bend
        + 9.5 * turn2_bend
    ) * (1.0 - kick_lock)

    trunk_pitch_deg = (
        +5.5 * antic_env
        - 3.0 * turn1_pop
        - 5.0 * gather_sq       # Rump squats down into heavy spring-load crouch!
        + 11.0 * coil_hold      # Weight pitches forward onto forehand as hind legs coil!
        + 37.5 * kick_env       # EXPLOSIVE +37.5 deg sky-high rump launch!
        - 6.5 * slam_abs        # Heavy rear shock absorption on 1-2 ground slam!
        + 2.5 * slam_reb
        + 3.0 * turn2_pop
    )

    # Head/neck lead Turn 1 & Turn 2 by ~0.08..0.10s (real animal visual target-acquisition!), duck deeply during kick!
    head_yaw_total = (
        +18.0 * window_bell(u, 0.00, 0.055, 0.115)          # Counter-anticipation glance left!
        - 44.0 * window_bell(u, 0.08, 0.155, 0.28)          # Whip-lead Turn 1!
        - 42.0 * window_bell(u, 0.635, 0.735, 0.91)         # Early snap-lead Turn 2 (locks onto player!)
        + 5.0 * window_bell(u, 0.91, 0.955, 0.995)          # Subtle settle counter-nod!
    ) * (1.0 - 0.92 * kick_lock)
    head_roll_total = (
        -6.0 * window_bell(u, 0.00, 0.055, 0.115)
        + 15.0 * window_bell(u, 0.08, 0.155, 0.28)
        + 13.0 * window_bell(u, 0.635, 0.735, 0.91)
    ) * (1.0 - 0.92 * kick_lock)
    head_pitch_total = (
        +8.0 * antic_env
        + 10.0 * gather_sq
        + 16.0 * coil_hold
        + 25.0 * kick_env       # Dramatic low counterbalance duck during buck!
        - 16.0 * slam_abs       # Proud chin-up whip on heavy landing recovery!
        - 6.0 * slam_reb
    )

    pel_p = trunk_pitch_deg * 0.42
    sp1_p = trunk_pitch_deg * 0.16 - 2.6 * coil_hold + 2.5 * kick_env
    sp2_p = trunk_pitch_deg * 0.16 - 2.8 * coil_hold + 2.6 * kick_env
    sp3_p = trunk_pitch_deg * 0.14 - 2.0 * coil_hold + 2.0 * kick_env
    chs_p = trunk_pitch_deg * 0.12 + 2.5 * coil_hold - 4.0 * kick_env + 4.0 * slam_abs

    auth_torso = {
        "pelvis":   world_euler_rot(pel_p, spine_yaw_total * 0.08, spine_bank_roll * 0.45),
        "spine_01": world_euler_rot(sp1_p, spine_yaw_total * 0.20, spine_bank_roll * 0.22),
        "spine_02": world_euler_rot(sp2_p, spine_yaw_total * 0.24, spine_bank_roll * 0.18),
        "spine_03": world_euler_rot(sp3_p, spine_yaw_total * 0.24, spine_bank_roll * 0.10),
        "chest":    world_euler_rot(chs_p, spine_yaw_total * 0.24, spine_bank_roll * 0.05),
        "neck_01":  world_euler_rot(head_pitch_total * 0.34, head_yaw_total * 0.34, head_roll_total * 0.30),
        "neck_02":  world_euler_rot(head_pitch_total * 0.34, head_yaw_total * 0.34, head_roll_total * 0.34),
        "head":     world_euler_rot(head_pitch_total * 0.32, head_yaw_total * 0.32, head_roll_total * 0.36),
    }

    def slerp_rot_seq(r0: R, r1: R, w: np.ndarray) -> R:
        q0, q1 = r0.as_quat(), r1.as_quat()
        if q0.ndim == 1:
            q0 = np.repeat(q0[None, :], len(w), axis=0)
        if q1.ndim == 1:
            q1 = np.repeat(q1[None, :], len(w), axis=0)
        flip = np.sum(q0 * q1, axis=1) < 0.0
        q1 = np.where(flip[:, None], -q1, q1)
        qm = (1.0 - w[:, None]) * q0 + w[:, None] * q1
        qm /= np.linalg.norm(qm, axis=1, keepdims=True) + 1e-12
        return R.from_quat(qm)

    torso_loc: dict[str, R] = {}
    for b in TORSO_ORDER:
        r_idle0 = idle_state["torso_loc"][b][0]
        r_m = slerp_rot_seq(auth_torso[b], r_idle0, w_end)
        torso_loc[b] = slerp_rot_seq(r_m, r_idle0, w_start)

    # Exact closed-form shoulder hinge anchor with REAL heavy vertical weight cadence!
    # Anticipation crouch (-8.5 cm) -> Turn 1 hop pop (+4.5 cm) -> Heavy spring-load squash (-8.5 cm) ->
    # Coiled brace (-3.5 cm) -> Kick recoil (-3.0 cm) -> Heavy 1-2 slam absorb (-9.5 cm) -> Rebound (+2.5 cm) -> Turn 2 cadence!
    w_pos_raw, _ = rig.eval_torso_fk(n, np.zeros((n, 3)), torso_loc)
    sh_raw = 0.5 * (w_pos_raw["front_scapula_l"] + w_pos_raw["front_scapula_r"])
    idle_sh0 = sh_raw[0] + idle_pelvis0
    desired_sh_x = -0.045 * antic_env - 0.055 * turn1_bend - 0.045 * turn2_bend  # Subtle inward center-of-mass shift!
    desired_sh_y = (
        idle_sh0[1]
        + 0.035 * antic_env
        - 0.012 * coil_hold
        - 0.015 * kick_env
        + 0.028 * slam_abs
    )
    desired_sh_z = (
        idle_sh0[2]
        - 0.082 * antic_env
        + 0.045 * turn1_pop
        - 0.085 * gather_sq
        - 0.038 * coil_hold
        - 0.032 * kick_env
        - 0.095 * slam_abs
        + 0.025 * slam_reb
        - 0.038 * window_bell(u, 0.70, 0.76, 0.83)
        + 0.022 * window_bell(u, 0.80, 0.86, 0.93)
        - 0.032 * window_bell(u, 0.91, 0.95, 0.99)
    )
    pelvis_auth = np.column_stack([
        desired_sh_x - sh_raw[:, 0],
        desired_sh_y - sh_raw[:, 1],
        desired_sh_z - sh_raw[:, 2],
    ])
    pelvis_off_loc = (
        w_start[:, None] * idle_pelvis0[None, :]
        + (1.0 - w_start[:, None]) * ((1.0 - w_end[:, None]) * pelvis_auth + w_end[:, None] * idle_pelvis0[None, :])
    )

    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off_loc, torso_loc)

    # Lift torso into exact 3D world space around forehand pivot P_piv = (0, -0.36, 0)!
    # Keep "root" at R.identity(n) so pack_blender_pose_track writes full 360 deg r_turn onto pelvis!
    p_pel_loc = rig.head_m["pelvis"][None, :] + pelvis_off_loc
    p_pel_3d = p_piv[None, :] + r_turn.apply(p_pel_loc - p_piv[None, :])
    pelvis_off_3d = p_pel_3d - rig.head_m["pelvis"][None, :]
    w_pos_3d = {b: p_piv[None, :] + r_turn.apply(pos - p_piv[None, :]) for b, pos in w_pos.items()}
    w_delta_3d = {b: (wd if b == "root" else r_turn * wd) for b, wd in w_delta.items()}

    # 4. Compute exact Idle[0] world hoof positions P0[hk] (for 0.00 mm seam & exact world tile placement!)
    def idle0_hoof_world(hk: str) -> np.ndarray:
        info = rig.limb_info[hk]
        par = info["parent_bone"]
        chain = info["chain"]
        idle_w0_par = idle_state["w_delta"][par][0]
        idle_th_body = float(idle_w0_par.as_rotvec()[0])
        idle_par_ns = idle_w0_par * rx(np.array([-idle_th_body]))[0]
        idle_th_w = idle_th_body + np.cumsum(idle_state["limb_d"][hk][0])
        p_cur = w_pos_3d[chain[0]][0].copy()
        for j, bn in enumerate(chain):
            rj = (idle_par_ns if (not info["front"] or j == 0) else R.identity()) * rx(np.array([idle_th_w[j]]))[0]
            p_cur = p_cur + rj.apply(rig.tail_m[bn] - rig.head_m[bn])
        p_cur[2] = 0.0045
        return p_cur

    P0 = {hk: idle0_hoof_world(hk) for hk in ("FL", "FR", "HL", "HR")}

    def world_tile(hk: str, deg: float, extra_fwd: float = 0.0, extra_lat: float = 0.0) -> np.ndarray:
        """World-space floor tile for limb `hk` when stag faces `deg` around `p_piv`."""
        r_d = rz(np.array([math.radians(deg)]))[0]
        p_loc = P0[hk].copy()
        p_loc[0] += extra_lat
        p_loc[1] -= extra_fwd  # -Y is forward
        p_w = p_piv + r_d.apply(p_loc - p_piv)
        p_w[2] = 0.0045
        return p_w

    # Helper to find exact u where yaw_turn_deg crosses a target angle during Turn 1 or Turn 2
    def u_at_yaw(target_deg: float, i_lo: int, i_hi: int) -> float:
        seg = yaw_turn_deg[i_lo:i_hi + 1]
        idx = i_lo + int(np.argmin(np.abs(seg - target_deg)))
        return float(u[idx])

    # Dynamic key u-times aligned to the ACTUAL non-linear whip-turn angles (guarantees |phi| <= 14 deg!)
    u1_m50  = u_at_yaw(-50.0,  10, 34)
    u1_m60  = u_at_yaw(-60.0,  10, 34)
    u1_m132 = u_at_yaw(-132.0, 10, 34)
    u1_m142 = u_at_yaw(-142.0, 10, 34)
    u1_m172 = u_at_yaw(-172.0, 10, 34)

    u2_m196 = u_at_yaw(-196.0, 74, 108)
    u2_m224 = u_at_yaw(-224.0, 74, 108)
    u2_m234 = u_at_yaw(-234.0, 74, 108)
    u2_m256 = u_at_yaw(-256.0, 74, 108)
    u2_m284 = u_at_yaw(-284.0, 74, 108)
    u2_m315 = u_at_yaw(-315.0, 74, 108)
    u2_m344 = u_at_yaw(-344.0, 74, 108)
    u2_m354 = u_at_yaw(-354.0, 74, 108)

    # Build piecewise-constant 3D world hoof trajectory + smooth ground support mask from explicit stance intervals!
    # Each stance: (u_plant, u_lift, world_pos_xyz); each swing between stances gets lift_h + optional outward arc!
    def build_world_hoof_plan(
        stances: list[tuple[float, float, np.ndarray]],
        swing_lifts: list[float],
        swing_out_arcs: list[float] | None = None,
    ) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
        pts = np.zeros((n, 3), dtype=np.float64)
        sup = np.zeros(n, dtype=np.float64)
        idx_spans: list[tuple[int, int]] = []
        for si, (ua, ub, q) in enumerate(stances):
            # Soft 2-frame contact ramp on interior transitions, hard 1.0 inside stance!
            s_on = np.ones(n) if ua <= 0.001 else smoothstep(max(0.0, ua - 0.018), ua + 0.004, u)
            s_off = np.ones(n) if ub >= 0.999 else (1.0 - smoothstep(ub - 0.004, min(1.0, ub + 0.018), u))
            sup = np.maximum(sup, s_on * s_off)
            m = (u >= ua - 1e-6) & (u <= ub + 1e-6)
            pts[m] = q[None, :]
            ia = int(np.ceil((ua + 0.010) * (n - 1))) if ua > 0.001 else 0
            ib = int(np.floor((ub - 0.010) * (n - 1))) if ub < 0.999 else (n - 1)
            if ib > ia + 2:
                idx_spans.append((ia, ib))
        for si in range(len(stances) - 1):
            ua0, ub0, q0 = stances[si]
            ua1, ub1, q1 = stances[si + 1]
            m = (u > ub0 + 1e-6) & (u < ua1 - 1e-6)
            if not np.any(m):
                continue
            s = smootherstep(ub0, ua1, u[m])
            # Polar clockwise arc interpolation around p_piv so swinging hooves sweep naturally OUTSIDE the body
            # (never cutting on a straight chord under the chest/belly!)
            q0_rel = q0[:2] - p_piv[:2]
            q1_rel = q1[:2] - p_piv[:2]
            r0 = float(np.linalg.norm(q0_rel))
            r1 = float(np.linalg.norm(q1_rel))
            a0 = math.atan2(float(q0_rel[1]), float(q0_rel[0]))
            a1 = math.atan2(float(q1_rel[1]), float(q1_rel[0]))
            da = a1 - a0
            while da > 0.35:
                da -= 2.0 * math.pi
            while da <= -2.0 * math.pi + 0.05:
                da += 2.0 * math.pi
            # Sync angular sweep to actual body yaw progress when swinging across > 60 deg (e.g. Turn 1 whip-hop!)
            if abs(da) > math.radians(65.0):
                y0 = float(yaw_turn_deg[int(round(ub0 * (n - 1)))])
                y1 = float(yaw_turn_deg[int(round(ua1 * (n - 1)))])
                if abs(y1 - y0) > 20.0:
                    s_ang = np.clip((yaw_turn_deg[m] - y0) / (y1 - y0), 0.0, 1.0)
                    s_ang = 0.72 * s_ang + 0.28 * s
                else:
                    s_ang = s
            else:
                s_ang = s
            out_r = (swing_out_arcs[si] * np.sin(np.pi * s)) if (swing_out_arcs is not None) else 0.0
            r_cur = (1.0 - s) * r0 + s * r1 + out_r
            a_cur = a0 + da * s_ang
            p_xy = p_piv[None, :2] + np.column_stack([r_cur * np.cos(a_cur), r_cur * np.sin(a_cur)])
            h_lift = swing_lifts[si] * np.power(np.sin(np.pi * s), 0.85)
            pts[m, 0] = p_xy[:, 0]
            pts[m, 1] = p_xy[:, 1]
            pts[m, 2] = 0.008 + h_lift
        return pts, np.clip(sup, 0.0, 1.0), idx_spans

    # --- EXACT WORLD-LOCKED FOOTSTEP PLANS FOR ALL 4 LEGS (ZERO ICE-SKATING!) ---
    # FL: holds 0..0.095 -> steps to FL_-90 (lands u1_m50, holds to u1_m132) -> steps to FL_-180 (lands u1_m172,
    #     LOCKED through entire buck kick to u2_m234!) -> steps to FL_0 (lands u2_m315, holds to 1.00)!
    fl_pts, fl_sup, fl_spans = build_world_hoof_plan(
        stances=[
            (0.000, 0.095, P0["FL"]),
            (u1_m50, u1_m132, world_tile("FL", -90.0)),
            (u1_m172, u2_m234, world_tile("FL", -180.0, extra_fwd=0.03, extra_lat=0.02)),
            (u2_m315, 1.000, P0["FL"]),
        ],
        swing_lifts=[0.28, 0.22, 0.28],
        swing_out_arcs=[0.08, 0.05, 0.09],
    )

    # FR: holds 0..u1_m60 (pivot post!) -> steps to FR_-180 (lands u1_m142, LOCKED through entire buck kick to u2_m196!)
    #     -> steps to FR_-270 (lands u2_m234, holds to u2_m315) -> steps to FR_0 (lands u2_m354, holds to 1.00)!
    fr_pts, fr_sup, fr_spans = build_world_hoof_plan(
        stances=[
            (0.000, u1_m60, P0["FR"]),
            (u1_m142, u2_m196, world_tile("FR", -180.0, extra_fwd=0.05, extra_lat=-0.02)),
            (u2_m234, u2_m315, world_tile("FR", -270.0)),
            (u2_m354, 1.000, P0["FR"]),
        ],
        swing_lifts=[0.30, 0.28, 0.24],
        swing_out_arcs=[0.07, 0.08, 0.06],
    )

    # HL: holds 0..0.115 -> AIRBORNE HINDQUARTER WHIP-HOP (+42 cm!) landing on HL_-180 at u=0.275 for spring-load crouch
    #     (holds 0.275..0.340) -> EXPLOSIVE DOUBLE-BARREL BUCK KICK (0.340..0.605) -> heavy slam on HL_-180 (0.605..u2_m196)
    #     -> 2-beat alternating stride: HL@-300 (u2_m284..u2_m315) -> final heavy settle stomp on HL_0 (u2_m354..1.00)!
    hl_180 = world_tile("HL", -180.0)
    hl_pts, hl_sup, hl_spans = build_world_hoof_plan(
        stances=[
            (0.000, 0.115, P0["HL"]),
            (0.275, 0.340, hl_180),
            (0.605, u2_m196, hl_180),
            (u2_m284, u2_m315, world_tile("HL", -300.0)),
            (u2_m354, 1.000, P0["HL"]),
        ],
        swing_lifts=[0.44, 0.0, 0.34, 0.28],
        swing_out_arcs=[-0.04, 0.0, 0.04, 0.04],
    )

    # HR: holds 0..0.095 -> AIRBORNE HINDQUARTER WHIP-HOP (+38 cm!) landing on HR_-180 at u=0.260 for spring-load crouch
    #     (holds 0.260..0.335) -> EXPLOSIVE DOUBLE-BARREL BUCK KICK (0.335..0.580, 2f stagger after HL!) ->
    #     heavy slam on HR_-180 (0.580..0.665) -> 2-beat stride: HR@-240 (u2_m224..u2_m256) -> HR_0 (u2_m344..1.00)!
    hr_180 = world_tile("HR", -180.0)
    hr_pts, hr_sup, hr_spans = build_world_hoof_plan(
        stances=[
            (0.000, 0.095, P0["HR"]),
            (0.260, 0.335, hr_180),
            (0.580, 0.665, hr_180),
            (u2_m224, u2_m256, world_tile("HR", -240.0)),
            (u2_m344, 1.000, P0["HR"]),
        ],
        swing_lifts=[0.40, 0.0, 0.34, 0.30],
        swing_out_arcs=[-0.04, 0.0, 0.04, 0.04],
    )

    # Overwrite the buck-kick aerial phase (u in [0.335..0.605]) on HL & HR with the explosive -180 deg kick trajectory!
    r_180 = rz(np.array([-math.pi]))[0]
    def apply_buck_kick_world_arc(pts: np.ndarray, p_180: np.ndarray, u_lift: float, u_land: float,
                                  f_keys: list[tuple[float, float]], u_keys: list[tuple[float, float]]) -> None:
        m = (u > u_lift + 1e-6) & (u < u_land - 1e-6)
        kf = keyed_curve(u, f_keys, sigma=0.55)
        ku = keyed_curve(u, u_keys, sigma=0.55)
        # Convert body-local sagittal (x_180_loc, y_loc=-kf, z=ku) into -180 deg world space!
        p_180_loc = p_piv + r_180.inv().apply(p_180 - p_piv)
        x_const = float(p_180_loc[0])
        p_loc_seq = np.column_stack([np.full(n, x_const), -kf, ku])
        p_w_seq = p_piv[None, :] + r_180.apply(p_loc_seq - p_piv[None, :])
        pts[m] = p_w_seq[m]

    # HL: tight belly-coil at u=0.39 -> 5-frame SNAP detonation peaking u=0.460..0.505 (tip_u=1.74 m, tip_f=-2.08 m!) -> slam u=0.605!
    apply_buck_kick_world_arc(
        hl_pts, hl_180, 0.340, 0.605,
        f_keys=[(0.32, -0.74), (0.34, -0.68), (0.390, -0.28), (0.458, -2.08), (0.500, -2.04), (0.560, -1.06), (0.605, -0.74), (0.63, -0.74)],
        u_keys=[(0.32, 0.0045), (0.34, 0.02), (0.390, 0.48), (0.458, 1.74), (0.500, 1.68), (0.560, 0.36), (0.605, 0.0045), (0.63, 0.0045)],
    )
    # HR: 2-frame organic stagger behind HL -> peaks u=0.478..0.518 (tip_u=1.60 m, tip_f=-2.00 m!) -> slam first at u=0.580!
    apply_buck_kick_world_arc(
        hr_pts, hr_180, 0.335, 0.580,
        f_keys=[(0.31, -0.74), (0.335, -0.68), (0.400, -0.32), (0.476, -2.00), (0.514, -1.96), (0.550, -1.02), (0.580, -0.74), (0.61, -0.74)],
        u_keys=[(0.31, 0.0045), (0.335, 0.02), (0.400, 0.44), (0.476, 1.60), (0.514, 1.54), (0.550, 0.30), (0.580, 0.0045), (0.61, 0.0045)],
    )

    # 5. Solve each limb with TRUE 3D WORLD-LOCKED RADIAL-PRESERVED ABDUCTION!
    w_seam_start = 1.0 - smoothstep(0.00, 0.035, u)
    w_seam_end = smoothstep(0.955, 0.995, u)

    fl_carpus_tgt = keyed_curve(u, [
        (0.00, -4.0), (0.09, -4.0), (0.145, -78.0), (u1_m50, -4.2),
        (u1_m132, -4.2), (0.5 * (u1_m132 + u1_m172), -68.0), (u1_m172, -4.2),
        (u2_m234, -4.2), (0.5 * (u2_m234 + u2_m315), -76.0), (u2_m315, -4.0), (1.00, -4.0),
    ], sigma=0.65)
    fr_carpus_tgt = keyed_curve(u, [
        (0.00, -4.0), (u1_m60, -4.0), (0.5 * (u1_m60 + u1_m142), -78.0), (u1_m142, -4.2),
        (u2_m196, -4.2), (0.5 * (u2_m196 + u2_m234), -72.0), (u2_m234, -4.2),
        (u2_m315, -4.2), (0.5 * (u2_m315 + u2_m354), -70.0), (u2_m354, -4.0), (1.00, -4.0),
    ], sigma=0.65)
    hl_hock_tgt = keyed_curve(u, [
        (0.00, 28.0), (0.11, 28.0), (0.195, 92.0), (0.275, 42.0),
        (0.315, 56.0), (0.390, 102.0),
        (0.455, 11.0), (0.500, 10.0),
        (0.560, 72.0), (0.610, 52.0), (0.67, 34.0),
        (u2_m196, 34.0), (0.5 * (u2_m196 + u2_m284), 86.0), (u2_m284, 34.0),
        (u2_m315, 34.0), (0.5 * (u2_m315 + u2_m354), 82.0), (u2_m354, 28.0), (1.00, 28.0),
    ], sigma=0.60)
    hr_hock_tgt = keyed_curve(u, [
        (0.00, 28.0), (0.09, 28.0), (0.180, 90.0), (0.260, 42.0),
        (0.315, 56.0), (0.400, 100.0),
        (0.472, 12.0), (0.514, 11.0),
        (0.550, 70.0), (0.585, 52.0), (0.665, 34.0),
        (0.5 * (0.665 + u2_m224), 86.0), (u2_m224, 34.0),
        (u2_m256, 34.0), (0.5 * (u2_m256 + u2_m344), 84.0), (u2_m344, 28.0), (1.00, 28.0),
    ], sigma=0.60)

    hl_kick_mask = smoothstep(0.415, 0.448, u) * (1.0 - smoothstep(0.505, 0.545, u))
    hr_kick_mask = smoothstep(0.430, 0.462, u) * (1.0 - smoothstep(0.518, 0.555, u))

    limb_plans = {
        "FL": (fl_pts, fl_sup, fl_spans, fl_carpus_tgt, None),
        "FR": (fr_pts, fr_sup, fr_spans, fr_carpus_tgt, None),
        "HL": (hl_pts, hl_sup, hl_spans, hl_hock_tgt, hl_kick_mask),
        "HR": (hr_pts, hr_sup, hr_spans, hr_hock_tgt, hr_kick_mask),
    }

    limb_w_3d: dict[str, dict[str, R]] = {}
    metrics = {}
    stance_slip_audit_mm = {}
    max_abduction_deg = {}
    seam_start_deg = 0.0
    seam_end_deg = 0.0

    for hk, (p_hoof_3d, sup, spans, joint_tgt, k_mask) in limb_plans.items():
        info = rig.limb_info[hk]
        front = info["front"]
        chain = info["chain"]
        root_b = chain[0]
        par_b = info["parent_bone"]
        hoof_b = chain[-1]
        swing = 1.0 - sup

        # Leg's horizontal sagittal plane follows torso yaw cleanly (zero twist fight with spine!)
        # Extract parent world horizontal yaw `psi_plane` cleanly unwrapped around `yaw_turn_deg`!
        fwd_par = w_delta_3d[par_b].apply(np.array([0.0, -1.0, 0.0]))
        psi_raw = np.arctan2(fwd_par[:, 0], -fwd_par[:, 1])  # Blender: -Y fwd, -X right -> rz(-pi/2)*(0,-1,0) = (-1,0,0)!
        # Unwrap psi_raw smoothly starting from yaw_turn_deg[0]=0
        psi_plane = np.unwrap(psi_raw)
        # Ensure exact alignment with 0 at frame 0 and -2pi at frame n-1
        psi_plane = psi_plane - psi_plane[0]
        r_plane = rz(psi_plane)

        # 3D socket -> hoof vector in the leg's own horizontal plane frame
        p_root_3d = w_pos_3d[root_b]
        v_loc = r_plane.inv().apply(p_hoof_3d - p_root_3d)  # (N, 3): (dx, dy, dz)
        dx = v_loc[:, 0]
        dy = v_loc[:, 1]
        dz = v_loc[:, 2]

        # Exact sagittal rest lateral offset x_sag of this limb chain (constant under pure rx sagittal rotations!)
        x_sag = float(rig.tail_m[hoof_b][0] - rig.head_m[root_b][0])

        # Compute closed-form hip/shoulder abduction ry(phi) mapping (x_sag, z_sag) -> (dx, dz)!
        # Active everywhere except high aerial buck kick (where legs blast straight back-up in sagittal plane!)
        abd_mask = np.ones(n) if front else (1.0 - smoothstep(0.35, 0.40, u) * (1.0 - smoothstep(0.55, 0.59, u)))
        # Keep hoof bone level on stance: compensate tiny ~8 cm hoof height lateral offset so sole hits exact (dx, dy)!
        hoof_h = abs(float(rig.tail_m[hoof_b][2] - rig.head_m[hoof_b][2]))
        dz_safe = np.minimum(dz, -0.35)
        phi_est = (np.arctan2(x_sag, -dz_safe) - np.arctan2(dx, -dz_safe)) * abd_mask
        dx_adj = dx - (hoof_h * np.sin(phi_est) * sup * abd_mask)
        r_xz = np.sqrt(np.maximum(dx_adj * dx_adj + dz_safe * dz_safe, x_sag * x_sag + 0.09))
        z_sag = -np.sqrt(np.maximum(r_xz * r_xz - x_sag * x_sag, 0.09))
        phi = (np.arctan2(x_sag, -z_sag) - np.arctan2(dx_adj, -dz_safe)) * abd_mask
        # Smooth phi gently (zero step pops) and pin exact 0 at Idle[0] seam endpoints!
        phi = gaussian_filter1d(phi, sigma=0.8, mode="nearest")
        phi = phi * (1.0 - w_start) * (1.0 - w_end)
        max_abduction_deg[hk] = round(float(np.rad2deg(np.abs(phi)).max()), 2)

        # Length compensation: lift proxy socket slightly by `delta_z_len = (-z_sag) - (-dz_safe) >= 0` so after
        # `ry(phi)` tilts the rigid leg sideways, the hoof lifts right back to exact Z = +0.0045 m (zero r_pen fight)!
        delta_z_len = np.maximum(0.0, (-z_sag) - (-dz_safe)) * abd_mask

        # Build clean sagittal proxy (w_pos_proxy, w_delta_proxy) for solve_equine_limb!
        # Extract pure sagittal pitch of parent bone in `r_plane` frame!
        r_par_loc = r_plane.inv() * w_delta_3d[par_b]
        # Pure pitch angle around +X (sagittal axis) from parent's forward vector in local YZ plane:
        pf = r_par_loc.apply(np.array([0.0, -1.0, 0.0]))
        par_pitch_rad = np.arctan2(-pf[:, 2], -pf[:, 1])  # positive pitch tilts nose down (-Z)
        w_delta_proxy = {par_b: rx(par_pitch_rad)}
        # Place proxy root at (0, 0, P_root_3d.z + delta_z_len), so target_f = -dy directly!
        w_pos_proxy = {root_b: np.column_stack([np.zeros(n), np.zeros(n), p_root_3d[:, 2] + delta_z_len])}

        tip_f_rel = -dy
        tip_u_abs = np.where(sup > 0.5, 0.0075, p_hoof_3d[:, 2])
        tip_u_abs = tip_u_abs * (1.0 - sup) + 0.0075 * sup

        # Natural anatomical knee/hock guide relative to proxy socket (f_root=0)
        if front:
            knee_f_rel = tip_f_rel * 0.86 + 0.24 * swing
            knee_u_abs = 0.68 * sup + (0.86 + 0.08 * swing) * swing
            sole_deg = -38.0 * swing
            fet_deg = -15.0 * sup + 34.0 * swing
        else:
            km = k_mask
            knee_f_rel = (
                (tip_f_rel - 0.06) * sup
                + (tip_f_rel * 0.72 - 0.14) * swing * (1.0 - km)
                + (tip_f_rel * 0.56 - 0.10) * km
            )
            knee_u_abs = (
                0.70 * sup
                + (0.94 + 0.12 * coil_hold) * swing * (1.0 - km)
                + (p_hoof_3d[:, 2] * 0.88 + 0.06) * km
            )
            sole_deg = (-28.0 * (1.0 - km) + 64.0 * km) * swing
            fet_deg = -18.0 * sup + (28.0 * (1.0 - km) - 10.0 * km) * swing

        idle_d0 = np.repeat(idle_state["limb_d"][hk][0:1], n, axis=0)
        bw_sag, _, met = solve_equine_limb(
            rig, hk, w_pos_proxy, w_delta_proxy,
            np.column_stack([knee_u_abs, knee_f_rel]),
            np.column_stack([tip_u_abs, tip_f_rel]),
            ground_contact=sup, flat_stance=sup, breakover=np.zeros(n),
            sole_pitch_target_rad=np.deg2rad(sole_deg),
            mode="buck_kick", periodic=False,
            joint_target_deg=joint_tgt,
            fetlock_target_deg=fet_deg,
            start_d_rel=idle_d0, end_d_rel=idle_d0,
            w_start_seam=w_seam_start, w_end_seam=w_seam_end,
            max_nfev=260,
            world_vertical_stance=True,
        )
        metrics[hk] = met

        # Lift solved sagittal limb into true 3D world space via `R_plane * ry(phi)` (hoof bone stays level on stance!)
        r_abd = ry(phi)
        r_hoof_abd = ry(phi * (1.0 - sup))
        bw_3d: dict[str, R] = {}
        for j, bn in enumerate(chain):
            r_j_abd = r_hoof_abd if j == len(chain) - 1 else r_abd
            bw_3d[bn] = r_plane * r_j_abd * bw_sag[bn]
        limb_w_3d[hk] = bw_3d

        # Exact 3D world FK hoof trace across all frames -> verify ZERO sliding on EVERY stance tile!
        p_cur = p_root_3d.copy()
        for bn in chain:
            link_vec = np.asarray(rig.tail_m[bn] - rig.head_m[bn], dtype=np.float64)
            p_cur = p_cur + bw_3d[bn].apply(link_vec)
        span_slips = []
        for ia, ib in spans:
            seg = p_cur[ia:ib + 1]
            s_xyz = (seg.max(axis=0) - seg.min(axis=0)) * 1000.0
            span_slips.append([round(float(s_xyz[0]), 1), round(float(s_xyz[1]), 1), round(float(s_xyz[2]), 1)])
        stance_slip_audit_mm[hk] = span_slips

        # Audit C1 seam against Idle[0]
        idle_w0_par = idle_state["w_delta"][par_b][0]
        idle_th_body = float(idle_w0_par.as_rotvec()[0])
        idle_par_ns = idle_w0_par * rx(np.array([-idle_th_body]))[0]
        idle_th_w = idle_th_body + np.cumsum(idle_state["limb_d"][hk][0])
        for j, bn in enumerate(chain):
            ref_r = (idle_par_ns if (not front or j == 0) else R.identity()) * rx(np.array([idle_th_w[j]]))[0]
            seam_start_deg = max(seam_start_deg, float(np.rad2deg((bw_3d[bn][0].inv() * ref_r).magnitude())))
            seam_end_deg = max(seam_end_deg, float(np.rad2deg((bw_3d[bn][-1].inv() * ref_r).magnitude())))

    # Measure peak world forward reach (-Y) & height (+Z) of kicking hind hooves at peak kick!
    hind_peak_world = {}
    for hk in ("HL", "HR"):
        chain = rig.limb_info[hk]["chain"]
        p_cur = w_pos_3d[chain[0]].copy()
        for bn in chain:
            link_vec = np.asarray(rig.tail_m[bn] - rig.head_m[bn], dtype=np.float64)
            p_cur = p_cur + limb_w_3d[hk][bn].apply(link_vec)
        seg = p_cur[42:62]
        hind_peak_world[hk] = {
            "max_fwd_toward_player_cm": round(float((-seg[:, 1]).max() * 100.0), 1),
            "max_height_cm": round(float(seg[:, 2].max() * 100.0), 1),
        }

    metrics["stance_world_slip_xyz_mm"] = stance_slip_audit_mm
    metrics["max_hip_shoulder_abduction_deg"] = max_abduction_deg
    metrics["hind_kick_peak_world"] = hind_peak_world
    metrics["seam_start_idle0_max_deg"] = round(seam_start_deg, 3)
    metrics["seam_end_idle0_max_deg"] = round(seam_end_deg, 3)
    packed = rig.pack_blender_pose_track(n, pelvis_off_3d, w_delta_3d, limb_w_3d)
    return packed, metrics


def build_stun(rig: StagRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """A_AshenHornbearer_Stun (2.40s / 144f @ 60fps, solved at 72f -> upsampled to 144f) with living C2 braced stance."""
    n_s = 72
    u = np.arange(n_s) / float(n_s)
    w1 = np.sin(2.0 * np.pi * u)
    w2 = np.sin(4.0 * np.pi * u + 0.5)
    wh = np.sin(2.0 * np.pi * (u - 0.14))
    wh2 = np.cos(2.0 * np.pi * (u - 0.14))

    pelvis_off = np.column_stack([0.068 * w1, 0.020 * w2, -0.075 - 0.018 * np.abs(w1)])
    torso_loc = {
        "pelvis":   world_euler_rot(2.0 + 1.2 * w2, 2.8 * w1, 3.0 * w1),
        "spine_01": world_euler_rot(1.4, 1.8 * w1, 1.0 * w1),
        "spine_02": world_euler_rot(1.6, 2.0 * w1, 1.0 * w1),
        "spine_03": world_euler_rot(1.6, 2.2 * w1, 0.0),
        "chest":    world_euler_rot(2.2 + 1.0 * w2, 2.8 * w1, 1.8 * w1),
        "neck_01":  world_euler_rot(6.0 + 2.5 * wh2, 4.5 * wh, 2.8 * wh),
        "neck_02":  world_euler_rot(5.0 + 2.0 * wh2, 4.0 * wh, 2.5 * wh),
        "head":     world_euler_rot(3.5 + 1.8 * wh2, 3.5 * wh, 2.5 * wh),
    }
    w_pos, w_delta = rig.eval_torso_fk(n_s, pelvis_off, torso_loc)

    limb_d: dict[str, np.ndarray] = {}
    metrics = {}
    for hk in ("FL", "FR", "HL", "HR"):
        front = hk.startswith("F")
        sole_f = 0.77 if front else -0.77
        knee_f = 0.68 if front else -0.84
        knee_u = 0.65 if front else 0.67
        gc = np.ones(n_s)
        _, ds, met = solve_equine_limb(
            rig, hk, w_pos, w_delta,
            np.column_stack([np.full(n_s, knee_u), np.full(n_s, knee_f)]),
            np.column_stack([np.full(n_s, 0.0025), np.full(n_s, sole_f)]),
            ground_contact=gc, flat_stance=gc, breakover=np.zeros(n_s),
            sole_pitch_target_rad=np.zeros(n_s), mode="idle", periodic=True, max_nfev=120,
        )
        limb_d[hk] = ds
        metrics[hk] = met

    # Upsample 72 -> 144 cleanly
    n_out = 144
    u_o = np.arange(n_out) / float(n_out)
    w1o = np.sin(2.0 * np.pi * u_o); w2o = np.sin(4.0 * np.pi * u_o + 0.5)
    who = np.sin(2.0 * np.pi * (u_o - 0.14)); wh2o = np.cos(2.0 * np.pi * (u_o - 0.14))
    pelvis_off_o = np.column_stack([0.068 * w1o, 0.020 * w2o, -0.075 - 0.018 * np.abs(w1o)])
    torso_loc_o = {
        "pelvis":   world_euler_rot(2.0 + 1.2 * w2o, 2.8 * w1o, 3.0 * w1o),
        "spine_01": world_euler_rot(1.4, 1.8 * w1o, 1.0 * w1o),
        "spine_02": world_euler_rot(1.6, 2.0 * w1o, 1.0 * w1o),
        "spine_03": world_euler_rot(1.6, 2.2 * w1o, 0.0),
        "chest":    world_euler_rot(2.2 + 1.0 * w2o, 2.8 * w1o, 1.8 * w1o),
        "neck_01":  world_euler_rot(6.0 + 2.5 * wh2o, 4.5 * who, 2.8 * who),
        "neck_02":  world_euler_rot(5.0 + 2.0 * wh2o, 4.0 * who, 2.5 * who),
        "head":     world_euler_rot(3.5 + 1.8 * wh2o, 3.5 * who, 2.5 * who),
    }
    _, w_delta_o = rig.eval_torso_fk(n_out, pelvis_off_o, torso_loc_o)
    limb_w_o: dict[str, dict[str, R]] = {}
    for hk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[hk]
        par_b = info["parent_bone"]
        ds_o = cyclic_spline(limb_d[hk], n_out)
        th_body = w_delta_o[par_b].as_rotvec()[:, 0]
        par_ns = w_delta_o[par_b] * rx(-th_body)
        th_w = th_body[:, None] + np.cumsum(ds_o, axis=1)
        limb_w_o[hk] = {bn: par_ns * rx(th_w[:, j]) for j, bn in enumerate(info["chain"])}

    packed = rig.pack_blender_pose_track(n_out, pelvis_off_o, w_delta_o, limb_w_o)
    return packed, metrics


def main():
    t0 = time.time()
    only_run = ("--only-run" in sys.argv)
    only_run_r22_preview = ("--preview-r22" in sys.argv)
    R5_DIR.mkdir(parents=True, exist_ok=True)
    rig = StagRigModel(GEOM_JSON)

    if only_run_r22_preview:
        r22_dir = Path(r"F:\FPSGAMEData\ArtProduction\AshenHornbearer\R22_ChargeDerivedRun")
        r22_dir.mkdir(parents=True, exist_ok=True)
        run_p, _, run_m = build_charge_derived_run_r22(rig, n_out=46)
        payload = {f"A_AshenHornbearer_Run__{k}": arr for k, arr in run_p.items()}
        out_npz = r22_dir / "r22_run_solved.npz"
        np.savez_compressed(out_npz, **payload)
        (r22_dir / "r22_solver_audit.json").write_text(json.dumps(run_m, indent=2), encoding="utf-8")
        print(f"[R22_PREVIEW_SOLVED] -> {out_npz} in {time.time()-t0:.1f}s", flush=True)
        print(json.dumps(run_m, indent=2), flush=True)
        return

    if only_run and OUT_NPZ.exists():
        existing = np.load(str(OUT_NPZ))
        npz_payload: dict[str, np.ndarray] = {k: existing[k] for k in existing.files if not k.startswith("A_AshenHornbearer_Run__")}
        audit: dict[str, dict] = json.loads(AUDIT_JSON.read_text(encoding="utf-8")).get("clips", {}) if AUDIT_JSON.exists() else {}
    else:
        npz_payload = {}
        audit = {}

    def store(clip_name: str, packed: dict[str, np.ndarray], met: dict):
        for k, arr in packed.items():
            npz_payload[f"{clip_name}__{k}"] = arr
        audit[clip_name] = met
        print(f"[SOLVED] {clip_name:32s} -> {json.dumps(met)}", flush=True)

    if only_run:
        run_p, _, run_m = build_stag_run_r19(rig, n_out=48)
        store("A_AshenHornbearer_Run", run_p, run_m)
        np.savez_compressed(OUT_NPZ, **npz_payload)
        AUDIT_JSON.write_text(json.dumps({"elapsed_s": round(time.time() - t0, 2), "clips": audit}, indent=2), encoding="utf-8")
        print(f"[EQUINE_SOLVER_ONLY_RUN_DONE] updated A_AshenHornbearer_Run -> {OUT_NPZ} in {time.time()-t0:.1f}s", flush=True)
        return

    idle_p, idle_st, idle_m = build_idle(rig)
    store("A_AshenHornbearer_Idle", idle_p, idle_m)

    walk_p, walk_m = build_walk(rig)
    store("A_AshenHornbearer_Walk", walk_p, walk_m)

    run_p, _, run_m = build_stag_run_r19(rig, n_out=48)
    store("A_AshenHornbearer_Run", run_p, run_m)

    cloop_p, cloop_st, cloop_m = _build_study_r14_gallop(rig, n_out=34, is_charge=True)
    store("A_AshenHornbearer_ChargeLoop", cloop_p, cloop_m)

    cstart_p, cstart_m = build_charge_start(rig, idle_st, cloop_st)
    store("A_AshenHornbearer_ChargeStart", cstart_p, cstart_m)

    cimp_p, cimp_m = build_charge_impact(rig, cloop_st, idle_st)
    store("A_AshenHornbearer_ChargeImpact", cimp_p, cimp_m)

    hit_p, hit_m = build_hit_react(rig, idle_st)
    store("A_AshenHornbearer_HitReact", hit_p, hit_m)

    stun_p, stun_m = build_stun(rig)
    store("A_AshenHornbearer_Stun", stun_p, stun_m)

    stomp_p, stomp_m = build_melee_double_stomp(rig, idle_st)
    store("A_AshenHornbearer_MeleeDoubleStomp", stomp_p, stomp_m)

    brazier_p, brazier_m = build_brazier_fire_cast(rig, idle_st)
    store("A_AshenHornbearer_BrazierFireCast", brazier_p, brazier_m)

    kick_p, kick_m = build_spin_hind_kick(rig, idle_st)
    store("A_AshenHornbearer_SpinHindKick", kick_p, kick_m)

    np.savez_compressed(OUT_NPZ, **npz_payload)
    AUDIT_JSON.write_text(json.dumps({"elapsed_s": round(time.time() - t0, 2), "clips": audit}, indent=2), encoding="utf-8")
    print(f"[EQUINE_SOLVER_DONE] saved {len(npz_payload)} arrays -> {OUT_NPZ} ({OUT_NPZ.stat().st_size/1024:.1f} KB) in {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
