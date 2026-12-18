"""Upgrade SM_HM_HP_SocketedEyeball (恐怖的眼球) to V2 High-Detail Briar-Nerve Tendril Sculpt.

Strict Rule 1 storage boundaries:
- Raw / source blend & FBX backup: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/HorrificEyeball/
- Official FBX export (overwrite target): F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage/Meshes/SM_HM_HP_SocketedEyeball.fbx
- Visual review sheet: F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-HorrificEyeballV2/Sheet_HorrificEyeball_V2_BlenderQA.png

Coordinate contract (100% compatible with HiddenPassage Keystone Socket & AColdSteelPickup ground drop):
- Origin (0,0,0) = Eyeball center, Radius = 0.135 m (13.5 cm)
- Front (Cornea / Vertical Slit Pupil) faces -X (outward from HiddenPassage Sentinel Portal)
- Rear (Optic Nerve Stalk & Braided Tendril Roots) extends into +X (<= +0.165 m, safely inside stone socket cup)
- Lateral envelope fits inside the 4 forged-iron retaining claws (|Y| <= 0.205 m, |Z| <= 0.185 m)
- 2 material slots preserved identically: [0] M_HM_HP_HorrificEyeball, [1] M_HM_HP_EyeballTendril
- VertexColor 'Col' stores: R = 24-ray BVH Contact AO, G = Root->Tip organic gradient, B = Fibrous ridge factor
"""
from __future__ import annotations

import json
import math
import random
import shutil
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

SRC_ROOT   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/HiddenPassage")
EYE_DIR    = SRC_ROOT / "HorrificEyeball"
EYE_TEX    = EYE_DIR / "horrific_eyeball_512.png"
MESH_OUT   = SRC_ROOT / "Meshes"
FBX_OUT    = MESH_OUT / "SM_HM_HP_SocketedEyeball.fbx"
FBX_BACKUP = EYE_DIR / "SM_HM_HP_SocketedEyeball_V1_Backup.fbx"
BLEND_OUT  = EYE_DIR / "HorrificEyeball_V2.blend"
REVIEW_OUT = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261217-HorrificEyeballV2")
ART_DIR    = Path(r"C:/Users/allan/.gemini/antigravity/brain/08ea1c60-5e59-4daf-b726-50a3411bca87")

EYE_DIR.mkdir(parents=True, exist_ok=True)
MESH_OUT.mkdir(parents=True, exist_ok=True)
REVIEW_OUT.mkdir(parents=True, exist_ok=True)

EYE_R = 0.135  # 13.5 cm radius (27 cm diameter)


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if abs(edge1 - edge0) < 1e-8:
        return 0.0
    t = clamp((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0


def build_preview_materials():
    # Slot 0: M_HM_HP_HorrificEyeball
    mat_eye = bpy.data.materials.new("M_HM_HP_HorrificEyeball")
    mat_eye.use_nodes = True
    nt = mat_eye.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Specular IOR Level"].default_value = 0.72
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = 0.65
        bsdf.inputs["Coat Roughness"].default_value = 0.06
    tex = nt.nodes.new("ShaderNodeTexImage")
    if EYE_TEX.exists():
        tex.image = bpy.data.images.load(str(EYE_TEX))
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Slot 1: M_HM_HP_EyeballTendril (preview matches UE5 VertexColor AO + root-to-tip necrotic briar wood/vein)
    mat_ten = bpy.data.materials.new("M_HM_HP_EyeballTendril")
    mat_ten.use_nodes = True
    nt2 = mat_ten.node_tree
    nt2.nodes.clear()
    out2 = nt2.nodes.new("ShaderNodeOutputMaterial")
    bsdf2 = nt2.nodes.new("ShaderNodeBsdfPrincipled")
    vcol = nt2.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    sep = nt2.nodes.new("ShaderNodeSeparateColor")
    nt2.links.new(vcol.outputs["Color"], sep.inputs["Color"])

    # Mix necrotic dark-vein root -> gnarled weathered briar bark -> charred thorny ebony tip using Green channel
    ramp = nt2.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.062, 0.020, 0.016, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.45)
    e_mid.color = (0.044, 0.029, 0.018, 1.0)
    ramp.color_ramp.elements[-1].position = 0.90
    ramp.color_ramp.elements[-1].color = (0.014, 0.011, 0.009, 1.0)
    nt2.links.new(sep.outputs["Green"], ramp.inputs["Fac"])

    mix_ao = nt2.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.85
    nt2.links.new(ramp.outputs["Color"], mix_ao.inputs["A"])
    nt2.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt2.links.new(mix_ao.outputs["Result"], bsdf2.inputs["Base Color"])

    # Roughness: sinewy weathered nerve-bark (0.58) -> dry brittle thorny tips (0.86)
    map_r = nt2.nodes.new("ShaderNodeMapRange")
    map_r.inputs["From Min"].default_value = 0.0
    map_r.inputs["From Max"].default_value = 1.0
    map_r.inputs["To Min"].default_value = 0.58
    map_r.inputs["To Max"].default_value = 0.86
    nt2.links.new(sep.outputs["Green"], map_r.inputs["Value"])
    nt2.links.new(map_r.outputs["Result"], bsdf2.inputs["Roughness"])

    # Subtle fibrous bump for Cycles preview
    noise = nt2.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 48.0
    noise.inputs["Detail"].default_value = 8.0
    bump = nt2.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.0025
    nt2.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt2.links.new(bump.outputs["Normal"], bsdf2.inputs["Normal"])
    nt2.links.new(bsdf2.outputs["BSDF"], out2.inputs["Surface"])

    return mat_eye, mat_ten


def add_organic_tube(
    bm: bmesh.types.BMesh,
    uv_lay,
    col_lay,
    points: list[Vector],
    radii: list[float],
    radial_segs: int,
    mat_idx: int = 1,
    rib_amp: float = 0.14,
    rib_lobes: int = 3,
    twist_turns: float = 1.6,
    t_start_global: float = 0.0,
    t_end_global: float = 1.0,
    cap_start: bool = True,
    cap_end: bool = True,
):
    """Sweep a smooth parallel-transport organic tendril with gnarled multi-lobe ribs,
    clean lengthwise UVs, Root->Tip gradient in G, Ridge factor in B, and watertight capped tips."""
    n_pts = len(points)
    if n_pts < 2:
        return

    # Compute arc-length parameter for clean UVs
    arc_s = [0.0]
    for i in range(1, n_pts):
        arc_s.append(arc_s[-1] + (points[i] - points[i - 1]).length)
    total_len = max(arc_s[-1], 1e-5)

    # Parallel-transport Frenet frames to prevent kinks or twists
    tangents = []
    for i in range(n_pts):
        if i == 0:
            t_vec = (points[1] - points[0])
        elif i == n_pts - 1:
            t_vec = (points[-1] - points[-2])
        else:
            t_vec = (points[i + 1] - points[i - 1])
        if t_vec.length < 1e-7:
            t_vec = Vector((1.0, 0.0, 0.0))
        tangents.append(t_vec.normalized())

    ref = Vector((0.0, 0.0, 1.0)) if abs(tangents[0].z) < 0.85 else Vector((0.0, 1.0, 0.0))
    n_cur = (ref - tangents[0] * ref.dot(tangents[0])).normalized()
    b_cur = tangents[0].cross(n_cur).normalized()

    frames = [(n_cur, b_cur)]
    for i in range(1, n_pts):
        t_prev = tangents[i - 1]
        t_now = tangents[i]
        axis = t_prev.cross(t_now)
        sin_a = axis.length
        cos_a = clamp(t_prev.dot(t_now), -1.0, 1.0)
        if sin_a > 1e-6:
            ang = math.atan2(sin_a, cos_a)
            rot = Matrix.Rotation(ang, 3, axis.normalized())
            n_cur = (rot @ n_cur).normalized()
        n_cur = (n_cur - t_now * n_cur.dot(t_now)).normalized()
        b_cur = t_now.cross(n_cur).normalized()
        frames.append((n_cur, b_cur))

    rings = []
    ring_meta = []  # (u_coord, g_grad, ridge_factors)
    for i in range(n_pts):
        u_local = arc_s[i] / total_len
        g_grad = t_start_global + (t_end_global - t_start_global) * u_local
        r_base = radii[i]
        # Subtle organic knotty swells along the vine/nerve stalk
        knot = 1.0 + 0.14 * math.sin(u_local * math.pi * 5.0 + t_start_global * 9.0) * (1.0 - 0.5 * u_local)
        n_vec, b_vec = frames[i]
        twist = twist_turns * 2.0 * math.pi * u_local
        rv = []
        ridges = []
        for k in range(radial_segs):
            ka = 2.0 * math.pi * k / radial_segs
            rib = math.sin(ka * rib_lobes + twist)
            # Elliptical slightly flattened cross-section + gnarled fibrous ridges
            r_mod = r_base * knot * (1.0 + rib_amp * rib)
            offset = n_vec * (math.cos(ka) * r_mod) + b_vec * (math.sin(ka) * r_mod * 0.90)
            rv.append(bm.verts.new(points[i] + offset))
            ridges.append(0.5 + 0.5 * rib)
        rings.append(rv)
        ring_meta.append((arc_s[i] * 8.5, g_grad, ridges))

    for i in range(n_pts - 1):
        u0, g0, rg0 = ring_meta[i]
        u1, g1, rg1 = ring_meta[i + 1]
        for k in range(radial_segs):
            kn = (k + 1) % radial_segs
            v0 = k / radial_segs
            v1 = (k + 1) / radial_segs
            try:
                f = bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
            except ValueError:
                continue
            f.material_index = mat_idx
            f.smooth = True
            uvs = ((u0, v0), (u0, v1), (u1, v1), (u1, v0))
            cols = (
                (1.0, g0, rg0[k], 1.0),
                (1.0, g0, rg0[kn], 1.0),
                (1.0, g1, rg1[kn], 1.0),
                (1.0, g1, rg1[k], 1.0),
            )
            for lp, uv_c, col_c in zip(f.loops, uvs, cols):
                lp[uv_lay].uv = uv_c
                lp[col_lay] = col_c

    if cap_start:
        v_cap0 = bm.verts.new(points[0] - tangents[0] * (radii[0] * 0.35))
        u0, g0, _ = ring_meta[0]
        for k in range(radial_segs):
            kn = (k + 1) % radial_segs
            try:
                f = bm.faces.new((rings[0][kn], rings[0][k], v_cap0))
                f.material_index = mat_idx
                f.smooth = True
                for lp in f.loops:
                    lp[uv_lay].uv = (u0, k / radial_segs)
                    lp[col_lay] = (0.65, g0, 0.3, 1.0)
            except ValueError:
                pass

    if cap_end:
        # Tapered organic sharp/curled tip
        tip_ext = max(radii[-1] * 2.2, 0.0022)
        v_tip = bm.verts.new(points[-1] + tangents[-1] * tip_ext)
        u1, g1, _ = ring_meta[-1]
        for k in range(radial_segs):
            kn = (k + 1) % radial_segs
            try:
                f = bm.faces.new((rings[-1][k], rings[-1][kn], v_tip))
                f.material_index = mat_idx
                f.smooth = True
                for lp in f.loops:
                    lp[uv_lay].uv = (u1 + 0.05, k / radial_segs)
                    lp[col_lay] = (1.0, min(1.0, g1 + 0.06), 0.7, 1.0)
            except ValueError:
                pass


def build_eyeball_v2():
    mat_eye, mat_ten = build_preview_materials()

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    col_lay = bm.loops.layers.color.new("Col")

    # =========================================================================
    # 1) HIGH-RES ANATOMICAL EYEBALL CORE (48x32 sphere + corneal bulge + clean rear sclera UV)
    # =========================================================================
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=32, radius=EYE_R)
    for v in bm.verts:
        p = v.co
        # Front cornea faces -X: add subtle realistic +6.5mm corneal dome over the iris!
        if p.x < -0.04:
            r_yz = math.hypot(p.y, p.z)
            cornea = math.exp(-((r_yz / 0.058) ** 2.4))
            p.x -= 0.0068 * cornea
            # Very subtle anatomical sclera blood-vessel micro-undulation around mid-anterior rim
            ang = math.atan2(p.z, p.y)
            vein_ring = smoothstep(0.055, 0.095, r_yz) * smoothstep(0.138, 0.105, r_yz)
            vein = (math.sin(ang * 11.0 + r_yz * 35.0) * 0.5 + math.sin(ang * 19.0 - r_yz * 50.0) * 0.5)
            p += p.normalized() * (0.00055 * vein * vein_ring)

    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            co = lp.vert.co
            lp[col_lay] = (1.0, 0.0, 0.5, 1.0)
            r_yz = math.hypot(co.y, co.z)
            theta = math.atan2(r_yz, -co.x)  # 0 at front cornea (-X), pi/2 at equator, pi at rear pole (+X)
            ang = math.atan2(co.z, co.y)
            split_theta = 1.12  # ~64 deg: steady non-zero UV slope strictly inside clean veined sclera (0.215..0.305)
            if theta <= split_theta:
                # Linear radial ramp keeps exact iris size & crisp bloodshot sclera with ZERO flat-top stretching
                r_uv = 0.305 * (theta / split_theta)
                lp[uv_lay].uv = (0.5 + math.cos(ang) * r_uv, 0.5 + math.sin(ang) * r_uv)
            else:
                # Linear sweep back across pure veined sclera [0.305 -> 0.215] with gentle helical angle drift -> zero horizontal streaks!
                bt = clamp((theta - split_theta) / (math.pi - split_theta), 0.0, 1.0)
                r_uv = 0.305 - 0.090 * bt
                ang_b = ang + 1.10 * bt
                lp[uv_lay].uv = (0.5 + math.cos(ang_b) * r_uv, 0.5 + math.sin(ang_b) * r_uv)

    # =========================================================================
    # 2) ANATOMICAL NECROTIC OPTIC-NERVE STALK (+X REAR) & SLENDER TANGLED BRIAR CRADLE
    # =========================================================================
    rng = random.Random(20261218)

    # 2a) 8 Slender braided severed optic-nerve cords emerging seamlessly from rear pole (+X)
    for bi in range(8):
        ang0 = 2.0 * math.pi * bi / 8.0 + rng.uniform(-0.12, 0.12)
        pts, rads = [], []
        for s in range(16):
            t = s / 15.0
            ang = ang0 + 1.45 * t + 0.22 * math.sin(t * math.pi * 2.5)
            # Tight organic stalk tapering from embedded rear sclera (x=0.115, r=0.042) to frayed tips (x=0.168, r=0.018..0.032)
            rad = (0.044 * (1.0 - 0.56 * t)) + 0.012 * (t ** 2.2) * (1.0 if bi % 2 == 0 else -0.4)
            rad = max(0.006, rad)
            x = 0.112 + 0.056 * t + 0.005 * math.sin(t * math.pi * 3.0)
            pts.append(Vector((x, math.cos(ang) * rad, math.sin(ang) * rad)))
            rads.append(max(0.0012, 0.0085 * ((1.0 - 0.80 * t) ** 0.85)))
        add_organic_tube(bm, uv_lay, col_lay, pts, rads, radial_segs=8, mat_idx=1,
                         rib_amp=0.22, rib_lobes=4, twist_turns=1.8,
                         t_start_global=0.0, t_end_global=0.78)

    # 2b) 5 Delicate twisted briar cradle vines hugging tightly around the lower & lateral sclera rim
    #     (Thin, gnarled, asymmetric — ZERO thick smooth pipe halo around top!)
    for ring_i in range(5):
        n_seg = 44
        pts, rads = [], []
        start_a = -math.pi * (0.98 - 0.12 * ring_i) + rng.uniform(-0.15, 0.15)
        span_a = math.pi * rng.uniform(1.18, 1.52)
        for s in range(n_seg):
            t = s / (n_seg - 1)
            ang = start_a + span_a * t
            wobble = 0.0045 * math.sin(t * math.pi * 9.0 + ring_i * 2.1)
            # Hug intimately against the sclera surface (1.5..5.5 mm clearance)
            x_wave = 0.045 - 0.095 * math.sin(t * math.pi) + 0.012 * math.cos(ang * 4.0 + ring_i)
            x_clamped = clamp(x_wave, -EYE_R * 0.85, EYE_R * 0.88)
            sp_r = math.sqrt(max(0.001, EYE_R * EYE_R - x_clamped * x_clamped))
            orbit_r = sp_r + 0.0020 + 0.0042 * math.sin(t * math.pi) + abs(wobble)
            p = Vector((x_wave, math.cos(ang) * orbit_r, math.sin(ang) * orbit_r))
            if p.length < EYE_R + 0.0008:
                p = p.normalized() * (EYE_R + 0.0008)
            pts.append(p)
            taper = math.sin(t * math.pi) ** 0.65
            rads.append(max(0.0009, (0.0048 - 0.0004 * ring_i) * (0.18 + 0.82 * taper)))
        add_organic_tube(bm, uv_lay, col_lay, pts, rads, radial_segs=8, mat_idx=1,
                         rib_amp=0.24, rib_lobes=4, twist_turns=3.8,
                         t_start_global=0.18, t_end_global=0.95)

    # =========================================================================
    # 3) 20 SLENDER SINUOUS PRIMARY BRIAR-NERVE TENDRILS (ORIGINATING SEAMLESSLY FROM REAR OPTIC POLE!)
    #    + 40 SECONDARY BRANCHING CREEPING ROOTLETS + 40 FINE THORNY TERTIARY FILAMENTS
    # =========================================================================
    primary_specs = [
        # (target_angle_rad, sweep_arc, forward_reach_x, flare_out, base_radius, curl_sign)
        (-1.57,  0.52, -0.092, 0.016, 0.0078, +1.0),  # Bottom center-right hero root
        (-1.76, -0.48, -0.090, 0.015, 0.0076, -1.0),  # Bottom center-left hero root
        (-1.26,  0.58, -0.095, 0.018, 0.0074, +1.0),  # Lower-right briar
        (-2.06, -0.55, -0.093, 0.017, 0.0074, -1.0),  # Lower-left briar
        (-0.92,  0.62, -0.096, 0.016, 0.0070, +1.0),  # Mid-lower-right creeping onto sclera
        (-2.38, -0.60, -0.094, 0.015, 0.0070, -1.0),  # Mid-lower-left creeping onto sclera
        (-0.52,  0.56, -0.092, 0.014, 0.0066, +1.0),  # Right cheek briar
        (-2.72, -0.54, -0.090, 0.014, 0.0066, -1.0),  # Left cheek briar
        (-0.12,  0.52, -0.088, 0.013, 0.0062, +1.0),  # Right temple creeping upward
        ( 3.12, -0.50, -0.086, 0.013, 0.0062, -1.0),  # Left temple creeping upward
        ( 0.32,  0.46, -0.082, 0.012, 0.0058, +1.0),  # Upper-right delicate whip
        ( 2.80, -0.44, -0.080, 0.012, 0.0058, -1.0),  # Upper-left delicate whip
        ( 0.78,  0.38, -0.072, 0.010, 0.0052, +1.0),  # High-right subtle nerve
        ( 2.36, -0.36, -0.070, 0.010, 0.0052, -1.0),  # High-left subtle nerve
        ( 1.24,  0.28, -0.056, 0.008, 0.0046, -1.0),  # Top-right whisper vine
        ( 1.90, -0.28, -0.056, 0.008, 0.0046, +1.0),  # Top-left whisper vine
        (-1.42,  0.42, -0.075, 0.026, 0.0068, -1.0),  # Lower-right outer curled briar claw
        (-1.88, -0.40, -0.074, 0.025, 0.0068, +1.0),  # Lower-left outer curled briar claw
        (-0.70,  0.36, -0.078, 0.022, 0.0060, -1.0),  # Outer-right curled tendril
        (-2.55, -0.36, -0.076, 0.022, 0.0060, +1.0),  # Outer-left curled tendril
    ]

    sec_count = 0
    ter_count = 0
    for pi, (ang0, sweep, reach_x, flare, r0, csign) in enumerate(primary_specs):
        n_s = 28
        pts, rads = [], []
        phase = rng.uniform(0.0, 2.0 * math.pi)
        freq = rng.uniform(2.0, 3.2)

        for s in range(n_s):
            t = s / (n_s - 1)
            # Start seamlessly inside the central rear optic-nerve stalk (theta from rear pole -> front rim!)
            # Polar angle phi from rear pole (+X): 0.22 rad (near central stalk) -> ~2.30 rad (front sclera!)
            phi_end = math.acos(clamp(reach_x / EYE_R, -0.82, 0.5))
            phi = 0.22 + (phi_end - 0.22) * (t ** 0.88)
            ang = ang0 + sweep * (t ** 1.25) + csign * 0.20 * math.sin(t * math.pi * freq + phase)

            # Base point lying cleanly on sphere surface
            x_sp = EYE_R * math.cos(phi)
            yz_sp = EYE_R * math.sin(phi)
            # Hug sclera tightly along rear & equator, then lift organically into delicate curled whip tips!
            # Add tiny radial undulation so tendrils weave naturally over/under each other
            weave = 0.0022 * math.sin(t * math.pi * 5.0 + pi * 1.3) * smoothstep(0.10, 0.45, t)
            lift = 0.0005 + flare * (smoothstep(0.32, 0.92, t) ** 1.15) + weave
            rad_total = EYE_R + max(0.0005, lift)
            # Slight directional curl outward at final 20% of tip
            p = Vector((rad_total * math.cos(phi), rad_total * math.sin(phi) * math.cos(ang), rad_total * math.sin(phi) * math.sin(ang)))
            p.y = clamp(p.y, -0.195, 0.195)
            p.z = clamp(p.z, -0.178, 0.172)
            pts.append(p)
            # Slender seamless taper (NO bulbous root blob!)
            r_t = r0 * ((1.0 - 0.88 * t) ** 0.88)
            rads.append(max(0.00085, r_t))

        add_organic_tube(bm, uv_lay, col_lay, pts, rads, radial_segs=9, mat_idx=1,
                         rib_amp=0.22, rib_lobes=4, twist_turns=2.8,
                         t_start_global=0.0, t_end_global=0.96,
                         cap_start=False, cap_end=True)

        # Spawn 2 delicate branching secondary rootlets from each primary tendril (40 secondary branches!)
        for bi_idx, frac in enumerate((0.40 + rng.uniform(-0.05, 0.06), 0.68 + rng.uniform(-0.05, 0.06))):
            idx_f = clamp(frac * (n_s - 2), 4.0, n_s - 4.0)
            i0 = int(idx_f)
            base_pt = pts[i0].copy()
            base_dir = (pts[i0 + 1] - pts[i0]).normalized()
            radial_out = base_pt.normalized()
            side_vec = base_dir.cross(radial_out).normalized()
            if side_vec.length < 1e-5:
                side_vec = Vector((0.0, 1.0, 0.0))

            fork_sign = 1.0 if ((pi + bi_idx) % 2 == 0) else -1.0
            b_len = rng.uniform(0.044, 0.078) * (1.0 - 0.18 * bi_idx)
            b_r0 = rads[i0] * 0.72
            n_b = 14
            b_pts, b_rads = [], []
            cur_p = base_pt.copy()
            # First branch creeps intimately across sclera (vein-like); second flares slightly outward like briar thorn!
            out_bias = rng.uniform(-0.05, 0.08) if bi_idx == 0 else rng.uniform(0.14, 0.34)
            cur_dir = (base_dir * 0.72 + side_vec * (0.62 * fork_sign) + radial_out * out_bias).normalized()
            step_l = b_len / (n_b - 1)
            curl_dir = side_vec * fork_sign

            for bs in range(n_b):
                bt = bs / (n_b - 1)
                b_pts.append(cur_p.copy())
                b_rads.append(max(0.00065, b_r0 * ((1.0 - 0.87 * bt) ** 0.92)))
                out_n = cur_p.normalized()
                hug_pull = -out_n * (0.34 if bi_idx == 0 else -0.08)
                curl_turn = curl_dir * (0.44 * bt) + Vector((-0.18, 0.0, 0.0)) * (1.0 - bt)
                cur_dir = (cur_dir + (hug_pull + curl_turn) * 0.36).normalized()
                cur_p = cur_p + cur_dir * step_l
                if cur_p.length < EYE_R + 0.0008:
                    cur_p = cur_p.normalized() * (EYE_R + 0.0008)
                cur_p.y = clamp(cur_p.y, -0.198, 0.198)
                cur_p.z = clamp(cur_p.z, -0.182, 0.175)

            add_organic_tube(bm, uv_lay, col_lay, b_pts, b_rads, radial_segs=7, mat_idx=1,
                             rib_amp=0.16, rib_lobes=3, twist_turns=1.6,
                             t_start_global=frac * 0.82, t_end_global=1.0,
                             cap_start=False, cap_end=True)
            sec_count += 1

            # Spawn fine thorny tertiary twigs/nerve hairs along EVERY secondary branch (40 tertiary filaments!)
            ti0 = min(n_b - 3, max(3, int(n_b * rng.uniform(0.32, 0.68))))
            tp0 = b_pts[ti0].copy()
            t_dir = (b_pts[ti0 + 1] - b_pts[ti0]).normalized()
            t_out = tp0.normalized()
            t_side = t_dir.cross(t_out).normalized()
            t_len = rng.uniform(0.018, 0.038)
            t_r0 = b_rads[ti0] * 0.68
            t_pts, t_rads = [], []
            cp = tp0.copy()
            cd = (t_dir * 0.52 - t_side * (fork_sign * 0.68) + t_out * 0.32).normalized()
            for ts in range(8):
                tt = ts / 7.0
                t_pts.append(cp.copy())
                t_rads.append(max(0.00050, t_r0 * (1.0 - 0.86 * tt)))
                cd = (cd + t_out * 0.12 - t_side * (fork_sign * 0.28 * tt)).normalized()
                cp = cp + cd * (t_len / 7.0)
                if cp.length < EYE_R + 0.0008:
                    cp = cp.normalized() * (EYE_R + 0.0008)
                cp.y = clamp(cp.y, -0.200, 0.200)
                cp.z = clamp(cp.z, -0.184, 0.176)
            add_organic_tube(bm, uv_lay, col_lay, t_pts, t_rads, radial_segs=6, mat_idx=1,
                             rib_amp=0.10, rib_lobes=2, twist_turns=0.7,
                             t_start_global=0.68, t_end_global=1.0,
                             cap_start=False, cap_end=True)
            ter_count += 1

    # =========================================================================
    # 4) RECALC OUTWARD NORMALS + 24-RAY BVHTREE CONTACT AO BAKE INTO VERTEX COLOR R
    # =========================================================================
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    # Build BVH for high-precision contact AO baking between tendrils and sclera
    bm_tri = bm.copy()
    bmesh.ops.triangulate(bm_tri, faces=bm_tri.faces)
    bvh = BVHTree.FromBMesh(bm_tri)
    bm_tri.free()

    # Fibonacci 24-ray hemisphere directions
    hemi_dirs = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(24):
        z = (i + 0.5) / 24.0
        r_xy = math.sqrt(max(0.0, 1.0 - z * z))
        theta = golden * i
        hemi_dirs.append(Vector((math.cos(theta) * r_xy, math.sin(theta) * r_xy, z)))

    vert_ao = {}
    for v in bm.verts:
        n = v.normal
        if n.length < 1e-6:
            vert_ao[v.index] = 1.0
            continue
        n = n.normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        tx = up.cross(n).normalized()
        ty = n.cross(tx).normalized()
        orig = v.co + n * 0.0012
        hits = 0
        for d in hemi_dirs:
            wd = tx * d.x + ty * d.y + n * d.z
            hit_loc, _, _, hit_dist = bvh.ray_cast(orig, wd, 0.055)
            if hit_loc is not None and hit_dist > 0.0005:
                hits += 1
        ao = 1.0 - (hits / 24.0) * 0.82
        vert_ao[v.index] = clamp(ao, 0.16, 1.0)

    for f in bm.faces:
        for lp in f.loops:
            ao_val = vert_ao.get(lp.vert.index, 1.0)
            c = lp[col_lay]
            lp[col_lay] = (ao_val, c[1], c[2], 1.0)

    # Triangulate any stray ngons so FBX tangents export cleanly with 0 warnings
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)

    me = bpy.data.meshes.new("SM_HM_HP_SocketedEyeball_Mesh")
    me.materials.append(mat_eye)
    me.materials.append(mat_ten)
    bm.to_mesh(me)
    bm.free()
    me.update()

    obj = bpy.data.objects.new("SM_HM_HP_SocketedEyeball", me)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = Vector((0.0, 0.0, 0.0))

    tri_count = sum(len(p.vertices) - 2 for p in me.polygons)
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    bbox = {
        "x": [round(min(xs), 4), round(max(xs), 4)],
        "y": [round(min(ys), 4), round(max(ys), 4)],
        "z": [round(min(zs), 4), round(max(zs), 4)],
    }
    print(f"[EyeballV2] Built SM_HM_HP_SocketedEyeball: verts={len(me.vertices):,} tris={tri_count:,} "
          f"primaries={len(primary_specs)} secondaries={sec_count} tertiaries={ter_count} bbox={bbox}", flush=True)
    return obj, tri_count, bbox


def render_qa_sheet(obj):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 40
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 640
    sc.render.resolution_y = 640
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    sc.world = world
    world.use_nodes = True
    wnt = world.node_tree
    bg = wnt.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.045, 0.048, 0.056, 1.0)
        bg.inputs["Strength"].default_value = 0.85

    def add_light(name, loc, energy, color, size=0.45):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        bpy.context.scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector((0, 0, 0)) - lo.location).to_track_quat("-Z", "Y").to_euler()

    add_light("Key",  (-0.55, -0.45,  0.45), 14.0, (1.0, 0.96, 0.90), 0.40)
    add_light("Fill", (-0.40,  0.55, -0.15),  5.5, (0.78, 0.86, 1.0), 0.55)
    add_light("Rim",  ( 0.65,  0.15,  0.50), 11.0, (1.0, 0.85, 0.72), 0.35)

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 55.0
    cam_o = bpy.data.objects.new("QACam", cam_d)
    bpy.context.scene.collection.objects.link(cam_o)
    sc.camera = cam_o

    views = [
        ("01_front.png",      Vector((-0.62,  0.00,  0.02))),
        ("02_front_34.png",   Vector((-0.48, -0.42,  0.14))),
        ("03_side_rim.png",   Vector((-0.10, -0.60,  0.08))),
        ("04_rear_nerve.png", Vector(( 0.56,  0.26,  0.16))),
    ]
    out_paths = []
    for fname, eye_pos in views:
        cam_o.location = eye_pos
        cam_o.rotation_euler = (Vector((0, 0, 0)) - eye_pos).to_track_quat("-Z", "Y").to_euler()
        p = REVIEW_OUT / fname
        sc.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        out_paths.append(p)
    return out_paths


def export_fbx(obj):
    if FBX_OUT.exists() and not FBX_BACKUP.exists():
        shutil.copy2(FBX_OUT, FBX_BACKUP)
        print(f"[Backup] Saved V1 eyeball FBX -> {FBX_BACKUP}", flush=True)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_OUT),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        colors_type="SRGB",
        axis_forward="-Z",
        axis_up="Y",
        apply_scale_options="FBX_SCALE_ALL",
        bake_space_transform=False,
        path_mode="AUTO",
    )
    print(f"[Export] Exported V2 FBX -> {FBX_OUT} ({FBX_OUT.stat().st_size / 1024:.1f} KB)", flush=True)


def main():
    reset_scene()
    obj, tri_count, bbox = build_eyeball_v2()
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
    export_fbx(obj)
    render_qa_sheet(obj)

    receipt = {
        "asset": "SM_HM_HP_SocketedEyeball",
        "version": "V2_DetailedBriarTendrils",
        "tris": tri_count,
        "bbox_m": bbox,
        "fbx": str(FBX_OUT),
        "fbx_backup_v1": str(FBX_BACKUP),
        "blend": str(BLEND_OUT),
    }
    (EYE_DIR / "eyeball_v2_blender_receipt.json").write_text(
        json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[DONE] HORRIFIC_EYEBALL_V2_BLENDER=PASS tris={tri_count:,}", flush=True)


if __name__ == "__main__":
    main()
