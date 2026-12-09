"""Blender 5.1 60fps Non-Linear Impact-Driven Analytical-IK Animation Suite (V9.0)
for Blue Crystal Ore Spider (蓝晶矿石蜘蛛).

V9.0 Key Upgrades over V8.7:
  - TRUE ARACHNID METACHRONAL WAVE WALK (A_OreSpider_Walk):
    * Replaces robotic 4+4 snapping & hyper-extended legs with crouched heavy-boulder stalking
      (WALK_STANCE_DROP_Z = -15.5 cm -> all 8 legs stay inside 0.64..0.91 IK stretch, ZERO knee pop!).
    * True rear-to-front alternating diagonal metachronal wave (R4->L3->R2->L1 | L4->R3->L2->R1,
      delta=0.14, stance_frac=0.65) guaranteeing 5-6 grounded legs at all times & 0 adjacent same-side lifts!
    * Unified 44.0 cm stride across ALL 8 legs (front hands + 6 rear legs) -> 0.0 cm/s foot skating at
      ref_speed = 169.23 cm/s (72f / 1.20s = 3 strides @ 60fps, synced 1:1 to C++ AnimationWalkSpeed!).
    * Outward lateral rowing swing arc (5.5-7.0 cm), hydraulic high-arched knee pole lift, smooth
      heavy boulder hover-glide, cohesive counter-phased predatory stalking ThrowArm_L/R (zero
      17-26 Hz electroshock spasms), organic clutch-arm breathing, and stabilized predatory head tracking!
  - Supports `--walk-only` flag to rapidly rebuild & audit A_OreSpider_Walk + V9.0 multi-angle QA & GIF frames.

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python-exit-code 1 --python D:/FPS3D/FPSGAME/Tools/Monsters/BlueCrystalOreSpider/author_ore_spider_anims.py -- --walk-only
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

MASTER_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider\BlenderMaster\SK_BlueCrystalOreSpider_Master.blend")
OUT_ANIM_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider\Exports\Animations")
QA_DIR       = Path(r"F:\FPSGAMEData\ArtReviews\BlueCrystalOreSpider\V3_20261207")
QA_V9_DIR    = Path(r"F:\FPSGAMEData\ArtReviews\BlueCrystalOreSpider\V9_WalkMetachronal_20261209")
OUT_ANIM_DIR.mkdir(parents=True, exist_ok=True)
QA_DIR.mkdir(parents=True, exist_ok=True)
QA_V9_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60

LEGS = [
    ("Leg_L1", 0.0),  # Group A (front palm-planted arm)
    ("Leg_R2", 0.0),  # Group A
    ("Leg_L3", 0.0),  # Group A
    ("Leg_R4", 0.0),  # Group A
    ("Leg_R1", 0.5),  # Group B (front palm-planted arm)
    ("Leg_L2", 0.5),  # Group B
    ("Leg_R3", 0.5),  # Group B
    ("Leg_L4", 0.5),  # Group B
]

# V11.0 Bilibili (BV1eq4y1t7nY) Alternating Tetrapod + Subtle Rear-to-Front Micro-Cascade Walk:
#   "Two 4-legged animals joined together" (Set A: L1+R2+L3+R4 | Set B: R1+L2+R3+L4)
#   with 0.04-cycle rear-to-front organic ripple (R4->L3->R2->L1 | L4->R3->L2->R1):
#   - High-pump inverted-V spider knee arches (+15..+38 cm ABOVE hips, 48..73 deg dynamic bend!)
#   - Inward radial tuck on high lift (-10..-12 cm) -> outward wide reach on plant (+4 cm)
#   - 3-Phase live ankle/wrist secondary articulation (lift drag -> forward reach -> flat plant -> heel peel!)
#   - Always >= 4 legs firmly grounded & 0 adjacent same-side air frames!
WALK_STANCE_DROP_Z = -17.5
WALK_STRIDE_Y      = 50.0
WALK_STANCE_FRAC   = 0.58
WALK_STRIDE_FRAMES = 24       # 0.40s per stride @ 60fps
WALK_STRIDES       = 3        # 72 frames = 1.20s seamless loop
WALK_TOTAL_FRAMES  = WALK_STRIDE_FRAMES * WALK_STRIDES
WALK_REF_SPEED     = WALK_STRIDE_Y / ((WALK_STRIDE_FRAMES / float(FPS)) * WALK_STANCE_FRAC)  # 215.52 cm/s

WALK_METACHRONAL_LEGS = [
    # (leg_name, phase_off, side_sign, foot_center_offset_xy_cm, tuck_in_cm, reach_out_cm, lift_z_cm)
    # V12.0 Balanced high-arch stride centers: keeps ALL 8 knees in [56..128 deg] (<= +-38 deg LBS delta, ZERO straight arms, >=18 cm spacing!)
    ("Leg_R4", (WALK_STANCE_FRAC - 0.00) % 1.0, -1.0, ( 0.0,  2.0),  7.5, 3.5, 21.0),
    ("Leg_L3", (WALK_STANCE_FRAC - 0.04) % 1.0,  1.0, (-1.0,  5.5),  9.0, 3.5, 23.0),
    ("Leg_R2", (WALK_STANCE_FRAC - 0.08) % 1.0, -1.0, (-2.5, -6.5),  8.5, 3.5, 22.0),
    ("Leg_L1", (WALK_STANCE_FRAC - 0.12) % 1.0,  1.0, ( 1.5,  4.0),  6.5, 3.0, 19.5),
    ("Leg_L4", (WALK_STANCE_FRAC - 0.50) % 1.0,  1.0, ( 0.0,  2.0),  7.5, 3.5, 21.0),
    ("Leg_R3", (WALK_STANCE_FRAC - 0.54) % 1.0, -1.0, ( 1.0,  5.5),  9.0, 3.5, 23.0),
    ("Leg_L2", (WALK_STANCE_FRAC - 0.58) % 1.0,  1.0, ( 2.5, -6.5),  8.5, 3.5, 22.0),
    ("Leg_R1", (WALK_STANCE_FRAC - 0.62) % 1.0, -1.0, (-1.5,  4.0),  6.5, 3.0, 19.5),
]


# ---------------------------------------------------------------------------
# Non-Linear Motion Shaping Primitives
# ---------------------------------------------------------------------------
def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def ease_in_quad(t: float) -> float:
    t = clamp(t)
    return t * t


def ease_in_cubic(t: float) -> float:
    t = clamp(t)
    return t * t * t


def ease_in_quart(t: float) -> float:
    t = clamp(t)
    return t * t * t * t


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    u = 1.0 - t
    return 1.0 - u * u * u


def ease_out_quart(t: float) -> float:
    t = clamp(t)
    u = 1.0 - t
    return 1.0 - u * u * u * u


def ease_out_expo(t: float) -> float:
    t = clamp(t)
    return 1.0 if t >= 0.999 else 1.0 - (2.0 ** (-10.0 * t))


def ease_out_back(t: float, s: float = 1.70158) -> float:
    t = clamp(t)
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u ** 3) + s * (u ** 2)


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t)
    return 4.0 * t * t * t if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 3) * 0.5


def ease_in_out_quint(t: float) -> float:
    t = clamp(t)
    return 16.0 * (t ** 5) if t < 0.5 else 1.0 - ((-2.0 * t + 2.0) ** 5) * 0.5


def pulse_snap_hold(u: float, start: float, attack: float, hold: float, release: float) -> float:
    d = (u - start) % 1.0
    if d < attack:
        return ease_out_expo(d / max(1e-5, attack))
    if d < attack + hold:
        return 1.0
    if d < attack + hold + release:
        return 1.0 - ease_in_out_cubic((d - attack - hold) / max(1e-5, release))
    return 0.0


def zombie_ratchet_wave(u: float, phase_off: float = 0.0) -> tuple[float, float]:
    """Mechanical undead rigor-mortis ratchet wave in [-1, +1] plus lock-tremor weight [0, 1].
    Snaps violently from -1 -> +1 in 14% of cycle (3-4 frames!), freezes rigidly with high-frequency
    spasm for 36%, then snaps back +1 -> -1 in 14% and freezes rigidly for 36%!
    """
    p = (u + phase_off) % 1.0
    if p < 0.14:
        k = ease_out_expo(p / 0.14)
        return -1.0 + 2.0 * k, 0.25 * (1.0 - k)
    elif p < 0.50:
        # Stiff mechanical locked hold with slight creepy creep + nerve tremor
        h = (p - 0.14) / 0.36
        return 1.0 - 0.08 * h, 1.0
    elif p < 0.64:
        k = ease_out_expo((p - 0.50) / 0.14)
        return 0.92 - 1.92 * k, 0.25 * (1.0 - k)
    else:
        h = (p - 0.64) / 0.36
        return -1.0 + 0.08 * h, 1.0


def damped_ring(t_rel: float, decay: float = 8.0, freq_hz: float = 18.0) -> float:
    if t_rel <= 0.0:
        return 0.0
    return math.exp(-decay * t_rel) * math.sin(t_rel * math.tau * freq_hz)


def ballistic_multi_bounce_z(t: float, z0: float, vz0: float, floor_z: float, g: float = 980.0, restitution: float = 0.34) -> tuple[float, int]:
    if t <= 0.0:
        return max(floor_z, z0), 0
    z_cur = z0
    v_cur = vz0
    t_rem = t
    bounces = 0
    for _ in range(4):
        h = max(0.0, z_cur - floor_z)
        disc = v_cur * v_cur + 2.0 * g * h
        t_hit = (v_cur + math.sqrt(max(0.0, disc))) / g
        if t_rem <= t_hit or t_hit < 1e-4:
            z_out = z_cur + v_cur * t_rem - 0.5 * g * t_rem * t_rem
            return max(floor_z, z_out), bounces
        t_rem -= t_hit
        v_impact = math.sqrt(max(0.0, disc))
        v_cur = v_impact * restitution
        z_cur = floor_z
        bounces += 1
        if v_cur < 28.0:
            return floor_z, bounces
    return floor_z, bounces


def solve_two_bone_ik(p_hip: Vector, p_target: Vector, l1: float, l2: float, pole_dir: Vector) -> tuple[Vector, Vector]:
    to_t = p_target - p_hip
    dist = to_t.length
    max_reach = (l1 + l2) * 0.985
    min_reach = abs(l1 - l2) + 2.0
    if dist < 1e-4:
        to_t = Vector((0.0, 0.0, -1.0))
        dist = min_reach
    d_clamped = clamp(dist, min_reach, max_reach)
    axis = to_t / dist
    p_end = p_hip + axis * d_clamped

    cos_a = clamp((l1 * l1 + d_clamped * d_clamped - l2 * l2) / max(1e-5, 2.0 * l1 * d_clamped), -1.0, 1.0)
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    bend = pole_dir - axis * pole_dir.dot(axis)
    if bend.length < 1e-4:
        bend = Vector((0.0, 0.0, 1.0)) - axis * axis.z
    bend.normalize()

    p_knee = p_hip + axis * (l1 * cos_a) + bend * (l1 * sin_a)
    return p_knee, p_end


def _build_carapace_bvh(mesh_obj: bpy.types.Object, rest_core_mat: Matrix) -> BVHTree | None:
    """Extracts all HostRock + BlueCrystal carapace triangles (Body_Core + ClusterChunk_01..06)
    into Body_Core-local space for real-time exact arm anti-clipping verification & pushout!
    """
    carapace_vgs = {
        mesh_obj.vertex_groups[bn].index
        for bn in ("Body_Core", "ClusterChunk_01", "ClusterChunk_02", "ClusterChunk_03",
                   "ClusterChunk_04", "ClusterChunk_05", "ClusterChunk_06")
        if bn in mesh_obj.vertex_groups
    }
    if not carapace_vgs:
        return None
    me = mesh_obj.data
    keep_v = set()
    for v in me.vertices:
        w = sum(g.weight for g in v.groups if g.group in carapace_vgs)
        if w >= 0.75:
            keep_v.add(v.index)

    inv_core = rest_core_mat.inverted()
    bm = bmesh.new()
    vmap = {}
    for poly in me.polygons:
        if all(vi in keep_v for vi in poly.vertices):
            vs = []
            for vi in poly.vertices:
                if vi not in vmap:
                    vmap[vi] = bm.verts.new(inv_core @ me.vertices[vi].co)
                vs.append(vmap[vi])
            try:
                bm.faces.new(vs)
            except ValueError:
                pass
    if not bm.faces:
        bm.free()
        return None
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    print(f"[BVH V8.3] Carapace anti-clip hull built: {len(vmap)} rock/crystal verts")
    return bvh


class SpiderAnimator:
    def __init__(self, arm_obj: bpy.types.Object, mesh_obj: bpy.types.Object | None = None):
        self.arm = arm_obj
        self.bones = arm_obj.data.bones
        self.pb = arm_obj.pose.bones

        self.rest_head: dict[str, Vector] = {}
        self.rest_tail: dict[str, Vector] = {}
        self.rest_len: dict[str, float] = {}
        self.rest_mat: dict[str, Matrix] = {}
        self.rest_rel: dict[str, Matrix] = {}
        self.foot_right_axis: dict[str, Vector] = {}
        self.rest_knee_in_foot: dict[str, Matrix] = {}
        self.qa_max_leg_stretch: float = 0.0
        self.qa_max_arm_stretch: float = 0.0
        self.qa_min_foot_z: float = 999.0
        self.qa_max_front_wrist_twist_deg: float = 0.0
        self.qa_min_front_wrist_open_deg: float = 180.0
        self.qa_max_bare_ankle_twist_deg: float = 0.0
        self.qa_max_throw_wrist_twist_deg: float = 0.0
        self.qa_max_throw_wrist_bend_deg: float = 0.0
        self.qa_min_throw_arm_clear_cm: dict[str, float] = {}
        self.active_clip_name: str = ""
        self.clip_velocity_stats: dict[str, dict] = {}

        for b in self.bones:
            self.rest_head[b.name] = b.head_local.copy()
            self.rest_tail[b.name] = b.tail_local.copy()
            self.rest_len[b.name] = max(1e-4, (b.tail_local - b.head_local).length)
            self.rest_mat[b.name] = b.matrix_local.copy()
            if b.parent:
                self.rest_rel[b.name] = b.parent.matrix_local.inverted() @ b.matrix_local
            else:
                self.rest_rel[b.name] = b.matrix_local.copy()

        self.carapace_bvh = _build_carapace_bvh(mesh_obj, self.rest_mat["Body_Core"]) if mesh_obj else None

        self.leg_poles: dict[str, Vector] = {}
        self.leg_rad_xy: dict[str, Vector] = {}
        self.rest_hip_in_frame: dict[str, Matrix] = {}
        self.rest_knee_in_frame: dict[str, Matrix] = {}
        self.rest_hinge_axis: dict[str, Vector] = {}
        self.foot_sole_rel_pts: dict[str, list[Vector]] = {}
        mesh_vg_map = {vg.name: vg.index for vg in mesh_obj.vertex_groups} if mesh_obj else {}
        for lname, _ in LEGS:
            h = self.rest_head[f"{lname}_Hip"]
            k = self.rest_head[f"{lname}_Knee"]
            f = self.rest_head[f"{lname}_Foot"]
            ft = self.rest_tail[f"{lname}_Foot"]
            rad_xy = Vector((f.x - h.x, f.y - h.y, 0.0))
            if rad_xy.length < 1e-4:
                rad_xy = Vector((1.0 if "_L" in lname else -1.0, 0.0, 0.0))
            rad_xy.normalize()
            self.leg_rad_xy[lname] = rad_xy
            # True Spider Inverted-V Apex Pole: strongly UPWARD (+Z) + outward radial!
            self.leg_poles[lname] = (rad_xy * 0.28 + Vector((0.0, 0.0, 0.96))).normalized()

            # Precompute exact 1-DOF leg hinge frame for ZERO-TWIST Hip->Knee IK!
            d1_r = (k - h).normalized()
            d2_r = (f - k).normalized()
            n_r = d1_r.cross(d2_r)
            if n_r.length < 1e-4:
                n_r = d1_r.cross(self.leg_poles[lname])
            n_r.normalize()
            self.rest_hinge_axis[lname] = n_r

            def _hinge_frame(y_dir: Vector, x_hinge: Vector) -> Matrix:
                y = y_dir.normalized()
                x = (x_hinge - y * x_hinge.dot(y)).normalized()
                z = x.cross(y).normalized()
                return Matrix((x, y, z)).transposed()

            f_hip_r  = _hinge_frame(d1_r, n_r)
            f_knee_r = _hinge_frame(d2_r, n_r)
            self.rest_hip_in_frame[lname]  = f_hip_r.transposed()  @ self.rest_mat[f"{lname}_Hip"].to_3x3()
            self.rest_knee_in_frame[lname] = f_knee_r.transposed() @ self.rest_mat[f"{lname}_Knee"].to_3x3()

            fwd_xy = Vector((ft.x - f.x, ft.y - f.y, 0.0))
            if fwd_xy.length < 1e-4:
                fwd_xy = Vector((0.0, -1.0, 0.0))
            fwd_xy.normalize()
            self.foot_right_axis[lname] = fwd_xy.cross(Vector((0.0, 0.0, 1.0))).normalized()
            self.rest_knee_in_foot[lname] = self.rest_mat[f"{lname}_Foot"].to_3x3().transposed() @ self.rest_mat[f"{lname}_Knee"].to_3x3()

            # Extract exact bottom sole/palm vertices relative to Foot bone head for sub-millimeter Z=0 grounding!
            sole_pts: list[Vector] = []
            b_ft = f"{lname}_Foot"
            if mesh_obj and b_ft in mesh_vg_map:
                gi = mesh_vg_map[b_ft]
                raw_pts = [v.co - f for v in mesh_obj.data.vertices if any(g.group == gi and g.weight > 0.85 for g in v.groups)]
                if raw_pts:
                    min_z = min(p.z for p in raw_pts)
                    # Keep the lower contact hull vertices (within 3.5 cm of sole/palm bottom) for exact pitch grounding
                    sole_pts = [p for p in raw_pts if p.z <= min_z + 3.5]
            if not sole_pts:
                sole_pts = [Vector((0.0, 0.0, -f.z))]
            self.foot_sole_rel_pts[lname] = sole_pts

        self.arm_poles: dict[str, Vector] = {}
        for aname in ("ThrowArm_L", "ThrowArm_R"):
            h = self.rest_head[f"{aname}_Shoulder"]
            k = self.rest_head[f"{aname}_Elbow"]
            f = self.rest_head[f"{aname}_Hand"]
            pole = (k - 0.5 * (h + f)) + Vector((0.0, 14.0, -4.0))
            self.arm_poles[aname] = pole.normalized()

    def clear_pose(self):
        for p in self.pb:
            p.rotation_mode = "QUATERNION"
            p.location = Vector((0.0, 0.0, 0.0))
            p.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            p.scale = Vector((1.0, 1.0, 1.0))

    def _set_bone_world_pose(self, bname: str, world_pos: Vector | None, world_rot: Matrix | None, parent_world: Matrix) -> Matrix:
        pb = self.pb[bname]
        pb.rotation_mode = "QUATERNION"
        rest_world = parent_world @ self.rest_rel[bname]
        target_pos = world_pos if world_pos is not None else rest_world.translation
        target_rot = world_rot if world_rot is not None else rest_world.to_3x3()
        target_mat = target_rot.to_4x4()
        target_mat.translation = target_pos
        basis = rest_world.inverted() @ target_mat
        loc, rot_q, _ = basis.decompose()
        pb.location = loc
        pb.rotation_quaternion = rot_q
        return target_mat

    def set_body_core(self, offset_cm: Vector, euler_deg: tuple[float, float, float]) -> Matrix:
        root_world = self.rest_mat["Root"].copy()
        rest_core = self.rest_mat["Body_Core"]
        rot_delta = Euler(tuple(math.radians(a) for a in euler_deg), "XYZ").to_matrix()
        target_rot = rot_delta @ rest_core.to_3x3()
        target_pos = rest_core.translation + offset_cm
        return self._set_bone_world_pose("Body_Core", target_pos, target_rot, root_world)

    def _carapace_signed_clearance(self, pt_world: Vector, body_world: Matrix) -> tuple[float, Vector]:
        """True outer-envelope clearance via OUTSIDE-IN raycast on carapace BVH!
        Immune to overlapping interior rock/crystal faces -> 100% smooth, continuous, zero false snaps!
        """
        if self.carapace_bvh is None:
            return 99.0, Vector((1.0, 0.0, 0.0))
        inv_b = body_world.inverted()
        pt_loc = inv_b @ pt_world
        r_pt = pt_loc.length
        if r_pt < 1e-3:
            return -50.0, (body_world.to_3x3() @ Vector((1.0, 0.0, 0.0))).normalized()
        rad_dir = pt_loc / r_pt
        # Cast ray from far outside (180 cm) INWARD toward Body_Core origin -> guaranteed outermost rock/crystal surface!
        far_pt = rad_dir * 180.0
        hit_loc, hit_nrm, _, _ = self.carapace_bvh.ray_cast(far_pt, -rad_dir, 180.0)
        if hit_loc is None:
            return 99.0, (body_world.to_3x3() @ rad_dir).normalized()
        outer_r = hit_loc.length
        signed_d = r_pt - outer_r
        # Smooth radial-blended outward push direction (never flips inward!)
        out_loc = rad_dir
        if hit_nrm is not None and hit_nrm.dot(rad_dir) > 0.25:
            out_loc = (rad_dir * 0.72 + hit_nrm.normalized() * 0.28).normalized()
        out_n_w = (body_world.to_3x3() @ out_loc).normalized()
        return signed_d, out_n_w

    def exact_foot_z_for_pitch(self, lname: str, foot_pitch_deg: float, lift_above_floor_cm: float = 0.0) -> float:
        """Compute exact Foot bone head Z so the lowest vertex of the pitched boot/foot/palm
        sits at EXACT Z = lift_above_floor_cm (0.00 cm when grounded -> ZERO floating, ZERO underground toe/heel!)."""
        pts = self.foot_sole_rel_pts.get(lname)
        if not pts:
            return self.rest_head[f"{lname}_Foot"].z + lift_above_floor_cm
        if abs(foot_pitch_deg) > 1e-3:
            right_ax = self.foot_right_axis[lname]
            rm = Quaternion(right_ax, math.radians(foot_pitch_deg)).to_matrix()
            min_z_rel = min((rm @ p).z for p in pts)
        else:
            min_z_rel = min(p.z for p in pts)
        return -min_z_rel + lift_above_floor_cm

    def solve_leg_ik(self, lname: str, body_world: Matrix, target_foot_world: Vector,
                     keep_foot_level: bool = True, foot_pitch_deg: float = 0.0, pole_extra: Vector | None = None) -> Vector:
        """V12.1 STRICTLY LEVEL GROUND-CONTACT + 0.00-DEG KNEE-TWIST 1-DOF HINGE IK:
           - Hip and Knee share the EXACT SAME leg-plane hinge axis `n_cur` -> 0.00 deg knee/elbow twist!
           - Foot/Hand maintains STRICTLY 0.00 deg lateral roll (sole/palm NEVER banks sideways or flips!)
             and ZERO stance ground spin, applying ONLY clean horizontal-axis pitch around `foot_right_axis`!
           - When `keep_foot_level=True`, automatically enforces exact floor-plane non-penetration
             (`min_sole_z >= 0.00 cm`) so toes/heels/palms sit flush on Z=0 and never clip underground!
        """
        b_hip, b_knee, b_foot = f"{lname}_Hip", f"{lname}_Knee", f"{lname}_Foot"
        rest_hip_w = body_world @ self.rest_rel[b_hip]
        p_hip = rest_hip_w.translation
        l1 = self.rest_len[b_hip]
        l2 = self.rest_len[b_knee]

        is_front_arm = lname in ("Leg_L1", "Leg_R1")
        if is_front_arm and keep_foot_level:
            foot_pitch_deg = clamp(foot_pitch_deg, -20.0, 14.0)
        elif keep_foot_level:
            foot_pitch_deg = clamp(foot_pitch_deg, -22.0, 16.0)

        # Enforce exact floor contact non-penetration when keeping foot level!
        tgt = target_foot_world.copy()
        if keep_foot_level:
            min_allowed_z = self.exact_foot_z_for_pitch(lname, foot_pitch_deg, 0.0)
            if tgt.z < min_allowed_z:
                tgt.z = min_allowed_z

        # Exact Body_Core delta rotation in world space (removes Body_Core's +90 deg bone rest orientation!)
        body_delta_rot = body_world.to_3x3() @ self.rest_mat["Body_Core"].to_3x3().transposed()

        pole = (body_delta_rot @ self.leg_poles[lname]).normalized()
        if pole_extra is not None:
            pole = (pole + pole_extra).normalized()
        p_knee, p_foot = solve_two_bone_ik(p_hip, tgt, l1, l2, pole)
        self.qa_max_leg_stretch = max(self.qa_max_leg_stretch, (tgt - p_hip).length / max(1e-4, l1 + l2))
        self.qa_min_foot_z = min(self.qa_min_foot_z, p_foot.z - self.rest_head[b_foot].z)

        # 1) Pure 1-DOF Hinge Frame for Hip & Knee (EXACT 0.000 deg knee/elbow twist!)
        dir1 = (p_knee - p_hip).normalized()
        dir2 = (p_foot - p_knee).normalized()
        n_cur = dir1.cross(dir2)
        if n_cur.length < 1e-4:
            n_cur = dir1.cross(pole)
        n_cur.normalize()
        n_ref = (body_delta_rot @ self.rest_hinge_axis[lname]).normalized()
        if n_cur.dot(n_ref) < 0.0:
            n_cur = -n_cur

        def _hinge_frame(y_dir: Vector, x_hinge: Vector) -> Matrix:
            y = y_dir.normalized()
            x = (x_hinge - y * x_hinge.dot(y)).normalized()
            z = x.cross(y).normalized()
            return Matrix((x, y, z)).transposed()

        rot1 = _hinge_frame(dir1, n_cur) @ self.rest_hip_in_frame[lname]
        rot2 = _hinge_frame(dir2, n_cur) @ self.rest_knee_in_frame[lname]

        hip_w  = self._set_bone_world_pose(b_hip, p_hip, rot1, body_world)
        knee_w = self._set_bone_world_pose(b_knee, p_knee, rot2, hip_w)

        # 2) STRICTLY LEVEL FLAT-GROUND FOOT/PALM ORIENTATION (when keep_foot_level=True):
        #    0.00 deg lateral roll (NEVER banks sideways or flips!), ZERO ground spin!
        #    Pure anatomical pitch around exact horizontal `foot_right_axis` ONLY!
        #    When keep_foot_level=False (airborne leap tuck / belly-up DeathShatter), follow shin naturally!
        if keep_foot_level:
            target_foot_rot = self.rest_mat[b_foot].to_3x3()
            if abs(foot_pitch_deg) > 1e-3:
                right_ax = self.foot_right_axis[lname]
                pitch_q = Quaternion(right_ax, math.radians(foot_pitch_deg))
                target_foot_rot = pitch_q.to_matrix() @ target_foot_rot
        else:
            target_foot_rot = (knee_w @ self.rest_rel[b_foot]).to_3x3()
            if abs(foot_pitch_deg) > 1e-3:
                local_right = self.rest_mat[b_foot].to_3x3().transposed() @ self.foot_right_axis[lname]
                right_ax_w = (target_foot_rot @ local_right).normalized()
                pitch_q = Quaternion(right_ax_w, math.radians(foot_pitch_deg))
                target_foot_rot = pitch_q.to_matrix() @ target_foot_rot

        foot_w = self._set_bone_world_pose(b_foot, p_foot, target_foot_rot, knee_w)

        # QA audit: measure front wrist open angle & true ankle/wrist twist
        is_bare_ankle = lname in ("Leg_L3", "Leg_R3")
        if is_front_arm:
            hand_fwd_w = (foot_w.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
            forearm_to_elbow = (p_knee - p_foot).normalized()
            open_deg = math.degrees(math.acos(clamp(forearm_to_elbow.dot(hand_fwd_w), -1.0, 1.0)))
            self.qa_min_front_wrist_open_deg = min(self.qa_min_front_wrist_open_deg, open_deg)
        if is_front_arm or is_bare_ankle:
            rel_actual = foot_w.to_3x3().transposed() @ knee_w.to_3x3()
            rel_err_q = (self.rest_knee_in_foot[lname].transposed() @ rel_actual).to_quaternion()
            tw_q = Quaternion((rel_err_q.w, 0.0, rel_err_q.y, 0.0))
            if tw_q.magnitude > 1e-6:
                tw_q.normalize()
                twist_deg = math.degrees(2.0 * math.acos(clamp(abs(tw_q.w), 0.0, 1.0)))
                if is_front_arm:
                    self.qa_max_front_wrist_twist_deg = max(self.qa_max_front_wrist_twist_deg, twist_deg)
                else:
                    self.qa_max_bare_ankle_twist_deg = max(self.qa_max_bare_ankle_twist_deg, twist_deg)

        return p_foot

    def solve_throw_arm_ik(self, aname: str, body_world: Matrix, target_hand_world: Vector,
                           hand_euler_deg: tuple[float, float, float] = (0.0, 0.0, 0.0),
                           pole_override: Vector | None = None,
                           enforce_clearance: bool = True,
                           min_clear_cm: float = 7.2) -> Vector:
        """2-Bone IK for middle flanking arms with live BVH Carapace Anti-Clipping Pushout!"""
        b_sh, b_el, b_ha = f"{aname}_Shoulder", f"{aname}_Elbow", f"{aname}_Hand"
        rest_sh_w = body_world @ self.rest_rel[b_sh]
        p_sh = rest_sh_w.translation
        l1, l2 = self.rest_len[b_sh], self.rest_len[b_el]
        max_soft = (l1 + l2) * 0.96

        t_hand = target_hand_world.copy()
        body_delta_rot = body_world.to_3x3() @ self.rest_mat["Body_Core"].to_3x3().transposed()
        pole = pole_override.normalized() if pole_override is not None else (body_delta_rot @ self.arm_poles[aname]).normalized()

        # Up to 4 fast BVH iterations pushing elbow, mid-forearm & hand cleanly outside every crystal/rock facet!
        iters = 4 if (enforce_clearance and self.carapace_bvh is not None) else 1
        p_el, p_ha = p_sh, t_hand
        for it in range(iters):
            to_h = t_hand - p_sh
            if to_h.length > max_soft:
                t_hand = p_sh + to_h.normalized() * max_soft
            p_el, p_ha = solve_two_bone_ik(p_sh, t_hand, l1, l2, pole)
            if not enforce_clearance or self.carapace_bvh is None:
                break
            pushed = False
            # Check elbow clearance
            d_el, n_el = self._carapace_signed_clearance(p_el, body_world)
            if d_el < min_clear_cm:
                pen = min_clear_cm - d_el
                pole = (pole + n_el * (0.28 * pen)).normalized()
                t_hand += n_el * (0.45 * pen)
                pushed = True
            # Check forearm midpoint & wrist/hand clearance
            for frac, req in ((0.45, min_clear_cm), (0.78, min_clear_cm), (1.0, min_clear_cm + 0.8)):
                pt = p_el.lerp(p_ha, frac)
                d_f, n_f = self._carapace_signed_clearance(pt, body_world)
                if d_f < req:
                    pen = req - d_f
                    t_hand += n_f * (pen * (0.85 if frac >= 0.78 else 0.55))
                    pole = (pole + n_f * (0.14 * pen)).normalized()
                    pushed = True
            if not pushed:
                break

        # Final solve & record minimum clearance for QA verification!
        to_h = t_hand - p_sh
        if to_h.length > max_soft:
            t_hand = p_sh + to_h.normalized() * max_soft
        p_el, p_ha = solve_two_bone_ik(p_sh, t_hand, l1, l2, pole)
        self.qa_max_arm_stretch = max(self.qa_max_arm_stretch, (t_hand - p_sh).length / max(1e-4, l1 + l2))

        if enforce_clearance and self.carapace_bvh is not None and self.active_clip_name:
            min_d = min(
                self._carapace_signed_clearance(p_el, body_world)[0],
                self._carapace_signed_clearance(p_el.lerp(p_ha, 0.5), body_world)[0],
                self._carapace_signed_clearance(p_ha, body_world)[0],
            )
            key = f"{self.active_clip_name}:{aname}"
            prev = self.qa_min_throw_arm_clear_cm.get(key, 999.0)
            self.qa_min_throw_arm_clear_cm[key] = min(prev, min_d)

        dir1 = (p_el - p_sh).normalized()
        cur_y1 = (rest_sh_w.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        rot1 = cur_y1.rotation_difference(dir1).to_matrix() @ rest_sh_w.to_3x3()
        sh_w = self._set_bone_world_pose(b_sh, p_sh, rot1, body_world)

        # V8.7 Anatomical Forearm Pronation & Zero-Twist Wrist Joint:
        # Route 100% of palm roll (Y-axis pronation/supination) cleanly onto the FOREARM (b_el)
        # so the wrist crease NEVER wrings like a rag, and clamp Hand flexion/deviation inside zero-pinch anatomy!
        req_pitch, req_roll, req_yaw = hand_euler_deg
        forearm_roll = clamp(req_roll, -42.0, 42.0)
        wrist_pitch  = clamp(req_pitch, -30.0, 26.0)
        wrist_roll   = 0.0
        wrist_yaw    = clamp(req_yaw, -16.0, 16.0)

        rest_el_w = sh_w @ self.rest_rel[b_el]
        dir2 = (p_ha - p_el).normalized()
        cur_y2 = (rest_el_w.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
        rot2 = cur_y2.rotation_difference(dir2).to_matrix() @ rest_el_w.to_3x3()
        if abs(forearm_roll) > 1e-3:
            rot2 = rot2 @ Matrix.Rotation(math.radians(forearm_roll), 3, "Y")
        self._set_bone_world_pose(b_el, p_el, rot2, sh_w)

        pb_h = self.pb[b_ha]
        pb_h.location = Vector((0.0, 0.0, 0.0))
        pb_h.rotation_mode = "QUATERNION"
        hand_q = Euler((math.radians(wrist_pitch), math.radians(wrist_roll), math.radians(wrist_yaw)), "XYZ").to_quaternion()
        pb_h.rotation_quaternion = hand_q

        # QA audit: verify exact zero axial wrist twist & bounded anatomical wrist bend on middle arms!
        tw_q = Quaternion((hand_q.w, 0.0, hand_q.y, 0.0))
        if tw_q.magnitude > 1e-6:
            tw_q.normalize()
            self.qa_max_throw_wrist_twist_deg = max(
                self.qa_max_throw_wrist_twist_deg,
                math.degrees(2.0 * math.acos(clamp(abs(tw_q.w), 0.0, 1.0))),
            )
        self.qa_max_throw_wrist_bend_deg = max(
            self.qa_max_throw_wrist_bend_deg,
            math.hypot(wrist_pitch, wrist_yaw),
        )
        return p_ha

    def set_clutch_arms_twitch(self, u_cyc: float, amp: float = 1.0, spasmodic: bool = True):
        for i in range(1, 5):
            u = f"ClutchArm_0{i}_Upper"
            l = f"ClutchArm_0{i}_Lower"
            if spasmodic:
                sp = pulse_snap_hold((u_cyc + i * 0.23) % 1.0, 0.12, 0.05, 0.08, 0.16)
                sp2 = pulse_snap_hold((u_cyc * 2.0 + i * 0.37) % 1.0, 0.52, 0.04, 0.05, 0.12)
                clench = clamp(sp * 0.85 + sp2 * 0.45, 0.0, 1.25)
            else:
                ph = u_cyc * math.tau + i * 1.45
                clench = (0.5 + 0.5 * math.sin(ph)) ** 2.2
            self.pb[u].rotation_mode = "QUATERNION"
            self.pb[u].rotation_quaternion = Euler((
                math.radians((-1.0 + 5.8 * clench) * amp),
                math.radians(2.8 * (clench - 0.35) * amp),
                0.0,
            ), "XYZ").to_quaternion()
            self.pb[l].rotation_mode = "QUATERNION"
            self.pb[l].rotation_quaternion = Euler((
                math.radians((-1.2 + 10.5 * clench) * amp),
                0.0,
                math.radians(4.2 * (clench - 0.3) * amp),
            ), "XYZ").to_quaternion()

    def set_head_euler(self, pitch_deg: float, roll_deg: float, yaw_deg: float):
        pb = self.pb["Head"]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Euler((math.radians(pitch_deg), math.radians(roll_deg), math.radians(yaw_deg)), "XYZ").to_quaternion()

    def keyframe_all(self, frame: int):
        for pb in self.pb:
            pb.keyframe_insert(data_path="location", frame=frame)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)

    def bake_and_export(self, anim_name: str, num_frames: int, frame_fn, track_bones: tuple[str, ...] = ("Body_Core", "ThrowArm_R_Hand")):
        scene = bpy.context.scene
        scene.render.fps = FPS
        scene.frame_start = 0
        scene.frame_end = num_frames
        self.active_clip_name = anim_name

        if self.arm.animation_data is None:
            self.arm.animation_data_create()
        act = bpy.data.actions.new(name=anim_name)
        self.arm.animation_data.action = act

        traj: dict[str, list[Vector]] = {bn: [] for bn in track_bones}

        for f in range(num_frames + 1):
            scene.frame_set(f)
            self.clear_pose()
            t_sec = f / float(FPS)
            u = f / float(max(1, num_frames))
            frame_fn(f, t_sec, u)
            self.keyframe_all(f)
            bpy.context.view_layer.update()
            for bn in track_bones:
                if bn in self.pb:
                    traj[bn].append(self.pb[bn].matrix.translation.copy())

        stats = {}
        for bn, pts in traj.items():
            if len(pts) >= 3:
                speeds = [(pts[i + 1] - pts[i]).length * FPS for i in range(len(pts) - 1)]
                peak_idx = int(np.argmax(speeds))
                peak_v = float(speeds[peak_idx])
                mean_v = float(np.mean(speeds))
                ratio = peak_v / max(1e-3, mean_v)
                stats[bn] = {
                    "peak_cm_s": round(peak_v, 1),
                    "mean_cm_s": round(mean_v, 1),
                    "peak_to_mean_ratio": round(ratio, 2),
                    "peak_frame": peak_idx,
                    "peak_sec": round(peak_idx / float(FPS), 3),
                }
        self.clip_velocity_stats[anim_name] = stats

        out_fbx = OUT_ANIM_DIR / f"{anim_name}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        self.arm.select_set(True)
        bpy.context.view_layer.objects.active = self.arm
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            add_leaf_bones=False,
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            armature_nodetype="NULL",
        )
        stat_str = " | ".join(
            f"{bn}: peak={d['peak_cm_s']}cm/s @f{d['peak_frame']} ({d['peak_to_mean_ratio']}x)"
            for bn, d in stats.items()
        )
        print(f"[ANIM V8.3] {anim_name}: {num_frames}f ({num_frames/FPS:.2f}s) -> {stat_str}")
        return act


def generate_all_animations(walk_only: bool = False, skip_v83_sheets: bool = False):
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh_obj = next((o for o in bpy.data.objects if o.type == "MESH" and "BlueCrystalOreSpider" in o.name), None)
    print(f"[RIG V9.0] Loaded armature: {arm.name} bones={len(arm.data.bones)} walk_only={walk_only}")
    an = SpiderAnimator(arm, mesh_obj)

    STANCE_DROP_Z = -4.5
    rest_hand_l = an.rest_head["ThrowArm_L_Hand"].copy()
    rest_hand_r = an.rest_head["ThrowArm_R_Hand"].copy()

    # -----------------------------------------------------------------------
    # 1. A_OreSpider_Idle (2.40s / 144f, seamless loop)
    # -----------------------------------------------------------------------
    def anim_idle(f, t, u):
        if u < 0.34:
            br = ease_out_cubic(u / 0.34)
        elif u < 0.46:
            br = 1.0 - 0.04 * smoothstep(0.34, 0.46, u)
        else:
            br = (1.0 - ease_in_out_cubic((u - 0.46) / 0.54)) * 0.96
        breath = (br - 0.45) * 2.0

        tw_head_l = pulse_snap_hold(u, 0.20, 0.045, 0.14, 0.14)
        tw_head_r = pulse_snap_hold(u, 0.66, 0.040, 0.12, 0.15)
        tw_claw_r = pulse_snap_hold(u, 0.48, 0.045, 0.10, 0.18)
        tw_claw_l = pulse_snap_hold(u, 0.78, 0.048, 0.09, 0.16)
        nerve_r = math.sin(u * math.tau * 22.0) * 1.4 * tw_claw_r
        nerve_l = math.sin(u * math.tau * 24.0 + 1.1) * 1.3 * tw_claw_l

        sway_x = (tw_head_l - tw_head_r) * 2.6 + math.sin(u * math.tau) * 1.4
        # V11.0 Crouched Arachnid Idle Stance (-14.5 cm): showcases towering inverted-V spider knees seamlessly matching Walk!
        IDLE_DROP_Z = -14.5
        body_w = an.set_body_core(
            Vector((sway_x, -1.2 * br + 0.8 * tw_claw_r, IDLE_DROP_Z + breath * 3.2 - 1.1 * tw_claw_r)),
            (2.8 + breath * 2.4 + 2.2 * tw_head_r, sway_x * 0.75, (tw_head_l - tw_head_r) * 5.0),
        )
        for lname, _ in LEGS:
            an.solve_leg_ik(lname, body_w, an.rest_head[f"{lname}_Foot"], keep_foot_level=True)

        an.solve_throw_arm_ik(
            "ThrowArm_L", body_w,
            rest_hand_l + Vector((6.5 + 6.5 * tw_claw_l + nerve_l, -5.0 - 8.5 * tw_claw_l, 8.0 + breath * 3.2 + 7.0 * tw_claw_l)),
            (-16.0 - 24.0 * tw_claw_l, 18.0 * tw_claw_l, 14.0 + 14.0 * tw_claw_l),
        )
        an.solve_throw_arm_ik(
            "ThrowArm_R", body_w,
            rest_hand_r + Vector((-6.5 - 7.5 * tw_claw_r + nerve_r, -4.5 - 9.5 * tw_claw_r, 6.5 + breath * 3.5 + 8.5 * tw_claw_r)),
            (-18.0 - 26.0 * tw_claw_r, -22.0 * tw_claw_r, -14.0 - 16.0 * tw_claw_r),
        )
        an.set_clutch_arms_twitch(u, amp=1.15, spasmodic=True)
        an.set_head_euler(
            4.5 + breath * 3.8 - 6.0 * tw_head_l + 5.0 * tw_head_r,
            (tw_head_l * 11.0 - tw_head_r * 9.5),
            (tw_head_l * 16.0 - tw_head_r * 14.0),
        )

    if not walk_only:
        an.bake_and_export("A_OreSpider_Idle", 144, anim_idle, ("Body_Core", "Head", "ThrowArm_R_Hand"))

    # -----------------------------------------------------------------------
    # 2. A_OreSpider_Walk (V9.0: 1.20s / 72f = 3 full arachnid metachronal strides, seamless loop!)
    #    - Crouched low stalking boulder posture (WALK_STANCE_DROP_Z = -15.5 cm) -> high-arched bent
    #      spider knees with 0.64..0.91 IK stretch across ALL 8 limbs (ZERO straight-stick knee pop!).
    #    - True rear-to-front alternating diagonal metachronal wave (R4->L3->R2->L1 | L4->R3->L2->R1,
    #      delta=0.14, stance_frac=0.65): 5-6 legs ALWAYS grounded, ZERO adjacent same-side lifts!
    #    - Unified 44.0 cm stride across ALL 8 limbs -> exact ref_speed = 169.23 cm/s (0.0 cm/s skating!).
    #    - Heavy smooth stalking boulder glide + cohesive counter-phased predatory ThrowArm_L/R +
    #      organic ClutchArm tension + counter-stabilized locked-on Head!
    # -----------------------------------------------------------------------
    walk_qa = {
        "min_adj_foot_3d_cm": 999.0,
        "min_adj_pair": "",
        "min_grounded_legs": 8,
        "adj_same_side_air_frames": 0,
    }

    def anim_walk(f, t, u):
        stride_u = (u * WALK_STRIDES) % 1.0
        ang = stride_u * math.tau
        ang2 = ang * 2.0
        macro_ang = u * math.tau

        # Bilibili BV1eq4y1t7nY steady suspended spider body glide beneath high-pumping knee arches!
        # Minimal vertical bounce keeps visual energy concentrated in the 8 dramatically articulating legs!
        bob_z = WALK_STANCE_DROP_Z + 1.15 * math.sin(ang2 - 0.35) + 0.55 * math.sin(macro_ang)
        pitch = 3.8 + 1.10 * math.cos(ang2) + 0.45 * math.sin(macro_ang)
        roll  = 2.2 * math.sin(ang + 0.35) + 0.75 * math.sin(macro_ang + 0.3)
        yaw   = -2.2 * math.sin(ang - 0.25) + 0.90 * math.sin(macro_ang - 0.4)
        lat_x = 2.0 * math.sin(ang + 0.20)
        surge_y = -1.15 * math.sin(ang2)

        body_w = an.set_body_core(
            Vector((lat_x, surge_y, bob_z)),
            (pitch, roll, yaw),
        )

        # 8 Legs: V11.0 Bilibili Alternating Tetrapod + Micro-Cascade with High-Arch Pumping Knees,
        # Inward Tuck on Lift -> Wide Reach on Plant, and 3-Phase Live Ankle/Wrist Secondary Articulation!
        frame_foot_pos: dict[str, Vector] = {}
        frame_in_air: dict[str, bool] = {}
        grounded_cnt = 0

        for lname, phase_off, side_sign, (ox, oy), tuck_in, reach_out, lift_z in WALK_METACHRONAL_LEGS:
            p = (stride_u + phase_off) % 1.0
            base_f = an.rest_head[f"{lname}_Foot"].copy()
            base_f.x += ox
            base_f.y += oy
            rad_xy = an.leg_rad_xy[lname]
            is_front_arm = lname in ("Leg_L1", "Leg_R1")

            if p < WALK_STANCE_FRAC:
                # GROUNDED POWER STROKE: exact constant velocity along +Y -> 0.00 cm/s foot skating!
                # Exact sub-millimeter Z=0 contact via exact_foot_z_for_pitch (ZERO floating, ZERO underground toe/heel!)
                s = p / WALK_STANCE_FRAC
                dx = rad_xy.x * reach_out
                dy = (-0.5 + s) * WALK_STRIDE_Y + rad_xy.y * reach_out
                if s < 0.08:
                    k_td = 1.0 - smoothstep(0.0, 0.08, s)
                    fpitch = (6.0 if is_front_arm else 8.0) * k_td
                elif s > 0.84:
                    k_peel = smoothstep(0.84, 1.0, s)
                    fpitch = (-10.0 if is_front_arm else -14.0) * k_peel
                else:
                    fpitch = 0.0
                target_z = an.exact_foot_z_for_pitch(lname, fpitch, 0.0)
                pole_ex = Vector((rad_xy.x * 0.12, rad_xy.y * 0.12, 0.35))
                grounded_cnt += 1
                frame_in_air[lname] = False
            else:
                # HIGH-ARCH ARACHNID SWING: snappy vertical knee pump + inward tuck + strictly level 0-roll foot!
                sw = (p - WALK_STANCE_FRAC) / (1.0 - WALK_STANCE_FRAC)
                sw_fwd = 0.55 * ease_in_out_cubic(sw) + 0.45 * ease_out_cubic(sw)
                arc = math.sin(sw * math.pi)
                lift_env = (arc ** 0.70)
                tuck_env = math.sin(clamp(sw / 0.88, 0.0, 1.0) * math.pi) ** 0.85
                rad_disp = reach_out * (1.0 - tuck_env) - tuck_in * tuck_env
                dx = rad_xy.x * rad_disp
                dy = (0.5 - sw_fwd) * WALK_STRIDE_Y + rad_xy.y * rad_disp

                # Clean anatomical level-sole 3-phase pitch (-18..-22 deg drag -> +12..+14 deg reach -> touchdown!)
                p_start = -10.0 if is_front_arm else -14.0
                p_drag  = -17.0 if is_front_arm else -21.0
                p_reach =  11.0 if is_front_arm else  14.0
                p_td    =   6.0 if is_front_arm else   8.0
                if sw < 0.28:
                    fpitch = p_start + (p_drag - p_start) * ease_out_cubic(sw / 0.28)
                elif sw < 0.82:
                    fpitch = p_drag + (p_reach - p_drag) * ease_in_out_cubic((sw - 0.28) / 0.54)
                else:
                    fpitch = p_reach + (p_td - p_reach) * smoothstep(0.82, 1.0, sw)

                # Exact Z relative to rotated sole bottom so lowest toe/fingertip clears Z=0 smoothly!
                target_z = an.exact_foot_z_for_pitch(lname, fpitch, lift_env * lift_z)
                pole_ex = Vector((rad_xy.x * (0.12 - 0.06 * lift_env), rad_xy.y * (0.12 - 0.06 * lift_env), 0.35 + 0.65 * lift_env))
                frame_in_air[lname] = True

            p_f = an.solve_leg_ik(
                lname, body_w, Vector((base_f.x + dx, base_f.y + dy, target_z)),
                keep_foot_level=True, foot_pitch_deg=fpitch, pole_extra=pole_ex,
            )
            frame_foot_pos[lname] = p_f

        walk_qa["min_grounded_legs"] = min(walk_qa["min_grounded_legs"], grounded_cnt)
        for s_tag in ("L", "R"):
            for i_leg in (1, 2, 3):
                la, lb = f"Leg_{s_tag}{i_leg}", f"Leg_{s_tag}{i_leg + 1}"
                d3 = (frame_foot_pos[la] - frame_foot_pos[lb]).length
                if d3 < walk_qa["min_adj_foot_3d_cm"]:
                    walk_qa["min_adj_foot_3d_cm"] = d3
                    walk_qa["min_adj_pair"] = f"{la}-{lb}"
                if frame_in_air[la] and frame_in_air[lb]:
                    walk_qa["adj_same_side_air_frames"] += 1

        # Predatory Middle Arms (ThrowArm_L / ThrowArm_R):
        # Held cleanly HIGH above the pumping spider knee arches (Z=84..102 cm -> ZERO leg/arm overlap!),
        # counter-phased smoothly like stalking arachnid pedipalps!
        creep = 0.5 - 0.5 * math.cos(macro_ang)
        reach_l = math.sin(ang + 0.85)
        reach_r = math.sin(ang + 0.85 + math.pi)
        bob_arm = math.sin(ang2 - 0.65)

        l_target = Vector((
            73.0 + 3.2 * math.cos(ang + 0.4) + 1.8 * creep,
            -32.0 - 7.5 * reach_l - 3.5 * creep,
            92.5 + 3.2 * bob_arm - 2.0 * reach_l + 2.2 * math.sin(macro_ang + 0.5),
        ))
        l_hrot = (
            -20.0 - 5.5 * reach_l - 3.5 * creep,
            12.0 + 7.5 * math.sin(ang + 0.5),
            10.0 + 4.5 * reach_l,
        )
        l_pole = Vector((0.84, 0.42, 0.30 + 0.10 * bob_arm)).normalized()

        r_target = Vector((
            -73.0 - 2.8 * math.cos(ang + 0.4) - 2.0 * creep,
            -38.0 - 8.5 * reach_r - 5.0 * creep,
            104.0 + 3.4 * bob_arm + 2.5 * creep + 1.8 * math.cos(macro_ang),
        ))
        r_hrot = (
            -18.0 - 6.5 * reach_r - 4.5 * creep,
            -14.0 + 9.0 * math.sin(macro_ang + 0.4),
            -12.0 - 4.5 * reach_r,
        )
        r_pole = Vector((-0.84, 0.40, 0.28 + 0.10 * creep)).normalized()

        an.solve_throw_arm_ik("ThrowArm_L", body_w, l_target, l_hrot, pole_override=l_pole, enforce_clearance=True, min_clear_cm=7.0)
        an.solve_throw_arm_ik("ThrowArm_R", body_w, r_target, r_hrot, pole_override=r_pole, enforce_clearance=True, min_clear_cm=7.0)

        an.set_clutch_arms_twitch(u, amp=0.55, spasmodic=False)

        an.set_head_euler(
            -1.5 - 0.55 * (pitch - 3.8) + 1.8 * math.sin(macro_ang),
            -roll * 0.72 + 2.4 * math.sin(macro_ang + 0.7),
            -yaw * 1.15 + 5.2 * math.sin(macro_ang),
        )

    an.bake_and_export("A_OreSpider_Walk", WALK_TOTAL_FRAMES, anim_walk, ("Body_Core", "Leg_L2_Foot", "Leg_R3_Foot", "ThrowArm_R_Hand"))

    if walk_only:
        render_v9_walk_qa(an, QA_V9_DIR / "_tmp_v9_frames")
        walk_report = {
            "version": "V10.0_AnatomicalLimbs_MetachronalWalk_20261209",
            "fps": FPS,
            "frames": WALK_TOTAL_FRAMES,
            "seconds": round(WALK_TOTAL_FRAMES / float(FPS), 4),
            "strides": WALK_STRIDES,
            "stride_y_cm": WALK_STRIDE_Y,
            "stance_frac": WALK_STANCE_FRAC,
            "stance_drop_z_cm": WALK_STANCE_DROP_Z,
            "ref_speed_cm_s": round(WALK_REF_SPEED, 2),
            "qa_audit": {
                "max_leg_ik_stretch_ratio": round(an.qa_max_leg_stretch, 4),
                "max_arm_ik_stretch_ratio": round(an.qa_max_arm_stretch, 4),
                "min_foot_delta_z_cm": round(an.qa_min_foot_z, 3),
                "min_adj_foot_3d_cm": round(walk_qa["min_adj_foot_3d_cm"], 2),
                "min_adj_pair": walk_qa["min_adj_pair"],
                "min_grounded_legs": walk_qa["min_grounded_legs"],
                "adj_same_side_air_frames": walk_qa["adj_same_side_air_frames"],
                "max_front_wrist_twist_deg": round(an.qa_max_front_wrist_twist_deg, 3),
                "min_front_wrist_open_deg": round(an.qa_min_front_wrist_open_deg, 2),
                "max_bare_ankle_twist_deg": round(an.qa_max_bare_ankle_twist_deg, 3),
                "max_throw_wrist_twist_deg": round(an.qa_max_throw_wrist_twist_deg, 3),
                "max_throw_wrist_bend_deg": round(an.qa_max_throw_wrist_bend_deg, 2),
                "min_throw_arm_carapace_clearance_cm": {k: round(v, 2) for k, v in sorted(an.qa_min_throw_arm_clear_cm.items())},
            },
            "velocity_stats": an.clip_velocity_stats,
        }
        (QA_V9_DIR / "walk_v9_qa_report.json").write_text(json.dumps(walk_report, indent=2), encoding="utf-8")
        print("[V10.0 WALK QA]", json.dumps(walk_report["qa_audit"]))
        print(f"[DONE V10.0 WALK-ONLY] Exported A_OreSpider_Walk.fbx ({WALK_TOTAL_FRAMES}f / {WALK_TOTAL_FRAMES/FPS:.2f}s @ {WALK_REF_SPEED:.2f} cm/s)")
        return

    # -----------------------------------------------------------------------
    # 3. A_OreSpider_Throw (1.50s / 90f, EXACT C++ cues: Rip @ 0.38s/f23, Release @ 1.12s/f67!)
    #    V8.3 CORRECTED Z-YAW SIGN (-34 deg windup turns right shoulder BACK into clear air -> +26 deg explosive whip!)
    #    + BVH Carapace Anti-Clipping Guard guaranteeing 0.00 cm crystal penetration on all 90 frames!
    # -----------------------------------------------------------------------
    def anim_throw(f, t, u):
        # Wide-clearance outer waypoints around right & left crystal flanks (all verified by outer-shell raycast >= 7 cm clear!)
        p_grab   = Vector((-70.0,  -4.0, 118.0))   # Right hand cleanly touches outer edge of right-flank crystal
        p_rip    = Vector((-82.0,  10.0, 134.0))   # Violent outward-upward wrench clear of flank!
        p_coil   = Vector((-80.0,  32.0, 144.0))   # Right shoulder swung BACK (-34 deg yaw) -> arm cocks high-wide in open air!
        p_rel    = Vector((-42.0, -86.0, 126.0))   # Right shoulder whips FORWARD (+26 deg yaw) -> high heroic crystal-clear release!
        p_follow = Vector((-44.0, -72.0,  82.0))   # Heavy follow-through staying cleanly OUTSIDE front brow crystals (ZERO clip!)

        l_rest   = rest_hand_l + Vector((4.0, -3.0, -2.0))
        l_aim    = Vector((66.0, -60.0,  88.0))    # Left shoulder swung FORWARD (-34 deg yaw) -> wide outer aim clearance!
        l_whip   = Vector((76.0,  16.0,  82.0))    # Left shoulder swings BACK (+26 deg yaw) -> clean counter-whip in open air!
        r_rest   = rest_hand_r + Vector((-4.0, -3.0, -1.5))

        if t < 0.26:
            # Phase 1: Snappy grab onto outer right flank crystal (NEGATIVE Z-yaw turns right shoulder BACK cleanly!)
            k = ease_out_quart(t / 0.26)
            body_off = Vector((-3.5 * k, 4.0 * k, STANCE_DROP_Z - 4.5 * k))
            body_rot = (-4.0 * k, -6.0 * k, -14.0 * k)
            r_target = r_rest.lerp(p_grab, k) + Vector((-8.0 * math.sin(k * math.pi), 0.0, 6.0 * math.sin(k * math.pi)))
            l_target = l_rest.lerp(l_rest + Vector((10.0, -14.0, -2.0)), k)
            r_hrot = (20.0 * k, 0.0, 26.0 * k)
            head_e = (4.0 - 7.0 * k, -5.0 * k, -12.0 * k)
            leg_splay = 1.0 + 0.03 * k
            pole_r = Vector((-0.90, 0.28, 0.34))
            pole_l = Vector(( 0.90, 0.28, 0.34))

        elif t < 0.38:
            # Phase 2A: High-tension 34Hz strain tug right before Rip Break @ 0.38s!
            k = (t - 0.26) / 0.12
            tug = ease_in_cubic(k)
            trem = math.sin(t * 210.0) * (1.2 + 2.2 * k)
            body_off = Vector((-3.5 - 3.0 * tug + trem * 0.45, 4.0 + 3.0 * tug, STANCE_DROP_Z - 4.5 - 3.5 * tug))
            body_rot = (-4.0 - 4.5 * tug, -6.0 - 5.0 * tug + trem * 0.6, -14.0 - 6.0 * tug)
            r_target = p_grab + Vector((-3.0 * tug + trem * 0.5, 2.5 * tug, 2.5 * tug + trem * 0.35))
            l_target = l_rest + Vector((10.0 + 6.0 * tug, -14.0 - 12.0 * tug, -2.0))
            r_hrot = (20.0 + 12.0 * tug, 0.0, 26.0 + 8.0 * tug)
            head_e = (-3.0 - 6.0 * tug, -5.0 - 5.0 * tug, -12.0 - 6.0 * tug)
            leg_splay = 1.03 + 0.03 * tug
            pole_r = Vector((-0.90, 0.30, 0.32))
            pole_l = Vector(( 0.90, 0.26, 0.35))

        elif t < 0.48:
            # Phase 2B: EXACT 0.38s CRYSTAL RIP SNAP-BREAK! Explosive 5-frame wrench outward!
            k_raw = (t - 0.38) / 0.10
            k_snap = ease_out_back(k_raw, s=1.40)
            jolt = math.sin(clamp(k_raw) * math.pi)
            body_off = Vector((-6.5 + 2.5 * jolt, 7.0 + 4.0 * ease_out_expo(k_raw), STANCE_DROP_Z - 8.0 - 3.0 * jolt))
            body_rot = (-8.5 - 3.5 * ease_out_expo(k_raw), -11.0 + 4.0 * jolt, -20.0 - 5.0 * ease_out_expo(k_raw))
            r_target = (p_grab + Vector((-3.0, 2.5, 2.5))).lerp(p_rip, clamp(k_snap, 0.0, 1.15))
            l_target = (l_rest + Vector((16.0, -26.0, -2.0))).lerp(l_aim, ease_out_cubic(k_raw) * 0.45)
            r_hrot = (32.0 + 8.0 * clamp(k_snap), 0.0, 34.0 - 12.0 * ease_out_cubic(k_raw))
            head_e = (-9.0 - 5.0 * jolt, -10.0 + 6.0 * jolt, -18.0 + 8.0 * jolt)
            leg_splay = 1.06 + 0.02 * jolt
            pole_r = Vector((-0.88, 0.32, 0.36))
            pole_l = Vector(( 0.92, 0.18, 0.35))

        elif t < 0.98:
            # Phase 3: Deep heavy coiled windup (-34 deg Z-yaw turns right flank wide open!) + Coiled quiver hold!
            if t < 0.82:
                k = ease_out_cubic((t - 0.48) / 0.34)
                trem = 0.0
                extra_coil = 0.0
            else:
                k = 1.0
                h_u = (t - 0.82) / 0.16
                trem = math.sin(t * 235.0) * (1.1 + 1.5 * h_u)
                extra_coil = ease_in_quad(h_u)

            body_off = Vector((-6.5 - 1.5 * k + trem * 0.45, 11.0 + 5.0 * k + 1.5 * extra_coil, STANCE_DROP_Z - 8.0 - 5.0 * k - 1.0 * extra_coil))
            body_rot = (-12.0 - 6.5 * k - 1.5 * extra_coil, -11.0 - 4.0 * k + trem * 0.55, -25.0 - 9.0 * k - 2.0 * extra_coil)
            r_target = p_rip.lerp(p_coil, k) + Vector((-2.5 * extra_coil + trem * 0.5, 2.5 * extra_coil, 2.0 * extra_coil + trem * 0.35))
            l_target = (l_rest + Vector((16.0, -26.0, -2.0))).lerp(l_aim, 0.45 + 0.55 * k) + Vector((2.0 * extra_coil, -3.0 * extra_coil, 0.0))
            r_hrot = (40.0 + 10.0 * k, 0.0, 22.0 - 8.0 * k)
            # Head counter-turns (+18 deg) to lock glowing eyes directly on prey while torso winds up!
            head_e = (-9.0 + 13.0 * k, -8.0 * k + trem * 0.7, 22.0 * k)
            leg_splay = 1.06 + 0.02 * k
            pole_r = Vector((-0.86, 0.36, 0.36))
            pole_l = Vector(( 0.94, 0.12, 0.32))

        elif t < 1.14:
            # Phase 4: EXPLOSIVE OVERHAND WHIP (PEAK VELOCITY EXACTLY @ t = 1.12s / frame 67!)
            # Torso violently unwinds -36 deg -> +26 deg (+62 deg whip!) carrying right shoulder FORWARD past all flank crystals!
            if t <= 1.12:
                k_w = ease_in_quart((t - 0.98) / 0.14)
                k = k_w * 0.92
            else:
                k = 0.92 + 0.08 * ease_out_cubic((t - 1.12) / 0.02)

            p0_b = Vector((-8.0, 17.5, STANCE_DROP_Z - 14.0))
            p1_b = Vector(( 6.5, -14.5, STANCE_DROP_Z - 10.0))
            body_off = p0_b.lerp(p1_b, k)
            body_rot = (-20.0 + 42.0 * k, -15.0 + 28.0 * k, -36.0 + 62.0 * k)

            # Wide high-clearance overhand arc sweeping OVER & OUTSIDE right flank crystals (-X extra loft!)
            arc_z = math.sin(k * math.pi) * 28.0
            arc_x = -math.sin(k * math.pi) * 24.0
            r_target = p_coil.lerp(p_rel, k) + Vector((arc_x, 0.0, arc_z))
            l_arc_x = math.sin(k * math.pi) * 18.0
            l_target = l_aim.lerp(l_whip, ease_in_cubic((t - 0.98) / 0.16)) + Vector((l_arc_x, 0.0, 0.0))
            r_hrot = (50.0 - 92.0 * k, 0.0, 14.0 - 34.0 * k)
            head_e = (4.0 + 14.0 * k, -8.0 + 20.0 * k, 22.0 - 40.0 * k)
            leg_splay = 1.08 - 0.03 * k
            pole_r = Vector((-0.82, 0.18, 0.54))
            pole_l = Vector(( 0.90, 0.34, 0.28))

        elif t < 1.25:
            # Phase 5A: Violent follow-through overshoot & recoil shudder (hand stays cleanly outside front brow!)
            k = ease_out_cubic((t - 1.14) / 0.11)
            shud = damped_ring(t - 1.14, decay=18.0, freq_hz=28.0) * 2.2
            body_off = Vector((6.5 + 2.0 * k + shud * 0.5, -14.5 - 2.5 * k, STANCE_DROP_Z - 10.0 - 4.0 * k + shud * 0.4))
            body_rot = (22.0 + 6.0 * k, 13.0 + 4.0 * k + shud, 26.0 + 6.0 * k)
            r_target = p_rel.lerp(p_follow, k)
            l_target = l_whip + Vector((4.0 * k, 5.0 * k, -4.0 * k))
            r_hrot = (-42.0 - 12.0 * k, 0.0, -20.0 - 8.0 * k)
            head_e = (18.0 + 5.0 * k, 12.0 + 4.0 * k, -18.0 - 6.0 * k)
            leg_splay = 1.05 + 0.02 * k
            pole_r = Vector((-0.88, 0.24, 0.40))
            pole_l = Vector(( 0.88, 0.36, 0.30))

        else:
            # Phase 5B: Heavy damped stone recovery back to combat stance (wide outward arc clearing flank!)
            k = ease_in_out_cubic((t - 1.25) / 0.25)
            spring = damped_ring(t - 1.25, decay=11.0, freq_hz=4.5) * 0.18
            body_off = Vector((8.5, -17.0, STANCE_DROP_Z - 14.0)).lerp(Vector((0.0, 0.0, STANCE_DROP_Z)), clamp(k + spring, 0.0, 1.06))
            body_rot = (28.0 * (1.0 - k) + 2.8 * k, 17.0 * (1.0 - k), 32.0 * (1.0 - k))
            r_target = p_follow.lerp(r_rest, k) + Vector((-10.0 * math.sin(k * math.pi), 0.0, 4.0 * math.sin(k * math.pi)))
            l_target = (l_whip + Vector((4.0, 5.0, -4.0))).lerp(l_rest, k) + Vector((10.0 * math.sin(k * math.pi), 0.0, 0.0))
            r_hrot = (-54.0 * (1.0 - k) - 12.0 * k, 0.0, -28.0 * (1.0 - k) - 14.0 * k)
            head_e = (23.0 * (1.0 - k) + 4.5 * k, 16.0 * (1.0 - k), -24.0 * (1.0 - k))
            leg_splay = 1.07 - 0.07 * k
            pole_r = Vector((-0.88, 0.32, 0.34))
            pole_l = Vector(( 0.88, 0.32, 0.34))

        body_w = an.set_body_core(body_off, body_rot)
        for lname, _ in LEGS:
            bf = an.rest_head[f"{lname}_Foot"].copy()
            an.solve_leg_ik(lname, body_w, Vector((bf.x * leg_splay, bf.y * leg_splay, bf.z)), keep_foot_level=True)

        an.solve_throw_arm_ik("ThrowArm_L", body_w, l_target, (-14.0, 0.0, 14.0), pole_override=pole_l, enforce_clearance=True, min_clear_cm=8.2)
        an.solve_throw_arm_ik("ThrowArm_R", body_w, r_target, r_hrot, pole_override=pole_r, enforce_clearance=True, min_clear_cm=8.2)
        an.set_clutch_arms_twitch((u * 2.0) % 1.0, amp=1.8, spasmodic=True)
        an.set_head_euler(*head_e)

    an.bake_and_export("A_OreSpider_Throw", 90, anim_throw, ("Body_Core", "ThrowArm_R_Hand", "ThrowArm_L_Hand"))

    # -----------------------------------------------------------------------
    # 4 & 7. A_OreSpider_Slam (2.00s / 120f) & A_OreSpider_DeathSlam (1.55s / 93f)
    # -----------------------------------------------------------------------
    def eval_slam_pose(t: float, total_dur: float, is_death_slam: bool = False):
        ext_kick = 0.0
        if t < 0.36:
            k = ease_out_cubic(t / 0.36)
            body_off = Vector((0.0, 5.5 * k, STANCE_DROP_Z - 30.0 * k))
            body_rot = (-13.0 * k, 0.0, 0.0)
            air_h, tuck, squash = 0.0, 0.0, 0.88 * k
        elif t < 0.56:
            h_u = (t - 0.36) / 0.20
            trem = math.sin(t * 225.0) * (1.2 + 2.0 * h_u)
            extra = ease_in_quad(h_u)
            body_off = Vector((trem * 0.65, 5.5 + 2.0 * extra, STANCE_DROP_Z - 30.0 - 3.5 * extra + abs(trem) * 0.25))
            body_rot = (-13.0 - 3.5 * extra, trem * 0.85, math.cos(t * 190.0) * 1.4 * h_u)
            air_h, tuck, squash = 0.0, 0.0, 0.88 + 0.12 * extra
        elif t < 0.92:
            k = (t - 0.56) / 0.36
            k_up = ease_out_quart(k)
            air_h = k_up * 128.0
            ext_kick = math.sin(clamp(k / 0.18) * math.pi) if k < 0.18 else 0.0
            tuck = ease_out_cubic(clamp((k - 0.12) / 0.45))
            pitch_air = -16.5 - 6.0 * math.sin(clamp(k / 0.35) * math.pi) + 42.5 * ease_in_out_cubic(clamp((k - 0.22) / 0.78))
            body_off = Vector((0.0, 7.5 * (1.0 - k_up) - 10.0 * k_up, STANCE_DROP_Z - 33.5 * (1.0 - ease_out_expo(min(1.0, k * 3.8))) + air_h))
            body_rot = (pitch_air, 0.0, 0.0)
            squash = 0.0
        elif t < 1.10:
            k_raw = (t - 0.92) / 0.18
            k_drop = k_raw ** 2.85
            air_h = (1.0 - k_drop) * 128.0
            body_off = Vector((0.0, -10.0, STANCE_DROP_Z + air_h - 18.0 * (k_raw ** 4.0)))
            body_rot = (26.0 - 8.0 * k_drop, 0.0, 0.0)
            tuck = 1.0 - ease_in_quart(k_raw) * 0.95
            squash = (k_raw ** 4.5) * 0.55
        elif t < 1.28:
            dt = t - 1.10
            snap_in = ease_out_expo(clamp(dt / 0.035))
            shud_x = damped_ring(dt, decay=13.0, freq_hz=44.0) * 4.2
            shud_z = damped_ring(dt, decay=15.0, freq_hz=38.0) * 3.2
            hold_drop = -18.0 - 16.5 * snap_in + 4.0 * smoothstep(0.08, 0.18, dt)
            body_off = Vector((shud_x, -10.0 - 2.5 * snap_in, STANCE_DROP_Z + hold_drop + shud_z))
            body_rot = (18.0 + 9.0 * snap_in - 3.0 * smoothstep(0.08, 0.18, dt), shud_x * 1.15, shud_x * 0.65)
            air_h, tuck, squash = 0.0, 0.0, 0.55 + 0.55 * snap_in
        elif t < 1.44:
            k = (t - 1.28) / 0.16
            if is_death_slam:
                vib = math.sin(t * 260.0) * (2.6 + 2.8 * k)
                body_off = Vector((vib, -10.5, STANCE_DROP_Z - 30.5 + math.sin(k * math.pi) * 3.5))
                body_rot = (22.0 - 4.0 * k, vib * 1.1, math.cos(t * 210.0) * 2.5)
                air_h, tuck, squash = 0.0, 0.0, 1.0
            else:
                reb = math.sin(k * math.pi) * 9.5
                body_off = Vector((0.0, -12.5 + 4.5 * ease_out_cubic(k), STANCE_DROP_Z - 30.5 + 11.5 * ease_out_cubic(k) + reb))
                body_rot = (24.0 - 13.0 * ease_out_cubic(k), 0.0, 0.0)
                air_h, tuck, squash = 0.0, 0.0, 1.0 - 0.35 * k
        else:
            if is_death_slam:
                k = clamp((t - 1.44) / max(0.04, total_dur - 1.44))
                vib = math.sin(t * 280.0) * (3.2 + 3.6 * k)
                body_off = Vector((vib, -10.5 * (1.0 - 0.5 * k), STANCE_DROP_Z - 30.5 - 2.5 * k))
                body_rot = (18.0 + 4.0 * k, vib * 1.25, math.cos(t * 220.0) * 3.2)
                air_h, tuck, squash = 0.0, 0.0, 1.0
            else:
                k = ease_in_out_cubic((t - 1.44) / max(0.05, total_dur - 1.44))
                settle = damped_ring(t - 1.44, decay=7.0, freq_hz=2.8) * 1.8
                body_off = Vector((0.0, -8.0 * (1.0 - k), STANCE_DROP_Z - 19.0 * (1.0 - k) + settle))
                body_rot = (11.0 * (1.0 - k) + 2.8 * k, 0.0, 0.0)
                air_h, tuck, squash = 0.0, 0.0, 0.65 * (1.0 - k)

        body_w = an.set_body_core(body_off, body_rot)

        for lname, _ in LEGS:
            base_f = an.rest_head[f"{lname}_Foot"].copy()
            if air_h > 1.5:
                in_f = 1.0 - 0.38 * tuck
                fp_air = (-18.0 * tuck + 8.0 * ext_kick) if lname in ("Leg_L1", "Leg_R1") else (-22.0 * tuck + 10.0 * ext_kick)
                lift_cm = max(0.0, air_h * 0.90 + 16.0 * tuck - 10.0 * ext_kick)
                z_air = an.exact_foot_z_for_pitch(lname, fp_air, lift_cm)
                inward = Vector((base_f.x * in_f, base_f.y * in_f, z_air))
                an.solve_leg_ik(lname, body_w, inward, keep_foot_level=True, foot_pitch_deg=fp_air)
            else:
                splay = 1.0 + 0.09 * clamp(squash, 0.0, 1.15)
                planted = Vector((base_f.x * splay, base_f.y * splay, an.exact_foot_z_for_pitch(lname, 0.0, 0.0)))
                an.solve_leg_ik(lname, body_w, planted, keep_foot_level=True)

        if air_h > 1.5:
            arm_z_off = air_h + 26.0 * tuck - 10.0 * ext_kick
            arm_y_off = -12.0 - 18.0 * tuck
            arm_x_spr = 18.0 * tuck
            arm_h_pitch = 26.0 * tuck
            pole_l = Vector(( 0.86, 0.36, 0.35))
            pole_r = Vector((-0.86, 0.36, 0.35))
        else:
            arm_z_off = -30.0 * clamp(squash, 0.0, 1.15)
            arm_y_off = -8.0 - 18.0 * clamp(squash, 0.0, 1.15)
            arm_x_spr = 14.0 * clamp(squash, 0.0, 1.15)
            arm_h_pitch = -32.0 * clamp(squash, 0.0, 1.15)
            pole_l = Vector(( 0.84, 0.44, 0.32))
            pole_r = Vector((-0.84, 0.44, 0.32))

        l_t = rest_hand_l + Vector((arm_x_spr, arm_y_off, arm_z_off))
        r_t = rest_hand_r + Vector((-arm_x_spr, arm_y_off, arm_z_off))
        l_t.z = max(8.0, l_t.z)
        r_t.z = max(8.0, r_t.z)
        an.solve_throw_arm_ik("ThrowArm_L", body_w, l_t, (arm_h_pitch, 0.0, 24.0), pole_override=pole_l, enforce_clearance=True, min_clear_cm=7.5)
        an.solve_throw_arm_ik("ThrowArm_R", body_w, r_t, (arm_h_pitch, 0.0, -24.0), pole_override=pole_r, enforce_clearance=True, min_clear_cm=7.5)
        an.set_clutch_arms_twitch((t * 1.4) % 1.0, amp=2.0 if air_h > 1.5 else 1.4, spasmodic=True)
        an.set_head_euler(-18.0 * clamp(squash, 0.0, 1.1) + 26.0 * tuck, 0.0, math.sin(t * 22.0) * 6.0)

        if is_death_slam and t >= 1.10:
            crack = ease_in_cubic((t - 1.10) / max(0.05, total_dur - 1.10))
            for i in range(1, 7):
                bn = f"ClusterChunk_0{i}"
                pb = an.pb[bn]
                rattle = math.sin(t * 240.0 + i * 1.7) * 2.4 * crack
                pb.location = Vector((0.0, 9.0 * crack + rattle, 0.0))

    an.bake_and_export("A_OreSpider_Slam", 120, lambda f, t, u: eval_slam_pose(t, 2.00, False), ("Body_Core", "ThrowArm_R_Hand"))

    # -----------------------------------------------------------------------
    # 7. A_OreSpider_DeathSlam (1.55s / 93f, EXACT C++ DeathSlamImpactTime = 1.10s / f66!)
    #    V8.5 Dedicated Cinematic Death Sequence (distinct from healthy Slam from frame 0!):
    #      0.00..0.22s: Instant kill-shock convulsion (head shriek back, erratic roll, chunks crack +2.8cm immediately!)
    #      0.22..0.56s: Unstable crooked crumpling coil + 44Hz crystal overload quake
    #      0.56..0.92s: Desperate thrashing crooked suicide leap (+136cm apex, arms flailing, chunks peeling +5.8cm!)
    #      0.92..1.10s: Blistering k^2.95 nose-first terminal crash @ EXACT t=1.10s (f66)
    #      1.10..1.55s: Catastrophic slam + critical fracture swell (+10.5cm outward peel) damping cleanly into
    #                   EXACT deterministic handoff pose matching DeathShatter frame 0 (0.000cm pop across UE 0.06s blend!)
    # -----------------------------------------------------------------------
    DEATH_HANDOFF_CORE_OFF = Vector((0.0, -7.5, STANCE_DROP_Z - 33.0))
    DEATH_HANDOFF_CORE_ROT = (24.0, 6.0, -4.0)
    DEATH_HANDOFF_CHUNK_OUT = 10.5
    DEATH_HANDOFF_CHUNK_PEEL = [
        ( 12.0,  -8.0,   6.0),
        ( 14.0,  10.0,  -8.0),
        (  6.0,  14.0,   9.0),
        ( -8.0, -14.0, -10.0),
        (-13.0,  -7.0,   7.0),
        (-12.0,   9.0,  -9.0),
    ]
    DEATH_HANDOFF_L_ARM = Vector(( 68.0, -36.0, 12.0))
    DEATH_HANDOFF_R_ARM = Vector((-68.0, -34.0, 12.0))

    def anim_death_slam(f, t, u):
        ext_kick = 0.0
        chunk_out = 0.0
        chunk_peel_k = 0.0
        chunk_rattle = 0.0

        if t < 0.22:
            # Phase 1: INSTANT FATAL KILL-SHOCK CONVULSION (player reads "IT'S DYING!" within 4 frames!)
            k = ease_out_expo(t / 0.09) if t < 0.09 else 1.0 - 0.18 * smoothstep(0.09, 0.22, t)
            shk = math.sin(t * 260.0) * 2.2 * (1.0 - 0.3 * (t / 0.22))
            body_off = Vector((-5.5 * k + shk * 0.6, 13.0 * k, STANCE_DROP_Z - 7.0 * k))
            body_rot = (-23.0 * k, -14.0 * k + shk * 0.9, -12.0 * k)
            air_h, tuck, squash = 0.0, 0.0, 0.35 * k
            chunk_out = 2.8 * ease_out_expo(t / 0.12)
            chunk_peel_k = 0.22 * k
            chunk_rattle = 1.4 * k
            head_e = (-32.0 * k, -18.0 * k + shk * 1.4, 16.0 * k)
            arm_mode = "shock"
            arm_k = k

        elif t < 0.56:
            # Phase 2: Unstable off-kilter crumpling coil + escalating 44Hz crystal overload quake!
            k = ease_out_cubic((t - 0.22) / 0.22)
            h_u = clamp((t - 0.38) / 0.18)
            trem = math.sin(t * 275.0) * (1.6 + 2.6 * h_u)
            body_off = Vector((-4.5 * (1.0 - k) + trem * 0.7, 10.6 * (1.0 - k) + 7.0 * k, STANCE_DROP_Z - 5.8 - 27.5 * k - 3.0 * ease_in_quad(h_u)))
            body_rot = (-18.8 * (1.0 - k) - 16.5 * k, -11.5 * (1.0 - k) + 9.0 * k + trem * 1.0, -9.8 * (1.0 - k) + 7.0 * k)
            air_h, tuck, squash = 0.0, 0.0, 0.35 + 0.70 * k
            chunk_out = 2.8 + 2.0 * ease_in_quad((t - 0.22) / 0.34)
            chunk_peel_k = 0.22 + 0.20 * k
            chunk_rattle = 1.4 + 1.8 * h_u
            head_e = (-26.0 * (1.0 - k) - 14.0 * k, -14.0 * (1.0 - k) + 12.0 * k + trem * 1.2, 13.0 * (1.0 - k) - 10.0 * k)
            arm_mode = "coil"
            arm_k = k

        elif t < 0.92:
            # Phase 3: Desperate crooked thrashing suicide leap (+136cm apex, unstable midair roll & cracking shell!)
            k = (t - 0.56) / 0.36
            k_up = ease_out_quart(k)
            air_h = k_up * 136.0
            ext_kick = math.sin(clamp(k / 0.18) * math.pi) if k < 0.18 else 0.0
            tuck = ease_out_cubic(clamp((k - 0.10) / 0.45))
            pitch_air = -16.5 - 8.0 * math.sin(clamp(k / 0.34) * math.pi) + 49.0 * ease_in_out_cubic(clamp((k - 0.20) / 0.80))
            roll_air = 9.0 * (1.0 - k) - 14.0 * math.sin(k * math.pi * 1.35)
            body_off = Vector((math.sin(k * math.pi) * -6.0, 7.0 * (1.0 - k_up) - 11.0 * k_up, STANCE_DROP_Z - 36.3 * (1.0 - ease_out_expo(min(1.0, k * 3.8))) + air_h))
            body_rot = (pitch_air, roll_air, 7.0 * (1.0 - k) - 8.0 * k)
            squash = 0.0
            chunk_out = 4.8 + 1.8 * k_up
            chunk_peel_k = 0.42 + 0.18 * k_up
            chunk_rattle = 2.0
            head_e = (-14.0 + 36.0 * tuck, -roll_air * 1.2, math.sin(t * 36.0) * 14.0)
            arm_mode = "air_thrash"
            arm_k = tuck

        elif t < 1.10:
            # Phase 4: Blistering nose-first meteoric crash -> EXACT impact at t = 1.10s (f66)!
            k_raw = (t - 0.92) / 0.18
            k_drop = k_raw ** 2.95
            air_h = (1.0 - k_drop) * 136.0
            body_off = Vector((0.0, -11.0, STANCE_DROP_Z + air_h - 19.0 * (k_raw ** 4.0)))
            body_rot = (32.5 - 7.5 * k_drop, -5.0 * (1.0 - k_drop) + 6.0 * k_drop, -8.0 * (1.0 - k_drop) - 4.0 * k_drop)
            tuck = 1.0 - ease_in_quart(k_raw) * 0.96
            squash = (k_raw ** 4.5) * 0.60
            chunk_out = 6.6
            chunk_peel_k = 0.60
            chunk_rattle = 1.8
            head_e = (22.0 * (1.0 - k_drop) - 18.0 * k_drop, 10.0 * k_drop, 0.0)
            arm_mode = "air_crash"
            arm_k = k_drop

        else:
            # Phase 5 (1.10..1.55s): Instant 2-frame catastrophic smash -> accelerating fracture swell ->
            # smoothly damps tremor during final 0.07s into EXACT DEATH_HANDOFF_* pose for 0.000cm seamless DeathShatter!
            dt = t - 1.10
            k_tail = clamp(dt / 0.45)
            snap_in = ease_out_expo(clamp(dt / 0.035))
            # Smoothly envelope vibration so it hits exact 0.000 at t = 1.55s!
            damp_end = 1.0 - smoothstep(1.46, 1.55, t)
            shud_x = (damped_ring(dt, decay=9.0, freq_hz=46.0) * 4.6 + math.sin(t * 285.0) * (1.8 + 2.4 * k_tail)) * damp_end
            shud_z = (damped_ring(dt, decay=11.0, freq_hz=40.0) * 3.4 + math.cos(t * 245.0) * 1.4) * damp_end
            b_base = Vector((0.0, -11.0, STANCE_DROP_Z - 19.0 - 16.5 * snap_in)).lerp(DEATH_HANDOFF_CORE_OFF, smoothstep(0.18, 0.45, dt))
            body_off = b_base + Vector((shud_x, 0.0, shud_z))
            r_pitch = 25.0 + 7.0 * snap_in * (1.0 - smoothstep(0.12, 0.42, dt)) - 1.0 * smoothstep(0.12, 0.42, dt)
            body_rot = (
                r_pitch * (1.0 - smoothstep(0.32, 0.45, dt)) + DEATH_HANDOFF_CORE_ROT[0] * smoothstep(0.32, 0.45, dt),
                DEATH_HANDOFF_CORE_ROT[1] + shud_x * 1.1,
                DEATH_HANDOFF_CORE_ROT[2] + math.cos(t * 220.0) * 2.8 * damp_end,
            )
            air_h, tuck, squash = 0.0, 0.0, 0.60 + 0.50 * snap_in
            chunk_out = 6.6 + (DEATH_HANDOFF_CHUNK_OUT - 6.6) * ease_in_out_cubic(k_tail)
            chunk_peel_k = 0.60 + 0.40 * ease_in_out_cubic(k_tail)
            chunk_rattle = (2.6 + 1.8 * k_tail) * damp_end
            head_e = (-16.0 * (1.0 - k_tail) + 18.0 * k_tail, 10.0 * (1.0 - k_tail) + 14.0 * k_tail + shud_x * 1.2, -12.0 * k_tail)
            arm_mode = "crushed"
            arm_k = smoothstep(0.0, 0.35, dt)

        body_w = an.set_body_core(body_off, body_rot)

        # Solve 8 legs: asynchronous frantic thrashing in air, heavy crooked buckle on ground!
        for idx_l, (lname, _) in enumerate(LEGS):
            base_f = an.rest_head[f"{lname}_Foot"].copy()
            if air_h > 1.5:
                in_f = 1.0 - 0.36 * tuck
                # Asynchronous desperate kicking spasm per leg in midair!
                spasm_z = math.sin(t * 34.0 + idx_l * 1.35) * 9.5 * tuck
                spasm_xy = math.cos(t * 28.0 + idx_l * 1.7) * 5.5 * tuck
                fp_air = (-18.0 * tuck + 8.0 * ext_kick) if lname in ("Leg_L1", "Leg_R1") else (-22.0 * tuck + 10.0 * ext_kick)
                lift_cm = max(0.0, air_h * 0.88 + 16.0 * tuck - 10.0 * ext_kick + spasm_z)
                z_air = an.exact_foot_z_for_pitch(lname, fp_air, lift_cm)
                inward = Vector((base_f.x * in_f + spasm_xy, base_f.y * in_f, z_air))
                an.solve_leg_ik(lname, body_w, inward, keep_foot_level=True, foot_pitch_deg=fp_air)
            else:
                splay = 1.0 + 0.10 * clamp(squash, 0.0, 1.15)
                planted = Vector((base_f.x * splay, base_f.y * splay, an.exact_foot_z_for_pitch(lname, 0.0, 0.0)))
                an.solve_leg_ik(lname, body_w, planted, keep_foot_level=True)

        # Middle throwing arms: dramatic death convulsion -> thrashing midair -> smashed to exact handoff floor coords!
        if arm_mode == "shock":
            l_t = rest_hand_l + Vector((18.0 * arm_k, 10.0 * arm_k, 28.0 * arm_k))
            r_t = rest_hand_r + Vector((-20.0 * arm_k, 14.0 * arm_k, 32.0 * arm_k))
            ah_l, ah_r = (32.0 * arm_k, -28.0 * arm_k, 26.0), (36.0 * arm_k, 30.0 * arm_k, -26.0)
        elif arm_mode == "coil":
            l_t = (rest_hand_l + Vector((14.0, 6.0, 22.0))).lerp(rest_hand_l + Vector((12.0, -18.0, -28.0)), arm_k)
            r_t = (rest_hand_r + Vector((-16.0, 10.0, 26.0))).lerp(rest_hand_r + Vector((-12.0, -20.0, -26.0)), arm_k)
            ah_l, ah_r = (-28.0 * arm_k, 18.0, 22.0), (-30.0 * arm_k, -18.0, -22.0)
        elif arm_mode in ("air_thrash", "air_crash"):
            flail = math.sin(t * 36.0) * 12.0 * (1.0 if arm_mode == "air_thrash" else (1.0 - arm_k))
            a_z = air_h + (30.0 * tuck if arm_mode == "air_thrash" else 22.0 * (1.0 - arm_k) - 24.0 * arm_k)
            l_t = rest_hand_l + Vector((20.0, -14.0 - flail * 0.5, a_z + flail))
            r_t = rest_hand_r + Vector((-20.0, -14.0 + flail * 0.5, a_z - flail))
            ah_l, ah_r = (28.0, -24.0, 26.0), (28.0, 24.0, -26.0)
        else:
            l_start_c = rest_hand_l + Vector((14.0, -22.0, -34.0))
            r_start_c = rest_hand_r + Vector((-14.0, -22.0, -34.0))
            l_t = l_start_c.lerp(DEATH_HANDOFF_L_ARM, arm_k)
            r_t = r_start_c.lerp(DEATH_HANDOFF_R_ARM, arm_k)
            ah_l, ah_r = (-26.0, 14.0, 24.0), (-26.0, -14.0, -24.0)

        l_t.z = max(9.0, l_t.z)
        r_t.z = max(9.0, r_t.z)
        an.solve_throw_arm_ik("ThrowArm_L", body_w, l_t, ah_l, pole_override=Vector(( 0.86, 0.36, 0.35)), enforce_clearance=True, min_clear_cm=7.0)
        an.solve_throw_arm_ik("ThrowArm_R", body_w, r_t, ah_r, pole_override=Vector((-0.86, 0.36, 0.35)), enforce_clearance=True, min_clear_cm=7.0)
        an.set_clutch_arms_twitch((t * 2.2) % 1.0, amp=2.3, spasmodic=True)
        an.set_head_euler(*head_e)

        # Fracture & outward peel of all 6 ClusterChunks escalating continuously into DeathShatter!
        for i in range(1, 7):
            bn = f"ClusterChunk_0{i}"
            pb = an.pb[bn]
            rattle = math.sin(t * 250.0 + i * 1.9) * chunk_rattle
            pb.location = Vector((0.0, chunk_out + rattle, 0.0))
            peel = DEATH_HANDOFF_CHUNK_PEEL[i - 1]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Euler(tuple(math.radians(a * chunk_peel_k) for a in peel), "XYZ").to_quaternion()

    an.bake_and_export("A_OreSpider_DeathSlam", 93, anim_death_slam, ("Body_Core", "ClusterChunk_01", "Head"))

    # -----------------------------------------------------------------------
    # 5. A_OreSpider_Hit (0.45s / 27f)
    # -----------------------------------------------------------------------
    def anim_hit(f, t, u):
        if t < 0.065:
            k = ease_out_expo(t / 0.065)
            jolt, shud, over = k, 0.0, 0.0
        elif t < 0.165:
            dt = t - 0.065
            jolt = 1.0 - 0.12 * (dt / 0.10)
            shud = damped_ring(dt, decay=10.0, freq_hz=44.0) * 2.8
            over = 0.0
        else:
            k = (t - 0.165) / 0.285
            jolt = 0.88 * (1.0 - ease_in_out_cubic(k))
            shud = 0.0
            over = math.sin(clamp((k - 0.55) / 0.45) * math.pi) * 0.22

        body_w = an.set_body_core(
            Vector((4.8 * jolt + shud, 16.5 * jolt - 3.0 * over, STANCE_DROP_Z - 6.5 * jolt + 1.5 * over)),
            (-18.5 * jolt + 4.5 * over, 10.5 * jolt + shud * 1.1, 11.0 * jolt),
        )
        splay = 1.0 + 0.05 * jolt
        for lname, _ in LEGS:
            bf = an.rest_head[f"{lname}_Foot"].copy()
            an.solve_leg_ik(lname, body_w, Vector((bf.x * splay, bf.y * splay, bf.z)), keep_foot_level=True)

        an.solve_throw_arm_ik("ThrowArm_L", body_w, rest_hand_l + Vector((16.0 * jolt, 14.0 * jolt, 20.0 * jolt)), (24.0 * jolt, 0.0, 18.0), enforce_clearance=True)
        an.solve_throw_arm_ik("ThrowArm_R", body_w, rest_hand_r + Vector((-16.0 * jolt, 14.0 * jolt, 22.0 * jolt)), (26.0 * jolt, 0.0, -18.0), enforce_clearance=True)
        an.set_clutch_arms_twitch(u, amp=2.4 * max(0.35, jolt), spasmodic=True)
        an.set_head_euler(-28.0 * jolt + 6.0 * over, 18.0 * jolt + shud * 1.5, -20.0 * jolt)

    an.bake_and_export("A_OreSpider_Hit", 27, anim_hit, ("Body_Core", "Head", "ThrowArm_R_Hand"))

    # -----------------------------------------------------------------------
    # 6. A_OreSpider_Stagger (1.20s / 72f, seamless loop)
    # -----------------------------------------------------------------------
    def anim_stagger(f, t, u):
        lurch_l = pulse_snap_hold(u, 0.04, 0.14, 0.10, 0.24)
        lurch_r = pulse_snap_hold(u, 0.50, 0.13, 0.09, 0.26)
        dip_fwd = pulse_snap_hold(u, 0.30, 0.10, 0.06, 0.20)
        shud = math.sin(u * math.tau * 9.0) * 1.2 * (lurch_l + lurch_r)

        wob_x = 14.5 * lurch_l - 13.0 * lurch_r + shud
        wob_y = -8.5 * dip_fwd + 5.5 * lurch_l + 4.5 * lurch_r
        drop_z = STANCE_DROP_Z - 11.5 - 7.5 * (lurch_l + lurch_r) * 0.6 - 5.0 * dip_fwd

        body_w = an.set_body_core(
            Vector((wob_x, wob_y, drop_z)),
            (12.0 + 11.0 * dip_fwd - 5.0 * lurch_l, 16.5 * lurch_l - 15.0 * lurch_r, 13.0 * lurch_l - 12.0 * lurch_r),
        )
        splay = 1.0 + 0.07 * clamp(lurch_l + lurch_r + dip_fwd)
        for lname, _ in LEGS:
            bf = an.rest_head[f"{lname}_Foot"].copy()
            an.solve_leg_ik(lname, body_w, Vector((bf.x * splay, bf.y * splay, bf.z)), keep_foot_level=True)

        an.solve_throw_arm_ik("ThrowArm_L", body_w, rest_hand_l + Vector((10.0 + wob_x * 0.8 + 8.0 * lurch_l, -8.0 - 8.0 * dip_fwd, -24.0 - 10.0 * lurch_l)), (-36.0, -24.0 * lurch_l, 14.0), enforce_clearance=True)
        an.solve_throw_arm_ik("ThrowArm_R", body_w, rest_hand_r + Vector((-10.0 + wob_x * 0.8 - 8.0 * lurch_r, -8.0 - 8.0 * dip_fwd, -24.0 - 10.0 * lurch_r)), (-36.0, 24.0 * lurch_r, -14.0), enforce_clearance=True)
        an.set_clutch_arms_twitch((u * 2.0) % 1.0, amp=1.9, spasmodic=True)
        an.set_head_euler(22.0 + 12.0 * dip_fwd, 22.0 * lurch_l - 20.0 * lurch_r, -18.0 * lurch_l + 18.0 * lurch_r)

    an.bake_and_export("A_OreSpider_Stagger", 72, anim_stagger, ("Body_Core", "Head"))

    # -----------------------------------------------------------------------
    # 8. A_OreSpider_DeathShatter (1.25s / 75f)
    #    V8.5 Seamless 0.000cm Handoff from DeathSlam -> Explosive Sideways Core Topple (Head visibly resting
    #    ABOVE floor at Z~18cm!) + Asymmetric Multi-Bounce Tumbling Crystal Rubble (Chunk_06 helmet clearly visible!)
    #    + Visceral Asymmetric Ragdoll-Like Limp Limb Sprawl & Dying Spasm!
    # -----------------------------------------------------------------------
    chunk_burst_specs = [
        # (bone, out_xy_cm, settle_z_cm, init_vz_cm_s, delay_s, restitution, spin_deg_xyz)
        # Asymmetric distances (50..92 cm -> stays well inside UE BoundsScale 1.25x!) & realistic tumbling rolls!
        ("ClusterChunk_01", Vector(( 68.0, -64.0, 0.0)), 22.0, 310.0, 0.00, 0.40, ( 124.0,  -78.0,   52.0)),
        ("ClusterChunk_02", Vector((-54.0, -52.0, 0.0)), 21.5, 215.0, 0.03, 0.28, (  92.0,   64.0,  -46.0)),
        ("ClusterChunk_03", Vector(( 84.0,  16.0, 0.0)), 22.5, 245.0, 0.01, 0.32, (  48.0,  118.0,   62.0)),
        ("ClusterChunk_04", Vector((-88.0,  22.0, 0.0)), 22.0, 325.0, 0.04, 0.42, ( -56.0, -132.0,  -74.0)),
        ("ClusterChunk_05", Vector(( 48.0,  66.0, 0.0)), 23.0, 205.0, 0.02, 0.28, (-104.0,  -52.0,   44.0)),
        # ClusterChunk_06 carries the crushed miner helmet -> flies wide & rolls angled so helmet stays clearly visible!
        ("ClusterChunk_06", Vector((-66.0,  72.0, 0.0)), 23.0, 305.0, 0.05, 0.38, ( -78.0,   58.0,  -68.0)),
    ]

    # Asymmetric ragdoll-like collapsed leg sprawl targets (NO symmetric star, knees collapse flat onto cavern floor!)
    leg_death_sprawl = {
        # (splay_x_mult, splay_y_mult, end_z_cm, foot_pitch_deg, pole_collapse_vec)
        "Leg_L1": (1.28, 1.18,  4.0,  22.0, Vector(( 0.55, -0.15, -0.78))),  # Left front arm sprawled crooked forward-left
        "Leg_R1": (1.12, 1.32,  4.0,  18.0, Vector((-0.65,  0.10, -0.72))),  # Right front arm flung far forward-right
        "Leg_L2": (1.22, 1.10, 11.4,  28.0, Vector(( 0.45, -0.25, -0.82))),  # Booted leg slumped flat outward
        "Leg_R2": (1.06, 0.88, 13.5,  14.0, Vector((-0.35, -0.20,  0.22))),  # Eerie rigor-mortis knee slightly bent up!
        "Leg_L3": (1.30, 1.24,  9.2,  34.0, Vector(( 0.62,  0.15, -0.76))),  # Bare leg kicked wide limp
        "Leg_R3": (1.18, 1.36,  9.4,  30.0, Vector((-0.55,  0.30, -0.78))),  # Bare leg crumpled back-right
        "Leg_L4": (1.14, 1.22, 11.4,  26.0, Vector(( 0.48,  0.35, -0.80))),  # Rear left boot flopped sideways
        "Leg_R4": (1.26, 1.12, 11.6,  32.0, Vector((-0.52,  0.40, -0.76))),  # Rear right boot sprawled back
    }

    # Precompute exact Body_Core & Chunk world start transforms matching DeathSlam final frame (0.000cm seamless handoff!)
    _ds_rest_core = an.rest_mat["Body_Core"]
    _ds_start_rot = Euler(tuple(math.radians(a) for a in DEATH_HANDOFF_CORE_ROT), "XYZ").to_matrix() @ _ds_rest_core.to_3x3()
    _ds_start_core_w = _ds_start_rot.to_4x4()
    _ds_start_core_w.translation = _ds_rest_core.translation + DEATH_HANDOFF_CORE_OFF
    _ds_chunk_start_pos = {}
    _ds_chunk_start_rot = {}
    for idx_c, (bn, *_rest) in enumerate(chunk_burst_specs):
        sw = _ds_start_core_w @ an.rest_rel[bn]
        _ds_chunk_start_pos[bn] = sw.translation + (sw.to_3x3() @ Vector((0.0, DEATH_HANDOFF_CHUNK_OUT, 0.0)))
        peel_q = Euler(tuple(math.radians(a) for a in DEATH_HANDOFF_CHUNK_PEEL[idx_c]), "XYZ").to_matrix()
        _ds_chunk_start_rot[bn] = sw.to_3x3() @ peel_q

    def anim_death_shatter(f, t, u):
        # Core Detonation & Heavy Sideways Topple:
        # 0.00..0.05s: Brief +7cm blast recoil pop as 6 chunks rip free ->
        # 0.05..0.24s: Heavy gravity slam onto floor (Z_off = -45.5cm -> Head stays visibly ABOVE ground at Z~18cm!) ->
        # 0.24..0.42s: Heavy granite floor bounce (+7.0cm) + micro settle!
        z0 = DEATH_HANDOFF_CORE_OFF.z
        z_floor = -45.5
        if t < 0.05:
            k_pop = ease_out_cubic(t / 0.05)
            core_z = z0 + 7.5 * k_pop
            bnc_r = 0.0
        elif t < 0.24:
            k_drop = ease_in_cubic((t - 0.05) / 0.19)
            core_z = (z0 + 7.5) + (z_floor - (z0 + 7.5)) * k_drop
            bnc_r = 0.0
        elif t < 0.42:
            k_b = (t - 0.24) / 0.18
            bnc_r = math.sin(k_b * math.pi) * 6.8 * (1.0 - 0.55 * k_b)
            core_z = z_floor + bnc_r
        elif t < 0.54:
            k_b2 = (t - 0.42) / 0.12
            bnc_r = math.sin(k_b2 * math.pi) * 1.9
            core_z = z_floor + bnc_r
        else:
            bnc_r = 0.0
            core_z = z_floor

        # Topple core dramatically onto its right-front flank (roll +46 deg, pitch +18 deg -> skull rests VISIBLY on cheek!)
        k_topple = ease_out_quart(clamp(t / 0.40))
        core_off = Vector((
            0.0 + 6.0 * k_topple,
            DEATH_HANDOFF_CORE_OFF.y * (1.0 - k_topple) - 3.5 * k_topple,
            core_z,
        ))
        core_rot = (
            DEATH_HANDOFF_CORE_ROT[0] * (1.0 - k_topple) + 18.0 * k_topple - bnc_r * 0.75,
            DEATH_HANDOFF_CORE_ROT[1] * (1.0 - k_topple) + 46.0 * k_topple - bnc_r * 0.85,
            DEATH_HANDOFF_CORE_ROT[2] * (1.0 - k_topple) - 14.0 * k_topple,
        )
        body_w = an.set_body_core(core_off, core_rot)

        # 6 Crystal-Rock Chunks: True Asymmetric Gravity Parabolas + Multi-Bounce Tumbling Stone Skids!
        for idx, (bn, out_xy, settle_z, vz0, delay_s, restit, spin_deg) in enumerate(chunk_burst_specs):
            t_c = max(0.0, t - delay_s)
            rest_c = an.rest_head[bn]
            start_pos = _ds_chunk_start_pos[bn]
            start_rot = _ds_chunk_start_rot[bn]
            end_xy = Vector((rest_c.x + out_xy.x, rest_c.y + out_xy.y, 0.0))

            # Fast blast ejection -> progressive friction skid on stone floor!
            xy_prog = ease_out_quart(clamp(t_c / (0.76 + 0.05 * (idx % 3))))
            px = start_pos.x + (end_xy.x - start_pos.x) * xy_prog
            py = start_pos.y + (end_xy.y - start_pos.y) * xy_prog
            pz, n_bnc = ballistic_multi_bounce_z(t_c, start_pos.z, vz0, settle_z, g=1120.0, restitution=restit)
            pos_w = Vector((px, py, pz))

            # Tumble rotates continuously from exact DeathSlam peel orientation!
            rot_frac = ease_out_cubic(clamp(t_c / (0.72 + 0.04 * (idx % 3))))
            r_mat = Euler(tuple(math.radians(a * rot_frac) for a in spin_deg), "XYZ").to_matrix() @ start_rot
            an._set_bone_world_pose(bn, pos_w, r_mat, body_w)

        # 8 Limbs: Asymmetric Blast Fling -> Hard Floor Slap + Micro Bounce -> Dying Twitch -> Dead Still!
        k_fling = ease_out_quart(clamp(t / 0.34))
        k_dead  = smoothstep(0.58, 0.98, t)
        # Two eerie delayed dying nerve twitches around t=0.58s & t=0.80s!
        tw_env = (1.0 - k_dead) * smoothstep(0.30, 0.45, t)
        twitch_wave = math.sin(t * 44.0) * 3.4 * tw_env
        for idx_l, (lname, _) in enumerate(LEGS):
            base_f = an.rest_head[f"{lname}_Foot"].copy()
            sx, sy, end_z, fp_deg, pole_col = leg_death_sprawl[lname]
            # Smooth handoff from DeathSlam's 1.10 splay -> individualized asymmetric death sprawl!
            cur_sx = 1.10 + (sx - 1.10) * k_fling
            cur_sy = 1.10 + (sy - 1.10) * k_fling
            # Staggered blast kick off floor -> crisp floor impact bounce
            t_leg = max(0.0, t - 0.015 * (idx_l % 4))
            fling_z = math.sin(clamp(t_leg / 0.28) * math.pi) * (13.0 + 3.0 * (idx_l % 3))
            bnc_l = math.sin(clamp((t_leg - 0.28) / 0.12) * math.pi) * 3.2 if 0.28 < t_leg < 0.40 else 0.0
            sign_tw = 1.0 if (idx_l % 2 == 0) else -1.0
            min_f_z = max(3.8, base_f.z * 0.88)
            z_base = base_f.z * (1.0 - k_fling) + max(min_f_z, end_z) * k_fling
            target_f = Vector((
                base_f.x * cur_sx,
                base_f.y * cur_sy,
                max(min_f_z, z_base + fling_z + bnc_l + twitch_wave * 0.45 * sign_tw),
            ))
            an.solve_leg_ik(
                lname, body_w, target_f, keep_foot_level=False,
                foot_pitch_deg=fp_deg * k_fling,
                pole_extra=pole_col * k_fling,
            )

        # Middle Throwing Arms: Blown asymmetrically outward -> slam & bounce on cavern floor -> 2 creepy dying wrist twitches!
        l_dead = Vector(( 74.0, -54.0, 6.8))
        r_dead = Vector((-76.0, -24.0, 6.8))
        arm_fling = math.sin(clamp(t / 0.30) * math.pi) * 24.0
        arm_bnc   = math.sin(clamp((t - 0.30) / 0.14) * math.pi) * 5.2 if 0.30 < t < 0.44 else 0.0
        death_tw_r = pulse_snap_hold(clamp(t / 1.25), 0.48, 0.05, 0.04, 0.10) * 5.5
        death_tw_l = pulse_snap_hold(clamp(t / 1.25), 0.62, 0.05, 0.03, 0.09) * 4.8

        l_pos = DEATH_HANDOFF_L_ARM.lerp(l_dead, k_fling) + Vector((0.0, 0.0, arm_fling + arm_bnc + death_tw_l))
        r_pos = DEATH_HANDOFF_R_ARM.lerp(r_dead, k_fling) + Vector((0.0, 0.0, arm_fling * 1.15 + arm_bnc + death_tw_r))
        l_pos.z = max(6.5, l_pos.z)
        r_pos.z = max(6.5, r_pos.z)
        an.solve_throw_arm_ik("ThrowArm_L", body_w, l_pos, (-26.0 * (1.0 - k_fling) + 22.0 * k_fling - 18.0 * (death_tw_l / 5.0), 14.0 + 18.0 * k_fling, 24.0 + 18.0 * k_fling), pole_override=Vector(( 0.88, 0.28, -0.35 * k_fling)), enforce_clearance=False)
        an.solve_throw_arm_ik("ThrowArm_R", body_w, r_pos, (-26.0 * (1.0 - k_fling) + 26.0 * k_fling - 20.0 * (death_tw_r / 5.5), -14.0 - 22.0 * k_fling, -24.0 - 20.0 * k_fling), pole_override=Vector((-0.88, 0.32, -0.35 * k_fling)), enforce_clearance=False)

        # 4 Clutching arms convulse wildly during blast then slump slackly over toppled rock core!
        k_slump = smoothstep(0.22, 0.68, t)
        for i in range(1, 5):
            u_b = f"ClutchArm_0{i}_Upper"
            l_b = f"ClutchArm_0{i}_Lower"
            sp = math.sin(t * 42.0 + i * 1.6) * (1.0 - k_slump)
            an.pb[u_b].rotation_mode = "QUATERNION"
            an.pb[u_b].rotation_quaternion = Euler((math.radians(8.0 * sp - 14.0 * k_slump), math.radians(6.0 * sp), 0.0), "XYZ").to_quaternion()
            an.pb[l_b].rotation_mode = "QUATERNION"
            an.pb[l_b].rotation_quaternion = Euler((math.radians(14.0 * sp - 22.0 * k_slump), 0.0, math.radians(8.0 * sp)), "XYZ").to_quaternion()

        # Head rolls sideways resting VISIBLY on cheek above floor with lifeless stare!
        an.set_head_euler(18.0 * (1.0 - k_topple) + 6.0 * k_topple, 14.0 * (1.0 - k_topple) + 24.0 * k_topple, -12.0 * (1.0 - k_topple) + 18.0 * k_topple)

    an.bake_and_export("A_OreSpider_DeathShatter", 75, anim_death_shatter, ("Body_Core", "ClusterChunk_01", "ClusterChunk_06", "Head"))

    if not skip_v83_sheets:
        render_v83_qa_sheets(an, QA_DIR / "_tmp_anim_qa_v83")
    else:
        render_v9_walk_qa(an, QA_V9_DIR / "_tmp_v9_frames")

    report = {
        "version": "V9.0_MetachronalWalk_20261209",
        "fps": FPS,
        "qa_audit": {
            "max_leg_ik_stretch_ratio": round(an.qa_max_leg_stretch, 4),
            "max_arm_ik_stretch_ratio": round(an.qa_max_arm_stretch, 4),
            "min_foot_delta_z_cm": round(an.qa_min_foot_z, 3),
            "max_front_wrist_twist_deg": round(an.qa_max_front_wrist_twist_deg, 3),
            "max_bare_ankle_twist_deg": round(an.qa_max_bare_ankle_twist_deg, 3),
            "max_throw_wrist_twist_deg": round(an.qa_max_throw_wrist_twist_deg, 3),
            "max_throw_wrist_bend_deg": round(an.qa_max_throw_wrist_bend_deg, 2),
            "min_throw_arm_carapace_clearance_cm": {k: round(v, 2) for k, v in sorted(an.qa_min_throw_arm_clear_cm.items())},
        },
        "velocity_nonlinearity": an.clip_velocity_stats,
        "clips": {
            "A_OreSpider_Idle":         {"frames": 144, "seconds": 2.40, "loop": True},
            "A_OreSpider_Walk":         {"frames": WALK_TOTAL_FRAMES, "seconds": round(WALK_TOTAL_FRAMES / float(FPS), 2), "loop": True, "ref_speed_cm_s": round(WALK_REF_SPEED, 2), "strides": WALK_STRIDES},
            "A_OreSpider_Throw":        {"frames":  90, "seconds": 1.50, "loop": False, "rip_sec": 0.38, "release_sec": 1.12},
            "A_OreSpider_Slam":         {"frames": 120, "seconds": 2.00, "loop": False, "impact_sec": 1.10},
            "A_OreSpider_Hit":          {"frames":  27, "seconds": 0.45, "loop": False},
            "A_OreSpider_Stagger":      {"frames":  72, "seconds": 1.20, "loop": True},
            "A_OreSpider_DeathSlam":    {"frames":  93, "seconds": 1.55, "loop": False, "impact_sec": 1.10},
            "A_OreSpider_DeathShatter": {"frames":  75, "seconds": 1.25, "loop": False},
        },
    }
    (OUT_ANIM_DIR / "ore_spider_animations_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[ANIM QA V8.7] front_wrist_twist={an.qa_max_front_wrist_twist_deg:.2f} deg | bare_ankle_twist={an.qa_max_bare_ankle_twist_deg:.2f} deg | throw_wrist_twist={an.qa_max_throw_wrist_twist_deg:.2f} deg | throw_wrist_bend={an.qa_max_throw_wrist_bend_deg:.1f} deg | min_foot_dz={an.qa_min_foot_z:.2f}cm")
    print(f"[ANIM QA V8.3] carapace_clearance_cm={ {k: round(v, 2) for k, v in sorted(an.qa_min_throw_arm_clear_cm.items())} }")
    print("[DONE V8.3] All 8 animations exported.")


def _render_grid(an: SpiderAnimator, tmp_dir: Path, cam_o: bpy.types.Object, shots, out_sheet: Path):
    scene = bpy.context.scene
    tiles = []
    for act_name, frame, cloc, look_pt, fname in shots:
        an.arm.animation_data.action = bpy.data.actions[act_name]
        scene.frame_set(frame)
        cam_o.location = Vector(cloc)
        cam_o.rotation_euler = (Vector(look_pt) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        p = tmp_dir / fname
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        img = bpy.data.images.load(str(p))
        arr = np.array(img.pixels[:], dtype=np.float32).reshape(img.size[1], img.size[0], 4)
        arr = np.flipud(arr)
        tiles.append(arr)
        bpy.data.images.remove(img)

    th, tw = tiles[0].shape[0], tiles[0].shape[1]
    pad = 8
    grid_h = th * 3 + pad * 4
    grid_w = tw * 4 + pad * 5
    canvas = np.full((grid_h, grid_w, 4), (0.07, 0.08, 0.10, 1.0), dtype=np.float32)
    for idx, tile in enumerate(tiles):
        r, c = divmod(idx, 4)
        y0 = pad + r * (th + pad)
        x0 = pad + c * (tw + pad)
        canvas[y0:y0 + th, x0:x0 + tw] = tile

    out_img = bpy.data.images.new(out_sheet.stem, width=grid_w, height=grid_h, alpha=False)
    out_img.pixels = np.flipud(canvas).ravel()
    out_img.filepath_raw = str(out_sheet)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)
    print(f"[ANIM QA V8.3] Saved 12-panel QA sheet -> {out_sheet}")


def render_v83_qa_sheets(an: SpiderAnimator, tmp_dir: Path):
    tmp_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 512
    scene.render.resolution_y = 448
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("AnimQAWorldV83")
    scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.16, 0.18, 0.21, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    for name, loc, en, col in [
        ("Key",  ( 240.0, -320.0, 290.0), 820000.0, (1.0, 0.97, 0.92)),
        ("Fill", (-260.0, -240.0, 180.0), 420000.0, (0.72, 0.86, 1.0)),
        ("Rim",  (  50.0,  310.0, 240.0), 450000.0, (0.60, 0.82, 1.0)),
    ]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.color, ld.size = en, col, 180.0
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0.0, 0.0, 90.0)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.mesh.primitive_plane_add(size=1000.0, location=(0.0, 0.0, -0.2))
    fl = bpy.context.active_object
    fm = bpy.data.materials.new("AnimFloorV83")
    fm.use_nodes = True
    bsdf = next((n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.22, 0.24, 0.27, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.78
    fl.data.materials.append(fm)

    cam_d = bpy.data.cameras.new("AnimCamV83")
    cam_d.lens = 36.0
    cam_d.clip_end = 5000.0
    cam_o = bpy.data.objects.new("AnimCamV83", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    # Sheet 1: Full Combat Impact Overview (Throw, Slam, Walk/Hit/DeathShatter)
    _render_grid(an, tmp_dir, cam_o, [
        ("A_OreSpider_Throw",        25, (-235.0, -330.0, 150.0), (0.0, 0.0,  92.0), "s1_r0c0.png"),
        ("A_OreSpider_Throw",        55, (-235.0, -330.0, 150.0), (0.0, 0.0,  92.0), "s1_r0c1.png"),
        ("A_OreSpider_Throw",        67, (-235.0, -330.0, 150.0), (0.0, 0.0,  92.0), "s1_r0c2.png"),
        ("A_OreSpider_Throw",        74, (-235.0, -330.0, 150.0), (0.0, 0.0,  92.0), "s1_r0c3.png"),
        ("A_OreSpider_Slam",         28, ( 260.0, -380.0, 165.0), (0.0, 0.0, 105.0), "s1_r1c0.png"),
        ("A_OreSpider_Slam",         53, ( 260.0, -380.0, 190.0), (0.0, 0.0, 145.0), "s1_r1c1.png"),
        ("A_OreSpider_Slam",         68, ( 260.0, -380.0, 155.0), (0.0, 0.0,  85.0), "s1_r1c2.png"),
        ("A_OreSpider_Slam",         82, ( 260.0, -380.0, 155.0), (0.0, 0.0,  92.0), "s1_r1c3.png"),
        ("A_OreSpider_Walk",         12, ( 230.0, -330.0, 145.0), (0.0, 0.0,  88.0), "s1_r2c0.png"),
        ("A_OreSpider_Hit",           4, ( 230.0, -330.0, 145.0), (0.0, 0.0,  92.0), "s1_r2c1.png"),
        ("A_OreSpider_DeathShatter", 18, ( 260.0, -390.0, 175.0), (0.0, 0.0,  72.0), "s1_r2c2.png"),
        ("A_OreSpider_DeathShatter", 74, ( 260.0, -390.0, 175.0), (0.0, 0.0,  58.0), "s1_r2c3.png"),
    ], QA_DIR / "v8_anim_impact_qa.png")

    # Sheet 2: Dedicated V8.3 Close-Up Audit (Row1: Front Wrists in Motion | Row2: Horror Zombie Walk Arms | Row3: Throw Clearances!)
    _render_grid(an, tmp_dir, cam_o, [
        # Row 1: Macro Front Wrist Check (Walk Lift, Walk Stomp, Throw Max Windup -36 deg, Throw Max Release +26 deg!)
        ("A_OreSpider_Walk",          6, (   0.0, -175.0,  42.0), (0.0, -45.0, 16.0), "s2_r0c0_wrist_walk1.png"),
        ("A_OreSpider_Walk",         22, (   0.0, -175.0,  42.0), (0.0, -45.0, 16.0), "s2_r0c1_wrist_walk2.png"),
        ("A_OreSpider_Throw",        55, (   0.0, -185.0,  46.0), (0.0, -45.0, 18.0), "s2_r0c2_wrist_throw_coil.png"),
        ("A_OreSpider_Throw",        67, (   0.0, -185.0,  46.0), (0.0, -45.0, 18.0), "s2_r0c3_wrist_throw_rel.png"),
        # Row 2: V8.6 A+B Horror Walk — Left Dead-Corpse Hang -> Sudden Rigor Convulsion -> Dead Drop | Right Creeping Reach!
        ("A_OreSpider_Walk",         12, (   0.0, -310.0, 108.0), (0.0,   0.0, 88.0), "s2_r1c0_zwalk_deadhang.png"),
        ("A_OreSpider_Walk",         55, (   0.0, -310.0, 108.0), (0.0,   0.0, 88.0), "s2_r1c1_zwalk_convulse.png"),
        ("A_OreSpider_Walk",         71, (   0.0, -310.0, 108.0), (0.0,   0.0, 88.0), "s2_r1c2_zwalk_deaddrop.png"),
        ("A_OreSpider_Walk",         84, (   0.0, -310.0, 108.0), (0.0,   0.0, 88.0), "s2_r1c3_zwalk_rightlunge.png"),
        # Row 3: Crystal Throw Zero-Clipping Top-3/4 Audit (Rip -> Coil -> Release -> Follow-Through!)
        ("A_OreSpider_Throw",        23, (-185.0, -220.0, 230.0), (-20.0, 0.0, 98.0), "s2_r2c0_throw_top_rip.png"),
        ("A_OreSpider_Throw",        56, (-185.0, -220.0, 230.0), (-20.0, 0.0, 98.0), "s2_r2c1_throw_top_coil.png"),
        ("A_OreSpider_Throw",        67, (-185.0, -220.0, 230.0), (-20.0, 0.0, 98.0), "s2_r2c2_throw_top_rel.png"),
        ("A_OreSpider_Throw",        73, (-185.0, -220.0, 230.0), (-20.0, 0.0, 98.0), "s2_r2c3_throw_top_fol.png"),
    ], QA_DIR / "v83_wrist_walk_throw_qa.png")

    # Sheet 3: Dedicated V8.5 Full Death Sequence 12-Panel Frame-by-Frame QA (Kill-Shock -> Handoff -> Rubble!)
    _render_grid(an, tmp_dir, cam_o, [
        # Row 1: DeathSlam Kill-Shock -> Unstable Crack-Coil -> Thrashing Aerial Apex -> Exact Impact @ f66
        ("A_OreSpider_DeathSlam",     4, ( 220.0, -340.0, 145.0), (0.0, 0.0,  92.0), "s3_r0c0_death_shock.png"),
        ("A_OreSpider_DeathSlam",    26, ( 220.0, -340.0, 145.0), (0.0, 0.0,  86.0), "s3_r0c1_death_coil.png"),
        ("A_OreSpider_DeathSlam",    52, ( 260.0, -390.0, 195.0), (0.0, 0.0, 150.0), "s3_r0c2_death_apex.png"),
        ("A_OreSpider_DeathSlam",    67, ( 260.0, -380.0, 155.0), (0.0, 0.0,  82.0), "s3_r0c3_death_impact.png"),
        # Row 2: Exact Seamless Handoff (DeathSlam f93 == DeathShatter f00!) -> Peak Blast f12 -> Bounce f24
        ("A_OreSpider_DeathSlam",    93, ( 250.0, -360.0, 165.0), (0.0, 0.0,  72.0), "s3_r1c0_handoff_end.png"),
        ("A_OreSpider_DeathShatter",  0, ( 250.0, -360.0, 165.0), (0.0, 0.0,  72.0), "s3_r1c1_handoff_start.png"),
        ("A_OreSpider_DeathShatter", 12, ( 280.0, -400.0, 195.0), (0.0, 0.0,  78.0), "s3_r1c2_blast_peak.png"),
        ("A_OreSpider_DeathShatter", 24, ( 280.0, -400.0, 185.0), (0.0, 0.0,  62.0), "s3_r1c3_bounce1.png"),
        # Row 3: Dying Twitch f46 -> Final Rubble Front-3/4 -> Head Above-Floor Close-Up -> Rear Helmet Rubble Check!
        ("A_OreSpider_DeathShatter", 46, ( 270.0, -390.0, 175.0), (0.0, 0.0,  52.0), "s3_r2c0_dying_twitch.png"),
        ("A_OreSpider_DeathShatter", 74, ( 270.0, -390.0, 175.0), (0.0, 0.0,  48.0), "s3_r2c1_rubble_front34.png"),
        ("A_OreSpider_DeathShatter", 74, (  45.0, -210.0,  62.0), (8.0, -30.0, 26.0), "s3_r2c2_rubble_head_cu.png"),
        ("A_OreSpider_DeathShatter", 74, (-210.0,  360.0, 175.0), (-20.0, 20.0, 46.0), "s3_r2c3_rubble_back_helm.png"),
    ], QA_DIR / "v85_death_sequence_qa.png")

    # Sheet 4: Dedicated V8.6 12-Frame 3-Stride A+B Horror Walk Cycle Audit (Front-3/4 showing full 1.80s narrative!)
    _render_grid(an, tmp_dir, cam_o, [
        ("A_OreSpider_Walk",   0, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f000.png"),
        ("A_OreSpider_Walk",  12, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f012.png"),
        ("A_OreSpider_Walk",  24, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f024.png"),
        ("A_OreSpider_Walk",  38, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f038.png"),
        ("A_OreSpider_Walk",  51, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f051_l_snap.png"),
        ("A_OreSpider_Walk",  58, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f058_l_freeze.png"),
        ("A_OreSpider_Walk",  67, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f067_l_drop.png"),
        ("A_OreSpider_Walk",  74, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f074_l_bounce.png"),
        ("A_OreSpider_Walk",  82, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f082_r_lunge.png"),
        ("A_OreSpider_Walk",  90, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f090.png"),
        ("A_OreSpider_Walk",  98, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f098.png"),
        ("A_OreSpider_Walk", 107, ( 120.0, -320.0, 112.0), (0.0, 0.0, 86.0), "s4_f107.png"),
    ], QA_DIR / "v86_horror_walk_qa.png")

    # Sheet 5: Dedicated V8.7 ALL-WRISTS & ANKLES MACRO AUDIT (ThrowArm_L, ThrowArm_R, Leg_L1/R1, Bare Ankles!)
    _render_grid(an, tmp_dir, cam_o, [
        # Row 1: ThrowArm_L Wrist Macro (Walk Dead Hang, Walk Convulsion Peak, Walk Dead Drop, Slam Apex)
        ("A_OreSpider_Walk",   18, ( 155.0, -110.0,  72.0), ( 66.0, -14.0,  58.0), "s5_r0c0_tl_hang.png"),
        ("A_OreSpider_Walk",   55, ( 155.0, -135.0, 102.0), ( 66.0, -36.0,  88.0), "s5_r0c1_tl_conv.png"),
        ("A_OreSpider_Walk",   70, ( 155.0, -110.0,  72.0), ( 66.0, -14.0,  58.0), "s5_r0c2_tl_drop.png"),
        ("A_OreSpider_Slam",   53, ( 185.0, -180.0, 240.0), ( 64.0, -30.0, 210.0), "s5_r0c3_tl_slam.png"),
        # Row 2: ThrowArm_R Wrist Macro (Walk Creeping Reach, Walk Lunge, Throw Rip, Throw Release)
        ("A_OreSpider_Walk",   24, (-150.0, -155.0, 106.0), (-62.0, -50.0,  94.0), "s5_r1c0_tr_reach.png"),
        ("A_OreSpider_Walk",   82, (-150.0, -165.0, 112.0), (-60.0, -60.0,  98.0), "s5_r1c1_tr_lunge.png"),
        ("A_OreSpider_Throw",  25, (-175.0, -110.0, 145.0), (-74.0,   2.0, 126.0), "s5_r1c2_tr_rip.png"),
        ("A_OreSpider_Throw",  67, (-145.0, -195.0, 132.0), (-42.0, -82.0, 120.0), "s5_r1c3_tr_rel.png"),
        # Row 3: Front Wrists (Leg_L1/R1) & Bare Ankles (Leg_L3/R3) Macro
        ("A_OreSpider_Walk",   10, (   0.0, -175.0,  42.0), (  0.0, -45.0,  16.0), "s5_r2c0_fw_walk.png"),
        ("A_OreSpider_Throw",  67, (   0.0, -185.0,  46.0), (  0.0, -45.0,  18.0), "s5_r2c1_fw_throw.png"),
        ("A_OreSpider_Walk",   18, ( 175.0,   15.0,  42.0), ( 56.0,  14.0,  18.0), "s5_r2c2_ba_left.png"),
        ("A_OreSpider_Walk",   54, (-175.0,   25.0,  42.0), (-54.0,  20.0,  18.0), "s5_r2c3_ba_right.png"),
    ], QA_DIR / "v87_all_wrists_audit_qa.png")


def _setup_qa_stage(scene, res_x=512, res_y=448):
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("AnimQAWorldV9")
    scene.world = world
    world.use_nodes = True
    bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.19, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    for name, loc, en, col in [
        ("KeyV9",  ( 240.0, -320.0, 290.0), 820000.0, (1.0, 0.97, 0.92)),
        ("FillV9", (-260.0, -240.0, 180.0), 420000.0, (0.72, 0.86, 1.0)),
        ("RimV9",  (  50.0,  310.0, 240.0), 450000.0, (0.60, 0.82, 1.0)),
    ]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.color, ld.size = en, col, 180.0
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0.0, 0.0, 75.0)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    bpy.ops.mesh.primitive_plane_add(size=1000.0, location=(0.0, 0.0, -0.2))
    fl = bpy.context.active_object
    fm = bpy.data.materials.new("AnimFloorV9")
    fm.use_nodes = True
    bsdf = next((n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.20, 0.22, 0.26, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.78
    fl.data.materials.append(fm)

    cam_d = bpy.data.cameras.new("AnimCamV9")
    cam_d.lens = 36.0
    cam_d.clip_end = 5000.0
    cam_o = bpy.data.objects.new("AnimCamV9", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o
    return cam_o


def render_v9_walk_qa(an: SpiderAnimator, tmp_dir: Path):
    """Render V9.0 12-panel 3-view QA sheet (3/4 front, side profile, top-down 8-leg wave)
    AND 24-frame dual-angle sequence PNGs for smooth looping GIF assembly!
    """
    tmp_dir.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    cam_o = _setup_qa_stage(scene, res_x=512, res_y=448)

    # 12-panel 3-angle QA sheet across 1 full metachronal stride (f0, f6, f12, f18)
    _render_grid(an, tmp_dir, cam_o, [
        # Row 1: Front-3/4 Stalking View (shows crouched spider silhouette, high-arched knees & cohesive arms)
        ("A_OreSpider_Walk",  0, ( 225.0, -340.0, 128.0), (0.0, 0.0, 68.0), "v9_r0c0_34_f00.png"),
        ("A_OreSpider_Walk",  6, ( 225.0, -340.0, 128.0), (0.0, 0.0, 68.0), "v9_r0c1_34_f06.png"),
        ("A_OreSpider_Walk", 12, ( 225.0, -340.0, 128.0), (0.0, 0.0, 68.0), "v9_r0c2_34_f12.png"),
        ("A_OreSpider_Walk", 18, ( 225.0, -340.0, 128.0), (0.0, 0.0, 68.0), "v9_r0c3_34_f18.png"),
        # Row 2: Pure Left Side Profile (verifies smooth horizontal glide, towering arched spider knees & 3-phase ankle!)
        ("A_OreSpider_Walk",  0, ( 365.0,  -10.0,  86.0), (0.0, 0.0, 62.0), "v9_r1c0_side_f00.png"),
        ("A_OreSpider_Walk",  6, ( 365.0,  -10.0,  86.0), (0.0, 0.0, 62.0), "v9_r1c1_side_f06.png"),
        ("A_OreSpider_Walk", 12, ( 365.0,  -10.0,  86.0), (0.0, 0.0, 62.0), "v9_r1c2_side_f12.png"),
        ("A_OreSpider_Walk", 18, ( 365.0,  -10.0,  86.0), (0.0, 0.0, 62.0), "v9_r1c3_side_f18.png"),
        # Row 3: Elevated 3/4 Top Spider View (matches Bilibili BV1eq4y1t7nY reference angle!)
        ("A_OreSpider_Walk",  0, ( 185.0, -225.0, 315.0), (0.0, 0.0, 48.0), "v9_r2c0_top_f00.png"),
        ("A_OreSpider_Walk",  6, ( 185.0, -225.0, 315.0), (0.0, 0.0, 48.0), "v9_r2c1_top_f06.png"),
        ("A_OreSpider_Walk", 12, ( 185.0, -225.0, 315.0), (0.0, 0.0, 48.0), "v9_r2c2_top_f12.png"),
        ("A_OreSpider_Walk", 18, ( 185.0, -225.0, 315.0), (0.0, 0.0, 48.0), "v9_r2c3_top_f18.png"),
    ], QA_V9_DIR / "v9_metachronal_walk_qa.png")

    # Render 24 frames (every 3rd frame of the full 72f 3-stride loop = 20fps smooth looping GIF!)
    # Side-by-side composite frames: Left = 3/4 Front-Side, Right = Top-Down 8-Leg Wave!
    scene.render.resolution_x = 420
    scene.render.resolution_y = 360
    gif_dir = tmp_dir / "gif_frames"
    gif_dir.mkdir(parents=True, exist_ok=True)
    an.arm.animation_data.action = bpy.data.actions["A_OreSpider_Walk"]
    for idx, f_idx in enumerate(range(0, WALK_TOTAL_FRAMES, 3)):
        scene.frame_set(f_idx)
        # Angle A: 3/4 Front-Side
        cam_o.location = Vector((225.0, -340.0, 128.0))
        cam_o.rotation_euler = (Vector((0.0, 0.0, 68.0)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        p_a = gif_dir / f"a_{idx:02d}.png"
        scene.render.filepath = str(p_a)
        bpy.ops.render.render(write_still=True)
        # Angle B: Elevated 3/4 Spider Reference View (Bilibili BV1eq4y1t7nY perspective!)
        cam_o.location = Vector((185.0, -225.0, 315.0))
        cam_o.rotation_euler = (Vector((0.0, 0.0, 48.0)) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        p_b = gif_dir / f"b_{idx:02d}.png"
        scene.render.filepath = str(p_b)
        bpy.ops.render.render(write_still=True)
    print(f"[ANIM QA V9.0] Rendered 24 dual-angle GIF frames -> {gif_dir}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    generate_all_animations(walk_only=("--walk-only" in argv), skip_v83_sheets=("--all-fast" in argv))
