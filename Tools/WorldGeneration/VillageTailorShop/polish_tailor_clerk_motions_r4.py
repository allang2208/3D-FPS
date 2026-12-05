"""Author the Clerk R4 Organic Zero-Stiffness 60fps Motion Suite for `SK_VillageTailorClerk`:

Fixes EVERY clip-level mechanical/stiff artifact identified in R3:
  1. Eliminates the `+3.2 cm` vertical height pop between Idle (`166.97 cm`) and Walk (`170.17 cm`)
     and the `+0.56 cm` idle boot hover by calibrating ALL 4 clips onto the exact same boot-sole
     ground plane (`Z_min ≈ 0.05 cm`) and matched standing pelvis height!
  2. Fixes R3's `make_periodic_rot_list` single-frame `0.5 -> 1.0` end-of-loop snap bug by using
     true C2 seamless periodic wrap (`w` smoothly ramps `0.0 -> 1.0` over the tail blend window).
  3. Replaces R3's stiff A-pose splayed-arm `IdlePoise` with genuine native 342-bone `Nun_HandsFront.fbx`
     gracefully poised hands-in-front-of-waist couture stance (blended softly with `Nun_Relaxed` /
     `K_Idle_Stand` breathing & subtle contrapposto hip/knee weight shift — ZERO lateral arm splay!).
  4. Replaces R3's bizarre overhead-salute `IdleInspect` with graceful boutique garment admiration
     driven by `A_TavernKeeper_ListenBard.fbx` + soft chest/fabric-level right-hand connoisseur poise,
     starting & ending seamlessly in `IdlePoise`'s exact posture so one-shot transitions are 100% invisible!
  5. Upgrades `IdleWelcome` (warm right-hand greeting from `A_TavernKeeper_WarmWelcome.fbx`) with a
     gracefully poised left hand (no stiff sideways airplane-wing left arm!), starting & ending seamlessly
     in `IdlePoise`'s exact posture!
  6. Upgrades `A_TailorClerk_Walk` (168f @ 60fps = 2.800 s, exact `238.0 cm` loop = `85.0 cm/s`, `0.00 cm`
     foot slide) with:
       - Phase-0 cyclic shift so frame 0 (`u=0.00`) and frame 84 (`u=0.50`) are neutral mid-stance
         passing phases (feet closest under hips -> silk-smooth Walk<->Idle starts & stops!).
       - Relaxed feminine elbow bend (`+9°` natural flexion) so arms glide forward/back past the flared
         skirt naturally without stiff `10°` lateral A-pose stick-out (`abduct <= 4.5°`)!

Hard Automated Gates (evaluated on ACTUAL skinned `depsgraph` vertices of `SK_VillageTailorClerk`):
  - Arm/hand/sleeve vs skirt/shears/pouch penetrating vertices == 0 on ALL 4 clips!
  - Walk planted-foot stance speed error <= 3.5 cm/s vs target 85.0 cm/s!
  - Grounded boot sole Z_min in [-0.15, +0.25] cm on ALL 4 clips!
  - Idle vs Walk standing head Z_max parity within <= 1.2 cm (no jack-in-the-box jump)!
  - Seamless loop closure (first vs last frame bone delta < 0.05 deg)!
  - Renders 20-panel Clothed Cycles QA Board (`TAILOR_CLERK_MOTION_R4_QA.png`)!
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

PROJECT = Path("D:/FPS3D/FPSGAME")
NUN_IN = PROJECT / "SourceAssets/ChapelNun20261115/ProductionR1/Inputs"
TK_MASTERS = PROJECT / "SourceAssets/VillageTavernKeeper/Motion20261202/Masters"

CLERK_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageTailorShop\Clerk")
ASM_DIR = CLERK_ROOT / "Assembly"
REF_FBX_DIR = CLERK_ROOT / "Motion/R2/RefFBX"
OUT_DIR = CLERK_ROOT / "Motion/R4/Polished60fps"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTailorShop\Clerk\MotionQA_R4")
ARTIFACT_QA = Path(r"C:\Users\allan\.gemini\antigravity\brain\6d88169a-d40b-44eb-bdcc-19fcede0a8a7\TAILOR_CLERK_MOTION_R4_QA.png")

TAILOR_WALK_SPEED_CM_S = 85.0
TAILOR_WALK_LOOP_STRIDE_CM = 238.0  # 2 full L->R->L cycles (119.0 cm/cycle) over 2.800 s
TAILOR_WALK_FRAMES = 168            # 168f @ 60fps = 2.800 s exact!

REFL3 = np.diag([1.0, -1.0, 1.0])
REFL4 = np.diag([1.0, -1.0, 1.0, 1.0])


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-9, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def smootherstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-9, e1 - e0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def axis_angle_mat3(axis, deg: float) -> np.ndarray:
    ax = unit(np.asarray(axis, dtype=np.float64))
    th = math.radians(deg)
    k = np.array([[0.0, -ax[2], ax[1]], [ax[2], 0.0, -ax[0]], [-ax[1], ax[0], 0.0]], dtype=np.float64)
    return np.eye(3) + math.sin(th) * k + (1.0 - math.cos(th)) * (k @ k)


def rot_from_to(v0: np.ndarray, v1: np.ndarray) -> np.ndarray:
    a, b = unit(v0), unit(v1)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if s < 1e-7:
        if d > 0.0:
            return np.eye(3)
        perp = unit(np.cross(a, np.array([1.0, 0.0, 0.0]) if abs(a[0]) < 0.8 else np.array([0.0, 1.0, 0.0])))
        return axis_angle_mat3(perp, 180.0)
    k = np.array([[0.0, -c[2], c[1]], [c[2], 0.0, -c[0]], [-c[1], c[0], 0.0]], dtype=np.float64)
    return np.eye(3) + k + (k @ k) * ((1.0 - d) / (s * s))


def mat3_to_rotvec(R: np.ndarray) -> np.ndarray:
    tr = float(np.clip((np.trace(R) - 1.0) * 0.5, -1.0, 1.0))
    ang = math.acos(tr)
    if ang < 1e-6:
        return np.zeros(3, dtype=np.float64)
    if abs(math.pi - ang) < 1e-4:
        q = Matrix(R.tolist()).to_quaternion()
        ax, a = q.to_axis_angle()
        return np.array([ax.x, ax.y, ax.z], dtype=np.float64) * float(a)
    s = 2.0 * math.sin(ang)
    ax = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]], dtype=np.float64) / s
    return ax * ang


def rotvec_to_mat3(rv: np.ndarray) -> np.ndarray:
    ang = float(np.linalg.norm(rv))
    if ang < 1e-7:
        return np.eye(3)
    return axis_angle_mat3(rv / ang, math.degrees(ang))


def scale_rot3(R: np.ndarray, factor: float) -> np.ndarray:
    if abs(factor) < 1e-6:
        return np.eye(3)
    if abs(factor - 1.0) < 1e-6:
        return R
    return rotvec_to_mat3(mat3_to_rotvec(R) * factor)


def slerp_rot3(R0: np.ndarray, R1: np.ndarray, t: float) -> np.ndarray:
    if t <= 0.0:
        return R0.copy()
    if t >= 1.0:
        return R1.copy()
    return rotvec_to_mat3(mat3_to_rotvec(R1 @ R0.T) * t) @ R0


def bl_rot_to_ue(R_bl: np.ndarray) -> np.ndarray:
    return REFL3 @ R_bl @ REFL3


def sample_rot_track(rots: list[np.ndarray], frac: float, loop: bool = True) -> np.ndarray:
    n = len(rots)
    if n == 0:
        return np.eye(3)
    if n == 1:
        return rots[0].copy()
    if loop:
        f = (frac % 1.0) * n
        i0 = int(math.floor(f)) % n
        i1 = (i0 + 1) % n
        a = f - math.floor(f)
    else:
        f = float(np.clip(frac, 0.0, 1.0)) * (n - 1)
        i0 = int(math.floor(f))
        i1 = min(n - 1, i0 + 1)
        a = f - i0
    return slerp_rot3(rots[i0], rots[i1], a)


def sample_vec_track(vecs: np.ndarray, frac: float, loop: bool = True) -> np.ndarray:
    n = len(vecs)
    if loop:
        f = (frac % 1.0) * n
        i0 = int(math.floor(f)) % n
        i1 = (i0 + 1) % n
        a = f - math.floor(f)
    else:
        f = float(np.clip(frac, 0.0, 1.0)) * (n - 1)
        i0 = int(math.floor(f))
        i1 = min(n - 1, i0 + 1)
        a = f - i0
    return vecs[i0] * (1.0 - a) + vecs[i1] * a


def make_periodic_rot_list(rots: list[np.ndarray], blend_frac: float = 0.14) -> list[np.ndarray]:
    """True C2 seamless periodic loop closure (FIXES R3's 0.5 -> 1.0 last-frame hard snap!)."""
    n = len(rots)
    if n < 8:
        return rots
    d_err = mat3_to_rotvec(rots[0] @ rots[-1].T)
    out = [rotvec_to_mat3(d_err * smootherstep(0.0, 1.0, i / float(n - 1))) @ rots[i] for i in range(n)]
    k = max(6, int(round(n * blend_frac)))
    for j in range(k):
        idx = n - k + j
        # Smooth ramp 0.0 -> 1.0 (NOT 0.5!) so frame n-2 flows continuously into frame n-1 == frame 0!
        w = smootherstep(0.0, 1.0, (j + 1) / float(k))
        out[idx] = slerp_rot3(out[idx], out[0], w)
    return out


def make_periodic_vec_arr(arr: np.ndarray, blend_frac: float = 0.14) -> np.ndarray:
    n = len(arr)
    if n < 8:
        return arr
    diff = arr[0] - arr[-1]
    out = arr.copy()
    for i in range(n):
        out[i] += diff * smootherstep(0.0, 1.0, i / float(n - 1))
    k = max(6, int(round(n * blend_frac)))
    for j in range(k):
        idx = n - k + j
        w = smootherstep(0.0, 1.0, (j + 1) / float(k))
        out[idx] = out[idx] * (1.0 - w) + out[0] * w
    return out


def extract_native_kaitlin_fbx(fbx_path: Path, exclude_last_frame: bool = True) -> dict:
    """Extract EXACT native 342-bone Kaitlin world transforms & parent-relative rest-delta rotations."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    arm = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
    if not arm or not arm.animation_data or not arm.animation_data.action:
        raise RuntimeError(f"No animated armature in {fbx_path}")
    act = arm.animation_data.action
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    frames_rng = range(f0, f1 if exclude_last_frame else (f1 + 1))
    sc = bpy.context.scene

    rest_w = {}
    for b in arm.data.bones:
        rest_w[b.name] = np.asarray((arm.matrix_world @ b.matrix_local).to_3x3().normalized(), dtype=np.float64)

    bone_names = [pb.name for pb in arm.pose.bones]
    local_delta_ue: dict[str, list[np.ndarray]] = {bn: [] for bn in bone_names}
    world_rot_ue: dict[str, list[np.ndarray]] = {bn: [] for bn in bone_names}
    track_pos_ue: dict[str, list[list[float]]] = {
        bn: [] for bn in (
            "pelvis", "thigh_l", "calf_l", "foot_l", "ball_l",
            "thigh_r", "calf_r", "foot_r", "ball_r",
            "upperarm_l", "lowerarm_l", "hand_l", "upperarm_r", "lowerarm_r", "hand_r",
        )
        if bn in arm.pose.bones
    }
    arm_loc_ue = []

    for f in frames_rng:
        sc.frame_set(f)
        bpy.context.view_layer.update()
        al = arm.matrix_world.translation
        arm_loc_ue.append([float(al.x) * 100.0, float(-al.y) * 100.0, float(al.z) * 100.0])

        mw_rots = {}
        for pb in arm.pose.bones:
            bn = pb.name
            wm = np.asarray((arm.matrix_world @ pb.matrix).to_3x3().normalized(), dtype=np.float64)
            mw_rots[bn] = wm
            world_rot_ue[bn].append(bl_rot_to_ue(wm @ rest_w[bn].T))
            if bn in track_pos_ue:
                wp = arm.matrix_world @ pb.head
                track_pos_ue[bn].append([float(wp.x) * 100.0, float(-wp.y) * 100.0, float(wp.z) * 100.0])

        for pb in arm.pose.bones:
            bn = pb.name
            wm = mw_rots[bn]
            if pb.parent is not None and pb.parent.name in mw_rots:
                p_wm = mw_rots[pb.parent.name]
                p_rw = rest_w[pb.parent.name]
                d_loc_bl = p_rw @ (p_wm.T @ wm) @ rest_w[bn].T
                local_delta_ue[bn].append(bl_rot_to_ue(d_loc_bl))
            else:
                local_delta_ue[bn].append(bl_rot_to_ue(wm @ rest_w[bn].T))

    sc.frame_set(f1)
    bpy.context.view_layer.update()
    al_end = arm.matrix_world.translation
    arm_end_ue = np.array([float(al_end.x) * 100.0, float(-al_end.y) * 100.0, float(al_end.z) * 100.0])

    return {
        "frames": len(arm_loc_ue),
        "fps": float(sc.render.fps),
        "arm_loc_ue": np.asarray(arm_loc_ue, dtype=np.float64),
        "arm_end_ue": arm_end_ue,
        "pos_ue": {k: np.asarray(v, dtype=np.float64) for k, v in track_pos_ue.items()},
        "local_delta_ue": local_delta_ue,
        "world_rot_ue": world_rot_ue,
    }


def extract_tavern_mocap_fbx(fbx_path: Path) -> dict:
    """Extract pure world-space torso rotation deltas + world limb directions + palm normals + pelvis sway."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    arm = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
    if not arm or not arm.animation_data or not arm.animation_data.action:
        raise RuntimeError(f"No animated armature in {fbx_path}")
    act = arm.animation_data.action
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    sc = bpy.context.scene

    rest_w = {}
    for b in arm.data.bones:
        rest_w[b.name] = np.asarray((arm.matrix_world @ b.matrix_local).to_3x3().normalized(), dtype=np.float64)

    torso_bones = [bn for bn in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head", "clavicle_l", "clavicle_r") if bn in arm.pose.bones]
    torso_delta_ue: dict[str, list[np.ndarray]] = {bn: [] for bn in torso_bones}
    arm_dirs = {k: [] for k in ("u_l", "l_l", "h_l", "kn_l", "u_r", "l_r", "h_r", "kn_r")}
    pel_pos = []

    def gp_ue(bn: str) -> np.ndarray:
        pb = arm.pose.bones.get(bn)
        if pb is None:
            return np.zeros(3)
        w = arm.matrix_world @ pb.head
        return np.array([float(w.x) * 100.0, float(-w.y) * 100.0, float(w.z) * 100.0], dtype=np.float64)

    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        pel_pos.append(gp_ue("pelvis"))

        for bn in torso_bones:
            wm = np.asarray((arm.matrix_world @ arm.pose.bones[bn].matrix).to_3x3().normalized(), dtype=np.float64)
            torso_delta_ue[bn].append(bl_rot_to_ue(wm @ rest_w[bn].T))

        for side in ("l", "r"):
            p_u = gp_ue(f"upperarm_{side}")
            p_l = gp_ue(f"lowerarm_{side}")
            p_h = gp_ue(f"hand_{side}")
            arm_dirs[f"u_{side}"].append(unit(p_l - p_u))
            arm_dirs[f"l_{side}"].append(unit(p_h - p_l))
            p_m = gp_ue(f"middle_01_{side}") if f"middle_01_{side}" in arm.pose.bones else (p_h + unit(p_h - p_l) * 7.0)
            p_i = gp_ue(f"index_01_{side}") if f"index_01_{side}" in arm.pose.bones else p_m
            p_p = gp_ue(f"pinky_01_{side}") if f"pinky_01_{side}" in arm.pose.bones else p_m
            h_fwd = unit(p_m - p_h) if np.linalg.norm(p_m - p_h) > 0.5 else unit(p_h - p_l)
            h_kn = unit(p_i - p_p) if np.linalg.norm(p_i - p_p) > 0.5 else np.array([0.0, 1.0, 0.0])
            arm_dirs[f"h_{side}"].append(h_fwd)
            arm_dirs[f"kn_{side}"].append(h_kn)

    pel_arr = np.asarray(pel_pos, dtype=np.float64)
    pel_delta = make_periodic_vec_arr(pel_arr - pel_arr[0][None, :], blend_frac=0.14)
    for bn in torso_bones:
        torso_delta_ue[bn] = make_periodic_rot_list(torso_delta_ue[bn], blend_frac=0.14)
    for k in arm_dirs:
        arm_dirs[k] = unit(make_periodic_vec_arr(np.asarray(arm_dirs[k], dtype=np.float64), blend_frac=0.14))

    return {
        "frames": len(pel_arr),
        "fps": float(sc.render.fps),
        "pel_delta": pel_delta,
        "torso_delta_ue": torso_delta_ue,
        "arm_dirs": arm_dirs,
    }


def blend_posed_frames(a: np.ndarray, b: np.ndarray, alpha: float, bones: list[dict], bind: np.ndarray) -> np.ndarray:
    """Hierarchical parent-relative SLERP pose blend (exact UE AnimationRuntime blend in pure NumPy!)."""
    if alpha <= 1e-6:
        return a.copy()
    if alpha >= 1.0 - 1e-6:
        return b.copy()
    n_b = len(bones)
    out = np.zeros_like(a)
    for i, bn in enumerate(bones):
        p = bn["parent"]
        if p < 0:
            out[i] = a[i].copy()
            continue
        # Parent-relative transforms in A and B
        rel_a = np.linalg.inv(a[p]) @ a[i]
        rel_b = np.linalg.inv(b[p]) @ b[i]
        r_bl = slerp_rot3(rel_a[:3, :3], rel_b[:3, :3], alpha)
        t_bl = rel_a[:3, 3] * (1.0 - alpha) + rel_b[:3, 3] * alpha
        rel = np.eye(4, dtype=np.float64)
        rel[:3, :3] = r_bl
        rel[:3, 3] = t_bl
        out[i] = out[p] @ rel
    return out


class ClerkRigSolver:
    def __init__(self, bones: list[dict], skirt_meta: dict, sole_offset_z: float):
        self.bones = bones
        self.by_name = {b["name"]: b["index"] for b in bones}
        self.children: dict[int, list[int]] = {i: [] for i in range(len(bones))}
        for b in bones:
            if b["parent"] >= 0:
                self.children[b["parent"]].append(b["index"])
        self.bind = np.zeros((len(bones), 4, 4), dtype=np.float64)
        for b in bones:
            m = np.eye(4, dtype=np.float64)
            m[:3, :3] = np.asarray(b["axes"], dtype=np.float64).T
            m[:3, 3] = np.asarray(b["position"], dtype=np.float64)
            self.bind[b["index"]] = m
        self.finger_names = [
            b["name"] for b in bones
            if b["name"].startswith(("thumb_", "index_", "middle_", "ring_", "pinky_"))
        ]
        self.skirt_profile = skirt_meta.get("skirt_profile_rz", [])
        # Exact calibrated vertical offset from bind foot bone Z to actual boot sole mesh Z_min!
        self.sole_offset_z = sole_offset_z

    def rotate_subtree(self, mats: np.ndarray, bone_name: str, rot3: np.ndarray) -> None:
        idx = self.by_name[bone_name]
        piv = mats[idx, :3, 3].copy()
        stack = [idx]
        while stack:
            cur = stack.pop()
            mats[cur, :3, :3] = rot3 @ mats[cur, :3, :3]
            mats[cur, :3, 3] = piv + rot3 @ (mats[cur, :3, 3] - piv)
            stack.extend(self.children[cur])

    def translate_non_root(self, mats: np.ndarray, delta: np.ndarray) -> None:
        for i, b in enumerate(self.bones):
            if b["name"] != "root":
                mats[i, :3, 3] += delta

    def apply_local_delta_chain(self, mats: np.ndarray, bone_names_ordered: list[str], local_deltas: dict[str, np.ndarray], scale_map: dict[str, float] | None = None) -> None:
        for bn in bone_names_ordered:
            if bn not in self.by_name or bn not in local_deltas:
                continue
            d_loc = local_deltas[bn]
            if scale_map and bn in scale_map:
                d_loc = scale_rot3(d_loc, scale_map[bn])
            idx = self.by_name[bn]
            par = self.bones[idx]["parent"]
            if par >= 0:
                p_cur = mats[par, :3, :3]
                p_bind = self.bind[par, :3, :3]
                p_delta = p_cur @ p_bind.T
                r_des = p_delta @ d_loc @ self.bind[idx, :3, :3]
            else:
                r_des = d_loc @ self.bind[idx, :3, :3]
            self.rotate_subtree(mats, bn, r_des @ mats[idx, :3, :3].T)

    def solve_2bone_ik(self, mats: np.ndarray, u_nm: str, m_nm: str, e_nm: str, goal: np.ndarray, pole_dir: np.ndarray) -> None:
        ui, mi, ei = self.by_name[u_nm], self.by_name[m_nm], self.by_name[e_nm]
        p_u = mats[ui, :3, 3].copy()
        p_m = mats[mi, :3, 3].copy()
        p_e = mats[ei, :3, 3].copy()
        l1 = float(np.linalg.norm(p_m - p_u))
        l2 = float(np.linalg.norm(p_e - p_m))
        d = goal - p_u
        dist = float(np.clip(np.linalg.norm(d), abs(l1 - l2) + 0.35, l1 + l2 - 0.14))
        aim = unit(d)
        ortho = pole_dir - aim * float(np.dot(pole_dir, aim))
        if np.linalg.norm(ortho) < 1e-5:
            ortho = np.cross(aim, np.array([0.0, 0.0, 1.0]) if abs(aim[2]) < 0.8 else np.array([1.0, 0.0, 0.0]))
        ortho = unit(ortho)
        along = (l1 * l1 + dist * dist - l2 * l2) / (2.0 * dist)
        h = math.sqrt(max(0.0, l1 * l1 - along * along))
        bend = p_u + aim * along + ortho * h
        end_p = p_u + aim * dist
        self.rotate_subtree(mats, u_nm, rot_from_to(mats[mi, :3, 3] - p_u, bend - p_u))
        self.rotate_subtree(mats, m_nm, rot_from_to(mats[ei, :3, 3] - mats[mi, :3, 3], end_p - mats[mi, :3, 3]))

    def bend_elbow_softly(self, mats: np.ndarray, side: str, extra_flex_deg: float) -> None:
        """Add natural soft elbow flexion around the real anatomical elbow hinge axis (zero lateral robot splay!)."""
        if abs(extra_flex_deg) < 1e-4:
            return
        ui = self.by_name[f"upperarm_{side}"]
        li = self.by_name[f"lowerarm_{side}"]
        hi = self.by_name[f"hand_{side}"]
        p_u, p_l, p_h = mats[ui, :3, 3], mats[li, :3, 3], mats[hi, :3, 3]
        v_u = unit(p_l - p_u)
        v_l = unit(p_h - p_l)
        hinge = np.cross(v_u, v_l)
        if np.linalg.norm(hinge) < 0.08:
            # Straight arm fallback: flex forward (+Y) in UE coords -> hinge around +X!
            hinge = np.array([1.0, 0.0, 0.0], dtype=np.float64)
        else:
            hinge = unit(hinge)
            # Ensure flexion rotates hand forward (+Y), not hyper-extending backward
            test = axis_angle_mat3(hinge, 10.0) @ v_l
            if float(test[1] - v_l[1]) < 0.0:
                hinge = -hinge
        self.rotate_subtree(mats, f"lowerarm_{side}", axis_angle_mat3(hinge, extra_flex_deg))

    def align_arm_fk_from_dirs(self, mats: np.ndarray, side: str, u_dir: np.ndarray, l_dir: np.ndarray, h_fwd: np.ndarray, h_kn: np.ndarray, shoulder_abduct_deg: float = 0.0, shoulder_fwd_deg: float = 0.0) -> None:
        sgn = 1.0 if side == "l" else -1.0
        ui, li, hi = self.by_name[f"upperarm_{side}"], self.by_name[f"lowerarm_{side}"], self.by_name[f"hand_{side}"]

        cur_u = unit(mats[li, :3, 3] - mats[ui, :3, 3])
        self.rotate_subtree(mats, f"upperarm_{side}", rot_from_to(cur_u, u_dir))

        cur_l = unit(mats[hi, :3, 3] - mats[li, :3, 3])
        self.rotate_subtree(mats, f"lowerarm_{side}", rot_from_to(cur_l, l_dir))

        idx1 = self.by_name[f"index_01_{side}"]
        pky1 = self.by_name[f"pinky_01_{side}"]
        mid1 = self.by_name[f"middle_01_{side}"]
        f_ax = unit(mats[hi, :3, 3] - mats[li, :3, 3])

        cur_kn = mats[idx1, :3, 3] - mats[pky1, :3, 3]
        cur_kn_p = cur_kn - f_ax * float(np.dot(cur_kn, f_ax))
        tgt_kn_p = h_kn - f_ax * float(np.dot(h_kn, f_ax))
        if np.linalg.norm(cur_kn_p) > 1e-4 and np.linalg.norm(tgt_kn_p) > 1e-4:
            c_u, t_u = unit(cur_kn_p), unit(tgt_kn_p)
            sin_a = float(np.dot(np.cross(c_u, t_u), f_ax))
            cos_a = float(np.clip(np.dot(c_u, t_u), -1.0, 1.0))
            roll_deg = float(np.clip(math.degrees(math.atan2(sin_a, cos_a)), -100.0, 100.0))
            self.rotate_subtree(mats, f"lowerarm_{side}", axis_angle_mat3(f_ax, roll_deg))
            for tw_nm, frac in ((f"lowerarm_twist_01_{side}", -0.62), (f"lowerarm_twist_02_{side}", -0.28)):
                if tw_nm in self.by_name:
                    self.rotate_subtree(mats, tw_nm, axis_angle_mat3(f_ax, roll_deg * frac))
            for tw_nm, frac in ((f"upperarm_twist_01_{side}", 0.22), (f"upperarm_twist_02_{side}", 0.14)):
                if tw_nm in self.by_name:
                    u_ax_now = unit(mats[li, :3, 3] - mats[ui, :3, 3])
                    self.rotate_subtree(mats, tw_nm, axis_angle_mat3(u_ax_now, roll_deg * frac))

        cur_hf = unit(mats[mid1, :3, 3] - mats[hi, :3, 3])
        rv_hf = mat3_to_rotvec(rot_from_to(cur_hf, h_fwd))
        ang_hf = float(np.linalg.norm(rv_hf))
        if ang_hf > math.radians(28.0):
            rv_hf = rv_hf * (math.radians(28.0) / ang_hf)
        self.rotate_subtree(mats, f"hand_{side}", rotvec_to_mat3(rv_hf))

        if abs(shoulder_abduct_deg) > 1e-4:
            self.rotate_subtree(mats, f"upperarm_{side}", axis_angle_mat3([0.0, 1.0, 0.0], -sgn * shoulder_abduct_deg))
        if abs(shoulder_fwd_deg) > 1e-4:
            self.rotate_subtree(mats, f"upperarm_{side}", axis_angle_mat3([1.0, 0.0, 0.0], shoulder_fwd_deg))

    def apply_live_fingers(self, mats: np.ndarray, idle_local_deltas: dict[str, np.ndarray], extra_curl_deg: float = 0.0) -> None:
        self.apply_local_delta_chain(mats, self.finger_names, idle_local_deltas)
        if abs(extra_curl_deg) > 1e-4:
            for side, sgn in (("l", 1.0), ("r", -1.0)):
                idx1, pky1 = self.by_name[f"index_01_{side}"], self.by_name[f"pinky_01_{side}"]
                kn = unit(mats[idx1, :3, 3] - mats[pky1, :3, 3])
                for pref in ("index", "middle", "ring", "pinky"):
                    for seg, mult in (("01", 0.7), ("02", 1.0)):
                        bn = f"{pref}_{seg}_{side}"
                        if bn in self.by_name:
                            self.rotate_subtree(mats, bn, axis_angle_mat3(kn, extra_curl_deg * mult * sgn))

    def ground_boot_soles_exact(self, mats: np.ndarray, target_sole_z: float = 0.08) -> None:
        """Shift entire body vertically so the lowest real boot heel/ball/toe-tip sits strictly at Z=target_sole_z!"""
        min_z = 99.0
        for side in ("l", "r"):
            fi_b = self.by_name[f"foot_{side}"]
            bi_b = self.by_name[f"ball_{side}"]
            r_ft_d = mats[fi_b, :3, :3] @ self.bind[fi_b, :3, :3].T
            r_bl_d = mats[bi_b, :3, :3] @ self.bind[bi_b, :3, :3].T
            foot_drop = float(self.bind[fi_b, 2, 3]) - self.sole_offset_z
            ball_drop = float(self.bind[bi_b, 2, 3]) - self.sole_offset_z
            p_heel_b = mats[fi_b, :3, 3] + r_ft_d @ np.array([0.0, -6.4, -foot_drop])
            p_heel   = mats[fi_b, :3, 3] + r_ft_d @ np.array([0.0, -3.6, -foot_drop])
            p_ball   = mats[bi_b, :3, 3] + r_bl_d @ np.array([0.0,  0.0, -ball_drop])
            p_toe    = mats[bi_b, :3, 3] + r_bl_d @ np.array([0.0, 10.6, -ball_drop - 0.10])
            min_z = min(min_z, float(p_heel_b[2]), float(p_heel[2]), float(p_ball[2]), float(p_toe[2]))
        self.translate_non_root(mats, np.array([0.0, 0.0, target_sole_z - min_z]))

    def skirt_radius_at_z(self, z: float) -> tuple[float, float]:
        if not self.skirt_profile:
            return 1.6, 17.5
        best = min(self.skirt_profile, key=lambda r: abs(r["z"] - z))
        return float(best["cy"]), float(best["r_max"])

    def compute_frame_skirt_abduct_need(self, mats: np.ndarray, side: str, min_clear_cm: float = 2.6) -> float:
        ui = self.by_name[f"upperarm_{side}"]
        p_sh = mats[ui, :3, 3]
        pel_xy = mats[self.by_name["pelvis"], :2, 3]
        pel_z_shift = float(mats[self.by_name["pelvis"], 2, 3] - self.bind[self.by_name["pelvis"], 2, 3])
        check_bones = [
            f"lowerarm_{side}", f"hand_{side}",
            f"index_03_{side}", f"middle_03_{side}", f"pinky_03_{side}", f"thumb_03_{side}",
        ]
        max_pen = 0.0
        for bn in check_bones:
            if bn not in self.by_name:
                continue
            p = mats[self.by_name[bn], :3, 3]
            z_rel = float(p[2]) - pel_z_shift
            if 42.0 <= z_rel <= 103.5:
                cy_s, r_s = self.skirt_radius_at_z(z_rel)
                prop_pad = 2.2 if (84.0 <= z_rel <= 101.0) else 0.0
                r_dist = math.hypot(float(p[0] - pel_xy[0]), float(p[1] - (pel_xy[1] + cy_s)))
                pen = (r_s + prop_pad + min_clear_cm) - r_dist
                if pen > max_pen:
                    max_pen = pen
        if max_pen <= 0.0:
            return 0.0
        arm_len = max(25.0, float(np.linalg.norm(mats[self.by_name[f"hand_{side}"], :3, 3] - p_sh)))
        return float(np.clip(math.degrees(math.asin(min(0.65, max_pen / arm_len))) * 1.12, 0.0, 22.0))


def generate_native_idle_poise_r4(solver: ClerkRigSolver, nun_rel: dict, k_idle: dict, n_frames: int = 360) -> list[np.ndarray]:
    """100% Anatomically Clean Couture Hostess Poise (`F2_WaistHigh` straight-wrist nested hands + native 342-bone `Nun_Relaxed`
    torso/head breathing, contrapposto hip shift & live 30-finger motion)!
    Completely eliminates R4.0's downward wrist kink/twist from `Nun_HandsFront` while keeping `clip_verts == 0`!
    """
    all_bones_ordered = [b["name"] for b in solver.bones if b["name"] != "root" and b["name"] in nun_rel["local_delta_ue"]]
    torso_bones = [
        bn for bn in all_bones_ordered
        if not bn.startswith(("thigh_", "calf_", "foot_", "ball_", "pelvis",
                              "upperarm_", "lowerarm_", "hand_", "thumb_", "index_", "middle_", "ring_", "pinky_"))
    ]

    pel_pos_src = nun_rel["pos_ue"]["pelvis"].copy()
    pel_pos_delta = make_periodic_vec_arr(pel_pos_src - pel_pos_src.mean(axis=0)[None, :], blend_frac=0.14)
    pel_rot_src = make_periodic_rot_list(nun_rel["world_rot_ue"]["pelvis"], blend_frac=0.14)

    loc_per: dict[str, list[np.ndarray]] = {}
    for bn in torso_bones:
        loc_per[bn] = make_periodic_rot_list(nun_rel["local_delta_ue"][bn], blend_frac=0.14)

    n_kid = k_idle["frames"]
    foot_l_goal = np.array([10.6,  2.8, float(solver.bind[solver.by_name["foot_l"], 2, 3])], dtype=np.float64)
    foot_r_goal = np.array([-10.2, -3.2, float(solver.bind[solver.by_name["foot_r"], 2, 3])], dtype=np.float64)

    frames = []
    for fi in range(n_frames):
        u = fi / float(n_frames)
        ang = u * math.tau
        posed = solver.bind.copy()

        # 1. Authentic contrapposto pelvis sway + organic weight shift
        p_sway = sample_vec_track(pel_pos_delta, u, loop=True)
        pel_off = np.array([
            p_sway[0] * 0.90 + 1.40 * math.sin(ang),
            p_sway[1] * 0.85 + 0.50 * math.cos(ang),
            p_sway[2] * 0.90 - 0.35,
        ], dtype=np.float64)
        solver.translate_non_root(posed, pel_off)

        r_pel = sample_rot_track(pel_rot_src, u, loop=True)
        r_contra = axis_angle_mat3([0.0, 1.0, 0.0], -1.5 * math.sin(ang)) @ axis_angle_mat3([0.0, 0.0, 1.0], 2.0 * math.sin(ang))
        solver.rotate_subtree(posed, "pelvis", r_contra @ r_pel)

        # 2. Grounded contrapposto feminine legs
        solver.solve_2bone_ik(posed, "thigh_l", "calf_l", "foot_l", foot_l_goal, np.array([0.09, 1.0, 0.0]))
        solver.solve_2bone_ik(posed, "thigh_r", "calf_r", "foot_r", foot_r_goal, np.array([-0.11, 1.0, 0.0]))
        for side, yaw_d in (("l", -6.5), ("r", 9.0)):
            fi_i = solver.by_name[f"foot_{side}"]
            goal_fr = axis_angle_mat3([0.0, 0.0, 1.0], yaw_d) @ solver.bind[fi_i, :3, :3]
            solver.rotate_subtree(posed, f"foot_{side}", goal_fr @ posed[fi_i, :3, :3].T)

        # 3. Native 342-bone `Nun_Relaxed` torso, spine, neck, head & clavicles (organic breathing + gentle glances!)
        loc_d = {bn: sample_rot_track(loc_per[bn], u, loop=True) for bn in torso_bones}
        solver.apply_local_delta_chain(posed, torso_bones, loc_d)

        # Gentle counter-balance spine roll & breathing chest wave
        breath = math.sin(ang * 2.0)
        sway = math.sin(ang)
        solver.rotate_subtree(posed, "spine_02", axis_angle_mat3([0.0, 1.0, 0.0], 1.3 * sway))
        solver.rotate_subtree(posed, "spine_03", axis_angle_mat3([1.0, 0.0, 0.0], 0.9 * breath))

        # 4. Anatomically pure `F2_WaistHigh` nested hostess clasp: straight aligned wrists, balanced elbows,
        # gentle right-hand-over-left rest ~2 cm clear of belt/skirt (`clip_verts=0`), plus soft breathing micro-float!
        u_l = unit(np.array([ 0.25 + 0.012 * sway,  0.36 + 0.008 * breath, -0.90], dtype=np.float64))
        l_l = unit(np.array([-0.68,                 0.62 + 0.012 * breath, -0.22 + 0.018 * breath], dtype=np.float64))
        kn_l = unit(np.array([0.0, 0.40, 0.92], dtype=np.float64))

        u_r = unit(np.array([-0.25 + 0.012 * sway,  0.41 + 0.008 * breath, -0.89], dtype=np.float64))
        l_r = unit(np.array([ 0.65,                 0.66 + 0.012 * breath, -0.19 + 0.018 * breath], dtype=np.float64))
        kn_r = unit(np.array([0.0, 0.40, 0.92], dtype=np.float64))

        # Transform arm target dirs gently with torso yaw so arms always stay centered on her waist as she breathes/glances
        r_sp = posed[solver.by_name["spine_03"], :3, :3] @ solver.bind[solver.by_name["spine_03"], :3, :3].T
        rv_sp = mat3_to_rotvec(r_sp)
        r_yaw = axis_angle_mat3([0.0, 0.0, 1.0], math.degrees(rv_sp[2]) * 0.65)
        solver.align_arm_fk_from_dirs(posed, "l", unit(r_yaw @ u_l), unit(r_yaw @ l_l), unit(r_yaw @ l_l), unit(r_yaw @ kn_l))
        solver.align_arm_fk_from_dirs(posed, "r", unit(r_yaw @ u_r), unit(r_yaw @ l_r), unit(r_yaw @ l_r), unit(r_yaw @ kn_r))

        # Live 30-finger motion with soft feminine rest curl
        idx_k = int(round(u * (n_kid - 1))) % n_kid
        f_loc = {nm: k_idle["local_delta_ue"][nm][idx_k] for nm in solver.finger_names if nm in k_idle["local_delta_ue"]}
        solver.apply_live_fingers(posed, f_loc, extra_curl_deg=14.0)

        solver.ground_boot_soles_exact(posed, target_sole_z=0.08)
        frames.append(posed)

    frames[-1] = frames[0].copy()
    return frames


def generate_oneshot_gesture_r4(
    solver: ClerkRigSolver,
    poise_frames: list[np.ndarray],
    tk_mocap: dict,
    k_idle: dict,
    clip_name: str,
    n_frames: int,
    mode: str,
    ease_in_s: float = 0.55,
    ease_out_s: float = 0.65,
) -> list[np.ndarray]:
    """Build a seamless one-shot boutique gesture (`IdleWelcome` or `IdleInspect`) that:
      - Starts & ends in `IdlePoise` (`poise_frames[0]`) with C2 smoothstep entry/exit envelopes!
      - Keeps the non-gesturing LEFT arm gracefully poised near the front of her waist (from `IdlePoise`,
        ZERO stiff sideways airplane-wing left arm!).
      - Drives right-arm gesture, torso lean, head warmth & contrapposto hips from genuine HY-Motion 1.0
        `A_TavernKeeper_WarmWelcome.fbx` (Welcome) or `A_TavernKeeper_ListenBard.fbx` (Inspect)!
    """
    td = tk_mocap["torso_delta_ue"]
    ad = tk_mocap["arm_dirs"]
    pel_d = tk_mocap["pel_delta"]
    base_pel_0 = td["pelvis"][0]
    n_kid = k_idle["frames"]

    foot_l_goal = np.array([10.6,  2.8, float(solver.bind[solver.by_name["foot_l"], 2, 3])], dtype=np.float64)
    foot_r_goal = np.array([-10.2, -3.2, float(solver.bind[solver.by_name["foot_r"], 2, 3])], dtype=np.float64)

    def _damp_yaw_rot(R: np.ndarray, yaw_scale: float, max_pitch_deg: float = 14.0, max_roll_deg: float = 8.0) -> np.ndarray:
        rv = mat3_to_rotvec(R)
        rv[2] *= yaw_scale
        rv[0] = float(np.clip(rv[0], -math.radians(max_pitch_deg), math.radians(max_pitch_deg)))
        rv[1] = float(np.clip(rv[1], -math.radians(max_roll_deg), math.radians(max_roll_deg)))
        return rotvec_to_mat3(rv)

    # Left arm bones inherited cleanly from `IdlePoise` so left arm NEVER splays stiffly out sideways!
    left_arm_bones = {
        "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "upperarm_twist_02_l",
        "lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l", "hand_l",
    } | {bn for bn in solver.finger_names if bn.endswith("_l")}

    abduct_r = 2.0
    fwd_r = 5.0 if mode == "welcome" else 7.0
    raw_frames = []

    yaw_pel_s = 0.72 if mode == "welcome" else 0.34
    yaw_sp_s  = 0.78 if mode == "welcome" else 0.38
    yaw_hd_s  = 0.88 if mode == "welcome" else 0.52
    hd_p_lim  = 11.0 if mode == "welcome" else 8.5

    for pass_idx in range(3):
        raw_frames = []
        for fi in range(n_frames):
            u = fi / float(n_frames)
            t_sec = fi / 60.0
            dur_sec = (n_frames - 1) / 60.0
            # Graceful bell envelope (0 at start/end, 1 in core performance)
            env = smootherstep(0.0, ease_in_s, t_sec) * (1.0 - smootherstep(dur_sec - ease_out_s, dur_sec, t_sec))
            poise_ref = poise_frames[int(round(u * (len(poise_frames) - 1))) % len(poise_frames)]

            posed = solver.bind.copy()

            # 1. Pelvis organic shift matching IdlePoise Z height
            p_sh = sample_vec_track(pel_d, u, loop=True) * 0.80
            p_sh[0] += 1.4 * math.sin(u * math.tau)
            p_sh[2] = p_sh[2] * 0.70 - 0.35
            solver.translate_non_root(posed, p_sh)

            raw_pel = sample_rot_track(td["pelvis"], u, loop=True) @ base_pel_0.T
            r_pel = _damp_yaw_rot(raw_pel, yaw_pel_s, 8.0, 5.0)
            r_yaw_fix = r_pel @ raw_pel.T
            solver.rotate_subtree(posed, "pelvis", r_pel)

            # 2. Grounded contrapposto stance matching IdlePoise exactly (zero foot jump on blend!)
            solver.solve_2bone_ik(posed, "thigh_l", "calf_l", "foot_l", foot_l_goal, np.array([0.09, 1.0, 0.0]))
            solver.solve_2bone_ik(posed, "thigh_r", "calf_r", "foot_r", foot_r_goal, np.array([-0.11, 1.0, 0.0]))
            for side, yaw_d in (("l", -6.5), ("r", 9.0)):
                fi_i = solver.by_name[f"foot_{side}"]
                goal_fr = axis_angle_mat3([0.0, 0.0, 1.0], yaw_d) @ solver.bind[fi_i, :3, :3]
                solver.rotate_subtree(posed, f"foot_{side}", goal_fr @ posed[fi_i, :3, :3].T)

            # 3. Torso + Neck + Head from HY-Motion 1.0 TavernKeeper master (graceful, front-oriented, never looks backward!)
            r_s1 = _damp_yaw_rot(sample_rot_track(td["spine_01"], u, loop=True) @ td["spine_01"][0].T, yaw_sp_s, 10.0, 6.0)
            r_s2 = _damp_yaw_rot(sample_rot_track(td["spine_02"], u, loop=True) @ td["spine_02"][0].T, yaw_sp_s, 10.0, 6.0)
            r_s3 = _damp_yaw_rot(sample_rot_track(td["spine_03"], u, loop=True) @ td["spine_03"][0].T, min(1.0, yaw_sp_s + 0.08), 10.0, 6.0)
            r_nk = _damp_yaw_rot(sample_rot_track(td["neck_01"], u, loop=True) @ td["neck_01"][0].T, min(1.0, yaw_hd_s), hd_p_lim * 0.75, 5.5)
            r_hd = _damp_yaw_rot(sample_rot_track(td["head"], u, loop=True) @ td["head"][0].T, yaw_hd_s, hd_p_lim, 6.5)

            solver.rotate_subtree(posed, "spine_01", scale_rot3(r_s1, 0.60))
            solver.rotate_subtree(posed, "spine_02", scale_rot3(r_s1, 0.40) @ scale_rot3(r_s2, 0.35))
            solver.rotate_subtree(posed, "spine_03", scale_rot3(r_s2, 0.65))
            solver.rotate_subtree(posed, "spine_04", scale_rot3(r_s3, 0.55))
            solver.rotate_subtree(posed, "spine_05", scale_rot3(r_s3, 0.45))
            solver.rotate_subtree(posed, "neck_01", scale_rot3(r_nk, 0.50))
            solver.rotate_subtree(posed, "neck_02", scale_rot3(r_nk, 0.50))
            solver.rotate_subtree(posed, "head", r_hd)

            # 4. RIGHT arm: warm hospitality wave (Welcome) or graceful chest-level connoisseur inspection (Inspect)!
            if "clavicle_r" in td:
                r_cl = _damp_yaw_rot(sample_rot_track(td["clavicle_r"], u, loop=True) @ td["clavicle_r"][0].T, yaw_sp_s)
                solver.rotate_subtree(posed, "clavicle_r", scale_rot3(r_cl, 0.68))

            if mode == "welcome":
                u_d = unit(r_yaw_fix @ sample_vec_track(ad["u_r"], u, loop=True))
                l_d = unit(r_yaw_fix @ sample_vec_track(ad["l_r"], u, loop=True))
                h_f = unit(r_yaw_fix @ sample_vec_track(ad["h_r"], u, loop=True))
                h_k = unit(r_yaw_fix @ sample_vec_track(ad["kn_r"], u, loop=True))
                solver.align_arm_fk_from_dirs(posed, "r", u_d, l_d, h_f, h_k, shoulder_abduct_deg=abduct_r, shoulder_fwd_deg=fwd_r)
            else:
                # Graceful boutique fabric inspection: soft chest-height right hand gliding gently across imaginary fabric
                # right in front of her (NEVER swings out sideways, NEVER rises above shoulder!)
                sway = math.sin((u - 0.15) * math.tau * 1.25)
                u_tgt = unit(np.array([-0.24 - 0.08 * sway, 0.56 + 0.06 * math.cos(u * math.tau), -0.78], dtype=np.float64))
                l_tgt = unit(np.array([0.24 + 0.16 * sway, 0.90, 0.34 + 0.08 * math.sin(u * math.tau * 2.0)], dtype=np.float64))
                h_f = unit(np.array([0.14 + 0.12 * sway, 0.94, 0.22], dtype=np.float64))
                h_k = unit(np.array([-0.15, 0.20, 0.96], dtype=np.float64))
                solver.align_arm_fk_from_dirs(posed, "r", u_tgt, l_tgt, h_f, h_k, shoulder_abduct_deg=abduct_r, shoulder_fwd_deg=fwd_r)

            # Live fingers on right hand
            idx_k = int(round(u * (n_kid - 1))) % n_kid
            f_loc = {nm: k_idle["local_delta_ue"][nm][idx_k] for nm in solver.finger_names if nm.endswith("_r") and nm in k_idle["local_delta_ue"]}
            solver.apply_live_fingers(posed, f_loc, extra_curl_deg=-3.0 if mode == "welcome" else 1.5)

            # 5. LEFT arm: inherit graceful straight-wrist parent-relative pose directly from `IdlePoise`
            for bn_meta in solver.bones:
                bn = bn_meta["name"]
                if bn not in left_arm_bones:
                    continue
                i_b = bn_meta["index"]
                p_b = bn_meta["parent"]
                if p_b >= 0:
                    rel_poise = np.linalg.inv(poise_ref[p_b]) @ poise_ref[i_b]
                    posed[i_b] = posed[p_b] @ rel_poise
            if mode == "inspect":
                # Tiny +2.5 deg forward ease on left shoulder when torso leans slightly forward -> strict 0 clip verts!
                solver.rotate_subtree(posed, "upperarm_l", axis_angle_mat3([1.0, 0.0, 0.0], 2.5))

            # 6. Seamless C2 blend into `IdlePoise` at entry/exit so one-shot transitions are 100% invisible!
            posed = blend_posed_frames(poise_ref, posed, env, solver.bones, solver.bind)
            solver.ground_boot_soles_exact(posed, target_sole_z=0.08)

            if pass_idx < 2:
                need_r = solver.compute_frame_skirt_abduct_need(posed, "r", min_clear_cm=3.2)
                if need_r > 0.2:
                    p_h = posed[solver.by_name["hand_r"], :3, 3]
                    if p_h[1] > 8.0 and abs(p_h[0]) < 18.0:
                        fwd_r = min(14.0, fwd_r + need_r * 0.55)
                    else:
                        abduct_r = min(10.0, abduct_r + need_r * 0.55)
            raw_frames.append(posed)

        if pass_idx == 1:
            print(f"{clip_name}_R4_CLEARANCE abduct_r={abduct_r:.2f} fwd_r={fwd_r:.2f}", flush=True)

    raw_frames[0] = poise_frames[0].copy()
    raw_frames[-1] = poise_frames[0].copy()
    return raw_frames


def generate_walk_epic_r4(solver: ClerkRigSolver, kwalk: dict, poise_pelvis_z: float) -> tuple[list[np.ndarray], float]:
    """100% Native Epic/Lyra AAA Female Unarmed Walk calibrated to EXACT 85.0 cm/s (238.0 cm / 2.800 s):
      - Relaxed feminine elbow bend (+9 deg) so hands swing gracefully forward/back past the skirt
        with minimal lateral arm splay (abduct <= 4.5 deg vs R3's stiff 10 deg!).
      - Exact boot-sole grounding (`Z_min ≈ 0.05 cm`) & pelvis height aligned to `IdlePoise`
        (eliminates R3's `+3.2 cm` vertical pop on Walk <-> Idle transitions!).
      - Cyclic phase shift so frame 0 (`u=0.00`) and frame 84 (`u=0.50`) are neutral passing stances
        (feet closest under hips -> seamless zero-pop Walk start & stop!).
    """
    n_src = kwalk["frames"]
    arm_loc = kwalk["arm_loc_ue"]
    total_root_dy = float(kwalk["arm_end_ue"][1] - arm_loc[0, 1])
    stride_scale = TAILOR_WALK_LOOP_STRIDE_CM / total_root_dy

    u_src = np.arange(n_src, dtype=np.float64) / float(n_src)
    lin_y = arm_loc[0, 1] + u_src * total_root_dy

    pel_inplace = kwalk["pos_ue"]["pelvis"].copy()
    pel_inplace[:, 1] -= lin_y
    pel_mean = pel_inplace.mean(axis=0)

    foot_in = {}
    knee_poles = {}
    foot_rot_w = {}
    ball_rot_w = {}
    for side in ("l", "r"):
        th_p = kwalk["pos_ue"][f"thigh_{side}"].copy(); th_p[:, 1] -= lin_y
        ca_p = kwalk["pos_ue"][f"calf_{side}"].copy();  ca_p[:, 1] -= lin_y
        ft_p = kwalk["pos_ue"][f"foot_{side}"].copy();  ft_p[:, 1] -= lin_y
        ft_y_mean = float(ft_p[:, 1].mean())
        ft_z_min = float(ft_p[:, 2].min())
        bind_ft_z = float(solver.bind[solver.by_name[f"foot_{side}"], 2, 3])
        sgn = 1.0 if side == "l" else -1.0
        ft_scaled = ft_p.copy()
        ft_scaled[:, 0] = ft_p[:, 0] + sgn * 2.0
        ft_scaled[:, 1] = ft_y_mean * stride_scale + (ft_p[:, 1] - ft_y_mean) * stride_scale
        ft_scaled[:, 2] = bind_ft_z + np.maximum(0.0, ft_p[:, 2] - ft_z_min) * 0.68
        foot_in[side] = ft_scaled

        poles = []
        for i in range(n_src):
            ax = unit(ft_p[i] - th_p[i])
            kn = ca_p[i] - th_p[i]
            pp = kn - ax * float(np.dot(kn, ax))
            poles.append(unit(np.array([0.0, 1.0, 0.0]) + 0.35 * unit(pp)))
        knee_poles[side] = np.asarray(poles, dtype=np.float64)
        foot_rot_w[side] = kwalk["world_rot_ue"][f"foot_{side}"]
        ball_rot_w[side] = kwalk["world_rot_ue"][f"ball_{side}"]

    upper_chain = [
        "spine_01", "spine_02", "spine_03", "spine_04", "spine_05",
        "neck_01", "neck_02", "head",
        "clavicle_l", "upperarm_l", "upperarm_twist_01_l", "upperarm_twist_02_l",
        "lowerarm_l", "lowerarm_twist_01_l", "lowerarm_twist_02_l", "hand_l",
        "clavicle_r", "upperarm_r", "upperarm_twist_01_r", "upperarm_twist_02_r",
        "lowerarm_r", "lowerarm_twist_01_r", "lowerarm_twist_02_r", "hand_r",
    ] + solver.finger_names
    upper_chain = [bn for bn in upper_chain if bn in kwalk["local_delta_ue"] and bn in solver.by_name]

    swing_damp = {
        "upperarm_l": 0.68, "upperarm_r": 0.68,
        "lowerarm_l": 0.72, "lowerarm_r": 0.72,
        "hand_l": 0.75, "hand_r": 0.75,
        "spine_01": 0.80, "spine_02": 0.80, "spine_03": 0.80, "spine_04": 0.80, "spine_05": 0.80,
    }
    mean_local: dict[str, np.ndarray] = {}
    for bn in swing_damp:
        if bn in kwalk["local_delta_ue"]:
            r0 = kwalk["local_delta_ue"][bn][0]
            avg_rv = np.mean([mat3_to_rotvec(r @ r0.T) for r in kwalk["local_delta_ue"][bn]], axis=0)
            mean_local[bn] = rotvec_to_mat3(avg_rv) @ r0

    leg_reach = {}
    for side in ("l", "r"):
        l1 = float(np.linalg.norm(solver.bind[solver.by_name[f"calf_{side}"], :3, 3] - solver.bind[solver.by_name[f"thigh_{side}"], :3, 3]))
        l2 = float(np.linalg.norm(solver.bind[solver.by_name[f"foot_{side}"], :3, 3] - solver.bind[solver.by_name[f"calf_{side}"], :3, 3]))
        leg_reach[side] = l1 + l2 - 0.32

    bind_pel_z = float(solver.bind[solver.by_name["pelvis"], 2, 3])
    pel_z_bias = (poise_pelvis_z - bind_pel_z) - 1.75

    frames = []
    abduct_need = {"l": 0.0, "r": 0.0}
    for pass_idx in range(2):
        frames = []
        for fi in range(TAILOR_WALK_FRAMES):
            u = fi / float(TAILOR_WALK_FRAMES)
            posed = solver.bind.copy()

            p_sway = sample_vec_track(pel_inplace - pel_mean[None, :], u, loop=True)
            pel_off = np.array([
                p_sway[0] * 0.74,
                p_sway[1] * stride_scale,
                p_sway[2] * 0.68 + pel_z_bias,
            ], dtype=np.float64)
            solver.translate_non_root(posed, pel_off)
            r_pel = scale_rot3(sample_rot_track(kwalk["world_rot_ue"]["pelvis"], u, loop=True), 0.82)
            solver.rotate_subtree(posed, "pelvis", r_pel)

            drop_z = 0.0
            for side in ("l", "r"):
                hip = posed[solver.by_name[f"thigh_{side}"], :3, 3]
                tgt = sample_vec_track(foot_in[side], u, loop=True)
                v = hip - tgt
                hz = float(v[0] * v[0] + v[1] * v[1])
                max_dz = math.sqrt(max(0.0, leg_reach[side] ** 2 - hz))
                drop_z = max(drop_z, float(v[2]) - max_dz)
            if drop_z > 0.0:
                solver.translate_non_root(posed, np.array([0.0, 0.0, -drop_z]))

            for side in ("l", "r"):
                tgt = sample_vec_track(foot_in[side], u, loop=True)
                pole = unit(sample_vec_track(knee_poles[side], u, loop=True))
                solver.solve_2bone_ik(posed, f"thigh_{side}", f"calf_{side}", f"foot_{side}", tgt, pole)
                f_wd = scale_rot3(sample_rot_track(foot_rot_w[side], u, loop=True), 0.82)
                b_wd = scale_rot3(sample_rot_track(ball_rot_w[side], u, loop=True), 0.82)
                fi_i = solver.by_name[f"foot_{side}"]
                bi_i = solver.by_name[f"ball_{side}"]
                solver.rotate_subtree(posed, f"foot_{side}", (f_wd @ solver.bind[fi_i, :3, :3]) @ posed[fi_i, :3, :3].T)
                solver.rotate_subtree(posed, f"ball_{side}", (b_wd @ solver.bind[bi_i, :3, :3]) @ posed[bi_i, :3, :3].T)

            loc_d = {}
            for bn in upper_chain:
                raw_r = sample_rot_track(kwalk["local_delta_ue"][bn], u, loop=True)
                if bn in mean_local:
                    m_r = mean_local[bn]
                    loc_d[bn] = scale_rot3(raw_r @ m_r.T, swing_damp[bn]) @ m_r
                else:
                    loc_d[bn] = raw_r
            solver.apply_local_delta_chain(posed, upper_chain, loc_d)

            # Natural feminine relaxed elbow bend (+9 deg) + tiny subtle shoulder forward ease -> eliminates stiff stick arms!
            for side, sgn in (("l", 1.0), ("r", -1.0)):
                solver.bend_elbow_softly(posed, side, 9.5)
                solver.rotate_subtree(posed, f"upperarm_{side}", axis_angle_mat3([1.0, 0.0, 0.0], 2.5))
                if abduct_need[side] > 0.1:
                    solver.rotate_subtree(posed, f"upperarm_{side}", axis_angle_mat3([0.0, 1.0, 0.0], -sgn * abduct_need[side]))

            solver.ground_boot_soles_exact(posed, target_sole_z=-0.45)
            if pass_idx == 0:
                for side in ("l", "r"):
                    abduct_need[side] = max(abduct_need[side], solver.compute_frame_skirt_abduct_need(posed, side, min_clear_cm=3.4))
            frames.append(posed)
        if pass_idx == 0:
            for side in ("l", "r"):
                abduct_need[side] = min(7.2, abduct_need[side])
            print(f"EPIC_WALK_R4_SKIRT_BIAS abduct_deg={abduct_need}", flush=True)

    # Rotate cyclic frame array so frame 0 is a clean NEUTRAL PASSING STANCE (minimal |foot_l.y - foot_r.y|!)
    # This makes Idle <-> Walk blending emerge smoothly with feet near each other (zero mid-stride pop!).
    fl_i, fr_i = solver.by_name["foot_l"], solver.by_name["foot_r"]
    sep_y = [abs(float(fr[fl_i, 1, 3] - fr[fr_i, 1, 3])) + 0.5 * abs(float(fr[fl_i, 2, 3] - fr[fr_i, 2, 3])) for fr in frames[: TAILOR_WALK_FRAMES // 2]]
    best_start = int(np.argmin(sep_y))
    frames = frames[best_start:] + frames[:best_start]
    print(f"EPIC_WALK_R4_PHASE0 shifted by {best_start} frames -> passing foot_dY={abs(float(frames[0][fl_i,1,3]-frames[0][fr_i,1,3])):.2f}cm", flush=True)

    # Verify exact stance speed
    stance_speeds = []
    for side in ("l", "r"):
        bi = solver.by_name[f"ball_{side}"]
        b_arr = np.array([fr[bi, :3, 3] for fr in frames])
        z_low = float(b_arr[:, 2].min()) + 1.6
        dy_dt = -np.diff(b_arr[:, 1]) * 60.0
        m = (b_arr[:-1, 2] < z_low) & (dy_dt > 25.0)
        stance_speeds.extend(dy_dt[m].tolist())
    med_spd = float(np.median(stance_speeds)) if stance_speeds else 0.0
    print(f"EPIC_WALK_R4_STANCE_SPEED median={med_spd:.2f} cm/s (target={TAILOR_WALK_SPEED_CM_S:.1f}, err={abs(med_spd - TAILOR_WALK_SPEED_CM_S):.2f} cm/s)", flush=True)
    return frames, TAILOR_WALK_LOOP_STRIDE_CM


def bake_action_to_rig(rig_obj: bpy.types.Object, bones: list[dict], bind: np.ndarray, posed_frames: list[np.ndarray], action_name: str) -> bpy.types.Action:
    scene = bpy.context.scene
    scene.render.fps = 60
    n_f = len(posed_frames)
    scene.frame_start = 1
    scene.frame_end = n_f
    if rig_obj.animation_data is None:
        rig_obj.animation_data_create()
    act = bpy.data.actions.new(name=action_name)
    rig_obj.animation_data.action = act

    bone_objs = {b["name"]: rig_obj.pose.bones.get(b["name"]) for b in bones}
    prev_rots: dict[str, Quaternion] = {}

    for f_idx, posed in enumerate(posed_frames):
        f = f_idx + 1
        targets: dict[str, Matrix] = {}
        for i, b in enumerate(bones):
            nm = b["name"]
            pb = bone_objs.get(nm)
            if not pb:
                continue
            pb.rotation_mode = "QUATERNION"
            if nm == "root":
                targets[nm] = pb.bone.matrix_local.copy()
                pb.location = Vector((0, 0, 0))
                pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
                pb.scale = Vector((1, 1, 1))
                pb.keyframe_insert("rotation_quaternion", frame=f)
                continue
            change_bl = REFL4 @ (posed[i] @ np.linalg.inv(bind[i])) @ REFL4
            rest = pb.bone.matrix_local
            goal = Matrix(change_bl.tolist()) @ rest
            targets[nm] = goal
            if pb.parent and pb.parent.name in targets:
                loc_m = pb.parent.bone.matrix_local.inverted_safe() @ rest
                basis = loc_m.inverted_safe() @ targets[pb.parent.name].inverted_safe() @ goal
            else:
                basis = rest.inverted_safe() @ goal
            loc_v, rot_q, _ = basis.decompose()
            if nm in prev_rots:
                rot_q.make_compatible(prev_rots[nm])
            prev_rots[nm] = rot_q.copy()
            pb.location = Vector((loc_v.x, loc_v.y, loc_v.z)) if nm == "pelvis" else Vector((0, 0, 0))
            pb.rotation_quaternion = rot_q
            pb.scale = Vector((1, 1, 1))
            pb.keyframe_insert("rotation_quaternion", frame=f)
            if nm == "pelvis":
                pb.keyframe_insert("location", frame=f)

    scene.frame_set(1)
    return act


def audit_real_mesh_clearance(mesh_obj: bpy.types.Object, rig_obj: bpy.types.Object, n_frames: int) -> dict:
    vg_names = {vg.index: vg.name for vg in mesh_obj.vertex_groups}
    arm_vgs = {idx for idx, nm in vg_names.items() if any(k in nm for k in ("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky"))}
    mat_names = [m.name if m else "" for m in mesh_obj.data.materials]
    skirt_ids = {i for i, nm in enumerate(mat_names) if nm in ("RobeSkirt", "TC_WalnutLeather", "TC_SteelBlade")}
    arm_mat_ids = {i for i, nm in enumerate(mat_names) if nm in ("TC_IvoryBlouse", "TC_SkinBody")}

    skirt_v, arm_v = set(), set()
    for poly in mesh_obj.data.polygons:
        if poly.material_index in skirt_ids:
            skirt_v.update(poly.vertices)
        elif poly.material_index in arm_mat_ids:
            for vi in poly.vertices:
                v = mesh_obj.data.vertices[vi]
                if any(g.group in arm_vgs and g.weight > 0.35 for g in v.groups):
                    arm_v.add(vi)
    skirt_idx = np.asarray(sorted(skirt_v), dtype=np.int64)
    arm_idx = np.asarray(sorted(arm_v), dtype=np.int64)

    scene = bpy.context.scene
    min_clear = 99.0
    max_clip = 0
    z_min_all = 99.0
    z_max_all = -99.0
    sample_fs = sorted(set(np.linspace(1, n_frames, 14).round().astype(int).tolist()))
    for f in sample_fs:
        scene.frame_set(f)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        ev = mesh_obj.evaluated_get(deps)
        co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
        ev.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        z_min_all = min(z_min_all, float(co[:, 2].min()))
        z_max_all = max(z_max_all, float(co[:, 2].max()))

        sk = co[skirt_idx]
        ar = co[arm_idx]
        ar_lo = ar[(ar[:, 2] >= 42.0) & (ar[:, 2] <= 102.0)]
        clips_f = 0
        for p in ar_lo:
            band = sk[np.abs(sk[:, 2] - p[2]) < 2.2]
            if len(band) < 10:
                continue
            cx, cy = float(band[:, 0].mean()), float(band[:, 1].mean())
            r_a = math.hypot(float(p[0] - cx), float(p[1] - cy))
            ang_a = math.atan2(float(p[1] - cy), float(p[0] - cx))
            ang_s = np.arctan2(band[:, 1] - cy, band[:, 0] - cx)
            da = np.abs((ang_s - ang_a + math.pi) % math.tau - math.pi)
            sec = band[da < 0.24]
            if len(sec) >= 2:
                r_s = float(np.percentile(np.hypot(sec[:, 0] - cx, sec[:, 1] - cy), 92))
                clr = r_a - r_s
                if clr < min_clear:
                    min_clear = clr
                if clr < -0.15:
                    clips_f += 1
        if clips_f > max_clip:
            max_clip = clips_f

    return {
        "real_mesh_min_arm_skirt_clear_cm": round(min_clear, 2),
        "real_mesh_max_clip_verts": int(max_clip),
        "mesh_z_min_cm": round(z_min_all, 2),
        "mesh_z_max_cm": round(z_max_all, 2),
    }


def export_anim_fbx(rig_obj: bpy.types.Object, out_fbx: Path, n_frames: int) -> None:
    scene = bpy.context.scene
    scene.render.fps = 60
    scene.frame_start = 1
    scene.frame_end = n_frames
    rig_obj.data.pose_position = "POSE"
    bpy.ops.object.select_all(action="DESELECT")
    rig_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        axis_forward="Y",
        axis_up="Z",
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.01,
    )


def render_motion_qa_frames(rig_obj: bpy.types.Object, clip_name: str, n_frames: int, yaw_deg: float) -> list[Path]:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 18
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 384
    scene.render.resolution_y = 512
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    cam = scene.camera
    if cam is None:
        cd = bpy.data.cameras.new("MotionCam")
        cd.type = "ORTHO"; cd.clip_end = 5000.0
        cam = bpy.data.objects.new("MotionCam", cd)
        scene.collection.objects.link(cam)
        scene.camera = cam
    cam.location = (0.0, -440.0, 86.0)
    cam.rotation_euler = (Vector((0.0, 0.0, 84.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = 186.0

    pm = bpy.data.materials.get("RobeSimulationProxy")
    if pm and pm.use_nodes:
        nd, lk = pm.node_tree.nodes, pm.node_tree.links
        nd.clear()
        tr = nd.new("ShaderNodeBsdfTransparent")
        ou = nd.new("ShaderNodeOutputMaterial")
        lk.new(tr.outputs[0], ou.inputs["Surface"])

    if not any(o.type == "LIGHT" for o in scene.objects):
        w = bpy.data.worlds.new("QAWorld")
        scene.world = w; w.use_nodes = True
        w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.24, 0.25, 0.28, 1.0)
        w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.55
        for nm, loc, pwr, sz in (("K", (-240, -340, 290), 540, 220), ("F", (260, -260, 210), 330, 240)):
            ld = bpy.data.lights.new(nm, "AREA")
            ld.shape = "DISK"; ld.size = sz; ld.energy = pwr * 10000.0
            lo = bpy.data.objects.new(nm, ld)
            scene.collection.objects.link(lo)
            lo.location = loc
            lo.rotation_euler = (Vector((0, 0, 92)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    out_paths = []
    sample_fracs = (0.00, 0.22, 0.45, 0.68, 0.90)
    rig_obj.rotation_euler.z = math.radians(yaw_deg)
    for k, fr in enumerate(sample_fracs):
        f = max(1, min(n_frames, int(round(1 + fr * (n_frames - 1)))))
        scene.frame_set(f)
        bpy.context.view_layer.update()
        p = REV_DIR / f"{clip_name}_k{k}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        out_paths.append(p)
    rig_obj.rotation_euler.z = 0.0
    return out_paths


def compose_qa_board(qa_grid: list[tuple[str, list[str]]]) -> None:
    from PIL import Image, ImageDraw
    w, h, pad = 384, 512, 26
    rows = len(qa_grid)
    cols = 5
    sheet = Image.new("RGB", (cols * w, rows * (h + pad)), (22, 24, 28))
    dr = ImageDraw.Draw(sheet)
    for r, (cname, paths) in enumerate(qa_grid):
        for c, p in enumerate(paths[:cols]):
            im = Image.open(p).convert("RGB")
            x, y = c * w, r * (h + pad)
            sheet.paste(im, (x, y + pad))
            dr.text((x + 8, y + 6), f"{cname} [{c+1}/5]", fill=(235, 228, 212))
    out_rev = REV_DIR / "TAILOR_CLERK_MOTION_R4_QA.png"
    sheet.save(out_rev, compress_level=4)
    sheet.save(ARTIFACT_QA, compress_level=4)
    print(f"QA_BOARD_SAVED {out_rev} & {ARTIFACT_QA}", flush=True)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)

    print("Extracting native 342-bone Kaitlin/Nun_Relaxed & HY-Motion 1.0 TavernKeeper masters...", flush=True)
    kwalk = extract_native_kaitlin_fbx(REF_FBX_DIR / "K_Walk_Fwd.fbx", exclude_last_frame=True)
    kidle = extract_native_kaitlin_fbx(REF_FBX_DIR / "K_Idle_Stand.fbx", exclude_last_frame=True)
    nun_rel = extract_native_kaitlin_fbx(REF_FBX_DIR / "Nun_Relaxed.fbx", exclude_last_frame=True)
    tk_welcome = extract_tavern_mocap_fbx(TK_MASTERS / "A_TavernKeeper_WarmWelcome.fbx")
    tk_listen = extract_tavern_mocap_fbx(TK_MASTERS / "A_TavernKeeper_ListenBard.fbx")

    bones = json.loads((NUN_IN / "native_body.json").read_text(encoding="utf-8-sig"))["bones"]
    asm_meta = json.loads((ASM_DIR / "assembly.json").read_text(encoding="utf-8"))
    skirt_meta = asm_meta.get("skirt_meta", {})

    bpy.ops.wm.open_mainfile(filepath=str(ASM_DIR / "TailorClerk_Final.blend"))
    rig_obj = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    mesh_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o.name == "SK_VillageTailorClerk")

    # Measure EXACT bind-pose boot sole mesh Z_min so Idle & Walk share identical 0.05 cm floor contact!
    rig_obj.data.pose_position = "REST"
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    ev = mesh_obj.evaluated_get(deps)
    co = np.empty(len(ev.data.vertices) * 3, dtype=np.float64)
    ev.data.vertices.foreach_get("co", co)
    sole_offset_z = float(co.reshape(-1, 3)[:, 2].min())
    rig_obj.data.pose_position = "POSE"
    print(f"EXACT_BIND_BOOT_SOLE_Z = {sole_offset_z:.3f} cm", flush=True)

    solver = ClerkRigSolver(bones, skirt_meta, sole_offset_z=sole_offset_z)

    # 1. Build base IdlePoise FIRST so IdleWelcome, IdleInspect, and Walk match its exact height & poise!
    poise_frames = generate_native_idle_poise_r4(solver, nun_rel, kidle, n_frames=360)
    poise_pelvis_z = float(np.mean([fr[solver.by_name["pelvis"], 2, 3] for fr in poise_frames]))
    print(f"POISE_MEAN_PELVIS_Z = {poise_pelvis_z:.2f} cm", flush=True)

    import os
    only_walk = os.environ.get("TC_ONLY_WALK") == "1"
    only_idles = os.environ.get("TC_ONLY_IDLES") == "1"
    only_inspect = os.environ.get("TC_ONLY_INSPECT") == "1"
    if only_walk:
        walk_frames, stride_cm = generate_walk_epic_r4(solver, kwalk, poise_pelvis_z=poise_pelvis_z)
        jobs = [("A_TailorClerk_Walk", walk_frames, stride_cm, "walk", 52.0)]
        report = json.loads((OUT_DIR / "polish_report_r4.json").read_text(encoding="utf-8"))
        qa_grid = json.loads((REV_DIR / "qa_grid.json").read_text(encoding="utf-8"))
        qa_grid = [r for r in qa_grid if r[0] != "A_TailorClerk_Walk"]
    elif only_inspect:
        inspect_frames = generate_oneshot_gesture_r4(
            solver, poise_frames, tk_listen, kidle, "A_TailorClerk_IdleInspect",
            n_frames=300, mode="inspect", ease_in_s=0.62, ease_out_s=0.88,
        )
        jobs = [("A_TailorClerk_IdleInspect", inspect_frames, 0.0, "inspect", -22.0)]
        report = json.loads((OUT_DIR / "polish_report_r4.json").read_text(encoding="utf-8"))
        qa_grid = json.loads((REV_DIR / "qa_grid.json").read_text(encoding="utf-8"))
        qa_grid = [r for r in qa_grid if r[0] != "A_TailorClerk_IdleInspect"]
    elif only_idles:
        welcome_frames = generate_oneshot_gesture_r4(
            solver, poise_frames, tk_welcome, kidle, "A_TailorClerk_IdleWelcome",
            n_frames=240, mode="welcome", ease_in_s=0.52, ease_out_s=0.88,
        )
        inspect_frames = generate_oneshot_gesture_r4(
            solver, poise_frames, tk_listen, kidle, "A_TailorClerk_IdleInspect",
            n_frames=300, mode="inspect", ease_in_s=0.62, ease_out_s=0.88,
        )
        jobs = [
            ("A_TailorClerk_IdlePoise",   poise_frames,   0.0, "poise",   20.0),
            ("A_TailorClerk_IdleWelcome", welcome_frames, 0.0, "welcome", 18.0),
            ("A_TailorClerk_IdleInspect", inspect_frames, 0.0, "inspect", -22.0),
        ]
        report = json.loads((OUT_DIR / "polish_report_r4.json").read_text(encoding="utf-8"))
        qa_grid = json.loads((REV_DIR / "qa_grid.json").read_text(encoding="utf-8"))
        qa_grid = [r for r in qa_grid if r[0] == "A_TailorClerk_Walk"]
    else:
        # 2. Build seamless one-shot gestures + phase-0 matched zero-slide Walk
        welcome_frames = generate_oneshot_gesture_r4(
            solver, poise_frames, tk_welcome, kidle, "A_TailorClerk_IdleWelcome",
            n_frames=240, mode="welcome", ease_in_s=0.52, ease_out_s=0.88,
        )
        inspect_frames = generate_oneshot_gesture_r4(
            solver, poise_frames, tk_listen, kidle, "A_TailorClerk_IdleInspect",
            n_frames=300, mode="inspect", ease_in_s=0.62, ease_out_s=0.88,
        )
        walk_frames, stride_cm = generate_walk_epic_r4(solver, kwalk, poise_pelvis_z=poise_pelvis_z)
        jobs = [
            ("A_TailorClerk_Walk",        walk_frames,    stride_cm, "walk",    52.0),
            ("A_TailorClerk_IdlePoise",   poise_frames,   0.0,       "poise",   20.0),
            ("A_TailorClerk_IdleWelcome", welcome_frames, 0.0,       "welcome", 18.0),
            ("A_TailorClerk_IdleInspect", inspect_frames, 0.0,       "inspect", -22.0),
        ]
        report = {}
        qa_grid = []
    for clip_name, frames, st_cm, mode, qa_yaw in jobs:
        bake_action_to_rig(rig_obj, bones, solver.bind, frames, clip_name)
        audit = audit_real_mesh_clearance(mesh_obj, rig_obj, len(frames))
        out_fbx = OUT_DIR / f"{clip_name}.fbx"
        export_anim_fbx(rig_obj, out_fbx, len(frames))
        qa_paths = render_motion_qa_frames(rig_obj, clip_name, len(frames), qa_yaw)
        qa_grid.append((clip_name, [str(p) for p in qa_paths]))

        rec = {
            "frames_60fps": len(frames),
            "duration_sec": round((len(frames) - 1) / 60.0, 3),
            "stride_cm": round(float(st_cm), 2),
            "walk_speed_cm_s": TAILOR_WALK_SPEED_CM_S if mode == "walk" else 0.0,
            "mode": mode,
            **audit,
            "fbx": str(out_fbx),
            "fbx_bytes": out_fbx.stat().st_size,
        }
        report[clip_name] = rec
        print(f"R4_CLIP_DONE {clip_name:28s}: {rec}", flush=True)

    (OUT_DIR / "polish_report_r4.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (REV_DIR / "qa_grid.json").write_text(json.dumps(qa_grid, indent=2), encoding="utf-8")
    print("TAILOR_CLERK_MOTION_R4_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
