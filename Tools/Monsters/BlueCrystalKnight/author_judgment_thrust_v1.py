"""Author 60fps Skill 2 「裁决重击 (A_Anna_JudgmentThrust)」 for Boss 侵蚀骑士·Анна (SK_BlueCrystalKnight)
by fusing:
  1. User-selected Colab HY-Motion 1.0 V2 candidate #1 (`anna_judgment_pierce_v01.npz`, seed 411)
     — deep crouched charge coil, explosive grounded forward lunge stride, low athletic pelvis & torso drive;
  2. Native FPSGAME `Kaitlin-LongGrip` 342-bone `metahuman_base_skel` exact two-handed sword grip,
     all 30 finger wrap curls, 1-DOF elbow hinge, bounded wrist-flex minimization, and progressive
     forearm twist distribution (`lowerarm_twist_02` 50% / `lowerarm_twist_01` 100%) per FPSGAME motion &
     arms skills (`ue5-motion-workflow`, `grip-arm-refinement.md`, `pose-contact.md`, `video-fit-thrust-handoff.md`).

Output:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalKnight/MotionsColabV2/Masters/
    - A_Anna_JudgmentThrust_60fps.json   (108 frames = 1.800s @ 60fps, EVEN frame count, 342 bones)
    - A_Anna_JudgmentThrust_telemetry.json
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar
from scipy.spatial.transform import Rotation as R

# Paths
NPZ_PATH = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight"
    r"\MotionsColabV2\Candidates\anna_judgment_pierce_v01.npz"
)
KAITLIN_INPUT_PATH = Path(
    r"D:\FPS3D\FPSGAME\SourceAssets\HighlandThirdPerson20261106\Inputs\Kaitlin-LongGrip.json"
)
OUT_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight"
    r"\MotionsColabV2\Masters"
)
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_JSON = OUT_DIR / "A_Anna_JudgmentThrust_60fps.json"
OUT_TELEM = OUT_DIR / "A_Anna_JudgmentThrust_telemetry.json"

FPS = 60
N_FRAMES = 108  # 1.800s @ 60fps (EVEN frame count for UE 5.8 variable frame stripping safety!)
DURATION = N_FRAMES / float(FPS)

# Exact SMPL-H 22-joint tree
SMPLH_PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19]
SMPLH_NAMES = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
S_IDX = {n: i for i, n in enumerate(SMPLH_NAMES)}

# Reflection matrix mapping SMPL-H (+X left, +Y up, +Z fwd, RH) -> UE5 Kaitlin (+X left, +Y fwd, +Z up, LH)
# det(S) = -1, S^T = S, S^2 = I => R_ue = S @ R_smpl @ S has det = +1 and preserves pitch/yaw/roll exactly!
S_SMPL_TO_UE = np.array([
    [1.0, 0.0, 0.0],
    [0.0, 0.0, 1.0],
    [0.0, 1.0, 0.0],
], dtype=np.float64)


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
    return [float(m[0, 3]), float(m[1, 3]), float(m[2, 3]),
            float(q[0]), float(q[1]), float(q[2]), float(q[3]),
            float(s[0]), float(s[1]), float(s[2])]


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
    """Weapon world rotation matrix: +Z = blade tip direction (along +Y when yaw=0, elev=0),
    +X/+Y = crossguard/flat rotated by `roll_deg` around blade axis +Z."""
    a, b = math.radians(yaw_deg), math.radians(elev_deg)
    z = np.array([-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)], dtype=np.float64)
    x = np.array([math.cos(a), math.sin(a), 0.0], dtype=np.float64)
    return np.column_stack((x, np.cross(z, x), z)) @ R.from_euler("z", roll_deg, degrees=True).as_matrix()


# ---------------------------------------------------------------------------
# Load & Time-Warp Colab V2 #1 (`anna_judgment_pierce_v01.npz`)
# ---------------------------------------------------------------------------

def load_colab_v1_motion() -> dict:
    """Load #1 SMPL-H .npz, align its lunge axis cleanly onto UE5 +Y forward, and resample to
    N_FRAMES + 1 (109 samples @ 60fps = 1.800s) with exact combat phase knots:
      - 0.000..0.433s (f=0..26, JudgmentCharge 0..24%): Upright -> #1's deep crouched right-hip coil + apex hang
      - 0.433..0.650s (f=26..39, JudgmentThrust 0.00..0.18s): Explosive grounded forward lunge (#1 f=14..21)
      - 0.650..1.067s (f=39..64, JudgmentThrust 0.18..0.54s): Deep grounded lunge thrust hold (#1 f=21..36, skipping #1 overhead f=42..63!)
      - 1.067..1.800s (f=64..108, JudgmentThrust 0.54..1.15s): Smooth grounded recovery back to upright guard
    """
    raw = np.load(str(NPZ_PATH), allow_pickle=True)
    poses = np.asarray(raw["poses"], dtype=np.float64)
    if poses.ndim == 2:
        poses = poses.reshape(poses.shape[0], -1, 3)
    poses_body = poses[:, :22, :]
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
    j3d = np.asarray(raw["joints3d"], dtype=np.float64).reshape(poses.shape[0], 22, 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0
    T_src = poses_body.shape[0]

    # Global rotations in SMPL-H space -> UE5 space (cm, +X left, +Y fwd, +Z up)
    R_loc = np.zeros((T_src, 22, 3, 3), dtype=np.float64)
    for t in range(T_src):
        R_loc[t] = R.from_rotvec(poses_body[t]).as_matrix()
    R_glob = np.zeros_like(R_loc)
    for j in range(22):
        p = SMPLH_PARENTS[j]
        R_glob[:, j] = R_loc[:, j] if p < 0 else (R_glob[:, p] @ R_loc[:, j])

    # Transform to UE5 basis (+X left, +Y fwd, +Z up) in centimeters
    R_ue = np.einsum("ij,tnjk,lk->tnil", S_SMPL_TO_UE, R_glob, S_SMPL_TO_UE)
    jw_ue = ((j3d + trans[:, None, :]) @ S_SMPL_TO_UE.T) * 100.0  # (T_src, 22, 3) cm

    # Compute #1's actual lunge heading at peak lunge (f=18..36):
    # Foot stride vector (L_Foot - R_Foot) in XY plane!
    stride_xy = np.mean(jw_ue[18:36, S_IDX["L_Foot"], :2] - jw_ue[18:36, S_IDX["R_Foot"], :2], axis=0)
    lunge_yaw = math.atan2(float(stride_xy[0]), float(stride_xy[1]))  # radians off +Y toward +X
    # Rotate lunge frames clockwise around Z by +lunge_yaw so stride points DEAD STRAIGHT along +Y!
    # Wait: vector (sin a, cos a) rotated by Rz(+a) -> (sin a cos a - cos a sin a, sin^2 a + cos^2 a) = (0, 1)!
    # Let's verify: Rz(theta) @ [x, y] = [x cos - y sin, x sin + y cos].
    # For [sin a, cos a]: x cos(a) - y sin(a) = 0, x sin(a) + y cos(a) = 1 -> YES, +lunge_yaw!
    align_deg = math.degrees(lunge_yaw)

    # Piecewise monotonic time-map into #1's best grounded frames (0..36, then smooth blend into upright ready!)
    # Notice we sample #1 continuously across f=0..36 for frames 0..64, then smoothly recover from f=36 back to ready!
    knots_out_f = np.array([0.0,  10.0, 20.0, 26.0, 32.0, 39.0, 50.0, 64.0, 108.0], dtype=np.float64)
    knots_src_f = np.array([0.0,   7.5, 12.2, 13.5, 16.5, 20.5, 28.0, 36.0,  36.0], dtype=np.float64)

    n_samp = N_FRAMES + 1
    f_arr = np.arange(n_samp, dtype=np.float64)
    tau_arr = np.interp(f_arr, knots_out_f, knots_src_f)

    # Resample joints & rotations with SLERP
    R_samp = np.zeros((n_samp, 22, 3, 3), dtype=np.float64)
    J_samp = np.zeros((n_samp, 22, 3), dtype=np.float64)
    for k, tau in enumerate(tau_arr):
        i0 = int(math.floor(tau))
        i1 = min(T_src - 1, i0 + 1)
        u = float(tau - i0)
        J_samp[k] = J_samp[k] = (1.0 - u) * jw_ue[i0] + u * jw_ue[i1]
        for j in range(22):
            R_samp[k, j] = mix_rot(R_ue[i0, j], R_ue[i1, j], u)

    # Smoothly align #1's instantaneous facing/lunge heading onto UE5 +Y forward at EVERY frame!
    # Measure #1's actual shoulder line (L_Shoulder - R_Shoulder) at each frame: when facing +Y,
    # L_Shoulder - R_Shoulder points along +X (angle = 0). If rotated by +alpha toward -X/+Y,
    # Rz(-alpha) restores shoulders cleanly along +X so torso NEVER over-twists past anatomical bounds!
    sh_vec = J_samp[:, S_IDX["L_Shoulder"], :2] - J_samp[:, S_IDX["R_Shoulder"], :2]
    sh_yaw0 = math.atan2(float(sh_vec[0, 1]), float(sh_vec[0, 0]))
    for k in range(n_samp):
        cur_sh_yaw = math.atan2(float(sh_vec[k, 1]), float(sh_vec[k, 0]))
        # Smoothly blend from removing excess drift (>20 deg) so #1's natural ~15-20 deg combat coil stays alive,
        # while the +59.5 deg diagonal lunge heading aligns cleanly straight down +Y!
        excess_yaw = cur_sh_yaw - sh_yaw0
        ang = -excess_yaw * 0.85
        Rz = R.from_euler("z", ang, degrees=False).as_matrix()
        piv = J_samp[k, 0].copy()
        J_samp[k] = (J_samp[k] - piv[None, :]) @ Rz.T + piv[None, :]
        for j in range(22):
            R_samp[k, j] = Rz @ R_samp[k, j]

    # Smooth subtle jitter (window=5 preserves explosive lunge punch while removing 30->60Hz stairsteps)
    J_samp = gaussian_smooth_1d(J_samp, 5)
    for j in range(22):
        qs = R.from_matrix(R_samp[:, j]).as_quat()
        for k in range(1, n_samp):
            if float(qs[k] @ qs[k - 1]) < 0.0:
                qs[k] = -qs[k]
        qs = gaussian_smooth_1d(qs, 5)
        qs /= np.maximum(np.linalg.norm(qs, axis=-1, keepdims=True), 1e-10)
        R_samp[:, j] = R.from_quat(qs).as_matrix()

    return {
        "R": R_samp,       # (109, 22, 3, 3) UE5 world rotations
        "J": J_samp,       # (109, 22, 3)    UE5 world joint positions (cm)
        "lunge_yaw_deg": align_deg,
        "src_fps": src_fps,
        "src_frames": T_src,
    }


# ---------------------------------------------------------------------------
# 342-Bone Native Kaitlin Rig + Exact 2H Highland Greatsword Grip & Wrist IK
# ---------------------------------------------------------------------------

class AnnaKnightRig:
    def __init__(self, data: dict):
        self.data = data
        self.names: list[str] = data["names"]
        self.parents: list[int] = data["parents"]
        self.ids: dict[str, int] = {n: i for i, n in enumerate(self.names)}

        self.ref = [mat(v) for v in data["rest"]]
        self.ref_local = to_local(self.ref, self.parents)

        self.ready = self.clean([mat(v) for v in data["ready"]])
        self.ready_local = to_local(self.ready, self.parents)

        # Exact BlueCrystalKnight.cpp SavedSwordRelTransform (rigid unit-scale basis for hand IK;
        # BlueCrystalKnight scales SwordBladeMesh by 1.04 visually without changing bone scales!)
        R_kn = np.array([
            [-0.960115,  0.268182, -0.079107],
            [-0.256159, -0.957075, -0.135609],
            [-0.112079, -0.109936,  0.987599],
        ], dtype=np.float64)
        # Re-orthonormalize via SVD to machine precision
        U, _, Vt = np.linalg.svd(R_kn)
        R_kn = U @ Vt
        if np.linalg.det(R_kn) < 0:
            U[:, -1] *= -1
            R_kn = U @ Vt
        self.mount_kn = rigid(np.array([-6.20, 1.55, 9.59], dtype=np.float64), R_kn)

        # Exact Kaitlin LongGrip relative left hand transform (`hand_l = hand_r @ left_grip`):
        # Guarantees hand_r @ z=-9.38cm (under winged guard) and hand_l @ z=-20.76cm (above Gale Oath pommel)!
        self.left_grip = mat(data["left_grip"])
        self.grips = {
            "r": np.linalg.inv(self.mount_kn),
            "l": np.linalg.inv(self.mount_kn) @ self.left_grip,
        }

        self.weapon_ready = self.ready[self.ids["hand_r"]] @ self.mount_kn
        self.foot_z_rest = 0.5 * (self.ready[self.ids["foot_l"]][2, 3] + self.ready[self.ids["foot_r"]][2, 3])
        self.ready_pelvis = self.ready[self.ids["pelvis"]][:3, 3].copy()
        self.ready_shoulders = np.mean(
            [self.ready[self.ids["upperarm_" + s]][:3, 3] for s in ("r", "l")], axis=0
        )

        # Finger bone list for micro grip-clench tightening (zero penetration, preserves Kaitlin-LongGrip wrap!)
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
        """Anatomical 2-bone arm IK with:
          - Bounded clavicle reach assist (<= 2.2 cm, never stretches bones)
          - Bounded continuous elbow pole search minimizing wrist flexion & high-elbow chicken-wing
          - Pure 1-DOF elbow hinge (zero off-hinge twist)
          - Progressive forearm twist split: lowerarm_twist_02 (50%), lowerarm_twist_01 (100%)
            + gentle upperarm_twist_01 (-30%) anti-pinch shoulder roll
          - All 15 finger bones + metacarpals inherit locked hand target cleanly!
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
            if amount > 2.4:
                # Pull target slightly back into anatomical comfort instead of snapping shoulder
                T = A + axis * (max_reach + 2.4)
                target = rigid(T, rot(target))
                amount = 2.4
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
            [-1.0 if side == "r" else 1.0, -0.08, -1.2], dtype=np.float64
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
            high = max(0.0, float(ep[2] - (A[2] - 2.0))) / a
            return 5.0 * flex + 0.30 * (1.0 - float(p_vec @ natural)) + 0.35 * (1.0 - float(p_vec @ last)) + 10.0 * high * high

        res = minimize_scalar(score, bounds=(-1.8, 1.8), method="bounded", options={"xatol": 1e-6})
        elbow = elbow_pt(float(res.x))
        new_pole = unit(elbow - A - axis * float((elbow - A) @ axis))
        self.previous_pole[side] = new_pole

        # Pure 1-DOF elbow hinge rotation
        n0 = unit(np.cross(E - base[u][:3, 3], W - E))
        n1 = unit(np.cross(elbow - A, T - elbow))
        du = basis(elbow - A, n1) @ basis(E - base[u][:3, 3], n0).T
        dl = between(du @ (W - E), T - elbow) @ du

        pose[u] = rigid(A, du @ rot(base[u]))
        pose[e] = rigid(elbow, dl @ rot(base[e]))
        pose[h] = rigid(T, rot(target))

        affected = self.propagate_children(pose, local, {u, e, h})

        # Unwrapped forearm twist decomposed cleanly across native twist bones (ZERO wrist candy-wrap!)
        axis_fore = unit(T - elbow)
        nominal = rot(pose[e]) @ neutral_hand
        dq = R.from_matrix(rot(target) @ nominal.T).as_quat()
        angle = 2.0 * math.atan2(float(dq[:3] @ axis_fore), float(dq[3]))
        last_twist = self.previous_twist.get(side, 0.0)
        angle = last_twist + (angle - last_twist + math.pi) % (2.0 * math.pi) - math.pi
        self.previous_twist[side] = angle

        # Soft anatomical forearm twist guard (clamp extreme >115 deg visually if ever encountered)
        safe_angle = float(np.clip(angle, -math.radians(115.0), math.radians(115.0)))
        axis_upper = unit(elbow - A)
        for i in affected:
            n = self.names[i]
            if n.startswith("lowerarm_twist_") and n.endswith("_" + side):
                portion = 1.0 if "_01_" in n else 0.5
                pose[i][:3, :3] = R.from_rotvec(axis_fore * safe_angle * portion).as_matrix() @ pose[i][:3, :3]
            elif n == f"upperarm_twist_01_{side}":
                # Gentle shoulder anti-pinch counter-twist
                pose[i][:3, :3] = R.from_rotvec(axis_upper * (-0.28 * safe_angle)).as_matrix() @ pose[i][:3, :3]

        if record:
            wrist_flex_deg = float(np.degrees(np.arccos(np.clip(float(unit(T - elbow) @ desired), -1.0, 1.0))))
            elbow_bend_deg = float(np.degrees(np.arccos(np.clip(float(unit(elbow - A) @ unit(T - elbow)), -1.0, 1.0))))
            self.stats.append({
                "side": side,
                "wrist_flex_deg": wrist_flex_deg,
                "forearm_twist_deg": float(np.degrees(safe_angle)),
                "elbow_bend_deg": elbow_bend_deg,
                "reach_ratio": float(d / (a + b)),
                "clav_shift_cm": float(clav_shift),
            })

    def solve_legs(self, pose: list[np.ndarray], base: list[np.ndarray], local: list[np.ndarray],
                   foot_targets: dict[str, np.ndarray]):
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
            # Keep knee pole cleanly forward (+Y) so knees NEVER invert backward!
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

    def apply_micro_finger_clench(self, local: list[np.ndarray], clench_alpha: float):
        """Subtle +5° finger tightening during charge apex & piercing thrust impact
        on top of Kaitlin-LongGrip's exact wrapped grip curls (preserves zero-penetration grip!)."""
        if clench_alpha <= 1e-4:
            return
        for side in ("r", "l"):
            for idx, w in self.finger_bones[side]:
                # Amplify each finger joint's curl relative to ref_local by +6% at full clench!
                r_ref = rot(self.ref_local[idx])
                r_cur = rot(local[idx])
                rv = R.from_matrix(r_ref.T @ r_cur).as_rotvec()
                extra = 1.0 + 0.065 * w * clench_alpha
                local[idx][:3, :3] = r_ref @ R.from_rotvec(rv * extra).as_matrix()


# ---------------------------------------------------------------------------
# Choreography Fusion: Colab #1 Body/Lunge + Rigid 2H Highland Thrust
# ---------------------------------------------------------------------------

def build_frame(rig: AnnaKnightRig, colab: dict, k: int, blade_roll_deg: float, record: bool = False):
    """Evaluate exact 342-bone pose at frame k (0..N_FRAMES) combining Colab #1's organic crouched
    lunge kinematics with Kaitlin-LongGrip's rigid two-handed greatsword grip & wrist/finger IK."""
    t = k / float(FPS)  # 0.000..1.800s

    # Phase envelopes (all smooth C2 quintic transitions, zero mechanical stop-start!)
    # JudgmentCharge: 0.000..0.433s (f=0..26)
    # JudgmentThrust: 0.433..1.800s (f=26..108)
    w_enter   = smootherstep(0.00, 0.24, t)          # 0 -> 1 entering crouched coil
    w_release = smootherstep(0.433, 0.650, t)        # 0 -> 1 explosive lunge thrust (ActionElapsed 0..0.18s!)
    w_hold    = smootherstep(0.650, 0.760, t) * (1.0 - smootherstep(1.020, 1.120, t))
    w_recover = smootherstep(1.067, 1.760, t)        # 0 -> 1 smooth elliptical return to ready guard

    # Envelope for Colab #1 body motion: 0 at f=0, 1 across charge & lunge hold, 0 at f=108
    w_colab = w_enter * (1.0 - w_recover)

    R_c = colab["R"]  # (109, 22, 3, 3)
    J_c = colab["J"]  # (109, 22, 3)

    # 1. Start from Kaitlin-LongGrip exact ready pose (preserves ALL 30 finger wraps!)
    local = [m.copy() for m in rig.ready_local]
    clench = smootherstep(0.20, 0.42, t) * (1.0 - smootherstep(1.02, 1.35, t))
    rig.apply_micro_finger_clench(local, clench)

    # 2. Pelvis position & rotation driven by Colab #1's deep crouch & forward lunge surge!
    #    Keep animation in-place (centered horizontally around stride midpoint so C++ JudgmentLungeSpeed
    #    owns world travel cleanly without double-sliding!).
    pel0 = J_c[0, S_IDX["Pelvis"]]
    pel_k = J_c[k, S_IDX["Pelvis"]]
    lfoot_k = J_c[k, S_IDX["L_Foot"]]
    rfoot_k = J_c[k, S_IDX["R_Foot"]]
    foot_mid_xy = 0.5 * (lfoot_k[:2] + rfoot_k[:2])

    # Dynamic pelvis drop from #1 (scaled 0.82x for heavy plate armor silhouette & comfortable knee clearance)
    pel_drop_z = float(np.clip((pel_k[2] - pel0[2]) * 0.80, -20.0, 2.0))
    # Forward surge relative to foot midpoint (+5 cm during charge coil, +12 cm driving into lunge!)
    pel_fwd_y = float(np.clip((pel_k[1] - foot_mid_xy[1]) * 0.55 + 9.0 * w_release, -8.0, 16.0))
    pel_lat_x = float(np.clip((pel_k[0] - foot_mid_xy[0]) * 0.40, -7.0, 7.0))

    pel_shift = np.array([pel_lat_x, pel_fwd_y, pel_drop_z], dtype=np.float64) * w_colab

    # Relative rotations from #1 (f=k vs f=0) mapped cleanly into Kaitlin's world frame,
    # extracting clean pitch & bounded roll/yaw so shoulders stay level & athletic (zero over-twist)!
    dR_pel_raw = R_c[k, S_IDX["Pelvis"]] @ R_c[0, S_IDX["Pelvis"]].T
    pel_eul = R.from_matrix(dR_pel_raw).as_euler("xyz", degrees=True)
    pel_eul_clamped = np.array([
        float(np.clip(pel_eul[0] * 0.55, -14.0, 10.0)),  # subtle pelvis pitch into crouch/lunge
        float(np.clip(pel_eul[1] * 0.25,  -6.0,  6.0)),  # level hips (no wild tilt)
        float(np.clip(pel_eul[2] * 0.35, -14.0, 14.0)),  # natural hip coil
    ]) * w_colab
    dR_pel = R.from_euler("xyz", pel_eul_clamped, degrees=True).as_matrix()

    # Spine pitch/yaw/roll: combine #1's organic crouch lean with clean two-handed thrust biomechanics:
    #   +Z yaw pulls RIGHT shoulder (-X) BACK (-Y) -> coiled right-hip charge!
    #   -Z yaw drives RIGHT shoulder (-X) FORWARD (+Y) behind upper hilt while bracing LEFT shoulder back!
    dR_sp_raw = (R_c[k, S_IDX["Spine3"]] @ R_c[0, S_IDX["Spine3"]].T) @ dR_pel_raw.T
    sp_eul = R.from_matrix(dR_sp_raw).as_euler("xyz", degrees=True)
    coil = w_enter * (1.0 - w_release)
    power = w_release * (1.0 - w_recover)
    boss_pitch = float(np.clip(sp_eul[0] * 0.45, -16.0, 6.0)) * w_colab - (9.0 * coil + 13.0 * power)
    boss_roll  = float(np.clip(sp_eul[1] * 0.20,  -5.0, 5.0)) * w_colab
    boss_yaw   = (14.0 * coil - 14.0 * power)
    dR_sp_total = R.from_euler("xyz", [boss_pitch, boss_roll, boss_yaw], degrees=True).as_matrix()

    # Apply pelvis shift & rotation
    world = fk(local, rig.parents)
    i_pel = rig.ids["pelvis"]
    p_pel = rig.parents[i_pel]
    pel_world_r = dR_pel @ rot(world[i_pel])
    pel_world_p = world[i_pel][:3, 3] + pel_shift
    local[i_pel] = np.linalg.inv(world[p_pel]) @ rigid(pel_world_p, pel_world_r)

    # Distribute spine delta smoothly across spine_01..05 (anatomical heavy-armor spine flex!)
    sp_weights = [("spine_01", 0.22), ("spine_02", 0.24), ("spine_03", 0.24), ("spine_04", 0.18), ("spine_05", 0.12)]
    for sp_name, sw in sp_weights:
        world = fk(local, rig.parents)
        isp = rig.ids[sp_name]
        psp = rig.parents[isp]
        step_r = scale_rot(dR_sp_total, sw)
        local[isp][:3, :3] = rot(world[psp]).T @ step_r @ rot(world[psp]) @ local[isp][:3, :3]

    # Head & neck gaze lock: counter-pitch/counter-yaw 75% back toward ready upright forward gaze
    # so Anna's glowing sapphire visor ALWAYS locks menacingly onto the player during deep crouch & lunge!
    world = fk(local, rig.parents)
    for nk_name, nw in (("neck_01", 0.40), ("head", 0.60)):
        ink = rig.ids[nk_name]
        pnk = rig.parents[ink]
        cur_w = rot(world[ink])
        tgt_w = rot(rig.ready[ink])
        blended = mix_rot(cur_w, tgt_w, 0.78 * nw * w_colab)
        local[ink][:3, :3] = rot(world[pnk]).T @ blended
        world = fk(local, rig.parents)

    # 3. Ground-Flush Lunge Foot Targets driven by Colab #1's athletic lunge stride!
    #    In #1: Left foot strides far forward (+Y), Right foot braces back (-Y) with wide athletic stance!
    lf_rel = (lfoot_k - np.array([foot_mid_xy[0], foot_mid_xy[1], 0.0]))
    rf_rel = (rfoot_k - np.array([foot_mid_xy[0], foot_mid_xy[1], 0.0]))
    # Scale stride to Kaitlin's leg length (0.86x keeps both legs comfortably bent without hyperextension!)
    lf_target_xy = np.array([
        float(np.clip(lf_rel[0] * 0.62 + 12.0,  6.0, 26.0)),
        float(np.clip(lf_rel[1] * 0.84 + 10.0,  4.0, 44.0)),
    ], dtype=np.float64)
    rf_target_xy = np.array([
        float(np.clip(rf_rel[0] * 0.62 - 12.0, -26.0, -6.0)),
        float(np.clip(rf_rel[1] * 0.84 - 14.0, -48.0, -8.0)),
    ], dtype=np.float64)

    # Subtle natural foot lift during lunge takeoff step (f=14..28) & recovery step-back (f=68..96) -> ZERO skating!
    lf_step_lift = 7.5 * math.sin(math.pi * smoothstep(0.24, 0.48, t)) * (1.0 - w_recover)
    rf_step_lift = 6.0 * math.sin(math.pi * smoothstep(1.12, 1.56, t))

    foot_targets = {}
    for side, tgt_xy, lift in (("l", lf_target_xy, lf_step_lift), ("r", rf_target_xy, rf_step_lift)):
        f_ready = rig.ready[rig.ids["foot_" + side]]
        pos = np.array([
            f_ready[0, 3] * (1.0 - w_colab) + tgt_xy[0] * w_colab,
            f_ready[1, 3] * (1.0 - w_colab) + tgt_xy[1] * w_colab,
            rig.foot_z_rest + lift,
        ], dtype=np.float64)
        # Keep planted foot flat on ground; slight natural heel-lift pitch (+14 deg) on trailing right foot at deep lunge
        foot_rot = rot(f_ready)
        if side == "r":
            heel_pitch = 14.0 * w_release * (1.0 - w_recover)
            foot_rot = R.from_euler("x", -heel_pitch, degrees=True).as_matrix() @ foot_rot
        foot_targets[side] = rigid(pos, foot_rot)

    # 4. Rigid Two-Handed Highland Greatsword Path W(t) guided by Colab #1's organic impulse!
    #    Compute live shoulder midpoint AFTER crouch/lunge torso pose so weapon stays naturally anchored to chest!
    base = fk(local, rig.parents)
    shoulders = np.mean([base[rig.ids["upperarm_" + s]][:3, 3] for s in ("r", "l")], axis=0)

    # Extract subtle organic Z/Y velocity modulation from #1's right hand so timing breathes organically!
    # Three anchor weapon poses in live shoulder space:
    #  A) Coiled Charge (f=20..26, JudgmentCharge apex): tucked beside right hip/ribs with clean waist clearance
    #     for the corrupted crystal left gauntlet & Gale Oath pommel, sword aimed menacingly forward!
    w_loaded = rigid(
        shoulders + np.array([-14.0, 31.0, -22.5], dtype=np.float64),
        weapon_frame(yaw_deg=-4.0, elev_deg=5.0, roll_deg=blade_roll_deg),
    )
    #  B) Full Piercing Thrust (f=39..64, JudgmentThrust hitbox 0.18..0.54s):
    #     Driven straight forward horizontally along +Y at chest height (Z ~100-106 cm during deep crouch lunge!),
    #     keeping right wrist comfortable & blade dead-level into the player's torso!
    overtravel = 2.5 * math.sin(math.pi * smoothstep(0.62, 0.96, t))
    w_extended = rigid(
        shoulders + np.array([-3.5, 48.0 + overtravel, -13.5], dtype=np.float64),
        weapon_frame(yaw_deg=0.0, elev_deg=1.5, roll_deg=blade_roll_deg),
    )

    # Compose smooth 4-phase sword trajectory:
    #   Phase 1 (0.00..0.433s): ready -> coiled right-hip charge (with slight anticipation dip)
    #   Phase 2 (0.433..0.650s): coiled -> explosive straight horizontal thrust along +Y!
    #   Phase 3 (0.650..1.067s): crisp piercing hold + slight recoil tremor
    #   Phase 4 (1.067..1.800s): elliptical outer-low S-arc recovery back to ready guard (NEVER linear reversal!)
    if t < 0.433:
        u_load = smootherstep(0.00, 0.34, t)
        # Subtle breathing coil tighten during 0.34..0.433s apex hang
        hang_pull = 1.6 * smootherstep(0.34, 0.433, t)
        w_cur = mix_mat(rig.weapon_ready, w_loaded, u_load)
        w_cur[:3, 3] += np.array([-0.8 * hang_pull, -1.2 * hang_pull, -0.6 * hang_pull])
    elif t < 1.067:
        # Smooth C2 quintic explosive thrust: 0.433 -> 0.650s (zero derivative seam jerk at f=26->27!)
        u_thrust = smootherstep(0.433, 0.650, t)
        w_cur = mix_mat(w_loaded, w_extended, u_thrust)
        # Subtle impact resonance tremor during hold (0.66..0.92s, +/-0.4cm along thrust axis, matching pose-contact.md!)
        if 0.65 <= t <= 0.98:
            trem = math.exp(-8.0 * (t - 0.65)) * math.sin((t - 0.65) * 48.0)
            w_cur[:3, 3] += np.array([0.0, 0.45 * trem, 0.20 * trem])
    else:
        u_rec = smootherstep(1.067, 1.760, t)
        w_cur = mix_mat(w_extended, rig.weapon_ready, u_rec)
        # Elliptical outer-low S-arc offset so blade sweeps gracefully right & slightly down while rising to guard!
        arc = math.sin(math.pi * u_rec)
        w_cur[:3, 3] += np.array([-7.5 * arc, -4.0 * arc, -5.5 * arc])

    # 5. Rigid Two-Handed Sword-Group Reach Clamp (from HighlandThirdPerson20261106/author.py!)
    #    Adjusts hilt translation slightly if either arm exceeds 95.5% reach — NEVER stretches bones or detaches hand_l!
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

    # 6. Solve Grounded Legs & Both Arms (rigid 2H grip + 1-DOF elbow + progressive forearm twist!)
    pose = [m.copy() for m in base]
    rig.solve_legs(pose, base, local, foot_targets)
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


def choose_optimal_blade_roll(data: dict, colab: dict) -> float:
    """Search a single continuous blade roll across [-180, 180] deg minimizing total wrist flexion
    and forearm twist across BOTH arms throughout charge, thrust, and recovery."""
    best = None
    sample_ks = [18, 26, 32, 39, 50, 64, 84]
    for roll_deg in range(-180, 181, 5):
        rig = AnnaKnightRig(data)
        cost = 0.0
        for k in sample_ks:
            build_frame(rig, colab, k, float(roll_deg), record=True)
        for s in rig.stats:
            # Penalize wrist flexion heavily, plus extreme forearm twist and high reach
            cost += (s["wrist_flex_deg"] ** 2) + 0.06 * (s["forearm_twist_deg"] ** 2) + 80.0 * max(0.0, s["reach_ratio"] - 0.95) ** 2
        if best is None or cost < best[0]:
            best = (cost, float(roll_deg))
    assert best is not None
    return best[1]


def main():
    print("[1/3] Loading Colab V2 #1 (anna_judgment_pierce_v01.npz) & Kaitlin-LongGrip 342-bone rig...")
    colab = load_colab_v1_motion()
    data = json.loads(KAITLIN_INPUT_PATH.read_text(encoding="utf-8"))
    print(f"      #1 aligned lunge yaw: {colab['lunge_yaw_deg']:+.2f} deg -> dead straight +Y forward")

    print("[2/3] Optimizing continuous blade roll for minimum wrist flexion & forearm twist...")
    best_roll = choose_optimal_blade_roll(data, colab)
    print(f"      Optimal continuous blade roll = {best_roll:+.1f} deg")

    print("[3/3] Baking 108 frames (1.800s @ 60fps, 342 bones) with exact 2H grip & wrist/finger IK...")
    rig = AnnaKnightRig(data)
    tracks: dict[str, list[list[float]]] = {n: [] for n in rig.names}
    prev_q: dict[str, np.ndarray] = {}

    grip_errors = []
    min_foot_zs = []
    max_blade_fwd_y = -1.0
    blade_fwd_at_39 = None
    blade_fwd_at_50 = None

    for k in range(N_FRAMES + 1):
        pose, w_cur = build_frame(rig, colab, k, best_roll, record=True)

        # Verify rigid 2H grip exactness (`hand_l` vs `hand_r @ left_grip`)
        hr = pose[rig.ids["hand_r"]]
        hl = pose[rig.ids["hand_l"]]
        hl_expected = hr @ rig.left_grip
        grip_err = float(np.linalg.norm(hl[:3, 3] - hl_expected[:3, 3]))
        grip_errors.append(grip_err)

        min_foot_zs.append(min(float(pose[rig.ids["foot_l"]][2, 3]), float(pose[rig.ids["foot_r"]][2, 3])))
        blade_dir = unit(w_cur[:3, 2])
        if float(blade_dir[1]) > max_blade_fwd_y:
            max_blade_fwd_y = float(blade_dir[1])
        if k == 39:
            blade_fwd_at_39 = [round(float(x), 4) for x in blade_dir]
        if k == 50:
            blade_fwd_at_50 = [round(float(x), 4) for x in blade_dir]

        local = to_local(pose, rig.parents)
        for n, m in zip(rig.names, local):
            v = pack(m)
            q = np.array(v[3:7], dtype=np.float64)
            if n in prev_q and float(q @ prev_q[n]) < 0.0:
                q = -q
            prev_q[n] = q
            v[3:7] = [float(q[0]), float(q[1]), float(q[2]), float(q[3])]
            tracks[n].append(v)

    # Aggregate wrist/elbow/twist quality gates
    r_stats = [s for s in rig.stats if s["side"] == "r"]
    l_stats = [s for s in rig.stats if s["side"] == "l"]

    def summarize(st: list[dict]) -> dict:
        twists = [s["forearm_twist_deg"] for s in st]
        max_tw_step = max((abs(twists[i] - twists[i - 1]) for i in range(1, len(twists))), default=0.0)
        return {
            "max_wrist_flex_deg": round(max(s["wrist_flex_deg"] for s in st), 2),
            "mean_wrist_flex_deg": round(sum(s["wrist_flex_deg"] for s in st) / len(st), 2),
            "min_forearm_twist_deg": round(min(twists), 2),
            "max_forearm_twist_deg": round(max(twists), 2),
            "max_forearm_twist_step_deg": round(max_tw_step, 2),
            "min_elbow_bend_deg": round(min(s["elbow_bend_deg"] for s in st), 2),
            "max_reach_ratio": round(max(s["reach_ratio"] for s in st), 4),
            "max_clav_shift_cm": round(max(s["clav_shift_cm"] for s in st), 3),
        }

    # Check start/end continuity with ready pose (f=0 vs f=108)
    end_diffs = []
    for bn in ("pelvis", "spine_03", "hand_r", "hand_l", "foot_r", "foot_l"):
        p0 = np.array(tracks[bn][0][:3])
        p1 = np.array(tracks[bn][-1][:3])
        end_diffs.append(float(np.linalg.norm(p1 - p0)))

    payload = {
        "asset_name": "A_Anna_JudgmentThrust",
        "mesh": "/Game/Monsters/MineZombies/BlueCrystalKnight/Meshes/SK_BlueCrystalKnight.SK_BlueCrystalKnight",
        "fps": FPS,
        "num_frames": N_FRAMES,
        "length": DURATION,
        "source_colab_npz": str(NPZ_PATH),
        "source_colab_seed": 411,
        "blade_roll_deg": best_roll,
        "tracks": tracks,
    }
    OUT_JSON.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")

    telem = {
        "asset_name": "A_Anna_JudgmentThrust",
        "fps": FPS,
        "num_frames": N_FRAMES,
        "duration_sec": DURATION,
        "charge_seam_frame": 26,
        "charge_seam_sec": round(26 / float(FPS), 4),
        "source_colab_npz": str(NPZ_PATH),
        "source_colab_sha256": hashlib.sha256(NPZ_PATH.read_bytes()).hexdigest(),
        "lunge_yaw_align_deg": round(colab["lunge_yaw_deg"], 2),
        "blade_roll_deg": best_roll,
        "max_2h_grip_error_cm": round(max(grip_errors), 6),
        "min_foot_z_cm": round(min(min_foot_zs), 3),
        "rest_foot_z_cm": round(rig.foot_z_rest, 3),
        "blade_dir_frame39_impact_open": blade_fwd_at_39,
        "blade_dir_frame50_apex_hold": blade_fwd_at_50,
        "start_end_max_pos_diff_cm": round(max(end_diffs), 4),
        "right_arm": summarize(r_stats),
        "left_arm": summarize(l_stats),
    }
    OUT_TELEM.write_text(json.dumps(telem, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\n=== QUALITY GATE TELEMETRY ===")
    print(json.dumps(telem, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
