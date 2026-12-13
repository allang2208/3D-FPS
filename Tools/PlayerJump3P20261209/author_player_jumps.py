"""AAA Player Third-Person Jump / JumpRun / Fall / Land Animation Authoring Pipeline (`PlayerJump3P20261209`).

Replaces raw UE Mannequin `J_MM_Jump` / `J_MM_Fall_Loop` / `J_MM_Land` (and Kaitlin retargets) which suffered from:
  - 111 deg pre-jump frog squat at frame 0 while already ascending at +650 cm/s
  - 144 deg fetal cannonball knee tuck at jump peak
  - 37 cm 1-frame leg swap teleport between Jump apex and Fall_Loop
  - Frantic 3.0s skydiving flail Fall_Loop
  - Rigid flat-footed hunched Land

Authors 8 full-skeleton (342-bone) 120fps masters (4x-divisible frame counts for UE 5.8 30Hz resampling safety):
  - Jason   x {Jump (64f), JumpRun (64f), Fall (144f), Land (68f)}
  - Kaitlin x {Jump (64f), JumpRun (64f), Fall (144f), Land (68f)}

Outputs (F drive per WORKFLOW.md §4.1):
  - Masters : F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PlayerJump3P20261209/Masters/
  - Manifest: F:/FPSGAMEData/ArtProduction/PlayerJump3P20261209/V1_20261209/authored_manifest.json
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as R

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\PlayerJump3P20261209\V1_20261209")
MASTERS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Characters\PlayerJump3P20261209\Masters")
MANIFEST_PATH = PROD_DIR / "authored_manifest.json"
PROD_DIR.mkdir(parents=True, exist_ok=True)
MASTERS_DIR.mkdir(parents=True, exist_ok=True)

FPS = 120


# ---------------------------------------------------------------------------
# SE(3) & Interpolation Math Helpers
# ---------------------------------------------------------------------------

def unit(v: np.ndarray) -> np.ndarray:
    v = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-10 else np.array([0.0, 1.0, 0.0], dtype=np.float64)


def mat(row: list[float]) -> np.ndarray:
    m = np.eye(4, dtype=np.float64)
    m[:3, 3] = row[:3]
    q = np.asarray(row[3:7], dtype=np.float64)
    qn = float(np.linalg.norm(q))
    if qn > 1e-10:
        m[:3, :3] = R.from_quat(q / qn).as_matrix()
    return m


def rot(m: np.ndarray) -> np.ndarray:
    return m[:3, :3]


def rigid(p: np.ndarray, r: np.ndarray) -> np.ndarray:
    m = np.eye(4, dtype=np.float64)
    m[:3, :3] = r
    m[:3, 3] = p
    return m


def to_local(world: list[np.ndarray], parents: list[int]) -> list[np.ndarray]:
    return [world[i].copy() if p < 0 else (np.linalg.inv(world[p]) @ world[i]) for i, p in enumerate(parents)]


def fk(local: list[np.ndarray], parents: list[int]) -> list[np.ndarray]:
    w: list[np.ndarray] = []
    for i, p in enumerate(parents):
        w.append(local[i].copy() if p < 0 else (w[p] @ local[i]))
    return w


def between(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ua, ub = unit(a), unit(b)
    c = float(np.clip(ua @ ub, -1.0, 1.0))
    if c > 1.0 - 1e-10:
        return np.eye(3, dtype=np.float64)
    if c < -1.0 + 1e-10:
        ortho = np.array([1.0, 0.0, 0.0]) if abs(ua[0]) < 0.8 else np.array([0.0, 1.0, 0.0])
        return R.from_rotvec(math.pi * unit(np.cross(ua, ortho))).as_matrix()
    axis = unit(np.cross(ua, ub))
    return R.from_rotvec(axis * math.acos(c)).as_matrix()


def basis(forward: np.ndarray, normal: np.ndarray) -> np.ndarray:
    x = unit(forward)
    z = unit(normal - x * float(normal @ x))
    y = np.cross(z, x)
    return np.column_stack((x, y, z))


def scale_rot(r: np.ndarray, s: float) -> np.ndarray:
    return R.from_rotvec(R.from_matrix(r).as_rotvec() * s).as_matrix()


def mix_rot(r0: np.ndarray, r1: np.ndarray, a: float) -> np.ndarray:
    a = float(np.clip(a, 0.0, 1.0))
    return r0 @ scale_rot(r0.T @ r1, a)


def mix_mat(m0: np.ndarray, m1: np.ndarray, a: float) -> np.ndarray:
    a = float(np.clip(a, 0.0, 1.0))
    return rigid((1.0 - a) * m0[:3, 3] + a * m1[:3, 3], mix_rot(m0[:3, :3], m1[:3, :3], a))


def smootherstep(t0: float, t1: float, t: float) -> float:
    if t1 <= t0:
        return 1.0 if t >= t1 else 0.0
    x = max(0.0, min(1.0, (t - t0) / (t1 - t0)))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def eval_hermite_keys(t: float, keys: list[tuple[float, float]]) -> float:
    """Smooth C1/C2-like Catmull-Rom / monotone cubic interpolation over (time, value) keyframes."""
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    n = len(keys)
    # Find segment
    idx = 0
    for i in range(n - 1):
        if keys[i][0] <= t <= keys[i + 1][0]:
            idx = i
            break
    t0, v0 = keys[idx]
    t1, v1 = keys[idx + 1]
    dt = max(1e-8, t1 - t0)
    u = (t - t0) / dt

    # Compute Fritsch-Carlson monotone tangents (zero unintended overshoot!)
    slopes = [(keys[i + 1][1] - keys[i][1]) / max(1e-8, keys[i + 1][0] - keys[i][0]) for i in range(n - 1)]
    m = [0.0] * n
    m[0] = slopes[0]
    m[-1] = slopes[-1]
    for i in range(1, n - 1):
        if slopes[i - 1] * slopes[i] <= 0.0:
            m[i] = 0.0
        else:
            w1 = 2.0 * (keys[i + 1][0] - keys[i][0]) + (keys[i][0] - keys[i - 1][0])
            w2 = (keys[i + 1][0] - keys[i][0]) + 2.0 * (keys[i][0] - keys[i - 1][0])
            m[i] = (w1 + w2) / (w1 / slopes[i - 1] + w2 / slopes[i])
    m0 = m[idx] * dt
    m1 = m[idx + 1] * dt
    u2 = u * u
    u3 = u2 * u
    h00 = 2.0 * u3 - 3.0 * u2 + 1.0
    h10 = u3 - 2.0 * u2 + u
    h01 = -2.0 * u3 + 3.0 * u2
    h11 = u3 - u2
    return h00 * v0 + h10 * m0 + h01 * v1 + h11 * m1


def eval_vec_keys(t: float, keys: list[tuple[float, tuple[float, float, float]]]) -> np.ndarray:
    return np.array([
        eval_hermite_keys(t, [(k[0], k[1][0]) for k in keys]),
        eval_hermite_keys(t, [(k[0], k[1][1]) for k in keys]),
        eval_hermite_keys(t, [(k[0], k[1][2]) for k in keys]),
    ], dtype=np.float64)


# ---------------------------------------------------------------------------
# Player 342-Bone Rig Helper (Jason / Kaitlin)
# ---------------------------------------------------------------------------

class PlayerLocomotionRig:
    def __init__(self, data: dict):
        self.kind: str = data["kind"]
        self.mesh: str = data["mesh"]
        self.skeleton: str = data["skeleton"]
        self.names: list[str] = data["names"]
        self.parents: list[int] = data["parents"]
        self.ids: dict[str, int] = {n: i for i, n in enumerate(self.names)}

        self.rest = [mat(v) for v in data["rest"]]
        self.rest_local = to_local(self.rest, self.parents)
        self.idle = [mat(v) for v in data["idle"]]
        self.idle_local = to_local(self.idle, self.parents)

        # Clean base standing pose: uses `rest` forward-aligned lower body + `idle` relaxed shoulders/arms/fingers!
        self.pelvis_rest_p = self.rest[self.ids["pelvis"]][:3, 3].copy()
        self.pelvis_rest_r = rot(self.rest[self.ids["pelvis"]]).copy()
        self.pelvis_idle_p = self.idle[self.ids["pelvis"]][:3, 3].copy()

        self.foot_z_rest = {
            "l": float(self.rest[self.ids["foot_l"]][2, 3]),
            "r": float(self.rest[self.ids["foot_r"]][2, 3]),
        }
        self.ball_z_rest = {
            "l": float(self.rest[self.ids["ball_l"]][2, 3]),
            "r": float(self.rest[self.ids["ball_r"]][2, 3]),
        }
        self.foot_rest_r = {
            "l": rot(self.rest[self.ids["foot_l"]]).copy(),
            "r": rot(self.rest[self.ids["foot_r"]]).copy(),
        }
        self.ball_local_in_foot = {}
        for side in ("l", "r"):
            f_m = self.rest[self.ids["foot_" + side]]
            b_m = self.rest[self.ids["ball_" + side]]
            self.ball_local_in_foot[side] = (np.linalg.inv(f_m) @ b_m)[:3, 3].copy()

        self.leg_len = float(
            np.linalg.norm(self.rest[self.ids["calf_l"]][:3, 3] - self.rest[self.ids["thigh_l"]][:3, 3])
            + np.linalg.norm(self.rest[self.ids["foot_l"]][:3, 3] - self.rest[self.ids["calf_l"]][:3, 3])
        )
        # Anatomical proportion scale (Jason=1.00, Kaitlin slightly sleeker hip width & longer legs)
        self.is_female = (self.kind == "Kaitlin")
        self.stance_x = 11.2 if self.is_female else 13.0
        self.leg_scale = self.leg_len / 78.32

        # Build a clean neutral upright arm-idle template (aligned to rest pelvis/spine so unarmed arms look natural!)
        self.neutral_local = [m.copy() for m in self.rest_local]
        # Copy relaxed shoulder/arm/hand/finger local transforms from idle onto upright rest torso
        arm_prefixes = (
            "clavicle_", "upperarm_", "lowerarm_", "hand_",
            "thumb_", "index_", "middle_", "ring_", "pinky_",
            "neck_", "head",
        )
        for i, n in enumerate(self.names):
            if n.startswith(arm_prefixes) and "corrective" not in n and "twist" not in n:
                self.neutral_local[i] = self.idle_local[i].copy()
        self.neutral_world = fk(self.neutral_local, self.parents)

    def propagate_children(self, pose: list[np.ndarray], local: list[np.ndarray], roots: set[int]) -> set[int]:
        affected = set(roots)
        for i, p in enumerate(self.parents):
            if p in affected:
                affected.add(i)
                if i not in roots:
                    pose[i] = pose[p] @ local[i]
        return affected

    def solve_leg(
        self,
        pose: list[np.ndarray],
        base: list[np.ndarray],
        local: list[np.ndarray],
        side: str,
        foot_pos: np.ndarray,
        foot_pitch_deg: float,
        foot_yaw_deg: float,
        foot_roll_deg: float,
        toe_counter_pitch_deg: float,
        pivot_around_ball: bool = False,
        knee_out_bias: float = 0.10,
    ) -> dict:
        """Exact 2-bone anatomical leg IK with clean forward knee tracking (ZERO knock-knees/valgus),
        optional exact ball-of-foot ground pivot (0.000 cm toe error), and smooth thigh/calf twist."""
        u, e, h = [self.ids[n + "_" + side] for n in ("thigh", "calf", "foot")]
        A, E, W = [base[i][:3, 3].copy() for i in (u, e, h)]

        # Coordinate frame: +X = Left, +Y = Forward (toes), +Z = Up.
        # Right-hand rule around +X: +angle rotates +Y -> +Z (toes UP = dorsiflexion),
        #                            -angle rotates +Y -> -Z (toes DOWN = plantarflexion)!
        r_foot = (
            R.from_euler("z", foot_yaw_deg, degrees=True).as_matrix()
            @ R.from_euler("y", foot_roll_deg, degrees=True).as_matrix()
            @ R.from_euler("x", foot_pitch_deg, degrees=True).as_matrix()
            @ self.foot_rest_r[side]
        )

        T = foot_pos.copy()
        if pivot_around_ball:
            # Anchor ball_l/r at exact `ball_z_rest` while foot rotates by `foot_pitch_deg`!
            # When foot_pitch_deg < 0 (heel lifted, toe planted on floor), foot_z lifts cleanly so ball.z == ball_z_rest!
            z_before = float((self.foot_rest_r[side] @ self.ball_local_in_foot[side])[2])
            z_after = float((r_foot @ self.ball_local_in_foot[side])[2])
            T[2] += (z_before - z_after)

        a = float(np.linalg.norm(E - A))
        b = float(np.linalg.norm(W - E))
        vec = T - A
        dist_raw = float(np.linalg.norm(vec))
        axis = unit(vec)
        d = min(dist_raw, (a + b) * 0.992)
        d = max(d, abs(a - b) + 2.0)
        T = A + axis * d

        along = (a * a - b * b + d * d) / max(1e-8, 2.0 * d)
        h_tri = math.sqrt(max(0.0, a * a - along * along))

        # Anatomical forward knee plane: points along foot heading (+Y rotated by foot_yaw) with slight outward turnout!
        out_sign = 1.0 if side == "l" else -1.0
        knee_hint = R.from_euler("z", foot_yaw_deg * 0.65, degrees=True).as_matrix() @ np.array(
            [out_sign * knee_out_bias, 1.0, 0.08], dtype=np.float64
        )
        pole = unit(knee_hint - axis * float(knee_hint @ axis))
        knee = A + axis * along + pole * h_tri

        # Use basis-aligned thigh/calf rotations so knee hinge stays pure 1-DOF with zero twist collapse!
        n0 = unit(np.cross(E - A, W - E))
        n1 = unit(np.cross(knee - A, T - knee))
        if float(np.linalg.norm(np.cross(E - A, W - E))) < 1e-3:
            # Rest leg nearly straight: use medial-lateral +X axis as reference plane normal
            n0 = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        # Ensure consistent handedness of knee plane normal (points along +X for forward-bent knee)
        if float(n1[0]) < 0.0:
            n1 = -n1
        if float(n0[0]) < 0.0:
            n0 = -n0

        du = basis(knee - A, n1) @ basis(E - A, n0).T
        dl = between(du @ (W - E), T - knee) @ du

        pose[u] = rigid(A, du @ rot(base[u]))
        pose[e] = rigid(knee, dl @ rot(base[e]))
        pose[h] = rigid(T, r_foot)
        self.propagate_children(pose, local, {u, e, h})

        # Counter-pitch toe (`ball_l/r`) when forefoot is planted with heel lifted, OR gently flex toes in air!
        bi = self.ids.get("ball_" + side)
        if bi is not None and abs(toe_counter_pitch_deg) > 1e-4:
            r_toe = (
                R.from_euler("z", foot_yaw_deg, degrees=True).as_matrix()
                @ R.from_euler("x", toe_counter_pitch_deg, degrees=True).as_matrix()
                @ R.from_euler("z", -foot_yaw_deg, degrees=True).as_matrix()
            )
            pose[bi][:3, :3] = r_toe @ rot(pose[bi])
            self.propagate_children(pose, local, {bi})

        # Compute diagnostics
        knee_bend = float(np.degrees(np.arccos(np.clip(float(unit(knee - A) @ unit(T - knee)), -1.0, 1.0))))
        ball_z = float(pose[bi][2, 3]) if bi is not None else float(T[2])
        return {
            "knee_bend_deg": knee_bend,
            "foot_z": float(T[2]),
            "ball_z": ball_z,
            "reach": float(dist_raw / (a + b)),
        }

    def apply_upper_arms(
        self,
        pose: list[np.ndarray],
        local: list[np.ndarray],
        arm_l_eul: tuple[float, float, float],
        fore_l_eul: tuple[float, float, float],
        arm_r_eul: tuple[float, float, float],
        fore_r_eul: tuple[float, float, float],
    ):
        """Apply smooth athletic unarmed arm counter-balance in world/chest-aligned space."""
        for side, u_eul, f_eul in (("l", arm_l_eul, fore_l_eul), ("r", arm_r_eul, fore_r_eul)):
            iu = self.ids["upperarm_" + side]
            il = self.ids["lowerarm_" + side]
            # Delta rotation in world frame applied cleanly at upperarm then lowerarm
            ru = R.from_euler("xyz", u_eul, degrees=True).as_matrix()
            pose[iu][:3, :3] = ru @ rot(pose[iu])
            self.propagate_children(pose, local, {iu})
            rf = R.from_euler("xyz", f_eul, degrees=True).as_matrix()
            pose[il][:3, :3] = rf @ rot(pose[il])
            self.propagate_children(pose, local, {il})


# ---------------------------------------------------------------------------
# Shared Airborne Anchor Pose (`Fall` t=0 == `Jump` end == `JumpRun` end!)
# ---------------------------------------------------------------------------

def fall_anchor_params(rig: PlayerLocomotionRig) -> dict:
    """Exact shared airborne poised-descent pose guaranteeing 0.00 cm seam across Jump -> Fall -> JumpRun.
    Verified UE/MetaHuman axes (+X=Left, +Y=Forward, +Z=Up):
      - Pelvis/Spine X-rot: negative = lean FORWARD, positive = lean back
      - Foot X-rot        : negative = toes DOWN (plantarflexion), positive = toes UP (dorsiflexion)
      - Upperarm X-rot    : positive = swing FORWARD/UP, negative = swing BACK
      - Upperarm Y-rot    : LEFT negative = abduct OUTWARD (+X), RIGHT positive = abduct OUTWARD (-X)
      - Lowerarm X-rot    : positive = bend elbow FORWARD/UP!
    """
    sx = rig.stance_x
    ls = rig.leg_scale
    return {
        "pelvis_off": (0.0, -1.2, 1.0),
        "pelvis_eul": (-6.0, 1.0, 4.0),       # slight athletic forward brace
        "spine_eul": (-4.5, -0.7, -3.5),      # proud tactical forward readiness
        "foot_l": (sx * 1.02, 12.0 * ls, 14.5 * ls),   # poised extended lead leg (~48 deg knee) ready to catch!
        "foot_r": (-sx * 0.98, -14.5 * ls, 22.0 * ls), # relaxed trailing balance leg (~62 deg knee)
        "pitch_l": -6.0,    # gentle natural downward-ready foot angle (not rigid flat!)
        "pitch_r": -22.0,   # relaxed trailing plantarflexion (toes gracefully angled down)
        "yaw_l": 6.0,
        "yaw_r": -7.0,
        # Balanced airborne arms: compact athletic balance by ribs/hips, natural bent elbows (+34..+38 deg)!
        "arm_l": (4.0, -15.0, 4.0),
        "fore_l": (32.0, 0.0, -6.0),
        "arm_r": (6.0, 15.0, -4.0),
        "fore_r": (36.0, 0.0, 6.0),
    }


def evaluate_body_from_params(rig: PlayerLocomotionRig, p: dict) -> tuple[list[np.ndarray], dict]:
    local = [m.copy() for m in rig.neutral_local]
    world = fk(local, rig.parents)

    # 1) Pelvis translation & orientation
    i_pel = rig.ids["pelvis"]
    p_pel = rig.parents[i_pel]
    dR_pel = R.from_euler("xyz", p["pelvis_eul"], degrees=True).as_matrix()
    pel_pos = rig.pelvis_rest_p + np.asarray(p["pelvis_off"], dtype=np.float64)
    pel_rot = dR_pel @ rig.pelvis_rest_r
    local[i_pel] = np.linalg.inv(world[p_pel]) @ rigid(pel_pos, pel_rot)

    # 2) Distributed spine articulation (smooth athletic curve, never stiff stick or shrimp hunch!)
    dR_sp = R.from_euler("xyz", p["spine_eul"], degrees=True).as_matrix()
    for sp_name, w in (("spine_01", 0.24), ("spine_02", 0.24), ("spine_03", 0.24), ("spine_04", 0.16), ("spine_05", 0.12)):
        world = fk(local, rig.parents)
        isp = rig.ids[sp_name]
        psp = rig.parents[isp]
        step_r = scale_rot(dR_sp, w)
        local[isp][:3, :3] = rot(world[psp]).T @ step_r @ rot(world[psp]) @ local[isp][:3, :3]

    # 3) Forward gaze stabilization (neck + head stay level toward horizon!)
    world = fk(local, rig.parents)
    for nk_name, nw in (("neck_01", 0.42), ("head", 0.58)):
        ink = rig.ids[nk_name]
        pnk = rig.parents[ink]
        cur_w = rot(world[ink])
        tgt_w = rot(rig.neutral_world[ink])
        blended = mix_rot(cur_w, tgt_w, 0.72 * nw)
        local[ink][:3, :3] = rot(world[pnk]).T @ blended
        world = fk(local, rig.parents)

    base = fk(local, rig.parents)
    pose = [m.copy() for m in base]

    # 4) Unarmed arms counter-balance
    rig.apply_upper_arms(pose, local, p["arm_l"], p["fore_l"], p["arm_r"], p["fore_r"])

    # 5) Exact 2-bone leg IK with forward knee tracking + rigid ball-of-foot ground pivot when landing
    diag_l = rig.solve_leg(
        pose, base, local, "l",
        np.asarray(p["foot_l"], dtype=np.float64),
        foot_pitch_deg=float(p["pitch_l"]),
        foot_yaw_deg=float(p["yaw_l"]),
        foot_roll_deg=float(p.get("roll_l", 0.0)),
        toe_counter_pitch_deg=float(p.get("toe_l", 0.0)),
        pivot_around_ball=bool(p.get("pivot_ball_l", False)),
        knee_out_bias=0.07 if rig.is_female else 0.11,
    )
    diag_r = rig.solve_leg(
        pose, base, local, "r",
        np.asarray(p["foot_r"], dtype=np.float64),
        foot_pitch_deg=float(p["pitch_r"]),
        foot_yaw_deg=float(p["yaw_r"]),
        foot_roll_deg=float(p.get("roll_r", 0.0)),
        toe_counter_pitch_deg=float(p.get("toe_r", 0.0)),
        pivot_around_ball=bool(p.get("pivot_ball_r", False)),
        knee_out_bias=0.07 if rig.is_female else 0.11,
    )

    # 6) Sync auxiliary UE IK effector bones (`ik_foot_l/r`, `ik_hand_l/r`)
    for kind_b in ("foot", "hand"):
        for side in ("l", "r"):
            src_i = rig.ids[f"{kind_b}_{side}"]
            ik_i = rig.ids.get(f"ik_{kind_b}_{side}")
            if ik_i is not None:
                pose[ik_i] = pose[src_i] @ np.linalg.inv(base[src_i]) @ base[ik_i]

    return pose, {"l": diag_l, "r": diag_r}


# ---------------------------------------------------------------------------
# 4 Authored Clips Choreography (Jump, JumpRun, Fall, Land)
# ---------------------------------------------------------------------------

def build_jump_frame(rig: PlayerLocomotionRig, t: float, dur: float, is_run: bool) -> tuple[list[np.ndarray], dict]:
    """Standing/Slow Jump (`Jump`) OR Running/Sprinting Leap (`JumpRun`), 64 frames = 0.5333s @ 120fps.
    Frame 0 = crisp explosive upward push-off (NO delayed crouch!).
    Peak knee drive at 0.14-0.18s -> weightless apex crest at 0.325s -> exact Fall(t=0) by 0.46-0.533s!"""
    fa = fall_anchor_params(rig)
    sx = rig.stance_x
    ls = rig.leg_scale
    fz_l, fz_r = rig.foot_z_rest["l"], rig.foot_z_rest["r"]

    if not is_run:
        # Standing / Walk Jump: clean compact athletic upward drive, graceful open knees (<=70 deg!)
        pel_off_k = [
            (0.00, (0.0, -0.5,  0.0)),
            (0.14, (0.5,  0.5,  4.2)),
            (0.32, (0.2, -1.0,  2.2)),
            (0.46, fa["pelvis_off"]),
            (dur,  fa["pelvis_off"]),
        ]
        pel_eul_k = [
            (0.00, (-3.5,  1.5,  5.0)),
            (0.15, (-6.0,  3.2,  7.0)),
            (0.32, (-5.5,  1.8,  5.0)),
            (0.46, fa["pelvis_eul"]),
            (dur,  fa["pelvis_eul"]),
        ]
        sp_eul_k = [
            (0.00, (-2.0, -1.0, -4.5)),
            (0.15, (-4.0, -1.8, -6.0)),
            (0.32, (-3.5, -1.0, -4.5)),
            (0.46, fa["spine_eul"]),
            (dur,  fa["spine_eul"]),
        ]
        # Left leg (lead drive knee): explosive lift -> athletic ~76 deg peak -> smooth open to ready-catch!
        fl_k = [
            (0.00, (sx * 1.00, 12.5 * ls, 22.0 * ls)),
            (0.14, (sx * 1.02, 16.5 * ls, 31.5 * ls)),
            (0.28, (sx * 1.04, 14.5 * ls, 23.0 * ls)),
            (0.45, fa["foot_l"]),
            (dur,  fa["foot_l"]),
        ]
        # Right leg (push-off leg): crisp plantarflexed toe-off above Z=0 (ball_r_z >= +1.5cm, zero floor clip!)
        fr_k = [
            (0.00, (-sx * 0.96, -11.5 * ls, fz_r + 6.5)),
            (0.11, (-sx * 0.96, -15.5 * ls, 14.5 * ls)),
            (0.24, (-sx * 0.98, -16.0 * ls, 22.0 * ls)),
            (0.45, fa["foot_r"]),
            (dur,  fa["foot_r"]),
        ]
        pl_k = [(0.00, -20.0), (0.14, -24.0), (0.29, -12.0), (0.45, fa["pitch_l"]), (dur, fa["pitch_l"])]
        pr_k = [(0.00, -28.0), (0.12, -30.0), (0.26, -26.0), (0.45, fa["pitch_r"]), (dur, fa["pitch_r"])]
        # Unarmed arms: compact athletic opposite drive (natural bent elbows, never reaching stiffly out!)
        al_k = [(0.00, (-12.0, -11.0, 4.0)), (0.15, (-16.0, -15.0, 6.0)), (0.32, (2.0, -15.0, 4.0)), (0.46, fa["arm_l"]), (dur, fa["arm_l"])]
        fl_a_k = [(0.00, (38.0, 0.0, -6.0)), (0.15, (46.0, 0.0, -8.0)), (0.32, (36.0, 0.0, -6.0)), (0.46, fa["fore_l"]), (dur, fa["fore_l"])]
        ar_k = [(0.00, (16.0, 10.0, -6.0)), (0.15, (24.0, 13.0, -8.0)), (0.32, (12.0, 14.0, -5.0)), (0.46, fa["arm_r"]), (dur, fa["arm_r"])]
        fr_a_k = [(0.00, (54.0, 0.0, 8.0)), (0.15, (64.0, 0.0, 10.0)), (0.32, (42.0, 0.0, 7.0)), (0.46, fa["fore_r"]), (dur, fa["fore_r"])]
    else:
        # Running / Sprinting Leap (`JumpRun`): athletic forward split-stride leap -> gathers cleanly into Fall!
        pel_off_k = [
            (0.00, (0.0,  1.0,  0.5)),
            (0.15, (0.6,  2.0,  4.8)),
            (0.32, (0.3, -0.5,  2.4)),
            (0.47, fa["pelvis_off"]),
            (dur,  fa["pelvis_off"]),
        ]
        pel_eul_k = [
            (0.00, (-7.0,  2.0,  8.0)),
            (0.15, (-9.0,  4.0,  9.5)),
            (0.32, (-6.5,  2.0,  5.5)),
            (0.47, fa["pelvis_eul"]),
            (dur,  fa["pelvis_eul"]),
        ]
        sp_eul_k = [
            (0.00, (-4.5, -1.5, -7.0)),
            (0.15, (-6.0, -2.2, -8.0)),
            (0.32, (-4.0, -1.4, -4.5)),
            (0.47, fa["spine_eul"]),
            (dur,  fa["spine_eul"]),
        ]
        # Left leg (strong forward knee drive): assertive bounding stride (~76 deg), then opens forward-down!
        fl_k = [
            (0.00, (sx * 0.96, 22.0 * ls, 25.5 * ls)),
            (0.15, (sx * 0.98, 27.5 * ls, 33.5 * ls)),
            (0.30, (sx * 1.00, 19.5 * ls, 22.5 * ls)),
            (0.47, fa["foot_l"]),
            (dur,  fa["foot_l"]),
        ]
        # Right leg (powerful sprint push-off trail): long sleek rear extension -> gathers to Fall balance!
        fr_k = [
            (0.00, (-sx * 0.94, -22.5 * ls, fz_r + 6.5)),
            (0.14, (-sx * 0.94, -26.5 * ls, 18.0 * ls)),
            (0.28, (-sx * 0.96, -20.5 * ls, 22.5 * ls)),
            (0.47, fa["foot_r"]),
            (dur,  fa["foot_r"]),
        ]
        pl_k = [(0.00, -18.0), (0.15, -22.0), (0.31, -10.0), (0.47, fa["pitch_l"]), (dur, fa["pitch_l"])]
        pr_k = [(0.00, -34.0), (0.15, -34.0), (0.30, -26.0), (0.47, fa["pitch_r"]), (dur, fa["pitch_r"])]
        # Dynamic opposite sprint arms (right arm forward-up counterbalancing left knee, left arm back-bent!)
        al_k = [(0.00, (-24.0, -12.0, 6.0)), (0.15, (-28.0, -16.0, 8.0)), (0.32, (4.0, -18.0, 6.0)), (0.47, fa["arm_l"]), (dur, fa["arm_l"])]
        fl_a_k = [(0.00, (44.0, 0.0, -8.0)), (0.15, (50.0, 0.0, -10.0)), (0.32, (40.0, 0.0, -8.0)), (0.47, fa["fore_l"]), (dur, fa["fore_l"])]
        ar_k = [(0.00, (34.0, 12.0, -10.0)), (0.15, (42.0, 16.0, -12.0)), (0.32, (24.0, 18.0, -8.0)), (0.47, fa["arm_r"]), (dur, fa["arm_r"])]
        fr_a_k = [(0.00, (62.0, 0.0, 12.0)), (0.15, (68.0, 0.0, 14.0)), (0.32, (48.0, 0.0, 10.0)), (0.47, fa["fore_r"]), (dur, fa["fore_r"])]

    params = {
        "pelvis_off": eval_vec_keys(t, pel_off_k),
        "pelvis_eul": eval_vec_keys(t, pel_eul_k),
        "spine_eul": eval_vec_keys(t, sp_eul_k),
        "foot_l": eval_vec_keys(t, fl_k),
        "foot_r": eval_vec_keys(t, fr_k),
        "pitch_l": eval_hermite_keys(t, pl_k),
        "pitch_r": eval_hermite_keys(t, pr_k),
        "yaw_l": fa["yaw_l"],
        "yaw_r": fa["yaw_r"],
        "arm_l": eval_vec_keys(t, al_k),
        "fore_l": eval_vec_keys(t, fl_a_k),
        "arm_r": eval_vec_keys(t, ar_k),
        "fore_r": eval_vec_keys(t, fr_a_k),
    }
    return evaluate_body_from_params(rig, params)


def build_fall_frame(rig: PlayerLocomotionRig, t: float, dur: float) -> tuple[list[np.ndarray], dict]:
    """Controlled Poised Combat Descent Loop (`Fall`), 144 frames = 1.200s @ 120fps.
    100% periodic (frame 0 == frame 144 == Jump end pose!), zero frantic skydiving flail."""
    fa = fall_anchor_params(rig)
    w = 2.0 * math.pi * (t / dur)
    # Periodic harmonics that evaluate to EXACT 0.0 at t=0 and t=dur -> 0.00 cm Jump->Fall & loop seam!
    s1 = math.sin(w)
    s2 = math.sin(2.0 * w)
    c1 = 1.0 - math.cos(w)  # 0 at t=0 & t=dur, peaks smoothly at t=dur/2!

    params = {
        "pelvis_off": np.asarray(fa["pelvis_off"]) + np.array([0.5 * s1, 0.6 * c1, 1.4 * s1]),
        "pelvis_eul": np.asarray(fa["pelvis_eul"]) + np.array([1.4 * s1, 1.2 * s1, 1.5 * s1]),
        "spine_eul": np.asarray(fa["spine_eul"]) + np.array([-1.2 * s1 + 0.5 * s2, -0.8 * s1, -1.2 * s1]),
        "foot_l": np.asarray(fa["foot_l"]) + np.array([0.8 * s1, 2.2 * s1, 2.4 * c1 + 0.8 * s2]),
        "foot_r": np.asarray(fa["foot_r"]) + np.array([-0.8 * s1, -2.0 * s1, 2.2 * s1 - 0.6 * s2]),
        "pitch_l": fa["pitch_l"] - 4.5 * s1,
        "pitch_r": fa["pitch_r"] + 4.5 * s1,
        "yaw_l": fa["yaw_l"] + 1.5 * s1,
        "yaw_r": fa["yaw_r"] - 1.5 * s1,
        "arm_l": np.asarray(fa["arm_l"]) + np.array([3.5 * s1, -4.0 * c1, 2.0 * s1]),
        "fore_l": np.asarray(fa["fore_l"]) + np.array([3.0 * s1, 0.0, -2.0 * s1]),
        "arm_r": np.asarray(fa["arm_r"]) + np.array([-3.5 * s1, 4.0 * c1, -2.0 * s1]),
        "fore_r": np.asarray(fa["fore_r"]) + np.array([-3.0 * s1, 0.0, 2.0 * s1]),
    }
    return evaluate_body_from_params(rig, params)


def build_land_frame(rig: PlayerLocomotionRig, t: float, dur: float) -> tuple[list[np.ndarray], dict]:
    """Staggered Toe-Ball-Heel Shock Absorption & Springy Recovery (`Land`), 68 frames = 0.56667s @ 120fps.
    - 0.00s: Lead left forefoot catches ground FIRST (ball_l locked at ball_z_rest, heel up +18 deg!),
             rear right foot touches down 45ms later -> authentic staggered bipedal landing!
    - 0.13s: Elastic knee cushion apex (~62 deg knees tracking straight over toes, upright braced torso)
    - 0.13->0.48s: Springy athletic recovery with subtle elastic settle into exact Idle stance!"""
    sx = rig.stance_x
    ls = rig.leg_scale
    fz_l, fz_r = rig.foot_z_rest["l"], rig.foot_z_rest["r"]
    dip_z = -13.5 if rig.is_female else -15.5

    # Foot XY planted firmly during cushion (0.00 -> 0.28s) for ZERO ground skate!
    land_fl_xy = (sx * 1.06, 10.5 * ls)
    land_fr_xy = (-sx * 1.02, -11.5 * ls)

    # Pelvis elastic cushion curve (down -> smooth spring rise -> subtle elastic settle matching idle -1.9cm!)
    pel_off_k = [
        (0.00, (0.5, -1.2,  -5.2)),
        (0.06, (1.0, -2.4, -12.0)),
        (0.13, (0.8, -3.2,  dip_z)),
        (0.24, (0.4, -1.8,  dip_z * 0.48)),
        (0.38, (0.1, -0.5, -1.4)),
        (0.48, (0.0,  0.0, -1.9)),  # matches idle pelvis offset (~ -1.9 cm below rest!)
        (dur,  (0.0,  0.0, -1.9)),
    ]
    pel_eul_k = [
        (0.00, ( -7.0,  1.2,  3.5)),
        (0.13, (-12.5,  1.6,  2.5)),
        (0.28, ( -6.5,  0.8,  1.2)),
        (0.46, ( -1.5,  0.0,  0.0)),
        (dur,  ( -1.5,  0.0,  0.0)),
    ]
    sp_eul_k = [
        (0.00, ( -4.5, -0.8, -3.0)),
        (0.14, (-10.5, -1.2, -2.0)),
        (0.30, ( -5.0, -0.5, -0.8)),
        (0.46, ( -1.0,  0.0,  0.0)),
        (dur,  ( -1.0,  0.0,  0.0)),
    ]

    # Left foot: forefoot catches floor at t=0.00s (pitch=-18 deg heel lifted, pivoted on ball_l -> ball_z == ball_z_rest!)
    # and rolls smoothly heel-down by t=0.065s!
    pitch_l = eval_hermite_keys(t, [(0.00, -18.0), (0.065, 0.0), (dur, 0.0)])
    # Right foot: touches forefoot at t=0.045s (3.8cm drop from 0.00->0.045s), rolls heel-down by t=0.105s!
    r_air_z = eval_hermite_keys(t, [(0.00, 3.8), (0.045, 0.0), (dur, 0.0)])
    pitch_r = eval_hermite_keys(t, [(0.00, -22.0), (0.045, -16.0), (0.105, 0.0), (dur, 0.0)])

    # Counter-bend toes UP (+deg) so ball stays flat on floor while heel is lifted!
    toe_l = -pitch_l * 0.85 if pitch_l < -0.5 else 0.0
    toe_r = -pitch_r * 0.85 if (t >= 0.045 and pitch_r < -0.5) else 0.0

    # Unarmed arms: natural compact outward shock-absorption balance -> smooth return to relaxed sides!
    al_k = [(0.00, (4.0, -15.0, 4.0)), (0.14, (6.0, -18.0, 4.0)), (0.34, (2.0, -6.0, 1.0)), (0.50, (0.0, 0.0, 0.0)), (dur, (0.0, 0.0, 0.0))]
    fl_a_k = [(0.00, (32.0, 0.0, -6.0)), (0.14, (38.0, 0.0, -6.0)), (0.34, (12.0, 0.0, -2.0)), (0.50, (0.0, 0.0, 0.0)), (dur, (0.0, 0.0, 0.0))]
    ar_k = [(0.00, (6.0, 15.0, -4.0)), (0.14, (8.0, 18.0, -4.0)), (0.34, (2.0, 6.0, -1.0)), (0.50, (0.0, 0.0, 0.0)), (dur, (0.0, 0.0, 0.0))]
    fr_a_k = [(0.00, (36.0, 0.0, 6.0)), (0.14, (40.0, 0.0, 6.0)), (0.34, (12.0, 0.0, 2.0)), (0.50, (0.0, 0.0, 0.0)), (dur, (0.0, 0.0, 0.0))]

    params = {
        "pelvis_off": eval_vec_keys(t, pel_off_k),
        "pelvis_eul": eval_vec_keys(t, pel_eul_k),
        "spine_eul": eval_vec_keys(t, sp_eul_k),
        "foot_l": np.array([land_fl_xy[0], land_fl_xy[1], fz_l], dtype=np.float64),
        "foot_r": np.array([land_fr_xy[0], land_fr_xy[1], fz_r + r_air_z], dtype=np.float64),
        "pitch_l": pitch_l,
        "pitch_r": pitch_r,
        "yaw_l": 7.0,
        "yaw_r": -8.0,
        "toe_l": toe_l,
        "toe_r": toe_r,
        "pivot_ball_l": True,
        "pivot_ball_r": True,
        "arm_l": eval_vec_keys(t, al_k),
        "fore_l": eval_vec_keys(t, fl_a_k),
        "arm_r": eval_vec_keys(t, ar_k),
        "fore_r": eval_vec_keys(t, fr_a_k),
    }
    pose, diag = evaluate_body_from_params(rig, params)

    # Smooth final settle into exact `rig.idle` during [0.46s .. dur] so stationary landings exit with 0.00 cm pop!
    w_idle = smootherstep(0.44, dur, t)
    if w_idle > 1e-5:
        pose = [mix_mat(pose[i], rig.idle[i], w_idle) for i in range(len(pose))]
    return pose, diag


# ---------------------------------------------------------------------------
# Master Serialization & QA Telemetry
# ---------------------------------------------------------------------------

CLIPS_SPEC = [
    ("Jump",    64,  False, "A_Jump3P_{kind}_Start"),
    ("JumpRun", 64,  False, "A_Jump3P_{kind}_RunStart"),
    ("Fall",    144, True,  "A_Jump3P_{kind}_FallLoop"),
    ("Land",    68,  False, "A_Jump3P_{kind}_Land"),
]


def author_one(rig: PlayerLocomotionRig, role: str, n_frames: int, is_loop: bool, asset_name: str) -> dict:
    dur = n_frames / float(FPS)
    tracks: dict[str, list[list[float]]] = {n: [] for n in rig.names}
    prev_q: dict[str, np.ndarray] = {}

    max_knee_l = 0.0
    max_knee_r = 0.0
    min_ball_z = 999.0
    max_reach = 0.0

    for k in range(n_frames + 1):
        t = k / float(FPS)
        if role == "Jump":
            pose, diag = build_jump_frame(rig, t, dur, is_run=False)
        elif role == "JumpRun":
            pose, diag = build_jump_frame(rig, t, dur, is_run=True)
        elif role == "Fall":
            pose, diag = build_fall_frame(rig, t, dur)
        elif role == "Land":
            pose, diag = build_land_frame(rig, t, dur)
        else:
            raise ValueError(role)

        max_knee_l = max(max_knee_l, diag["l"]["knee_bend_deg"])
        max_knee_r = max(max_knee_r, diag["r"]["knee_bend_deg"])
        min_ball_z = min(min_ball_z, diag["l"]["ball_z"], diag["r"]["ball_z"])
        max_reach = max(max_reach, diag["l"]["reach"], diag["r"]["reach"])

        loc = to_local(pose, rig.parents)
        for i, n in enumerate(rig.names):
            m = loc[i]
            q = R.from_matrix(m[:3, :3]).as_quat()
            q = q / max(1e-10, float(np.linalg.norm(q)))
            if n in prev_q and float(q @ prev_q[n]) < 0.0:
                q = -q
            prev_q[n] = q
            tracks[n].append([
                round(float(m[0, 3]), 6), round(float(m[1, 3]), 6), round(float(m[2, 3]), 6),
                round(float(q[0]), 7), round(float(q[1]), 7), round(float(q[2]), 7), round(float(q[3]), 7),
                1.0, 1.0, 1.0,
            ])

    payload = {
        "feature": "PlayerJump3P20261209",
        "kind": rig.kind,
        "role": role,
        "asset_name": asset_name,
        "mesh": rig.mesh,
        "skeleton": rig.skeleton,
        "fps": FPS,
        "num_frames": n_frames,
        "duration_sec": round(dur, 6),
        "is_loop": is_loop,
        "metrics": {
            "max_knee_bend_l_deg": round(max_knee_l, 1),
            "max_knee_bend_r_deg": round(max_knee_r, 1),
            "min_ball_z_cm": round(min_ball_z, 3),
            "max_leg_reach": round(max_reach, 3),
        },
        "tracks": tracks,
    }
    out_path = MASTERS_DIR / f"{asset_name}.json"
    raw_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    out_path.write_bytes(raw_bytes)
    sha = hashlib.sha256(raw_bytes).hexdigest()

    print(
        f"[OK] {asset_name:28s} {n_frames:3d}f ({dur:.3f}s) "
        f"kneeMaxL/R={max_knee_l:4.1f}/{max_knee_r:4.1f}deg "
        f"minBallZ={min_ball_z:5.2f}cm reach={max_reach:.3f}"
    )
    return {
        "kind": rig.kind,
        "role": role,
        "asset_name": asset_name,
        "mesh": rig.mesh,
        "skeleton": rig.skeleton,
        "fps": FPS,
        "num_frames": n_frames,
        "duration_sec": round(dur, 6),
        "is_loop": is_loop,
        "master_json": str(out_path),
        "master_sha256": sha,
        "metrics": payload["metrics"],
    }


def main():
    t0 = time.time()
    entries = []
    for kind in ("Jason", "Kaitlin"):
        rig_data = json.loads((PROD_DIR / f"rig_export_{kind}.json").read_text(encoding="utf-8"))
        rig = PlayerLocomotionRig(rig_data)
        for role, n_frames, is_loop, tmpl in CLIPS_SPEC:
            entries.append(author_one(rig, role, n_frames, is_loop, tmpl.format(kind=kind)))

    manifest = {
        "feature": "PlayerJump3P20261209",
        "fps": FPS,
        "entries": entries,
        "elapsed_sec": round(time.time() - t0, 2),
        "timestamp": time.time(),
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] {len(entries)}/8 jump/fall/land masters authored in {manifest['elapsed_sec']}s -> {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
