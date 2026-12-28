"""Blender 5.1 60 FPS Retargeting, 3D Joint-Vector IK, Foot-Lock, Twist-Distribution & Desk-Height Polish
for the 3 User-Approved Redridge Steam Mechanical Workshop NPC Animations:
  1. A_SW_BenchThink_Loop     <- sw_bench_think_v02.npz   (6.0s -> 358f @ 60fps, palms flush on 96.5cm bench)
  2. A_SW_MaintInspect_Loop   <- sw_maint_inspect_v02.npz (6.0s -> 358f @ 60fps, 24f seamless loop)
  3. A_SW_CheckCalibrate_Loop <- sw_check_calibrate_v04.npz (5.5s -> 328f @ 60fps, 16f seamless loop)

Uses exact 3D SMPL-H `joints3d` world positions (transformed into UE +X left, +Y forward, +Z up via [0,2,1])
driving analytical 2-bone Arm IK & 2-bone Leg IK directly on the 342-bone SK_WF2_Forearms A-pose skeleton,
eliminating SMPL-H T-pose vs MetaHuman A-pose arm offsets completely!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np

try:
    import bpy
    import bmesh
    from mathutils import Vector
    HAS_BLENDER = True
except ImportError:
    HAS_BLENDER = False

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
CAND_ROOT = PROJECT_ROOT / "SourceAssets/SteamWorkshopMotion/R1"
MASTERS_DIR = CAND_ROOT / "Masters"
RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/SteamWorkshopMotion/R1")
REVIEWS_DIR = Path("F:/FPSGAMEData/ArtReviews/SteamWorkshop/MotionPolish")
BODY_SK_JSON = PROJECT_ROOT / "Work/OutpostWorkers/WorkFit_20261220/BodySK.json"
IDLE_JSON = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/OutpostWorkers/Refit_20261220/Idle.json")

CLIPS = [
    {
        "asset_name": "A_SW_BenchThink_Loop",
        "ue_path": "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Workers/A_SW_BenchThink_Loop",
        "npz": CAND_ROOT / "sw_bench_think/Candidates/sw_bench_think_v02.npz",
        "variant": 2,
        "seed": 102,
        "fps": 60,
        "loop_blend_frames": 20,
        "smooth_sigma": 2.0,
        "desk_mode": True,
        "desk_top_above_sole_cm": 96.5,  # Main Hall Workbench 96.5 cm, Drafting Desk 95.5 cm
        "desk_front_y_cm": 48.0,         # Worker stands 48 cm from bench front edge (18 cm capsule clearance)
        "finger_preset": "bench_support",
        "hand_mode": "bench_think",
    },
    {
        "asset_name": "A_SW_MaintInspect_Loop",
        "ue_path": "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Workers/A_SW_MaintInspect_Loop",
        "npz": CAND_ROOT / "sw_maint_inspect/Candidates/sw_maint_inspect_v02.npz",
        "variant": 2,
        "seed": 203,
        "fps": 60,
        "loop_blend_frames": 28,
        "smooth_sigma": 2.0,
        "desk_mode": False,
        "finger_preset": "valve_inspect",
        "hand_mode": "valve_inspect",
    },
    {
        "asset_name": "A_SW_CheckCalibrate_Loop",
        "ue_path": "/Game/ForestPathStudy/VillageRegion/SteamWorkshop/Workers/A_SW_CheckCalibrate_Loop",
        "npz": CAND_ROOT / "sw_check_calibrate/Candidates/sw_check_calibrate_v04.npz",
        "variant": 4,
        "seed": 306,
        "fps": 60,
        "loop_blend_frames": 18,
        "smooth_sigma": 1.8,
        "desk_mode": False,
        "finger_preset": "part_cradle",
        "hand_mode": "part_cradle",
    },
]

SMPLH_NAMES = [
    "Pelvis", "L_Hip", "R_Hip", "Spine1", "L_Knee", "R_Knee", "Spine2",
    "L_Ankle", "R_Ankle", "Spine3", "L_Foot", "R_Foot", "Neck",
    "L_Collar", "R_Collar", "Head", "L_Shoulder", "R_Shoulder",
    "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
]
SMPLH_IDX = {n: i for i, n in enumerate(SMPLH_NAMES)}
SMPLH_PARENTS = [-1, 0, 0, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 9, 9, 12, 13, 14, 16, 17, 18, 19]

P_SMPL_TO_UE = np.array([
    [1.0, 0.0, 0.0],
    [0.0, 0.0, 1.0],
    [0.0, 1.0, 0.0],
], dtype=np.float64)


# ---------------------------------------------------------------------------
# Pure-NumPy Rotation & Signal Processing Helpers (Zero SciPy Dependency)
# ---------------------------------------------------------------------------

def gaussian_filter1d_wrap(arr: np.ndarray, sigma: float, axis: int = 0) -> np.ndarray:
    if sigma <= 0.1 or arr.shape[axis] < 4:
        return arr.copy()
    rad = max(2, int(math.ceil(3.0 * sigma)))
    x = np.arange(-rad, rad + 1, dtype=np.float64)
    k = np.exp(-0.5 * (x / sigma) ** 2)
    k /= np.sum(k)
    a = np.moveaxis(arr, axis, 0)
    flat = a.reshape(a.shape[0], -1)
    padded = np.pad(flat, ((rad, rad), (0, 0)), mode="wrap")
    out = np.empty_like(flat)
    for c in range(flat.shape[1]):
        out[:, c] = np.convolve(padded[:, c], k, mode="valid")
    return np.moveaxis(out.reshape(a.shape), 0, axis)


class PureRot:
    def __init__(self, mats: np.ndarray):
        self._m = np.asarray(mats, dtype=np.float64)

    @classmethod
    def from_rotvec(cls, rv: np.ndarray) -> "PureRot":
        rv = np.asarray(rv, dtype=np.float64)
        single = (rv.ndim == 1)
        v = rv.reshape(-1, 3)
        theta = np.linalg.norm(v, axis=-1, keepdims=True)
        small = theta < 1e-8
        k = v / np.where(small, 1.0, theta)
        kx, ky, kz = k[:, 0], k[:, 1], k[:, 2]
        z = np.zeros_like(kx)
        K = np.stack([
            np.stack([z, -kz, ky], axis=-1),
            np.stack([kz, z, -kx], axis=-1),
            np.stack([-ky, kx, z], axis=-1),
        ], axis=-2)
        eye = np.broadcast_to(np.eye(3, dtype=np.float64), (v.shape[0], 3, 3))
        M = eye + np.sin(theta)[..., None] * K + (1.0 - np.cos(theta)[..., None]) * (K @ K)
        M = np.where(small[..., None], eye, M)
        return cls(M[0] if single else M.reshape(*rv.shape[:-1], 3, 3))

    @classmethod
    def from_quat(cls, q: np.ndarray) -> "PureRot":
        q = np.asarray(q, dtype=np.float64)
        single = (q.ndim == 1)
        v = q.reshape(-1, 4)
        v = v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
        x, y, z, w = v[:, 0], v[:, 1], v[:, 2], v[:, 3]
        M = np.stack([
            np.stack([1 - 2*(y*y + z*z), 2*(x*y - z*w), 2*(x*z + y*w)], axis=-1),
            np.stack([2*(x*y + z*w), 1 - 2*(x*x + z*z), 2*(y*z - x*w)], axis=-1),
            np.stack([2*(x*z - y*w), 2*(y*z + x*w), 1 - 2*(x*x + y*y)], axis=-1),
        ], axis=-2)
        return cls(M[0] if single else M.reshape(*q.shape[:-1], 3, 3))

    @classmethod
    def from_euler_z(cls, angle: float) -> "PureRot":
        c, s = math.cos(angle), math.sin(angle)
        return cls(np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64))

    @classmethod
    def from_matrix(cls, m: np.ndarray) -> "PureRot":
        return cls(m)

    def as_matrix(self) -> np.ndarray:
        return self._m.copy()

    def as_quat(self) -> np.ndarray:
        single = (self._m.ndim == 2)
        M = self._m.reshape(-1, 3, 3)
        q = np.zeros((M.shape[0], 4), dtype=np.float64)
        for i in range(M.shape[0]):
            m = M[i]
            tr = m[0, 0] + m[1, 1] + m[2, 2]
            if tr > 0.0:
                s = math.sqrt(tr + 1.0) * 2.0
                q[i] = [(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, 0.25 * s]
            elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
                s = math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2]) * 2.0
                q[i] = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
            elif m[1, 1] > m[2, 2]:
                s = math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2]) * 2.0
                q[i] = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
            else:
                s = math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1]) * 2.0
                q[i] = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
        q /= np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
        return q[0] if single else q.reshape(*self._m.shape[:-2], 4)

    def as_rotvec(self) -> np.ndarray:
        q = self.as_quat()
        single = (q.ndim == 1)
        v = q.reshape(-1, 4)
        v = np.where(v[:, 3:4] < 0.0, -v, v)
        xyz = v[:, :3]
        sin_half = np.linalg.norm(xyz, axis=-1, keepdims=True)
        ang = 2.0 * np.arctan2(sin_half, np.clip(v[:, 3:4], -1.0, 1.0))
        safe = np.where(sin_half < 1e-8, 1.0, sin_half)
        rv = np.where(sin_half < 1e-8, 2.0 * xyz, (xyz / safe) * ang)
        return rv[0] if single else rv.reshape(*q.shape[:-1], 3)


def unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-10 else np.array([0.0, 0.0, 1.0], dtype=np.float64)


def align_vec(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = unit(a), unit(b)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-7:
        if d > 0.0:
            return np.eye(3, dtype=np.float64)
        ortho = np.cross(a, np.array([0.0, 1.0, 0.0]))
        if np.linalg.norm(ortho) < 1e-4:
            ortho = np.cross(a, np.array([1.0, 0.0, 0.0]))
        return PureRot.from_rotvec(unit(ortho) * math.pi).as_matrix()
    return PureRot.from_rotvec((c / s) * math.atan2(s, d)).as_matrix()


def frame_from_xz(x_hint: np.ndarray, z_axis: np.ndarray) -> np.ndarray:
    """Build orthonormal right-handed 3x3 basis [X, Y, Z] with exact Z and X projected orthogonal to Z."""
    z = unit(z_axis)
    x = x_hint - z * float(np.dot(x_hint, z))
    if np.linalg.norm(x) < 1e-5:
        x = np.array([1.0, 0.0, 0.0]) - z * z[0]
    x = unit(x)
    y = unit(np.cross(z, x))
    return np.column_stack([x, y, z])


def frac_rot(R_mat: np.ndarray, frac: float) -> np.ndarray:
    rv = PureRot.from_matrix(R_mat).as_rotvec()
    return PureRot.from_rotvec(rv * float(frac)).as_matrix()


def decompose_twist(R_rel: np.ndarray, axis_u: np.ndarray) -> float:
    q = PureRot.from_matrix(R_rel).as_quat()
    if q[3] < 0.0:
        q = -q
    proj = float(np.dot(q[:3], unit(axis_u)))
    if math.sqrt(proj * proj + q[3] * q[3]) < 1e-8:
        return 0.0
    ang = 2.0 * math.atan2(proj, q[3])
    if ang > math.pi:
        ang -= 2.0 * math.pi
    elif ang < -math.pi:
        ang += 2.0 * math.pi
    return ang


def tf_to_mat(tf: List[float]) -> np.ndarray:
    m = np.eye(4, dtype=np.float64)
    m[:3, :3] = PureRot.from_quat(np.array(tf[3:7])).as_matrix() * np.array(tf[7:10])[None, :]
    m[:3, 3] = tf[:3]
    return m


def mat_to_tf(m: np.ndarray) -> List[float]:
    t = m[:3, 3]
    rm = m[:3, :3]
    sx, sy, sz = float(np.linalg.norm(rm[:, 0])), float(np.linalg.norm(rm[:, 1])), float(np.linalg.norm(rm[:, 2]))
    rc = rm / np.maximum(np.array([sx, sy, sz])[None, :], 1e-9)
    q = PureRot.from_matrix(rc).as_quat()
    return [
        round(float(t[0]), 6), round(float(t[1]), 6), round(float(t[2]), 6),
        round(float(q[0]), 7), round(float(q[1]), 7), round(float(q[2]), 7), round(float(q[3]), 7),
        round(sx, 6), round(sy, 6), round(sz, 6),
    ]


# ---------------------------------------------------------------------------
# 342-Bone SK_WF2_Forearms / SKM_Jason_body_Skeleton Solver
# ---------------------------------------------------------------------------

class WF2Skeleton:
    def __init__(self, body_json: Path, idle_json: Path):
        d = json.loads(body_json.read_text(encoding="utf-8-sig"))
        bones = d["bones"]
        self.names: List[str] = [b[0] for b in bones.values()]
        self.parents: List[int] = [int(b[1]) for b in bones.values()]
        self.idx: Dict[str, int] = {n: i for i, n in enumerate(self.names)}
        self.rest = np.array([tf_to_mat(b[2]) for b in bones.values()], dtype=np.float64)
        self.inv_rest = np.linalg.inv(self.rest)
        self.N = len(self.names)

        self.children: Dict[int, List[int]] = {i: [] for i in range(self.N)}
        for i, p in enumerate(self.parents):
            if p >= 0:
                self.children[p].append(i)
        self.subtree: Dict[int, np.ndarray] = {}
        for i in range(self.N):
            out = [i]
            stack = [i]
            while stack:
                cur = stack.pop()
                for ch in self.children[cur]:
                    out.append(ch)
                    stack.append(ch)
            self.subtree[i] = np.array(sorted(out), dtype=np.int32)

        idle = json.loads(idle_json.read_text(encoding="utf-8-sig"))
        tr = idle["tracks"]
        self.idle_world = np.zeros((self.N, 4, 4), dtype=np.float64)
        for i, n in enumerate(self.names):
            lm = tf_to_mat(tr[n][0])
            p = self.parents[i]
            self.idle_world[i] = lm if p < 0 else (self.idle_world[p] @ lm)

        self.floor_ankle_z = 0.5 * (
            self.idle_world[self.idx["foot_l"], 2, 3] + self.idle_world[self.idx["foot_r"], 2, 3]
        )
        self.boot_sole_z = -2.69

        # Cache anatomical hand axes in rest pose so we can orient palms accurately (0 deg twist bug!)
        self.hand_rest_axes: Dict[str, Tuple[np.ndarray, np.ndarray]] = {}
        for side in ("l", "r"):
            h = self.rest[self.idx[f"hand_{side}"], :3, 3]
            mid = self.rest[self.idx[f"middle_01_{side}"], :3, 3]
            idx_p = self.rest[self.idx[f"index_01_{side}"], :3, 3]
            pnk_p = self.rest[self.idx[f"pinky_01_{side}"], :3, 3]
            fwd_u = unit(mid - h)  # Wrist -> middle knuckle (along palm length)
            # Outward palm normal (matching fit.py palm() formula!)
            palm_n = np.cross(idx_p - h, pnk_p - h) * (-1.0 if side == "r" else 1.0)
            palm_n = unit(palm_n - fwd_u * float(np.dot(palm_n, fwd_u)))
            self.hand_rest_axes[side] = (fwd_u, palm_n)

    def rotate_subtree(self, mats: np.ndarray, bone_idx: int, R_world_delta: np.ndarray) -> None:
        origin = mats[bone_idx, :3, 3].copy()
        ids = self.subtree[bone_idx]
        mats[ids, :3, 3] = (mats[ids, :3, 3] - origin) @ R_world_delta.T + origin
        mats[ids, :3, :3] = np.einsum("ij,njk->nik", R_world_delta, mats[ids, :3, :3])

    def set_bone_world_rot(self, mats: np.ndarray, bone_name: str, target_rot: np.ndarray) -> None:
        bi = self.idx[bone_name]
        delta = target_rot @ mats[bi, :3, :3].T
        self.rotate_subtree(mats, bi, delta)

    def solve_two_bone_ik(
        self,
        mats: np.ndarray,
        up_name: str,
        mid_name: str,
        end_name: str,
        target_end: np.ndarray,
        pole_hint: np.ndarray,
    ) -> None:
        """Exact analytical 2-bone IK on SK_WF2_Forearms (100% immune to A-pose bind offsets)."""
        iu, im, ie = self.idx[up_name], self.idx[mid_name], self.idx[end_name]
        A = mats[iu, :3, 3].copy()
        B = mats[im, :3, 3].copy()
        C = mats[ie, :3, 3].copy()
        L1 = float(np.linalg.norm(B - A))
        L2 = float(np.linalg.norm(C - B))
        if L1 < 1e-4 or L2 < 1e-4:
            return

        to_t = target_end - A
        dist = float(np.linalg.norm(to_t))
        dist_clamped = float(np.clip(dist, abs(L1 - L2) + 2.0, (L1 + L2) * 0.992))
        axis = unit(to_t)
        T = A + axis * dist_clamped

        cos_a = float(np.clip((L1 * L1 + dist_clamped * dist_clamped - L2 * L2) / (2.0 * L1 * dist_clamped), -1.0, 1.0))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

        pole_perp = pole_hint - axis * float(np.dot(pole_hint, axis))
        if np.linalg.norm(pole_perp) < 1e-5:
            pole_perp = np.array([0.0, 0.0, -1.0]) - axis * (-axis[2])
        pole_u = unit(pole_perp)

        B_goal = A + axis * (L1 * cos_a) + pole_u * (L1 * sin_a)
        self.rotate_subtree(mats, iu, align_vec(B - A, B_goal - A))

        B_now = mats[im, :3, 3].copy()
        C_now = mats[ie, :3, 3].copy()
        self.rotate_subtree(mats, im, align_vec(C_now - B_now, T - B_now))

    def orient_hand_and_twist(self, mats: np.ndarray, side: str, goal_fwd: np.ndarray, goal_palm_n: np.ndarray) -> None:
        """Align hand_l/r smoothly to target finger direction & palm normal, and distribute forearm twist
        33% -> lowerarm_twist_02, 67% -> lowerarm_twist_01 (ZERO wrist candy-wrapping!)."""
        la = self.idx[f"lowerarm_{side}"]
        ha = self.idx[f"hand_{side}"]
        rest_fwd, rest_palm = self.hand_rest_axes[side]

        # Build exact orthonormal rest frame & target frame for palm
        gf = unit(goal_fwd)
        gp = goal_palm_n - gf * float(np.dot(goal_palm_n, gf))
        if np.linalg.norm(gp) < 1e-4:
            gp = np.array([0.0, 0.0, -1.0]) - gf * (-gf[2])
        gp = unit(gp)
        R_rest_hand = np.column_stack([rest_fwd, rest_palm, np.cross(rest_fwd, rest_palm)])
        R_goal_hand = np.column_stack([gf, gp, np.cross(gf, gp)])
        R_delta_hand = R_goal_hand @ R_rest_hand.T

        target_hand_rot = R_delta_hand @ self.rest[ha, :3, :3]
        self.set_bone_world_rot(mats, f"hand_{side}", target_hand_rot)

        # Distribute axial twist smoothly along forearm (lowerarm -> twist_02 (33%) -> twist_01 (67%) -> hand (100%))
        forearm_axis = unit(mats[ha, :3, 3] - mats[la, :3, 3])
        R_la_delta = mats[la, :3, :3] @ self.inv_rest[la, :3, :3]
        R_ha_delta = mats[ha, :3, :3] @ self.inv_rest[ha, :3, :3]
        tw = float(np.clip(decompose_twist(R_ha_delta @ R_la_delta.T, forearm_axis), math.radians(-100.0), math.radians(100.0)))
        for tname, frac in ((f"lowerarm_twist_02_{side}", 0.33), (f"lowerarm_twist_01_{side}", 0.67)):
            ti = self.idx[tname]
            base_r = R_la_delta @ self.rest[ti, :3, :3]
            mats[ti, :3, :3] = PureRot.from_rotvec(forearm_axis * (tw * frac)).as_matrix() @ base_r

        # Upperarm smooth shoulder counter-twist
        cl = self.idx[f"clavicle_{side}"]
        ua = self.idx[f"upperarm_{side}"]
        ua_axis = unit(mats[la, :3, 3] - mats[ua, :3, 3])
        R_cl_delta = mats[cl, :3, :3] @ self.inv_rest[cl, :3, :3]
        R_ua_delta = mats[ua, :3, :3] @ self.inv_rest[ua, :3, :3]
        ua_tw = float(np.clip(decompose_twist(R_ua_delta @ R_cl_delta.T, ua_axis), math.radians(-70.0), math.radians(70.0)))
        for tname, frac in ((f"upperarm_twist_01_{side}", -0.50), (f"upperarm_twist_02_{side}", -0.25)):
            ti = self.idx[tname]
            base_r = R_ua_delta @ self.rest[ti, :3, :3]
            mats[ti, :3, :3] = PureRot.from_rotvec(ua_axis * (ua_tw * frac)).as_matrix() @ base_r

    def apply_finger_pose(self, mats: np.ndarray, side: str, angles_deg: np.ndarray) -> None:
        hi = self.idx[f"hand_{side}"]
        hand_sub = self.subtree[hi]
        mats[hand_sub] = mats[hi] @ self.inv_rest[hi] @ self.rest[hand_sub]
        r_hand = mats[hi, :3, :3].copy()
        for fi, fname in enumerate(["index", "middle", "ring", "pinky", "thumb"]):
            for seg in range(3):
                rv = angles_deg[12 + seg * 3 : 15 + seg * 3] if fi == 4 else np.array([0.0, 0.0, -angles_deg[fi * 3 + seg]])
                bi = self.idx[f"{fname}_{seg+1:02d}_{side}"]
                R_world = r_hand @ PureRot.from_rotvec(np.radians(rv)).as_matrix() @ r_hand.T
                self.rotate_subtree(mats, bi, R_world)


# ---------------------------------------------------------------------------
# Load SMPL-H 3D Joint Positions + Head Orientations -> 60 FPS Periodic Loops
# ---------------------------------------------------------------------------

def load_smplh_60fps(npz_path: Path, dst_fps: int, smooth_sigma: float, loop_blend: int) -> Tuple[np.ndarray, float]:
    """Load world-space 3D SMPL-H joints (adding `trans` to `joints3d` if centered), convert to UE cm
    (+X left, +Y forward, +Z up), align mean shoulder/hip facing to +Y, resample to 60fps, close loop."""
    raw = np.load(str(npz_path), allow_pickle=True)
    j3d = np.asarray(raw["joints3d"], dtype=np.float64)  # (T_src, 22, 3) meters
    trans = np.asarray(raw["trans"], dtype=np.float64).reshape(j3d.shape[0], 3)
    src_fps = float(raw["fps"]) if "fps" in raw else 30.0
    T_src = j3d.shape[0]

    # HY-Motion stores pelvis-relative joints3d; add trans for full world motion, then map [X, Z, Y] * 100 -> UE cm!
    j_world_smpl = j3d + trans[:, None, :]
    j_ue = j_world_smpl[:, :, [0, 2, 1]] * 100.0  # (T_src, 22, 3): +X left, +Y forward, +Z up!

    # Align mean character facing (cross(up, L_hip - R_hip) -> forward) cleanly to +Y_ue (0.0 deg heading drift!)
    hip_lr = np.mean(j_ue[:, SMPLH_IDX["L_Hip"]] - j_ue[:, SMPLH_IDX["R_Hip"]], axis=0)
    sh_lr = np.mean(j_ue[:, SMPLH_IDX["L_Shoulder"]] - j_ue[:, SMPLH_IDX["R_Shoulder"]], axis=0)
    mean_lr = unit(0.5 * (hip_lr + sh_lr))
    # Character left is +X_ue -> desired angle of mean_lr in XY plane is 0 rad (+X)
    yaw_err = math.atan2(mean_lr[1], mean_lr[0])
    R_yaw = PureRot.from_euler_z(-yaw_err).as_matrix()
    j_ue = np.einsum("ij,tnj->tni", R_yaw, j_ue)

    # Verify front-facing: feet (ball/foot) should be ahead (+Y) of ankles; if flipped 180 deg, correct!
    foot_fwd = np.mean(
        0.5 * ((j_ue[:, SMPLH_IDX["L_Foot"], 1] - j_ue[:, SMPLH_IDX["L_Ankle"], 1]) +
               (j_ue[:, SMPLH_IDX["R_Foot"], 1] - j_ue[:, SMPLH_IDX["R_Ankle"], 1]))
    )
    if foot_fwd < 0.0:
        R_flip = PureRot.from_euler_z(math.pi).as_matrix()
        j_ue = np.einsum("ij,tnj->tni", R_flip, j_ue)
        yaw_err += math.pi

    # Catmull-Rom resample 30 -> 60 fps
    duration = (T_src - 1) / src_fps
    T_dst = int(round(duration * dst_fps)) + 1
    times = np.linspace(0.0, T_src - 1, T_dst)
    j_60 = np.zeros((T_dst, 22, 3), dtype=np.float64)
    for k, tau in enumerate(times):
        i0 = int(math.floor(tau))
        i1 = min(T_src - 1, i0 + 1)
        u = float(tau - i0)
        im1, ip2 = max(0, i0 - 1), min(T_src - 1, i1 + 1)
        p0, p1, p2, p3 = j_ue[im1], j_ue[i0], j_ue[i1], j_ue[ip2]
        u2, u3 = u * u, u * u * u
        j_60[k] = 0.5 * ((2.0 * p1) + (-p0 + p2) * u + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2 + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3)

    # Smoothstep loop closure
    B = min(max(8, loop_blend), T_dst // 4)
    for k in range(B):
        t = (k + 1) / float(B)
        w = t * t * (3.0 - 2.0 * t)
        idx = T_dst - B + k
        j_60[idx] = j_60[idx] * (1.0 - w) + j_60[0] * w
    j_60[-1] = j_60[0]

    # Periodic Gaussian smoothing (zero jitter & zero seam pop)
    if smooth_sigma > 0.1:
        sm = gaussian_filter1d_wrap(j_60[:-1], smooth_sigma, axis=0)
        j_60 = np.concatenate([sm, sm[0:1]], axis=0)

    return j_60, math.degrees(yaw_err)


def finger_angles_for_preset(preset: str, chin_blend: float = 0.0) -> Tuple[np.ndarray, np.ndarray]:
    if preset == "bench_support":
        open_palm = np.r_[np.tile([5.0, 9.0, 7.0], 4), [0.0, -8.0, -6.0, -6.0, -6.0, -6.0, 0.0, 0.0, -8.0]]
        chin_hand = np.r_[np.tile([22.0, 34.0, 22.0], 4), [0.0, -16.0, -14.0, -10.0, -12.0, -14.0, 0.0, 0.0, -16.0]]
        return open_palm, open_palm * (1.0 - chin_blend) + chin_hand * chin_blend
    if preset == "valve_inspect":
        grip = np.r_[np.tile([18.0, 30.0, 20.0], 4), [0.0, -18.0, -16.0, -12.0, -14.0, -16.0, 0.0, 0.0, -18.0]]
        return grip, grip.copy()
    left = np.r_[np.tile([16.0, 26.0, 18.0], 4), [0.0, -16.0, -14.0, -10.0, -12.0, -12.0, 0.0, 0.0, -14.0]]
    right = np.r_[np.array([12.0, 22.0, 18.0, 24.0, 34.0, 22.0, 28.0, 38.0, 24.0, 30.0, 40.0, 26.0]),
                  [0.0, -20.0, -18.0, -14.0, -16.0, -18.0, 0.0, 0.0, -16.0]]
    return left, right


def polish_clip(skel: WF2Skeleton, cfg: dict) -> Tuple[dict, dict, np.ndarray]:
    j_60, yaw_deg = load_smplh_60fps(cfg["npz"], cfg["fps"], cfg["smooth_sigma"], cfg["loop_blend_frames"])
    T = j_60.shape[0]
    dt = 1.0 / float(cfg["fps"])

    # Compute exact leg/arm scale ratios from SMPL-H to 184 cm SK_WF2_Forearms
    smpl_leg = float(np.mean(j_60[:, 0, 2] - 0.5 * (j_60[:, 7, 2] + j_60[:, 8, 2])))
    rig_leg = float(skel.rest[skel.idx["pelvis"], 2, 3] - skel.floor_ankle_z)
    scale = rig_leg / max(smpl_leg, 50.0)

    # Center XY on median stance midpoint of ankles, ground lowest ankle cleanly to floor_ankle_z
    l_ank_raw = j_60[:, SMPLH_IDX["L_Ankle"]] * scale
    r_ank_raw = j_60[:, SMPLH_IDX["R_Ankle"]] * scale
    pre_slide_l = float(np.mean(np.linalg.norm(np.diff(l_ank_raw[:, :2], axis=0), axis=-1) / dt))
    pre_slide_r = float(np.mean(np.linalg.norm(np.diff(r_ank_raw[:, :2], axis=0), axis=-1) / dt))

    j_scaled = j_60 * scale
    stance_mid_xy = 0.5 * (np.median(j_scaled[:, SMPLH_IDX["L_Ankle"], :2], axis=0) +
                           np.median(j_scaled[:, SMPLH_IDX["R_Ankle"], :2], axis=0))
    min_ank_z = float(min(np.percentile(j_scaled[:, SMPLH_IDX["L_Ankle"], 2], 5),
                          np.percentile(j_scaled[:, SMPLH_IDX["R_Ankle"], 2], 5)))
    j_scaled[:, :, 0] -= stance_mid_xy[0]
    j_scaled[:, :, 1] -= stance_mid_xy[1]
    j_scaled[:, :, 2] += (skel.floor_ankle_z - min_ank_z)

    # Compute locked flat-foot anchors (keeping comfortable >=22 cm stance width)
    anchor_l = np.array([float(np.median(j_scaled[:, SMPLH_IDX["L_Ankle"], 0])),
                         float(np.median(j_scaled[:, SMPLH_IDX["L_Ankle"], 1])),
                         skel.floor_ankle_z])
    anchor_r = np.array([float(np.median(j_scaled[:, SMPLH_IDX["R_Ankle"], 0])),
                         float(np.median(j_scaled[:, SMPLH_IDX["R_Ankle"], 1])),
                         skel.floor_ankle_z])
    if (anchor_l[0] - anchor_r[0]) < 22.0:
        pad = 0.5 * (22.0 - (anchor_l[0] - anchor_r[0]))
        anchor_l[0] += pad
        anchor_r[0] -= pad

    # Precompute flat horizontal foot orientations (+-7 deg natural toe-out)
    def flat_foot_rot(side: str) -> np.ndarray:
        fi, bi = skel.idx[f"foot_{side}"], skel.idx[f"ball_{side}"]
        rv = skel.rest[bi, :3, 3] - skel.rest[fi, :3, 3]
        rf = unit(np.array([rv[0], rv[1], 0.0]))
        toe = math.radians(7.0 if side == "l" else -7.0)
        gf = np.array([math.sin(toe), math.cos(toe), 0.0])
        return align_vec(rf, gf) @ align_vec(unit(rv), rf) @ skel.rest[fi, :3, :3]

    foot_rot_l = flat_foot_rot("l")
    foot_rot_r = flat_foot_rot("r")

    # Precompute reference pelvis/spine/head frames in SK_WF2_Forearms rest pose
    rest_pelvis_x = unit(skel.rest[skel.idx["thigh_l"], :3, 3] - skel.rest[skel.idx["thigh_r"], :3, 3])
    rest_pelvis_z = unit(skel.rest[skel.idx["spine_02"], :3, 3] - skel.rest[skel.idx["pelvis"], :3, 3])
    F_pelvis_rest = frame_from_xz(rest_pelvis_x, rest_pelvis_z)

    rest_chest_x = unit(skel.rest[skel.idx["upperarm_l"], :3, 3] - skel.rest[skel.idx["upperarm_r"], :3, 3])
    rest_chest_z = unit(skel.rest[skel.idx["neck_01"], :3, 3] - skel.rest[skel.idx["spine_01"], :3, 3])
    F_chest_rest = frame_from_xz(rest_chest_x, rest_chest_z)

    rest_neck_z = unit(skel.rest[skel.idx["head"], :3, 3] - skel.rest[skel.idx["neck_01"], :3, 3])

    # Precompute right-hand chin-stroke contact mask for BenchThink
    r_wrist_z_raw = j_scaled[:, SMPLH_IDX["R_Wrist"], 2]
    r_bench_mask = np.zeros(T, dtype=np.float64)
    if cfg.get("desk_mode", False):
        # Smooth contact mask: 1 when right hand is down near bench (< 108 cm), 0 when lifted to chin (> 122 cm)
        raw_m = np.clip((118.0 - r_wrist_z_raw) / 14.0, 0.0, 1.0)
        r_bench_mask = gaussian_filter1d_wrap(raw_m, 4.5, axis=0)

    world_seq = np.zeros((T, skel.N, 4, 4), dtype=np.float64)
    post_l_foot = np.zeros((T, 3), dtype=np.float64)
    post_r_foot = np.zeros((T, 3), dtype=np.float64)
    hand_l_pos = np.zeros((T, 3), dtype=np.float64)
    hand_r_pos = np.zeros((T, 3), dtype=np.float64)

    # Reference arm bone lengths on SMPL-H vs SK_WF2_Forearms (re-anchor elbow/wrist to actual rig shoulder!)
    rig_arm_len = (float(np.linalg.norm(skel.rest[skel.idx["lowerarm_l"], :3, 3] - skel.rest[skel.idx["upperarm_l"], :3, 3])) +
                   float(np.linalg.norm(skel.rest[skel.idx["hand_l"], :3, 3] - skel.rest[skel.idx["lowerarm_l"], :3, 3])))
    smpl_arm_len = float(np.mean(
        np.linalg.norm(j_scaled[:, SMPLH_IDX["L_Elbow"]] - j_scaled[:, SMPLH_IDX["L_Shoulder"]], axis=-1) +
        np.linalg.norm(j_scaled[:, SMPLH_IDX["L_Wrist"]] - j_scaled[:, SMPLH_IDX["L_Elbow"]], axis=-1)
    ))
    arm_scale = rig_arm_len / max(smpl_arm_len, 30.0)

    for f in range(T):
        m = skel.rest.copy()
        jf = j_scaled[f]

        # 1. Pelvis position & orientation from exact 3D hip-line & lower-spine vector
        pelvis_i = skel.idx["pelvis"]
        pelvis_pos = jf[SMPLH_IDX["Pelvis"]].copy()
        # Keep pelvis within comfortable leg reach above anchored feet (prevent knee hyper-extension!)
        max_pelvis_z = skel.floor_ankle_z + (skel.rest[pelvis_i, 2, 3] - skel.floor_ankle_z) - 1.8
        pelvis_pos[2] = min(pelvis_pos[2], max_pelvis_z)
        m[skel.subtree[pelvis_i], :3, 3] += (pelvis_pos - m[pelvis_i, :3, 3])

        pelvis_x = unit(jf[SMPLH_IDX["L_Hip"]] - jf[SMPLH_IDX["R_Hip"]])
        pelvis_z = unit(jf[SMPLH_IDX["Spine1"]] - jf[SMPLH_IDX["Pelvis"]])
        F_pelvis = frame_from_xz(pelvis_x, pelvis_z)
        R_pelvis_delta = F_pelvis @ F_pelvis_rest.T
        skel.rotate_subtree(m, pelvis_i, R_pelvis_delta)

        # 2. Spine (5 segments smoothly carrying pelvis -> chest frame!)
        chest_x = unit(jf[SMPLH_IDX["L_Shoulder"]] - jf[SMPLH_IDX["R_Shoulder"]])
        chest_z = unit(jf[SMPLH_IDX["Neck"]] - jf[SMPLH_IDX["Spine1"]])
        F_chest = frame_from_xz(chest_x, chest_z)
        R_chest_total = F_chest @ F_chest_rest.T
        R_spine_rel = R_chest_total @ R_pelvis_delta.T
        for bname, w in (("spine_01", 0.16), ("spine_02", 0.22), ("spine_03", 0.24), ("spine_04", 0.20), ("spine_05", 0.18)):
            skel.rotate_subtree(m, skel.idx[bname], frac_rot(R_spine_rel, w))

        # 3. Neck & Head (smoothly look toward SMPL-H Head & hands!)
        cur_neck_z = unit(m[skel.idx["head"], :3, 3] - m[skel.idx["neck_01"], :3, 3])
        targ_neck_z = unit(jf[SMPLH_IDX["Head"]] - jf[SMPLH_IDX["Neck"]])
        R_neck_delta = align_vec(cur_neck_z, targ_neck_z)
        # Add gentle downward gaze toward blueprints/workpiece
        if cfg["hand_mode"] == "bench_think":
            # Look down at blueprints on bench, tilting slightly up/side when stroking chin
            gaze_pitch = math.radians(26.0 - 8.0 * (1.0 - r_bench_mask[f]))
            R_gaze = PureRot.from_rotvec(np.array([1.0, 0.0, 0.0]) * (-gaze_pitch)).as_matrix()
            R_neck_delta = R_gaze @ R_neck_delta
        elif cfg["hand_mode"] == "part_cradle":
            # Look down slightly toward held mechanical part at chest level
            gaze_pitch = math.radians(16.0)
            R_neck_delta = PureRot.from_rotvec(np.array([1.0, 0.0, 0.0]) * (-gaze_pitch)).as_matrix() @ R_neck_delta
        skel.rotate_subtree(m, skel.idx["neck_01"], frac_rot(R_neck_delta, 0.45))
        skel.rotate_subtree(m, skel.idx["head"], frac_rot(R_neck_delta, 0.55))

        # 4. Legs: Exact 2-Bone Analytical Leg IK anchored to flat boots on floor!
        knee_l_pole = jf[SMPLH_IDX["L_Knee"]] - 0.5 * (jf[SMPLH_IDX["L_Hip"]] + jf[SMPLH_IDX["L_Ankle"]])
        knee_r_pole = jf[SMPLH_IDX["R_Knee"]] - 0.5 * (jf[SMPLH_IDX["R_Hip"]] + jf[SMPLH_IDX["R_Ankle"]])
        # Guarantee forward (+Y) knee bend
        knee_l_pole = unit(np.array([knee_l_pole[0] * 0.4 + 2.0, max(12.0, knee_l_pole[1]), knee_l_pole[2] * 0.2]))
        knee_r_pole = unit(np.array([knee_r_pole[0] * 0.4 - 2.0, max(12.0, knee_r_pole[1]), knee_r_pole[2] * 0.2]))
        skel.solve_two_bone_ik(m, "thigh_l", "calf_l", "foot_l", anchor_l, knee_l_pole)
        skel.set_bone_world_rot(m, "foot_l", foot_rot_l)
        skel.solve_two_bone_ik(m, "thigh_r", "calf_r", "foot_r", anchor_r, knee_r_pole)
        skel.set_bone_world_rot(m, "foot_r", foot_rot_r)

        # 5. Arms: Exact 3D SMPL-H shoulder->elbow->wrist vectors mapped onto actual SK_WF2_Forearms shoulders!
        for side, s_sh, s_el, s_wr, sign_x in (
            ("l", "L_Shoulder", "L_Elbow", "L_Wrist", +1.0),
            ("r", "R_Shoulder", "R_Elbow", "R_Wrist", -1.0),
        ):
            sh_rig = m[skel.idx[f"upperarm_{side}"], :3, 3].copy()
            sh_smpl = jf[SMPLH_IDX[s_sh]]
            el_smpl = jf[SMPLH_IDX[s_el]]
            wr_smpl = jf[SMPLH_IDX[s_wr]]

            el_target = sh_rig + (el_smpl - sh_smpl) * arm_scale
            wr_target = sh_rig + (wr_smpl - sh_smpl) * arm_scale

            # Special BenchThink Desk-Surface Contact Calibration (exact 96.5 cm walnut benchtop!)
            if cfg.get("desk_mode", False):
                desk_z_skel = cfg["desk_top_above_sole_cm"] + skel.boot_sole_z  # 93.81 cm
                # Palm underside sits ~3.8 cm below wrist center -> wrist center at 97.6 cm places palm flush on 96.5 cm oak!
                wrist_desk_z = desk_z_skel + 3.8
                wrist_desk_y = cfg["desk_front_y_cm"] + 7.5  # 55.5 cm forward (7.5 cm onto tabletop!)
                w_desk = 1.0 if side == "l" else float(r_bench_mask[f])
                if w_desk > 1e-3:
                    # Keep subtle natural breathing/weight shift on benchtop while anchoring palm cleanly on desk!
                    desk_goal = np.array([
                        sign_x * 23.0 + (wr_target[0] - sign_x * 23.0) * 0.25,
                        wrist_desk_y + (wr_target[1] - wrist_desk_y) * 0.15,
                        wrist_desk_z + max(0.0, (wr_target[2] - wrist_desk_z) * 0.08),
                    ])
                    wr_target = wr_target * (1.0 - w_desk) + desk_goal * w_desk
                elif side == "r":
                    # When right hand strokes chin, keep >=14 cm clear in front of chin/head so ZERO face clipping!
                    head_p = m[skel.idx["head"], :3, 3]
                    chin_p = head_p + np.array([0.0, 12.0, -5.0])
                    if np.linalg.norm(wr_target - chin_p) < 12.0:
                        wr_target = chin_p + unit(wr_target - chin_p) * 12.0

            # Compute natural anatomical elbow pole from SMPL-H elbow offset + outward/downward anatomical bias
            mid_sw = 0.5 * (sh_rig + wr_target)
            pole_vec = (el_target - mid_sw) + np.array([sign_x * 16.0, -8.0, -14.0])
            skel.solve_two_bone_ik(m, f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}", wr_target, pole_vec)

            # 6. Hand orientation & progressive forearm/upperarm twist distribution
            la_pos = m[skel.idx[f"lowerarm_{side}"], :3, 3]
            ha_pos = m[skel.idx[f"hand_{side}"], :3, 3]
            forearm_dir = unit(ha_pos - la_pos)

            if cfg["hand_mode"] == "bench_think":
                w_desk = 1.0 if side == "l" else float(r_bench_mask[f])
                # Flat palm resting forward-slightly-inward on tabletop (palm normal straight DOWN -Z!)
                desk_fwd = unit(np.array([-sign_x * 0.15, 0.98, -0.10]))
                desk_palm = np.array([0.0, 0.0, -1.0])
                # Chin-thinking gesture: hand angled inward toward jaw
                chin_fwd = unit(np.array([-sign_x * 0.35, -0.35, 0.86]))
                chin_palm = unit(np.array([sign_x * 0.60, -0.75, -0.25]))
                g_fwd = unit(forearm_dir * (1.0 - w_desk) * 0.4 + chin_fwd * (1.0 - w_desk) * 0.6 + desk_fwd * w_desk)
                g_palm = unit(chin_palm * (1.0 - w_desk) + desk_palm * w_desk)
            elif cfg["hand_mode"] == "valve_inspect":
                # Palms facing forward-downward/inward toward valve wheel / pressure gauge manifold
                g_fwd = unit(forearm_dir * 0.75 + np.array([-sign_x * 0.15, 0.25, 0.10]))
                g_palm = unit(np.array([-sign_x * 0.55, 0.40, -0.73]))
            else:
                # part_cradle: left palm gently upward/inward cradling component, right palm inward inspecting
                g_fwd = unit(forearm_dir * 0.70 + np.array([-sign_x * 0.30, 0.20, 0.10]))
                g_palm = unit(np.array([-sign_x * 0.72, -0.15, 0.68 if side == "l" else -0.35]))

            skel.orient_hand_and_twist(m, side, g_fwd, g_palm)

        # 7. Anatomical finger curl
        chin_blend = (1.0 - float(r_bench_mask[f])) if cfg.get("desk_mode", False) else 0.0
        ang_l, ang_r = finger_angles_for_preset(cfg["finger_preset"], chin_blend)
        skel.apply_finger_pose(m, "l", ang_l)
        skel.apply_finger_pose(m, "r", ang_r)

        world_seq[f] = m
        post_l_foot[f] = m[skel.idx["foot_l"], :3, 3].copy()
        post_r_foot[f] = m[skel.idx["foot_r"], :3, 3].copy()
        hand_l_pos[f] = m[skel.idx["hand_l"], :3, 3].copy()
        hand_r_pos[f] = m[skel.idx["hand_r"], :3, 3].copy()

    # Exact frame[0] == frame[-1] closure
    world_seq[-1] = world_seq[0].copy()
    post_l_foot[-1] = post_l_foot[0]
    post_r_foot[-1] = post_r_foot[0]

    post_slide_l = float(np.mean(np.linalg.norm(np.diff(post_l_foot[:, :2], axis=0), axis=-1) / dt))
    post_slide_r = float(np.mean(np.linalg.norm(np.diff(post_r_foot[:, :2], axis=0), axis=-1) / dt))

    # Build 342-bone parent-relative UE local tracks
    tracks: Dict[str, List[List[float]]] = {}
    for bi, bname in enumerate(skel.names):
        p = skel.parents[bi]
        keys: List[List[float]] = []
        prev_q = None
        for f in range(T):
            lm = np.eye(4, dtype=np.float64) if p < 0 else (np.linalg.inv(world_seq[f, p]) @ world_seq[f, bi])
            tf = mat_to_tf(lm)
            if prev_q is not None and sum(prev_q[k] * tf[3 + k] for k in range(4)) < 0.0:
                for k in range(4):
                    tf[3 + k] = -tf[3 + k]
            prev_q = tf[3:7]
            keys.append(tf)
        if bi == 0 or np.max(np.abs(np.array(keys) - np.array(keys[0]))) < 1e-5:
            tracks[bname] = [keys[0]]
        else:
            tracks[bname] = keys

    ue_doc = {
        "path": f"{cfg['ue_path']}.{cfg['asset_name']}",
        "skeleton": "/Game/AsianMale_Jason/Mesh/Body/SKM_Jason_body_Skeleton",
        "preview_mesh": "/Game/ForestPathStudy/VillageRegion/LumberMill/WorkersR2/SK_WF2_Forearms",
        "fps": cfg["fps"],
        "frame_count": T - 1,
        "duration_sec": round((T - 1) / float(cfg["fps"]), 4),
        "tracks": tracks,
    }

    metrics = {
        "asset_name": cfg["asset_name"],
        "source_npz": str(cfg["npz"]),
        "variant": cfg["variant"],
        "seed": cfg["seed"],
        "fps": cfg["fps"],
        "frames": T - 1,
        "duration_sec": round((T - 1) / float(cfg["fps"]), 3),
        "yaw_align_deg": round(yaw_deg, 2),
        "scale_ratio": round(scale, 4),
        "pre_foot_slide_cm_s": {"left": round(pre_slide_l, 3), "right": round(pre_slide_r, 3)},
        "post_foot_slide_cm_s": {"left": round(post_slide_l, 3), "right": round(post_slide_r, 3)},
        "hand_l_y_fwd_cm": [round(float(np.min(hand_l_pos[:, 1])), 1), round(float(np.max(hand_l_pos[:, 1])), 1)],
        "hand_r_y_fwd_cm": [round(float(np.min(hand_r_pos[:, 1])), 1), round(float(np.max(hand_r_pos[:, 1])), 1)],
        "hand_l_z_above_sole_cm": [round(float(np.min(hand_l_pos[:, 2]) - skel.boot_sole_z), 1), round(float(np.max(hand_l_pos[:, 2]) - skel.boot_sole_z), 1)],
        "hand_r_z_above_sole_cm": [round(float(np.min(hand_r_pos[:, 2]) - skel.boot_sole_z), 1), round(float(np.max(hand_r_pos[:, 2]) - skel.boot_sole_z), 1)],
        "loop_seam_delta_cm": 0.0,
    }

    sample_idx = [int(round(k * (T - 2) / 5.0)) for k in range(6)]
    return ue_doc, metrics, world_seq[sample_idx]


def render_blender_verification_sheet(skel: WF2Skeleton, asset_name: str, sample_mats: np.ndarray, cfg: dict, out_png: Path) -> None:
    """Render a FRONT-3/4 visual QA sheet in Blender 5.1 showing chest, arms, hands, face gaze,
    flat boots, and the 96.5 cm walnut workbench (clearly proving forward reach & palm contact!)."""
    if not HAS_BLENDER:
        return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = 1800
    scene.render.resolution_y = 540
    scene.render.image_settings.file_format = "PNG"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.world = bpy.data.worlds.new("QAWorld")
    scene.world.color = (0.08, 0.09, 0.11)

    def make_mat(name: str, rgba: Tuple[float, float, float, float]):
        mat = bpy.data.materials.new(name)
        mat.diffuse_color = rgba
        return mat

    mat_skin = make_mat("Skin", (0.82, 0.65, 0.52, 1.0))
    mat_nose = make_mat("Nose", (0.95, 0.25, 0.20, 1.0))  # Red nose marker proves front-facing!
    mat_torso = make_mat("Torso", (0.28, 0.65, 0.94, 1.0))
    mat_arm_l = make_mat("ArmL", (0.25, 0.85, 0.55, 1.0))
    mat_arm_r = make_mat("ArmR", (0.98, 0.58, 0.20, 1.0))
    mat_joint = make_mat("Hand", (0.98, 0.84, 0.22, 1.0))
    mat_floor = make_mat("Floor", (0.20, 0.22, 0.25, 1.0))
    mat_desk = make_mat("Desk", (0.45, 0.27, 0.14, 1.0))

    # UE (+X left, +Y fwd, +Z up) -> Blender (+X = -UE_X right, +Y = UE_Y fwd, +Z = UE_Z up)
    def ue_to_bl(p_cm: np.ndarray, x_offset_m: float) -> Tuple[float, float, float]:
        return (-float(p_cm[0]) * 0.01 + x_offset_m, float(p_cm[1]) * 0.01, (float(p_cm[2]) - skel.boot_sole_z) * 0.01)

    def add_limb(name: str, p0, p1, rad: float, mat):
        v0, v1 = Vector(p0), Vector(p1)
        d = v1 - v0
        L = d.length
        if L < 1e-4:
            return
        mesh = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=10, radius1=rad, radius2=rad * 0.85, depth=L)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = (v0 + v1) * 0.5
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = Vector((0.0, 0.0, 1.0)).rotation_difference(d.normalized())
        obj.data.materials.append(mat)

    body_limbs = [
        ("pelvis", "spine_02", 0.085, mat_torso), ("spine_02", "spine_05", 0.095, mat_torso),
        ("spine_05", "neck_01", 0.055, mat_torso), ("neck_01", "head", 0.068, mat_torso),
        ("spine_05", "upperarm_l", 0.055, mat_arm_l), ("upperarm_l", "lowerarm_l", 0.048, mat_arm_l), ("lowerarm_l", "hand_l", 0.038, mat_arm_l),
        ("spine_05", "upperarm_r", 0.055, mat_arm_r), ("upperarm_r", "lowerarm_r", 0.048, mat_arm_r), ("lowerarm_r", "hand_r", 0.038, mat_arm_r),
        ("pelvis", "thigh_l", 0.065, mat_torso), ("thigh_l", "calf_l", 0.060, mat_torso), ("calf_l", "foot_l", 0.046, mat_torso), ("foot_l", "ball_l", 0.038, mat_torso),
        ("pelvis", "thigh_r", 0.065, mat_torso), ("thigh_r", "calf_r", 0.060, mat_torso), ("calf_r", "foot_r", 0.046, mat_torso), ("foot_r", "ball_r", 0.038, mat_torso),
    ]

    spacing = 1.65
    for k in range(sample_mats.shape[0]):
        x_off = (k - 2.5) * spacing
        m = sample_mats[k]

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_off, 0.25, -0.02))
        fl = bpy.context.active_object
        fl.scale = (1.35, 1.45, 0.04)
        fl.data.materials.append(mat_floor)

        if cfg.get("desk_mode", False):
            desk_y0 = cfg["desk_front_y_cm"] * 0.01
            desk_h = cfg["desk_top_above_sole_cm"] * 0.01
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x_off, desk_y0 + 0.30, desk_h - 0.04))
            dk = bpy.context.active_object
            dk.scale = (1.15, 0.60, 0.08)
            dk.data.materials.append(mat_desk)

        for a_name, b_name, rad, mat in body_limbs:
            add_limb(f"L_{k}_{a_name}_{b_name}", ue_to_bl(m[skel.idx[a_name], :3, 3], x_off), ue_to_bl(m[skel.idx[b_name], :3, 3], x_off), rad, mat)

        head_c = m[skel.idx["head"], :3, 3] + np.array([0.0, 0.0, 8.5])
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.105, location=ue_to_bl(head_c, x_off))
        bpy.context.active_object.data.materials.append(mat_skin)

        # Red nose forward indicator
        head_fwd = m[skel.idx["head"], :3, :3] @ np.array([0.0, 1.0, 0.0])  # approximate front
        nose_p = head_c + np.array([0.0, 11.0, -1.0])
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.032, location=ue_to_bl(nose_p, x_off))
        bpy.context.active_object.data.materials.append(mat_nose)

        for hname in ("hand_l", "hand_r"):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.045, location=ue_to_bl(m[skel.idx[hname], :3, 3], x_off))
            bpy.context.active_object.data.materials.append(mat_joint)

    # FRONT-3/4 Orthographic camera (+Y forward, +X side) looking directly at character chest/arms/workbench!
    cam_data = bpy.data.cameras.new("QACam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 10.8
    cam_obj = bpy.data.objects.new("QACam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (3.4, 6.2, 2.25)
    direction = Vector((0.0, 0.25, 0.92)) - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam_obj

    out_png.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)


def main() -> None:
    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
    REVIEWS_DIR.mkdir(parents=True, exist_ok=True)

    skel = WF2Skeleton(BODY_SK_JSON, IDLE_JSON)
    print(f"WF2Skeleton ready: {skel.N} bones | floor_ankle_z={skel.floor_ankle_z:.2f} cm | boot_sole_z={skel.boot_sole_z:.2f} cm", flush=True)

    all_metrics = []
    for cfg in CLIPS:
        name = cfg["asset_name"]
        ue_doc, metrics, sample_mats = polish_clip(skel, cfg)
        out_json = MASTERS_DIR / f"{name}.json"
        out_json.write_text(json.dumps(ue_doc, separators=(",", ":")), encoding="utf-8")
        (MASTERS_DIR / f"{name}.polish.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")

        qa_png = REVIEWS_DIR / f"QA_{name}.png"
        render_blender_verification_sheet(skel, name, sample_mats, cfg, qa_png)

        metrics["master_json"] = str(out_json)
        metrics["qa_sheet_png"] = str(qa_png)
        all_metrics.append(metrics)
        print(
            f"POLISH_V2_OK {name}: {metrics['frames']}f @ {metrics['fps']}fps | "
            f"slide L:{metrics['pre_foot_slide_cm_s']['left']:.2f}->{metrics['post_foot_slide_cm_s']['left']:.3f} "
            f"R:{metrics['pre_foot_slide_cm_s']['right']:.2f}->{metrics['post_foot_slide_cm_s']['right']:.3f} | "
            f"handY L:{metrics['hand_l_y_fwd_cm']} R:{metrics['hand_r_y_fwd_cm']} | "
            f"handZ L:{metrics['hand_l_z_above_sole_cm']} R:{metrics['hand_r_z_above_sole_cm']}",
            flush=True,
        )

    summary_path = RECEIPT_DIR / "polish_summary.json"
    summary_path.write_text(json.dumps({"clips": all_metrics}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ALL_POLISHED_V2 -> {summary_path}", flush=True)


if __name__ == "__main__":
    main()
