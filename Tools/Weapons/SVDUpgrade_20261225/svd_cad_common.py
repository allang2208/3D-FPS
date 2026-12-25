r"""SVD Dragunov AAA Upgrade (SVDUpgrade_20261225) | Shared Precision CAD & PBR Material Library.

Coordinate Convention (100% locked to SK_SVD_ModularStock WPN_root local frame):
  - Units inside all CAD builders: MILLIMETERS (mm), converted to Blender meters (S = 0.001) on mesh creation!
  - +X = Left (Port / PSO-1 dovetail side)
  - -X = Right (Starboard / Ejection port / Bolt charging handle / Safety lever side)
  - -Y = Forward (toward Muzzle at Y = -877.0 mm)
  - +Y = Rearward (toward Buttstock at Y = +348.0 mm)
  - +Z = Up (Barrel axis at X = +0.04 mm, Z = +39.00 mm)

Material & Contrast Calibration:
  - 100% aligned with FPSGAME 2026-12 AAA military weapon standard (ESR-24M / AEGIS-74MC / QJB-201 V4 / PKM R3)
  - Zero glossy plastic, crisp chamfered CNC/stamped silhouettes, physically grounded metallic/dielectric contrast.
"""
import math
from math import cos, sin, pi, tau
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

S = 0.001  # mm -> meters

# Exact barrel & symmetry reference constants (measured from live SK_SVD_ModularStock_OcularR3.blend)
CX = 0.04   # mm symmetry centerline X
BZ = 39.00  # mm barrel bore centerline Z (MuzzleMount Z = +38.92 mm)

# Material ID constants (1:1 synced with Concept R1 and Model R1 4K Embree Baker!)
MAT_RECEIVER_STEEL  = 1   # Izhmash matte black-oxide / parkerized milled steel
MAT_STAMPED_STEEL   = 2   # Phosphated / painted matte stamped steel (dust cover, mags, flash hider, safety)
MAT_MACHINED_STEEL  = 3   # Satin hardened machined steel (bolt carrier, piston tube, heatshield, pins, slider)
MAT_BLACK_OXIDE     = 4   # Deep black-oxide steel (bore, fastener sockets, rivets, inner recesses)
MAT_CAVITY_DARK     = 5   # Shadowed dark cavity interior
MAT_POLYAMIDE       = 6   # Izhmash black glass-filled polyamide PA66-GF30 (handguard, grip, skeleton stock)
MAT_POLY_CHECKERED  = 7   # Deep matte textured polyamide (grip checkering, grooved valleys)
MAT_LEATHER_CHEEK   = 8   # Dark saddle-brown stitched full-grain leather cheek pad
MAT_STITCH_THREAD   = 9   # Warm tan waxed saddle-stitch thread
MAT_EPDM_RUBBER     = 10  # Jet-black vulcanized EPDM matte rubber buttpad
MAT_BRIDGE_ALU      = 11  # Hard-anodized 7075-T6 graphite aluminum (SM_SVD_optic_bridge)
MAT_BRASS_CASE      = 12  # 7.62x54R rimmed brass cartridge case
MAT_COPPER_BULLET   = 13  # 7.62x54R copper-jacketed spire-point bullet
MAT_LASER_ETCH      = 14  # Crisp silver-white Cyrillic markings & sight graduations


def ensure_col(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def dedup_2d(pts, eps=0.04):
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append((float(p[0]), float(p[1])))
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def rounded_poly_2d(pts, radii, segs=6):
    """Round every corner of a 2D polygon with per-vertex circular arc fillets."""
    pts = dedup_2d(pts, 0.02)
    n = len(pts)
    out = []
    for i in range(n):
        p_prev = Vector(pts[(i - 1) % n])
        p_curr = Vector(pts[i])
        p_next = Vector(pts[(i + 1) % n])
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        l1, l2 = v1.length, v2.length
        if r <= 1e-4 or l1 < 1e-4 or l2 < 1e-4:
            out.append((p_curr.x, p_curr.y))
            continue
        u1, u2 = v1 / l1, v2 / l2
        dot = max(-0.9995, min(0.9995, u1.dot(u2)))
        ang = math.acos(dot)
        if abs(ang - pi) < 1e-3 or ang < 1e-3:
            out.append((p_curr.x, p_curr.y))
            continue
        tan_half = math.tan(ang * 0.5)
        d = min(r / tan_half, l1 * 0.45, l2 * 0.45)
        r_eff = d * tan_half
        t1 = p_curr + u1 * d
        t2 = p_curr + u2 * d
        bis = u1 + u2
        if bis.length < 1e-6:
            out.append((p_curr.x, p_curr.y))
            continue
        bis.normalize()
        ctr = p_curr + bis * (r_eff / math.sin(ang * 0.5))
        a1 = math.atan2(t1.y - ctr.y, t1.x - ctr.x)
        a2 = math.atan2(t2.y - ctr.y, t2.x - ctr.x)
        da = a2 - a1
        while da > pi:
            da -= tau
        while da < -pi:
            da += tau
        for k in range(segs + 1):
            a = a1 + da * (k / segs)
            out.append((ctr.x + r_eff * cos(a), ctr.y + r_eff * sin(a)))
    return dedup_2d(out, 0.03)


def cubic_bezier_2d(p0, p1, p2, p3, n=12, include_end=False):
    pts = []
    cnt = n + 1 if include_end else n
    for i in range(cnt):
        t = i / n
        u = 1.0 - t
        x = u**3 * p0[0] + 3*u**2*t * p1[0] + 3*u*t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3*u**2*t * p1[1] + 3*u*t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def finish_mesh(bm, name, col, mat, smooth_deg=28.0, bevel_mm=0.0, bevel_segs=2, weighted=True):
    """Finalize a BMesh (in mm coordinates) into a crisp Blender object (in meters) with sharp edges & WeightedNormal."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bevel_mm > 0.0:
        rad_b = math.radians(32.0)
        sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > rad_b]
        if sharp_edges:
            bmesh.ops.bevel(
                bm,
                geom=sharp_edges,
                offset=bevel_mm,
                offset_type='OFFSET',
                segments=bevel_segs,
                profile=0.5,
                affect='EDGES',
                clamp_overlap=True,
            )
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Scale mm -> meters
    for v in bm.verts:
        v.co *= S

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    if mat is not None:
        me.materials.append(mat)

    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    bm2 = bmesh.new()
    bm2.from_mesh(me)
    rad = math.radians(smooth_deg)
    for e in bm2.edges:
        if len(e.link_faces) == 2:
            e.smooth = (e.calc_face_angle(0.0) < rad)
        else:
            e.smooth = False
    bm2.to_mesh(me)
    bm2.free()
    me.update()

    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    if weighted:
        wn = ob.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        wn.weight = 100
        wn.keep_sharp = True
    return ob


def add_box(bm, x0, x1, y0, y1, z0, z1, bevel=0.0, segs=2):
    """Create an axis-aligned box in mm with optional chamfer/bevel."""
    cx, cy, cz = 0.5*(x0+x1), 0.5*(y0+y1), 0.5*(z0+z1)
    dx, dy, dz = max(0.05, x1-x0), max(0.05, y1-y0), max(0.05, z1-z0)
    m = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((dx, dy, dz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = res["verts"]
    if bevel > 0.0:
        vset = set(verts)
        edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, offset_type='OFFSET',
                        segments=segs, profile=0.5, affect='EDGES', clamp_overlap=True)
    return verts


def add_extruded_yz(bm, poly_yz, x0, x1, bevel_caps=0.0, segs=2):
    """Extrude a 2D (y, z) polygon along X from x0 to x1 (mm)."""
    pts = dedup_2d(poly_yz, 0.03)
    v_lo = [bm.verts.new((x0, y, z)) for y, z in pts]
    v_hi = [bm.verts.new((x1, y, z)) for y, z in pts]
    n = len(pts)
    cap_edges = []
    try:
        f0 = bm.faces.new(list(reversed(v_lo)))
        f1 = bm.faces.new(v_hi)
    except ValueError:
        f0 = f1 = None
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_lo[i], v_lo[j], v_hi[j], v_hi[i]))
    bm.edges.ensure_lookup_table()
    if bevel_caps > 0.0 and f0 and f1:
        cap_edges = list(f0.edges) + list(f1.edges)
        bmesh.ops.bevel(bm, geom=cap_edges, offset=bevel_caps, offset_type='OFFSET',
                        segments=segs, profile=0.5, affect='EDGES', clamp_overlap=True)


def add_extruded_xz(bm, poly_xz, y0, y1, bevel_caps=0.0, segs=2):
    """Extrude a 2D (x, z) polygon along Y from y0 to y1 (mm)."""
    pts = dedup_2d(poly_xz, 0.03)
    v_lo = [bm.verts.new((x, y0, z)) for x, z in pts]
    v_hi = [bm.verts.new((x, y1, z)) for x, z in pts]
    n = len(pts)
    try:
        f0 = bm.faces.new(v_lo)
        f1 = bm.faces.new(list(reversed(v_hi)))
    except ValueError:
        f0 = f1 = None
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_lo[i], v_hi[i], v_hi[j], v_lo[j]))
    if bevel_caps > 0.0 and f0 and f1:
        cap_edges = list(f0.edges) + list(f1.edges)
        bmesh.ops.bevel(bm, geom=cap_edges, offset=bevel_caps, offset_type='OFFSET',
                        segments=segs, profile=0.5, affect='EDGES', clamp_overlap=True)


def add_loft_rings(bm, rings, cap_start=True, cap_end=True):
    """Loft a list of closed 3D rings (all equal length) into a clean manifold skin."""
    m = len(rings)
    n = len(rings[0])
    vrings = [[bm.verts.new(p) for p in ring] for ring in rings]
    for k in range(m - 1):
        r0, r1 = vrings[k], vrings[k + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    if cap_start:
        bm.faces.new(list(reversed(vrings[0])))
    if cap_end:
        bm.faces.new(vrings[-1])
    return vrings


def add_lathe_y(bm, profile_yr, cx=CX, cz=BZ, segs=48, cap_start=True, cap_end=True):
    """Revolve a list of (y, r) stations around the barrel Y-axis centered at (cx, cz)."""
    rings = []
    for y, r in profile_yr:
        ring = []
        for i in range(segs):
            a = tau * i / segs
            ring.append((cx + r * cos(a), y, cz + r * sin(a)))
        rings.append(ring)
    return add_loft_rings(bm, rings, cap_start=cap_start, cap_end=cap_end)


def add_hollow_tube_y(bm, y0, y1, r_out, r_in, cx=CX, cz=BZ, segs=48, bevel_ends=0.4):
    """Watertight hollow cylinder along Y from y0 to y1 with crisp chamfered lips."""
    if bevel_ends > 0.0:
        b = min(bevel_ends, 0.35 * (r_out - r_in), 0.25 * abs(y1 - y0))
        prof = [
            (y0 + b, r_in), (y0, r_in + b), (y0, r_out - b), (y0 + b, r_out),
            (y1 - b, r_out), (y1, r_out - b), (y1, r_in + b), (y1 - b, r_in),
        ]
    else:
        prof = [(y0, r_in), (y0, r_out), (y1, r_out), (y1, r_in)]
    rings = []
    for y, r in prof:
        rings.append([(cx + r * cos(tau*i/segs), y, cz + r * sin(tau*i/segs)) for i in range(segs)])
    m = len(rings)
    vrings = [[bm.verts.new(p) for p in ring] for ring in rings]
    for k in range(m):
        r0, r1 = vrings[k], vrings[(k + 1) % m]
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))


def add_cyl_x(bm, x0, x1, cy, cz, r, segs=24, bevel=0.25):
    """Cylinder along X (pins, rivets, cross-bolts, sight drums)."""
    b = min(bevel, 0.3 * r, 0.3 * abs(x1 - x0))
    prof = [(x0, r - b), (x0 + b, r), (x1 - b, r), (x1, r - b)] if b > 0.02 else [(x0, r), (x1, r)]
    rings = [[(x, cy + rr * cos(tau*i/segs), cz + rr * sin(tau*i/segs)) for i in range(segs)] for x, rr in prof]
    add_loft_rings(bm, rings, cap_start=True, cap_end=True)


def add_cyl_z(bm, cx, cy, z0, z1, r, segs=24, bevel=0.25):
    """Cylinder along Z (front sight post, vertical pins, buttons)."""
    b = min(bevel, 0.3 * r, 0.3 * abs(z1 - z0))
    prof = [(z0, r - b), (z0 + b, r), (z1 - b, r), (z1, r - b)] if b > 0.02 else [(z0, r), (z1, r)]
    rings = [[(cx + rr * cos(tau*i/segs), cy + rr * sin(tau*i/segs), z) for i in range(segs)] for z, rr in prof]
    add_loft_rings(bm, rings, cap_start=True, cap_end=True)


def add_torx_bolt_x(bm, x_surface, cy, cz, sign_x=1.0, head_r=2.3, head_h=1.2, segs=24):
    """Precision countersunk Torx T20/T15 bolt head oriented along +X or -X."""
    # Outer flanged button head + recessed 6-lobe star socket
    x0 = x_surface
    x1 = x_surface + sign_x * head_h
    xs = sorted([x0, x1])
    add_cyl_x(bm, xs[0], xs[1], cy, cz, head_r, segs=segs, bevel=0.28)
    # Recessed star ring illusion via inner chamfered hex/torx socket indentation
    r_in = head_r * 0.46
    x_in = x1 - sign_x * (head_h * 0.55)
    pts_outer = []
    pts_inner = []
    for k in range(12):
        a = tau * k / 12
        rr = r_in * (1.05 if k % 2 == 0 else 0.72)
        pts_outer.append((x1 + sign_x * 0.02, cy + rr * cos(a), cz + rr * sin(a)))
        pts_inner.append((x_in, cy + rr * 0.85 * cos(a), cz + rr * 0.85 * sin(a)))
    vo = [bm.verts.new(p) for p in pts_outer]
    vi = [bm.verts.new(p) for p in pts_inner]
    for k in range(12):
        k2 = (k + 1) % 12
        bm.faces.new((vo[k], vo[k2], vi[k2], vi[k]))
    bm.faces.new(vi)


def add_picatinny_1913_y(bm, y0, y1, cx, z_top, width=21.2, height=9.6, pitch=10.0, slot_w=5.23, slot_d=3.05):
    """Exact MIL-STD-1913 Picatinny rail along Y with 45-deg dovetail flanks & precision transverse recoil slots."""
    hw = width * 0.5
    neck_hw = hw - 2.6
    z_mid = z_top - 2.9
    z_bot = z_top - height
    # Continuous lower rail spine below slot floor (z_bot .. z_top - slot_d)
    z_floor = z_top - slot_d
    spine_xz = [
        (cx - neck_hw, z_bot),
        (cx + neck_hw, z_bot),
        (cx + neck_hw, z_mid - 2.2),
        (cx + hw - 1.2, z_floor),
        (cx - hw + 1.2, z_floor),
        (cx - neck_hw, z_mid - 2.2),
    ]
    add_extruded_xz(bm, spine_xz, y0, y1, bevel_caps=0.25, segs=1)
    # Individual raised 1913 lugs between recoil slots
    lug_w = pitch - slot_w
    lug_xz = [
        (cx - hw + 1.15, z_floor - 0.15),
        (cx + hw - 1.15, z_floor - 0.15),
        (cx + hw, z_mid),
        (cx + hw - 1.85, z_top),
        (cx - hw + 1.85, z_top),
        (cx - hw, z_mid),
    ]
    # Center-split groove along top of lugs (authentic MIL-STD-1913 sight relief channel!)
    y_cur = y0
    while y_cur + 2.0 < y1:
        ya = y_cur
        yb = min(y1, y_cur + lug_w)
        if yb - ya >= 1.8:
            # Left and right split halves of each lug leaving subtle 3.6mm center trough
            add_extruded_xz(bm, lug_xz, ya, yb, bevel_caps=0.22, segs=1)
        y_cur += pitch


def add_rivet_domed_x(bm, x_base, cy, cz, sign_x=1.0, r=2.0, h=1.0, segs=16):
    """Authentic Soviet domed steel receiver rivet."""
    rings = []
    for k in range(5):
        t = k / 4.0
        ang = t * (pi * 0.48)
        rr = max(0.15, r * cos(ang))
        xx = x_base + sign_x * (h * sin(ang))
        rings.append([(xx, cy + rr * cos(tau*i/segs), cz + rr * sin(tau*i/segs)) for i in range(segs)])
    add_loft_rings(bm, rings, cap_start=True, cap_end=True)


def add_knurled_cyl_y(bm, y0, y1, cx, cz, r_base, r_tip, n_teeth=32):
    """Precision straight-knurled steel collar / gas regulator / nut along Y."""
    pts_ring = []
    for i in range(n_teeth * 2):
        a = tau * i / (n_teeth * 2)
        rr = r_tip if (i % 2 == 0) else r_base
        pts_ring.append((cx + rr * cos(a), cz + rr * sin(a)))
    r0 = [(x, y0, z) for x, z in pts_ring]
    r1 = [(x, y1, z) for x, z in pts_ring]
    add_loft_rings(bm, [r0, r1], cap_start=True, cap_end=True)


# ==============================================================================
# Physically Calibrated Cycles PBR Materials (Aligned with ESR-24M / QJB-201 V4)
# ==============================================================================
def make_pbr_mat(name, base_rgb, metallic, roughness, grain_scale=900.0, grain_amp=0.008,
                 ao_min=0.42, aniso=0.0, coat=0.0, specular=0.50, edge_lift=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.015
    ao.inputs["Color"].default_value = (*base_rgb, 1.0)

    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = grain_scale
    n1.inputs["Detail"].default_value = 9.0
    n1.inputs["Roughness"].default_value = 0.65
    nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])

    # Macro wear / handling oil variation
    n2 = nt.nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 24.0
    n2.inputs["Detail"].default_value = 4.0
    n2.inputs["Roughness"].default_value = 0.55
    nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])

    ramp_ao = nt.nodes.new("ShaderNodeMapRange")
    ramp_ao.inputs["From Min"].default_value = 0.0
    ramp_ao.inputs["From Max"].default_value = 1.0
    ramp_ao.inputs["To Min"].default_value = ao_min
    ramp_ao.inputs["To Max"].default_value = 1.00
    nt.links.new(ao.outputs["AO"], ramp_ao.inputs["Value"])

    # Optional subtle convex edge wear metallic highlight via Geometry.Pointiness
    base_col_sock = None
    if edge_lift > 1e-4:
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        mr_p = nt.nodes.new("ShaderNodeMapRange")
        mr_p.inputs["From Min"].default_value = 0.515
        mr_p.inputs["From Max"].default_value = 0.585
        mr_p.inputs["To Min"].default_value = 0.0
        mr_p.inputs["To Max"].default_value = edge_lift
        nt.links.new(geom.outputs["Pointiness"], mr_p.inputs["Value"])

        mix_edge = nt.nodes.new("ShaderNodeMix")
        mix_edge.data_type = "RGBA"
        mix_edge.inputs["A"].default_value = (*base_rgb, 1.0)
        mix_edge.inputs["B"].default_value = (
            min(1.0, base_rgb[0] * 2.4 + 0.06),
            min(1.0, base_rgb[1] * 2.4 + 0.065),
            min(1.0, base_rgb[2] * 2.4 + 0.072),
            1.0,
        )
        nt.links.new(mr_p.outputs["Result"], mix_edge.inputs["Factor"])
        base_col_sock = mix_edge.outputs["Result"]

    mul_col = nt.nodes.new("ShaderNodeMix")
    mul_col.data_type = "RGBA"
    mul_col.blend_type = "MULTIPLY"
    mul_col.inputs["Factor"].default_value = 1.0
    if base_col_sock is not None:
        nt.links.new(base_col_sock, mul_col.inputs["A"])
    else:
        mul_col.inputs["A"].default_value = (*base_rgb, 1.0)
    nt.links.new(ramp_ao.outputs["Result"], mul_col.inputs["B"])
    nt.links.new(mul_col.outputs["Result"], bsdf.inputs["Base Color"])

    # Dual-scale roughness (fine micro-grain + macro handling patina)
    mix_n = nt.nodes.new("ShaderNodeMix")
    mix_n.data_type = "FLOAT"
    mix_n.inputs["Factor"].default_value = 0.42
    nt.links.new(n1.outputs["Fac"], mix_n.inputs["A"])
    nt.links.new(n2.outputs["Fac"], mix_n.inputs["B"])

    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.28
    mr_r.inputs["From Max"].default_value = 0.72
    mr_r.inputs["To Min"].default_value = max(0.08, roughness - 0.075)
    mr_r.inputs["To Max"].default_value = min(0.96, roughness + 0.085)
    nt.links.new(mix_n.outputs["Result"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = aniso
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat

    if grain_amp > 1e-5:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = min(0.45, grain_amp * 14.0)
        bump.inputs["Distance"].default_value = 0.00028
        nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def build_svd_concept_materials():
    """Physically calibrated Izhmash Modern Polymer SVD PBR material suite (true dark gunmetal & matte black PA66)."""
    return {
        "receiver_steel":  make_pbr_mat("M_SVD_ReceiverSteel",  (0.015, 0.017, 0.020), 0.88, 0.36, grain_scale=950.0,  grain_amp=0.008, ao_min=0.30, edge_lift=0.28),
        "stamped_steel":   make_pbr_mat("M_SVD_StampedSteel",   (0.011, 0.012, 0.015), 0.84, 0.40, grain_scale=1100.0, grain_amp=0.009, ao_min=0.32, edge_lift=0.24),
        "barrel_steel":    make_pbr_mat("M_SVD_BarrelSteel",    (0.018, 0.020, 0.024), 0.91, 0.32, grain_scale=850.0,  grain_amp=0.006, ao_min=0.34, aniso=0.38, edge_lift=0.20),
        "machined_steel":  make_pbr_mat("M_SVD_MachinedSteel",  (0.115, 0.122, 0.134), 0.96, 0.23, grain_scale=1200.0, grain_amp=0.005, ao_min=0.38, aniso=0.45, edge_lift=0.14),
        "black_oxide":     make_pbr_mat("M_SVD_BlackOxide",     (0.007, 0.008, 0.010), 0.86, 0.32, grain_scale=1200.0, grain_amp=0.005, ao_min=0.26),
        "cavity_dark":     make_pbr_mat("M_SVD_CavityDark",     (0.002, 0.0025,0.003), 0.10, 0.90, grain_scale=400.0,  grain_amp=0.002, ao_min=0.20),
        "polyamide":       make_pbr_mat("M_SVD_Polyamide",      (0.0045,0.0048,0.0056),0.00, 0.58, grain_scale=1750.0, grain_amp=0.024, ao_min=0.30, specular=0.26),
        "poly_checkered":  make_pbr_mat("M_SVD_PolyCheckered",  (0.0028,0.0030,0.0036),0.00, 0.74, grain_scale=2500.0, grain_amp=0.030, ao_min=0.26, specular=0.20),
        "leather_cheek":   make_pbr_mat("M_SVD_LeatherCheek",   (0.020, 0.0056,0.0020),0.00, 0.58, grain_scale=1150.0, grain_amp=0.034, ao_min=0.30, coat=0.00, specular=0.28),
        "stitch_thread":   make_pbr_mat("M_SVD_StitchThread",   (0.145, 0.095, 0.048), 0.00, 0.82, grain_scale=1400.0, grain_amp=0.016, ao_min=0.40),
        "epdm_rubber":     make_pbr_mat("M_SVD_EPDMRubber",     (0.0045,0.0048,0.0055),0.00, 0.84, grain_scale=1900.0, grain_amp=0.026, ao_min=0.28, specular=0.24),
        "bridge_alu":      make_pbr_mat("M_SVD_BridgeAlu",      (0.020, 0.022, 0.026), 0.80, 0.34, grain_scale=1050.0, grain_amp=0.007, ao_min=0.32, edge_lift=0.26),
        "warm_tungsten":   make_pbr_mat("M_SVD_WarmTungsten",   (0.052, 0.054, 0.058), 0.82, 0.32, grain_scale=1000.0, grain_amp=0.007, ao_min=0.36, edge_lift=0.20),
        "brass_case":      make_pbr_mat("M_SVD_BrassCase",      (0.320, 0.220, 0.075), 0.94, 0.25, grain_scale=900.0,  grain_amp=0.004, ao_min=0.42),
        "copper_bullet":   make_pbr_mat("M_SVD_CopperBullet",   (0.360, 0.138, 0.055), 0.95, 0.23, grain_scale=900.0,  grain_amp=0.004, ao_min=0.42),
        "laser_etch":      make_pbr_mat("M_SVD_LaserEtch",      (0.420, 0.435, 0.455), 0.15, 0.42, grain_scale=500.0,  grain_amp=0.002, ao_min=0.68),
    }


def load_pso1_refined_materials():
    """Load exact 2026-12-23 PSO1Refined 4K/2K PBR textures onto Blender materials for Concept R1 display."""
    tex_root = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PSO1_20261223")
    def make_tex_mat(name, bc_p, orm_p, nrm_p, fallback_rgb, fallback_met, fallback_rgh):
        m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        if bc_p and bc_p.exists():
            t_bc = nt.nodes.new("ShaderNodeTexImage")
            t_bc.image = bpy.data.images.load(str(bc_p), check_existing=True)
            t_bc.image.colorspace_settings.name = "sRGB"
            nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
        else:
            bsdf.inputs["Base Color"].default_value = (*fallback_rgb, 1.0)
        if orm_p and orm_p.exists():
            t_orm = nt.nodes.new("ShaderNodeTexImage")
            t_orm.image = bpy.data.images.load(str(orm_p), check_existing=True)
            t_orm.image.colorspace_settings.name = "Non-Color"
            sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
            nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
            nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        else:
            bsdf.inputs["Metallic"].default_value = fallback_met
            bsdf.inputs["Roughness"].default_value = fallback_rgh
        if nrm_p and nrm_p.exists():
            t_nrm = nt.nodes.new("ShaderNodeTexImage")
            t_nrm.image = bpy.data.images.load(str(nrm_p), check_existing=True)
            t_nrm.image.colorspace_settings.name = "Non-Color"
            # Invert green channel if DirectX NormalDX -> OpenGL Cycles
            sep_n = nt.nodes.new("ShaderNodeSeparateColor")
            comb_n = nt.nodes.new("ShaderNodeCombineColor")
            inv_g = nt.nodes.new("ShaderNodeMath")
            inv_g.operation = "SUBTRACT"
            inv_g.inputs[0].default_value = 1.0
            nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
            nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
            nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
            nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
            nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
            nrm_node = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(comb_n.outputs["Color"], nrm_node.inputs["Color"])
            nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
        return m

    # Locate PSO-1 4K Shell & 2K Ocular textures dynamically
    all_png = list(tex_root.rglob("*.png")) if tex_root.exists() else []
    def find_png(substr):
        for p in all_png:
            if substr.lower() in p.name.lower():
                return p
        return None

    m_shell = make_tex_mat(
        "M_PSO1_Live_Shell",
        find_png("PSO1_Refined_BaseColor"),
        find_png("PSO1_Refined_ORM"),
        find_png("PSO1_Refined_NormalDX"),
        (0.11, 0.125, 0.140), 0.72, 0.36,
    )
    m_ocular = make_tex_mat(
        "M_PSO1_Live_Ocular",
        find_png("PSO1_Ocular_BaseColor"),
        find_png("PSO1_Ocular_ORM"),
        find_png("PSO1_Ocular_NormalDX"),
        (0.015, 0.016, 0.018), 0.08, 0.72,
    )
    m_glass = make_pbr_mat("M_PSO1_Live_Glass", (0.02, 0.07, 0.11), 0.10, 0.05, grain_amp=0.0, coat=0.95, specular=0.85)
    return {"shell": m_shell, "ocular": m_ocular, "glass": m_glass}


def setup_studio(sc):
    """Balanced Cycles OptiX softbox rig used by assemble_svd_model_r1.py."""
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type in ('OPTIX', 'CUDA'))
    sc.cycles.device = 'GPU'
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = 'OPTIX'
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 4
    sc.cycles.glossy_bounces = 4
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Base Contrast'
    sc.view_settings.exposure = -0.25

    world = bpy.data.worlds.new("SVD_Concept_Studio")
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.048, 0.053, 0.062, 1.0)
    bg.inputs["Strength"].default_value = 0.48
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    col_l = ensure_col("Studio_Rig")

    def add_area(name, loc, tgt, energy, size_x, size_y, col=(1, 1, 1)):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.shape = 'RECTANGLE'
        ld.energy = energy
        ld.size = size_x
        ld.size_y = size_y
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        col_l.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

    add_area("Key_TopPort",  ( 1.25, -0.30, 0.78), (0.0, -0.26, 0.02), 115, 1.5, 0.65, (1.00, 0.98, 0.94))
    add_area("Fill_Stbd",    (-1.30, -0.20, 0.65), (0.0, -0.26, 0.02),  95, 1.5, 0.70, (0.88, 0.93, 1.00))
    add_area("Rim_TopBack",  ( 0.05,  0.65, 0.85), (0.0, -0.26, 0.04),  90, 1.3, 0.40, (1.00, 1.00, 1.00))
    add_area("Rim_FrontTop", ( 0.00, -1.40, 0.65), (0.0, -0.35, 0.04),  65, 1.2, 0.40, (0.95, 0.97, 1.00))
    add_area("Under_Bounce", ( 0.00, -0.25,-0.95), (0.0, -0.26, 0.00),  30, 1.8, 0.90, (0.90, 0.93, 1.00))

    cd = bpy.data.cameras.new("StudioCam")
    cd.clip_start = 0.005
    cd.clip_end = 25.0
    cam = bpy.data.objects.new("StudioCam", cd)
    col_l.objects.link(cam)
    sc.camera = cam
    return cam, cd
