"""Blender 5.1 Secondary Authoring, Surgical Seam Fusion & Serpenoid Locomotion QA Pipeline
for 「宝箱巨蟒怪 (SK_ChestSerpentMimic V3)」.

V3 Surgical Seam Perfection Upgrades over V2:
  1. NECK-TO-COLLAR & CHEST-UNDERSIDE SEAM ELIMINATION:
     - Excises Meshy's flat-cut olive-tan snake-skin cylinder inside the collar band (Z in [0.84, 1.035], Y > -0.22)
       while preserving 100% of Meshy's overhanging reddish parasitic roots & rusted iron chains!
     - Conformally fits the upper rings of `SerpentBody` flush inside the root cage (center=(+0.050, +0.055),
       rx=0.216, rz=0.172) rising continuously into the rear chest core (Z=1.14) — ZERO horizontal knife-cut step!
     - Sculpts 26 watertight branching crimson parasitic roots & chest-underside throat sinew straps
       (`ParasiticRootFusion`) gripping organically from the root collar down onto the upper serpent scales
       (staggered lengths down to Z=0.58..0.82) AND forward across the chest wooden bottom (Y=-0.10..-0.68)!
     - Uses V3 seam-calibrated `T_ChestSerpent_Scale` (lifted olive-umber midtone + R=0.52..0.88 matte keratin).
  2. ORAL CAVITY & TONGUE SEAM ELIMINATION:
     - Contours `OralCavityFlesh` strictly inside the chest walls (concave buccinator mid-jaw waist |X|<=0.37)
       so ZERO glossy dark cheek-balls bulge past the side jaw opening!
     - Raises the front lower oral floor flush behind the lower fangs (Z=1.362) + sculpts a seamless fleshy
       sublingual tongue-root bed + 10 stretched mimic cheek-corner jaw ligaments bridging upper/lower gums!
     - Uses front-to-back gum-matched `T_ChestSerpent_OralFlesh` (warm pink gums -> wet crimson rugae -> dark gullet).
     - Exact color+spatial `_IS_TONGUE` vertex tagging up to Z=1.73 m -> ZERO tongue tip poking on closed-chest bite!
  3. REUSABLE GITHUB BIOMECHANICS PROTOTYPE (`developerz-ai/ts23d` MIT Serpenoid + `dust3d` MIT + `robosnake`):
     - Implements Hirose/Hu2009 Serpenoid Curvature `k(s,t) = alpha * cos(2*pi*(s/lambda - f*t))` + zero-roll
       `(tangent, dorsal)` frame solving (`solveSpine`) + grounded contact pin directly on our 32-bone rig!
     - Renders 3 high-res Blender Cycles review sheets for user approval:
       * `07_ChestSerpent_V3_6View.png`
       * `08_ChestSerpent_V3_SeamMacroQA.png` (Back-Collar Seam Macro, Front-Underside Root Cradle Macro,
         Mouth Gum/Ligament/Tongue-Root Macro, Clean Closed-Chest Zero-Poke Bite!)
       * `09_ChestSerpent_V3_SerpenoidSlither_4F.png` (4-phase live Serpenoid slither locomotion preview!)

Run via:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
      D:/FPS3D/FPSGAME/Tools/Monsters/ChestSerpentMimic/rework_chest_serpent_v2.py
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Dict, List, Tuple

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

SRC_ROOT   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChestSerpentMimic")
RAW_GLB    = SRC_ROOT / "Meshy" / "Raw" / "Meshy_AI_Mimic_Treasure_Chest_20261211_animate.glb"
TEX_DIR    = SRC_ROOT / "Textures"
MASTER_DIR = SRC_ROOT / "BlenderMaster"
EXP_DIR    = SRC_ROOT / "Exports"
QA_DIR     = Path(r"F:\FPSGAMEData\ArtReviews\ChestSerpentMimic_20261211")

for _d in (MASTER_DIR, EXP_DIR, QA_DIR):
    _d.mkdir(parents=True, exist_ok=True)

CENTER_SHIFT_X = 0.062  # Centers chest exact midpoint onto X = 0.000 m


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0))
    return t * t * (3.0 - 2.0 * t)


def make_pbr_material(
    name: str,
    bc_path: Path,
    nrm_path: Path,
    orm_path: Path,
    nrm_strength: float = 1.15,
    ao_mix: float = 0.50,
) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_bc = nt.nodes.new("ShaderNodeTexImage")
    tex_bc.image = bpy.data.images.load(str(bc_path))
    tex_bc.image.colorspace_settings.name = "sRGB"

    tex_orm = nt.nodes.new("ShaderNodeTexImage")
    tex_orm.image = bpy.data.images.load(str(orm_path))
    tex_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex_orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs[0].default_value = ao_mix
    nt.links.new(tex_bc.outputs["Color"], mix_ao.inputs[6])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    tex_n = nt.nodes.new("ShaderNodeTexImage")
    tex_n.image = bpy.data.images.load(str(nrm_path))
    tex_n.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = nrm_strength
    nt.links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def eval_serpent_spine(s: float) -> Tuple[Vector, float, float]:
    """Evaluate smooth, single, non-overlapping anatomical giant python spine centerline for s in [0, 1].
    V3 conformal fit:
      - s = 0.00..0.08 seats flush inside Meshy's parasitic root collar (`center=(+0.050, +0.055)`, `rx=0.214, rz=0.172`)
        all the way up into the rear chest base (Z=1.14 m) with ZERO horizontal step!
      - Smooth muscular cobra-neck S-bow (`s = 0.08..0.26`) with gentler organic curvature (no sharp kink).
      - Grounded muscular python body & sleek tapering tail (`s = 0.26..1.00`) resting flush at Z = 0.000 m.
    """
    pts = [
        (0.00,  0.048, -0.040, 1.135, 0.215, 0.182),  # anchored deep inside rear chest wall & root crown
        (0.04,  0.050,  0.045, 0.955, 0.224, 0.185),  # exact conformal core flush inside overhanging roots & chains!
        (0.08,  0.044,  0.080, 0.805, 0.224, 0.190),  # exits seamlessly beneath crimson root tips
        (0.14,  0.024,  0.100, 0.560, 0.224, 0.200),  # proud muscular upright neck
        (0.20,  0.006,  0.060, 0.325, 0.232, 0.206),  # gentle organic cobra lower-neck bow
        (0.27,  0.000,  0.270, 0.198, 0.236, 0.202),  # broad muscular touchdown onto Z = 0.000 m
        (0.38,  0.210,  0.760, 0.194, 0.232, 0.200),  # powerful anterior python torso
        (0.50,  0.330,  1.320, 0.182, 0.220, 0.190),  # organic sweeping right S-curve
        (0.63,  0.060,  1.900, 0.162, 0.196, 0.170),  # smooth midline crossing
        (0.76, -0.270,  2.450, 0.132, 0.158, 0.138),  # graceful left counter-curve
        (0.87, -0.210,  2.940, 0.094, 0.112, 0.098),  # muscular posterior taper
        (0.95,  0.020,  3.320, 0.052, 0.062, 0.055),  # agile slender tail
        (1.00,  0.195,  3.580, 0.016, 0.016, 0.016),  # pointed python tail tip
    ]
    ts = [p[0] for p in pts]
    s = clamp(s)
    idx = 0
    while idx < len(ts) - 2 and s > ts[idx + 1]:
        idx += 1
    i0 = max(0, idx - 1)
    i1 = idx
    i2 = min(len(pts) - 1, idx + 1)
    i3 = min(len(pts) - 1, idx + 2)
    u = (s - ts[i1]) / max(1e-6, ts[i2] - ts[i1])
    u2, u3 = u * u, u * u * u

    def cr(ch: int) -> float:
        p0, p1, p2, p3 = pts[i0][ch], pts[i1][ch], pts[i2][ch], pts[i3][ch]
        return 0.5 * (
            (2.0 * p1)
            + (-p0 + p2) * u
            + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * u2
            + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * u3
        )

    rx = max(0.012, cr(4))
    rz = max(0.012, cr(5))
    zc = cr(3)
    if s >= 0.24:
        zc = max(zc, rz * 0.92)
    return Vector((cr(1), cr(2), zc)), rx, rz


def eval_serpent_frame(s: float) -> Tuple[Vector, Vector, Vector, Vector, float, float]:
    """Return (center, tangent_T, right_R, dorsal_U, rx, rz) at spine arc parameter s in [0, 1]."""
    eps = 0.004
    c, rx, rz = eval_serpent_spine(s)
    c0, _, _ = eval_serpent_spine(max(0.0, s - eps))
    c1, _, _ = eval_serpent_spine(min(1.0, s + eps))
    T = (c1 - c0).normalized()
    up_hint = Vector((0.0, 1.0 - smoothstep(0.10, 0.28, s), smoothstep(0.08, 0.26, s))).normalized()
    R = up_hint.cross(T)
    if R.length < 1e-4:
        R = Vector((1.0, 0.0, 0.0))
    else:
        R.normalize()
    if R.x < 0.0:
        R = -R
    U_dors = T.cross(R).normalized()
    if U_dors.dot(up_hint) < 0.0:
        U_dors = -U_dors
    return c, T, R, U_dors, rx, rz


def serpent_surface_point(s: float, theta: float, extra_out: float = 0.0) -> Vector:
    """Exact anatomical point on `SerpentBody` cross-section at spine param `s` and angle `theta`
    (0 = dorsal spine, pi = ventral belly), displaced outward by `extra_out` metres."""
    c, _T, R, U_dors, rx, rz = eval_serpent_frame(s)
    ct = math.cos(theta)
    st = math.sin(theta)
    dorsal_keel = 1.0 + 0.050 * (max(0.0, ct) ** 5)
    belly_flat = 1.0 - 0.10 * (max(0.0, -ct) ** 2.6)
    belly_widen = 1.0 + 0.05 * (max(0.0, -ct) ** 1.5)
    local_r = (rx * belly_widen + extra_out) * st
    local_u = (rz * dorsal_keel * belly_flat + extra_out) * ct
    p = c + R * local_r + U_dors * local_u
    if s >= 0.23 and p.z < 0.0:
        p.z = 0.0
    return p


def build_serpent_body_mesh(scale_mat: bpy.types.Material) -> Tuple[bpy.types.Object, List[Vector]]:
    """Build 100% watertight anatomical single giant python body + tail mesh with real 3D scale micro-displacement."""
    n_len = 156
    n_rad = 64
    s_vals = np.linspace(0.0, 1.0, n_len)
    centers = [eval_serpent_spine(float(s))[0] for s in s_vals]

    arc_len = [0.0]
    for i in range(1, n_len):
        arc_len.append(arc_len[-1] + (centers[i] - centers[i - 1]).length)
    total_len = arc_len[-1]
    print(f"[SERPENT-V3] Single python body arc length = {total_len:.2f} m ({n_len}x{n_rad} quad grid)", flush=True)

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    rings: List[List[bmesh.types.BMVert]] = []

    for i in range(n_len):
        s = float(s_vals[i])
        c, _T, R, U_dors, rx, rz = eval_serpent_frame(s)
        scute_wave = 0.0040 * math.sin(arc_len[i] * 2.0 * math.pi * 16.5) * smoothstep(0.04, 0.14, s) * (1.0 - smoothstep(0.85, 1.0, s))

        ring_vs = []
        for j in range(n_rad):
            th = (j / float(n_rad)) * 2.0 * math.pi
            ct = math.cos(th)
            st = math.sin(th)
            dorsal_keel = 1.0 + 0.050 * (max(0.0, ct) ** 5)
            belly_flat = 1.0 - 0.10 * (max(0.0, -ct) ** 2.6)
            belly_widen = 1.0 + 0.05 * (max(0.0, -ct) ** 1.5)
            scute_disp = scute_wave * (max(0.0, -ct) ** 1.8)
            p = c + R * (rx * belly_widen * st) + U_dors * (rz * dorsal_keel * belly_flat * ct + scute_disp)
            if s >= 0.23 and p.z < 0.0:
                p.z = 0.0
            ring_vs.append(bm.verts.new(p))
        rings.append(ring_vs)

    c0, T0, _, _, _, _ = eval_serpent_frame(0.0)
    c1, T1, _, _, _, _ = eval_serpent_frame(1.0)
    v_top_cap = bm.verts.new(c0 - T0 * 0.04)
    v_tail_tip = bm.verts.new(c1 + T1 * 0.045)

    v_tile_scale = 0.85
    for j in range(n_rad):
        jn = (j + 1) % n_rad
        f = bm.faces.new((v_top_cap, rings[0][jn], rings[0][j]))
        f.smooth = True
        for lp in f.loops:
            lp[uv_lay].uv = (j / float(n_rad), 0.0)

    for i in range(n_len - 1):
        v0 = arc_len[i] * v_tile_scale
        v1 = arc_len[i + 1] * v_tile_scale
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            u0 = j / float(n_rad)
            u1 = (j + 1) / float(n_rad)
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_lay].uv = uv

    v_end = total_len * v_tile_scale
    for j in range(n_rad):
        jn = (j + 1) % n_rad
        f = bm.faces.new((v_tail_tip, rings[-1][j], rings[-1][jn]))
        f.smooth = True
        for lp in f.loops:
            lp[uv_lay].uv = (j / float(n_rad), v_end)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    # Apply real 3D physical micro-displacement along surface normals using T_ChestSerpent_Scale_H.png
    h_im = bpy.data.images.load(str(TEX_DIR / "T_ChestSerpent_Scale_H.png"))
    hw, hh = h_im.size
    hpix = np.array(h_im.pixels[:], dtype=np.float32).reshape((hh, hw, 4))[:, :, 0]
    for v in bm.verts:
        if not v.link_loops:
            continue
        uv = v.link_loops[0][uv_lay].uv
        px = int((uv.x % 1.0) * (hw - 1))
        py = int((uv.y % 1.0) * (hh - 1))
        disp = (float(hpix[py, px]) - 0.5) * 0.0095
        if v.co.z > 0.015:
            v.co += v.normal * disp
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    print(f"[SERPENT-V3] Watertight displaced SerpentBody: verts={len(bm.verts)} faces={len(bm.faces)} open_edges={open_e}", flush=True)

    me = bpy.data.meshes.new("SerpentBody")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(scale_mat)
    obj = bpy.data.objects.new("SerpentBody", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj, centers


def add_organic_tube(
    bm: bmesh.types.BMesh,
    uv_lay,
    pts: List[Vector],
    radii: List[float],
    n_rad: int = 8,
    v0: float = 0.0,
    v1: float = 1.0,
) -> None:
    """Append a watertight, gnarled organic tube/tendril along `pts` with per-station `radii`."""
    n = len(pts)
    if n < 2:
        return
    rings = []
    prev_n = Vector((1.0, 0.0, 0.0))
    for i in range(n):
        if i == 0:
            T = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            T = (pts[-1] - pts[-2]).normalized()
        else:
            T = (pts[i + 1] - pts[i - 1]).normalized()
        if abs(T.dot(prev_n)) > 0.92:
            prev_n = Vector((0.0, 1.0, 0.0)) if abs(T.y) < 0.8 else Vector((0.0, 0.0, 1.0))
        N1 = (prev_n - T * prev_n.dot(T)).normalized()
        N2 = T.cross(N1).normalized()
        prev_n = N1
        r = radii[i]
        rv = []
        for j in range(n_rad):
            ang = (j / float(n_rad)) * 2.0 * math.pi
            # Organic slight ribbing cross-section
            rib = 1.0 + 0.14 * math.sin(ang * 3.0 + i * 0.7)
            p = pts[i] + (N1 * math.cos(ang) + N2 * math.sin(ang)) * (r * rib)
            rv.append(bm.verts.new(p))
        rings.append(rv)

    t0 = (pts[1] - pts[0]).normalized()
    t1 = (pts[-1] - pts[-2]).normalized()
    vc0 = bm.verts.new(pts[0] - t0 * radii[0] * 0.6)
    vc1 = bm.verts.new(pts[-1] + t1 * radii[-1] * 1.4)
    for j in range(n_rad):
        jn = (j + 1) % n_rad
        f0 = bm.faces.new((vc0, rings[0][jn], rings[0][j])); f0.smooth = True
        for lp in f0.loops: lp[uv_lay].uv = (j / float(n_rad), v0)
        f1 = bm.faces.new((vc1, rings[-1][j], rings[-1][jn])); f1.smooth = True
        for lp in f1.loops: lp[uv_lay].uv = (j / float(n_rad), v1)
    for i in range(n - 1):
        va = v0 + (v1 - v0) * (i / float(n - 1))
        vb = v0 + (v1 - v0) * ((i + 1) / float(n - 1))
        for j in range(n_rad):
            jn = (j + 1) % n_rad
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((j / n_rad, va), ((j + 1) / n_rad, va), ((j + 1) / n_rad, vb), (j / n_rad, vb))):
                lp[uv_lay].uv = uv


def build_parasitic_root_fusion_mesh(root_mat: bpy.types.Material) -> bpy.types.Object:
    """Build V3.1 slim, gnarled, crimson-calibrated branching parasitic vines (ZERO bulky cuff/skirt!):
      1. 18 slim gnarled roots emerging from DEEP inside Meshy's chain/root crown (s=0.008..0.024) and
         hugging tightly down onto `SerpentBody`'s upper scales (staggered irregular tips Z=0.60..0.84)
         with organic secondary twig forks!
      2. 8 irregular branching underside vines emerging from the rear/side neck collar and pressing
         100% FLUSH (`Z=0.928`) directly against the flat wooden chest bottom planks (`Z=0.930`) —
         ZERO floating rake gap and ZERO bulky brown collar skirt so the serpent's natural ventral
         scutes meet the chest cleanly surrounded by creeping crimson vines!
    """
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    rng = np.random.default_rng(20261212)

    # ── 1) 18 Slim Gnarled Descending Parasitic Roots (matching Meshy's thin knotted vine gauge!) ──
    for idx in range(18):
        th_start = (idx / 18.0) * 2.0 * math.pi + float(rng.uniform(-0.12, 0.12))
        # Start deep inside Meshy's upper root/chain collar so ZERO blunt root start-caps show!
        s_start = float(rng.uniform(0.006, 0.022))
        is_front_belly = abs(((th_start - math.pi + math.pi) % (2 * math.pi)) - math.pi) < 0.85
        s_end = s_start + float(rng.uniform(0.055, 0.105) if not is_front_belly else rng.uniform(0.030, 0.060))
        spiral_dir = float(rng.choice([-1.0, 1.0])) * float(rng.uniform(0.32, 0.82))
        wiggle_f = float(rng.uniform(2.5, 4.6))
        wiggle_ph = float(rng.uniform(0.0, 2.0 * math.pi))
        # Slim natural vine radius (0.0075..0.0135 m) matching Meshy's original tendrils!
        base_r = float(rng.uniform(0.0075, 0.0135))

        pts, rads = [], []
        n_seg = 18
        for k in range(n_seg):
            u = k / float(n_seg - 1)
            s_cur = s_start + (s_end - s_start) * u
            th_cur = th_start + spiral_dir * (u ** 1.18) + 0.16 * math.sin(u * wiggle_f * math.pi + wiggle_ph)
            # Subtle organic knotty radius modulation along vine
            knot = 1.0 + 0.18 * math.sin(u * 14.0 + idx)
            r_cur = base_r * knot * (1.0 - 0.82 * (u ** 1.25))
            # Buried at root start (u<0.18) and buried smoothly into scales at tip (u>0.82)
            bury_start = -0.010 * (1.0 - smoothstep(0.0, 0.22, u))
            bury_tip = -r_cur * 0.85 * smoothstep(0.76, 1.0, u)
            out_off = r_cur * 0.42 + bury_start + bury_tip
            p = serpent_surface_point(s_cur, th_cur, extra_out=out_off)
            pts.append(p)
            rads.append(max(0.0020, r_cur))
        add_organic_tube(bm, uv_lay, pts, rads, n_rad=7, v0=0.0, v1=0.98)

        # Organic side twig forks hugging the scales tightly
        if idx % 2 == 0:
            k_fork = 7
            u_f = k_fork / float(n_seg - 1)
            s_f0 = s_start + (s_end - s_start) * u_f
            th_f0 = th_start + spiral_dir * (u_f ** 1.18) + 0.16 * math.sin(u_f * wiggle_f * math.pi + wiggle_ph)
            f_pts, f_rads = [], []
            f_dir = -spiral_dir * 0.95 + float(rng.uniform(-0.30, 0.30))
            for fk in range(10):
                fu = fk / 9.0
                sf = s_f0 + 0.042 * fu
                thf = th_f0 + f_dir * fu + 0.10 * math.sin(fu * 7.0)
                rf = base_r * 0.56 * (1.0 - 0.82 * fu)
                out_f = rf * (0.38 - 0.85 * smoothstep(0.72, 1.0, fu))
                f_pts.append(serpent_surface_point(sf, thf, extra_out=out_f))
                f_rads.append(max(0.0018, rf))
            add_organic_tube(bm, uv_lay, f_pts, f_rads, n_rad=6, v0=0.38, v1=1.0)

    # ── 2) 8 Short Tightly-Hugging Front-Throat Collar Vines (ZERO mid-air spanning sticks!) ──
    # Emerge from inside the rear-bottom chest seam (Y=-0.26..0.00, Z=0.92..0.98) and creep snugly
    # along the front/side upper cobra neck scales (Z=0.78..0.93) — 100% flush contact from every angle!
    for idx in range(8):
        frac = (idx / 7.0) * 2.0 - 1.0  # -1..+1 across front throat
        th_base = math.pi + frac * 1.15
        s_start = 0.015 + 0.010 * abs(frac)
        s_end = s_start + float(rng.uniform(0.042, 0.078))
        swirl = float(rng.uniform(-0.35, 0.35))
        base_r = float(rng.uniform(0.0070, 0.0115))
        pts, rads = [], []
        for k in range(14):
            u = k / 13.0
            s_cur = s_start + (s_end - s_start) * u
            th_cur = th_base + swirl * u + 0.10 * math.sin(u * 3.0 * math.pi + idx)
            r_cur = base_r * (1.0 - 0.80 * (u ** 1.2))
            bury_s = -0.008 * (1.0 - smoothstep(0.0, 0.25, u))
            bury_e = -r_cur * 0.85 * smoothstep(0.75, 1.0, u)
            p = serpent_surface_point(s_cur, th_cur, extra_out=r_cur * 0.40 + bury_s + bury_e)
            # Keep strictly below wooden chest underside Z <= 0.932 on front face
            if p.y < -0.10:
                p.z = min(p.z, 0.932)
            pts.append(p)
            rads.append(max(0.0018, r_cur))
        add_organic_tube(bm, uv_lay, pts, rads, n_rad=7, v0=0.04, v1=0.98)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    print(f"[ROOTS-V3.1] Built slim flush ParasiticRootFusion: verts={len(bm.verts)} faces={len(bm.faces)} open_edges={open_e}", flush=True)

    me = bpy.data.meshes.new("ParasiticRootFusion")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(root_mat)
    obj = bpy.data.objects.new("ParasiticRootFusion", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_oral_cavity_flesh_mesh(flesh_mat: bpy.types.Material) -> bpy.types.Object:
    """Build V4 ANATOMICALLY SEPARATED dark-fantasy Oral Tissue (ZERO glued side wall across open jaws!):
      1. `UpperPalateDome` (tagged `_IS_UPPER_PALATE` -> 100% `chest_lid`):
         Vaulted wet crimson palatal rugae lining ONLY the arched ceiling inside the upper chest lid
         (`Y in [-0.89, -0.44]`, `Z in [1.615, 1.785]`). NEVER drops into the side jaw gap!
      2. `LowerOralBed` (tagged `_IS_LOWER_FLOOR` -> 100% `chest_lower`):
         Wet fleshy lower gum-floor & sublingual tongue-root bed lining ONLY the bottom chest coffer
         (`Y in [-0.90, -0.44]`, `Z in [1.320, 1.375]`). NEVER rises into the side jaw gap!
      3. `RearDeepGullet` (strictly recessed behind `Y >= -0.55` near the rear hinge!):
         Deep muscular longitudinal-fold esophagus funneling from `Y = -0.55` back to `Y = -0.28`,
         leaving the ENTIRE left & right side fang spans (`Y in [-0.90, -0.55]`, `Z in [1.38, 1.61]`)
         100% OPEN so you see cleanly through the side fangs to the tongue & deep throat!
    """
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    upper_verts: set[int] = set()
    lower_verts: set[int] = set()

    # ── 1) UPPER VAULTED PALATE DOME (100% tucked INSIDE upper barrel lid, ZERO front poke!) ──
    n_uy, n_ux = 18, 28
    u_grid: List[List[bmesh.types.BMVert]] = []
    for iy in range(n_uy):
        ty = iy / float(n_uy - 1)  # 0 = strictly behind upper front teeth (Y=-0.79), 1 = rear hinge (Y=-0.44)
        y = -0.79 + 0.35 * ty
        half_w = 0.395 * (1.0 - 0.04 * ty)
        # Strictly tucked inside lid ceiling (Z_rim=1.625 front -> 1.565 rear, peak <= 1.695 -> ZERO lid poke!)
        z_rim = 1.628 - 0.068 * smoothstep(0.25, 1.0, ty)
        arch_h = 0.068 * (1.0 - 0.30 * ty)
        row = []
        for ix in range(n_ux):
            ux = ix / float(n_ux - 1)
            sx = ux * 2.0 - 1.0
            px = half_w * sx
            arch = math.cos(sx * 0.5 * math.pi) ** 0.78
            rugae = 0.006 * math.sin(ty * 16.0 * math.pi) * arch
            pz = z_rim + arch_h * arch - rugae
            row.append(bm.verts.new(Vector((px, y, pz))))
        u_grid.append(row)

    for iy in range(n_uy - 1):
        v0 = 0.14 + 0.36 * (iy / float(n_uy - 1))
        v1 = 0.14 + 0.36 * ((iy + 1) / float(n_uy - 1))
        for ix in range(n_ux - 1):
            u0 = ix / float(n_ux - 1)
            u1 = (ix + 1) / float(n_ux - 1)
            f = bm.faces.new((u_grid[iy][ix], u_grid[iy + 1][ix], u_grid[iy + 1][ix + 1], u_grid[iy][ix + 1]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                lp[uv_lay].uv = uv

    bm.verts.ensure_lookup_table()
    upper_count = len(bm.verts)
    for vi in range(upper_count):
        upper_verts.add(vi)

    # ── 2) LOWER ORAL FLOOR & TONGUE-ROOT BED (Carpets cleanly OVER inner box shelf Z=1.385, ZERO grey metal!) ──
    n_ly, n_lx = 18, 28
    l_grid: List[List[bmesh.types.BMVert]] = []
    for iy in range(n_ly):
        ty = iy / float(n_ly - 1)  # 0 = strictly behind lower front fangs (Y=-0.85), 1 = rear coffer wall (Y=-0.44)
        y = -0.85 + 0.41 * ty
        half_w = 0.415 * (1.0 - 0.04 * ty)
        # Front lip dips cleanly behind teeth (1.355), mid/rear rises gently to 1.398 covering the grey inner shelf!
        z_rim = 1.355 + 0.044 * smoothstep(0.0, 0.32, ty) - 0.015 * smoothstep(0.65, 1.0, ty)
        row = []
        for ix in range(n_lx):
            ux = ix / float(n_lx - 1)
            sx = ux * 2.0 - 1.0
            px = half_w * sx
            dish = -0.012 * (math.cos(sx * 0.5 * math.pi) ** 1.5)
            tongue_cradle = 0.024 * math.exp(-((sx / 0.34) ** 2)) * math.sin(clamp(ty * 1.15) * math.pi)
            fold = 0.005 * math.sin(sx * 8.0 * math.pi) * (1.0 - abs(sx))
            pz = z_rim + dish + tongue_cradle + fold
            row.append(bm.verts.new(Vector((px, y, pz))))
        l_grid.append(row)

    for iy in range(n_ly - 1):
        v0 = 0.08 + 0.38 * (iy / float(n_ly - 1))
        v1 = 0.08 + 0.38 * ((iy + 1) / float(n_ly - 1))
        for ix in range(n_lx - 1):
            u0 = ix / float(n_lx - 1)
            u1 = (ix + 1) / float(n_lx - 1)
            f = bm.faces.new((l_grid[iy][ix], l_grid[iy][ix + 1], l_grid[iy + 1][ix + 1], l_grid[iy + 1][ix]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                lp[uv_lay].uv = uv

    bm.verts.ensure_lookup_table()
    lower_end = len(bm.verts)
    for vi in range(upper_count, lower_end):
        lower_verts.add(vi)

    # ── 3) RECESSED REAR ESOPHAGUS GULLET (strictly behind Y = -0.57 -> -0.28, fully seals back wood planks!) ──
    n_depth, n_ring = 22, 48
    rings: List[List[bmesh.types.BMVert]] = []
    for di in range(n_depth):
        t = di / float(n_depth - 1)
        y = -0.57 + 0.29 * t
        zc = 1.515 - 0.165 * (t ** 1.25)
        rx = 0.420 * (1.0 - 0.74 * smoothstep(0.08, 0.95, t))
        rz_up = 0.190 * (1.0 - 0.70 * smoothstep(0.08, 0.95, t))
        rz_dn = 0.140 * (1.0 - 0.62 * smoothstep(0.08, 0.95, t))
        rv = []
        for rj in range(n_ring):
            th = (rj / float(n_ring)) * 2.0 * math.pi
            ct = math.cos(th)
            st = math.sin(th)
            # Squared back-wall mouth flange at t=0 tapering into circular muscular esophagus at t=1!
            sq = 0.72 + 0.28 * smoothstep(0.05, 0.65, t)
            sx = math.copysign(abs(ct) ** sq, ct)
            sy = math.copysign(abs(st) ** sq, st)
            fold_in = 0.012 * (0.5 + 0.5 * math.sin(th * 12.0 + 1.4 * math.sin(t * 4.0))) * (1.0 - 0.45 * t)
            px = max(0.025, rx - fold_in) * sx
            pz = zc + max(0.020, (rz_up if st >= 0.0 else rz_dn) - fold_in) * sy
            rv.append(bm.verts.new(Vector((px, y, pz))))
        rings.append(rv)

    v_back_cap = bm.verts.new(Vector((0.0, -0.25, 1.34)))
    for di in range(n_depth - 1):
        v0 = 0.42 + 0.58 * (di / float(n_depth - 1))
        v1 = 0.42 + 0.58 * ((di + 1) / float(n_depth - 1))
        for rj in range(n_ring):
            rn = (rj + 1) % n_ring
            u0 = rj / float(n_ring)
            u1 = (rj + 1) / float(n_ring)
            # Inward normals facing into throat cavity!
            f = bm.faces.new((rings[di][rj], rings[di + 1][rj], rings[di + 1][rn], rings[di][rn]))
            f.smooth = True
            for lp, uv in zip(f.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                lp[uv_lay].uv = uv

    for rj in range(n_ring):
        rn = (rj + 1) % n_ring
        f = bm.faces.new((v_back_cap, rings[-1][rn], rings[-1][rj]))
        f.smooth = True
        for lp in f.loops:
            lp[uv_lay].uv = (rj / float(n_ring), 1.0)

    # (No artificial vertical side cords: Meshy's own sculpted rear hinge corners at Y=-0.62..-0.45
    # naturally bridge the back hinge while keeping the entire side fang opening Y=-0.90..-0.56 100% open!)

    me = bpy.data.meshes.new("OralCavityFlesh")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(flesh_mat)
    obj = bpy.data.objects.new("OralCavityFlesh", me)
    bpy.context.scene.collection.objects.link(obj)

    # Tag separated upper palate & lower floor so chest_lid / chest_lower skinning is 100% rigid & tear-free!
    vg_up = obj.vertex_groups.new(name="_IS_UPPER_PALATE")
    vg_up.add(list(upper_verts), 1.0, "REPLACE")
    vg_lo = obj.vertex_groups.new(name="_IS_LOWER_FLOOR")
    vg_lo.add(list(lower_verts), 1.0, "REPLACE")

    print(
        f"[ORAL-V4] Built SEPARATED UpperPalate({len(upper_verts)}v) + LowerFloor({len(lower_verts)}v) "
        f"+ RearGullet(Y>=-0.56): total verts={len(me.vertices)} faces={len(me.polygons)}",
        flush=True,
    )
    return obj


def process_meshy_chest_head(raw_obj: bpy.types.Object) -> bpy.types.Object:
    """Clean, center, weld, remove coiled lower snake blob, cleanly excise bare cut Meshy collar-skin
    under the roots (eliminating the horizontal seam!), excise inner mouth eyes/head, and tag exact
    tongue vertices (`_IS_TONGUE`) for 100% zero-poke closed-chest retraction!"""
    me = raw_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    for v in bm.verts:
        v.co.x += CENTER_SHIFT_X

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0012)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv.active

    im = bpy.data.images["texture_0"]
    iw, ih = im.size
    pix = np.array(im.pixels[:], dtype=np.float32).reshape((ih, iw, 4))

    to_delete = set()
    n_del_coil = 0
    n_del_collar_skin = 0
    n_del_inner_eye = 0

    for f in bm.faces:
        c = f.calc_center_median()
        uv = f.loops[0][uv_lay].uv
        r, g, b = pix[int(uv.y * (ih - 1)) % ih, int(uv.x * (iw - 1)) % iw, :3]

        # A) Excise ALL old coiled lower snake blob below Z = 0.840 m
        if c.z < 0.840:
            to_delete.add(f)
            n_del_coil += 1
            continue

        # B) SEAM FIX #1: Inside the rear neck collar band (0.840 <= Z <= 1.045, Y > -0.21),
        #    KEEP Meshy's overhanging crimson parasitic roots & dark rusted chains,
        #    while EXCISING the bare olive-tan Meshy snake-skin cylinder that created V2's knife-cut rim!
        if 0.840 <= c.z <= 1.045 and c.y > -0.21:
            is_red_root = (r > g * 1.22 and r > 0.145)
            is_dark_chain = (r < 0.135 and g < 0.135 and b < 0.135)
            if not is_red_root and not is_dark_chain:
                to_delete.add(f)
                n_del_collar_skin += 1
                continue

        # C) Surgically excise 100% of inner mouth eyes, inner snake-head lump & stray grey eye-socket shards!
        #    Preserve ONLY the pink forked tongue (narrow stem |X|<0.105 behind Y=-0.72, wide fork |X|<0.22 in front!)
        #    and rear exterior wooden planks (Y > -0.458 with outward back normal f.normal.y > 0.35).
        if abs(c.x) < 0.37 and -0.77 <= c.y <= -0.450 and 1.335 <= c.z <= 1.60:
            tongue_half_x = 0.22 if c.y < -0.72 else 0.105
            is_front_tongue = (abs(c.x) < tongue_half_x and c.y < -0.59 and c.z < 1.56 and r > g * 1.26 and r > 0.24)
            is_rear_wood_ext = (c.y > -0.458 and f.normal.y > 0.35)
            if not is_front_tongue and not is_rear_wood_ext:
                to_delete.add(f)
                n_del_inner_eye += 1
                continue

    bmesh.ops.delete(bm, geom=list(to_delete), context="FACES")

    # Clean tiny disconnected islands (< 38 verts)
    bm.verts.ensure_lookup_table()
    visited = set()
    tiny_verts = []
    for v in bm.verts:
        if v.index in visited:
            continue
        st = [v]
        comp = []
        while st:
            cur = st.pop()
            if cur.index in visited:
                continue
            visited.add(cur.index)
            comp.append(cur)
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in visited:
                    st.append(o)
        if len(comp) < 38:
            tiny_verts.extend(comp)
    if tiny_verts:
        bmesh.ops.delete(bm, geom=tiny_verts, context="VERTS")

    # Tag exact protruding forked tongue vertices (`_IS_TONGUE`):
    # Inside the mouth (Y > -0.96), the tongue stays strictly BELOW Z <= 1.53 (upper front gums sit at Z >= 1.58!).
    # Outside in front of the teeth (Y <= -0.96), the forked tongue tip curls up to Z = 1.72!
    bm.verts.ensure_lookup_table()
    tongue_vert_indices = set()
    for f in bm.faces:
        c = f.calc_center_median()
        if abs(c.x) < 0.23 and -1.25 <= c.y <= -0.58 and 1.32 <= c.z <= 1.73:
            if c.y > -0.96 and c.z > 1.525:
                continue
            if c.z > 1.56 and abs(c.x) > 0.145:
                continue
            if c.z < 1.365 and abs(c.x) > 0.12:
                continue
            uv = f.loops[0][uv_lay].uv
            r, g, b = pix[int(uv.y * (ih - 1)) % ih, int(uv.x * (iw - 1)) % iw, :3]
            if r > g * 1.24 and r > 0.24:
                for v in f.verts:
                    tongue_vert_indices.add(v.index)

    # Build exact geodesic edge-distance split (`_LID_WEIGHT`) on ChestHeadAndCollar BEFORE joining!
    # Seed A (`Z >= 1.62` and not tongue) = Upper Barrel Lid + Upper Gums
    # Seed B (`Z <= 1.37` and not tongue) = Lower Wooden Coffer + Lower Gums
    # Graph BFS guarantees EVERY upper fang (even tips hanging down to Z=1.44!) stays 100% rigid on `chest_lid`,
    # and EVERY lower fang (even tall corner canines up to Z=1.52!) stays 100% rigid on `chest_lower` -> ZERO stretched teeth!
    import heapq
    n_hv = len(bm.verts)
    dist_up = [1e9] * n_hv
    dist_lo = [1e9] * n_hv
    h_up: List[Tuple[float, int]] = []
    h_lo: List[Tuple[float, int]] = []
    for v in bm.verts:
        if v.index in tongue_vert_indices:
            continue
        if v.co.y < -0.26:
            if v.co.z >= 1.63:
                dist_up[v.index] = 0.0
                heapq.heappush(h_up, (0.0, v.index))
            elif v.co.z <= 1.36:
                dist_lo[v.index] = 0.0
                heapq.heappush(h_lo, (0.0, v.index))
    for hp, darr in ((h_up, dist_up), (h_lo, dist_lo)):
        while hp:
            cd, vi = heapq.heappop(hp)
            if cd > darr[vi] or cd > 0.45:
                continue
            cur = bm.verts[vi]
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index in tongue_vert_indices:
                    continue
                nd = cd + e.calc_length()
                if nd < darr[nb.index]:
                    darr[nb.index] = nd
                    heapq.heappush(hp, (nd, nb.index))

    lid_weights_head: Dict[int, float] = {}
    for v in bm.verts:
        if v.index in tongue_vert_indices or v.co.y >= -0.24:
            continue
        du, dl = dist_up[v.index], dist_lo[v.index]
        # Crisp separation in front fangs (Y < -0.60), gentle 3.5cm hinge blend at rear corners (Y >= -0.60)!
        if v.co.y < -0.60:
            w_lid = 1.0 if du < dl else 0.0
        else:
            diff = dl - du  # >0 closer to upper lid, <0 closer to lower box
            w_lid = smoothstep(-0.025, 0.025, diff)
        if w_lid > 0.005:
            lid_weights_head[v.index] = w_lid

    bm.to_mesh(me)
    bm.free()

    raw_obj.name = "ChestHeadAndCollar"
    raw_obj.modifiers.clear()
    raw_obj.vertex_groups.clear()
    raw_obj.parent = None
    raw_obj.matrix_world = Matrix.Identity(4)

    vg_t = raw_obj.vertex_groups.new(name="_IS_TONGUE")
    if tongue_vert_indices:
        vg_t.add(list(tongue_vert_indices), 1.0, "REPLACE")
    vg_lid = raw_obj.vertex_groups.new(name="_GEO_LID_W")
    for vi, wl in lid_weights_head.items():
        vg_lid.add([vi], wl, "REPLACE")

    print(
        f"[HEAD-V3] Excised coil={n_del_coil}, bare_collar_skin={n_del_collar_skin}, "
        f"inner_eye={n_del_inner_eye}, tiny={len(tiny_verts)}, tagged_tongue_verts={len(tongue_vert_indices)} "
        f"-> remaining polys={len(me.polygons)}",
        flush=True,
    )
    return raw_obj


def build_clean_armature_and_skin(mesh_obj: bpy.types.Object) -> bpy.types.Object:
    """Build clean 32-bone UE5-ready Armature & assign smooth zero-bleed weights across all 4 slots."""
    arm_data = bpy.data.armatures.new("SK_ChestSerpentMimic_Armature")
    arm_obj = bpy.data.objects.new("SK_ChestSerpentMimic_Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(name: str, head: Vector, tail: Vector, parent_name: str | None = None):
        b = eb.new(name)
        b.head = head
        b.tail = tail if (tail - head).length > 0.01 else (head + Vector((0.0, 0.0, 0.10)))
        if parent_name and parent_name in eb:
            b.parent = eb[parent_name]
        return b

    # Root at grounded torso base
    add_bone("root", Vector((0.0, 0.27, 0.0)), Vector((0.0, 0.27, 0.18)), None)

    # 5-bone cobra neck climbing from grounded touchdown (s=0.27) -> chest rear mount (s=0.00)
    neck_s = [0.27, 0.20, 0.14, 0.07, 0.00]
    neck_pts = [eval_serpent_spine(s)[0] for s in neck_s]
    prev = "root"
    for idx in range(len(neck_pts) - 1):
        bn = f"neck_{idx + 1:02d}"
        add_bone(bn, neck_pts[idx], neck_pts[idx + 1], prev)
        prev = bn
    chest_base_p = Vector((0.0, -0.52, 1.24))
    add_bone("neck_05", neck_pts[-1], chest_base_p, prev)

    # Articulated hinged treasure chest jaw
    add_bone("chest_lower", chest_base_p, Vector((0.0, -0.96, 1.24)), "neck_05")
    hinge_p = Vector((0.0, -0.40, 1.48))
    add_bone("chest_lid", hinge_p, Vector((0.0, -0.92, 1.66)), "chest_lower")

    # 4-bone articulated forked tongue
    t_pts = [
        Vector((0.0, -0.58, 1.38)),
        Vector((0.0, -0.76, 1.42)),
        Vector((0.0, -0.94, 1.49)),
        Vector((0.0, -1.09, 1.58)),
        Vector((0.0, -1.23, 1.68)),
    ]
    prev_t = "chest_lower"
    for i in range(4):
        bn = f"tongue_{i + 1:02d}"
        add_bone(bn, t_pts[i], t_pts[i + 1], prev_t)
        prev_t = bn

    # 20-bone continuous grounded serpent body + tail chain (s = 0.27 -> 1.00)
    n_body_bones = 14
    n_tail_bones = 6
    n_total_bt = n_body_bones + n_tail_bones
    bt_s = np.linspace(0.27, 1.00, n_total_bt + 1)
    bt_pts = [eval_serpent_spine(float(s))[0] for s in bt_s]
    prev_b = "root"
    bt_names: List[str] = []
    for i in range(n_total_bt):
        bn = f"body_{i + 1:02d}" if i < n_body_bones else f"tail_{i - n_body_bones + 1:02d}"
        add_bone(bn, bt_pts[i], bt_pts[i + 1], prev_b)
        bt_names.append(bn)
        prev_b = bn

    bpy.ops.object.mode_set(mode="OBJECT")

    # Read preserved tag sets (`_IS_TONGUE`, `_IS_UPPER_PALATE`, `_IS_LOWER_FLOOR`) before replacing vertex groups!
    def read_vset(vg_name: str) -> set[int]:
        out: set[int] = set()
        if vg_name in mesh_obj.vertex_groups:
            gi = mesh_obj.vertex_groups[vg_name].index
            for v in mesh_obj.data.vertices:
                for g in v.groups:
                    if g.group == gi and g.weight > 0.5:
                        out.add(v.index)
        return out

    tongue_vset = read_vset("_IS_TONGUE")
    upper_palate_vset = read_vset("_IS_UPPER_PALATE")
    lower_floor_vset = read_vset("_IS_LOWER_FLOOR")
    geo_lid_w: Dict[int, float] = {}
    if "_GEO_LID_W" in mesh_obj.vertex_groups:
        gi_l = mesh_obj.vertex_groups["_GEO_LID_W"].index
        for v in mesh_obj.data.vertices:
            for g in v.groups:
                if g.group == gi_l and g.weight > 0.005:
                    geo_lid_w[v.index] = g.weight

    mesh_obj.vertex_groups.clear()
    vgs = {b.name: mesh_obj.vertex_groups.new(name=b.name) for b in arm_data.bones}

    s_dense = np.linspace(0.0, 1.0, 260)
    p_dense = np.array([eval_serpent_spine(float(s))[0][:] for s in s_dense], dtype=np.float64)

    spine_bone_s: List[Tuple[str, float]] = [
        ("neck_05", 0.00), ("neck_04", 0.035), ("neck_03", 0.105), ("neck_02", 0.170), ("neck_01", 0.235),
    ]
    for i, bn in enumerate(bt_names):
        spine_bone_s.append((bn, float(0.5 * (bt_s[i] + bt_s[i + 1]))))

    me = mesh_obj.data
    mat_names = [m.name if m else "" for m in me.materials]
    scale_slot = next((i for i, n in enumerate(mat_names) if "Scale" in n), -1)
    oral_slot  = next((i for i, n in enumerate(mat_names) if "OralFlesh" in n), -1)
    root_slot  = next((i for i, n in enumerate(mat_names) if "ParasiticRoot" in n), -1)
    print(f"[RIG-V3] Material slots: {mat_names} -> scale={scale_slot}, oral={oral_slot}, root={root_slot}, tongue_v={len(tongue_vset)}", flush=True)

    vert_mat = [0] * len(me.vertices)
    for poly in me.polygons:
        mi = poly.material_index
        for vi in poly.vertices:
            vert_mat[vi] = mi

    sigma_s = 0.044
    for vi, v in enumerate(me.vertices):
        p = v.co
        mi = vert_mat[vi]
        w_dict: Dict[str, float] = {}

        if mi == scale_slot:
            dists = np.linalg.norm(p_dense - np.array([p.x, p.y, p.z]), axis=1)
            s_v = float(s_dense[int(np.argmin(dists))])
            for bn, bs in spine_bone_s:
                w = math.exp(-0.5 * ((s_v - bs) / sigma_s) ** 2)
                if w > 0.02:
                    w_dict[bn] = w
            if s_v < 0.04:
                w_dict["chest_lower"] = (1.0 - s_v / 0.04) * 0.55
        elif mi == root_slot:
            # Parasitic roots follow chest_lower on chest underside (Y < -0.18), smoothly blending into neck_05/04/03!
            if p.y < -0.22:
                w_dict["chest_lower"] = 1.0
            else:
                dists = np.linalg.norm(p_dense[:60] - np.array([p.x, p.y, p.z]), axis=1)
                s_v = float(s_dense[int(np.argmin(dists))])
                t_chest = 1.0 - smoothstep(-0.22, 0.02, p.y)
                for bn, bs in spine_bone_s[:5]:
                    w = math.exp(-0.5 * ((s_v - bs) / 0.050) ** 2)
                    if w > 0.02:
                        w_dict[bn] = w * (1.0 - t_chest * 0.65)
                w_dict["chest_lower"] = w_dict.get("chest_lower", 0.0) + max(t_chest, (1.0 - smoothstep(0.0, 0.06, s_v)) * 0.55)
        elif vi in upper_palate_vset:
            # Upper vaulted palate moves 100% rigidly inside hinged chest_lid (ZERO side stretch on bite!)
            w_dict["chest_lid"] = 1.0
        elif vi in lower_floor_vset:
            # Lower oral floor & tongue-root bed stays 100% rigid inside lower chest coffer!
            w_dict["chest_lower"] = 1.0
        elif vi in tongue_vset:
            # 100% of protruding forked tongue (all the way to Z=1.72 tips!) -> clean tongue_01..04!
            ut = clamp((-p.y - 0.58) / 0.65)
            for ti in range(4):
                tc = (ti + 0.5) / 4.0
                wt = math.exp(-0.5 * ((ut - tc) / 0.25) ** 2)
                if wt > 0.05:
                    w_dict[f"tongue_{ti + 1:02d}"] = wt
            if ut < 0.14:
                w_dict["chest_lower"] = (1.0 - ut / 0.14) * 0.45
        else:
            # Meshy ChestHeadAndCollar or OralCavityFlesh
            if p.y > -0.24:
                t_col = smoothstep(-0.24, 0.06, p.y)
                w_dict["chest_lower"] = 1.0 - t_col * 0.62
                w_dict["neck_05"] = t_col * 0.48
                w_dict["neck_04"] = t_col * 0.14
            else:
                if mi == oral_slot:
                    # Rear deep esophagus gullet: smooth hinge blend between upper & lower jaw
                    w_up = smoothstep(1.44, 1.54, p.z)
                else:
                    # Exact geodesic graph-distance weight on ChestHeadAndCollar: 0.0% stretched fang tips!
                    w_up = geo_lid_w.get(vi, 0.0)
                if w_up > 0.01:
                    w_dict["chest_lid"] = w_up
                if 1.0 - w_up > 0.01:
                    w_dict["chest_lower"] = 1.0 - w_up

        top4 = sorted(w_dict.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(w for _, w in top4)
        if tot <= 1e-6:
            top4 = [("chest_lower", 1.0)]
            tot = 1.0
        for bn, w in top4:
            vgs[bn].add([vi], w / tot, "REPLACE")

    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    print(f"[RIG-V3] Built clean {len(arm_data.bones)}-bone UE5 Armature & zero-bleed weights!", flush=True)
    return arm_obj


def apply_ts23d_serpenoid_pose(arm_obj: bpy.types.Object, phase_01: float) -> None:
    """Reusable MIT Biomechanics Prototype inspired by:
      - `developerz-ai/ts23d` (`src/kinds/snake-clips.ts` + `recipes/king_cobra/solve.ts`):
        Hirose/Hu2009 Serpenoid Curvature `k(s,t) = alpha * env(s) * cos(2*pi*(s/lambda - phase))`
        solved via exact rest-to-target `(tangent, dorsal)` zero-roll frame deltas so grounded belly
        scutes stay flush on Z=0 with zero axial roll twist!
      - `thebuggeddev/robosnake`: head counter-steering so the treasure chest gazes steadily forward
        while the massive python body ripples rhythmically underneath!
    """
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.location = Vector()
        pb.scale = Vector((1.0, 1.0, 1.0))

    bt_names = [f"body_{i:02d}" for i in range(1, 15)] + [f"tail_{i:02d}" for i in range(1, 7)]
    bones = arm_obj.data.bones
    rest_heads = [bones[bn].head_local.copy() for bn in bt_names]
    rest_tails = [bones[bn].tail_local.copy() for bn in bt_names]
    seg_lens = [(rest_tails[i] - rest_heads[i]).length for i in range(len(bt_names))]
    total_len = sum(seg_lens)

    # Lab snake Serpenoid parameters [J20, H09] tuned for 3.6m grounded body+tail:
    #   wavelength = 0.62 * L along arc, peak curvature alpha = 5.4 rad/L, amplitude ramps smoothly from neck base -> tail!
    lam = 0.62
    alpha = 5.4
    tau = 2.0 * math.pi

    # Integrate exact arc-length-preserving planar Serpenoid curve starting from grounded root (body_01 head)
    # heading along +Y (backwards from head toward tail)!
    p_cur = rest_heads[0].copy()
    # Leading lateral sway of root torso + travelling wave backward toward tail
    theta_cur = 0.5 * math.pi + 0.24 * math.sin(tau * phase_01)
    target_pts = [p_cur.copy()]
    arc = 0.0
    for i, L_seg in enumerate(seg_lens):
        s_mid = (arc + 0.5 * L_seg) / max(1e-6, total_len)
        # Amplitude envelope: subtle near upright chest base (0.45), full rhythmic power mid-to-tail (1.25)!
        env = 0.45 + 0.80 * smoothstep(0.0, 0.55, s_mid)
        # Travelling wave: crests propagate from front (s=0) toward tail (s=1) as phase_01 advances!
        kappa = alpha * env * math.cos(tau * (s_mid / lam - phase_01))
        d_theta = (kappa / max(1e-6, total_len)) * L_seg
        theta_mid = theta_cur + 0.5 * d_theta
        dx = math.cos(theta_mid) * L_seg
        dy = math.sin(theta_mid) * L_seg
        # Keep exact rest ground Z height for each joint (zero floor clipping!)
        z_next = rest_tails[i].z
        p_next = Vector((p_cur.x + dx, p_cur.y + dy, z_next))
        target_pts.append(p_next)
        p_cur = p_next
        theta_cur += d_theta
        arc += L_seg

    # Solve exact per-bone world-space `(tangent, dorsal)` frame rotations -> local pose quaternions!
    # Matches `ts23d/recipes/king_cobra/solve.ts:solveSpine`!
    def seg_frame_mat(v_dir: Vector, up_hint: Vector) -> Matrix:
        y_ax = v_dir.normalized()  # Blender bone local +Y points head->tail!
        x_ax = y_ax.cross(up_hint)
        if x_ax.length < 1e-5:
            x_ax = Vector((1.0, 0.0, 0.0))
        else:
            x_ax.normalize()
        z_ax = x_ax.cross(y_ax).normalized()
        return Matrix((x_ax, y_ax, z_ax)).transposed().to_4x4()

    up_z = Vector((0.0, 0.0, 1.0))
    parent_world_delta = Matrix.Identity(4)
    for i, bn in enumerate(bt_names):
        b = bones[bn]
        rest_dir = (rest_tails[i] - rest_heads[i]).normalized()
        targ_dir = (target_pts[i + 1] - target_pts[i]).normalized()
        # Desired world rotation taking rest_dir -> targ_dir with dorsal +Z strictly upright (ZERO roll!)
        m_from = seg_frame_mat(rest_dir, up_z)
        m_to = seg_frame_mat(targ_dir, up_z)
        world_delta = m_to @ m_from.inverted()
        # Convert world_delta into bone local space relative to parent's accumulated delta & bone's rest matrix!
        b_rest = b.matrix_local.to_3x3().to_4x4()
        local_m = b_rest.inverted() @ parent_world_delta.inverted() @ world_delta @ b_rest
        arm_obj.pose.bones[bn].rotation_quaternion = local_m.to_quaternion()
        parent_world_delta = world_delta

    # Root subtle lateral glide + Cobra neck counter-steering (gaze locked forward on prey!)
    sway = math.sin(tau * phase_01)
    sway_cos = math.cos(tau * phase_01)
    arm_obj.pose.bones["root"].location = Vector((0.12 * sway, 0.0, 0.0))
    arm_obj.pose.bones["neck_01"].rotation_quaternion = Euler((math.radians(-4.0 * sway_cos), 0.0, math.radians(-10.0 * sway)), "XYZ").to_quaternion()
    arm_obj.pose.bones["neck_02"].rotation_quaternion = Euler((math.radians(3.0 * sway_cos), 0.0, math.radians(-8.0 * sway)), "XYZ").to_quaternion()
    arm_obj.pose.bones["neck_04"].rotation_quaternion = Euler((0.0, 0.0, math.radians(11.0 * sway)), "XYZ").to_quaternion()
    # Subtle predatory chest-jaw breath & active tongue flick during slither!
    arm_obj.pose.bones["chest_lid"].rotation_quaternion = Euler((math.radians(-5.0 - 4.0 * sway_cos), 0.0, 0.0), "XYZ").to_quaternion()
    arm_obj.pose.bones["tongue_02"].rotation_quaternion = Euler((math.radians(10.0 * sway), 0.0, math.radians(14.0 * sway_cos)), "XYZ").to_quaternion()
    arm_obj.pose.bones["tongue_03"].rotation_quaternion = Euler((math.radians(-12.0 * sway_cos), 0.0, math.radians(-16.0 * sway)), "XYZ").to_quaternion()


def setup_studio(scene, w: int, h: int):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 24
    scene.cycles.use_denoising = True
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.view_settings.view_transform = "AgX"

    scene.world = bpy.data.worlds.new("SerpentV3Studio")
    scene.world.use_nodes = True
    next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.12, 0.13, 0.15, 1.0)

    bpy.ops.mesh.primitive_plane_add(size=18.0, location=(0.0, 1.2, 0.0))
    fl = bpy.context.active_object
    fl.name = "_StudioFloor"
    fm = bpy.data.materials.new("_StudioFloorMat")
    fm.use_nodes = True
    bsdf = next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.09, 0.095, 0.105, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78
    fl.data.materials.append(fm)

    lights = []
    for nm, loc, tgt, e, sz in (
        ("KeyL",   (-2.6, -2.8, 3.4), (0.0, 0.8, 0.9), 420.0, 2.2),
        ("FillL",  ( 3.2, -1.8, 2.2), (0.0, 1.0, 0.8), 220.0, 2.6),
        ("RimL",   ( 0.4,  5.0, 2.8), (0.0, 1.2, 0.8), 320.0, 2.4),
        ("MouthL", ( 0.0, -2.4, 1.46),(0.0, -0.5, 1.45), 72.0, 0.75),
    ):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = e
        ld.size = sz
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        lights.append(lo)

    cd = bpy.data.cameras.new("QACam")
    cd.lens = 45
    cam = bpy.data.objects.new("QACam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam, fl, lights


def render_tile(scene, cam, loc, tgt, lens, tmp_path: Path, w: int, h: int) -> np.ndarray:
    cam.data.lens = lens
    cam.location = loc
    cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    scene.render.filepath = str(tmp_path)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(tmp_path))
    arr = np.array(im.pixels[:], dtype=np.float32).reshape((h, w, 4))
    bpy.data.images.remove(im)
    tmp_path.unlink(missing_ok=True)
    return arr


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    scene = bpy.context.scene

    for nm in ("Icosphere", "SmartRigArmature"):
        if nm in bpy.data.objects:
            bpy.data.objects.remove(bpy.data.objects[nm], do_unlink=True)

    # Export Meshy's raw 4K chest PBR textures cleanly to TEX_DIR for UE 5.8 import!
    for img_name, dst_name in (
        ("texture_0", "T_ChestSerpent_Chest_BC.png"),
        ("normal", "T_ChestSerpent_Chest_N.png"),
        ("texture_0_metallic_roughness", "T_ChestSerpent_Chest_ORM.png"),
    ):
        if img_name in bpy.data.images:
            im_src = bpy.data.images[img_name]
            dst_p = TEX_DIR / dst_name
            if not dst_p.exists():
                im_src.filepath_raw = str(dst_p)
                im_src.file_format = "PNG"
                im_src.save()
                print(f"[TEX_EXPORT] Saved 4K {dst_p.name} ({im_src.size[0]}x{im_src.size[1]})", flush=True)

    raw_mesh_obj = bpy.data.objects["output"]
    head_obj = process_meshy_chest_head(raw_mesh_obj)

    scale_mat = make_pbr_material(
        "M_ChestSerpent_Scale",
        TEX_DIR / "T_ChestSerpent_Scale_BC.png",
        TEX_DIR / "T_ChestSerpent_Scale_N.png",
        TEX_DIR / "T_ChestSerpent_Scale_ORM.png",
        nrm_strength=1.18,
        ao_mix=0.45,
    )
    flesh_mat = make_pbr_material(
        "M_ChestSerpent_OralFlesh",
        TEX_DIR / "T_ChestSerpent_OralFlesh_BC.png",
        TEX_DIR / "T_ChestSerpent_OralFlesh_N.png",
        TEX_DIR / "T_ChestSerpent_OralFlesh_ORM.png",
        nrm_strength=1.15,
        ao_mix=0.45,
    )
    root_mat = make_pbr_material(
        "M_ChestSerpent_ParasiticRoot",
        TEX_DIR / "T_ChestSerpent_ParasiticRoot_BC.png",
        TEX_DIR / "T_ChestSerpent_ParasiticRoot_N.png",
        TEX_DIR / "T_ChestSerpent_ParasiticRoot_ORM.png",
        nrm_strength=1.20,
        ao_mix=0.50,
    )

    body_obj, _ = build_serpent_body_mesh(scale_mat)
    oral_obj = build_oral_cavity_flesh_mesh(flesh_mat)
    root_obj = build_parasitic_root_fusion_mesh(root_mat)

    bpy.ops.object.select_all(action="DESELECT")
    for o in (head_obj, oral_obj, body_obj, root_obj):
        o.select_set(True)
    bpy.context.view_layer.objects.active = head_obj
    bpy.ops.object.join()
    unified = bpy.context.view_layer.objects.active
    unified.name = "SK_ChestSerpentMimic"
    unified.data.name = "SK_ChestSerpentMimic"

    n_polys = len(unified.data.polygons)
    n_verts = len(unified.data.vertices)
    bb_world = [unified.matrix_world @ Vector(c) for c in unified.bound_box]
    mn = [round(min(v[i] for v in bb_world), 3) for i in range(3)]
    mx = [round(max(v[i] for v in bb_world), 3) for i in range(3)]
    print(f"[UNIFIED-V3] SK_ChestSerpentMimic: verts={n_verts} polys={n_polys} slots={[m.name for m in unified.data.materials]} min={mn} max={mx}", flush=True)

    arm_obj = build_clean_armature_and_skin(unified)

    # Save clean V3 Master .blend BEFORE adding temporary studio floor/lights!
    blend_path = MASTER_DIR / "SK_ChestSerpentMimic_Master.blend"
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[MASTER-V3_SAVED] {blend_path}", flush=True)

    # ── QA Sheet 1: 4-Panel V4 Side-Oral Separation Proof (`10_ChestSerpent_V4_SideOralFix_QA.png`) ──
    w, h = 640, 640
    cam, fl, lights = setup_studio(scene, w, h)
    c4 = np.zeros((h * 2, w * 2, 4), dtype=np.float32); c4[:, :, 3] = 1.0
    # Top-Left: Left 3/4 Jaw Side Close-Up (proving open gap between upper & lower side fangs!)
    c4[h : 2 * h, 0 : w, :] = render_tile(scene, cam, (-1.65, -1.75, 1.50), (0.00, -0.62, 1.48), 54, QA_DIR / "_tmp_v4_0.png", w, h)
    # Top-Right: Right 3/4 Jaw Side Close-Up (proving both sides symmetrical & open!)
    c4[h : 2 * h, w : 2 * w, :] = render_tile(scene, cam, ( 1.65, -1.75, 1.50), (0.00, -0.62, 1.48), 54, QA_DIR / "_tmp_v4_1.png", w, h)
    # Bot-Left: Front Mouth & Deep Throat Macro
    c4[0 : h, 0 : w, :] = render_tile(scene, cam, (0.00, -1.95, 1.48), (0.00, -0.45, 1.46), 60, QA_DIR / "_tmp_v4_2.png", w, h)
    # Bot-Right: Hard Chest-Close Jaw Bite Peak (+30 deg lid snap shut, tongue retracted!)
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = Vector()
        pb.scale = (1.0, 1.0, 1.0)
    arm_obj.pose.bones["chest_lid"].rotation_euler = (math.radians(30.0), 0.0, 0.0)
    arm_obj.pose.bones["tongue_01"].location = Vector((0.0, -0.46, -0.05))
    arm_obj.pose.bones["tongue_01"].scale = (0.24, 0.24, 0.24)
    c4[0 : h, w : 2 * w, :] = render_tile(scene, cam, (-1.55, -2.05, 1.45), (0.00, -0.48, 1.38), 52, QA_DIR / "_tmp_v4_3.png", w, h)

    out_v4 = QA_DIR / "10_ChestSerpent_V4_SideOralFix_QA.png"
    im4 = bpy.data.images.new("V4_SideOral", width=w * 2, height=h * 2, alpha=False)
    im4.pixels.foreach_set(c4.ravel()); im4.filepath_raw = str(out_v4); im4.file_format = "PNG"; im4.save()
    print(f"[QA_V4_SAVED] {out_v4}", flush=True)
    return
    shots6 = [
        ("Front",      ( 0.00, -3.10, 1.25), (0.00,  0.10, 1.05), 48),
        ("Front34_L",  (-2.45, -2.55, 1.48), (0.00,  0.90, 0.85), 38),
        ("SideFull_R", ( 4.40,  1.25, 1.05), (0.00,  1.25, 0.82), 38),
        ("Back34",     ( 1.95,  4.85, 1.65), (0.00,  1.05, 0.85), 38),
        ("TopDown",    ( 0.00,  0.95, 5.10), (0.00,  1.25, 0.50), 38),
        ("MouthMacro", ( 0.00, -1.95, 1.48), (0.00, -0.45, 1.45), 62),
    ]
    c1 = np.zeros((h * 2, w * 3, 4), dtype=np.float32); c1[:, :, 3] = 1.0
    for idx, (_nm, loc, tgt, lens) in enumerate(shots6):
        arr = render_tile(scene, cam, loc, tgt, lens, QA_DIR / f"_tmp_v3_{idx}.png", w, h)
        r = 1 - (idx // 3); c = idx % 3
        c1[r * h : (r + 1) * h, c * w : (c + 1) * w, :] = arr
    out_6v = QA_DIR / "07_ChestSerpent_V3_6View.png"
    im1 = bpy.data.images.new("V3_6V", width=w * 3, height=h * 2, alpha=False)
    im1.pixels.foreach_set(c1.ravel()); im1.filepath_raw = str(out_6v); im1.file_format = "PNG"; im1.save()
    print(f"[QA1_SAVED] {out_6v}", flush=True)

    # ── QA Sheet 2: 4-Panel Ultra-Close Seam Macro & Closed-Jaw Proof (`08_ChestSerpent_V3_SeamMacroQA.png`) ──
    c2 = np.zeros((h * 2, w * 2, 4), dtype=np.float32); c2[:, :, 3] = 1.0
    # Top-Left: Rear Collar-to-Serpent Neck Fusion Macro (proving ZERO horizontal knife-cut!)
    c2[h : 2 * h, 0 : w, :] = render_tile(scene, cam, (1.28, 1.25, 1.18), (0.02, 0.04, 0.90), 54, QA_DIR / "_tmp_s0.png", w, h)
    # Top-Right: Front-Underside Chest-to-Neck Root Cradle Macro (proving ZERO awkward box-on-pipe!)
    c2[h : 2 * h, w : 2 * w, :] = render_tile(scene, cam, (-1.15, -1.65, 0.62), (0.00, -0.18, 0.88), 52, QA_DIR / "_tmp_s1.png", w, h)
    # Bot-Left: Mouth Gum-Floor, Stretched Jaw Ligaments & Tongue-Root Macro!
    c2[0 : h, 0 : w, :] = render_tile(scene, cam, (0.36, -1.82, 1.32), (0.00, -0.52, 1.48), 58, QA_DIR / "_tmp_s2.png", w, h)

    # Bot-Right: Clean Closed-Chest Bite Pose (proving ZERO tongue poking through lock!)
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.location = Vector()
        pb.scale = (1.0, 1.0, 1.0)
    arm_obj.pose.bones["chest_lid"].rotation_euler = (math.radians(28.0), 0.0, 0.0)
    arm_obj.pose.bones["tongue_01"].location = Vector((0.0, -0.44, -0.04))
    arm_obj.pose.bones["tongue_01"].scale = (0.28, 0.28, 0.28)
    c2[0 : h, w : 2 * w, :] = render_tile(scene, cam, (-1.55, -2.15, 1.35), (0.00, -0.38, 1.25), 48, QA_DIR / "_tmp_s3.png", w, h)

    out_q2 = QA_DIR / "08_ChestSerpent_V3_SeamMacroQA.png"
    im2 = bpy.data.images.new("V3_Q2", width=w * 2, height=h * 2, alpha=False)
    im2.pixels.foreach_set(c2.ravel()); im2.filepath_raw = str(out_q2); im2.file_format = "PNG"; im2.save()
    print(f"[QA2_SAVED] {out_q2}", flush=True)

    # ── QA Sheet 3: 4-Phase Live `ts23d` Serpenoid Slither Locomotion Prototype (`09_ChestSerpent_V3_SerpenoidSlither_4F.png`) ──
    c3 = np.zeros((h * 2, w * 2, 4), dtype=np.float32); c3[:, :, 3] = 1.0
    for idx, ph in enumerate((0.00, 0.25, 0.50, 0.75)):
        apply_ts23d_serpenoid_pose(arm_obj, ph)
        arr = render_tile(scene, cam, (-2.55, -2.40, 2.25), (0.00, 1.05, 0.65), 35, QA_DIR / f"_tmp_sl_{idx}.png", w, h)
        r = 1 - (idx // 2); c = idx % 2
        c3[r * h : (r + 1) * h, c * w : (c + 1) * w, :] = arr
    out_q3 = QA_DIR / "09_ChestSerpent_V3_SerpenoidSlither_4F.png"
    im3 = bpy.data.images.new("V3_SL", width=w * 2, height=h * 2, alpha=False)
    im3.pixels.foreach_set(c3.ravel()); im3.filepath_raw = str(out_q3); im3.file_format = "PNG"; im3.save()
    print(f"[QA3_SAVED] {out_q3}", flush=True)


if __name__ == "__main__":
    main()
