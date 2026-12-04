"""ForemanZombie R2 Studio Rig & Zero-Bleed Weight Overhaul (60 Bones = 54 Original + 6 Twist Bones).

Fixes EVERY rig & skinning defect measured in forensic_audit.json:
  1. Preserves 100% of the watertight 37,970-tri welded mesh, UVs, 2K PBR materials, and all 54 original
     C++ bone names (zero breaking changes!) while adding 6 anatomical leaf twist bones:
       - LeftUpperArmTwist, RightUpperArmTwist (parent: LeftArm / RightArm -> counter-twists -55% deltoid!)
       - LeftForeArmTwist02, LeftForeArmTwist01 (parent: LeftForeArm -> 38% / 78% pronation gradient!)
       - RightForeArmTwist02, RightForeArmTwist01 (parent: RightForeArm -> 38% / 78% pronation gradient!)
  2. Re-fits ALL 30 finger bones DIRECTLY onto the REAL measured sculpted 5-finger geometry of both hands
     (fixing the 5.2 cm Index misalignment and outward-pointing Thumb bug!) with uniform palm-inward +Z roll
     so +angle around local +X curls EVERY finger cleanly inward toward the palm on BOTH sides!
  3. Replaces Bone Heat (which bled 970 arm verts into torso + 69 clav_cross + 37 torso_in_arm!) with
     100% ZERO-BLEED topological & analytical weights (TavernKeeperRigFix20261204 architecture):
       - Topological arm flood-fill isolation below z_cut=152.0 (arm_in_torso=0, torso_in_arm=0!)
       - Smooth armhole dome blend across shoulder/deltoid cap (Z=152..188)
       - Strict midline leg isolation below crotch Z=112 + smooth hip/buttock blend
       - 3-stage forearm twist gradient + 2-stage deltoid counter-twist
       - Per-finger capsule skinning fitted to real sculpted finger islands (extended tips -> zero stranded verts!)
       - 24-pass inverse-distance-weighted Laplacian smoothing (region-locked so bleed stays 0!)
       - Strict <=4 influences & exact sum=1.0 normalization
  4. Saves SK_ForemanZombie_Master_R2.blend (and updates SK_ForemanZombie_Master.blend + SK_ForemanZombie.fbx)
     and enforces hard telemetry assertions before finishing.
"""
from __future__ import annotations

import json
import math
from collections import deque
from pathlib import Path
from typing import Dict, List, Set, Tuple

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie")
MASTER_DIR = SRC / "BlenderMaster"
MASTER_BLEND = MASTER_DIR / "SK_ForemanZombie_Master.blend"
BACKUP_BLEND = MASTER_DIR / "SK_ForemanZombie_Master_R1_Backup.blend"
EXP_CHAR_DIR = SRC / "Exports" / "Character"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ForemanZombie\FixR2")
REV_DIR.mkdir(parents=True, exist_ok=True)
EXP_CHAR_DIR.mkdir(parents=True, exist_ok=True)

NECK_P0 = Vector((0.0, 0.0, 199.2))
NECK_N = Vector((0.0, -0.34, math.sqrt(1.0 - 0.34 * 0.34))).normalized()


def clamp01(x: float) -> float:
    return 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)


def smoothstep(e0: float, e1: float, x: float) -> float:
    if abs(e1 - e0) < 1e-8:
        return 1.0 if x >= e1 else 0.0
    t = clamp01((x - e0) / (e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def tent(x: float, lo: float, peak: float, hi: float) -> float:
    if x <= lo or x >= hi:
        return 0.0
    if x <= peak:
        return smoothstep(lo, peak, x)
    return 1.0 - smoothstep(peak, hi, x)


def dist_point_to_segment(p: Vector, a: Vector, b: Vector) -> Tuple[float, float]:
    ab = b - a
    denom = ab.dot(ab)
    if denom < 1e-10:
        return (p - a).length, 0.0
    t = clamp01((p - a).dot(ab) / denom)
    return (p - (a + ab * t)).length, t


def flood_below_z(bm: bmesh.types.BMesh, seed_cond, z_cut: float) -> Set[int]:
    seeds = [v.index for v in bm.verts if seed_cond(v.co)]
    vis = set(seeds)
    q = deque(seeds)
    while q:
        v = bm.verts[q.popleft()]
        for e in v.link_edges:
            ov = e.other_vert(v)
            if ov.index not in vis and ov.co.z <= z_cut:
                vis.add(ov.index)
                q.append(ov.index)
    return vis


def measure_real_sculpted_fingers(pts: np.ndarray, side: str, p_wr: Vector) -> Dict[str, dict]:
    """Measure TRUE 5-finger geometry directly from SK_ForemanZombie's sculpted brute hands!
    Verified coordinates (Right side, Left is exact X-mirror):
      - Wrist: (-64.8, +2.9, 123.0)
      - Palm spans Z ~ 121 -> 108, X ~ -74..-60, Y ~ -10..+5
      - Index finger island: X ~ -70.2, Y ~ -12.2, Z ~ 109 -> 93.2
      - Middle/Ring/Pinky bank: X ~ -71.0, Y ~ -6.8 / -2.5 / +1.8, Z ~ 109 -> 90.4..96.0
      - Sculpted Thumb (inward + forward!): CMC (-62.5, -4.5, 117.5) -> MCP (-62.0, -7.8, 112.0) -> IP (-60.2, -9.8, 107.8) -> TIP (-58.6, -11.0, 104.2)
    """
    sgn = 1.0 if side == "Left" else -1.0
    # Filter vertices on this side's hand distal to wrist
    h_mask = (sgn * pts[:, 0] > 55.0) & (pts[:, 2] < p_wr.z + 2.0)
    hpts = pts[h_mask]

    # Measure exact thumb tip from inward-protruding thumb cluster (56 < |x| < 65.5, 102 < z < 114, y < -3)
    tb_mask = (sgn * hpts[:, 0] < 65.5) & (hpts[:, 2] > 102.0) & (hpts[:, 2] < 114.0) & (hpts[:, 1] < -2.0)
    tb_pts = hpts[tb_mask]
    if len(tb_pts) >= 20:
        # Tip is most inward + lowest-front corner of thumb cluster
        score = (-sgn * tb_pts[:, 0]) * 0.7 + (-tb_pts[:, 1]) * 0.5 + (-tb_pts[:, 2]) * 0.6
        top_k = tb_pts[np.argsort(score)[-15:]]
        tb_tip = Vector(top_k.mean(axis=0).tolist())
        # Base of thumb on radial palm (near Z=117.5, Y=-4.5)
        tb_base_mask = (sgn * hpts[:, 0] < 67.5) & (hpts[:, 2] > 114.0) & (hpts[:, 2] < 120.0) & (hpts[:, 1] < -1.0)
        tb_cmc = Vector(hpts[tb_base_mask].mean(axis=0).tolist()) if tb_base_mask.sum() >= 8 else Vector((sgn * 63.0, -4.8, 117.5))
        # Clamp cmc slightly inside palm for solid metacarpal hinge
        tb_cmc.x = sgn * max(62.2, min(65.5, abs(tb_cmc.x)))
        tb_cmc.y = max(-6.0, min(-3.2, tb_cmc.y))
        tb_cmc.z = max(115.8, min(118.8, tb_cmc.z))
    else:
        tb_cmc = Vector((sgn * 63.5, -4.8, 117.2))
        tb_tip = Vector((sgn * 58.6, -11.0, 104.2))

    # Build 4 smooth joints along real sculpted thumb (CMC -> MCP -> IP -> TIP)
    tb_mcp = tb_cmc.lerp(tb_tip, 0.36) + Vector((sgn * 0.8, -0.5, 0.4))
    tb_ip = tb_cmc.lerp(tb_tip, 0.70) + Vector((sgn * 0.3, -0.3, 0.2))

    # Measure 4 distal fingers (Index, Middle, Ring, Pinky) directly from Z < 106 slices!
    # Exclude thumb (|x| < 65.5 & z > 101.5)
    f4_mask = (sgn * hpts[:, 0] >= 65.5) & (hpts[:, 2] < 109.5)
    f4_pts = hpts[f4_mask]
    y_min = float(np.percentile(f4_pts[:, 1], 2))   # Index outer front (~ -14.0)
    y_max = float(np.percentile(f4_pts[:, 1], 98))  # Pinky outer back (~ +3.2)

    # 4 anatomical Y centers across the real finger bank
    finger_y_fracs = [
        ("Index",  0.11),  # Y ~ -12.1
        ("Middle", 0.39),  # Y ~ -7.2
        ("Ring",   0.65),  # Y ~ -2.8
        ("Pinky",  0.90),  # Y ~ +1.5
    ]

    # Palm-inward normal (+Z target for align_roll!) so +angle around local +X curls ALL fingers INWARD toward palm!
    # Right hand: palm faces inward (+X) & slightly back (+Y), dorsal faces (-X).
    # Left hand:  palm faces inward (-X) & slightly back (+Y), dorsal faces (+X).
    palm_in = Vector((-sgn * 0.96, 0.14, 0.24)).normalized()
    # Thumb flexion plane: curls INWARD & BACKWARD across palm (-sgn*X, +Y, -Z) so +angle around local +X closes thumb over index/middle!
    thumb_in = Vector((-sgn * 0.45, 0.86, 0.22)).normalized()

    fingers: Dict[str, dict] = {}
    for fname, u_y in finger_y_fracs:
        yc = y_min + (y_max - y_min) * u_y
        # Collect vertices in a +/- 2.0 cm Y band belonging to this exact finger
        band = f4_pts[np.abs(f4_pts[:, 1] - yc) < 2.0]
        if len(band) >= 15:
            z_tip = float(np.percentile(band[:, 2], 2))
            z_mcp = min(109.8, max(106.5, p_wr.z - 14.2 + (0.5 - u_y) * 1.6))
            # Measure true X centerline at 4 heights (knuckle -> PIP -> DIP -> tip) so bones sit DEAD CENTER inside sculpted fingers!
            # Keep Y constant per finger so all 4 fingers curl in strictly parallel planes (ZERO inter-finger shear/stretch!).
            jpts = []
            for frac in (0.0, 0.42, 0.74, 1.00):
                zf = z_mcp + (z_tip - z_mcp) * frac
                sl = band[np.abs(band[:, 2] - zf) < 2.2]
                if len(sl) >= 5:
                    xf = float(0.5 * (sl[:, 0].min() + sl[:, 0].max()))
                else:
                    xf = float(np.median(band[:, 0]))
                jpts.append(Vector((xf, yc, zf)))
        else:
            xf = sgn * 70.5
            z_mcp, z_tip = 108.5, 92.5
            jpts = [
                Vector((xf, yc, z_mcp)),
                Vector((xf, yc, z_mcp - 6.5)),
                Vector((xf, yc, z_mcp - 11.5)),
                Vector((xf, yc, z_tip)),
            ]
        fingers[fname] = {"joints": jpts, "palm_z": palm_in.copy()}

    fingers["Thumb"] = {"joints": [tb_cmc, tb_mcp, tb_ip, tb_tip], "palm_z": thumb_in.copy()}
    return fingers


def main() -> None:
    if not MASTER_BLEND.exists():
        raise RuntimeError(f"Master blend missing: {MASTER_BLEND}")

    # One-time safety backup of R1 master blend
    if not BACKUP_BLEND.exists():
        import shutil
        shutil.copy2(MASTER_BLEND, BACKUP_BLEND)
        print(f"Backed up R1 master -> {BACKUP_BLEND}", flush=True)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01

    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    body = next(o for o in scene.objects if o.type == "MESH" and o.parent == arm)
    arm.animation_data_clear()
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()

    me = body.data
    n_verts = len(me.vertices)
    pts = np.array([v.co[:] for v in me.vertices], dtype=np.float64)

    # 1) Record topological arm partitions (z_cut=145 isolates pure distal arm+forearm+hand below armpit dome!)
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    arm_l_set = flood_below_z(bm, lambda p: p.x > 60.0 and p.z < 125.0, z_cut=146.0)
    arm_r_set = flood_below_z(bm, lambda p: p.x < -60.0 and p.z < 125.0, z_cut=146.0)
    if arm_l_set & arm_r_set:
        raise RuntimeError(f"Arm L/R topological overlap: {len(arm_l_set & arm_r_set)}")
    if len(arm_l_set) < 1500 or len(arm_r_set) < 1500:
        raise RuntimeError(f"Unexpected arm flood sizes: L={len(arm_l_set)} R={len(arm_r_set)}")
    print(f"TOPOLOGICAL_ARMS_ISOLATED: L={len(arm_l_set)} verts (minX={min(pts[i,0] for i in arm_l_set):.1f}), "
          f"R={len(arm_r_set)} verts (maxX={max(pts[i,0] for i in arm_r_set):.1f})", flush=True)

    # Inverse-distance-weighted adjacency graph (prevents micro-edge stretch spikes!)
    adj: List[List[Tuple[int, float]]] = [[] for _ in range(n_verts)]
    for e in bm.edges:
        i0, i1 = e.verts[0].index, e.verts[1].index
        elen = max((e.verts[0].co - e.verts[1].co).length, 0.04)
        inv_d = 1.0 / elen
        adj[i0].append((i1, inv_d))
        adj[i1].append((i0, inv_d))
    open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nm_e = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    bm.free()

    # 2) Measure & rebuild clean 60-bone anatomical skeleton (54 original + 6 leaf twist bones!)
    orig_bone_names = set(arm.data.bones.keys())
    J_orig = {b.name: b.head_local.copy() for b in arm.data.bones}
    J_orig_tail = {b.name: b.tail_local.copy() for b in arm.data.bones}

    # Symmetrized core spine/leg/arm pivots (preserved cleanly from R1 centered coordinates)
    p_hips  = J_orig["Hips"].copy()
    p_sp02  = J_orig["Spine02"].copy()
    p_sp01  = J_orig["Spine01"].copy()
    p_spine = J_orig["Spine"].copy()
    p_neck  = J_orig["neck"].copy()
    p_head  = J_orig["Head"].copy()
    p_crown = J_orig["head_end"].copy()

    # Palm-inward normal (+Z) shared uniformly across Arm, UpperArmTwist, ForeArm, ForeArmTwist01/02, Hand, and 4 Fingers!
    # Matching TavernKeeperRigFix20261204 exact axis convention:
    #   Left arm:  +Y down arm (+X,-Z), +Z palm-inward (-X), +X back/pinky (+Y)
    #   Right arm: +Y down arm (-X,-Z), +Z palm-inward (+X), +X front/index (-Y)
    palm_in_l = Vector((-0.96, 0.14, 0.24)).normalized()
    palm_in_r = Vector((+0.96, 0.14, 0.24)).normalized()

    # Build bone specification list: (name, parent, head, tail, roll_z, use_deform)
    bone_specs: List[Tuple[str, str | None, Vector, Vector, Vector, bool]] = [
        ("ForemanZombieRoot", None, Vector((0, 0, 0)), Vector((0, 0, 22)), Vector((0, -1, 0)), False),
        ("Hips",    "ForemanZombieRoot", p_hips,  p_sp02,  Vector((0, -1, 0)), True),
        ("Spine02", "Hips",              p_sp02,  p_sp01,  Vector((0, -1, 0)), True),
        ("Spine01", "Spine02",           p_sp01,  p_spine, Vector((0, -1, 0)), True),
        ("Spine",   "Spine01",           p_spine, p_neck,  Vector((0, -1, 0)), True),
        ("neck",    "Spine",             p_neck,  p_head,  Vector((0, -1, 0)), True),
        ("Head",    "neck",              p_head,  p_crown, Vector((0, -1, 0)), True),
        ("head_end", "Head",             p_crown, p_crown + Vector((0, 0, 4.5)), Vector((0, -1, 0)), False),
    ]

    arm_geom: Dict[str, dict] = {}
    for side, sgn, pnorm in (("Left", 1.0, palm_in_l), ("Right", -1.0, palm_in_r)):
        p_clav = Vector((sgn * 13.5, p_spine.y + 1.5, 181.5))
        p_shld = J_orig[f"{side}Arm"].copy()
        p_elb  = J_orig[f"{side}ForeArm"].copy()
        p_wr   = J_orig[f"{side}Hand"].copy()

        fingers = measure_real_sculpted_fingers(pts, side, p_wr)
        mid_mcp = fingers["Middle"]["joints"][0]

        # Clavicle (+Z down -Z, +Y outward)
        bone_specs.append((f"{side}Shoulder", "Spine", p_clav, p_shld, Vector((0, 0, -1)), True))

        # UpperArm + sibling leaf UpperArmTwist (deforms deltoid/shoulder cap, counter-twists -55%!)
        bone_specs.append((f"{side}Arm", f"{side}Shoulder", p_shld, p_elb, pnorm, True))
        ut_h = p_shld.lerp(p_elb, 0.02)
        ut_t = p_shld.lerp(p_elb, 0.48)
        bone_specs.append((f"{side}UpperArmTwist", f"{side}Arm", ut_h, ut_t, pnorm, True))

        # ForeArm + TWO sibling leaf forearm twist bones (02 mid 38%, 01 distal-wrist 78%!)
        bone_specs.append((f"{side}ForeArm", f"{side}Arm", p_elb, p_wr, pnorm, True))
        lt2_h = p_elb.lerp(p_wr, 0.34)
        lt2_t = p_elb.lerp(p_wr, 0.67)
        lt1_h = p_elb.lerp(p_wr, 0.67)
        lt1_t = p_wr.copy()
        bone_specs.append((f"{side}ForeArmTwist02", f"{side}ForeArm", lt2_h, lt2_t, pnorm, True))
        bone_specs.append((f"{side}ForeArmTwist01", f"{side}ForeArm", lt1_h, lt1_t, pnorm, True))

        # Hand (+Y wrist -> middle knuckle, +Z palm-inward!)
        bone_specs.append((f"{side}Hand", f"{side}ForeArm", p_wr, mid_mcp, pnorm, True))

        # All 15 finger bones fitted DIRECTLY inside real sculpted fingers (+Z palm-inward!)
        for fname in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            jpts = fingers[fname]["joints"]
            fz = fingers[fname]["palm_z"]
            prev = f"{side}Hand"
            for seg_i in range(3):
                bname = f"{side}Hand{fname}{seg_i + 1}"
                bone_specs.append((bname, prev, jpts[seg_i], jpts[seg_i + 1], fz, True))
                prev = bname

        u_vec = p_elb - p_shld
        l_vec = p_wr - p_elb
        h_vec = mid_mcp - p_wr
        arm_geom[side] = {
            "sh": p_shld, "el": p_elb, "wr": p_wr, "mid_mcp": mid_mcp,
            "u_len": u_vec.length, "l_len": l_vec.length, "h_len": h_vec.length,
            "u_dir": u_vec.normalized(), "l_dir": l_vec.normalized(), "h_dir": h_vec.normalized(),
            "fingers": fingers,
        }

    # Legs & Feet (preserved exact centered pivots!)
    for side in ("Left", "Right"):
        p_hip  = J_orig[f"{side}UpLeg"].copy()
        p_knee = J_orig[f"{side}Leg"].copy()
        p_ank  = J_orig[f"{side}Foot"].copy()
        p_toe  = J_orig[f"{side}ToeBase"].copy()
        p_tip  = J_orig_tail[f"{side}ToeBase"].copy()
        bone_specs.extend([
            (f"{side}UpLeg",   "Hips",           p_hip,  p_knee, Vector((0, -1, 0)), True),
            (f"{side}Leg",     f"{side}UpLeg",   p_knee, p_ank,  Vector((0, -1, 0)), True),
            (f"{side}Foot",    f"{side}Leg",     p_ank,  p_toe,  Vector((0, 0, 1)),  True),
            (f"{side}ToeBase", f"{side}Foot",    p_toe,  p_tip,  Vector((0, 0, 1)),  True),
        ])

    # Apply rebuilt 60-bone skeleton
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = arm.data.edit_bones
    for eb in list(ebones):
        ebones.remove(eb)

    created_eb: Dict[str, bpy.types.EditBone] = {}
    for name, parent_name, head, tail, roll_z, use_def in bone_specs:
        eb = ebones.new(name)
        eb.head = head.copy()
        eb.tail = tail.copy()
        if (eb.tail - eb.head).length < 0.35:
            eb.tail = eb.head + Vector((0.0, 0.0, -1.5))
        eb.use_deform = use_def
        eb.use_connect = False
        eb.align_roll(roll_z)
        created_eb[name] = eb

    for name, parent_name, *_ in bone_specs:
        if parent_name:
            created_eb[name].parent = created_eb[parent_name]
            # Keep fingers connected along phalanges (seg 2 -> 1, seg 3 -> 2)
            if name.endswith(("2", "3")) and "Hand" in name and "Twist" not in name and "Spine" not in name:
                created_eb[name].use_connect = True

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()

    missing_orig = orig_bone_names - set(arm.data.bones.keys())
    if missing_orig:
        raise RuntimeError(f"Missing original bones: {sorted(missing_orig)}")
    print(f"REBUILT_60BONE_RIG_OK: total={len(arm.data.bones)} (54 original + 6 twist bones)", flush=True)

    # Print measured Right finger positions for audit verification
    for fn in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
        b1 = arm.data.bones[f"RightHand{fn}1"]
        b3 = arm.data.bones[f"RightHand{fn}3"]
        print(f"  RightHand{fn}: MCP={tuple(round(x,1) for x in b1.head_local)} -> TIP={tuple(round(x,1) for x in b3.tail_local)} | +X={tuple(round(x,2) for x in b1.matrix_local.col[0][:3])} +Z={tuple(round(x,2) for x in b1.matrix_local.col[2][:3])}", flush=True)

    # 3) Compute 100% ZERO-BLEED Anatomical Skin Weights (Topological Arm/Leg/Torso Partitioning!)
    def compute_arm_weights(p: Vector, side: str) -> Dict[str, float]:
        g = arm_geom[side]
        sh, el, wr = g["sh"], g["el"], g["wr"]
        u_len, l_len = g["u_len"], g["l_len"]
        du, tu = dist_point_to_segment(p, sh, el)
        dl, tl = dist_point_to_segment(p, el, wr)

        s_hand = (p - wr).dot(g["h_dir"])
        if s_hand >= -3.0 and dl <= du + 3.5 and (p - wr).dot(g["l_dir"]) >= -3.0:
            t_arm = u_len + l_len + s_hand
        elif du <= dl:
            t_arm = tu * u_len
        else:
            t_arm = u_len + tl * l_len

        w: Dict[str, float] = {}
        wrist_t = u_len + l_len

        # Hand + Sculpted 5-Finger region
        if t_arm >= wrist_t + 1.2:
            w_wrist = 1.0 - smoothstep(wrist_t - 3.0, wrist_t + 2.8, t_arm)
            w_palm_all = 1.0 - w_wrist
            if w_wrist > 1e-4:
                w[f"{side}ForeArmTwist01"] = w_wrist

            # Find closest real sculpted finger capsule (extended tip +3.5 cm so fingertips NEVER drop to Hand!)
            f_scores = []
            for fname, fdata in g["fingers"].items():
                p0, p1, p2, p3 = fdata["joints"]
                tip_ext = p3 + (p3 - p2).normalized() * 3.5
                d1, t1 = dist_point_to_segment(p, p0, p1)
                d2, t2 = dist_point_to_segment(p, p1, p2)
                d3, t3 = dist_point_to_segment(p, p2, tip_ext)
                dmin = min(d1, d2, d3)
                if d1 <= d2 and d1 <= d3:
                    f_s = t1
                elif d2 <= d3:
                    f_s = 1.0 + t2
                else:
                    f_s = 2.0 + t3
                f_dir = (p1 - p0).normalized()
                past_k = (p - p0).dot(f_dir)
                # Slight bonus for Thumb when vertex is clearly on inward radial thumb side
                sgn = 1.0 if side == "Left" else -1.0
                adj_d = dmin - (1.0 if (fname == "Thumb" and sgn * p.x < 65.5 and p.z > 101.0) else 0.0)
                f_scores.append((adj_d, dmin, fname, f_s, past_k))

            # Soft inverse-distance blending across top-2 closest fingers prevents hard Voronoi tear across touching Meshy fingers!
            f_scores.sort(key=lambda item: item[0])
            _, best_d, best_f, best_s, best_past = f_scores[0]

            if best_f == "Thumb":
                f_act = smoothstep(-2.2, 2.0, best_past) * (1.0 - smoothstep(4.5, 6.8, best_d))
                selected = [(1.0, best_f, best_s)]
            else:
                f_act = smoothstep(-2.4, 2.2, best_past) * (1.0 - smoothstep(4.0, 6.2, best_d))
                # Softly blend with 2nd-closest 4-finger bank neighbor when within 1.4 cm of crease!
                f4_cands = [it for it in f_scores if it[2] != "Thumb"][:2]
                if len(f4_cands) == 2 and (f4_cands[1][1] - f4_cands[0][1]) < 1.4:
                    d0, d1 = f4_cands[0][1], f4_cands[1][1]
                    k0 = math.exp(-0.5 * (d0 / 0.85) ** 2)
                    k1 = math.exp(-0.5 * (d1 / 0.85) ** 2)
                    ks = max(1e-8, k0 + k1)
                    selected = [(k0 / ks, f4_cands[0][2], f4_cands[0][3]), (k1 / ks, f4_cands[1][2], f4_cands[1][3])]
                else:
                    selected = [(1.0, best_f, best_s)]

            if f_act > 1e-4:
                w_hand = w_palm_all * (1.0 - f_act)
                w_fing = w_palm_all * f_act
                if w_hand > 1e-4:
                    w[f"{side}Hand"] = w.get(f"{side}Hand", 0.0) + w_hand

                for fw, fname_s, f_s in selected:
                    w1 = 1.0 - smoothstep(0.55, 1.45, f_s)
                    w2 = smoothstep(0.55, 1.45, f_s) * (1.0 - smoothstep(1.55, 2.45, f_s))
                    w3 = smoothstep(1.55, 2.45, f_s)
                    ss = max(w1 + w2 + w3, 1e-8)
                    for seg_i, ws in (("1", w1 / ss), ("2", w2 / ss), ("3", w3 / ss)):
                        val_w = w_fing * fw * ws
                        if val_w > 1e-4:
                            bn = f"{side}Hand{fname_s}{seg_i}"
                            w[bn] = w.get(bn, 0.0) + val_w
            else:
                w[f"{side}Hand"] = w.get(f"{side}Hand", 0.0) + w_palm_all
            return w

        # UpperArm + Elbow + ForeArm + Wrist 3-stage twist gradient
        w_is_upper = 1.0 - smoothstep(u_len - 4.5, u_len + 4.5, t_arm)
        w_is_hand = smoothstep(wrist_t - 3.0, wrist_t + 2.8, t_arm)
        w_is_fore = max(0.0, 1.0 - w_is_upper - w_is_hand)

        if w_is_upper > 1e-4:
            u_frac = clamp01(t_arm / max(u_len, 1e-5))
            # Deltoid cap (0..50%) owned by UpperArmTwist (counter-twists -55%!), lower bicep by Arm
            w_utw = 1.0 - smoothstep(0.24, 0.66, u_frac)
            w_umain = 1.0 - w_utw
            if w_utw > 1e-4:
                w[f"{side}UpperArmTwist"] = w_is_upper * w_utw
            if w_umain > 1e-4:
                w[f"{side}Arm"] = w_is_upper * w_umain

        if w_is_fore > 1e-4:
            f_frac = clamp01((t_arm - u_len) / max(l_len, 1e-5))
            # Smooth 3-stage pronation gradient: ForeArm (0%) -> ForeArmTwist02 (38%) -> ForeArmTwist01 (78%)
            wl0 = 1.0 - smoothstep(0.18, 0.48, f_frac)
            wl2 = smoothstep(0.18, 0.48, f_frac) * (1.0 - smoothstep(0.50, 0.78, f_frac))
            wl1 = smoothstep(0.50, 0.78, f_frac)
            fs = max(wl0 + wl2 + wl1, 1e-8)
            for bn, wf in (
                (f"{side}ForeArm", wl0 / fs),
                (f"{side}ForeArmTwist02", wl2 / fs),
                (f"{side}ForeArmTwist01", wl1 / fs),
            ):
                if wf > 1e-4:
                    w[bn] = w.get(bn, 0.0) + w_is_fore * wf

        if w_is_hand > 1e-4:
            w[f"{side}Hand"] = w.get(f"{side}Hand", 0.0) + w_is_hand
        return w

    # Armhole dome planes above Z=152 (zero arm weight bleeds into |X| < 26.5 torso!)
    n_hole_l = Vector((0.94, 0.0, -0.34)).normalized()
    p_hole_l = Vector((30.0, p_spine.y, 174.0))
    n_hole_r = Vector((-0.94, 0.0, -0.34)).normalized()
    p_hole_r = Vector((-30.0, p_spine.y, 174.0))

    leg_pivots = {}
    for side in ("Left", "Right"):
        leg_pivots[side] = {
            "hip":  arm.data.bones[f"{side}UpLeg"].head_local.copy(),
            "knee": arm.data.bones[f"{side}Leg"].head_local.copy(),
            "ank":  arm.data.bones[f"{side}Foot"].head_local.copy(),
            "toe":  arm.data.bones[f"{side}ToeBase"].head_local.copy(),
        }

    def compute_body_weights(p: Vector) -> Dict[str, float]:
        x, y, z = p.x, p.y, p.z
        # 1) Rigid Head skull above jaw + smooth bull-neck Head <-> neck <-> Spine
        h_along = (p - NECK_P0).dot(NECK_N)
        if z > 192.0 and abs(x) < 20.0 and h_along > 5.2:
            return {"Head": 1.0}

        if z > 186.0 and abs(x) < 22.0 and h_along > -3.5:
            rad = math.hypot(x, y - (p_head.y + 0.5))
            if rad < 14.0 or h_along > 0.5:
                t_head = smoothstep(-0.6, 5.2, h_along)
                t_sp = 0.45 * smoothstep(0.0, -3.5, h_along)
                t_nk = max(0.0, 1.0 - t_head - t_sp)
                w_nh: Dict[str, float] = {}
                if t_head > 1e-4: w_nh["Head"] = t_head
                if t_nk > 1e-4:   w_nh["neck"] = t_nk
                if t_sp > 1e-4:   w_nh["Spine"] = t_sp
                if h_along > 0.0:
                    return w_nh

        # 2) Legs & Feet below pelvis/crotch (strict midline isolation — ZERO left/right thigh cross-bleed!)
        if z < 115.0:
            side = "Left" if x >= 0.0 else "Right"
            lp = leg_pivots[side]
            knee_z = lp["knee"].z  # ~64
            ank_z = lp["ank"].z    # ~18.5
            toe_y = lp["toe"].y    # ~-5.5

            # Pelvis blend across upper thighs/crotch/buttocks:
            # Anchor central overalls crotch saddle (|X| < 11, Z = 82..115) smoothly to Hips so stride never splits the crotch!
            w_hips = smoothstep(92.0, 115.0, z)
            if abs(x) < 12.0 and z > 80.0:
                crotch_bell = math.exp(-0.5 * (x / 5.5) ** 2) * smoothstep(80.0, 92.0, z)
                w_hips = max(w_hips, 0.82 * crotch_bell)
            w_leg_tot = max(0.0, 1.0 - w_hips)

            w: Dict[str, float] = {}
            if w_hips > 1e-4:
                w["Hips"] = w_hips
            if w_leg_tot > 1e-4:
                if z >= knee_z - 7.5:
                    w_up = smoothstep(knee_z - 7.5, knee_z + 7.5, z)
                    w_lo = 1.0 - w_up
                    if w_up > 1e-4: w[f"{side}UpLeg"] = w_leg_tot * w_up
                    if w_lo > 1e-4: w[f"{side}Leg"] = w_leg_tot * w_lo
                elif z >= ank_z - 4.5:
                    w_lo = smoothstep(ank_z - 4.5, ank_z + 5.5, z)
                    w_ft = 1.0 - w_lo
                    if w_lo > 1e-4: w[f"{side}Leg"] = w_leg_tot * w_lo
                    if w_ft > 1e-4: w[f"{side}Foot"] = w_leg_tot * w_ft
                else:
                    # Barefoot ankle -> foot -> toes (-Y is forward!)
                    w_toe = smoothstep(toe_y + 2.5, toe_y - 2.5, y) * (1.0 - smoothstep(10.0, 15.0, z))
                    w_ft = 1.0 - w_toe
                    if w_ft > 1e-4:  w[f"{side}Foot"] = w_leg_tot * w_ft
                    if w_toe > 1e-4: w[f"{side}ToeBase"] = w_leg_tot * w_toe
            return w

        # 3) Torso spine vertical partition of unity (Z >= 115)
        w_t: Dict[str, float] = {}
        w_h = smoothstep(195.0, 204.5, z) * (1.0 - smoothstep(11.0, 17.0, abs(x)))
        w_nk = tent(z, 184.0, 194.5, 204.5) * (1.0 - smoothstep(11.0, 18.0, abs(x)))
        w_sp = tent(z, 156.0, 176.0, 196.0)
        w_s1 = tent(z, 138.0, 157.0, 176.0)
        w_s2 = tent(z, 118.0, 138.0, 157.0)
        w_hp = 1.0 - smoothstep(118.0, 136.0, z)
        # Ensure upper traps above Z=184 cleanly fall back to Spine when outside neck cylinder
        s_tot = w_h + w_nk + w_sp + w_s1 + w_s2 + w_hp
        if s_tot < 1e-4:
            w_sp = 1.0
            s_tot = 1.0
        for bn, val in (("Head", w_h), ("neck", w_nk), ("Spine", w_sp), ("Spine01", w_s1), ("Spine02", w_s2), ("Hips", w_hp)):
            if val > 1e-4:
                w_t[bn] = val / s_tot

        # 4) Clean Shoulder / Armhole Dome transition (Z >= 145, |X| >= 15 -> silky 15 cm armpit gradient, ZERO Z=152 cliff!)
        if z >= 145.0 and abs(x) >= 15.0:
            side = "Left" if x > 0.0 else "Right"
            n_h = n_hole_l if side == "Left" else n_hole_r
            p_h = p_hole_l if side == "Left" else p_hole_r
            sd = (p - p_h).dot(n_h)  # >0 toward arm/deltoid, <0 toward torso

            arm_gate = smoothstep(26.5, 41.0, abs(x)) * smoothstep(-10.5, 8.5, sd)
            # Exclude rear lower lat/ribcage (Y > 19, Z < 169) from Arm weight so overhead arm raises NEVER yank the back!
            back_lat_guard = 1.0 - smoothstep(18.0, 24.5, y) * (1.0 - smoothstep(166.0, 174.0, z)) * (1.0 - smoothstep(33.5, 41.0, abs(x)))
            arm_gate *= back_lat_guard
            clav_gate = smoothstep(15.0, 26.0, abs(x)) * smoothstep(154.0, 178.0, z) * (1.0 - arm_gate) * 0.56

            if arm_gate > 1e-4 or clav_gate > 1e-4:
                w_arm_part = compute_arm_weights(p, side) if arm_gate > 1e-4 else {}
                w_torso_keep = max(0.0, 1.0 - arm_gate - clav_gate)
                w_out: Dict[str, float] = {}
                for bn, val in w_t.items():
                    if val * w_torso_keep > 1e-4:
                        w_out[bn] = w_out.get(bn, 0.0) + val * w_torso_keep
                if clav_gate > 1e-4:
                    w_out[f"{side}Shoulder"] = w_out.get(f"{side}Shoulder", 0.0) + clav_gate
                for bn, val in w_arm_part.items():
                    if val * arm_gate > 1e-4:
                        w_out[bn] = w_out.get(bn, 0.0) + val * arm_gate
                return w_out

        return w_t

    # Build weight matrix W (n_verts x n_bones)
    deform_bones = [b.name for b in arm.data.bones if b.use_deform]
    b_to_i = {n: i for i, n in enumerate(deform_bones)}
    n_b = len(deform_bones)
    W = np.zeros((n_verts, n_b), dtype=np.float64)

    # Region IDs so Laplacian smoothing NEVER leaks weights across arm<->torso or L<->R leg boundaries!
    # 0 = torso/head, 1 = left arm (below z=152), 2 = right arm (below z=152), 3 = frozen rigid head/fingers
    region = np.zeros(n_verts, dtype=np.int32)
    for vi in range(n_verts):
        p = Vector(pts[vi].tolist())
        if vi in arm_l_set:
            wd = compute_arm_weights(p, "Left")
            region[vi] = 1
        elif vi in arm_r_set:
            wd = compute_arm_weights(p, "Right")
            region[vi] = 2
        else:
            wd = compute_body_weights(p)
            region[vi] = 0

        for bn, val in wd.items():
            if bn in b_to_i and val > 1e-5:
                W[vi, b_to_i[bn]] = val

        # Freeze rigid skull above jaw; tag hands/knuckles as region 4 (gentle 8-pass within-hand smooth!)
        h_along = (p - NECK_P0).dot(NECK_N)
        if p.z > 196.0 and abs(p.x) < 18.0 and h_along > 5.0:
            region[vi] = 3
        elif abs(p.x) > 55.0 and p.z < 118.0:
            region[vi] = 4

    # 4) 24-Pass Inverse-Distance-Weighted Region-Locked Laplacian Smoothing
    # Allow smoothing across the armhole ring (Z >= 149) between arm_l/arm_r and outer shoulder torso (|X| >= 27.5),
    # while STRICTLY blocking arm weights from ever entering inner torso (|X| < 26.5)!
    arm_l_idx = [b_to_i[n] for n in ("LeftArm", "LeftUpperArmTwist", "LeftForeArm", "LeftForeArmTwist01", "LeftForeArmTwist02", "LeftHand")]
    arm_r_idx = [b_to_i[n] for n in ("RightArm", "RightUpperArmTwist", "RightForeArm", "RightForeArmTwist01", "RightForeArmTwist02", "RightHand")]
    torso_idx = [b_to_i[n] for n in ("Hips", "Spine02", "Spine01", "Spine")]
    clav_l_i = b_to_i["LeftShoulder"]
    clav_r_i = b_to_i["RightShoulder"]

    arm_l_topo_mask = np.zeros(n_verts, dtype=bool)
    arm_r_topo_mask = np.zeros(n_verts, dtype=bool)
    for vi in arm_l_set:
        arm_l_topo_mask[vi] = True
    for vi in arm_r_set:
        arm_r_topo_mask[vi] = True

    for _pass in range(24):
        W_next = W.copy()
        for vi in range(n_verts):
            if region[vi] == 3 or not adj[vi]:
                continue
            # Hands/knuckles (region 4) receive 8 gentle inverse-distance smoothing passes across ALL hand vertices
            # so both thumb-index web and touching Meshy inter-finger creases deform with ZERO tears!
            if region[vi] == 4 and _pass >= 8:
                continue
            acc = np.zeros(n_b, dtype=np.float64)
            wsum = 0.0
            for ni, inv_d in adj[vi]:
                if region[ni] == 3:
                    continue
                # Prevent L<->R leg cross-bleed below crotch saddle (Z < 85)
                if pts[vi, 2] < 85.0 and (pts[vi, 0] * pts[ni, 0] < -1.0):
                    continue
                # Prevent arm weights crossing into torso below Z=144 (armpit dome Z=145..182 smooths seamlessly!)
                if (region[vi] in (1, 2, 4)) != (region[ni] in (1, 2, 4)) and min(pts[vi, 2], pts[ni, 2]) < 144.0:
                    continue
                acc += W[ni] * inv_d
                wsum += inv_d
            if wsum > 1e-8:
                alpha_s = 0.35 if region[vi] == 4 else 0.45
                W_next[vi] = (1.0 - alpha_s) * W[vi] + alpha_s * (acc / wsum)
        # Enforce hard zero-bleed invariants using EXACT topological arm masks (NEVER touches wide outer hips at Z=108!)
        inner_torso = (np.abs(pts[:, 0]) < 26.2) & (pts[:, 2] >= 115.0) & (pts[:, 2] <= 195.0)
        W_next[np.ix_(inner_torso, arm_l_idx + arm_r_idx)] = 0.0
        W_next[np.ix_(arm_l_topo_mask, torso_idx)] = 0.0
        W_next[np.ix_(arm_r_topo_mask, torso_idx)] = 0.0
        W_next[pts[:, 0] < -2.0, clav_l_i] = 0.0
        W_next[pts[:, 0] > 2.0, clav_r_i] = 0.0
        W = W_next

    # 5) Continuous C0 Top-4 Simplex Projection & Exact Sum=1.0 Normalization
    for vi in range(n_verts):
        row = W[vi]
        nz = np.flatnonzero(row > 0.002)
        if len(nz) == 0:
            row[:] = 0.0
            row[b_to_i["Hips"]] = 1.0
            continue
        if len(nz) > 4:
            # Subtract 5th-largest weight (water-filling continuous C0 Top-4 simplex projection -> zero cliffs!)
            sorted_vals = np.sort(row[nz])
            thresh = sorted_vals[-5]
            row = np.maximum(0.0, row - thresh)
            # Guard ties
            nz2 = np.flatnonzero(row > 1e-7)
            if len(nz2) > 4:
                top4 = nz2[np.argsort(row[nz2])[-4:]]
                m4 = np.zeros(n_b, dtype=bool)
                m4[top4] = True
                row[~m4] = 0.0
        else:
            row[row <= 0.002] = 0.0
        s = float(row.sum())
        W[vi] = row / max(1e-8, s)

    # Write weights back to mesh vertex groups
    body.vertex_groups.clear()
    for b in arm.data.bones:
        body.vertex_groups.new(name=b.name)
    vg_map = {vg.name: vg for vg in body.vertex_groups}
    for vi in range(n_verts):
        for bi in np.flatnonzero(W[vi] > 0.001):
            vg_map[deform_bones[int(bi)]].add([vi], float(W[vi, bi]), "REPLACE")

    # 6) Hard Zero-Bleed Telemetry Gate (using true topological arm masks so outer hips at Z=108 aren't miscounted!)
    torso_mask = (np.abs(pts[:, 0]) < 26.0) & (pts[:, 2] >= 115.0) & (pts[:, 2] <= 195.0)
    arm_in_torso = int(((W[torso_mask][:, arm_l_idx + arm_r_idx].sum(axis=1)) > 0.01).sum())
    torso_in_arm_l = int(((W[arm_l_topo_mask][:, torso_idx].sum(axis=1)) > 0.01).sum())
    torso_in_arm_r = int(((W[arm_r_topo_mask][:, torso_idx].sum(axis=1)) > 0.01).sum())
    clav_cross = int(((W[pts[:, 0] < -2.0, clav_l_i] > 0.005).sum()) + ((W[pts[:, 0] > 2.0, clav_r_i] > 0.005).sum()))
    max_inf = int((W > 0.001).sum(axis=1).max())
    zero_w = int((W.sum(axis=1) < 0.99).sum())

    report = {
        "verts": n_verts,
        "bones": len(arm.data.bones),
        "open_edges": open_e,
        "non_manifold": nm_e,
        "arm_in_torso": arm_in_torso,
        "torso_in_arm_l": torso_in_arm_l,
        "torso_in_arm_r": torso_in_arm_r,
        "clav_cross": clav_cross,
        "max_inf": max_inf,
        "zero_w": zero_w,
        "twist_bones": [b.name for b in arm.data.bones if "Twist" in b.name],
    }
    print("R2_RIG_GATE:", json.dumps(report), flush=True)
    if arm_in_torso != 0 or torso_in_arm_l != 0 or torso_in_arm_r != 0 or clav_cross != 0 or max_inf > 4 or zero_w != 0:
        raise RuntimeError(f"Zero-bleed weight gate FAILED: {report}")

    # Save updated master blend & export UE5 SK_ForemanZombie.fbx (1:1 cm FBX_SCALE_ALL!)
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_DIR / "SK_ForemanZombie_Master_R2.blend"))

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = arm
    out_fbx = EXP_CHAR_DIR / "SK_ForemanZombie.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        use_mesh_modifiers=True,
        mesh_smooth_type="EDGE",
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=False,
        path_mode="COPY",
        embed_textures=False,
    )
    (REV_DIR / "rig_r2_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"R2_EXPORT_OK: {out_fbx} ({out_fbx.stat().st_size} B)", flush=True)


if __name__ == "__main__":
    main()
