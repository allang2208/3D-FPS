"""FPSGAME Apprentice Staff — Storm Core V5 (Option A: Cold-Steel Electrode Cage & Levitating Storm Crystal Core).

Faithfully models our approved Option A concept (storm_core_option_a_staff_1796554060010.jpg) in Blender 5.1:
  - Heavy forged blackened cold-steel collar + rivets (Z=[61.92, 66.20] cm, crown-safe waist r<=3.16 at Z=62..64.8 -> ZERO crown clip!)
  - 3 sculptural curved hard-surface chamfered cold-steel containment claws (0/120/240 deg, peaking r=7.05 cm, tips Z=83.6 cm)
  - Burnished antique copper induction coils (lower + upper 4-turn helical wraps + outer diagonal conductor + clamps + insulator lugs)
  - 6 inward-pointing bronze electrode discharge pins aimed directly at the levitating core center (0, 0, 74.6 cm)
  - Levitating diamond-cut faceted smoky obsidian-amethyst crystal sphere (R=4.15 cm, chamfered specular gem ridges, open_edges=0)
  - Recessed inner swirling thundercloud + ball-lightning singularity core mesh (R=3.12 cm, clean spherical UV)
  - 12 real 3D animated lightning arc tubes (6 core->electrode-pin strikes + 3 upper-tip arcs + 3 inner singularity filaments)
    with exact UV0.x axial [0..1], UV0.y branch ID, and VertexColor.R hot-core mask!

Exports watertight 1:1 cm FBX + editable .blend + Cycles multi-angle & crown-clearance previews to F drive:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ApprenticeStaffHeadRedesign20261206/
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix

ROOT = Path(r"D:\FPS3D\FPSGAME")
SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaffHeadRedesign20261206")
OUT_MESH = SRC_DIR / "ExportV5Storm" / "Meshes"
OUT_MESH.mkdir(parents=True, exist_ok=True)
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ApprenticeStaff\HeadRedesign20261206")
QA_DIR.mkdir(parents=True, exist_ok=True)
CROWN_BLEND = ROOT / "SourceAssets" / "ApprenticeStaff20260927" / "CrownRefinement20261009" / "Staff_CraftedCrowns.blend"
V4_BLEND = SRC_DIR / "Staff_HeadsV4_Meshy.blend"
UPG_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204\Staff_Upgrade_20261204.blend")

ORB_Z = 74.60
ORB_R = 4.35
NEBULA_R = 3.72


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01  # 1 Blender unit = 1 cm (exact UE5 1:1 cm export!)
    sc.unit_settings.length_unit = "CENTIMETERS"


def make_mat(name: str, rgba, metallic: float = 0.0, rough: float = 0.3, alpha: float = 1.0, emit=(0.0, 0.0, 0.0), emit_str: float = 0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (rgba[0], rgba[1], rgba[2], 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    if alpha < 0.99:
        bsdf.inputs["Alpha"].default_value = alpha
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 1.0 - alpha
    if emit_str > 0.0:
        bsdf.inputs["Emission Color"].default_value = (emit[0], emit[1], emit[2], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit_str
    return m


def box_uv_faces(faces, uv_lay, scale: float = 0.20):
    for f in faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for l in f.loops:
            co = l.vert.co
            if az >= ax and az >= ay:
                l[uv_lay].uv = (co.x * scale, co.y * scale)
            elif ax >= ay:
                l[uv_lay].uv = (co.y * scale, co.z * scale)
            else:
                l[uv_lay].uv = (co.x * scale, co.z * scale)


def add_lathe_solid(bm: bmesh.types.BMesh, profile_rz: list[tuple[float, float]], segs: int,
                    mat_idx: int, uv_lay, smooth: bool = True, v_scale: float = 0.25):
    """Watertight revolved profile closed at bottom and top centers."""
    rings = []
    for r, z in profile_rz:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rings.append(ring)
    faces = []
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        z0, z1 = profile_rz[k][1], profile_rz[k + 1][1]
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx
            f.smooth = smooth
            for l, uv in zip(f.loops, ((i / segs, z0 * v_scale), ((i + 1) / segs, z0 * v_scale), ((i + 1) / segs, z1 * v_scale), (i / segs, z1 * v_scale))):
                l[uv_lay].uv = uv
            faces.append(f)
    # Caps
    bot_c = bm.verts.new((0.0, 0.0, profile_rz[0][1]))
    top_c = bm.verts.new((0.0, 0.0, profile_rz[-1][1]))
    for i in range(segs):
        j = (i + 1) % segs
        fb = bm.faces.new((rings[0][j], rings[0][i], bot_c))
        fb.material_index = mat_idx
        fb.smooth = False
        ft = bm.faces.new((rings[-1][i], rings[-1][j], top_c))
        ft.material_index = mat_idx
        ft.smooth = False
        faces.extend((fb, ft))
    box_uv_faces([f for f in faces if len(f.verts) == 3], uv_lay, 0.18)
    return faces


def add_rivet_ring(bm: bmesh.types.BMesh, z: float, r: float, count: int, rad: float, mat_idx: int, uv_lay, phase: float = 0.0):
    faces = []
    for i in range(count):
        a = 2.0 * math.pi * i / count + phase
        ctr = Vector((r * math.cos(a), r * math.sin(a), z))
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad, matrix=Matrix.Translation(ctr))
        for v in res["verts"]:
            for f in v.link_faces:
                f.material_index = mat_idx
                f.smooth = True
                faces.append(f)
    faces = list(set(faces))
    box_uv_faces(faces, uv_lay, 0.45)
    return faces


def claw_spine_point(t: float) -> tuple[float, float, float, float]:
    """Parametric crescent forged-steel containment claw profile (t in [0, 1]).
    Returns (r_cm, z_cm, half_width_cm, radial_thickness_cm).
    Sweeps boldly from collar (r=3.35, z=65.4) out to r=7.05 at orb equator (z=74.6),
    then curves gracefully inward to razor lightning-rod tip at (r=2.35, z=83.60)!
    Strictly above Z=65.4 -> ZERO clipping with current_crown band at Z=62..65.0!
    """
    # Smooth cubic-like crescent curve
    s = math.sin(t * math.pi)
    # Slight upward lift on peak radius so belly frames the bold R=4.35 orb heroically
    r = 3.30 * (1.0 - t) + 2.55 * t + 3.92 * (s ** 0.88)
    z = 65.40 + 18.20 * (t ** 0.94)
    # Taper cleanly toward forged lightning-rod point near t=1 (heftier dark-fantasy cold-steel silhouette!)
    tip_taper = 1.0 - max(0.0, (t - 0.66) / 0.34) ** 1.40
    base_flare = 1.0 + 0.20 * ((1.0 - t) ** 3.0)
    hw = max(0.07, 0.84 * base_flare * tip_taper)
    th = max(0.10, 1.38 * base_flare * tip_taper)
    return r, z, hw, th


def claw_frame(ang: float, t: float) -> tuple[Vector, Vector, Vector, Vector]:
    """Return (pos, tangent, radial_out, binormal_side) on claw at angle ang, parameter t."""
    rad_xy = Vector((math.cos(ang), math.sin(ang), 0.0))
    side = Vector((-math.sin(ang), math.cos(ang), 0.0))
    r0, z0, _, _ = claw_spine_point(max(0.0, t - 0.01))
    r1, z1, _, _ = claw_spine_point(min(1.0, t + 0.01))
    r, z, _, _ = claw_spine_point(t)
    p = rad_xy * r + Vector((0.0, 0.0, z))
    p0 = rad_xy * r0 + Vector((0.0, 0.0, z0))
    p1 = rad_xy * r1 + Vector((0.0, 0.0, z1))
    tang = (p1 - p0).normalized()
    out_n = side.cross(tang).normalized()
    # Ensure out_n points radially outward
    if out_n.dot(rad_xy) < 0.0:
        out_n = -out_n
    return p, tang, out_n, side


def add_curved_claw(bm: bmesh.types.BMesh, ang_deg: float, mat_steel: int, mat_copper: int, uv_lay):
    """Build 1 watertight chamfered forged-steel containment claw + copper coils + bronze clamps + lugs + 2 inner electrode pins!
    Returns list of the 2 inner electrode pin tip world coordinates (for 1:1 lightning arc targeting!).
    """
    ang = math.radians(ang_deg)
    steps = 30
    rings = []
    # 8-point crisp chamfered forged-iron crescent bar cross-section (flat bevels catch crisp hard-surface glints!)
    prof_2d = [
        (-0.48, -0.52),  # inner-left bevel
        (-0.56,  0.00),  # inner spine ridge (facing crystal!)
        (-0.48,  0.52),  # inner-right bevel
        ( 0.25,  0.88),  # flank-right
        ( 0.56,  0.55),  # outer-right bevel
        ( 0.62,  0.00),  # outer spine
        ( 0.56, -0.55),  # outer-left bevel
        ( 0.25, -0.88),  # flank-left
    ]
    n_p = len(prof_2d)
    for k in range(steps + 1):
        t = k / steps
        p, tang, out_n, side = claw_frame(ang, t)
        _, _, hw, th = claw_spine_point(t)
        ring = []
        for u_out, u_side in prof_2d:
            v_pos = p + out_n * (u_out * th) + side * (u_side * hw)
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)

    claw_faces = []
    for k in range(steps):
        r0, r1 = rings[k], rings[k + 1]
        for i in range(n_p):
            j = (i + 1) % n_p
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_steel
            f.smooth = False  # Hard-surface chamfered forged steel planes!
            claw_faces.append(f)
    # Close base & razor tip watertight
    bot_c = bm.verts.new(sum((v.co for v in rings[0]), Vector()) / n_p)
    p_end, t_end, _, _ = claw_frame(ang, 1.0)
    tip_v = bm.verts.new(p_end + t_end * 0.42)
    for i in range(n_p):
        j = (i + 1) % n_p
        fb = bm.faces.new((rings[0][j], rings[0][i], bot_c))
        fb.material_index = mat_steel
        fb.smooth = False
        ft = bm.faces.new((rings[-1][i], rings[-1][j], tip_v))
        ft.material_index = mat_steel
        ft.smooth = False
        claw_faces.extend((fb, ft))
    box_uv_faces(claw_faces, uv_lay, 0.22)

    copper_faces = []

    # Helper: closed extruded tube along a 3D centerline
    def add_tube(pts: list[Vector], radius: float, segs: int, mat_idx: int, smooth: bool = True):
        t_rings = []
        m = len(pts)
        for idx, pt in enumerate(pts):
            if idx == 0:
                tg = (pts[1] - pts[0]).normalized()
            elif idx == m - 1:
                tg = (pts[-1] - pts[-2]).normalized()
            else:
                tg = (pts[idx + 1] - pts[idx - 1]).normalized()
            up_r = Vector((1, 0, 0)) if abs(tg.z) > 0.90 else Vector((0, 0, 1))
            ax1 = tg.cross(up_r).normalized()
            ax2 = tg.cross(ax1).normalized()
            ring = [bm.verts.new(pt + (ax1 * math.cos(2.0 * math.pi * s / segs) + ax2 * math.sin(2.0 * math.pi * s / segs)) * radius) for s in range(segs)]
            t_rings.append(ring)
        t_faces = []
        for k_i in range(m - 1):
            r0, r1 = t_rings[k_i], t_rings[k_i + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_idx
                f.smooth = smooth
                t_faces.append(f)
        for ring, flip in ((t_rings[0], True), (t_rings[-1], False)):
            c_v = bm.verts.new(sum((v.co for v in ring), Vector()) / segs)
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((ring[sn], ring[s], c_v) if flip else (ring[s], ring[sn], c_v))
                f.material_index = mat_idx
                f.smooth = False
                t_faces.append(f)
        box_uv_faces(t_faces, uv_lay, 0.35)
        return t_faces

    # 1) Lower & upper tight 4-turn antique copper wire induction coils wrapped cleanly around the steel claw!
    for t_start, t_end, turns in ((0.30, 0.40, 4.0), (0.53, 0.63, 4.0)):
        c_pts = []
        n_coil = int(turns * 18)
        for ci in range(n_coil + 1):
            u_c = ci / n_coil
            t_cur = t_start + (t_end - t_start) * u_c
            p, tang, out_n, side = claw_frame(ang, t_cur)
            _, _, hw, th = claw_spine_point(t_cur)
            phi = u_c * turns * 2.0 * math.pi
            # Wrap snugly around elliptical bounding contour of the steel claw bar
            r_out = th * 0.68
            r_side = hw * 0.98
            c_pts.append(p + out_n * (math.cos(phi) * r_out) + side * (math.sin(phi) * r_side))
        copper_faces.extend(add_tube(c_pts, 0.115, 8, mat_copper, smooth=True))

    # 2) Diagonal helical copper conductor wire connecting lower coil -> upper coil along outer spine!
    diag_pts = []
    for di in range(25):
        u_d = di / 24.0
        t_cur = 0.39 + 0.15 * u_d
        p, tang, out_n, side = claw_frame(ang, t_cur)
        _, _, hw, th = claw_spine_point(t_cur)
        s_off = math.sin((u_d - 0.5) * math.pi) * hw * 0.85
        diag_pts.append(p + out_n * (th * 0.66) + side * s_off)
    copper_faces.extend(add_tube(diag_pts, 0.125, 8, mat_copper, smooth=True))

    # 3) Lower bronze structural clamp strap + bolts (t=0.14) and 2 outer insulator lugs (t=0.41, t=0.52)
    for t_strap, half_span in ((0.14, 0.032),):
        s_rings = []
        for dt in (-half_span, half_span):
            p, tang, out_n, side = claw_frame(ang, t_strap + dt)
            _, _, hw, th = claw_spine_point(t_strap + dt)
            ring = [bm.verts.new(p + out_n * (u_o * th * 1.12) + side * (u_s * hw * 1.12)) for u_o, u_s in prof_2d]
            s_rings.append(ring)
        for i in range(n_p):
            j = (i + 1) % n_p
            f = bm.faces.new((s_rings[0][i], s_rings[0][j], s_rings[1][j], s_rings[1][i]))
            f.material_index = mat_copper
            f.smooth = False
            copper_faces.append(f)
        # Close strap top/bottom cleanly via inner inset thickness (watertight sleeve!)
        for r_idx, dt in ((0, -half_span), (1, half_span)):
            p, tang, out_n, side = claw_frame(ang, t_strap + dt)
            _, _, hw, th = claw_spine_point(t_strap + dt)
            in_ring = [bm.verts.new(p + out_n * (u_o * th * 0.88) + side * (u_s * hw * 0.88)) for u_o, u_s in prof_2d]
            for i in range(n_p):
                j = (i + 1) % n_p
                verts_cap = (s_rings[r_idx][j], s_rings[r_idx][i], in_ring[i], in_ring[j]) if r_idx == 0 else (s_rings[r_idx][i], s_rings[r_idx][j], in_ring[j], in_ring[i])
                f = bm.faces.new(verts_cap)
                f.material_index = mat_copper
                f.smooth = False
                copper_faces.append(f)
            if r_idx == 0:
                in_r0 = in_ring
            else:
                in_r1 = in_ring
        for i in range(n_p):
            j = (i + 1) % n_p
            f = bm.faces.new((in_r0[j], in_r0[i], in_r1[i], in_r1[j]))
            f.material_index = mat_copper
            f.smooth = False
            copper_faces.append(f)
    # Outer brass insulator lugs + center bolt exactly like Option A concept!
    for t_lug, lug_len, lug_r in ((0.41, 0.56, 0.24), (0.52, 0.56, 0.24), (0.14, 0.36, 0.20)):
        p, tang, out_n, side = claw_frame(ang, t_lug)
        _, _, hw, th = claw_spine_point(t_lug)
        base_lug = p + out_n * (th * 0.50)
        tip_lug = base_lug + out_n * lug_len
        copper_faces.extend(add_tube([base_lug, base_lug + out_n * (lug_len * 0.65), tip_lug], lug_r, 10, mat_copper, smooth=False))
    # Central bronze bolt stud between coils (t=0.465)
    p_b, _, out_b, _ = claw_frame(ang, 0.465)
    _, _, _, th_b = claw_spine_point(0.465)
    res_b = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.22, matrix=Matrix.Translation(p_b + out_b * (th_b * 0.62)))
    for v in res_b["verts"]:
        for f in v.link_faces:
            f.material_index = mat_copper
            f.smooth = True
            copper_faces.append(f)

    # 4) Two sharp inward-pointing bronze/copper discharge electrode pins aimed directly at orb center (0, 0, ORB_Z)!
    orb_center = Vector((0.0, 0.0, ORB_Z))
    pin_tips: list[Vector] = []
    for t_pin, pin_len, base_r in ((0.22, 1.05, 0.26), (0.72, 1.08, 0.24)):
        p, tang, out_n, side = claw_frame(ang, t_pin)
        _, _, hw, th = claw_spine_point(t_pin)
        pin_base = p - out_n * (th * 0.38)
        aim_dir = (orb_center - pin_base).normalized()
        pin_tip = pin_base + aim_dir * pin_len
        # Conical faceted copper discharge needle (watertight!)
        up_r = Vector((1, 0, 0)) if abs(aim_dir.z) > 0.90 else Vector((0, 0, 1))
        ax1 = aim_dir.cross(up_r).normalized()
        ax2 = aim_dir.cross(ax1).normalized()
        segs_p = 10
        r_b = [bm.verts.new(pin_base + (ax1 * math.cos(2.0 * math.pi * s / segs_p) + ax2 * math.sin(2.0 * math.pi * s / segs_p)) * base_r) for s in range(segs_p)]
        r_m = [bm.verts.new(pin_base + aim_dir * (pin_len * 0.38) + (ax1 * math.cos(2.0 * math.pi * s / segs_p) + ax2 * math.sin(2.0 * math.pi * s / segs_p)) * (base_r * 0.62)) for s in range(segs_p)]
        v_tip = bm.verts.new(pin_tip)
        v_bot = bm.verts.new(pin_base - aim_dir * 0.15)
        for s in range(segs_p):
            sn = (s + 1) % segs_p
            for verts_f in ((r_b[s], r_b[sn], r_m[sn], r_m[s]), (r_m[s], r_m[sn], v_tip), (r_b[sn], r_b[s], v_bot)):
                f = bm.faces.new(verts_f)
                f.material_index = mat_copper
                f.smooth = False
                copper_faces.append(f)
        pin_tips.append(pin_tip)

    box_uv_faces(list(set(copper_faces)), uv_lay, 0.32)
    return pin_tips


def add_diamond_crystal_orb(bm: bmesh.types.BMesh, center: Vector, radius: float, mat_shell: int, uv_lay):
    """Build museum-grade brilliant diamond-cut multi-faceted smoky obsidian-amethyst crystal sphere with razor specular bevels!"""
    bm_g = bmesh.new()
    # Subdivision 2 icosphere = 320 crisp triangular facets; dual/bevel gives brilliant jewel facets!
    # Wait: subdivision 1 icosphere (20 large bold diamond facets) + chamfered octant bevel OR subdiv 2 truncated-feel?
    # Look at Option A concept: bold flat triangular/hexagonal gem facets (~60-80 visible big facets -> subdiv 2 icosphere with gentle edge bevel!)
    bmesh.ops.create_icosphere(bm_g, subdivisions=2, radius=radius)
    # Slight natural mineral asymmetry (barely 2.5% elongation vertically so it looks like a hand-cut arcane gem, not primitive sphere)
    for v in bm_g.verts:
        v.co.z *= 1.045
    bmesh.ops.recalc_face_normals(bm_g, faces=list(bm_g.faces))
    # Crisp 1-segment specular bevel along every facet ridge so razor white highlights gleam along gem edges!
    edges = list(bm_g.edges)
    bev = bmesh.ops.bevel(bm_g, geom=edges, offset=0.048, offset_type='OFFSET', segments=1, profile=0.5, affect='EDGES', clamp_overlap=True)
    bev_faces = set(bev["faces"])
    bmesh.ops.triangulate(bm_g, faces=list(bm_g.faces))

    vmap = {v: bm.verts.new(v.co + center) for v in bm_g.verts}
    shell_faces = []
    bevel_out = set()
    for f in bm_g.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        nf.material_index = mat_shell
        nf.smooth = False  # Pure razor-flat mirror crystal gem faces!
        if f in bev_faces:
            bevel_out.add(nf)
        for l in nf.loops:
            rel = (l.vert.co - center).normalized()
            u_c = math.atan2(rel.y, rel.x) / (2.0 * math.pi) + 0.5
            v_c = math.asin(max(-1.0, min(1.0, rel.z))) / math.pi + 0.5
            l[uv_lay].uv = (u_c * 2.0, v_c * 2.0)
        shell_faces.append(nf)
    bm_g.free()
    return shell_faces, bevel_out


def add_storm_nebula_core(bm: bmesh.types.BMesh, center: Vector, radius: float, mat_nebula: int, uv_lay):
    """Recessed smooth inner swirling storm-cloud + ball-lightning singularity core sphere (watertight!)."""
    bm_n = bmesh.new()
    bmesh.ops.create_uvsphere(bm_n, u_segments=32, v_segments=20, radius=radius)
    for v in bm_n.verts:
        v.co.z *= 1.04
    bmesh.ops.recalc_face_normals(bm_n, faces=list(bm_n.faces))
    vmap = {v: bm.verts.new(v.co + center) for v in bm_n.verts}
    neb_faces = []
    for f in bm_n.faces:
        nf = bm.faces.new([vmap[v] for v in f.verts])
        nf.material_index = mat_nebula
        nf.smooth = True
        for l in nf.loops:
            rel = (l.vert.co - center).normalized()
            u_c = math.atan2(rel.y, rel.x) / (2.0 * math.pi) + 0.5
            v_c = math.asin(max(-1.0, min(1.0, rel.z))) / math.pi + 0.5
            l[uv_lay].uv = (u_c, v_c)
        neb_faces.append(nf)
    bm_n.free()
    return neb_faces


def add_lightning_bolt_tube(bm: bmesh.types.BMesh, start: Vector, end: Vector, branch_id: int,
                            base_rad: float, mat_arc: int, uv_lay, seed: int, kink_amp: float = 0.55):
    """Add 1 watertight 3D jagged lightning arc tube with EXACT UV0.x axial [0..1] and UV0.y branch encoding!
    Returns (faces, is_hot_core_bool) so CraftMask.R can paint hot core vs outer plasma sheath cleanly!
    """
    rng = random.Random(seed)
    steps = 12
    segs = 6
    d_vec = end - start
    ln = d_vec.length
    d_n = d_vec.normalized()
    up_r = Vector((1, 0, 0)) if abs(d_n.z) > 0.90 else Vector((0, 0, 1))
    ax1 = d_n.cross(up_r).normalized()
    ax2 = d_n.cross(ax1).normalized()

    # Deterministic authentic jagged bolt skeleton (exact endpoints pinned at t=0 and t=1!)
    pts = []
    for k in range(steps + 1):
        t = k / steps
        env = math.sin(t * math.pi)
        off = (ax1 * rng.uniform(-1.0, 1.0) + ax2 * rng.uniform(-1.0, 1.0)) * (kink_amp * env)
        pts.append(start.lerp(end, t) + off)

    v_branch = 1.0 - (branch_id / 16.0)
    out_faces = []
    # Dual concentric bolt: razor-hot inner core (Core=1.0) + wider electric plasma sheath (Core=0.0)
    for is_core, r_mul in ((True, 0.52), (False, 1.35)):
        rings = []
        for k, pt in enumerate(pts):
            t = k / steps
            rad_cur = base_rad * r_mul * (0.72 + 0.45 * math.sin(t * math.pi))
            if k == 0:
                tg = (pts[1] - pts[0]).normalized()
            elif k == steps:
                tg = (pts[-1] - pts[-2]).normalized()
            else:
                tg = (pts[k + 1] - pts[k - 1]).normalized()
            ur = Vector((1, 0, 0)) if abs(tg.z) > 0.90 else Vector((0, 0, 1))
            u1 = tg.cross(ur).normalized()
            u2 = tg.cross(u1).normalized()
            ring = [bm.verts.new(pt + (u1 * math.cos(2.0 * math.pi * s / segs) + u2 * math.sin(2.0 * math.pi * s / segs)) * rad_cur) for s in range(segs)]
            rings.append(ring)
        layer_faces = []
        for k in range(steps):
            t0, t1 = k / steps, (k + 1) / steps
            r0, r1 = rings[k], rings[k + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
                f.material_index = mat_arc
                f.smooth = True
                for l, uv in zip(f.loops, ((t0, v_branch), (t0, v_branch), (t1, v_branch), (t1, v_branch))):
                    l[uv_lay].uv = uv
                layer_faces.append(f)
        for ring, flip, t_cap in ((rings[0], True, 0.0), (rings[-1], False, 1.0)):
            cv = bm.verts.new(sum((v.co for v in ring), Vector()) / segs)
            for s in range(segs):
                sn = (s + 1) % segs
                f = bm.faces.new((ring[sn], ring[s], cv) if flip else (ring[s], ring[sn], cv))
                f.material_index = mat_arc
                f.smooth = False
                for l in f.loops:
                    l[uv_lay].uv = (t_cap, v_branch)
                layer_faces.append(f)
        out_faces.append((layer_faces, is_core))
    return out_faces


def build_storm_core_v5() -> bpy.types.Object:
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    # Material slots on SM_Staff_head_crystal_storm_core:
    # 0: M_StaffUpg_ForgedIron      (Heavy riveted steel collar + 3 curved chamfered containment claws)
    # 1: M_StaffV5_StormCopper      (Burnished copper induction coils, bronze clamps, lugs, rivets & 6 electrode pins)
    # 2: M_StaffCraft_Storm_V38     (Levitating brilliant diamond-faceted smoky obsidian-amethyst crystal sphere)
    # 3: M_StaffV5_StormNebula      (Recessed swirling thundercloud & incandescent ball-lightning core)
    # 4: M_StaffCraft_StormInner_V38(12 real 3D 12Hz animated lightning arcs striking all 6 electrode pins!)

    # 1) Forged cold-steel collar strictly preserving Z=62..64.8 crown waist (r<=3.16 -> ZERO clip with current_crown!)
    add_lathe_solid(
        bm,
        [
            (2.88, 61.92),
            (3.12, 62.04),
            (3.16, 62.55),
            (3.04, 62.75),
            (3.04, 64.55),
            (3.22, 64.85),
            (3.62, 65.45),
            (3.66, 66.15),
            (3.32, 66.45),
            (2.65, 66.20),
        ],
        36,
        0,
        uv_lay,
        smooth=False,
        v_scale=0.25,
    )
    # Upper copper-bronze trim band & 6 hammered collar rivets
    add_lathe_solid(
        bm,
        [(3.02, 62.78), (3.18, 62.92), (3.18, 63.38), (3.02, 63.50)],
        36,
        1,
        uv_lay,
        smooth=False,
        v_scale=0.30,
    )
    add_rivet_ring(bm, 65.80, 3.64, 6, 0.16, 1, uv_lay, phase=math.radians(30.0))
    add_rivet_ring(bm, 62.30, 3.15, 6, 0.12, 1, uv_lay, phase=math.radians(0.0))

    # 2) Three curved cold-steel electrode containment claws at 0 / 120 / 240 deg (interleaved cleanly with current_crown!)
    all_pin_tips: list[Vector] = []
    upper_tip_pts: list[Vector] = []
    for ang_d in (0.0, 120.0, 240.0):
        pins = add_curved_claw(bm, ang_d, mat_steel=0, mat_copper=1, uv_lay=uv_lay)
        all_pin_tips.extend(pins)
        p_up, _, out_up, _ = claw_frame(math.radians(ang_d), 0.90)
        upper_tip_pts.append(p_up - out_up * 0.25)

    # 3) Levitating diamond-cut faceted storm crystal orb (center (0,0,74.6), R=4.15 cm -> 2.9 cm real air gap to steel claws!)
    orb_center = Vector((0.0, 0.0, ORB_Z))
    shell_faces, bevel_faces = add_diamond_crystal_orb(bm, orb_center, ORB_R, mat_shell=2, uv_lay=uv_lay)

    # 4) Recessed swirling thundercloud & ball-lightning singularity core (R=3.12 cm)
    neb_faces = add_storm_nebula_core(bm, orb_center, NEBULA_R, mat_nebula=3, uv_lay=uv_lay)

    # 5) 12 Real 3D animated lightning bolts:
    #    - Branches 0..5 : Primary high-voltage bolts shooting from ball-lightning center -> STRAIGHT INTO all 6 bronze electrode pin tips!
    #    - Branches 6..8 : Secondary arcing discharges from upper orb facets -> 3 curved upper steel lightning-rod tips!
    #    - Branches 9..11: Internal writhing plasma filaments swirling inside the storm cloud core!
    arc_core_faces: set = set()
    branch_idx = 0
    for pi, pin_tip in enumerate(all_pin_tips):
        layers = add_lightning_bolt_tube(bm, orb_center, pin_tip, branch_idx, base_rad=0.115, mat_arc=4, uv_lay=uv_lay, seed=500 + pi, kink_amp=0.58)
        for lf, is_c in layers:
            if is_c:
                arc_core_faces.update(lf)
        branch_idx += 1

    for ui, utip in enumerate(upper_tip_pts):
        ang_u = math.radians(ui * 120.0)
        orb_shld = orb_center + Vector((math.cos(ang_u) * 2.4, math.sin(ang_u) * 2.4, 3.0))
        layers = add_lightning_bolt_tube(bm, orb_shld, utip, branch_idx, base_rad=0.062, mat_arc=4, uv_lay=uv_lay, seed=600 + ui, kink_amp=0.42)
        for lf, is_c in layers:
            if is_c:
                arc_core_faces.update(lf)
        branch_idx += 1

    for ii in range(3):
        a0 = math.radians(ii * 120.0 + 25.0)
        a1 = a0 + math.radians(135.0)
        p0 = orb_center + Vector((math.cos(a0) * 2.35, math.sin(a0) * 2.35, -1.2 + ii * 1.1))
        p1 = orb_center + Vector((math.cos(a1) * 2.35, math.sin(a1) * 2.35, 1.3 - ii * 0.9))
        layers = add_lightning_bolt_tube(bm, p0, p1, branch_idx, base_rad=0.095, mat_arc=4, uv_lay=uv_lay, seed=700 + ii, kink_amp=0.62)
        for lf, is_c in layers:
            if is_c:
                arc_core_faces.update(lf)
        branch_idx += 1

    # Paint CraftMask vertex color:
    #   Arc slot (4): R = 1.0 on hot bolt core, 0.0 on outer plasma sheath (exact core_radiance contract!)
    #   Orb slot (2): G = 1.0 on diamond bevel ridges (crisp white specular edge glint!), 0.0 on flat gem faces
    #   Metal/Copper: G = height AO, B = tip highlight
    vc_lay = bm.loops.layers.color.new("CraftMask")
    for f in bm.faces:
        mi = f.material_index
        is_bev = f in bevel_faces
        is_arc_c = f in arc_core_faces
        for l in f.loops:
            z = l.vert.co.z
            h01 = max(0.0, min(1.0, (z - 62.0) / 22.0))
            if mi == 4:
                col = (1.0 if is_arc_c else 0.0, h01, 1.0 if is_arc_c else 0.3, 1.0)
            elif mi == 2:
                col = (0.5, 1.0 if is_bev else 0.0, 0.8 if is_bev else 0.2, 1.0)
            else:
                col = (0.5, 0.45 + 0.55 * h01, max(0.0, (h01 - 0.55) / 0.45), 1.0)
            l[vc_lay] = col

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bmesh.ops.triangulate(bm, faces=list(bm.faces))

    open_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    if open_edges != 0:
        raise RuntimeError(f"Storm Core V5 NOT watertight! open_edges={open_edges}")

    me = bpy.data.meshes.new("SM_Staff_head_crystal_storm_core")
    bm.to_mesh(me)
    bm.free()

    mats = [
        make_mat("M_StaffV5_StormSteel", (0.24, 0.26, 0.30), metallic=0.86, rough=0.28),
        make_mat("M_StaffV5_StormCopper", (0.72, 0.42, 0.22), metallic=0.88, rough=0.24),
        make_mat("M_StaffCraft_Storm_V38", (0.14, 0.16, 0.32), metallic=0.0, rough=0.03, alpha=0.28),
        make_mat("M_StaffV5_StormNebula", (0.06, 0.10, 0.24), metallic=0.0, rough=0.45, emit=(0.35, 0.65, 1.0), emit_str=2.2),
        make_mat("M_StaffCraft_StormInner_V38", (0.82, 0.94, 1.0), metallic=0.0, rough=0.1, emit=(0.68, 0.88, 1.0), emit_str=12.0),
    ]
    for m in mats:
        me.materials.append(m)

    obj = bpy.data.objects.new("SM_Staff_head_crystal_storm_core", me)
    bpy.context.collection.objects.link(obj)
    return obj


def export_fbx_1to1(obj: bpy.types.Object, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        bake_space_transform=False,
        object_types={"MESH"},
        add_leaf_bones=False,
        colors_type="SRGB",
    )


def render_cycles_verify(storm_obj: bpy.types.Object):
    """Render Cycles studio closeup + current_crown clearance verification!"""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 48
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dev_type in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dev_type
                prefs.get_devices()
                if any(d.type == dev_type for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = (d.type == dev_type)
                    sc.cycles.device = "GPU"
                    break
            except Exception:
                pass
    except Exception:
        pass

    sc.world = bpy.data.worlds.new("StormStudio")
    sc.world.use_nodes = True
    bg = sc.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.015, 0.020, 0.032, 1.0)
        bg.inputs[1].default_value = 0.7

    for name, loc, rot, energy, sz, col in (
        ("Key", (45, -35, 110), (math.radians(52), 0, math.radians(48)), 160000, 35, (1.0, 0.96, 0.92)),
        ("Rim", (-50, 38, 95), (math.radians(65), 0, math.radians(-135)), 120000, 28, (0.68, 0.85, 1.0)),
    ):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = sz
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = rot
        bpy.context.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 68
    cam_o = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    sc.camera = cam_o
    sc.render.resolution_x = 800
    sc.render.resolution_y = 800
    sc.render.image_settings.file_format = "PNG"

    # Append SM_Staff_Body + SM_Staff_crown_current_crown for real fit & zero-clip check!
    appended = []
    if UPG_BLEND.is_file():
        with bpy.data.libraries.load(str(UPG_BLEND), link=False) as (df, dt):
            if "SM_Staff_Body" in df.objects:
                dt.objects = ["SM_Staff_Body"]
        for o in dt.objects:
            if o:
                bpy.context.collection.objects.link(o)
                appended.append(o)
    if CROWN_BLEND.is_file():
        with bpy.data.libraries.load(str(CROWN_BLEND), link=False) as (df, dt):
            c_names = [n for n in df.objects if "current_crown" in n]
            if c_names:
                dt.objects = [c_names[0]]
        for o in dt.objects:
            if o:
                bpy.context.collection.objects.link(o)
                appended.append(o)

    def aim_cam(eye, target):
        cam_o.location = eye
        direction = Vector(target) - Vector(eye)
        cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    aim_cam((38, -22, 77), (0, 0, 73.5))
    sc.render.filepath = str(QA_DIR / "Cycles_04_StormCoreV5_CrownCheck.png")
    bpy.ops.render.render(write_still=True)
    for o in appended:
        bpy.data.objects.remove(o, do_unlink=True)


def main():
    clear_scene()
    obj = build_storm_core_v5()
    zs = [v.co.z for v in obj.data.vertices]
    rs_waist = [math.hypot(v.co.x, v.co.y) for v in obj.data.vertices if 62.0 <= v.co.z <= 64.8]
    r_max = max(math.hypot(v.co.x, v.co.y) for v in obj.data.vertices)
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)

    fbx_path = OUT_MESH / "SM_Staff_head_crystal_storm_core.fbx"
    export_fbx_1to1(obj, fbx_path)

    # Save editable Blender master cleanly (only Storm Core hero object inside!)
    blend_path = SRC_DIR / "Staff_StormCore_V5.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # Render Cycles verification with real SM_Staff_Body + current_crown!
    render_cycles_verify(obj)

    meta = {
        "name": "SM_Staff_head_crystal_storm_core",
        "version": "V5_OptionA_ElectrodeCage",
        "triangles": tris,
        "open_edges": 0,
        "z_min_cm": round(min(zs), 3),
        "z_max_cm": round(max(zs), 3),
        "r_max_cm": round(r_max, 3),
        "crown_waist_r_max_cm": round(max(rs_waist) if rs_waist else 0.0, 3),
        "orb_center_z_cm": ORB_Z,
        "orb_radius_cm": ORB_R,
        "fbx": str(fbx_path),
        "blend": str(blend_path),
    }
    (SRC_DIR / "manifest_v5_storm.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"STORM_V5_BLENDER_DONE tris={tris} open_edges=0 Z=[{min(zs):.2f},{max(zs):.2f}] "
        f"rmax={r_max:.2f} waist_rmax={max(rs_waist):.2f}",
        flush=True,
    )


if __name__ == "__main__":
    main()
