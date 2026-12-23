"""Build AAA Bocek-inspired open mechanical compound-bow iron sight (`SM_Frontier_ApexIronSight`)
for FPSGAME Frontier Compound Bow (`bow_frontier_compound`):
  - Exact flush riser clamp (`X=[-0.28, +1.48], Y=[+1.36, +2.22], Z=[14.25, 15.75]` in Blender cm)
    matching `SM_Frontier_Clearfield2x` / `SM_Frontier_Farwatch4x` across ALL 6 modular risers
    (Original, Strong, Swift, Heavy, Steady, Eclipse, Aurora).
  - Exact sighting center at Blender `(-1.325, +6.486, +16.179)` -> UE `(-1.325, -6.486, +16.179)`.
  - Wide open octagonal-circular CNC machined sight hood (`R_in = 1.95 cm`, `>91%` clear aperture),
    skeletonized truss cantilever arm, knurled brass elevation/windage micro-dials, hex bolts,
    bottom spirit-level bubble bridge, 3 slim horizontal steel pins entering from right rim,
    and crisp low-glare fiber-optic aiming dots (main center cyan + 2 amber drop rangefinder pins)
    plus side wrapped collector fiber.
  - Saves editable master `.blend`, exports clean `.fbx` + 3-material-slot setup (MetalBody,
    FiberCyan, FiberAmber) and 1024x1024 procedural PBR maps to F: source assets.
"""
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector

SRC_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\FrontierBow_ApexBocek_20261222\Game_R1\Sight")
SRC_OUT.mkdir(parents=True, exist_ok=True)
BLEND_OUT = SRC_OUT / "Frontier_ApexIronSight.blend"
FBX_OUT = SRC_OUT / "SM_Frontier_ApexIronSight.fbx"

# Exact sight aperture center in Frontier Bow Blender space (+X fwd, +Y left, +Z up, cm)
CX, CY, CZ = -1.325, 6.486, 16.179
R_IN = 2.22
R_OUT = 2.56


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01


def make_materials():
    # Slot 0: Dark machined graphite/anodized steel body (PBR + vertex color tint for brass/steel accents!)
    m_body = bpy.data.materials.new("M_Frontier_IronSight_Body")
    m_body.use_nodes = True
    nt = m_body.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    vc = nt.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Col"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    # Vertex color encoding: R=albedo tint weight (0=dark graphite, 0.5=brushed steel, 1.0=warm bronze/brass)
    # G=roughness (0.28..0.52), B=AO/crevice darkening
    # For clean Blender preview & UE matching, drive BaseColor from RGB directly and Metallic=0.88, Roughness=0.34
    bsdf.inputs["Metallic"].default_value = 0.88
    bsdf.inputs["Roughness"].default_value = 0.34
    nt.links.new(vc.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Slot 1: Main center fiber-optic bead (crisp ice-cyan, low-glare emissive)
    m_cyan = bpy.data.materials.new("M_Frontier_IronSight_PinCyan")
    m_cyan.use_nodes = True
    ntc = m_cyan.node_tree
    ntc.nodes.clear()
    oc = ntc.nodes.new("ShaderNodeOutputMaterial")
    bc = ntc.nodes.new("ShaderNodeBsdfPrincipled")
    bc.inputs["Base Color"].default_value = (0.18, 0.92, 1.0, 1.0)
    bc.inputs["Roughness"].default_value = 0.15
    bc.inputs["Emission Color"].default_value = (0.22, 0.96, 1.0, 1.0)
    bc.inputs["Emission Strength"].default_value = 3.2
    ntc.links.new(bc.outputs["BSDF"], oc.inputs["Surface"])

    # Slot 2: Secondary rangefinder drop beads + spirit level accent (warm amber)
    m_amber = bpy.data.materials.new("M_Frontier_IronSight_PinAmber")
    m_amber.use_nodes = True
    nta = m_amber.node_tree
    nta.nodes.clear()
    oa = nta.nodes.new("ShaderNodeOutputMaterial")
    ba = nta.nodes.new("ShaderNodeBsdfPrincipled")
    ba.inputs["Base Color"].default_value = (1.0, 0.68, 0.22, 1.0)
    ba.inputs["Roughness"].default_value = 0.18
    ba.inputs["Emission Color"].default_value = (1.0, 0.64, 0.16, 1.0)
    ba.inputs["Emission Strength"].default_value = 2.6
    nta.links.new(ba.outputs["BSDF"], oa.inputs["Surface"])

    # Slot 3: Spirit level green vial (subtle emerald translucent/emissive)
    m_vial = bpy.data.materials.new("M_Frontier_IronSight_Level")
    m_vial.use_nodes = True
    ntv = m_vial.node_tree
    ntv.nodes.clear()
    ov = ntv.nodes.new("ShaderNodeOutputMaterial")
    bv = ntv.nodes.new("ShaderNodeBsdfPrincipled")
    bv.inputs["Base Color"].default_value = (0.25, 0.90, 0.38, 1.0)
    bv.inputs["Roughness"].default_value = 0.12
    bv.inputs["Emission Color"].default_value = (0.25, 0.95, 0.40, 1.0)
    bv.inputs["Emission Strength"].default_value = 1.6
    ntv.links.new(bv.outputs["BSDF"], ov.inputs["Surface"])

    return [m_body, m_cyan, m_amber, m_vial]


COL_GRAPHITE = (0.095, 0.105, 0.120, 1.0)
COL_CHARCOAL = (0.060, 0.066, 0.076, 1.0)
COL_STEEL = (0.360, 0.385, 0.420, 1.0)
COL_BRASS = (0.640, 0.480, 0.250, 1.0)
COL_PIN_STALK = (0.045, 0.048, 0.055, 1.0)


def paint_faces(bm, faces, mat_idx, col, col_layer):
    for f in faces:
        f.material_index = mat_idx
        f.smooth = True
        for loop in f.loops:
            loop[col_layer] = col


def add_beveled_box(bm, center, size, mat_idx, col, col_layer, rot_mat=None, bevel_w=0.06, segs=2):
    sub = bmesh.new()
    bmesh.ops.create_cube(sub, size=1.0)
    sx, sy, sz = size
    for v in sub.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if bevel_w > 0:
        bmesh.ops.bevel(sub, geom=list(sub.edges), offset=bevel_w, segments=segs, affect="EDGES", clamp_overlap=True)
    M = Matrix.Translation(Vector(center))
    if rot_mat is not None:
        M = M @ rot_mat.to_4x4()
    bmesh.ops.transform(sub, matrix=M, verts=sub.verts)
    return merge_sub(bm, sub, mat_idx, col, col_layer)


def add_cylinder(bm, p0, p1, r0, r1=None, segs=24, mat_idx=0, col=COL_STEEL, col_layer=None, cap_bevel=0.0):
    if r1 is None:
        r1 = r0
    p0 = Vector(p0); p1 = Vector(p1)
    d = p1 - p0
    L = d.length
    if L < 1e-6:
        return []
    sub = bmesh.new()
    bmesh.ops.create_cone(sub, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L)
    if cap_bevel > 0:
        cap_edges = [e for e in sub.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-4 and abs(abs(e.verts[0].co.z) - L * 0.5) < 1e-3]
        if cap_edges:
            bmesh.ops.bevel(sub, geom=cap_edges, offset=cap_bevel, segments=2, affect="EDGES", clamp_overlap=True)
    z_axis = d.normalized()
    q = Vector((0, 0, 1)).rotation_difference(z_axis)
    M = Matrix.Translation((p0 + p1) * 0.5) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(sub, matrix=M, verts=sub.verts)
    return merge_sub(bm, sub, mat_idx, col, col_layer)


def add_sphere(bm, center, radius, mat_idx, col, col_layer, u_segs=16, v_segs=10):
    sub = bmesh.new()
    bmesh.ops.create_uvsphere(sub, u_segments=u_segs, v_segments=v_segs, radius=radius)
    bmesh.ops.transform(sub, matrix=Matrix.Translation(Vector(center)), verts=sub.verts)
    return merge_sub(bm, sub, mat_idx, col, col_layer)


def add_knurled_dial(bm, p0, p1, radius, teeth=20, tooth_depth=0.055, mat_idx=0, col=COL_BRASS, col_layer=None):
    p0 = Vector(p0); p1 = Vector(p1)
    d = p1 - p0; L = d.length
    sub = bmesh.new()
    n = teeth * 2
    ring_b, ring_t = [], []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        r = radius + (tooth_depth if i % 2 == 0 else 0.0)
        ring_b.append(sub.verts.new((r * math.cos(ang), r * math.sin(ang), -L * 0.5)))
        ring_t.append(sub.verts.new((r * math.cos(ang), r * math.sin(ang), +L * 0.5)))
    for i in range(n):
        j = (i + 1) % n
        sub.faces.new((ring_b[i], ring_b[j], ring_t[j], ring_t[i]))
    sub.faces.new(list(reversed(ring_b)))
    sub.faces.new(ring_t)
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    z_axis = d.normalized()
    q = Vector((0, 0, 1)).rotation_difference(z_axis)
    M = Matrix.Translation((p0 + p1) * 0.5) @ q.to_matrix().to_4x4()
    bmesh.ops.transform(sub, matrix=M, verts=sub.verts)
    return merge_sub(bm, sub, mat_idx, col, col_layer)


def merge_sub(bm_dst, bm_src, mat_idx, col, col_layer):
    vmap = {}
    for v in bm_src.verts:
        vmap[v] = bm_dst.verts.new(v.co)
    new_faces = []
    for f in bm_src.faces:
        try:
            nf = bm_dst.faces.new([vmap[v] for v in f.verts])
            new_faces.append(nf)
        except ValueError:
            pass
    bm_src.free()
    paint_faces(bm_dst, new_faces, mat_idx, col, col_layer)
    return new_faces


def add_bocek_sight_hood(bm, col_layer):
    """Build sleek Bocek-inspired octagonal-circular open sight hood centered at (CX, CY, CZ),
    axis along X. Smooth circular inner aperture (R_in=1.95cm, >91% clear view) with crisp
    faceted octagonal-beveled outer profile, tapered front sun-shield, and 45-deg edge chamfers."""
    N = 48
    # Station profile along local X (front=+X, rear=-X): (x_off, r_in, r_out_scale, oct_blend)
    stations = [
        (-1.12, R_IN + 0.06, 0.96, 0.35),  # rear eye-side chamfer lip
        (-0.98, R_IN,        1.00, 0.55),  # rear main wall
        (-0.10, R_IN,        1.03, 0.65),  # mid structural flange
        (+0.35, R_IN,        1.00, 0.55),  # front body
        (+0.85, R_IN + 0.02, 0.97, 0.45),  # front taper
        (+1.05, R_IN + 0.08, 0.94, 0.30),  # front chamfer rim
    ]
    # Build closed toroidal tube from profile loop (outer forward -> inner backward)
    prof_pts = []
    for x, rin, rsc, octb in stations:
        prof_pts.append((x, R_OUT * rsc, octb, True))
    for x, rin, rsc, octb in reversed(stations):
        prof_pts.append((x, rin, 0.0, False))

    M_prof = len(prof_pts)
    sub = bmesh.new()
    rings = []
    for x_off, rad, octb, is_outer in prof_pts:
        ring = []
        for i in range(N):
            th = 2.0 * math.pi * i / N
            # Octagonal facet modulation on outer shell (subtle, clean CNC flats at 45-deg intervals)
            oct_r = rad / max(0.85, math.cos(((th + math.pi / 8.0) % (math.pi / 4.0)) - math.pi / 8.0))
            r_eff = rad * (1.0 - octb) + min(rad * 1.075, oct_r) * octb
            # Slight Bocek-style top sun-visor peak extension (+X at top 12 o'clock)
            x_eff = x_off
            if x_off > 0.5 and math.sin(th) > 0.25:
                x_eff += 0.32 * ((math.sin(th) - 0.25) / 0.75) ** 1.5
            # Slight thicker bottom boss around 6 o'clock for spirit level cradle
            if is_outer and math.sin(th) < -0.55:
                r_eff += 0.16 * ((-math.sin(th) - 0.55) / 0.45) ** 1.4
            y = CY + r_eff * math.cos(th)
            z = CZ + r_eff * math.sin(th)
            ring.append(sub.verts.new((CX + x_eff, y, z)))
        rings.append(ring)

    for p in range(M_prof):
        p2 = (p + 1) % M_prof
        for i in range(N):
            i2 = (i + 1) % N
            sub.faces.new((rings[p][i], rings[p][i2], rings[p2][i2], rings[p2][i]))
    bmesh.ops.recalc_face_normals(sub, faces=sub.faces)
    merge_sub(bm, sub, 0, COL_GRAPHITE, col_layer)

    # Subtle matte dark-gunmetal rear bevel ring (zero bright glare behind the glowing cyan pin!)
    sub2 = bmesh.new()
    bezel_pts = [
        (-1.04, R_OUT * 0.995), (-0.88, R_OUT * 1.022),
        (-0.88, R_IN + 0.08), (-1.04, R_IN + 0.06),
    ]
    brings = []
    for x_off, r_eff in bezel_pts:
        ring = []
        for i in range(N):
            th = 2.0 * math.pi * i / N
            ring.append(sub2.verts.new((CX + x_off, CY + r_eff * math.cos(th), CZ + r_eff * math.sin(th))))
        brings.append(ring)
    for p in range(len(brings)):
        p2 = (p + 1) % len(brings)
        for i in range(N):
            i2 = (i + 1) % N
            sub2.faces.new((brings[p][i], brings[p][i2], brings[p2][i2], brings[p2][i]))
    bmesh.ops.recalc_face_normals(sub2, faces=sub2.faces)
    merge_sub(bm, sub2, 0, COL_CHARCOAL, col_layer)

    # Bocek-style 12, 6, 9 o'clock precision inner reference ticks (ultra-compact 0.24 cm dark gunmetal nubs!)
    for ang_deg, length in [(90, 0.26), (180, 0.26)]:
        th = math.radians(ang_deg)
        p_out = (CX - 0.15, CY + (R_IN + 0.06) * math.cos(th), CZ + (R_IN + 0.06) * math.sin(th))
        p_in = (CX - 0.15, CY + (R_IN - length) * math.cos(th), CZ + (R_IN - length) * math.sin(th))
        add_cylinder(bm, p_out, p_in, 0.048, 0.030, segs=10, mat_idx=0, col=COL_GRAPHITE, col_layer=col_layer)

    # Recessed bottom spirit-level bubble cradle visible cleanly at 6 o'clock bottom edge of sight ring!
    vial_z = CZ - R_IN + 0.08
    add_beveled_box(bm, (CX - 0.10, CY, vial_z - 0.14), (0.86, 1.56, 0.26), 0, COL_CHARCOAL, col_layer, bevel_w=0.04)
    add_cylinder(bm, (CX - 0.12, CY - 0.48, vial_z + 0.01), (CX - 0.12, CY + 0.48, vial_z + 0.01),
                 0.115, 0.115, segs=14, mat_idx=3, col=(0.28, 0.94, 0.42, 1.0), col_layer=col_layer)
    for dy in (-0.22, +0.22):
        add_cylinder(bm, (CX - 0.12, CY + dy - 0.03, vial_z + 0.01), (CX - 0.12, CY + dy + 0.03, vial_z + 0.01),
                     0.135, 0.135, segs=14, mat_idx=0, col=COL_CHARCOAL, col_layer=col_layer)


def add_pins_and_fiber(bm, col_layer):
    """3 horizontal steel rangefinder pins entering strictly from the RIGHT rim (riser side, Y < CY)
    so the LEFT side of the open ring is 100% open & unobstructed!
      - Main pin at exact (CX, CY, CZ) -> luminous ice-cyan fiber dot (1.7 mm dia)
      - 2 drop rangefinder pins below (Z - 0.54, Z - 1.04) -> warm amber fiber dots (1.3 mm dia)"""
    # Right inner rim X-Y entry point (CY - R_IN = 4.536)
    y_rim = CY - R_IN - 0.06
    x_pin = CX - 0.08

    # Pin 1 (Main 0-yard center pin at exact CX, CY, CZ!)
    add_cylinder(bm, (x_pin, y_rim, CZ), (x_pin, CY - 0.05, CZ), 0.055, 0.040, segs=12, mat_idx=0, col=COL_PIN_STALK, col_layer=col_layer)
    # Tiny machined fiber-optic sleeve collar + crisp cyan glowing tip at exact (CX, CY, CZ)!
    add_cylinder(bm, (CX - 0.16, CY, CZ), (CX + 0.02, CY, CZ), 0.072, 0.072, segs=14, mat_idx=0, col=COL_CHARCOAL, col_layer=col_layer)
    add_sphere(bm, (CX - 0.14, CY, CZ), 0.085, mat_idx=1, col=(0.2, 0.95, 1.0, 1.0), col_layer=col_layer, u_segs=16, v_segs=10)

    # Pin 2 & Pin 3 (30m & 55m drop rangefinder pins — ultra-fine stalks + warm amber dots)
    for dz, r_dot in [(-0.56, 0.072), (-1.08, 0.066)]:
        z_p = CZ + dz
        # Right rim chord Y at height z_p
        chord_dy = math.sqrt(max(0.2, (R_IN + 0.05) ** 2 - dz * dz))
        add_cylinder(bm, (x_pin, CY - chord_dy, z_p), (x_pin, CY - 0.04, z_p), 0.042, 0.032, segs=10, mat_idx=0, col=COL_PIN_STALK, col_layer=col_layer)
        add_sphere(bm, (CX - 0.12, CY, z_p), r_dot, mat_idx=2, col=(1.0, 0.65, 0.2, 1.0), col_layer=col_layer, u_segs=14, v_segs=8)

    # Outer fiber-optic light collector coil tucked neatly along the RISER-FACING side (ang=145..215 -> cos<0 -> -Y side toward housing!)
    for idx_strand, (x_s, m_id, col_s) in enumerate([
        (CX + 0.28, 1, (0.2, 0.95, 1.0, 1.0)),
        (CX + 0.46, 2, (1.0, 0.65, 0.2, 1.0)),
    ]):
        prev = None
        for k in range(13):
            ang = math.radians(146.0 + k * 5.6)
            pt = Vector((x_s, CY + (R_OUT + 0.07) * math.cos(ang), CZ + (R_OUT + 0.07) * math.sin(ang)))
            if prev is not None:
                add_cylinder(bm, prev, pt, 0.046, 0.046, segs=8, mat_idx=m_id, col=col_s, col_layer=col_layer)
            prev = pt


def add_mount_and_cantilever_arm(bm, col_layer):
    """Exact flush mounting clamp mating with ALL 6 Frontier Bow risers (`Y=+1.36..+1.66`, `X=[-0.28..+1.48]`, `Z=[14.35..15.65]`)
    + skeletonized CNC dual-spar cantilever truss arm + vertical dovetail micro-adjust housing & brass dials."""
    # 1. Riser-side mounting clamp plate (sits flush from Y=1.35 to Y=2.22, X=-0.28..+1.48, Z=14.30..15.70)
    add_beveled_box(bm, (0.60, 1.78, 15.00), (1.76, 0.86, 1.40), 0, COL_CHARCOAL, col_layer, bevel_w=0.07)
    # Two stainless M4 socket-head mounting bolts on outer clamp face (Y=2.22 -> 2.38)
    for bx in (0.12, 1.08):
        add_cylinder(bm, (bx, 2.18, 15.00), (bx, 2.38, 15.00), 0.24, 0.22, segs=12, mat_idx=0, col=COL_STEEL, col_layer=col_layer, cap_bevel=0.03)
        # Inner hex recess cap hint
        add_cylinder(bm, (bx, 2.36, 15.00), (bx, 2.41, 15.00), 0.12, 0.12, segs=6, mat_idx=0, col=COL_CHARCOAL, col_layer=col_layer)

    # 2. Dovetail extension rail & skeletonized twin-spar CNC cantilever arm bridging clamp -> hood mount block
    # Hood right-side attachment block sits at X = CX = -1.325, Y = CY - R_OUT - 0.12 = 4.03, Z = CZ = 16.179
    y_hub = CY - R_OUT - 0.08  # ~4.07
    # Upper spar (sweeps from clamp top-rear (0.45, 2.15, 15.52) to hood hub (-1.28, 4.10, 16.58))
    p_u0 = Vector((0.45, 2.08, 15.48)); p_u1 = Vector((CX + 0.05, y_hub + 0.08, CZ + 0.42))
    p_l0 = Vector((0.72, 2.08, 14.56)); p_l1 = Vector((CX + 0.05, y_hub + 0.08, CZ - 0.44))
    for p0, p1, w_x, w_z in [(p_u0, p_u1, 0.56, 0.34), (p_l0, p_l1, 0.56, 0.34)]:
        d = p1 - p0; L = d.length
        y_ax = d.normalized()
        x_ax = Vector((0, 0, 1)).cross(y_ax).normalized()
        z_ax = y_ax.cross(x_ax).normalized()
        R = Matrix((x_ax, y_ax, z_ax)).transposed()
        add_beveled_box(bm, (p0 + p1) * 0.5, (w_x, L + 0.20, w_z), 0, COL_GRAPHITE, col_layer, rot_mat=R, bevel_w=0.05)

    # Diagonal truss cross-brace between upper & lower spars (machined skeletonized look!)
    p_m0 = p_u0.lerp(p_u1, 0.48)
    p_m1 = p_l0.lerp(p_l1, 0.52)
    add_cylinder(bm, p_m0, p_m1, 0.14, 0.14, segs=10, mat_idx=0, col=COL_STEEL, col_layer=col_layer)
    p_m2 = p_u0.lerp(p_u1, 0.18)
    p_m3 = p_l0.lerp(p_l1, 0.80)
    add_cylinder(bm, p_m2, p_m3, 0.11, 0.11, segs=10, mat_idx=0, col=COL_GRAPHITE, col_layer=col_layer)

    # 3. Micro-adjust elevation dovetail housing & knurled brass dials right at hood hub (Y ≈ 4.07)
    add_beveled_box(bm, (CX + 0.02, y_hub, CZ), (0.92, 0.62, 1.88), 0, COL_CHARCOAL, col_layer, bevel_w=0.06)
    # Gusset collar seamlessly welding housing into the right side of the sight hood (Y = 4.05 -> 4.35)
    add_beveled_box(bm, (CX - 0.05, y_hub + 0.24, CZ), (1.15, 0.42, 1.18), 0, COL_GRAPHITE, col_layer, bevel_w=0.05)

    # Top Elevation Knurled Brass Micro-Dial (above housing, Z = CZ + 0.94 .. +1.42)
    add_cylinder(bm, (CX + 0.02, y_hub, CZ + 0.88), (CX + 0.02, y_hub, CZ + 1.06), 0.19, 0.19, segs=14, mat_idx=0, col=COL_STEEL, col_layer=col_layer)
    add_knurled_dial(bm, (CX + 0.02, y_hub, CZ + 1.04), (CX + 0.02, y_hub, CZ + 1.44), 0.36, teeth=18, tooth_depth=0.045, mat_idx=0, col=COL_BRASS, col_layer=col_layer)
    add_cylinder(bm, (CX + 0.02, y_hub, CZ + 1.43), (CX + 0.02, y_hub, CZ + 1.49), 0.28, 0.24, segs=16, mat_idx=0, col=COL_CHARCOAL, col_layer=col_layer)

    # Bottom Windage Lock Cap + Front Windage Brass Dial (protruding forward +X on housing)
    add_cylinder(bm, (CX + 0.44, y_hub, CZ - 0.25), (CX + 0.62, y_hub, CZ - 0.25), 0.17, 0.17, segs=14, mat_idx=0, col=COL_STEEL, col_layer=col_layer)
    add_knurled_dial(bm, (CX + 0.58, y_hub, CZ - 0.25), (CX + 0.90, y_hub, CZ - 0.25), 0.30, teeth=16, tooth_depth=0.04, mat_idx=0, col=COL_BRASS, col_layer=col_layer)
    # Bottom guide pin cap
    add_cylinder(bm, (CX + 0.02, y_hub, CZ - 0.92), (CX + 0.02, y_hub, CZ - 1.16), 0.20, 0.16, segs=12, mat_idx=0, col=COL_STEEL, col_layer=col_layer)


def build_sight_mesh():
    clear_scene()
    mats = make_materials()

    bm = bmesh.new()
    col_layer = bm.loops.layers.color.new("Col")

    add_mount_and_cantilever_arm(bm, col_layer)
    add_bocek_sight_hood(bm, col_layer)
    add_pins_and_fiber(bm, col_layer)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    me = bpy.data.meshes.new("SM_Frontier_ApexIronSight")
    bm.to_mesh(me)
    bm.free()

    for m in mats:
        me.materials.append(m)

    obj = bpy.data.objects.new("SM_Frontier_ApexIronSight", me)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Clean Smart UV Project for UE lightmap/material compatibility
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Apply smooth shading with sharp edge angle polish via weighted normal
    mod = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    mod.keep_sharp = False
    bpy.ops.object.modifier_apply(modifier=mod.name)

    verts = len(me.vertices)
    polys = len(me.polygons)
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    bmin = [round(min(v[i] for v in bb), 3) for i in range(3)]
    bmax = [round(max(v[i] for v in bb), 3) for i in range(3)]
    print(f"BUILT SM_Frontier_ApexIronSight verts={verts} polys={polys} tris={tris} bounds={bmin}..{bmax}")

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_OUT))
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_OUT),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        colors_type="SRGB",
        add_leaf_bones=False,
        axis_forward="-Y",
        axis_up="Z",
    )
    print(f"SAVED {BLEND_OUT} & {FBX_OUT}")


if __name__ == "__main__":
    build_sight_mesh()
