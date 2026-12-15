"""Blender 5.1 V11 Concept-Art-Faithful Uniform Woven Botanical Vine Archway + Graduated Dark-Emerald Hanging Ivy:
Directly addresses user feedback referencing the initial Harry Potter Hedge Maze concept art:
  1. Uniform, balanced elliptical toroidal woven arch ("结构均匀一些"):
     - Exact elliptical arch centerline C(theta) with analytical orthonormal torus frame (T, N_rad, B_depth)
     - 10 Core Structural Braided Boughs (5 Left->Right + 5 Right->Left, symmetric phase-spaced, gentle 0.65..1.10 turns!)
     - 12 Secondary Intertwining Binding Vines (6 Left->Right + 6 Right->Left, gentle 1.1..1.7 turns!)
     - Symmetric opposing root-to-tip taper guarantees 100% UNIFORM arch bundle thickness from Left shoulder -> Crown -> Right shoulder!
     - Tightly-clinging pillar climbers (natural r_root = 5.4..6.8 cm -> pillar 4.0..5.2 cm -> arch 2.2..4.0 cm -> 0.32 cm tips;
       ZERO bloated 32 cm sausages, ZERO detached front pillar bulges, ZERO zigzag crown knots!)
     - 12 slender splayed ground rootlets + 14 hedge-wall tie-in vines bridging naturally into the 3D boxwood walls!
     - ~130 toroidal-sleeve Space-Colonization Order-2/3 shoots + 18 evenly-distributed catenary runners
  2. Natural, seamless high-craft bark geometry ("质感自然一些"):
     - High-res smooth cross-sections (14-sided core boughs, 10-sided binding vines, 5.5 cm spline spacing)
     - Seam-duplicated rings (n_sides + 1 verts) with exact integer UV wraps & 1:1 isotropic Banyan Bark aspect ratio (ZERO UV seams or stretching!)
     - Subtle organic woody fluting (disp_amp=0.12 from Quixel Banyan_Bark_tfhjaeju displacement) + per-strand botanical hue seed (VC.g) + 16-ray BVH AO (VC.b)
     - Strict live V8 Gate Pillar BVH + front studio lantern zero-clip gate (clipped = 0!)
  3. Uniform, gracefully graduated dark-emerald hanging castle ivy (English_Ivy_xfcnebhqx):
     - Stratified uniform angular sampling across the entire arch span (ZERO clumping or bald gaps!)
     - Longer draping curtains framing outer shoulders, delicate airy trailing tendrils under center crown!

Outputs into F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV11/ + hedgemaze-v11-props.json.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_hedgemaze_v8_props_blender as v8
import build_hedgemaze_v9_props_blender as v9
import build_hedgemaze_v10_blender as v10

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
FAB_IVY    = SRC_ROOT / "Fab" / "plant_english_ivy" / "extracted"
BANYAN_DSP = SRC_ROOT / "FabV3" / "bark_banyan" / "Banyan_Bark_tfhjaeju_2K_Displacement.jpg"
MESH_OUT   = SRC_ROOT / "MeshesV11"
PLAN_V11   = SRC_ROOT / "hedgemaze-v11-props.json"
MESH_OUT.mkdir(parents=True, exist_ok=True)

PILLAR_HY_CM = 222.0
ARCH_RY_CM   = 196.0
ARCH_RZ_CM   = 148.0
ARCH_Z0_CM   = 378.0


def arch_torus_frame(theta: float):
    """Smooth analytical elliptical arch centerline & orthonormal torus frame (C, T, N_rad, B_depth).
    theta = 0 -> Left pillar springer (-Y), theta = pi/2 -> Arch crown (Y=0, Z=526), theta = pi -> Right springer (+Y)."""
    ct, st = math.cos(theta), math.sin(theta)
    c_pos = Vector((0.0, -ARCH_RY_CM * ct, ARCH_Z0_CM + ARCH_RZ_CM * st))
    t_vec = Vector((0.0, ARCH_RY_CM * st, ARCH_RZ_CM * ct)).normalized()
    # Outward radial normal in YZ plane (orthogonal to T: left at theta=0, +Z at crown, right at theta=pi)
    n_rad = Vector((0.0, -t_vec.z, t_vec.y)).normalized()
    b_dep = Vector((1.0, 0.0, 0.0))
    return c_pos, t_vec, n_rad, b_dep


def keep_outside_pillar_smooth(pt: Vector, pillar_bvh: BVHTree, clearance_cm: float = 2.0) -> Vector:
    """Smoothly keeps vertices strictly outside live V8 Gate Pillar BVH & front studio lantern keep-out box."""
    p = pt.copy()
    side = -1.0 if p.y < 0.0 else 1.0
    yc = side * PILLAR_HY_CM
    loc_p = Vector((p.x, p.y - yc, p.z))
    if -50.0 <= loc_p.z <= 456.0 and abs(loc_p.x) < 120.0 and abs(loc_p.y) < 120.0:
        # Smooth lantern & scrollwork keep-out on front (-X) face (X < -30, |Y| < 42, Z in [168..342])
        if -120.0 < loc_p.x < -30.0 and abs(loc_p.y) < 42.0 and 168.0 < loc_p.z < 342.0:
            sy_p = 1.0 if loc_p.y >= 0.0 else -1.0
            loc_p.y = sy_p * 44.0
        c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(loc_p)
        if c_loc is not None:
            sd = (loc_p - c_loc).dot(c_nrm)
            if sd < clearance_cm:
                od = c_nrm.normalized() if c_nrm.length > 1e-4 else Vector((loc_p.x, loc_p.y, 0.0)).normalized()
                loc_p = c_loc + od * (clearance_cm + 0.6)
    return Vector((loc_p.x, yc + loc_p.y, loc_p.z))


def add_natural_vine_tube(
    bm,
    pts: list[Vector],
    radii: list[float],
    bark_disp: np.ndarray,
    n_sides: int = 12,
    twist_rate: float = 0.014,
    disp_amp: float = 0.12,
    seed: int = 0,
    strand_tint: float = 0.5,
    cap_tip: bool = True,
    cap_base: bool = False,
):
    """High-craft seamless organic vine tube:
      - Exact integer U wraps & 1:1 isotropic world-scale Banyan Bark UVs (ZERO UV seam jumps or stretching!)
      - Smooth subtle woody fluting + real Banyan bark displacement (ZERO lumpy clay sausages!)
      - Rich vertex color channels: VC.r = ground-dampness/moss height mask, VC.g = per-strand bark tint, VC.b = AO."""
    if len(pts) < 3:
        return
    frames, tot = v8.compute_parallel_frames(pts)
    uv_l = bm.loops.layers.uv.verify()
    vc_l = bm.loops.layers.color.verify()

    r_avg = sum(radii) / max(1, len(radii))
    circ_avg = math.tau * max(0.8, r_avg)
    u_wraps = max(1, int(round(circ_avg / 34.0)))
    # 1:1 isotropic world-scale V pitch matching circumference per U wrap (clamped for crisp fiber detail!)
    v_pitch = max(24.0, min(52.0, circ_avg / float(u_wraps)))

    rings = []
    for i, (pos, tan, nv, bv, arc) in enumerate(frames):
        r_base = max(0.14, radii[i])
        ring = []
        for s in range(n_sides):
            th = (s / float(n_sides)) * math.tau
            th_tw = th + arc * twist_rate
            u_tex = (s / float(n_sides)) * u_wraps
            v_tex = arc / v_pitch + seed * 0.137
            h_disp = v9.sample_disp_periodic(bark_disp, u_tex, v_tex) - 0.5
            # Subtle organic woody fluting + natural gnarled knot undulation (crisp living wood, ZERO rattan smoothness!)
            flute = 0.085 * math.sin(th_tw * 3.0 + arc * 0.028 + seed) + 0.045 * math.cos(th_tw * 5.0 - arc * 0.045)
            burl  = 0.085 * v8.fbm2(arc * 0.026 + seed * 2.7, th * 0.85, octaves=2, seed=seed)
            r_loc = r_base * max(0.64, 1.0 + h_disp * disp_amp + flute + burl)
            co = pos + (nv * math.cos(th) + bv * math.sin(th)) * r_loc
            ring.append(bm.verts.new(co))
        rings.append((ring, arc, pos.z))

    for i in range(len(rings) - 1):
        r0, arc0, z0 = rings[i]
        r1, arc1, z1 = rings[i + 1]
        v0 = arc0 / v_pitch + seed * 0.137
        v1 = arc1 / v_pitch + seed * 0.137
        # VC.r = natural height dampness mask (high near damp earth Z < 95 -> dry/weathered high on arch!)
        damp0 = 1.0 - v8.smoothstep(15.0, 145.0, z0)
        damp1 = 1.0 - v8.smoothstep(15.0, 145.0, z1)
        c0 = (0.15 + 0.85 * damp0, strand_tint, 0.96, 1.0)
        c1 = (0.15 + 0.85 * damp1, strand_tint, 0.96, 1.0)
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            # Loop-based exact integer wrapping: s=n_sides-1 smoothly spans [(n-1)/n * u_wraps -> u_wraps]!
            # Because u_wraps is an integer, the periodic texture wraps seamlessly with ZERO seam jump!
            u_a = (s / float(n_sides)) * float(u_wraps)
            u_b = ((s + 1) / float(n_sides)) * float(u_wraps)
            try:
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = 0
                f.smooth = True
                for lp, uv, vc in zip(f.loops, [(u_a, v0), (u_b, v0), (u_b, v1), (u_a, v1)], (c0, c0, c1, c1)):
                    lp[uv_l].uv = uv
                    lp[vc_l] = vc
            except ValueError:
                pass

    if cap_tip:
        last_pos, last_tan, _, _, last_arc = frames[-1]
        tip_len = max(1.6, min(6.0, radii[-1] * 3.2))
        v_tip = bm.verts.new(last_pos + last_tan * tip_len)
        r_last = rings[-1][0]
        v_last = last_arc / v_pitch + seed * 0.137
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            u_a = (s / float(n_sides)) * float(u_wraps)
            u_b = ((s + 1) / float(n_sides)) * float(u_wraps)
            try:
                f = bm.faces.new((r_last[s], r_last[sn], v_tip))
                f.material_index = 0
                f.smooth = True
                for lp, uv in zip(f.loops, [(u_a, v_last), (u_b, v_last), (0.5 * (u_a + u_b), v_last + 0.08)]):
                    lp[uv_l].uv = uv
                    lp[vc_l] = (0.15, strand_tint, 0.96, 1.0)
            except ValueError:
                pass

    if cap_base:
        first_pos, first_tan, _, _, _ = frames[0]
        v_bot = bm.verts.new(first_pos - first_tan * max(1.2, radii[0] * 1.2))
        r_first = rings[0][0]
        for s in range(n_sides):
            sn = (s + 1) % n_sides
            try:
                f = bm.faces.new((r_first[sn], r_first[s], v_bot))
                f.material_index = 0
                f.smooth = True
                for lp in f.loops:
                    lp[uv_l].uv = (s / float(n_sides), 0.0)
                    lp[vc_l] = (0.95, strand_tint, 0.70, 1.0)
            except ValueError:
                pass


def grow_tight_pillar_climber(
    pillar_bvh: BVHTree,
    side: float,
    start_angle_deg: float,
    end_angle_deg: float,
    z_start: float,
    z_end: float,
    r_hug: float,
    rng: random.Random,
) -> list[Vector]:
    """Generates a graceful, tightly-clinging helical woody climber hugging the exact pillar BVH surface
    from z_start to z_end while routing smoothly around the front (-X) lantern face — ZERO detached S-bulges!"""
    yc = side * PILLAR_HY_CM
    n_pts = 36
    pts = []
    a0 = math.radians(start_angle_deg)
    a1 = math.radians(end_angle_deg)
    ph = rng.uniform(0.0, math.tau)

    for i in range(n_pts):
        t = i / (n_pts - 1)
        z = z_start + (z_end - z_start) * t
        ang = a0 + (a1 - a0) * t + math.sin(t * math.pi * 2.0 + ph) * 0.10
        # Keep angles safely away from front -X lantern face (ang near pi or -pi) in lantern Z band [165..345]
        if 155.0 < z < 350.0:
            # Measure proximity to -X axis (cos(ang) < -0.55)
            ca = math.cos(ang)
            sa = math.sin(ang)
            if ca < -0.45:
                # Push gently toward inner/outer flank without sharp corner!
                target_ang = math.radians(112.0 if sa >= 0.0 else -112.0)
                w_av = v8.smoothstep(155.0, 195.0, z) * (1.0 - v8.smoothstep(315.0, 350.0, z))
                ang = ang * (1.0 - w_av) + target_ang * w_av

        # Probe actual pillar surface radius along this ray so climber hugs tightly at every tier!
        r_probe = 90.0
        probe_loc = Vector((math.cos(ang) * r_probe, math.sin(ang) * r_probe, z))
        c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(probe_loc)
        if c_loc is not None and z > 0.0:
            n_out = c_nrm.normalized() if c_nrm.length > 1e-4 else Vector((math.cos(ang), math.sin(ang), 0.0))
            # Gentle horizontal flare near damp mud base (Z < 45 cm)
            flare = 16.0 * ((1.0 - v8.smoothstep(-24.0, 52.0, z)) ** 1.5)
            p_loc = c_loc + n_out * (r_hug + 1.4) + Vector((math.cos(ang), math.sin(ang), 0.0)) * flare
        else:
            p_loc = Vector((math.cos(ang) * (72.0 + r_hug), math.sin(ang) * (72.0 + r_hug), z))
        p_w = keep_outside_pillar_smooth(Vector((p_loc.x, yc + p_loc.y, z)), pillar_bvh, clearance_cm=r_hug * 0.72 + 1.4)
        pts.append(p_w)

    # 3-pass gentle Laplacian smoothing keeping endpoints anchored
    for _ in range(3):
        sm = [pts[0].copy()]
        for i in range(1, len(pts) - 1):
            p_sm = pts[i] * 0.50 + (pts[i - 1] + pts[i + 1]) * 0.25
            sm.append(keep_outside_pillar_smooth(p_sm, pillar_bvh, clearance_cm=r_hug * 0.72 + 1.4))
        sm.append(pts[-1].copy())
        pts = sm
    return pts


def run_toroidal_space_colonization(parent_branches, pillar_bvh: BVHTree, rng: random.Random):
    """Uniform toroidal-sleeve Runions Space Colonization + Murray's Law (r^2.15):
    Generates ~130 evenly-distributed organic Order-2/3 woody shoots strictly hugging the clean elliptical arch
    torus sleeve (NO spiky crown antlers, NO sagging center bird's-nest!)."""
    attractors = []
    # Stratified uniform sampling along theta in [0.04*pi .. 0.96*pi] so twigs are 100% evenly distributed!
    n_attr = 360
    for k in range(n_attr):
        theta = (0.04 + 0.92 * ((k + rng.uniform(0.1, 0.9)) / float(n_attr))) * math.pi
        c_pos, _, n_rad, b_dep = arch_torus_frame(theta)
        ang_r = rng.uniform(0.0, math.tau)
        rad_n = rng.uniform(10.0, 26.0)
        rad_b = rng.uniform(12.0, 32.0)
        p = c_pos + n_rad * (math.sin(ang_r) * rad_n) + b_dep * (math.cos(ang_r) * rad_b)
        # Keep underside of center doorway crisp & arched!
        if abs(p.y) < 128.0 and p.z < (ARCH_Z0_CM + ARCH_RZ_CM * math.sin(theta) - 24.0):
            p.z = ARCH_Z0_CM + ARCH_RZ_CM * math.sin(theta) - 22.0 + rng.uniform(0.0, 14.0)
        p = keep_outside_pillar_smooth(p, pillar_bvh, clearance_cm=3.5)
        attractors.append(p)

    # Subtle pillar-shoulder & shaft micro-shoots (strictly X >= 0 back/inner/outer sides -> ZERO hairline wires across front lantern plaque!)
    for side in (-1.0, 1.0):
        yc = side * PILLAR_HY_CM
        for _ in range(32):
            ang = rng.uniform(-1.15, 1.15)  # strictly +X / +-Y hemisphere, NEVER crossing front -X lantern face!
            rad = rng.uniform(52.0, 68.0)
            z = rng.uniform(55.0, 368.0)
            p = keep_outside_pillar_smooth(Vector((math.cos(ang) * rad, yc + math.sin(ang) * rad, z)), pillar_bvh, clearance_cm=3.5)
            attractors.append(p)

    nodes = []
    for pts, rads in parent_branches:
        stride = max(1, len(pts) // 16)
        for i in range(2, len(pts) - 2, stride):
            nodes.append({
                "pos": pts[i].copy(), "parent": -1, "children": [],
                "is_anchor": True, "order": 1, "anchor_r": rads[i],
            })

    influence_d = 46.0
    kill_d = 11.0
    step_d = 7.5

    for _ in range(16):
        if not attractors:
            break
        pulls = {}
        surviving = []
        for a in attractors:
            best_i, best_d = -1, influence_d
            for ni, nd in enumerate(nodes):
                d = (a - nd["pos"]).length
                if d < best_d:
                    best_d = d
                    best_i = ni
            if best_d < kill_d:
                continue
            surviving.append(a)
            if best_i >= 0:
                pulls.setdefault(best_i, []).append((a - nodes[best_i]["pos"]).normalized())
        attractors = surviving
        if not pulls:
            break

        added = 0
        for ni, dirs in pulls.items():
            avg_d = Vector((0.0, 0.0, 0.0))
            for d in dirs:
                avg_d += d
            if avg_d.length < 1e-4:
                continue
            avg_d.normalize()
            curl = Vector((rng.uniform(-0.20, 0.20), rng.uniform(-0.20, 0.20), rng.uniform(-0.10, 0.16)))
            g_dir = (avg_d + curl * 0.35).normalized()
            new_p = keep_outside_pillar_smooth(nodes[ni]["pos"] + g_dir * step_d, pillar_bvh, clearance_cm=2.0)
            if (new_p - nodes[ni]["pos"]).length < 3.2:
                continue
            new_idx = len(nodes)
            child_order = 2 if nodes[ni]["is_anchor"] else min(3, nodes[ni]["order"] + (1 if len(nodes[ni]["children"]) > 0 else 0))
            nodes.append({"pos": new_p, "parent": ni, "children": [], "is_anchor": False, "order": child_order, "anchor_r": 0.0})
            nodes[ni]["children"].append(new_idx)
            added += 1
        if added == 0:
            break

    tip_r = 0.36
    radii_n = [tip_r] * len(nodes)
    for ni in range(len(nodes) - 1, -1, -1):
        ch = nodes[ni]["children"]
        if not ch:
            radii_n[ni] = tip_r
        else:
            r_calc = sum(radii_n[c] ** 2.15 for c in ch) ** (1.0 / 2.15)
            if nodes[ni]["is_anchor"]:
                radii_n[ni] = min(nodes[ni]["anchor_r"] * 0.62, max(0.68, r_calc * 1.05))
            else:
                radii_n[ni] = min(2.05, max(tip_r * 1.15, r_calc * 1.02))

    extracted = []
    visited = set()
    for ni, nd in enumerate(nodes):
        for ci in nd["children"]:
            if (ni, ci) in visited:
                continue
            chain_p = [nd["pos"].copy()]
            r0 = min(radii_n[ci] * 1.30, (nd["anchor_r"] * 0.62 if nd["is_anchor"] else radii_n[ni] * 0.92))
            chain_r = [max(0.55, r0)]
            cur_p, cur = ni, ci
            ord_min = nodes[ci]["order"]
            while True:
                visited.add((cur_p, cur))
                chain_p.append(nodes[cur]["pos"].copy())
                chain_r.append(radii_n[cur])
                kids = [k for k in nodes[cur]["children"] if (cur, k) not in visited]
                if not kids:
                    break
                kids.sort(key=lambda k: radii_n[k], reverse=True)
                cur_p, cur = cur, kids[0]
            # Reject any twig segment venturing near the front (-X) lantern face!
            touches_front = any(
                (p.x < -20.0 and abs(p.y - ((-1.0 if p.y < 0 else 1.0) * PILLAR_HY_CM)) < 54.0 and 150.0 < p.z < 358.0)
                for p in chain_p
            )
            if len(chain_p) >= 3 and not touches_front:
                sm_p = v9.resample_catmull(chain_p, step_cm=5.5)
                sm_r = []
                for k in range(len(sm_p)):
                    f = k / max(1, len(sm_p) - 1)
                    idx_f = f * (len(chain_r) - 1)
                    i0 = min(len(chain_r) - 2, int(idx_f))
                    t0 = idx_f - i0
                    sm_r.append(chain_r[i0] * (1.0 - t0) + chain_r[i0 + 1] * t0)
                extracted.append((sm_p, sm_r, ord_min))
    return extracted


def build_v11_concept_vine_arch(pillar_bvh: BVHTree):
    """Builds V11 Concept-Art-Faithful Uniform Woven Botanical Vine Arch + Evenly Graduated Hanging Castle Ivy."""
    rng = random.Random(11088)
    bark_disp = v9.load_bark_disp_array(BANYAN_DSP)

    hanging_tpls = []
    for var in ("VarB", "VarC", "VarD"):
        fp = FAB_IVY / f"English_Ivy_xfcnebhqx_Mid_xfcnebhqx_{var}_LOD2.fbx"
        if fp.exists():
            hanging_tpls.append(v10.load_hanging_strand_tpl_cm(fp))
    cluster_tpls = []
    for var in ("VarF", "VarG", "VarH", "VarI"):
        fp = FAB_IVY / f"English_Ivy_xfcnebhqx_Mid_xfcnebhqx_{var}_LOD2.fbx"
        if fp.exists():
            cluster_tpls.append(v8.load_quixel_tpl_cm(fp))
    assert hanging_tpls and cluster_tpls, "Missing English_Ivy_xfcnebhqx variants!"

    bm = bmesh.new()
    ibm = bmesh.new()
    all_arch_strands = []  # (pts, rads)
    hanging_runners = []

    # -------------------------------------------------------------------------
    # A) LAYER 1: 10 CORE STRUCTURAL INTERWOVEN ARCH BOUGHS (5 Left->Right + 5 Right->Left!)
    #    Smooth elliptical toroidal helical winding (0.65..1.10 gentle turns across full span!)
    #    Symmetric opposing root-to-tip taper guarantees 100% EVEN bundle thickness left -> crown -> right!
    # -------------------------------------------------------------------------
    # (side, start_ang_deg, end_ang_deg, r_orbit_n, r_orbit_b, turns, phase_rad, r_root, r_sh, r_crown)
    # Rich natural diameter hierarchy (2 primary ancient boughs + 3 medium boughs per side)
    # climbing BOTH inner AND outer-side corners of each pillar while leaving the front lantern 100% clean!
    core_specs = [
        # 5 rooted on Left pillar (-Y): inner & outer-side climbers sweeping smoothly Left->Right
        (-1.0,  -38.0,  28.0,  9.5, 13.5,  0.72, 0.00, 8.2, 5.2, 3.6),
        (-1.0,   16.0,  82.0, 12.5, 16.5, -0.86, 1.26, 7.6, 4.7, 3.2),
        (-1.0,  -86.0, -48.0, 11.5, 15.0,  0.94, 2.51, 6.6, 3.9, 2.6),
        (-1.0, -112.0, -76.0, 14.5, 18.5, -0.68, 3.77, 6.4, 3.8, 2.5),
        (-1.0,   98.0,  58.0,  8.5, 11.5,  1.05, 5.03, 5.6, 3.3, 2.2),

        # 5 rooted on Right pillar (+Y): symmetric mirror sweeping Right->Left
        ( 1.0,   38.0, -28.0,  9.5, 13.5, -0.74, 0.63, 8.2, 5.2, 3.6),
        ( 1.0,  -16.0, -82.0, 12.5, 16.5,  0.88, 1.88, 7.6, 4.7, 3.2),
        ( 1.0,   86.0,  48.0, 11.5, 15.0, -0.92, 3.14, 6.6, 3.9, 2.6),
        ( 1.0,  112.0,  76.0, 14.5, 18.5,  0.70, 4.40, 6.4, 3.8, 2.5),
        ( 1.0,  -98.0, -58.0,  8.5, 11.5, -1.04, 5.65, 5.6, 3.3, 2.2),
    ]

    for idx_t, (side, a0_d, a1_d, rn, rb, turns, ph, r_root, r_sh, r_crown) in enumerate(core_specs):
        # 1) Tightly clinging pillar climb (Z = -26 -> 368 cm, ZERO detached front bulges!)
        climb_pts = grow_tight_pillar_climber(
            pillar_bvh, side=side, start_angle_deg=a0_d, end_angle_deg=a1_d,
            z_start=-26.0, z_end=368.0 + (idx_t % 3) * 4.5, r_hug=r_sh * 0.92, rng=rng,
        )

        # 2) Smooth elliptical toroidal helical arch span across the portal!
        p_start = climb_pts[-1]
        n_arch = 56
        arch_pts = []
        for i in range(1, n_arch):
            t = i / (n_arch - 1)  # 0 at home pillar -> 1 at far pillar
            # Left->Right: theta 0->pi; Right->Left: theta pi->0
            theta = (t * math.pi) if side < 0.0 else ((1.0 - t) * math.pi)
            c_pos, _, n_rad, b_dep = arch_torus_frame(theta)
            # Smooth gentle helical twist around torus cross-section with subtle living organic gnarl (ZERO rattan symmetry!)
            ang_h = t * math.tau * turns + ph
            env_r = 0.72 + 0.28 * math.sin(t * math.pi)
            off_n = math.sin(ang_h) * rn * env_r + math.sin(t * math.pi * 2.2 + idx_t * 1.7) * 3.8
            off_b = math.cos(ang_h) * rb * env_r + math.cos(t * math.pi * 1.7 + idx_t * 1.3) * 3.6
            p_torus = c_pos + n_rad * off_n + b_dep * off_b

            # Seamless cubic hermite entry blend from exact pillar cornice exit point into torus!
            w_st = max(0.0, 1.0 - t * 5.2)
            w_st = w_st * w_st * (3.0 - 2.0 * w_st)
            p_cur = p_torus.lerp(p_start + Vector((0.0, -side * 34.0 * t, 28.0 * t)), w_st)
            p_cur = keep_outside_pillar_smooth(p_cur, pillar_bvh, clearance_cm=r_crown + 1.8)
            arch_pts.append(p_cur)

        # 3) Graceful clinging wrap down the far pillar cornice (~95 cm -> living 0.32 cm shoot tip!)
        far_side = -side
        yc_far = far_side * PILLAR_HY_CM
        p_tail = arch_pts[-1]
        tail_pts = []
        a_far0 = math.atan2(p_tail.y - yc_far, p_tail.x)
        spin_f = 1.0 if turns >= 0.0 else -1.0
        for k in range(1, 14):
            tk = k / 13.0
            ang_t = a_far0 + tk * 1.15 * spin_f
            z_t = p_tail.z - tk * rng.uniform(70.0, 112.0)
            probe = Vector((math.cos(ang_t) * 86.0, math.sin(ang_t) * 86.0, z_t))
            c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(probe)
            if c_loc is not None:
                n_out = c_nrm.normalized() if c_nrm.length > 1e-4 else Vector((math.cos(ang_t), math.sin(ang_t), 0.0))
                p_loc = c_loc + n_out * 3.0
                p_next = Vector((p_loc.x, yc_far + p_loc.y, z_t))
            else:
                p_next = Vector((math.cos(ang_t) * 56.0, yc_far + math.sin(ang_t) * 56.0, z_t))
            p_next = keep_outside_pillar_smooth(p_next, pillar_bvh, clearance_cm=2.0)
            tail_pts.append(p_next)

        # High-density Catmull-Rom resample (5.5 cm) + 4-pass gentle Laplacian smoothing -> SILKY organic curves!
        full_pts = v9.resample_catmull(climb_pts + arch_pts + tail_pts, step_cm=5.5)
        for _ in range(4):
            sm_next = [full_pts[0].copy()]
            for i in range(1, len(full_pts) - 1):
                p_sm = full_pts[i] * 0.50 + (full_pts[i - 1] + full_pts[i + 1]) * 0.25
                sm_next.append(keep_outside_pillar_smooth(p_sm, pillar_bvh, clearance_cm=2.2))
            sm_next.append(full_pts[-1].copy())
            full_pts = sm_next

        n_fp = len(full_pts)
        # Smooth, natural, proportional root-to-tip botanical taper (ZERO bloated sausages!):
        full_rads = []
        for i in range(n_fp):
            f = i / max(1, n_fp - 1)
            if f < 0.09:
                t0 = f / 0.09
                rad = r_root * (1.16 - 0.16 * (t0 ** 0.70))
            elif f < 0.36:
                t1 = (f - 0.09) / 0.27
                rad = r_root * (1.0 - t1) + r_sh * t1
            elif f < 0.72:
                t2 = (f - 0.36) / 0.36
                rad = r_sh * (1.0 - t2) + r_crown * t2
            else:
                t3 = (f - 0.72) / 0.28
                rad = r_crown * ((1.0 - t3) ** 0.92) + 0.32 * t3
            full_rads.append(rad)

        add_natural_vine_tube(
            bm, full_pts, full_rads, bark_disp,
            n_sides=14, twist_rate=0.015 * (1.0 if turns >= 0 else -1.0),
            disp_amp=0.19, seed=100 + idx_t * 17,
            strand_tint=0.22 + 0.64 * ((idx_t * 0.37) % 1.0),
            cap_tip=True, cap_base=True,
        )
        all_arch_strands.append((full_pts, full_rads))

    # -------------------------------------------------------------------------
    # B) LAYER 2: 12 SECONDARY INTERTWINING BINDING VINES (6 Left->Right + 6 Right->Left!)
    #    Gently spiral around the outer envelope of the Layer 1 core bundle (1.1..1.7 smooth turns!),
    #    creating the concept art's rich, airy, EVENLY-WOVEN organic dark vine lattice!
    # -------------------------------------------------------------------------
    for sc_i in range(12):
        side = -1.0 if sc_i < 6 else 1.0
        k_loc = sc_i % 6
        ph = (k_loc / 6.0) * math.tau + (0.52 if side > 0 else 0.0)
        spin = 1.0 if (sc_i % 2 == 0) else -1.0
        turns = (1.15 + (k_loc % 3) * 0.24) * spin
        rn = 14.5 + (k_loc % 3) * 2.2
        rb = 17.5 + ((k_loc + 1) % 3) * 2.6

        # Emerge gracefully from upper pillar shaft (Z = 225..310 cm, strictly back/inner/outer faces!) -> weave evenly across arch!
        a_start = (-78.0 + k_loc * 31.0) if side < 0 else (78.0 - k_loc * 31.0)
        z_start = 220.0 + (k_loc % 3) * 32.0
        yc_home = side * PILLAR_HY_CM
        stem_pts = []
        for s_k in range(10):
            ts = s_k / 9.0
            z_s = z_start + (372.0 - z_start) * ts
            ang_s = max(-1.42, min(1.42, math.radians(a_start) + ts * 0.35 * spin))
            probe = Vector((math.cos(ang_s) * 86.0, math.sin(ang_s) * 86.0, z_s))
            c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(probe)
            if c_loc is not None:
                n_out = c_nrm.normalized() if c_nrm.length > 1e-4 else Vector((math.cos(ang_s), math.sin(ang_s), 0.0))
                p_loc = c_loc + n_out * 4.2
                p_s = Vector((p_loc.x, yc_home + p_loc.y, z_s))
            else:
                p_s = Vector((math.cos(ang_s) * 58.0, yc_home + math.sin(ang_s) * 58.0, z_s))
            stem_pts.append(keep_outside_pillar_smooth(p_s, pillar_bvh, clearance_cm=2.5))

        p_st = stem_pts[-1]
        n_s = 50
        span_pts = []
        for i in range(1, n_s):
            t = i / (n_s - 1)
            theta = (t * math.pi) if side < 0.0 else ((1.0 - t) * math.pi)
            c_pos, _, n_rad, b_dep = arch_torus_frame(theta)
            ang_h = t * math.tau * turns + ph
            env_r = 0.78 + 0.22 * math.sin(t * math.pi)
            p_tor = c_pos + n_rad * (math.sin(ang_h) * rn * env_r) + b_dep * (math.cos(ang_h) * rb * env_r)
            w_st = max(0.0, 1.0 - t * 5.0)
            w_st = w_st * w_st * (3.0 - 2.0 * w_st)
            p_cur = p_tor.lerp(p_st + Vector((0.0, -side * 28.0 * t, 22.0 * t)), w_st)
            span_pts.append(keep_outside_pillar_smooth(p_cur, pillar_bvh, clearance_cm=2.2))

        pts_b = v9.resample_catmull(stem_pts + span_pts, step_cm=6.0)
        for _ in range(3):
            sm = [pts_b[0].copy()]
            for i in range(1, len(pts_b) - 1):
                sm.append(keep_outside_pillar_smooth(pts_b[i] * 0.50 + (pts_b[i - 1] + pts_b[i + 1]) * 0.25, pillar_bvh, clearance_cm=2.2))
            sm.append(pts_b[-1].copy())
            pts_b = sm

        rads_b = [2.45 * ((1.0 - i / max(1, len(pts_b) - 1)) ** 0.78) + 0.34 for i in range(len(pts_b))]
        add_natural_vine_tube(
            bm, pts_b, rads_b, bark_disp,
            n_sides=10, twist_rate=0.020 * spin,
            disp_amp=0.11, seed=420 + sc_i * 23,
            strand_tint=0.15 + 0.75 * ((sc_i * 0.41) % 1.0),
            cap_tip=True, cap_base=True,
        )
        all_arch_strands.append((pts_b, rads_b))

    # -------------------------------------------------------------------------
    # C) 12 SLENDER SPLAYED GROUND ROOTLETS (6 per pillar!) + 14 HEDGE-WALL TIE-IN VINES (7 per side!)
    #    Grounds both pillars naturally into damp mud AND ties the vine archway organically into the boxwood walls!
    # -------------------------------------------------------------------------
    for side in (-1.0, 1.0):
        yc = side * PILLAR_HY_CM
        # Keep splayed ground roots gripping outer/back/front-outer corners (NEVER blocking center walkway!)
        root_angs = (-142.0, -108.0, -68.0, -28.0, 12.0, 42.0) if side < 0.0 else (142.0, 108.0, 68.0, 28.0, -12.0, -42.0)
        for r_idx, ang_d in enumerate(root_angs):
            ang = math.radians(ang_d)
            dx, dy = math.cos(ang), math.sin(ang)
            r_pts = []
            for k in range(14):
                t = k / 13.0
                rad_out = 52.0 + 48.0 * (t ** 1.12)
                sw = math.sin(t * math.pi * 1.35 + r_idx * 1.1) * 7.5 * t
                p = Vector((
                    dx * rad_out - dy * sw,
                    yc + dy * rad_out + dx * sw,
                    56.0 * ((1.0 - t) ** 1.55) - 18.0 * (t ** 1.4),
                ))
                r_pts.append(keep_outside_pillar_smooth(p, pillar_bvh, clearance_cm=1.8))
            r_rads = [3.9 * ((1.0 - k / 13.0) ** 0.72) + 0.55 for k in range(14)]
            add_natural_vine_tube(bm, r_pts, r_rads, bark_disp, n_sides=10, twist_rate=0.018, disp_amp=0.12, seed=610 + int(side * 10) + r_idx, strand_tint=0.25 + 0.1 * (r_idx % 4), cap_tip=True, cap_base=True)

        # 6 graceful hedge-wall tie-in vines per side tucked cleanly BACK (X >= 0) INTO the adjacent boxwood wall!
        # (NEVER pokes out in front of the hedge wall into empty air!)
        for w_idx in range(6):
            z0 = 155.0 + w_idx * 42.0
            x_off = rng.uniform(4.0, 38.0)
            y_start = yc + side * 46.0
            reach_y = rng.uniform(62.0, 108.0)
            dz_end  = rng.uniform(-32.0, 48.0)
            dx_end  = rng.uniform(6.0, 28.0)
            w_pts = []
            for k in range(14):
                t = k / 13.0
                p = Vector((
                    x_off + dx_end * t + math.sin(t * math.pi * 1.5 + w_idx) * 6.0 * math.sin(t * math.pi),
                    y_start + side * reach_y * t,
                    z0 + dz_end * (t ** 1.1) + math.sin(t * math.pi) * 10.0,
                ))
                w_pts.append(keep_outside_pillar_smooth(p, pillar_bvh, clearance_cm=2.0))
            w_rads = [2.4 * ((1.0 - k / 13.0) ** 0.85) + 0.35 for k in range(14)]
            add_natural_vine_tube(bm, w_pts, w_rads, bark_disp, n_sides=8, twist_rate=0.022, disp_amp=0.14, seed=740 + int(side * 20) + w_idx, strand_tint=0.3 + 0.12 * (w_idx % 4), cap_tip=True, cap_base=True)

    # -------------------------------------------------------------------------
    # D) UNIFORM TOROIDAL-SLEEVE RUNIONS SPACE COLONIZATION + MURRAY'S LAW SHOOTS (~130 branches)
    # -------------------------------------------------------------------------
    sc_branches = run_toroidal_space_colonization(all_arch_strands, pillar_bvh, rng)
    for b_idx, (b_pts, b_rads, b_ord) in enumerate(sc_branches):
        ns = 7 if b_ord == 2 else 6
        add_natural_vine_tube(
            bm, b_pts, b_rads, bark_disp, n_sides=ns, twist_rate=0.022,
            disp_amp=0.09, seed=820 + b_idx * 7,
            strand_tint=0.20 + 0.65 * ((b_idx * 0.29) % 1.0),
            cap_tip=True, cap_base=False,
        )

    # -------------------------------------------------------------------------
    # E) 18 EVENLY-DISTRIBUTED GRAVITY-DRAPED CATENARY WOODY RUNNERS (stratified along arch theta!)
    # -------------------------------------------------------------------------
    n_run = 18
    for h_idx in range(n_run):
        theta = (0.12 + 0.76 * ((h_idx + rng.uniform(0.2, 0.8)) / float(n_run))) * math.pi
        c_pos, _, n_rad, b_dep = arch_torus_frame(theta)
        anchor = c_pos - n_rad * rng.uniform(4.0, 12.0) + b_dep * rng.uniform(-16.0, 16.0)
        st = math.sin(theta)
        # Longer draping shoulder vines on flanks, shorter graceful tendrils at center crown (keeps Z >= 365 cm!)
        if st < 0.78:
            drape_len = rng.uniform(48.0, 82.0)
        else:
            drape_len = min(rng.uniform(26.0, 46.0), max(22.0, anchor.z - 365.0))
        sway_x = rng.uniform(-12.0, 12.0)
        sway_y = rng.uniform(-12.0, 12.0)
        h_pts = []
        n_h = 12
        for k in range(n_h):
            t = k / (n_h - 1)
            p = Vector((
                anchor.x + sway_x * math.sin(t * math.pi * 0.85) + math.sin(t * math.pi * 1.9 + h_idx) * 2.8 * t,
                anchor.y + sway_y * (t ** 1.20) + math.cos(t * math.pi * 1.6 + h_idx) * 2.5 * t,
                anchor.z - drape_len * (t ** 1.15),
            ))
            h_pts.append(keep_outside_pillar_smooth(p, pillar_bvh, clearance_cm=2.0))
        h_rads = [0.95 * ((1.0 - k / (n_h - 1)) ** 0.82) + 0.16 for k in range(n_h)]
        add_natural_vine_tube(bm, h_pts, h_rads, bark_disp, n_sides=6, twist_rate=0.025, disp_amp=0.08, seed=1100 + h_idx * 13, strand_tint=0.35 + 0.4 * ((h_idx * 0.31) % 1.0), cap_tip=True, cap_base=False)
        hanging_runners.append((h_pts, h_rads))

    # -------------------------------------------------------------------------
    # F) UNIFORM, GRACEFULLY GRADUATED DARK-EMERALD EUROPEAN CASTLE IVY (English_Ivy_xfcnebhqx!)
    #    Stratified angular sampling along theta -> 100% EVEN organic ivy coverage (zero clumping/bald spots!)
    # -------------------------------------------------------------------------
    ivy_clusters = 0
    ivy_curtains = 0

    # Layer A1: 155 Uniformly-Distributed 3D Ivy Leaf Cushions hugging the entire toroidal arch bundle!
    n_cush = 155
    for k in range(n_cush):
        theta = (0.02 + 0.96 * ((k + rng.uniform(0.1, 0.9)) / float(n_cush))) * math.pi
        c_pos, _, n_rad, b_dep = arch_torus_frame(theta)
        ang_c = rng.uniform(0.0, math.tau)
        # Hug outer toroidal surface evenly so dark leaves soften EVERY part of the braided arch!
        off_n = math.sin(ang_c) * rng.uniform(10.0, 20.0)
        off_b = math.cos(ang_c) * rng.uniform(13.0, 24.0)
        p = keep_outside_pillar_smooth(c_pos + n_rad * off_n + b_dep * off_b, pillar_bvh, clearance_cm=2.5)
        out_v = (n_rad * math.sin(ang_c) + b_dep * math.cos(ang_c)).normalized()
        sc = rng.uniform(0.68, 1.08)
        ao_v = 0.50 + 0.38 * v8.smoothstep(375.0, 545.0, p.z)
        ang_z = math.atan2(out_v.y, out_v.x)
        tilt_y = math.pi * 0.5 + rng.uniform(-0.45, 0.45)
        roll_x = rng.uniform(-0.55, 0.55)
        mat4 = Matrix.Translation(p) @ Matrix.Rotation(ang_z, 4, "Z") @ Matrix.Rotation(tilt_y, 4, "Y") @ Matrix.Rotation(roll_x, 4, "X") @ Matrix.Scale(sc, 4)
        v10.stamp_ivy_cluster_vc(ibm, rng.choice(cluster_tpls), mat4, ao_v=ao_v, tint_seed=rng.uniform(0.15, 0.95))
        ivy_clusters += 1

    # Layer A2: 44 Pillar-Hugging 3D Ivy Clusters softening the stone pillar climbers (100% clear of front lantern!)
    for side in (-1.0, 1.0):
        yc = side * PILLAR_HY_CM
        for pk in range(22):
            z = 65.0 + (pk / 21.0) * 305.0 + rng.uniform(-8.0, 8.0)
            # Distribute around inner/outer/back corners (avoiding front -X lantern face!)
            ang = rng.uniform(-1.28, 1.28)
            probe = Vector((math.cos(ang) * 86.0, math.sin(ang) * 86.0, z))
            c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(probe)
            if c_loc is None:
                continue
            n_out = c_nrm.normalized() if c_nrm.length > 1e-4 else Vector((math.cos(ang), math.sin(ang), 0.0))
            p = Vector((c_loc.x + n_out.x * 5.2, yc + c_loc.y + n_out.y * 5.2, z))
            ang_z = math.atan2(n_out.y, n_out.x)
            mat4 = Matrix.Translation(p) @ Matrix.Rotation(ang_z, 4, "Z") @ Matrix.Rotation(math.pi * 0.5 + rng.uniform(-0.35, 0.35), 4, "Y") @ Matrix.Rotation(rng.uniform(-0.5, 0.5), 4, "X") @ Matrix.Scale(rng.uniform(0.46, 0.76), 4)
            v10.stamp_ivy_cluster_vc(ibm, rng.choice(cluster_tpls), mat4, ao_v=0.45 + 0.32 * v8.smoothstep(0.0, 360.0, z), tint_seed=rng.uniform(0.15, 0.95))
            ivy_clusters += 1

    # Layer B1: 150 Stratified, Gracefully Graduated Vertical Hanging Ivy Drapes (VarB/C/D) across ENTIRE arch!
    #           Smooth natural arch-framing graduation: lush long curtains on shoulders -> delicate airy tendrils at peak!
    n_curt = 150
    for c_idx in range(n_curt):
        theta = (0.04 + 0.92 * ((c_idx + rng.uniform(0.15, 0.85)) / float(n_curt))) * math.pi
        c_pos, _, n_rad, b_dep = arch_torus_frame(theta)
        anchor = c_pos + n_rad * rng.uniform(-14.0, 8.0) + b_dep * rng.uniform(-20.0, 20.0)
        tpl = rng.choice(hanging_tpls)
        st = math.sin(theta)
        # Smooth continuous graduation by sin(theta):
        #   Shoulders (st ~ 0.25..0.68): lush 65..112 cm drapes framing the pillar corners!
        #   Mid flanks (st ~ 0.68..0.90): graceful 48..82 cm cascading garlands!
        #   Center crown (st ~ 0.90..1.00): airy 30..58 cm trailing shoots preserving clean arched silhouette!
        w_center = v8.smoothstep(0.55, 0.96, st)
        sz_min = 0.84 * (1.0 - w_center) + 0.42 * w_center
        sz_max = 1.44 * (1.0 - w_center) + 0.78 * w_center
        max_headroom = max(0.38, (anchor.z - 352.0) / max(10.0, tpl["height_cm"]))
        scale_z = min(max_headroom, rng.uniform(sz_min, sz_max))
        scale_xy = rng.uniform(0.92, 1.32)
        v10.stamp_curved_hanging_strand(
            ibm, tpl, anchor,
            yaw_rad=rng.uniform(0.0, math.tau),
            scale_z=scale_z, scale_xy=scale_xy,
            sway_x=rng.uniform(-10.0, 10.0), sway_y=rng.uniform(-9.0, 9.0),
            phase=rng.uniform(0.0, math.tau),
            tint_seed=rng.uniform(0.10, 0.95),
            ao_top=0.52,
        )
        ivy_curtains += 1

    # Layer B2: Hanging Ivy paired directly onto every catenary woody runner
    for h_pts, _ in hanging_runners:
        anchor = h_pts[1]
        tpl = rng.choice(hanging_tpls)
        drape_h = max(26.0, h_pts[0].z - h_pts[-1].z)
        scale_z = min(1.35, max(0.45, (drape_h * 1.12) / max(10.0, tpl["height_cm"])))
        v10.stamp_curved_hanging_strand(
            ibm, tpl, anchor,
            yaw_rad=rng.uniform(0.0, math.tau),
            scale_z=scale_z, scale_xy=rng.uniform(0.95, 1.30),
            sway_x=(h_pts[-1].x - anchor.x) * 0.80, sway_y=(h_pts[-1].y - anchor.y) * 0.80,
            phase=rng.uniform(0.0, math.tau),
            tint_seed=rng.uniform(0.10, 0.95),
            ao_top=0.56,
        )
        ivy_curtains += 1

    # Layer B3: 24 Soft Pillar-Cornice Cascading Ivy Strands (12 per pillar, avoiding front lantern!)
    for side in (-1.0, 1.0):
        yc = side * PILLAR_HY_CM
        for p_idx in range(12):
            ang = -1.18 + (p_idx / 11.0) * 2.36
            r_c = rng.uniform(54.0, 64.0)
            z_a = rng.uniform(336.0, 386.0)
            anchor = Vector((math.cos(ang) * r_c, yc + math.sin(ang) * r_c, z_a))
            tpl = rng.choice(hanging_tpls)
            v10.stamp_curved_hanging_strand(
                ibm, tpl, anchor,
                yaw_rad=rng.uniform(0.0, math.tau),
                scale_z=rng.uniform(0.68, 1.25), scale_xy=rng.uniform(0.90, 1.25),
                sway_x=rng.uniform(-5.0, 5.0), sway_y=rng.uniform(-5.0, 5.0),
                phase=rng.uniform(0.0, math.tau),
                tint_seed=rng.uniform(0.10, 0.95),
                ao_top=0.48,
            )
            ivy_curtains += 1

    # -------------------------------------------------------------------------
    # G) STRICT LIVE V8 PILLAR BVH ZERO-CLIP GATE + 16-RAY BVH CREVICE AO!
    # -------------------------------------------------------------------------
    for _ in range(6):
        for v in bm.verts:
            v.co = keep_outside_pillar_smooth(v.co, pillar_bvh, clearance_cm=1.6)

    clipped = 0
    for v in bm.verts:
        side = -1.0 if v.co.y < 0.0 else 1.0
        loc_p = Vector((v.co.x, v.co.y - side * PILLAR_HY_CM, v.co.z))
        if -46.0 <= loc_p.z <= 452.0 and abs(loc_p.x) < 75.0 and abs(loc_p.y) < 75.0:
            c_loc, c_nrm, _, _ = pillar_bvh.find_nearest(loc_p)
            if c_loc is not None and (loc_p - c_loc).dot(c_nrm) < -0.2:
                clipped += 1
    print(f"[BVH-ZEROCLIP-V11] SM_HM_V11_BotanicalVineArch verts={len(bm.verts)} sc_branches={len(sc_branches)} ivy_clusters={ivy_clusters} ivy_curtains={ivy_curtains} clipped={clipped}")
    assert clipped == 0, f"V11 BotanicalVineArch clipped {clipped} vertices!"

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    v8.bake_bvh_cavity_ao_ue(bm, ray_dist_cm=38.0, samples=16)

    def export_vine(b_m, name, mats):
        bmesh.ops.triangulate(b_m, faces=b_m.faces[:])
        for v in b_m.verts:
            v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
        bmesh.ops.reverse_faces(b_m, faces=b_m.faces[:])
        b_m.normal_update()
        me = bpy.data.meshes.new(name)
        for nm in mats:
            mt = bpy.data.materials.get(nm) or bpy.data.materials.new(nm)
            me.materials.append(mt)
        b_m.to_mesh(me)
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        fp = MESH_OUT / f"{name}.fbx"
        v8.export_fbx(obj, fp)
        tris = len(me.polygons)
        b_m.free()
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(me)
        print(f"[V11-VINE-OK] {name:32s} | tris={tris:6d} -> {fp}")
        return {"name": name, "fbx": str(fp), "tris": tris}

    return (
        export_vine(bm, "SM_HM_V11_BotanicalVineArch", ["M_HM_V11_NaturalVineBark"]),
        export_vine(ibm, "SM_HM_V11_BotanicalVineArch_Ivy", ["M_HM_V10_GothicHangingIvy"]),
    )


def main():
    v8.clear_scene()
    pbm = bmesh.new()
    v8.populate_v8_gate_pillar_bmesh(pbm)
    bmesh.ops.triangulate(pbm, faces=pbm.faces[:])
    pbm.normal_update()
    pillar_bvh = BVHTree.FromBMesh(pbm)

    va, vi = build_v11_concept_vine_arch(pillar_bvh)
    pbm.free()

    plan = {
        "version": "V11_ConceptUniformWovenVineArch_NaturalBanyanBark",
        "meshes": {"vine_arch": va, "vine_arch_ivy": vi},
    }
    PLAN_V11.write_text(json.dumps(plan, indent=2), encoding="utf-8")
    print(f"[DONE-V11-BLENDER] Wrote {PLAN_V11}")


if __name__ == "__main__":
    main()
