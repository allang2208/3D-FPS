"""Author 8 player 3P greatsword thrust animations (120 fps, EVEN frame counts, 342-bone metahuman_base_skel)
by reusing Boss 侵蚀骑士·Анна's user-approved 「裁决重击」 Colab V2 #1 motion (`anna_judgment_pierce_v01.npz`, seed 411)
across BOTH player body types (Jason / Kaitlin) x BOTH greatsword grip profiles (Standard / LongGrip) x BOTH roles:

  1. `RidgeThrust` (192 frames = 1.600s @ 120fps) -> `Melee.FullBody.HighlandRidgeThrust.{Standard,LongGrip}`
     Covers ALL Highland Greatsword special modification (`highland_ridge_piercer`) thrust actions:
       - `HighlandRidgeCharge`   (0.000..0.3333s, f 0..40, seamless Charge -> Release seam at f=40)
       - `HighlandRidgeRelease`  (0.3333..1.600s, f 40..192, Contact 0.350..0.400s, Hold 0.400..0.700s, Recovery 0.700..1.600s)
       - `HighlandRidgeCounter`  (0.000..1.600s, Cloven Guard parry counter thrust)
       - `HighlandRidgeFinisher` (0.000..1.600s @ 0.8x rate, 3-hit finisher thrust + 100cm lunge)
       - `HighlandRidgeDash`     (0.000..1.600s, sprint-dash thrust with native lunge legs)

  2. `ComboThrust` (150 frames = 1.250s @ 120fps) -> `Melee.FullBody.Thrust.{Standard,LongGrip}`
     Covers ALL 7 greatsword-class weapons' normal 3-hit combo 3rd-hit thrust attack:
       - 1:1 aligned to `RuneSwordThrustRhythm` (LoadEnd=0.40s, ContactStart=0.48s, ExtensionEnd=0.58s, ContactEnd=0.64s, AttackEnd=1.25s)
       - Exact Contact/Release markers (0.48s / 0.64s) so `FPSBodyMeleeTiming::ContactSample` is a 1:1 identity map!

Storage compliance (WORKFLOW.md §4.1):
  - Script on D drive: `D:/FPS3D/FPSGAME/Tools/GreatswordThrust3P20261209/`
  - Large authored master JSONs on F drive: `F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/GreatswordThrust3P20261209/Masters/`
  - Manifest & telemetry on F drive: `F:/FPSGAMEData/ArtProduction/GreatswordThrust3P20261209/V1_20261209/`
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.spatial.transform import Rotation as R

PROJECT_ROOT = Path(r"D:\FPS3D\FPSGAME")
INPUTS_DIR = PROJECT_ROOT / "SourceAssets" / "HighlandThirdPerson20261106" / "Inputs"
NPZ_PATH = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight"
    r"\MotionsColabV2\Candidates\anna_judgment_pierce_v01.npz"
)
MASTERS_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Characters\GreatswordThrust3P20261209\Masters"
)
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\GreatswordThrust3P20261209\V1_20261209")
MASTERS_DIR.mkdir(parents=True, exist_ok=True)
PROD_DIR.mkdir(parents=True, exist_ok=True)

FPS = 120

# Exact SMPL-H 22-joint tree
SMPLH_PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19]
SMPLH_NAMES = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
S_IDX = {n: i for i, n in enumerate(SMPLH_NAMES)}

# Reflection mapping SMPL-H (+X left, +Y up, +Z fwd, RH) -> UE5 MetaHuman (+X left, +Y fwd, +Z up, LH)
S_SMPL_TO_UE = np.array([
    [1.0, 0.0, 0.0],
    [0.0, 0.0, 1.0],
    [0.0, 1.0, 0.0],
], dtype=np.float64)

# Reference leg/arm lengths (Kaitlin baseline from Anna Judgment Thrust)
REF_LEG_LEN = 81.34
REF_ARM_LEN = 49.03


# ---------------------------------------------------------------------------
# Math Utilities
# ---------------------------------------------------------------------------

def unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / max(1e-10, n)


def rot(m: np.ndarray) -> np.ndarray:
    c = m[:3, :3]
    return c / np.maximum(np.linalg.norm(c, axis=0), 1e-10)


def mat(row) -> np.ndarray:
    m = np.eye(4, dtype=np.float64)
    m[:3, 3] = row[:3]
    m[:3, :3] = R.from_quat(row[3:7]).as_matrix() * np.asarray(row[7:10], dtype=np.float64)
    return m


def rigid(p: np.ndarray, r: np.ndarray) -> np.ndarray:
    m = np.eye(4, dtype=np.float64)
    m[:3, 3] = p
    m[:3, :3] = r
    return m


def pack(m: np.ndarray) -> list[float]:
    q = R.from_matrix(rot(m)).as_quat()
    s = np.linalg.norm(m[:3, :3], axis=0)
    return [
        float(m[0, 3]), float(m[1, 3]), float(m[2, 3]),
        float(q[0]), float(q[1]), float(q[2]), float(q[3]),
        float(s[0]), float(s[1]), float(s[2]),
    ]


def smootherstep(e0: float, e1: float, x: float) -> float:
    t = float(np.clip((x - e0) / max(1e-8, e1 - e0), 0.0, 1.0))
    return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = float(np.clip((x - e0) / max(1e-8, e1 - e0), 0.0, 1.0))
    return t * t * (3.0 - 2.0 * t)


def mix_mat(a: np.ndarray, b: np.ndarray, t: float) -> np.ndarray:
    t = float(np.clip(t, 0.0, 1.0))
    ar = rot(a)
    br = rot(b)
    rv = R.from_matrix(ar.T @ br).as_rotvec()
    rr = ar @ R.from_rotvec(rv * t).as_matrix()
    out = rigid(a[:3, 3] * (1.0 - t) + b[:3, 3] * t, rr)
    sa = np.linalg.norm(a[:3, :3], axis=0)
    sb = np.linalg.norm(b[:3, :3], axis=0)
    out[:3, :3] *= (1.0 - t) * sa + t * sb
    return out


def mix_rot(r0: np.ndarray, r1: np.ndarray, t: float) -> np.ndarray:
    t = float(np.clip(t, 0.0, 1.0))
    rv = R.from_matrix(r0.T @ r1).as_rotvec()
    return r0 @ R.from_rotvec(rv * t).as_matrix()


def scale_rot(r_mat: np.ndarray, factor: float) -> np.ndarray:
    rv = R.from_matrix(r_mat).as_rotvec()
    return R.from_rotvec(rv * float(factor)).as_matrix()


def between(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = unit(a), unit(b)
    q = np.r_[np.cross(a, b), 1.0 + float(a @ b)]
    if np.linalg.norm(q) < 1e-8:
        axis = unit(np.cross(a, [0.0, 0.0, 1.0] if abs(a[2]) < 0.8 else [0.0, 1.0, 0.0]))
        return R.from_rotvec(axis * math.pi).as_matrix()
    return R.from_quat(q).as_matrix()


def basis(direction: np.ndarray, normal: np.ndarray) -> np.ndarray:
    x = unit(direction)
    z = unit(normal - x * float(x @ normal))
    return np.column_stack((x, np.cross(z, x), z))


def fk(local: list[np.ndarray], parents: list[int]) -> list[np.ndarray]:
    result = []
    for i, p in enumerate(parents):
        result.append(result[p] @ local[i] if p >= 0 else local[i].copy())
    return result


def to_local(world: list[np.ndarray], parents: list[int]) -> list[np.ndarray]:
    return [np.linalg.inv(world[p]) @ v if p >= 0 else v.copy() for p, v in zip(parents, world)]


def is_primary_bone(name: str) -> bool:
    return name in ("root", "pelvis", "head", "hand_r", "hand_l", "clavicle_r", "clavicle_l") or (
        name.startswith((
            "spine_", "neck_", "upperarm_", "lowerarm_", "thigh_", "calf_", "foot_", "ball_",
            "thumb_", "index_", "middle_", "ring_", "pinky_", "ik_",
        ))
        and not any(s in name for s in ("twist", "corrective", "_half_", "_correct", "_bck", "_fwd", "_in_", "_out_"))
    )


def gaussian_smooth_1d(arr: np.ndarray, window: int) -> np.ndarray:
    if window < 3 or arr.shape[0] < 5:
        return arr.copy()
    w = max(3, int(window) | 1)
    r = w // 2
    x = np.arange(-r, r + 1, dtype=np.float64)
    sigma = max(0.8, r / 2.0)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= k.sum()
    flat = arr.reshape(arr.shape[0], -1)
    out = np.zeros_like(flat)
    for c in range(flat.shape[1]):
        padded = np.pad(flat[:, c], (r, r), mode="edge")
        out[:, c] = np.convolve(padded, k, mode="valid")
    return out.reshape(arr.shape)


def weapon_frame(yaw_deg: float, elev_deg: float, roll_deg: float) -> np.ndarray:
    """Weapon world rotation: +Z = blade tip (+Y when yaw=0, elev=0), rotated around +Z by roll_deg."""
    a, b = math.radians(yaw_deg), math.radians(elev_deg)
    z = np.array([-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)], dtype=np.float64)
    x = np.array([math.cos(a), math.sin(a), 0.0], dtype=np.float64)
    return np.column_stack((x, np.cross(z, x), z)) @ R.from_euler("z", roll_deg, degrees=True).as_matrix()


# ---------------------------------------------------------------------------
# Role Timing Specs (exact contracts with UE5 C++ gameplay clocks!)
# ---------------------------------------------------------------------------

ROLE_SPECS = {
    # Highland Greatsword special mod (highland_ridge_piercer):
    # CounterLead=40/120 (0.3333s), Contact=42/120 (0.350s), Release=48/120 (0.400s),
    # Hold=36/120 (0.300s -> 0.700s), Recovery=0.700..1.600s -> 192 frames @ 120fps (EVEN!).
    "RidgeThrust": {
        "n_frames": 192,
        "duration": 1.600,
        "t_enter_end": 0.285,     # Crouched coil settled before charge seam
        "t_charge_seam": 40.0 / 120.0,  # 0.333333s exact Charge -> Release seam
        "t_contact": 42.0 / 120.0,      # 0.350000s Contact sync marker
        "t_release": 48.0 / 120.0,      # 0.400000s Release sync marker (full extension)
        "t_lunge_settle": 50.0 / 120.0, # 0.4167s crisp grounded lunge stomp right at impact!
        "t_hold_end": 84.0 / 120.0,     # 0.700000s exact 0.300s HoldSeconds end
        "t_recover_end": 1.560,         # Smooth return to exact ready pose by 1.56..1.60s
        # Piecewise time-map into Colab #1 grounded lunge frames (0..36)
        "colab_out_t": [0.0, 0.12, 0.25, 40.0 / 120.0, 44.0 / 120.0, 48.0 / 120.0, 66.0 / 120.0, 84.0 / 120.0, 1.600],
        "colab_src_f": [0.0,  7.5, 12.2, 13.5,         17.0,         20.5,         28.0,         36.0,         36.0],
        # Pre-load stride fraction during charge coil so 67ms release is explosive & grounded
        "coil_stride_frac": 0.60,
        "pelvis_drop_scale": 0.72,      # Heroic athletic crouch (not over-hunched on bare/cloth bodies!)
        "lunge_surge_cm": 9.0,
        # Compensated vs Anna's mount_kn + natural chest-line piercing height
        "extended_fwd_cm": 45.5,
        "extended_z_cm": -16.5,
        "overtravel_cm": 2.0,
        # Preparatory coil step lands 100% FLAT BEFORE Charge Apex (0.333s) -> ZERO floating foot while holding charge!
        # Lunge skim lifts briskly during 0.333..0.400s and stomps 100% FLAT right at Impact (0.400s)!
        "lf_prep_t0": 0.03, "lf_prep_t1": 0.27, "lf_prep_lift": 3.5,
        "lf_lunge_t0": 40.0 / 120.0, "lf_lunge_t1": 48.0 / 120.0, "lf_lunge_lift": 4.2,
        "rf_step_t0": 0.80, "rf_step_t1": 1.38,
    },
    # Greatsword normal 3-hit combo 3rd hit (`Melee.FullBody.Thrust`):
    # 152 frames @ 120fps = 1.266667s (152 = 8 x 19, divisible by 2/4/8 for UE 5.8 30Hz resampling safety!).
    # Contact/Release fractions match RuneSwordThrustRhythm (0.48/1.25=0.384, 0.64/1.25=0.512) 1:1
    # so `FPSBodyMeleeTiming::ContactSample` remains an exact 1:1 identity map!
    "ComboThrust": {
        "n_frames": 152,
        "duration": 152.0 / 120.0,
        "t_enter_end": 0.340 * (152.0 / 150.0),
        "t_charge_seam": 0.400 * (152.0 / 150.0),         # LoadEnd fraction = 0.320
        "t_contact": 0.480 * (152.0 / 150.0),             # ContactStart fraction = 0.384 exact!
        "t_release": 0.580 * (152.0 / 150.0),             # ExtensionEnd fraction = 0.464
        "t_lunge_settle": 0.580 * (152.0 / 150.0),        # Lunge stomp lands 100% flat right at peak pierce!
        "t_release_marker": 0.640 * (152.0 / 150.0),      # ContactEnd fraction = 0.512 exact!
        "t_hold_end": 0.720 * (152.0 / 150.0),            # Crisp combo hold before elliptical guard recovery
        "t_recover_end": 1.236,                           # Exact ready pose by 1.236..1.267s
        "colab_out_t": [x * (152.0 / 150.0) for x in (0.0, 0.14, 0.30, 0.40, 0.48, 0.58, 0.65, 0.72, 1.250)],
        "colab_src_f": [0.0,  7.5, 12.2, 13.5, 17.5, 21.5, 29.0, 36.0, 36.0],
        "coil_stride_frac": 0.48,
        "pelvis_drop_scale": 0.68,      # Athletic crouched combo lunge with proud warrior torso
        "lunge_surge_cm": 8.5,
        "extended_fwd_cm": 44.5,
        "extended_z_cm": -16.0,
        "overtravel_cm": 1.8,
        "lf_prep_t0": 0.04, "lf_prep_t1": 0.32, "lf_prep_lift": 3.5,
        "lf_lunge_t0": 0.400 * (152.0 / 150.0), "lf_lunge_t1": 0.575 * (152.0 / 150.0), "lf_lunge_lift": 4.5,
        "rf_step_t0": 0.76 * (152.0 / 150.0), "rf_step_t1": 1.14 * (152.0 / 150.0),
    },
}


# ---------------------------------------------------------------------------
# Load & Time-Warp Colab V2 #1 (`anna_judgment_pierce_v01.npz`)
# ---------------------------------------------------------------------------

def load_raw_colab_v1() -> dict:
    raw = np.load(str(NPZ_PATH), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    j3d = np.asarray(raw["joints3d"], dtype=np.float64).reshape(poses.shape[0], 22, 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0
    t_src = poses_body.shape[0]

    r_loc = np.zeros((t_src, 22, 3, 3), dtype=np.float64)
    for t in range(t_src):
        r_loc[t] = R.from_rotvec(poses_body[t]).as_matrix()
    r_glob = np.zeros_like(r_loc)
    for j in range(22):
        p = SMPLH_PARENTS[j]
        r_glob[:, j] = r_loc[:, j] if p < 0 else (r_glob[:, p] @ r_loc[:, j])

    r_ue = np.einsum("ij,tnjk,lk->tnil", S_SMPL_TO_UE, r_glob, S_SMPL_TO_UE)
    jw_ue = ((j3d + trans[:, None, :]) @ S_SMPL_TO_UE.T) * 100.0  # cm

    stride_xy = np.mean(jw_ue[18:36, S_IDX["L_Foot"], :2] - jw_ue[18:36, S_IDX["R_Foot"], :2], axis=0)
    lunge_yaw_deg = math.degrees(math.atan2(float(stride_xy[0]), float(stride_xy[1])))

    return {
        "R_ue": r_ue,
        "J_ue": jw_ue,
        "src_fps": src_fps,
        "src_frames": t_src,
        "lunge_yaw_deg": lunge_yaw_deg,
        "npz_sha256": hashlib.sha256(NPZ_PATH.read_bytes()).hexdigest(),
    }


def sample_colab_for_role(raw_colab: dict, spec: dict) -> dict:
    r_ue = raw_colab["R_ue"]
    jw_ue = raw_colab["J_ue"]
    t_src = raw_colab["src_frames"]
    n_frames = spec["n_frames"]
    n_samp = n_frames + 1

    t_arr = np.arange(n_samp, dtype=np.float64) / float(FPS)
    knots_t = np.asarray(spec["colab_out_t"], dtype=np.float64)
    knots_src = np.asarray(spec["colab_src_f"], dtype=np.float64)
    tau_arr = np.interp(t_arr, knots_t, knots_src)

    r_samp = np.zeros((n_samp, 22, 3, 3), dtype=np.float64)
    j_samp = np.zeros((n_samp, 22, 3), dtype=np.float64)
    for k, tau in enumerate(tau_arr):
        i0 = int(math.floor(tau))
        i1 = min(t_src - 1, i0 + 1)
        u = float(tau - i0)
        j_samp[k] = (1.0 - u) * jw_ue[i0] + u * jw_ue[i1]
        for j in range(22):
            r_samp[k, j] = mix_rot(r_ue[i0, j], r_ue[i1, j], u)

    # Align instantaneous heading cleanly onto +Y forward (identical to Anna Judgment Thrust!)
    sh_vec = j_samp[:, S_IDX["L_Shoulder"], :2] - j_samp[:, S_IDX["R_Shoulder"], :2]
    sh_yaw0 = math.atan2(float(sh_vec[0, 1]), float(sh_vec[0, 0]))
    for k in range(n_samp):
        cur_sh_yaw = math.atan2(float(sh_vec[k, 1]), float(sh_vec[k, 0]))
        excess_yaw = cur_sh_yaw - sh_yaw0
        ang = -excess_yaw * 0.85
        rz = R.from_euler("z", ang, degrees=False).as_matrix()
        piv = j_samp[k, 0].copy()
        j_samp[k] = (j_samp[k] - piv[None, :]) @ rz.T + piv[None, :]
        for j in range(22):
            r_samp[k, j] = rz @ r_samp[k, j]

    # Smooth subtle 30->120Hz stairsteps (window=9 @ 120Hz == ~37ms, equivalent to window=5 @ 60Hz)
    j_samp = gaussian_smooth_1d(j_samp, 9)
    for j in range(22):
        qs = R.from_matrix(r_samp[:, j]).as_quat()
        for k in range(1, n_samp):
            if float(qs[k] @ qs[k - 1]) < 0.0:
                qs[k] = -qs[k]
        qs = gaussian_smooth_1d(qs, 9)
        qs /= np.maximum(np.linalg.norm(qs, axis=-1, keepdims=True), 1e-10)
        r_samp[:, j] = R.from_quat(qs).as_matrix()

    return {"R": r_samp, "J": j_samp}


# ---------------------------------------------------------------------------
# 342-Bone Player Rig (Jason / Kaitlin x Standard / LongGrip)
# ---------------------------------------------------------------------------

class PlayerSwordRig:
    def __init__(self, data: dict):
        self.data = data
        self.names: list[str] = data["names"]
        self.parents: list[int] = data["parents"]
        self.ids: dict[str, int] = {n: i for i, n in enumerate(self.names)}

        self.ref = [mat(v) for v in data["rest"]]
        self.ref_local = to_local(self.ref, self.parents)

        self.ready = self.clean([mat(v) for v in data["ready"]])
        self.ready_local = to_local(self.ready, self.parents)

        # EXACT per-body, per-grip world weapon mount & relative left-hand grip from player rig!
        self.mount = mat(data["mount"])
        self.left_grip = mat(data["left_grip"])
        self.grips = {
            "r": np.linalg.inv(self.mount),
            "l": np.linalg.inv(self.mount) @ self.left_grip,
        }
        self.grip_dist_cm = float(np.linalg.norm(self.left_grip[:3, 3]))
        self.weapon_ready = self.ready[self.ids["hand_r"]] @ self.mount

        # Measured anatomical dimensions for proportional Jason/Kaitlin adaptation
        self.arm_len = float(
            np.linalg.norm(self.ready[self.ids["lowerarm_r"]][:3, 3] - self.ready[self.ids["upperarm_r"]][:3, 3])
            + np.linalg.norm(self.ready[self.ids["hand_r"]][:3, 3] - self.ready[self.ids["lowerarm_r"]][:3, 3])
        )
        self.leg_len = float(
            np.linalg.norm(self.ready[self.ids["calf_l"]][:3, 3] - self.ready[self.ids["thigh_l"]][:3, 3])
            + np.linalg.norm(self.ready[self.ids["foot_l"]][:3, 3] - self.ready[self.ids["calf_l"]][:3, 3])
        )
        self.arm_scale = self.arm_len / REF_ARM_LEN
        self.leg_scale = self.leg_len / REF_LEG_LEN

        self.foot_z_rest = {
            "l": float(self.ready[self.ids["foot_l"]][2, 3]),
            "r": float(self.ready[self.ids["foot_r"]][2, 3]),
        }
        # Exact local ball_r vector in foot_r space for 0.000 cm exact forefoot-pivoted heel lift!
        f_r_ready = self.ready[self.ids["foot_r"]]
        b_r_ready = self.ready[self.ids["ball_r"]]
        self.ball_r_local_in_foot = (np.linalg.inv(f_r_ready) @ b_r_ready)[:3, 3].copy()
        self.ball_z_rest = {
            "l": float(self.ready[self.ids["ball_l"]][2, 3]),
            "r": float(self.ready[self.ids["ball_r"]][2, 3]),
        }

        # Finger bones for micro grip-clench tightening (preserves exact wrapped fingers!)
        self.finger_bones: dict[str, list[tuple[int, float]]] = {"r": [], "l": []}
        for side in ("r", "l"):
            for fname in ("index", "middle", "ring", "pinky"):
                for seg, w in (("01", 0.7), ("02", 1.0), ("03", 0.8)):
                    bn = f"{fname}_{seg}_{side}"
                    if bn in self.ids:
                        self.finger_bones[side].append((self.ids[bn], w))
            for seg, w in (("02", 0.6), ("03", 0.5)):
                bn = f"thumb_{seg}_{side}"
                if bn in self.ids:
                    self.finger_bones[side].append((self.ids[bn], w))

        self.reset_state()

    def reset_state(self):
        self.previous_pole: dict[str, np.ndarray] = {}
        self.previous_twist: dict[str, float] = {}
        self.stats: list[dict] = []

    def clean(self, world: list[np.ndarray]) -> list[np.ndarray]:
        local = to_local(world, self.parents)
        local = [m if is_primary_bone(n) else self.ref_local[i].copy() for i, (n, m) in enumerate(zip(self.names, local))]
        return fk(local, self.parents)

    def propagate_children(self, pose: list[np.ndarray], local: list[np.ndarray], roots: set[int]) -> set[int]:
        affected = set(roots)
        for i, p in enumerate(self.parents):
            if p in affected:
                affected.add(i)
                if i not in roots:
                    pose[i] = pose[p] @ local[i]
        return affected

    def solve_arm(self, pose: list[np.ndarray], base: list[np.ndarray], local: list[np.ndarray],
                  side: str, target: np.ndarray, record: bool = False):
        """Anatomical 2-bone arm IK:
          - Bounded clavicle reach assist (<= 2.2 cm, zero bone stretch)
          - Bounded continuous elbow pole search minimizing wrist flexion & anti-chicken-wing
          - Pure 1-DOF elbow hinge
          - Progressive forearm twist: lowerarm_twist_02 (50%), lowerarm_twist_01 (100%), upperarm_twist_01 (-28%)
        """
        u, e, h = [self.ids[n + "_" + side] for n in ("upperarm", "lowerarm", "hand")]
        A, E, W = [base[i][:3, 3].copy() for i in (u, e, h)]
        T = target[:3, 3].copy()
        a = float(np.linalg.norm(E - A))
        b = float(np.linalg.norm(W - E))
        axis = unit(T - A)
        d = float(np.linalg.norm(T - A))

        clav_shift = 0.0
        max_reach = (a + b) * 0.985
        if d > max_reach:
            amount = d - max_reach
            if amount > 2.2:
                T = A + axis * (max_reach + 2.2)
                target = rigid(T, rot(target))
                amount = 2.2
            c = self.ids["clavicle_" + side]
            pose[c] = base[c].copy()
            pose[c][:3, 3] += axis * amount
            A = A + axis * amount
            d = float(np.linalg.norm(T - A))
            clav_shift = amount

        along = (a * a - b * b + d * d) / max(1e-8, 2.0 * d)
        height = math.sqrt(max(0.0, a * a - along * along))

        chest = self.ids["spine_03"]
        guide = rot(base[chest]) @ rot(self.ready[chest]).T @ np.array(
            [-1.0 if side == "r" else 1.0, -0.35, -1.8], dtype=np.float64
        )
        pole = unit(guide - axis * float(guide @ axis))
        other = unit(np.cross(axis, pole))

        neutral_hand = self.ref_local[h][:3, :3]
        lower_axis = unit(self.ref_local[h][:3, 3])
        desired = rot(target) @ neutral_hand.T @ lower_axis

        natural = pole.copy()
        last = self.previous_pole.get(side, pole)

        def elbow_pt(phi: float) -> np.ndarray:
            return A + along * axis + height * (math.cos(phi) * pole + math.sin(phi) * other)

        def score(phi: float) -> float:
            ep = elbow_pt(phi)
            arm_dir = unit(T - ep)
            p_vec = math.cos(phi) * pole + math.sin(phi) * other
            flex = 1.0 - float(np.clip(arm_dir @ desired, -1.0, 1.0))
            # Anatomical low-elbow ceiling: keeps BOTH elbows cleanly below shoulder height (-13 cm),
            # angling the upper arm downward so the right forearm drives nearly horizontally into the hilt!
            high = max(0.0, float(ep[2] - (A[2] - 13.0))) / a
            return 2.6 * flex + 0.55 * (1.0 - float(p_vec @ natural)) + 0.35 * (1.0 - float(p_vec @ last)) + 24.0 * high * high

        res = minimize_scalar(score, bounds=(-2.0, 2.0), method="bounded", options={"xatol": 1e-6})
        elbow = elbow_pt(float(res.x))
        new_pole = unit(elbow - A - axis * float((elbow - A) @ axis))
        self.previous_pole[side] = new_pole

        n0 = unit(np.cross(E - base[u][:3, 3], W - E))
        n1 = unit(np.cross(elbow - A, T - elbow))
        du = basis(elbow - A, n1) @ basis(E - base[u][:3, 3], n0).T
        dl = between(du @ (W - E), T - elbow) @ du

        pose[u] = rigid(A, du @ rot(base[u]))
        pose[e] = rigid(elbow, dl @ rot(base[e]))
        pose[h] = rigid(T, rot(target))

        affected = self.propagate_children(pose, local, {u, e, h})

        axis_fore = unit(T - elbow)
        nominal = rot(pose[e]) @ neutral_hand
        dq = R.from_matrix(rot(target) @ nominal.T).as_quat()
        angle = 2.0 * math.atan2(float(dq[:3] @ axis_fore), float(dq[3]))
        last_twist = self.previous_twist.get(side, 0.0)
        angle = last_twist + (angle - last_twist + math.pi) % (2.0 * math.pi) - math.pi
        self.previous_twist[side] = angle

        safe_angle = float(np.clip(angle, -math.radians(115.0), math.radians(115.0)))
        axis_upper = unit(elbow - A)
        for i in affected:
            n = self.names[i]
            if n.startswith("lowerarm_twist_") and n.endswith("_" + side):
                portion = 1.0 if "_01_" in n else 0.5
                pose[i][:3, :3] = R.from_rotvec(axis_fore * safe_angle * portion).as_matrix() @ pose[i][:3, :3]
            elif n == f"upperarm_twist_01_{side}":
                pose[i][:3, :3] = R.from_rotvec(axis_upper * (-0.28 * safe_angle)).as_matrix() @ pose[i][:3, :3]

        if record:
            wrist_flex_deg = float(np.degrees(np.arccos(np.clip(float(unit(T - elbow) @ desired), -1.0, 1.0))))
            elbow_bend_deg = float(np.degrees(np.arccos(np.clip(float(unit(elbow - A) @ unit(T - elbow)), -1.0, 1.0))))
            self.stats.append({
                "side": side,
                "wrist_flex_deg": wrist_flex_deg,
                "forearm_twist_deg": float(np.degrees(safe_angle)),
                "elbow_bend_deg": elbow_bend_deg,
                "elbow_dz_cm": float(elbow[2] - A[2]),
                "reach_ratio": float(d / (a + b)),
                "clav_shift_cm": float(clav_shift),
            })

    def solve_legs(self, pose: list[np.ndarray], base: list[np.ndarray], local: list[np.ndarray],
                   foot_targets: dict[str, np.ndarray], heel_pitch_r_deg: float):
        for side in ("r", "l"):
            u, e, h = [self.ids[n + "_" + side] for n in ("thigh", "calf", "foot")]
            A, E, W = [base[i][:3, 3].copy() for i in (u, e, h)]
            target = foot_targets[side]
            T = target[:3, 3].copy()
            a = float(np.linalg.norm(E - A))
            b = float(np.linalg.norm(W - E))
            axis = unit(T - A)
            d = min(float(np.linalg.norm(T - A)), (a + b) * 0.992)
            T = A + axis * d
            along = (a * a - b * b + d * d) / max(1e-8, 2.0 * d)
            old = unit(W - A)
            pole = unit(between(old, axis) @ unit(E - A - old * float((E - A) @ old)))
            # Keep knee pole cleanly forward (+Y) so knees never invert!
            if pole[1] < 0.15:
                fwd_hint = np.array([0.12 if side == "l" else -0.12, 1.0, 0.0], dtype=np.float64)
                pole = unit(fwd_hint - axis * float(fwd_hint @ axis))
            knee = A + axis * along + pole * math.sqrt(max(0.0, a * a - along * along))
            du = between(E - A, knee - A)
            dl = between(du @ (W - E), T - knee) @ du
            pose[u] = rigid(A, du @ rot(base[u]))
            pose[e] = rigid(knee, dl @ rot(base[e]))
            pose[h] = rigid(T, rot(target))
            self.propagate_children(pose, local, {u, e, h})

            # Counter-pitch right forefoot (`ball_r`) so toe stays flat on floor during trailing heel lift!
            if side == "r" and abs(heel_pitch_r_deg) > 1e-4 and "ball_r" in self.ids:
                bi = self.ids["ball_r"]
                counter_r = R.from_euler("x", heel_pitch_r_deg, degrees=True).as_matrix()
                pose[bi][:3, :3] = counter_r @ rot(pose[bi])
                self.propagate_children(pose, local, {bi})

    def apply_micro_finger_clench(self, local: list[np.ndarray], clench_alpha: float):
        if clench_alpha <= 1e-4:
            return
        for side in ("r", "l"):
            for idx, w in self.finger_bones[side]:
                r_ref = rot(self.ref_local[idx])
                r_cur = rot(local[idx])
                rv = R.from_matrix(r_ref.T @ r_cur).as_rotvec()
                extra = 1.0 + 0.065 * w * clench_alpha
                local[idx][:3, :3] = r_ref @ R.from_rotvec(rv * extra).as_matrix()


# ---------------------------------------------------------------------------
# Choreography Fusion: Colab #1 Grounded Lunge + Rigid 2H Player Thrust
# ---------------------------------------------------------------------------

def build_frame(rig: PlayerSwordRig, colab: dict, spec: dict, k: int, blade_roll_deg: float, record: bool = False):
    t = k / float(FPS)
    t_enter_end = spec["t_enter_end"]
    t_seam = spec["t_charge_seam"]
    t_rel = spec["t_release"]
    t_hold_end = spec["t_hold_end"]
    t_rec_end = spec["t_recover_end"]

    # Smooth C2 quintic phase envelopes (zero linear robotics, zero seam jerk!)
    w_enter = smootherstep(0.000, t_enter_end, t)
    w_release = smootherstep(t_seam, t_rel, t)
    w_recover = smootherstep(t_hold_end, t_rec_end, t)
    w_colab = w_enter * (1.0 - w_recover)

    # Smooth leg lunge envelope: starts firmly coiled (`coil_stride_frac`) BEFORE Charge Apex,
    # then drives explosively into full grounded lunge landing right at peak impact!
    w_lunge_drive = smootherstep(t_seam, spec["t_lunge_settle"], t)
    w_stride = w_enter * (spec["coil_stride_frac"] + (1.0 - spec["coil_stride_frac"]) * w_lunge_drive) * (1.0 - w_recover)

    R_c = colab["R"]
    J_c = colab["J"]

    # 1. Start from rig's exact ready pose (preserves ALL 30 native finger wraps!)
    local = [m.copy() for m in rig.ready_local]
    clench = smootherstep(0.14, t_seam, t) * (1.0 - smootherstep(t_hold_end, t_hold_end + 0.28, t))
    rig.apply_micro_finger_clench(local, clench)

    # 2. Pelvis & Spine driven by Colab #1's deep crouched lunge (scaled proportionally to Jason/Kaitlin!)
    pel0 = J_c[0, S_IDX["Pelvis"]]
    pel_k = J_c[k, S_IDX["Pelvis"]]
    lfoot_k = J_c[k, S_IDX["L_Foot"]]
    rfoot_k = J_c[k, S_IDX["R_Foot"]]
    foot_mid_xy = 0.5 * (lfoot_k[:2] + rfoot_k[:2])

    ls = rig.leg_scale
    pel_drop_z = float(np.clip((pel_k[2] - pel0[2]) * spec["pelvis_drop_scale"], -20.0, 2.0)) * ls
    pel_fwd_y = float(np.clip((pel_k[1] - foot_mid_xy[1]) * 0.55 + spec["lunge_surge_cm"] * w_release, -8.0, 16.0)) * ls
    pel_lat_x = float(np.clip((pel_k[0] - foot_mid_xy[0]) * 0.40, -7.0, 7.0)) * ls
    pel_shift = np.array([pel_lat_x, pel_fwd_y, pel_drop_z], dtype=np.float64) * w_colab

    dR_pel_raw = R_c[k, S_IDX["Pelvis"]] @ R_c[0, S_IDX["Pelvis"]].T
    pel_eul = R.from_matrix(dR_pel_raw).as_euler("xyz", degrees=True)
    pel_eul_clamped = np.array([
        float(np.clip(pel_eul[0] * 0.45, -10.0, 8.0)),  # athletic forward pelvis tilt (not hunched!)
        float(np.clip(pel_eul[1] * 0.22,  -5.0, 5.0)),
        float(np.clip(pel_eul[2] * 0.35, -14.0, 14.0)),
    ]) * w_colab
    dR_pel = R.from_euler("xyz", pel_eul_clamped, degrees=True).as_matrix()

    dR_sp_raw = (R_c[k, S_IDX["Spine3"]] @ R_c[0, S_IDX["Spine3"]].T) @ dR_pel_raw.T
    sp_eul = R.from_matrix(dR_sp_raw).as_euler("xyz", degrees=True)
    coil = w_enter * (1.0 - w_release)
    power = w_release * (1.0 - w_recover)
    boss_pitch = float(np.clip(sp_eul[0] * 0.36, -11.0, 5.0)) * w_colab - (6.5 * coil + 9.5 * power)
    boss_roll = float(np.clip(sp_eul[1] * 0.18, -4.5, 4.5)) * w_colab
    boss_yaw = (14.0 * coil - 14.0 * power)
    dR_sp_total = R.from_euler("xyz", [boss_pitch, boss_roll, boss_yaw], degrees=True).as_matrix()

    world = fk(local, rig.parents)
    i_pel = rig.ids["pelvis"]
    p_pel = rig.parents[i_pel]
    pel_world_r = dR_pel @ rot(world[i_pel])
    pel_world_p = world[i_pel][:3, 3] + pel_shift
    local[i_pel] = np.linalg.inv(world[p_pel]) @ rigid(pel_world_p, pel_world_r)

    sp_weights = [("spine_01", 0.22), ("spine_02", 0.24), ("spine_03", 0.24), ("spine_04", 0.18), ("spine_05", 0.12)]
    for sp_name, sw in sp_weights:
        world = fk(local, rig.parents)
        isp = rig.ids[sp_name]
        psp = rig.parents[isp]
        step_r = scale_rot(dR_sp_total, sw)
        local[isp][:3, :3] = rot(world[psp]).T @ step_r @ rot(world[psp]) @ local[isp][:3, :3]

    # Head & neck forward gaze stabilization (eyes locked onto target through crouch & lunge!)
    world = fk(local, rig.parents)
    for nk_name, nw in (("neck_01", 0.40), ("head", 0.60)):
        ink = rig.ids[nk_name]
        pnk = rig.parents[ink]
        cur_w = rot(world[ink])
        tgt_w = rot(rig.ready[ink])
        blended = mix_rot(cur_w, tgt_w, 0.78 * nw * w_colab)
        local[ink][:3, :3] = rot(world[pnk]).T @ blended
        world = fk(local, rig.parents)

    # 3. Ground-Flush Lunge Foot Targets (forefoot-pivoted right heel lift = ZERO toe clipping!)
    lf_rel = lfoot_k - np.array([foot_mid_xy[0], foot_mid_xy[1], 0.0])
    rf_rel = rfoot_k - np.array([foot_mid_xy[0], foot_mid_xy[1], 0.0])
    lf_target_xy = np.array([
        float(np.clip(lf_rel[0] * 0.62 + 12.0,  6.0, 26.0)) * ls,
        float(np.clip(lf_rel[1] * 0.84 + 10.0,  4.0, 44.0)) * ls,
    ], dtype=np.float64)
    rf_target_xy = np.array([
        float(np.clip(rf_rel[0] * 0.62 - 12.0, -26.0, -6.0)) * ls,
        float(np.clip(rf_rel[1] * 0.84 - 14.0, -48.0, -8.0)) * ls,
    ], dtype=np.float64)

    # Two crisp grounded step arcs for left foot:
    #   1) Prep widen-step finishes 100% FLAT BEFORE Charge Apex (0.0 cm hover during Heavy Charge hold!)
    #   2) Explosive lunge skim stomps 100% FLAT right at Peak Impact (0.0 cm hover at Contact/Hold!)
    lf_prep_lift = spec["lf_prep_lift"] * math.sin(math.pi * smoothstep(spec["lf_prep_t0"], spec["lf_prep_t1"], t))
    lf_lunge_lift = spec["lf_lunge_lift"] * math.sin(math.pi * smoothstep(spec["lf_lunge_t0"], spec["lf_lunge_t1"], t))
    lf_step_lift = max(lf_prep_lift, lf_lunge_lift) * (1.0 - w_recover)
    rf_step_lift = 5.0 * math.sin(math.pi * smoothstep(spec["rf_step_t0"], spec["rf_step_t1"], t))

    heel_pitch_r_deg = 14.0 * w_release * (1.0 - w_recover)

    foot_targets = {}
    for side, tgt_xy, lift in (("l", lf_target_xy, lf_step_lift), ("r", rf_target_xy, rf_step_lift)):
        f_ready = rig.ready[rig.ids["foot_" + side]]
        w_f = w_stride if side == "l" else w_colab
        foot_rot = rot(f_ready)
        extra_z = 0.0
        if side == "r" and heel_pitch_r_deg > 1e-4:
            foot_rot = R.from_euler("x", -heel_pitch_r_deg, degrees=True).as_matrix() @ foot_rot
            # EXACT rigid pivot around ball_r so forefoot stays at ball_z_rest to 0.000 cm!
            z_before = float((rot(f_ready) @ rig.ball_r_local_in_foot)[2])
            z_after = float((foot_rot @ rig.ball_r_local_in_foot)[2])
            extra_z = z_before - z_after
        pos = np.array([
            f_ready[0, 3] * (1.0 - w_f) + tgt_xy[0] * w_f,
            f_ready[1, 3] * (1.0 - w_f) + tgt_xy[1] * w_f,
            rig.foot_z_rest[side] + lift + extra_z,
        ], dtype=np.float64)
        foot_targets[side] = rigid(pos, foot_rot)

    # 4. Rigid Two-Handed Greatsword Path W(t) in Live Shoulder Space
    base = fk(local, rig.parents)
    shoulders = np.mean([base[rig.ids["upperarm_" + s]][:3, 3] for s in ("r", "l")], axis=0)
    ascl = rig.arm_scale

    # A) Coiled Charge Apex: tucked outside right ribs on the horizontal piercing rail (zero bust/armor clip,
    #    horizontal driving forearm behind the hilt, blade dead-level forward along +Y)!
    w_loaded = rigid(
        shoulders + np.array([-17.0 * ascl, 29.0 * ascl, -18.5 * ascl], dtype=np.float64),
        weapon_frame(yaw_deg=-4.0, elev_deg=3.0, roll_deg=blade_roll_deg),
    )
    # B) Full Piercing Extension: driven straight forward dead-level along +Y at chest height!
    overtravel = spec["overtravel_cm"] * math.sin(math.pi * smoothstep(t_rel, t_hold_end, t))
    w_extended = rigid(
        shoulders + np.array([
            -3.5 * ascl,
            (spec["extended_fwd_cm"] + overtravel) * ascl,
            spec["extended_z_cm"] * ascl,
        ], dtype=np.float64),
        weapon_frame(yaw_deg=0.0, elev_deg=1.5, roll_deg=blade_roll_deg),
    )

    # 4-phase sword trajectory (exact Anna Judgment Thrust kinematics!)
    if t < t_seam:
        u_load = smootherstep(0.000, t_enter_end, t)
        hang_pull = 1.5 * smootherstep(t_enter_end, t_seam, t)
        w_cur = mix_mat(rig.weapon_ready, w_loaded, u_load)
        w_cur[:3, 3] += np.array([-0.8 * hang_pull, -1.2 * hang_pull, -0.5 * hang_pull]) * ascl
    elif t < t_hold_end:
        u_thrust = smootherstep(t_seam, t_rel, t)
        w_cur = mix_mat(w_loaded, w_extended, u_thrust)
        # Subtle axial impact resonance tremor during hold (matches pose-contact.md & Anna!)
        if t >= t_rel:
            dt_hold = t - t_rel
            trem = math.exp(-9.0 * dt_hold) * math.sin(dt_hold * 48.0)
            w_cur[:3, 3] += np.array([0.0, 0.42 * trem, 0.18 * trem])
    else:
        u_rec = smootherstep(t_hold_end, t_rec_end, t)
        w_cur = mix_mat(w_extended, rig.weapon_ready, u_rec)
        # Elliptical outer-low S-arc recovery (never robotic linear reversal!)
        arc = math.sin(math.pi * u_rec)
        w_cur[:3, 3] += np.array([-6.0 * arc, -3.5 * arc, -5.0 * arc]) * ascl

    # 5. Rigid Two-Handed Sword-Group Reach Clamp (NEVER stretches bones or detaches hand_l!)
    for _ in range(10):
        for side in ("r", "l"):
            u_i, e_i, h_i = [rig.ids[n + "_" + side] for n in ("upperarm", "lowerarm", "hand")]
            sh = base[u_i][:3, 3]
            arm_len = float(np.linalg.norm(base[e_i][:3, 3] - sh) + np.linalg.norm(base[h_i][:3, 3] - base[e_i][:3, 3]))
            tgt = (w_cur @ rig.grips[side])[:3, 3]
            dist = float(np.linalg.norm(tgt - sh))
            if dist > arm_len * 0.955:
                w_cur[:3, 3] -= unit(tgt - sh) * (dist - arm_len * 0.955)
            elif dist < arm_len * 0.30:
                w_cur[:3, 3] += np.array([0.0, arm_len * 0.30 - dist, 0.0])

    # 6. Solve Grounded Legs & Both Arms
    pose = [m.copy() for m in base]
    rig.solve_legs(pose, base, local, foot_targets, heel_pitch_r_deg)
    for side in ("r", "l"):
        rig.solve_arm(pose, base, local, side, w_cur @ rig.grips[side], record=record)

    # Sync auxiliary IK effector bones (`ik_hand_r/l`, `ik_foot_r/l`)
    for kind in ("hand", "foot"):
        for side in ("r", "l"):
            src_i = rig.ids[f"{kind}_{side}"]
            ik_i = rig.ids.get(f"ik_{kind}_{side}")
            if ik_i is not None:
                pose[ik_i] = pose[src_i] @ np.linalg.inv(base[src_i]) @ base[ik_i]

    return pose, w_cur


def choose_optimal_blade_roll(data: dict, colab: dict, spec: dict) -> float:
    """Search single continuous blade roll across [-180, 180] deg (3 deg step) minimizing
    total wrist flexion, forearm twist, and arm over-reach across BOTH arms."""
    best = None
    n_f = spec["n_frames"]
    sample_ts = [
        spec["t_enter_end"] * 0.6,
        spec["t_charge_seam"],
        0.5 * (spec["t_charge_seam"] + spec["t_release"]),
        spec["t_release"],
        0.5 * (spec["t_release"] + spec["t_hold_end"]),
        spec["t_hold_end"],
        0.65 * spec["t_hold_end"] + 0.35 * spec["t_recover_end"],
        0.35 * spec["t_hold_end"] + 0.65 * spec["t_recover_end"],
    ]
    sample_ks = [int(round(ts * FPS)) for ts in sample_ts]
    sample_ks = [max(0, min(n_f, k)) for k in sample_ks]

    for roll_deg in range(-180, 181, 3):
        rig = PlayerSwordRig(data)
        cost = 0.0
        for k in sample_ks:
            build_frame(rig, colab, spec, k, float(roll_deg), record=True)
        for s in rig.stats:
            cost += (
                (s["wrist_flex_deg"] ** 2)
                + 0.08 * (s["forearm_twist_deg"] ** 2)
                + 22.0 * max(0.0, s["elbow_dz_cm"] + 11.5) ** 2
                + 80.0 * max(0.0, s["reach_ratio"] - 0.95) ** 2
            )
        if best is None or cost < best[0]:
            best = (cost, float(roll_deg))
    assert best is not None
    return best[1]


def author_one(kind: str, grip: str, role: str, raw_colab: dict) -> dict:
    spec = ROLE_SPECS[role]
    colab = sample_colab_for_role(raw_colab, spec)
    input_path = INPUTS_DIR / f"{kind}-{grip}.json"
    data = json.loads(input_path.read_text(encoding="utf-8"))

    best_roll = choose_optimal_blade_roll(data, colab, spec)
    rig = PlayerSwordRig(data)
    n_frames = spec["n_frames"]
    tracks: dict[str, list[list[float]]] = {n: [] for n in rig.names}
    prev_q: dict[str, np.ndarray] = {}

    grip_errors = []
    min_foot_z = 999.0
    min_ball_z = 999.0
    blade_fwd_at_rel = None
    seam_delta_deg = 0.0
    prev_hr_rot = None

    k_seam = int(round(spec["t_charge_seam"] * FPS))
    k_rel = int(round(spec["t_release"] * FPS))

    for k in range(n_frames + 1):
        pose, w_cur = build_frame(rig, colab, spec, k, best_roll, record=True)

        hr = pose[rig.ids["hand_r"]]
        hl = pose[rig.ids["hand_l"]]
        hl_expected = hr @ rig.left_grip
        grip_errors.append(float(np.linalg.norm(hl[:3, 3] - hl_expected[:3, 3])))

        min_foot_z = min(min_foot_z, float(pose[rig.ids["foot_l"]][2, 3]), float(pose[rig.ids["foot_r"]][2, 3]))
        min_ball_z = min(min_ball_z, float(pose[rig.ids["ball_l"]][2, 3]), float(pose[rig.ids["ball_r"]][2, 3]))

        if k == k_seam:
            prev_hr_rot = rot(hr)
        elif k == k_seam + 1 and prev_hr_rot is not None:
            seam_delta_deg = float(np.degrees(np.linalg.norm(R.from_matrix(prev_hr_rot.T @ rot(hr)).as_rotvec())))

        if k == k_rel:
            blade_fwd_at_rel = [round(float(x), 4) for x in unit(w_cur[:3, 2])]

        local_out = to_local(pose, rig.parents)
        for name, m in zip(rig.names, local_out):
            v = pack(m)
            q = np.asarray(v[3:7], dtype=np.float64)
            if name in prev_q and float(q @ prev_q[name]) < 0.0:
                q = -q
            prev_q[name] = q
            v[3:7] = [float(q[0]), float(q[1]), float(q[2]), float(q[3])]
            tracks[name].append(v)

    asset_name = (
        f"A_Highland3P_{kind}_{grip}_RidgeThrust"
        if role == "RidgeThrust"
        else f"A_Sword3P_{kind}_{grip}_ComboThrust"
    )
    out_json = MASTERS_DIR / f"{asset_name}.json"

    payload = {
        "asset_name": asset_name,
        "kind": kind,
        "grip": grip,
        "role": role,
        "mesh": data["mesh"],
        "fps": FPS,
        "num_frames": n_frames,
        "duration_sec": round(spec["duration"], 6),
        "contact_sec": round(spec["t_contact"], 6),
        "release_sec": round(spec.get("t_release_marker", spec["t_release"]), 6),
        "charge_seam_sec": round(spec["t_charge_seam"], 6),
        "expected_grip_dist_cm": round(rig.grip_dist_cm, 4),
        "blade_roll_deg": best_roll,
        "source_colab_npz": str(NPZ_PATH),
        "source_colab_sha256": raw_colab["npz_sha256"],
        "source_colab_seed": 411,
        "source_rig_json": str(input_path),
        "tracks": tracks,
    }
    raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    out_json.write_bytes(raw_bytes)
    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    max_wrist_r = max(s["wrist_flex_deg"] for s in rig.stats if s["side"] == "r")
    max_wrist_l = max(s["wrist_flex_deg"] for s in rig.stats if s["side"] == "l")
    max_twist_r = max(abs(s["forearm_twist_deg"]) for s in rig.stats if s["side"] == "r")
    max_twist_l = max(abs(s["forearm_twist_deg"]) for s in rig.stats if s["side"] == "l")
    max_reach = max(s["reach_ratio"] for s in rig.stats)
    max_clav = max(s["clav_shift_cm"] for s in rig.stats)

    summary = {
        "asset_name": asset_name,
        "kind": kind,
        "grip": grip,
        "role": role,
        "master_json": str(out_json),
        "master_sha256": sha256,
        "fps": FPS,
        "num_frames": n_frames,
        "duration_sec": spec["duration"],
        "contact_sec": payload["contact_sec"],
        "release_sec": payload["release_sec"],
        "blade_roll_deg": best_roll,
        "expected_grip_dist_cm": round(rig.grip_dist_cm, 4),
        "max_grip_err_cm": round(max(grip_errors), 6),
        "max_wrist_flex_r_deg": round(max_wrist_r, 2),
        "max_wrist_flex_l_deg": round(max_wrist_l, 2),
        "max_forearm_twist_r_deg": round(max_twist_r, 2),
        "max_forearm_twist_l_deg": round(max_twist_l, 2),
        "max_reach_ratio": round(max_reach, 4),
        "max_clav_shift_cm": round(max_clav, 3),
        "min_foot_z_cm": round(min_foot_z, 3),
        "min_ball_z_cm": round(min_ball_z, 3),
        "seam_step_hand_r_deg": round(seam_delta_deg, 2),
        "blade_dir_at_peak": blade_fwd_at_rel,
    }
    print(
        f"[OK] {asset_name:44s} roll={best_roll:+5.1f} "
        f"gripErr={summary['max_grip_err_cm']:.5f}cm "
        f"wristR/L={max_wrist_r:4.1f}/{max_wrist_l:4.1f}deg "
        f"twistR/L={max_twist_r:4.1f}/{max_twist_l:4.1f}deg "
        f"reach={max_reach:.3f} ballZ>={min_ball_z:.2f}cm "
        f"bladePeak={blade_fwd_at_rel}",
        flush=True,
    )
    return summary


def main():
    t0 = time.time()
    print("[1/2] Loading Anna Judgment Thrust Colab V2 #1 (seed 411)...")
    raw_colab = load_raw_colab_v1()
    print(f"      NPZ frames={raw_colab['src_frames']} @ {raw_colab['src_fps']}fps, aligned yaw={raw_colab['lunge_yaw_deg']:+.2f} deg")

    print("[2/2] Authoring 8 player 3P thrust masters (Jason/Kaitlin x Standard/LongGrip x RidgeThrust/ComboThrust)...")
    results = []
    for role in ("RidgeThrust", "ComboThrust"):
        for kind in ("Jason", "Kaitlin"):
            for grip in ("Standard", "LongGrip"):
                results.append(author_one(kind, grip, role, raw_colab))

    manifest = {
        "feature": "GreatswordThrust3P20261209",
        "source_motion": "BlueCrystalKnight A_Anna_JudgmentThrust (Colab HY-Motion V2 #1 seed 411)",
        "source_npz": str(NPZ_PATH),
        "source_npz_sha256": raw_colab["npz_sha256"],
        "script_path": str(Path(__file__).resolve()),
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "elapsed_sec": round(time.time() - t0, 2),
        "entries": results,
    }
    manifest_path = PROD_DIR / "authored_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] 8/8 masters authored in {manifest['elapsed_sec']}s -> {manifest_path}")


if __name__ == "__main__":
    main()
