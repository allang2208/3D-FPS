"""
Step 1B (V4 Pass-5): Build HK416 Legendary Body System "液压重锤重工系统"
         (HK416HeavyHydraulic_20261214) in Blender 5.1 with 1:1 Concept F
         (ConceptF_ValkyrieHeavyIndustry.jpg) aerospace CNC CAD precision,
         longitudinal EdgeSplit hard edges, non-overlapping 4K UV packing,
         and Cycles OptiX 4K (pid / pos / nrm / ao) baking!

Modes:
  --phase=build   (default): Build V4 CAD, pack clean 4K UVs, bake 4K Cycles OptiX
                             maps into F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/Bake/,
                             save editable .blend, and export SK_HK416_HeavyHydraulic_Manny.fbx
                             + SM_HK416_HeavyHydraulic_Beam.fbx.
  --phase=render           : Reload editable .blend, bind newly synthesized 4K/2K baked PBR
                             textures, and render Cycles OptiX hero & 4x macro verification views.
"""

import json
import math
import sys
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

PHASE = "build"
for arg in sys.argv:
    if arg.startswith("--phase="):
        PHASE = arg.split("=", 1)[1].strip().lower()

ROOT = Path(r"D:\FPS3D\FPSGAME")
HK_REWORK = ROOT / r"SourceAssets\HK416Reworked20260930"
HK_SLAP = ROOT / r"SourceAssets\HK416SlapSights20261001"
PROD = Path(r"F:\FPSGAMEData\ArtProduction\HK416HeavyHydraulic_20261214")
TEX_DIR = PROD / "Textures"
BAKE_DIR = PROD / "Bake"
EXP_DIR = PROD / "Exports"
BLEND_DIR = PROD / "Blend"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HK416HeavyHydraulic_20261214")

for d in (TEX_DIR, BAKE_DIR, EXP_DIR, BLEND_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

AUTH = json.loads((HK_REWORK / "authoring.json").read_text(encoding="utf-8"))
R_MAT = Matrix(AUTH["root_matrix"])
A_MAT = Matrix(AUTH["source_to_weapon_root"])
T_ORTHO_M = R_MAT @ Matrix.Translation((A_MAT[0][3], A_MAT[1][3], A_MAT[2][3])) @ Matrix.Rotation(math.pi, 4, "Z")
T_MM_TO_WORLD = T_ORTHO_M @ Matrix.Scale(0.001, 4)
T_WORLD_TO_MM = T_MM_TO_WORLD.inverted()

BORE_Z = 79.55
EDITABLE_BLEND = BLEND_DIR / "HK416_HeavyHydraulic_V1_Editable.blend"

# Baked Part IDs (encoded linearly as pid/255.0 into corner FLOAT attribute "part_id")
PID_MAP = {
    "tungsten":    30,   # Warm CNC Billet Gunmetal-Titanium (#848179, satin metallic + bright chamfer edge wear)
    "ochre":       70,   # Anodized Industrial Ochre-Brass (#C69238, satin metallic + champagne-gold bevel wear)
    "titanium":    110,  # Bright Machined Aerospace Titanium (clevis yokes, gland collars, socket bolts)
    "chrome":      145,  # Honed Mirror-Chrome Hydraulic Piston Rods & Slam Collars
    "knurl":       175,  # Diamond-Knurled / Braided Steel Hydraulic Micro-Couplings
    "dark_steel":  210,  # Forged Dark Gunmetal Steel (muzzle brake, rails, recessed slide slots)
    "cavity":      242,  # Deep Matte Shadow Recess / Bore Interior
}

# Position normalization box in orthogonal rifle mm (for 16-bit Bake/HH_Armor_pos.png — V5 long barrel!)
POS_MIN_MM = (-60.0, -160.0, 20.0)
POS_RNG_MM = (120.0,  680.0, 140.0)


# ---------------------------------------------------------------------------
# Pure Analytic CAD BMesh Helpers (Orthogonal Rifle MM: +X=Right, +Y=Muzzle, +Z=Up)
# ---------------------------------------------------------------------------
def add_lofted_prism(bm, rings, cap_start=True, cap_end=True, mat_idx=0, region="tungsten"):
    """Watertight lofted polygonal solid from ordered closed 3D rings."""
    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    n_rings = len(v_rings)
    n_pts = len(v_rings[0])
    created = []
    for r in range(n_rings - 1):
        r0, r1 = v_rings[r], v_rings[r + 1]
        for i in range(n_pts):
            j = (i + 1) % n_pts
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx
            created.append((f, region))
    if cap_start:
        f = bm.faces.new(list(reversed(v_rings[0])))
        f.material_index = mat_idx
        created.append((f, region))
    if cap_end:
        f = bm.faces.new(list(v_rings[-1]))
        f.material_index = mat_idx
        created.append((f, region))
    return created


def add_chamfered_box(bm, x0, x1, y0, y1, z0, z1, ch_xz=1.0, ch_y=0.8, mat_idx=0, region="tungsten"):
    """Closed chamfered rectangular CNC billet block (zero booleans)."""
    if x1 <= x0 + 0.08 or y1 <= y0 + 0.08 or z1 <= z0 + 0.08:
        return []
    cx = min(ch_xz, (x1 - x0) * 0.36)
    cz = min(ch_xz, (z1 - z0) * 0.36)
    cy = min(ch_y, (y1 - y0) * 0.36)

    def oct_ring(y, inset=0.0):
        a0, a1 = x0 + inset, x1 - inset
        b0, b1 = z0 + inset, z1 - inset
        ix = max(0.12, cx - inset * 0.35)
        iz = max(0.12, cz - inset * 0.35)
        if a1 - a0 <= 2.0 * ix + 0.04:
            ix = (a1 - a0) * 0.25
        if b1 - b0 <= 2.0 * iz + 0.04:
            iz = (b1 - b0) * 0.25
        return [
            Vector((a0 + ix, y, b1)),
            Vector((a1 - ix, y, b1)),
            Vector((a1,      y, b1 - iz)),
            Vector((a1,      y, b0 + iz)),
            Vector((a1 - ix, y, b0)),
            Vector((a0 + ix, y, b0)),
            Vector((a0,      y, b0 + iz)),
            Vector((a0,      y, b1 - iz)),
        ]

    rings = [
        oct_ring(y0,      inset=cy * 0.80),
        oct_ring(y0 + cy, inset=0.0),
        oct_ring(y1 - cy, inset=0.0),
        oct_ring(y1,      inset=cy * 0.80),
    ]
    return add_lofted_prism(bm, rings, True, True, mat_idx, region)


def add_oct_profile_prism_x(bm, x_in, x_out, poly_yz, bevel_w=0.95, mat_idx=0, region="tungsten"):
    """Extrude an arbitrary 2D (Y, Z) closed polygon along X from x_in to x_out with CNC 45-deg front bevel!
    Creates crisp sculpted receiver panels, Gussets, S-stepped billet cheeks & flared truss bridges.
    """
    n = len(poly_yz)
    if n < 3:
        return []
    # Compute signed area in (Y, Z) so polygon is consistent CCW
    area = 0.0
    for i in range(n):
        y0, z0 = poly_yz[i]
        y1, z1 = poly_yz[(i + 1) % n]
        area += (y0 * z1 - y1 * z0)
    pts = list(poly_yz) if area > 0 else list(reversed(poly_yz))

    # Compute inward offset polygon for outer CNC chamfer lip
    inward_pts = []
    for i in range(n):
        pm = Vector(pts[(i - 1) % n])
        p0 = Vector(pts[i])
        pp = Vector(pts[(i + 1) % n])
        e1 = (p0 - pm)
        e2 = (pp - p0)
        if e1.length < 1e-5 or e2.length < 1e-5:
            inward_pts.append((p0.x, p0.y))
            continue
        e1.normalize(); e2.normalize()
        # Left normal of CCW edge points inward: (-ez, ey)
        n1 = Vector((-e1.y, e1.x))
        n2 = Vector((-e2.y, e2.x))
        bis = n1 + n2
        if bis.length < 1e-4:
            bis = n1
        else:
            bis.normalize()
        denom = max(0.35, bis.dot(n1))
        off = min(bevel_w / denom, bevel_w * 2.2)
        pi = p0 + bis * off
        inward_pts.append((pi.x, pi.y))

    sign = 1.0 if x_out > x_in else -1.0
    x_bev = x_out - sign * min(abs(x_out - x_in) * 0.42, bevel_w * 0.9)

    r_base = [bm.verts.new(Vector((x_in,  y, z))) for y, z in pts]
    r_shld = [bm.verts.new(Vector((x_bev, y, z))) for y, z in pts]
    r_top  = [bm.verts.new(Vector((x_out, y, z))) for y, z in inward_pts]

    created = []
    for r0, r1 in ((r_base, r_shld), (r_shld, r_top)):
        for i in range(n):
            j = (i + 1) % n
            if sign > 0:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            else:
                f = bm.faces.new((r0[j], r0[i], r1[i], r1[j]))
            f.material_index = mat_idx
            created.append((f, region))

    # Cap outer beveled face (concave-safe via bmesh ear-clip if needed, or clean quad strip)
    top_verts = list(r_top) if sign > 0 else list(reversed(r_top))
    bot_verts = list(reversed(r_base)) if sign > 0 else list(r_base)
    for cap_v in (top_verts, bot_verts):
        try:
            f = bm.faces.new(cap_v)
            f.material_index = mat_idx
            created.append((f, region))
        except ValueError:
            pass
    return created


def add_bevel_strip_yz(bm, x_in, x_out, centerline_yz, half_w=2.1, bev_x=0.85, bev_w=0.65,
                       closed=False, mat_idx=0, region="tungsten"):
    """Sweep a 6-point CNC chamfered ridge/frame rail along a 2D (Y, Z) polyline on either left (-X) or right (+X) flank!
    Guaranteed convex quad topology, ZERO self-intersection, crisp 45-deg CNC highlights on every corner!
    """
    pts = [Vector(p) for p in centerline_yz]
    m = len(pts)
    if m < 2:
        return []

    sign = 1.0 if x_out > x_in else -1.0
    x_mid = x_out - sign * min(abs(x_out - x_in) * 0.45, bev_x)
    hw_out = max(0.35, half_w - bev_w)

    # Compute miter normals at each vertex
    norms = []
    scales = []
    for i in range(m):
        if closed:
            pm = pts[(i - 1) % m]
            pp = pts[(i + 1) % m]
            t1 = (pts[i] - pm).normalized()
            t2 = (pp - pts[i]).normalized()
            n1 = Vector((-t1.y, t1.x))
            n2 = Vector((-t2.y, t2.x))
            nb = n1 + n2
            nb = nb.normalized() if nb.length > 1e-4 else n1
            sc = min(1.85, 1.0 / max(0.45, nb.dot(n1)))
        else:
            if i == 0:
                t = (pts[1] - pts[0]).normalized()
                nb = Vector((-t.y, t.x)); sc = 1.0
            elif i == m - 1:
                t = (pts[-1] - pts[-2]).normalized()
                nb = Vector((-t.y, t.x)); sc = 1.0
            else:
                t1 = (pts[i] - pts[i - 1]).normalized()
                t2 = (pts[i + 1] - pts[i]).normalized()
                n1 = Vector((-t1.y, t1.x))
                n2 = Vector((-t2.y, t2.x))
                nb = n1 + n2
                nb = nb.normalized() if nb.length > 1e-4 else n1
                sc = min(1.85, 1.0 / max(0.45, nb.dot(n1)))
        norms.append(nb)
        scales.append(sc)

    # 6-vertex cross-section ring at each path node:
    # 0: base(-w), 1: mid(-w), 2: top(-w_out), 3: top(+w_out), 4: mid(+w), 5: base(+w)
    rings = []
    for i in range(m):
        p = pts[i]; n = norms[i]; sc = scales[i]
        p_m_b = p - n * (half_w * sc)
        p_p_b = p + n * (half_w * sc)
        p_m_t = p - n * (hw_out * sc)
        p_p_t = p + n * (hw_out * sc)
        ring = [
            bm.verts.new(Vector((x_in,  p_m_b.x, p_m_b.y))),
            bm.verts.new(Vector((x_mid, p_m_b.x, p_m_b.y))),
            bm.verts.new(Vector((x_out, p_m_t.x, p_m_t.y))),
            bm.verts.new(Vector((x_out, p_p_t.x, p_p_t.y))),
            bm.verts.new(Vector((x_mid, p_p_b.x, p_p_b.y))),
            bm.verts.new(Vector((x_in,  p_p_b.x, p_p_b.y))),
        ]
        rings.append(ring)

    created = []
    seg_cnt = m if closed else (m - 1)
    for i in range(seg_cnt):
        r0 = rings[i]
        r1 = rings[(i + 1) % m]
        for k in range(6):
            kn = (k + 1) % 6
            f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
            f.material_index = mat_idx
            created.append((f, region))

    if not closed:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f0.material_index = mat_idx
        created.append((f0, region))
        f1 = bm.faces.new(list(rings[-1]))
        f1.material_index = mat_idx
        created.append((f1, region))
    return created


def add_angled_strut_xy(bm, p0_xy, p1_xy, z0, z1, half_w=1.5, bev_z=0.55, mat_idx=0, region="tungsten"):
    """Build a crisp chamfered diagonal truss strut bridging p0_xy -> p1_xy in the horizontal (X, Y) plane."""
    a = Vector((p0_xy[0], p0_xy[1]))
    b = Vector((p1_xy[0], p1_xy[1]))
    d = b - a
    if d.length < 0.2:
        return []
    t = d.normalized()
    n = Vector((-t.y, t.x)) * half_w
    nb = Vector((-t.y, t.x)) * max(0.3, half_w - bev_z * 0.7)
    bz = min(bev_z, (z1 - z0) * 0.3)

    # 4-level horizontal prism along Z (bottom chamfer -> body -> top chamfer)
    def quad_z(zv, nv):
        return [
            bm.verts.new(Vector((a.x - nv.x, a.y - nv.y, zv))),
            bm.verts.new(Vector((b.x - nv.x, b.y - nv.y, zv))),
            bm.verts.new(Vector((b.x + nv.x, b.y + nv.y, zv))),
            bm.verts.new(Vector((a.x + nv.x, a.y + nv.y, zv))),
        ]

    rings = [quad_z(z0, nb), quad_z(z0 + bz, n), quad_z(z1 - bz, n), quad_z(z1, nb)]
    created = []
    for r in range(len(rings) - 1):
        r0, r1 = rings[r], rings[r + 1]
        for i in range(4):
            j = (i + 1) % 4
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx
            created.append((f, region))
    for cap in (list(reversed(rings[0])), list(rings[-1])):
        f = bm.faces.new(cap)
        f.material_index = mat_idx
        created.append((f, region))
    return created


def add_cylinder_y(bm, cx, cz, y0, y1, r0, r1, segs=24, mat_idx=0, region="chrome",
                   cap_start=True, cap_end=True, bevel=0.45, phase=0.0):
    """Cylinder/cone/octagonal-sleeve along +Y with crisp CNC end chamfers."""
    if y1 <= y0 + 0.08:
        return []
    bev = min(bevel, (y1 - y0) * 0.28, min(r0, r1) * 0.25)

    def circle(y, rad):
        pts = []
        for k in range(segs):
            ang = -2.0 * math.pi * k / segs + phase
            pts.append(Vector((cx + rad * math.cos(ang), y, cz + rad * math.sin(ang))))
        return pts

    if bev > 0.06:
        rings = [
            circle(y0,       max(0.25, r0 - bev * 0.72)),
            circle(y0 + bev, r0),
            circle(y1 - bev, r1),
            circle(y1,       max(0.25, r1 - bev * 0.72)),
        ]
    else:
        rings = [circle(y0, r0), circle(y1, r1)]
    return add_lofted_prism(bm, rings, cap_start, cap_end, mat_idx, region)


def add_torx_bolt_x(bm, x_base, y, z, side_sign, rad=1.85, height=1.35, mat_idx=0, region="titanium"):
    """Precision cylindrical socket-cap bolt with recessed dark inner hex socket along ±X."""
    segs = 8
    x0 = x_base
    x_ch = x_base + side_sign * (height * 0.74)
    x1 = x_base + side_sign * height
    x_rec = x_base + side_sign * (height * 0.28)

    def ring_x(x_val, r_val):
        pts = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs + math.pi / segs
            pts.append(Vector((x_val, y + r_val * math.cos(ang), z + r_val * math.sin(ang))))
        if side_sign < 0:
            pts.reverse()
        return pts

    rings = [
        ring_x(x0,   rad),
        ring_x(x_ch, rad),
        ring_x(x1,   rad * 0.80),
        ring_x(x1,   rad * 0.46),
        ring_x(x_rec, rad * 0.42),
    ]
    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    created = []
    for r in range(len(v_rings) - 1):
        ra, rb = v_rings[r], v_rings[r + 1]
        reg = "cavity" if r >= 3 else region
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((ra[i], rb[i], rb[j], ra[j]))
            f.material_index = mat_idx
            created.append((f, reg))
    fe = bm.faces.new(list(v_rings[-1]))
    fe.material_index = mat_idx
    created.append((fe, "cavity"))
    return created


def add_torx_bolt_z(bm, x, y, z_base, z_sign=1.0, rad=1.75, height=1.25, mat_idx=0, region="titanium"):
    """Precision cylindrical socket-cap bolt with recessed dark inner hex socket along ±Z."""
    segs = 8
    z0 = z_base
    z_ch = z_base + z_sign * (height * 0.74)
    z1 = z_base + z_sign * height
    z_rec = z_base + z_sign * (height * 0.28)

    def ring_z(z_val, r_val):
        pts = []
        for k in range(segs):
            ang = 2.0 * math.pi * k / segs + math.pi / segs
            pts.append(Vector((x + r_val * math.cos(ang), y + r_val * math.sin(ang), z_val)))
        if z_sign < 0:
            pts.reverse()
        return pts

    rings = [
        ring_z(z0,   rad),
        ring_z(z_ch, rad),
        ring_z(z1,   rad * 0.80),
        ring_z(z1,   rad * 0.46),
        ring_z(z_rec, rad * 0.42),
    ]
    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    created = []
    for r in range(len(v_rings) - 1):
        ra, rb = v_rings[r], v_rings[r + 1]
        reg = "cavity" if r >= 3 else region
        for i in range(segs):
            j = (i + 1) % segs
            f = bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
            f.material_index = mat_idx
            created.append((f, reg))
    fe = bm.faces.new(list(v_rings[-1]))
    fe.material_index = mat_idx
    created.append((fe, "cavity"))
    return created


def add_picatinny_rail(bm, y_start, y_end, z_base, z_dir=1.0, mat_idx=0, region="dark_steel",
                       include_dovetail=True):
    """Precision MIL-STD-1913 Picatinny rail teeth matching HK416 width (21.2mm)."""
    created = []
    pitch = 10.0
    slot_w = 5.15
    y = y_start
    # Base dovetail rail spine
    if include_dovetail:
        z_a = z_base
        z_b = z_base + z_dir * 3.0
        created += add_chamfered_box(bm, -8.8, +8.8, y_start, y_end, min(z_a, z_b), max(z_a, z_b),
                                     ch_xz=0.7, ch_y=0.5, mat_idx=mat_idx, region=region)
    while y + (pitch - slot_w) <= y_end + 0.2:
        ya = y
        yb = min(y_end, y + (pitch - slot_w))
        if yb - ya > 1.8:
            z_a = z_base + z_dir * 2.2
            z_b = z_base + z_dir * 6.8
            created += add_chamfered_box(bm, -10.5, +10.5, ya, yb, min(z_a, z_b), max(z_a, z_b),
                                         ch_xz=1.05, ch_y=0.42, mat_idx=mat_idx, region=region)
        y += pitch
    return created


def finalize_mesh_obj(name: str, bm, mats: list, face_regions=None, custom_uv=False, sharp_deg=31.0):
    """Recalculate normals, stamp corner FLOAT 'part_id' for 4K Cycles OptiX baking,
    apply crisp CNC EdgeSplit along sharp feature creases, and create Blender mesh object!
    """
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.015)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    pid_layer = bm.loops.layers.float.verify()
    # Rename default float layer to "part_id" after to_mesh if needed, or store explicitly
    if face_regions is not None:
        for f, reg in face_regions:
            if f.is_valid:
                pval = float(PID_MAP.get(reg, 30)) / 255.0
                for l in f.loops:
                    l[pid_layer] = pval
    else:
        for f in bm.faces:
            for l in f.loops:
                l[pid_layer] = float(PID_MAP["tungsten"]) / 255.0

    # Mark crisp CNC creases & split sharp edges (V5 CAD Relief skill rule!)
    cos_thr = math.cos(math.radians(sharp_deg))
    bm.normal_update()
    sharp_edges = []
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2:
            n0 = e.link_faces[0].normal
            n1 = e.link_faces[1].normal
            if n0.length > 1e-6 and n1.length > 1e-6 and n0.dot(n1) < cos_thr:
                e.smooth = False
                sharp_edges.append(e)
            else:
                e.smooth = True
        else:
            e.smooth = False
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()

    # Ensure corner FLOAT attribute is named "part_id"
    if len(me.attributes) > 0:
        for a in me.attributes:
            if a.data_type == "FLOAT" and a.domain == "CORNER":
                a.name = "part_id"
                break

    for m in mats:
        me.materials.append(m)
    me.update()

    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


# ---------------------------------------------------------------------------
# MODULE 1: HH_UpperReceiverBillet — Concept F 5-Axis Sculpted S-Stepped CNC Billet Upper
# ---------------------------------------------------------------------------
def build_upper_receiver_billet(mats_dict):
    bm = bmesh.new()
    fr = []

    # 1) LEFT SIDE (-X): Signature Concept F S-Stepped Sculpted CNC Billet Upper Frame!
    #    Full lower-apron coverage down to Z=62.6mm (Y=-132..+58.5mm) eliminates any black void gap
    #    beneath the front S-step while preserving the crisp stepped CNC outer relief frame!
    left_floor_poly = [
        (-132.0,  64.5), (-126.0,  62.8), ( +58.5,  62.8), ( +58.5, 110.6), (-132.0, 110.6),
    ]
    fr += add_oct_profile_prism_x(bm, -15.8, -17.85, left_floor_poly, bevel_w=0.75, region="tungsten")

    #    Recessed lower front billet apron framing the HK416 front pivot pin cleanly (Y=+14..+58.5, Z=63..76)
    fr += add_chamfered_box(bm, -18.55, -17.2, +14.0, +58.2, 63.0, 76.2, ch_xz=0.7, ch_y=0.7, region="tungsten")
    #    Machined front pivot-pin boss lug blending smoothly into HK416 receiver pin
    fr += add_torx_bolt_x(bm, -18.4, +48.5, 67.2, -1.0, rad=2.1, height=1.1, region="titanium")

    #    Signature continuous proud CNC Perimeter Frame Rim with 45-deg front S-jog!
    left_rim_loop = [
        (-131.5,  66.8), (-125.0,  64.8), ( +11.5,  64.8), ( +21.5,  76.8),
        ( +57.2,  76.8), ( +57.2, 108.5), (-131.5, 108.5),
    ]
    fr += add_bevel_strip_yz(bm, -17.6, -19.65, left_rim_loop, half_w=2.25, bev_x=0.80, bev_w=0.62,
                             closed=True, region="tungsten")

    #    Signature S-stepped Central Horizontal Stiffening Rib dividing Upper & Lower CNC Pockets!
    left_mid_rib = [
        (-130.5,  86.2), (  +8.0,  86.2), ( +18.0,  93.2), ( +56.5,  93.2),
    ]
    fr += add_bevel_strip_yz(bm, -17.6, -19.55, left_mid_rib, half_w=2.05, bev_x=0.78, bev_w=0.58,
                             closed=False, region="tungsten")

    #    Vertical CNC truss dividers splitting rear buffer pocket, bolt-catch notch, mid pocket & front bay
    for y_div, z_a, z_b in (
        (-102.0, 66.0, 107.5),
        ( -38.5, 66.0, 107.5),
        ( -19.5, 66.0, 107.5),
        ( +34.0, 77.5, 107.5),
    ):
        fr += add_bevel_strip_yz(bm, -17.6, -19.45, [(y_div, z_a), (y_div, z_b)],
                                 half_w=1.80, bev_x=0.72, bev_w=0.52, closed=False, region="tungsten")

    #    Bolt-catch relief collar framing HK416 paddle cleanly (Y=-36..-21, Z=64..77)
    fr += add_chamfered_box(bm, -19.1, -17.5, -37.0, -20.5, 76.5, 83.2, ch_xz=0.65, ch_y=0.65, region="tungsten")

    #    Left-side rear takedown collar boss & micro Torx bolts along upper billet rail flange
    fr += add_chamfered_box(bm, -19.8, -16.8, -135.0, -124.0, 74.0, 98.0, ch_xz=1.4, ch_y=1.2, region="titanium")
    for yb in (-129.5, -102.0, -24.0, +34.0):
        fr += add_torx_bolt_x(bm, -19.5, yb, 107.6, -1.0, rad=1.40, height=0.95, region="titanium")

    # 2) RIGHT SIDE (+X): Sculpted CNC Billet Framing clearing Ejection Port, Brass Deflector & Forward Assist
    fr += add_chamfered_box(bm, +16.4, +19.2, -130.0, +58.2, 95.5, 110.2, ch_xz=1.3, ch_y=1.1, region="tungsten")
    for y0, y1 in ((-124.0, -78.0), (-34.0, +30.0), (+38.0, +54.0)):
        fr += add_chamfered_box(bm, +18.3, +19.4, y0, y1, 99.0, 105.5, ch_xz=0.45, ch_y=0.5, region="tungsten")
    fr += add_chamfered_box(bm, +16.2, +19.5, +42.5, +58.2, 63.0, 96.5, ch_xz=1.2, ch_y=1.0, region="tungsten")
    for yb in (-126.0, -76.0, +48.0):
        fr += add_torx_bolt_x(bm, +19.2, yb, 107.6, +1.0, rad=1.40, height=0.95, region="titanium")

    # 3) SEAMLESS FLUSH HANDGUARD-TO-RECEIVER INTERLOCKING CLAMP COLLAR (Y=+59.2..+80.5mm)
    #    Sits FLUSH with upper receiver outer plane (X=±19.65mm) with a razor-clean 0.8mm CNC V-seam at Y=59mm!
    #    ZERO clumsy thick protruding pillar, ZERO fuzzy black Velcro squares!
    for sx in (-1.0, +1.0):
        # Monolithic recessed billet collar core (X=±15.8..±18.6mm)
        ca = 15.8 if sx > 0 else -18.65
        cb = 18.65 if sx > 0 else -15.8
        fr += add_chamfered_box(bm, ca, cb, +59.2, +80.5, 55.5, 110.6, ch_xz=1.1, ch_y=0.95, region="tungsten")
        # Raised flush CNC perimeter bridge ribs matching upper receiver thickness (X=±18.2..±19.65mm)
        ra = 18.0 if sx > 0 else -19.65
        rb = 19.65 if sx > 0 else -18.0
        # Top rail-lock collar flange (Z=100.5..110.2)
        fr += add_chamfered_box(bm, ra, rb, +59.4, +80.2, 100.2, 110.2, ch_xz=0.95, ch_y=0.85, region="tungsten")
        # Upper & lower stepped titanium hydraulic trunnion clamping bosses feeding into rear yoke!
        fr += add_chamfered_box(bm, ra, rb, +60.5, +79.5, 88.2, 99.6, ch_xz=0.85, ch_y=0.80, region="titanium")
        fr += add_chamfered_box(bm, ra, rb, +60.5, +79.5, 59.4, 70.8, ch_xz=0.85, ch_y=0.80, region="titanium")
        # Vertical front & rear interlocking frame ribs enclosing the milled center recess pocket
        fr += add_chamfered_box(bm, ra, rb, +59.4, +63.6, 56.5, 109.8, ch_xz=0.75, ch_y=0.70, region="tungsten")
        fr += add_chamfered_box(bm, ra, rb, +76.2, +80.2, 56.5, 109.8, ch_xz=0.75, ch_y=0.70, region="tungsten")
        # Center crisp milled horizontal stiffening rib across pocket (Z=77.5..81.5)
        fr += add_chamfered_box(bm, ra, rb, +62.5, +77.0, 77.4, 81.6, ch_xz=0.65, ch_y=0.60, region="tungsten")
        # 3 Counterbored aerospace titanium Torx locking bolts (upper, center-mid, lower)
        for zb in (65.0, 79.5, 94.0):
            fr += add_torx_bolt_x(bm, sx * 19.55, +69.8, zb, sx, rad=1.60, height=1.05, region="titanium")

    # Flush bottom chin bridge sealing trunnion cleanly onto lower receiver magwell front
    fr += add_chamfered_box(bm, -18.2, +18.2, +57.5, +80.5, 52.0, 58.2, ch_xz=1.2, ch_y=0.9, region="tungsten")

    return finalize_mesh_obj("HH_UpperReceiverBillet", bm, [mats_dict["armor"]], fr, sharp_deg=31.0)


# ---------------------------------------------------------------------------
# MODULE 2: HH_SkeletalHandguard — V5 LONG-BARREL (+85mm) Concept F Arched Truss
#           Handguard with SLOPED 3D Tapered Aerospace Front Muzzle Shroud!
# ---------------------------------------------------------------------------
def build_skeletal_handguard(mats_dict):
    bm = bmesh.new()
    fr = []

    # V5 Long-Barrel Concept F Envelope: Y=+78..+391.5mm (+87mm longer than V4!)
    # Open central barrel window spans Z=62.2..96.8mm, Y=+176..+368mm!

    # 1) Upper & Lower Slim Longitudinal Chassis Beams flanking the long barrel window (Y=+78..+369mm)
    for sx in (-1.0, +1.0):
        xa = 15.2 if sx > 0 else -20.6
        xb = 20.6 if sx > 0 else -15.2
        fr += add_chamfered_box(bm, xa, xb, +78.0, +369.5, 96.5, 102.2, ch_xz=1.1, ch_y=1.0, region="tungsten")
        ra = 12.8 if sx > 0 else -19.8
        rb = 19.8 if sx > 0 else -12.8
        fr += add_chamfered_box(bm, ra, rb, +78.0, +374.0, 108.5, 112.5, ch_xz=1.0, ch_y=0.9, region="tungsten")

        fr += add_chamfered_box(bm, xa, xb, +78.0, +369.5, 56.8, 62.5, ch_xz=1.1, ch_y=1.0, region="tungsten")
        fr += add_chamfered_box(bm, ra, rb, +78.0, +369.5, 51.8, 55.4, ch_xz=0.9, ch_y=0.8, region="tungsten")

        # 2) SIGNATURE CONCEPT F ARCHED SKELETAL TRUSS PILLARS ALONG FULL LONG BARREL!
        #    12 upper flared pillars (11 arched stadium windows) + 11 lower flared pillars (10 windows)!
        top_posts_y = [148.0, 168.0, 188.0, 208.0, 228.0, 248.0, 268.0, 288.0, 308.0, 328.0, 348.0, 367.0]
        for yp in top_posts_y:
            pa = 15.6 if sx > 0 else -20.2
            pb = 20.2 if sx > 0 else -15.6
            fr += add_chamfered_box(bm, pa, pb, yp - 2.3, yp + 2.3, 101.2, 109.6, ch_xz=0.75, ch_y=0.6, region="tungsten")
            fr += add_chamfered_box(bm, pa, pb, yp - 4.4, yp + 4.4, 107.2, 109.8, ch_xz=0.7, ch_y=0.9, region="tungsten")
            fr += add_chamfered_box(bm, pa, pb, yp - 4.4, yp + 4.4, 101.0, 103.6, ch_xz=0.7, ch_y=0.9, region="tungsten")

        bot_posts_y = [148.0, 170.0, 192.0, 214.0, 236.0, 258.0, 280.0, 302.0, 324.0, 346.0, 367.0]
        for yp in bot_posts_y:
            pa = 15.6 if sx > 0 else -20.2
            pb = 20.2 if sx > 0 else -15.6
            fr += add_chamfered_box(bm, pa, pb, yp - 2.5, yp + 2.5, 54.4, 58.2, ch_xz=0.65, ch_y=0.55, region="tungsten")
            fr += add_chamfered_box(bm, pa, pb, yp - 4.5, yp + 4.5, 56.2, 58.2, ch_xz=0.55, ch_y=0.8, region="tungsten")

        # Rear closed structural truss backing behind hydraulic housing (Y=+78..+149mm)
        ba = 15.0 if sx > 0 else -19.8
        bb = 19.8 if sx > 0 else -15.0
        fr += add_chamfered_box(bm, ba, bb, +78.0, +149.0, 61.5, 97.5, ch_xz=1.2, ch_y=1.0, region="dark_steel")

    # 3) TOP VIEW SIGNATURE LONG-BARREL ARCHITECTURE (EXACT 1:1 CONCEPT F TOP VIEW!)
    #    A) Rear-mid Top Picatinny Rail (Y=+112..+174mm) + Front Sight Top Rail Pad (Y=+348..+378mm)
    #       Leaves Y=+194..+350mm (156mm!) COMPLETELY OPEN above the full rainbow titanium barrel!
    fr += add_picatinny_rail(bm, +112.0, +174.0, 112.0, +1.0, region="tungsten", include_dovetail=True)
    #    Front sight bridge & Picatinny pad positioned AHEAD of the rainbow barrel window (Y=+348..+378mm)!
    fr += add_chamfered_box(bm, -17.6, +17.6, +348.0, +376.5, 106.5, 112.6, ch_xz=1.2, ch_y=1.0, region="tungsten")
    fr += add_picatinny_rail(bm, +349.0, +376.0, 112.0, +1.0, region="dark_steel", include_dovetail=True)
    #    Beveled inner lip framing the long open top barrel stadium window (Y=+192..+352mm)
    for sx in (-1.0, +1.0):
        wa = 13.8 if sx > 0 else -19.6
        wb = 19.6 if sx > 0 else -13.8
        fr += add_chamfered_box(bm, wa, wb, +192.0, +352.0, 108.8, 112.6, ch_xz=0.95, ch_y=0.9, region="tungsten")

    #    B) Concept F Top-View Machined Titanium Barrel-Collar Block with Dark Recessed Pocket (Y=+174..+194mm)
    fr += add_chamfered_box(bm, -14.8, +14.8, +174.0, +194.0, 105.8, 114.6, ch_xz=1.35, ch_y=1.2, region="titanium")
    fr += add_chamfered_box(bm,  -8.2,  +8.2, +178.0, +190.0, 112.8, 115.0, ch_xz=0.55, ch_y=0.55, region="cavity")
    #    45-deg beveled window-end corner gussets framing the front & rear of the stadium barrel window!
    for sx in (-1.0, +1.0):
        fr += add_angled_strut_xy(bm, (sx * 11.2, 192.0), (sx * 16.2, 201.0), 108.8, 112.4, half_w=1.8, region="tungsten")
        fr += add_angled_strut_xy(bm, (sx * 11.2, 350.0), (sx * 16.2, 341.0), 108.8, 112.4, half_w=1.8, region="tungsten")

    #    C) 6 ELONGATED TRUE-THROUGH ANGLED CNC SKELETONIZED TRAPEZOID TOP-FLANK SLOTS (Y=+112..+174mm!)
    for sx in (-1.0, +1.0):
        for y_in, y_out in ((114.0, 121.0), (133.0, 140.0), (152.0, 159.0), (168.5, 175.5)):
            fr += add_angled_strut_xy(bm, (sx * 10.2, y_in), (sx * 19.2, y_out),
                                      108.6, 112.6, half_w=1.85, bev_z=0.5, region="tungsten")

    # 4) Flush Bottom 1913 Picatinny Rail (Y=+78..+368mm) + Underside Cross-Bridges
    fr += add_picatinny_rail(bm, +80.0, +366.0, 53.6, -1.0, region="tungsten", include_dovetail=True)
    for yb in (104.0, 156.0, 210.0, 264.0, 318.0, 362.0):
        fr += add_chamfered_box(bm, -17.5, +17.5, yb - 5.5, yb + 5.5, 51.6, 56.2, ch_xz=0.9, ch_y=0.9, region="tungsten")

    # 5) SLOPED / TAPERED 3D AEROSPACE FRONT MUZZLE SHROUD (Y=+366..+391.5mm — ZERO SQUARE BLOCK!)
    #    - Side View: Crisp 36-deg downward-forward top nose slope (Y=375..391, Z=112.5->95.5) AND
    #                 36-deg upward-forward chin bevel (Y=368..391, Z=52.0->64.5) hugging the barrel!
    #    - Top View:  Crisp inward chamfer taper (X=±20.6 -> ±16.2mm) forming a sleek faceted nose!
    def make_sloped_nose_ring(y_pos, half_x, z_lo, z_hi, ch_c):
        cx = min(ch_c, half_x * 0.35)
        cz = min(ch_c, (z_hi - z_lo) * 0.28)
        return [
            Vector((-half_x + cx, y_pos, z_hi)),
            Vector((+half_x - cx, y_pos, z_hi)),
            Vector((+half_x,      y_pos, z_hi - cz)),
            Vector((+half_x,      y_pos, z_lo + cz)),
            Vector((+half_x - cx, y_pos, z_lo)),
            Vector((-half_x + cx, y_pos, z_lo)),
            Vector((-half_x,      y_pos, z_lo + cz)),
            Vector((-half_x,      y_pos, z_hi - cz)),
        ]

    # Build Left & Right Sloped Aerospace Shroud Cheeks + Top/Bottom Sloped Caps (keeping central barrel open!)
    # Top sloped nose visor (Y=368..391.5, tapering Z=112.6->96.0 AND width X=±20.2->±15.8!)
    top_visor_rings = [
        make_sloped_nose_ring(368.0, 20.4, 102.5, 112.5, 1.8),
        make_sloped_nose_ring(376.5, 19.8, 101.0, 112.2, 2.0),
        make_sloped_nose_ring(385.5, 17.6,  96.5, 103.8, 2.2),
        make_sloped_nose_ring(391.5, 15.8,  93.2,  97.2, 1.6),
    ]
    fr += add_lofted_prism(bm, top_visor_rings, True, True, region="tungsten")

    # Bottom sloped chin fairing (Y=366..391.5, tapering upward Z=52.0->64.5 AND width X=±20.2->±15.8!)
    bot_chin_rings = [
        make_sloped_nose_ring(366.0, 20.4, 52.0, 61.5, 1.8),
        make_sloped_nose_ring(373.5, 19.8, 52.6, 62.0, 2.0),
        make_sloped_nose_ring(384.5, 17.6, 58.2, 64.8, 2.2),
        make_sloped_nose_ring(391.5, 15.8, 62.4, 66.4, 1.6),
    ]
    fr += add_lofted_prism(bm, bot_chin_rings, True, True, region="tungsten")

    # Left & Right sloped angled side ribs bridging upper & lower sloped fairings around the barrel exit!
    for sx in (-1.0, +1.0):
        def side_rib_ring(y_p, x_in_a, x_out_a, z_lo_a, z_hi_a):
            xa = x_in_a if sx > 0 else -x_out_a
            xb = x_out_a if sx > 0 else -x_in_a
            return [
                Vector((xa, y_p, z_hi_a)),
                Vector((xb, y_p, z_hi_a - 0.8)),
                Vector((xb, y_p, z_lo_a + 0.8)),
                Vector((xa, y_p, z_lo_a)),
            ]
        cheek_rings = [
            side_rib_ring(366.5, 14.8, 20.6, 56.5, 103.5),
            side_rib_ring(376.0, 14.6, 20.0, 58.0, 102.0),
            side_rib_ring(385.5, 14.2, 17.8, 61.8,  97.8),
            side_rib_ring(391.5, 13.6, 15.9, 64.5,  94.8),
        ]
        fr += add_lofted_prism(bm, cheek_rings, True, True, region="tungsten")
        # Precision sloped-cheek titanium retention bolts
        fr += add_torx_bolt_x(bm, sx * 19.6, +374.5, 97.5, sx, rad=1.35, height=0.95, region="titanium")
        fr += add_torx_bolt_x(bm, sx * 19.6, +374.5, 61.5, sx, rad=1.35, height=0.95, region="titanium")

    # Conical tapered aerospace barrel-exit collar ring nested seamlessly inside the sloped nose!
    fr += add_cylinder_y(bm, 0.0, BORE_Z, +376.0, +392.8, 15.2, 13.0, segs=30, region="dark_steel", bevel=0.55)

    return finalize_mesh_obj("HH_SkeletalHandguard", bm, [mats_dict["armor"]], fr, sharp_deg=31.0)


# ---------------------------------------------------------------------------
# MODULE 3: HH_ThermalBarrelSleeve (V5 LONG 160-Hole 16-Segment Beveled Rainbow
#           Titanium Shroud, Y=+178..+374mm!) + HH_ThermalBarrelCore (12-Flute Core)
# ---------------------------------------------------------------------------
def build_thermal_barrel(mats_dict):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()

    # Exact Concept F LONG exposed perforated barrel: Y=+178..+374mm (196mm long perforated span!)
    # 10 circumferential x 16 axial = 160 smooth 16-segment 1:1 circular holes (Ø7.0mm, 2.4mm beveled wall!)
    y_start, y_end = 178.0, 374.0
    r_out = 14.65
    r_bev = 14.05
    r_in  = 12.25
    n_u = 10
    n_v = 16
    du = 1.0 / n_u
    dv = 1.0 / n_v

    def cyl_pt(u, v, rad):
        ang = u * 2.0 * math.pi
        y = y_start + v * (y_end - y_start)
        return Vector((rad * math.cos(ang), y, BORE_Z + rad * math.sin(ang)))

    # 16-vertex butter-smooth laser-drilled circular ports!
    sq_offsets = [
        (+0.5,  0.0), (+0.5, +0.28), (+0.5, +0.5),
        (+0.28, +0.5), (0.0, +0.5), (-0.28, +0.5),
        (-0.5, +0.5), (-0.5, +0.28), (-0.5,  0.0),
        (-0.5, -0.28), (-0.5, -0.5), (-0.28, -0.5),
        ( 0.0, -0.5), (+0.28, -0.5), (+0.5, -0.5), (+0.5, -0.28),
    ]
    n_seg_h = len(sq_offsets)
    # Physical 1:1 circle (r=3.35mm -> cell_u=9.2mm, cell_v=12.25mm -> ru=0.355, rv=0.275)
    hole_ru = 0.355
    hole_rv = 0.275
    bev_scale = 1.15

    def add_quad_uv(verts, uvs):
        f = bm.faces.new(verts)
        f.material_index = 0
        f.smooth = True
        for l, uv in zip(f.loops, uvs):
            l[uv_layer].uv = uv
        return f

    for iv in range(n_v):
        vc = (iv + 0.5) * dv
        u_shift = 0.5 * du if (iv % 2 == 1) else 0.0
        for iu in range(n_u):
            uc = (iu + 0.5) * du + u_shift
            p_outer_sq, p_outer_rim, p_inner_rim, p_inner_wall, p_inner_sq = [], [], [], [], []
            for k in range(n_seg_h):
                ang = k * (2.0 * math.pi / n_seg_h)
                su = uc + sq_offsets[k][0] * du
                sv = vc + sq_offsets[k][1] * dv
                ru_b = uc + math.cos(ang) * hole_ru * bev_scale * du
                rv_b = vc + math.sin(ang) * hole_rv * bev_scale * dv
                ru_h = uc + math.cos(ang) * hole_ru * du
                rv_h = vc + math.sin(ang) * hole_rv * dv
                p_outer_sq.append(bm.verts.new(cyl_pt(su, sv, r_out)))
                p_outer_rim.append(bm.verts.new(cyl_pt(ru_b, rv_b, r_out)))
                p_inner_rim.append(bm.verts.new(cyl_pt(ru_h, rv_h, r_bev)))
                p_inner_wall.append(bm.verts.new(cyl_pt(ru_h, rv_h, r_in)))
                p_inner_sq.append(bm.verts.new(cyl_pt(su, sv, r_in)))

            uv_sq_cont = [(uc + sq_offsets[k][0] * du, max(0.01, min(0.99, vc + sq_offsets[k][1] * dv))) for k in range(n_seg_h)]
            uv_rim_cont = [(uc + math.cos(k * 2.0 * math.pi / n_seg_h) * hole_ru * bev_scale * du,
                            max(0.01, min(0.99, vc + math.sin(k * 2.0 * math.pi / n_seg_h) * hole_rv * bev_scale * dv))) for k in range(n_seg_h)]
            uv_hole_cont = [(uc + math.cos(k * 2.0 * math.pi / n_seg_h) * hole_ru * du,
                             max(0.01, min(0.99, vc + math.sin(k * 2.0 * math.pi / n_seg_h) * hole_rv * dv))) for k in range(n_seg_h)]

            for k in range(n_seg_h):
                kn = (k + 1) % n_seg_h
                add_quad_uv((p_outer_sq[k], p_outer_sq[kn], p_outer_rim[kn], p_outer_rim[k]),
                            (uv_sq_cont[k], uv_sq_cont[kn], uv_rim_cont[kn], uv_rim_cont[k]))
                add_quad_uv((p_outer_rim[k], p_outer_rim[kn], p_inner_rim[kn], p_inner_rim[k]),
                            (uv_rim_cont[k], uv_rim_cont[kn], uv_hole_cont[kn], uv_hole_cont[k]))
                add_quad_uv((p_inner_rim[k], p_inner_rim[kn], p_inner_wall[kn], p_inner_wall[k]),
                            (uv_hole_cont[k], uv_hole_cont[kn], uv_hole_cont[kn], uv_hole_cont[k]))
                add_quad_uv((p_inner_wall[k], p_inner_wall[kn], p_inner_sq[kn], p_inner_sq[k]),
                            (uv_hole_cont[k], uv_hole_cont[kn], uv_sq_cont[kn], uv_sq_cont[k]))

    # Machined rear & front titanium sleeve ferrule collars
    def add_ferrule(ya, yb, r_a, r_b, v_a, v_b, segs=32):
        r0 = [bm.verts.new(cyl_pt(k / segs, (ya - y_start) / (y_end - y_start), r_a)) for k in range(segs)]
        r1 = [bm.verts.new(cyl_pt(k / segs, (yb - y_start) / (y_end - y_start), r_b)) for k in range(segs)]
        for k in range(segs):
            kn = (k + 1) % segs
            u0, u1 = k / segs, (k + 1) / segs
            add_quad_uv((r0[k], r0[kn], r1[kn], r1[k]), ((u0, v_a), (u1, v_a), (u1, v_b), (u0, v_b)))

    add_ferrule(172.0, 178.2, 15.1, 14.65, 0.01, 0.04)
    add_ferrule(373.8, 380.0, 14.65, 15.0, 0.96, 0.99)

    ob_sleeve = finalize_mesh_obj("HH_ThermalBarrelSleeve", bm, [mats_dict["thermal"]], custom_uv=True, sharp_deg=38.0)

    # --- Part B: Extended Heavy 12-Flute Inner Steel Barrel Core (Y=+74..+419mm, exact +85mm muzzle thread!) ---
    bm_c = bmesh.new()
    uv_c = bm_c.loops.layers.uv.verify()
    profile = [
        ( 74.0, 11.8, 0.00),
        (176.0, 11.2, 0.04),
        (376.0, 11.0, 0.88),
        (388.0, 10.4, 0.95),
        (390.0,  9.5, 0.98),
        (419.0,  9.5, 1.00),
        (420.0,  6.2, 1.00),
        (405.0,  5.6, 1.00),
    ]
    segs = 36
    v_rings = []
    for yp, rad, vval in profile:
        ring = []
        for k in range(segs):
            ang = -2.0 * math.pi * k / segs
            flute = (-0.55 * (0.5 + 0.5 * math.cos(12.0 * ang))) if (176.0 <= yp <= 376.0) else 0.0
            rr = rad + flute
            ring.append(bm_c.verts.new(Vector((rr * math.cos(ang), yp, BORE_Z + rr * math.sin(ang)))))
        v_rings.append((vval, ring))

    for r in range(len(v_rings) - 1):
        va, ra = v_rings[r]
        vb, rb = v_rings[r + 1]
        for k in range(segs):
            kn = (k + 1) % segs
            f = bm_c.faces.new((ra[k], ra[kn], rb[kn], rb[k]))
            f.material_index = 0
            f.smooth = True
            u0, u1 = k / segs, (k + 1) / segs
            for l, uv in zip(f.loops, ((u0, va), (u1, va), (u1, vb), (u0, vb))):
                l[uv_c].uv = uv

    ob_core = finalize_mesh_obj("HH_ThermalBarrelCore", bm_c, [mats_dict["core"]], custom_uv=True, sharp_deg=44.0)
    return [ob_sleeve, ob_core]


# ---------------------------------------------------------------------------
# MODULE 4: HH_HydraulicHousing — Multi-Tiered Aerospace Industrial Ochre-Brass
#           Actuators positioned along V5 Long Barrel!
# ---------------------------------------------------------------------------
def build_hydraulic_housing(mats_dict):
    bm = bmesh.new()
    fr = []

    z_up = 94.5
    z_dn = 64.5
    x_rod = 25.4

    # 1) LOW-PROFILE TOP OCHRE-BRASS CROSS-MANIFOLD BRIDGE CLAMP (Y=+72..+112mm)
    fr += add_chamfered_box(bm, -17.2, +17.2, +74.0, +110.0, 108.5, 114.2, ch_xz=1.3, ch_y=1.2, region="titanium")
    fr += add_chamfered_box(bm, -15.6, +15.6, +72.0, +112.0, 112.2, 121.0, ch_xz=2.1, ch_y=2.0, region="ochre")
    fr += add_chamfered_box(bm, -11.8, +11.8, +76.5, +107.5, 119.5, 122.4, ch_xz=1.2, ch_y=1.2, region="ochre")
    fr += add_chamfered_box(bm, -12.6, +12.6, +89.5, +94.5, 120.8, 122.7, ch_xz=0.4, ch_y=0.4, region="dark_steel")
    for xs in (-12.4, +12.4):
        for ys in (+77.5, +106.5):
            fr += add_torx_bolt_z(bm, xs, ys, 120.4, +1.0, rad=1.8, height=1.2, region="titanium")

    # 2) SYMMETRICAL LEFT (-X) & RIGHT (+X) MULTI-TIERED AEROSPACE HYDRAULIC ACTUATORS!
    for sx in (-1.0, +1.0):
        sa = 18.8 if sx > 0 else -24.5
        sb = 24.5 if sx > 0 else -18.8
        fr += add_chamfered_box(bm, sa, sb, +110.0, +174.0, 66.5, 92.5, ch_xz=1.4, ch_y=1.4, region="dark_steel")

        va = 21.5 if sx > 0 else -30.2
        vb = 30.2 if sx > 0 else -21.5
        fr += add_chamfered_box(bm, va, vb, +110.0, +174.0, 68.5, 90.5, ch_xz=2.1, ch_y=2.0, region="ochre")

        fa = 29.0 if sx > 0 else -31.8
        fb = 31.8 if sx > 0 else -29.0
        fr += add_chamfered_box(bm, fa, fb, +115.0, +169.0, 84.4, 89.2, ch_xz=0.95, ch_y=1.1, region="ochre")
        fr += add_chamfered_box(bm, fa, fb, +115.0, +169.0, 77.6, 81.4, ch_xz=0.75, ch_y=0.9, region="ochre")
        fr += add_chamfered_box(bm, fa, fb, +115.0, +169.0, 69.8, 74.6, ch_xz=0.95, ch_y=1.1, region="ochre")

        ga = 29.6 if sx > 0 else -30.8
        gb = 30.8 if sx > 0 else -29.6
        fr += add_chamfered_box(bm, ga, gb, +117.5, +166.5, 81.4, 84.4, ch_xz=0.35, ch_y=0.35, region="cavity")
        fr += add_chamfered_box(bm, ga, gb, +117.5, +166.5, 74.6, 77.6, ch_xz=0.35, ch_y=0.35, region="cavity")

        for ye0, ye1 in ((+112.0, +119.0), (+165.0, +172.0)):
            fr += add_chamfered_box(bm, fa, fb, ye0, ye1, 69.8, 89.2, ch_xz=0.9, ch_y=0.9, region="ochre")
        for yb in (+115.5, +168.5):
            fr += add_torx_bolt_x(bm, sx * 31.6, yb, 86.8, sx, rad=1.45, height=1.05, region="titanium")
            fr += add_torx_bolt_x(bm, sx * 31.6, yb, 72.2, sx, rad=1.45, height=1.05, region="titanium")

        for z_cyl in (z_up, z_dn):
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +118.0, +166.0, 5.25, 5.25, segs=12,
                                 region="ochre", bevel=0.75, phase=math.pi / 12.0)
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +112.0, +118.5, 5.65, 5.65, segs=16, region="titanium", bevel=0.45)
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +165.5, +172.0, 5.65, 5.65, segs=16, region="titanium", bevel=0.45)
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +110.2, +112.3, 4.95, 4.95, segs=16, region="dark_steel", bevel=0.2)
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +171.7, +173.8, 4.95, 4.95, segs=16, region="dark_steel", bevel=0.2)
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +94.0,  +110.5, 4.35, 4.35, segs=20, region="knurl", bevel=0.35)
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +173.5, +185.5, 4.35, 4.35, segs=20, region="knurl", bevel=0.35)

        # Rear Cylindrical Titanium Manifold Yoke (Y=+78..+95mm) integrating cleanly with flush trunnion!
        ya = 17.5 if sx > 0 else -27.8
        yb = 27.8 if sx > 0 else -17.5
        fr += add_chamfered_box(bm, ya, yb, +80.5, +92.5, 64.5, 94.5, ch_xz=1.5, ch_y=1.2, region="titanium")
        for z_cyl in (z_up, z_dn):
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +78.0, +95.0, 5.55, 5.55, segs=20, region="titanium", bevel=0.55)
            fr += add_torx_bolt_x(bm, sx * 30.6, +86.5, z_cyl, sx, rad=1.75, height=1.2, region="dark_steel")

        # Front Streamlined Cylindrical Titanium Clevis Clamps (Y=+228..+242mm — leaving 42mm gleaming chrome span!)
        for z_cyl in (z_up, z_dn):
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +228.0, +242.0, 5.25, 5.25, segs=22, region="titanium", bevel=0.6)
            la = 18.2 if sx > 0 else -25.4
            lb = 25.4 if sx > 0 else -18.2
            fr += add_chamfered_box(bm, la, lb, +230.0, +240.0, z_cyl - 3.5, z_cyl + 3.5, ch_xz=1.0, ch_y=0.9, region="titanium")
            fr += add_torx_bolt_x(bm, sx * 30.3, +235.0, z_cyl, sx, rad=1.65, height=1.15, region="dark_steel")

    return finalize_mesh_obj("HH_HydraulicHousing", bm, [mats_dict["armor"]], fr, sharp_deg=31.0)


# ---------------------------------------------------------------------------
# MODULE 5: HH_HydraulicPistons — 4 Long Proud Mirror-Chrome Hydraulic Shafts!
# ---------------------------------------------------------------------------
def build_hydraulic_pistons(mats_dict):
    bm = bmesh.new()
    fr = []

    z_up = 94.5
    z_dn = 64.5
    x_rod = 25.4

    for sx in (-1.0, +1.0):
        for z_cyl in (z_up, z_dn):
            # Continuous honed mirror-chrome hydraulic shaft (Y=+100..+252mm, R=2.95mm):
            # Full -19.5mm Heavy Pierce slam stays 100% seated inside rear yoke (78..95) & front clevis (228..242)!
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +98.0, +252.5, 2.95, 2.95, segs=22, region="chrome", bevel=0.35)
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +242.5, +249.5, 3.85, 3.45, segs=20, region="chrome", bevel=0.4)
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +216.0, +225.0, 4.55, 4.55, segs=20, region="chrome", bevel=0.5)
            fr += add_cylinder_y(bm, sx * x_rod, z_cyl, +212.5, +216.5, 4.00, 4.00, segs=18, region="dark_steel", bevel=0.22)

    return finalize_mesh_obj("HH_HydraulicPistons", bm, [mats_dict["pistons"]], fr, sharp_deg=31.0)


# ---------------------------------------------------------------------------
# MODULE 6: HH_FactoryMuzzleBrake — V5 Extended (+85mm) Sloped-Transition
#           45-Deg Beveled 2-Chamber CNC Billet Tank Brake (M_HK416_FactoryMuzzle)
# ---------------------------------------------------------------------------
def build_factory_muzzle_brake(mats_dict):
    bm = bmesh.new()
    fr = []

    # 1) Extended Barrel Shoulder (+85mm: Y=+401..+432mm) with Conical Transition Collar & Hex Jam-Nut!
    fr += add_cylinder_y(bm, 0.0, BORE_Z, +401.0, +411.0, 10.8, 11.4, segs=22, region="dark_steel", bevel=0.45)
    fr += add_cylinder_y(bm, 0.0, BORE_Z, +410.8, +415.5, 12.2, 12.2, segs=22, region="titanium",   bevel=0.35)
    fr += add_cylinder_y(bm, 0.0, BORE_Z, +415.3, +419.5, 10.9, 10.9, segs=22, region="dark_steel", bevel=0.25)
    fr += add_cylinder_y(bm, 0.0, BORE_Z, +419.3, +430.5, 13.0, 13.0, segs=6,  region="dark_steel", bevel=0.65, phase=math.pi / 6.0)

    # 2) Sloped Rear Conical Skirt transitioning smoothly from Hex Jam-Nut into 2-Chamber Tank Brake (Y=+430..+439mm)
    x_w = 13.2
    z_hi = BORE_Z + 13.2
    z_lo = BORE_Z - 13.2
    def brake_oct_ring(y_p, hw, hh, ch):
        return [
            Vector((-hw + ch, y_p, BORE_Z + hh)),
            Vector((+hw - ch, y_p, BORE_Z + hh)),
            Vector((+hw,      y_p, BORE_Z + hh - ch)),
            Vector((+hw,      y_p, BORE_Z - hh + ch)),
            Vector((+hw - ch, y_p, BORE_Z - hh)),
            Vector((-hw + ch, y_p, BORE_Z - hh)),
            Vector((-hw,      y_p, BORE_Z - hh + ch)),
            Vector((-hw,      y_p, BORE_Z + hh - ch)),
        ]
    fr += add_lofted_prism(bm, [
        brake_oct_ring(430.0, 11.0, 11.0, 3.2),
        brake_oct_ring(438.5, x_w,  13.2, 2.6),
    ], True, True, region="dark_steel")

    # 3) Octagonal 45-Deg Chamfered Heavy Billet 2-Chamber Tank Brake Body (Y=+437..+482mm)
    fr += add_chamfered_box(bm, -x_w, +x_w, +437.0, +482.0, z_hi - 4.8, z_hi, ch_xz=2.4, ch_y=1.6, region="dark_steel")
    fr += add_chamfered_box(bm, -x_w, +x_w, +437.0, +482.0, z_lo, z_lo + 4.8, ch_xz=2.4, ch_y=1.6, region="dark_steel")

    for y0, y1, reg in ((437.0, 444.5, "dark_steel"), (455.5, 463.5, "dark_steel"), (473.5, 482.0, "dark_steel")):
        fr += add_chamfered_box(bm, -x_w, +x_w, y0, y1, z_lo + 2.2, z_hi - 2.2, ch_xz=2.2, ch_y=1.2, region=reg)
        for zf in (z_hi - 6.2, z_lo + 3.4):
            fr += add_chamfered_box(bm, -(x_w - 0.8), +(x_w - 0.8), y0 - 1.3, y1 + 1.3, zf, zf + 2.8,
                                    ch_xz=0.9, ch_y=0.9, region="dark_steel")

    for yp in (450.0, 468.5):
        fr += add_chamfered_box(bm, -5.2, +5.2, yp - 2.6, yp + 2.6, z_hi - 1.4, z_hi + 0.25, ch_xz=0.35, ch_y=0.35, region="cavity")

    fr += add_cylinder_y(bm, 0.0, BORE_Z, +437.5, +482.4, 6.1, 6.1, segs=22, region="cavity", bevel=0.2)
    fr += add_cylinder_y(bm, 0.0, BORE_Z, +480.5, +483.0, 8.8, 8.2, segs=22, region="titanium", bevel=0.35)

    return finalize_mesh_obj("HH_FactoryMuzzleBrake", bm, [mats_dict["muzzle"]], fr, sharp_deg=31.0)


# ---------------------------------------------------------------------------
# MODULE 7: Standalone Unit Kinetic Armor-Piercing Beam Mesh (SM_HK416_HeavyHydraulic_Beam)
# ---------------------------------------------------------------------------
def export_kinetic_beam_fbx():
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.verify()
    vcol_layer = bm.loops.layers.color.verify()

    def add_open_tube(r0, r1, segs, layer_val, x_segs=10):
        rings = []
        for ix in range(x_segs + 1):
            t = ix / x_segs
            x = t * 1.0
            rad = r0 + (r1 - r0) * t
            ring = []
            for k in range(segs):
                ang = 2.0 * math.pi * k / segs
                ring.append(bm.verts.new(Vector((x, rad * math.cos(ang), rad * math.sin(ang)))))
            rings.append((t, ring))
        for ix in range(x_segs):
            t0, ra = rings[ix]
            t1, rb = rings[ix + 1]
            for k in range(segs):
                kn = (k + 1) % segs
                f = bm.faces.new((ra[k], rb[k], rb[kn], ra[kn]))
                f.smooth = True
                u0, u1 = t0, t1
                v0, v1 = k / segs, (k + 1) / segs
                for l, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                    l[uv_layer].uv = uv
                    l[vcol_layer] = (layer_val, 1.0, 1.0, 1.0)

    add_open_tube(0.006, 0.010, 14, 1.00, x_segs=10)
    add_open_tube(0.016, 0.030, 16, 0.42, x_segs=10)

    for ang in (0.0, math.pi * 0.5):
        cy, cz = math.cos(ang), math.sin(ang)
        w0, w1 = 0.020, 0.032
        v00 = bm.verts.new(Vector((0.0, -w0 * cy, -w0 * cz)))
        v01 = bm.verts.new(Vector((0.0, +w0 * cy, +w0 * cz)))
        v11 = bm.verts.new(Vector((1.0, +w1 * cy, +w1 * cz)))
        v10 = bm.verts.new(Vector((1.0, -w1 * cy, -w1 * cz)))
        f = bm.faces.new((v00, v10, v11, v01))
        for l, uv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            l[uv_layer].uv = uv
            l[vcol_layer] = (0.72, 1.0, 1.0, 1.0)

    mesh = bpy.data.meshes.new("SM_HK416_HeavyHydraulic_Beam")
    bm.to_mesh(mesh)
    bm.free()
    mat_beam = bpy.data.materials.new("M_HK416_HeavyHydraulic_Beam")
    mesh.materials.append(mat_beam)
    mesh.update()

    ob = bpy.data.objects.new("SM_HK416_HeavyHydraulic_Beam", mesh)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    fbx_path = EXP_DIR / "SM_HK416_HeavyHydraulic_Beam.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=False,
    )
    print("EXPORTED_BEAM_FBX:", fbx_path, flush=True)
    bpy.data.objects.remove(ob, do_unlink=True)
    bpy.data.meshes.remove(mesh)
    bpy.data.materials.remove(mat_beam)


# ---------------------------------------------------------------------------
# Non-Overlapping 4K UV Packing + Cycles OptiX 4K Baking (M16DawnVerdict Pass-5 Recipe!)
# ---------------------------------------------------------------------------
def pack_clean_atlas_uvs(objs, island_margin=0.0022):
    """Unwrap & pack ALL armor/housing/receiver/piston/muzzle parts into a crisp non-overlapping 4K UV atlas!"""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_viewport = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=island_margin, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    try:
        bpy.ops.uv.pack_islands(margin=island_margin, rotate=True, scale=True)
    except Exception:
        pass
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    print(f"PACKED_4K_UVS: {len(objs)} objects", flush=True)


def bake_cycles_maps(group_name, objs, occluder_objs, res=4096, modes=("pid", "pos", "nrm", "ao")):
    """Bake linear 4K/2K Cycles OptiX maps in Orthogonal Rifle MM space (exact M16DawnVerdict Pass-5 speed & accuracy!)."""
    print(f"BAKING_{group_name} ({res}x{res}, {len(objs)} objs, modes={modes})...", flush=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type in ("OPTIX", "CUDA"))
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 16
    scene.render.bake.margin_type = "EXTEND"
    scene.render.bake.use_clear = True

    # Clone & join target objects (still in Orthogonal Rifle MM space!) into ONE temporary bake mesh
    bpy.ops.object.select_all(action="DESELECT")
    clones = []
    for o in objs:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        c.select_set(True)
        clones.append(c)
        o.hide_render = True
    bpy.context.view_layer.objects.active = clones[0]
    if len(clones) > 1:
        bpy.ops.object.join()
    bake_ob = bpy.context.view_layer.objects.active
    bake_ob.name = f"TempBake_{group_name}"

    # Clone occluders transformed into Orthogonal Rifle MM space so AO sees the real HK416 lower/sights/barrel!
    occ_clones = []
    for occ in occluder_objs:
        if occ.type != "MESH" or occ in objs:
            continue
        oc = occ.copy()
        oc.data = occ.data.copy()
        oc.matrix_world = T_WORLD_TO_MM @ occ.matrix_world
        oc.modifiers.clear()
        oc.parent = None
        bpy.context.scene.collection.objects.link(oc)
        oc.hide_render = False
        occ_clones.append(oc)

    # Temporarily hide original world-space meshes during AO bake so they don't interfere
    orig_hide = {}
    for o in bpy.data.objects:
        if o.type == "MESH" and o != bake_ob and o not in occ_clones:
            orig_hide[o] = o.hide_render
            o.hide_render = True

    def build_bake_mat(mode):
        m = bpy.data.materials.new(f"BakeMat_{group_name}_{mode}")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        emit = nt.nodes.new("ShaderNodeEmission")
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
        img_node = nt.nodes.new("ShaderNodeTexImage")
        img_node.name = "BakeTarget"

        if mode == "pid":
            attr = nt.nodes.new("ShaderNodeAttribute")
            attr.attribute_name = "part_id"
            nt.links.new(attr.outputs["Color"], emit.inputs["Color"])
        elif mode == "pos":
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            comb = nt.nodes.new("ShaderNodeCombineXYZ")
            nt.links.new(geo.outputs["Position"], sep.inputs["Vector"])
            for idx_c, ch in enumerate(("X", "Y", "Z")):
                m_sub = nt.nodes.new("ShaderNodeMath"); m_sub.operation = "SUBTRACT"
                m_sub.inputs[1].default_value = POS_MIN_MM[idx_c]
                m_div = nt.nodes.new("ShaderNodeMath"); m_div.operation = "DIVIDE"
                m_div.inputs[1].default_value = POS_RNG_MM[idx_c]
                nt.links.new(sep.outputs[ch], m_sub.inputs[0])
                nt.links.new(m_sub.outputs["Value"], m_div.inputs[0])
                nt.links.new(m_div.outputs["Value"], comb.inputs[ch])
            nt.links.new(comb.outputs["Vector"], emit.inputs["Color"])
        elif mode == "nrm":
            geo = nt.nodes.new("ShaderNodeNewGeometry")
            vec_m = nt.nodes.new("ShaderNodeVectorMath"); vec_m.operation = "SCALE"
            vec_m.inputs["Scale"].default_value = 0.5
            vec_a = nt.nodes.new("ShaderNodeVectorMath"); vec_a.operation = "ADD"
            vec_a.inputs[1].default_value = (0.5, 0.5, 0.5)
            nt.links.new(geo.outputs["Normal"], vec_m.inputs[0])
            nt.links.new(vec_m.outputs["Vector"], vec_a.inputs[0])
            nt.links.new(vec_a.outputs["Vector"], emit.inputs["Color"])
        elif mode == "ao":
            ao_n = nt.nodes.new("ShaderNodeAmbientOcclusion")
            ao_n.samples = 16
            ao_n.inputs["Distance"].default_value = 26.0  # 26mm real CNC crevice radius in mm space!
            nt.links.new(ao_n.outputs["Color"], emit.inputs["Color"])
        return m, img_node

    old_vt = scene.view_settings.view_transform
    scene.view_settings.view_transform = "Raw"

    mode_cfgs = {
        "pid": ("PNG", "8",  1),
        "pos": ("PNG", "16", 1),
        "nrm": ("PNG", "8",  1),
        "ao":  ("PNG", "8",  24),
    }
    for mode in modes:
        fmt, depth, samples = mode_cfgs[mode]
        scene.cycles.samples = samples
        is_float = (depth == "16")
        img = bpy.data.images.new(f"Bake_{group_name}_{mode}", width=res, height=res, alpha=False, float_buffer=is_float)
        img.colorspace_settings.name = "Non-Color"
        bm_mat, img_node = build_bake_mat(mode)
        img_node.image = img
        for n in bm_mat.node_tree.nodes:
            n.select = False
        img_node.select = True
        bm_mat.node_tree.nodes.active = img_node

        bpy.ops.object.select_all(action="DESELECT")
        bake_ob.data.materials.clear()
        bake_ob.data.materials.append(bm_mat)
        bake_ob.select_set(True)
        bpy.context.view_layer.objects.active = bake_ob
        bpy.ops.object.bake(type="EMIT", use_clear=True, margin=16, margin_type="EXTEND")

        out_p = BAKE_DIR / f"{group_name}_{mode}.png"
        scene.render.image_settings.file_format = fmt
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.color_depth = depth
        img.save_render(str(out_p), scene=scene)
        print(f"  BAKED: {out_p}", flush=True)
        bpy.data.images.remove(img)
        bpy.data.materials.remove(bm_mat)

    scene.view_settings.view_transform = old_vt
    bpy.data.objects.remove(bake_ob, do_unlink=True)
    for oc in occ_clones:
        bpy.data.objects.remove(oc, do_unlink=True)
    for o, hv in orig_hide.items():
        o.hide_render = hv
    for o in objs:
        o.hide_render = False


def bake_bvh_ao_vcol(objs, max_dist_mm=18.0, n_rays=24):
    """Also bake 24-ray BVHTree AO into BYTE_COLOR 'Color' for ThermalBarrel cavity glow & fallback."""
    all_verts, all_tris = [], []
    for ob in objs:
        me = ob.data
        base = len(all_verts)
        for v in me.vertices:
            all_verts.append(v.co.copy())
        me.calc_loop_triangles()
        for lt in me.loop_triangles:
            all_tris.append((base + lt.vertices[0], base + lt.vertices[1], base + lt.vertices[2]))
    bvh = BVHTree.FromPolygons(all_verts, all_tris, all_triangles=True)

    dirs_local = []
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        z = (i + 0.5) / n_rays
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = golden * i
        dirs_local.append(Vector((r * math.cos(th), r * math.sin(th), z)))

    for ob in objs:
        me = ob.data
        if "Color" in me.color_attributes:
            me.color_attributes.remove(me.color_attributes["Color"])
        col_attr = me.color_attributes.new(name="Color", type="BYTE_COLOR", domain="CORNER")
        me.color_attributes.active_color = col_attr
        me.color_attributes.render_color_index = list(me.color_attributes).index(col_attr)

        v_ao = []
        for v in me.vertices:
            n = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0, 0, 1))
            ref = Vector((1, 0, 0)) if abs(n.x) < 0.85 else Vector((0, 1, 0))
            tx = n.cross(ref).normalized()
            ty = n.cross(tx).normalized()
            orig = v.co + n * 0.25
            acc = 0.0
            for d in dirs_local:
                wd = (tx * d.x + ty * d.y + n * d.z).normalized()
                hit = bvh.ray_cast(orig, wd, max_dist_mm)
                if hit[0] is not None:
                    acc += (1.0 - min(1.0, hit[3] / max_dist_mm)) * d.z
            v_ao.append(max(0.28, min(1.0, 1.0 - (acc / (n_rays * 0.42)) * 0.72)))

        for poly in me.polygons:
            for li in poly.loop_indices:
                a = v_ao[me.loops[li].vertex_index]
                col_attr.data[li].color = (a, a, a, 1.0)
        me.update()


def audit_custom_meshes(objs):
    total_tris, total_degen = 0, 0
    rep = {}
    for ob in objs:
        me = ob.data
        me.calc_loop_triangles()
        tris = len(me.loop_triangles)
        degen = 0
        for lt in me.loop_triangles:
            p0 = me.vertices[lt.vertices[0]].co
            p1 = me.vertices[lt.vertices[1]].co
            p2 = me.vertices[lt.vertices[2]].co
            if (p1 - p0).cross(p2 - p0).length < 1e-6:
                degen += 1
        total_tris += tris
        total_degen += degen
        rep[ob.name] = {"verts": len(me.vertices), "tris": tris, "degen": degen,
                        "has_uv": len(me.uv_layers) > 0, "has_vcol": "Color" in me.color_attributes}
    print(f"V4_PASS5_CAD_AUDIT: total_tris={total_tris} total_degen={total_degen}", json.dumps(rep, indent=2), flush=True)
    if total_degen > 0:
        raise RuntimeError(f"Degenerate triangles found: {total_degen}")


# ---------------------------------------------------------------------------
# Material Binding (Cycles Preview aligned 1:1 with UE 5.8 SM6 Shaders)
# ---------------------------------------------------------------------------
def bind_baked_preview_materials():
    def load_img(name: str, cs: str):
        p = TEX_DIR / name
        if not p.exists():
            return None
        im = bpy.data.images.load(str(p), check_existing=False)
        im.colorspace_settings.name = cs
        return im

    im_bc = load_img("T_HK416_HeavyHydraulic_BC.png", "sRGB")
    im_orm = load_img("T_HK416_HeavyHydraulic_ORM.png", "Non-Color")
    im_n = load_img("T_HK416_HeavyHydraulic_N.png", "Non-Color")

    im_th_bc = load_img("T_HK416_HeavyHydraulic_Thermal_BC.png", "sRGB")
    im_th_orm = load_img("T_HK416_HeavyHydraulic_Thermal_ORM.png", "Non-Color")
    im_th_n = load_img("T_HK416_HeavyHydraulic_Thermal_N.png", "Non-Color")

    def setup_pbr(mat_name, bc_im, orm_im, n_im, n_str=0.85, coat=0.18):
        mat = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        if bc_im:
            n_bc = nt.nodes.new("ShaderNodeTexImage"); n_bc.image = bc_im
            nt.links.new(n_bc.outputs["Color"], bsdf.inputs["Base Color"])
        if orm_im:
            n_orm = nt.nodes.new("ShaderNodeTexImage"); n_orm.image = orm_im
            n_sep = nt.nodes.new("ShaderNodeSeparateColor")
            nt.links.new(n_orm.outputs["Color"], n_sep.inputs["Color"])
            nt.links.new(n_sep.outputs["Green"], bsdf.inputs["Roughness"])
            nt.links.new(n_sep.outputs["Blue"], bsdf.inputs["Metallic"])
        if n_im:
            n_tex = nt.nodes.new("ShaderNodeTexImage"); n_tex.image = n_im
            n_nrm = nt.nodes.new("ShaderNodeNormalMap"); n_nrm.inputs["Strength"].default_value = n_str
            nt.links.new(n_tex.outputs["Color"], n_nrm.inputs["Color"])
            nt.links.new(n_nrm.outputs["Normal"], bsdf.inputs["Normal"])
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = coat
            bsdf.inputs["Coat Roughness"].default_value = 0.16
        return mat

    mat_armor = setup_pbr("M_HK416_HeavyHydraulic_Armor", im_bc, im_orm, im_n, n_str=0.90, coat=0.14)
    mat_pistons = setup_pbr("M_HK416_HeavyHydraulic_Pistons", im_bc, im_orm, im_n, n_str=0.65, coat=0.25)
    mat_muzzle = setup_pbr("M_HK416_FactoryMuzzle", im_bc, im_orm, im_n, n_str=0.90, coat=0.12)
    mat_thermal = setup_pbr("M_HK416_HeavyHydraulic_ThermalBarrel", im_th_bc, im_th_orm, im_th_n, n_str=0.80, coat=0.45)

    mat_core = bpy.data.materials.get("M_HK416_HeavyHydraulic_ThermalCore") or bpy.data.materials.new("M_HK416_HeavyHydraulic_ThermalCore")
    mat_core.use_nodes = True
    ntc = mat_core.node_tree; ntc.nodes.clear()
    outc = ntc.nodes.new("ShaderNodeOutputMaterial")
    bsdfc = ntc.nodes.new("ShaderNodeBsdfPrincipled")
    bsdfc.inputs["Base Color"].default_value = (0.015, 0.017, 0.020, 1.0)
    bsdfc.inputs["Metallic"].default_value = 0.88
    bsdfc.inputs["Roughness"].default_value = 0.36
    ntc.links.new(bsdfc.outputs["BSDF"], outc.inputs["Surface"])

    return {
        "armor": mat_armor,
        "pistons": mat_pistons,
        "thermal": mat_thermal,
        "core": mat_core,
        "muzzle": mat_muzzle,
    }


def render_cycles_verification():
    """Render Cycles OptiX Left/Top/Right/3Q + 4x Hydraulics/Receiver Macro views."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type in ("OPTIX", "CUDA"))
        scene.cycles.device = "GPU"
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = -0.55

    # Neutral mid-grey studio world matching Concept F backdrop (#707276)
    world = bpy.data.worlds.get("HH_StudioWorld") or bpy.data.worlds.new("HH_StudioWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.21, 0.215, 0.225, 1.0)
    bg.inputs["Strength"].default_value = 1.15
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Clean lights
    for o in list(bpy.data.objects):
        if o.type in ("LIGHT", "CAMERA") and o.name.startswith("HH_QA_"):
            bpy.data.objects.remove(o, do_unlink=True)

    def add_area(name, pos_mm, tgt_mm, energy, size_m, color=(1.0, 0.99, 0.97)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.size = size_m; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.visible_camera = False
        bpy.context.scene.collection.objects.link(lo)
        pw = T_MM_TO_WORLD @ Vector(pos_mm)
        tw = T_MM_TO_WORLD @ Vector(tgt_mm)
        lo.location = pw
        lo.rotation_euler = (tw - pw).to_track_quat("-Z", "Y").to_euler()

    add_area("HH_QA_KeyL",   (-1450, +180, +720), (0, +80, +70), 155, 1.3, (1.0, 0.99, 0.97))
    add_area("HH_QA_FillL",  (-1500, -160, -240), (0, +20, +60),  75, 1.5, (0.94, 0.97, 1.0))
    add_area("HH_QA_KeyR",   (+1450, +180, +720), (0, +80, +70), 140, 1.3, (1.0, 0.99, 0.97))
    add_area("HH_QA_Top",    (   0, +120, +1450), (0, +90, +80), 125, 1.4, (0.98, 0.99, 1.0))

    # Hide everything EXCEPT real HK416 SK_M4_Infima weapon meshes (hides arms & legacy missing-texture rigs!)
    armature = bpy.data.objects.get("SK_M4_Infima")
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        is_hk416_weapon = (
            (o.parent == armature or any(m.type == "ARMATURE" and m.object == armature for m in o.modifiers))
            and "BareArms" not in o.name and "Manny" not in o.name and "Skin" not in o.name
        )
        o.hide_render = (not is_hk416_weapon)

    cam_d = bpy.data.cameras.new("HH_QA_Cam")
    cam_o = bpy.data.objects.new("HH_QA_Cam", cam_d)
    bpy.context.scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    def shoot(fname, cam_mm, tgt_mm, up_mm=(0, 0, 1), ortho_scale=None, lens=65.0):
        pw = T_MM_TO_WORLD @ Vector(cam_mm)
        tw = T_MM_TO_WORLD @ Vector(tgt_mm)
        u0 = T_MM_TO_WORLD @ Vector((0, 0, 0))
        u1 = T_MM_TO_WORLD @ Vector(up_mm)
        up_w = (u1 - u0).normalized()
        fwd = (tw - pw).normalized()
        right = fwd.cross(up_w).normalized()
        true_up = right.cross(fwd).normalized()
        rot_m = Matrix((right, true_up, -fwd)).transposed()
        cam_o.location = pw
        cam_o.rotation_euler = rot_m.to_euler()
        if ortho_scale is not None:
            cam_d.type = "ORTHO"; cam_d.ortho_scale = ortho_scale
        else:
            cam_d.type = "PERSP"; cam_d.lens = lens
        scene.render.filepath = str(REV_DIR / fname)
        bpy.ops.render.render(write_still=True)
        print("RENDERED_CYCLES_V4:", REV_DIR / fname, flush=True)

    shoot("01_ortho_left.png",          (-1200, +70, +30), (0, +70, +30), (0, 0, 1), ortho_scale=1.04)
    shoot("02_ortho_top.png",           (0, +70, +1200),   (0, +70, +75), (1, 0, 0), ortho_scale=1.04)
    shoot("03_ortho_right.png",         (+1200, +70, +30), (0, +70, +30), (0, 0, 1), ortho_scale=1.04)
    shoot("04_hero_3q_fl.png",          (-540, +620, +245), (0, +160, +68), (0, 0, 1), lens=55.0)
    shoot("05_macro_hydraulic_barrel.png", (-440, +245, +88), (0, +245, +82), (0, 0, 1), lens=78.0)
    shoot("06_macro_receiver_truss.png",   (-390, +40, +86),  (0, +40, +80),  (0, 0, 1), lens=82.0)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run_build_and_bake():
    src_blend = HK_SLAP / "HK416_ModularSights_Editable.blend"
    bpy.ops.wm.open_mainfile(filepath=str(src_blend))

    armature = bpy.data.objects.get("SK_M4_Infima")
    if armature is None:
        raise RuntimeError("Missing HK416 armature SK_M4_Infima!")

    # Remove ONLY factory front-end handguard/barrel/rails/muzzle (all M_HK416_Muzzle meshes)!
    # Preserves ALL receiver/lower/stock/grip/mag/sights/bolt/buttons/bare-arms (including Shock_Res_low buttpad!)
    remove_names = {
        "Bolt_low", "Front_down_Rail_low", "Front_up_Rail_low",
        "Knife_holder_low", "Muzzle_low",
        "Side_L_Rail_low", "Side_R_Rail_low", "center_Arm_low",
    }
    for ob in list(bpy.data.objects):
        if ob.type != "MESH":
            continue
        if ob.name in remove_names:
            bpy.data.objects.remove(ob, do_unlink=True)

    # Shift Front Iron Sight island (Y > +150mm inside ironsight_low) forward +90mm onto the V5 extended
    # front sight bridge (Y=355..368mm), leaving the ENTIRE 160-hole rainbow titanium barrel window 100% open!
    iron_ob = bpy.data.objects.get("ironsight_low")
    if iron_ob and iron_ob.type == "MESH":
        shift_w = (T_MM_TO_WORLD @ Vector((0.0, 90.0, 0.0))) - (T_MM_TO_WORLD @ Vector((0.0, 0.0, 0.0)))
        shifted_cnt = 0
        min_y_after, max_y_after = 1e9, -1e9
        inv_mw = iron_ob.matrix_world.inverted()
        for v in iron_ob.data.vertices:
            pmm = T_WORLD_TO_MM @ (iron_ob.matrix_world @ v.co)
            if pmm.y > 150.0:
                new_w = (iron_ob.matrix_world @ v.co) + shift_w
                v.co = inv_mw @ new_w
                ny = pmm.y + 90.0
                min_y_after = min(min_y_after, ny)
                max_y_after = max(max_y_after, ny)
                shifted_cnt += 1
        iron_ob.data.update()
        print(f"SHIFTED_FRONT_SIGHT_V5: +90mm verts={shifted_cnt} y=[{min_y_after:.1f}..{max_y_after:.1f}]", flush=True)

    # Collect preserved factory HK416 meshes (parented to SK_M4_Infima, excluding arms) as real AO occluders!
    preserved_occluders = [
        o for o in bpy.data.objects
        if o.type == "MESH"
        and o.parent == armature
        and "BareArms" not in o.name and "Manny" not in o.name
        and len(o.data.vertices) > 0
    ]
    print(f"PRESERVED_HK416_OCCLUDERS: {len(preserved_occluders)} ({[o.name for o in preserved_occluders]})", flush=True)

    mats = bind_baked_preview_materials()

    # Build all 7 Pass-5 precision CAD modules in Orthogonal Rifle MM space!
    ob_upper   = build_upper_receiver_billet(mats)
    ob_hg      = build_skeletal_handguard(mats)
    ob_th_list = build_thermal_barrel(mats)
    ob_hyd     = build_hydraulic_housing(mats)
    ob_pist    = build_hydraulic_pistons(mats)
    ob_muzzle  = build_factory_muzzle_brake(mats)

    armor_atlas_objs = [ob_upper, ob_hg, ob_hyd, ob_pist, ob_muzzle]
    custom_objs = armor_atlas_objs + ob_th_list

    # 1) Pack crisp non-overlapping 4K UV atlas across all billet/hydraulic/piston/muzzle meshes!
    pack_clean_atlas_uvs(armor_atlas_objs, island_margin=0.0022)

    # 2) Bake 24-ray BVHTree vertex AO (for ThermalBarrel cavity glow & UE fallback) + strict zero-degen audit!
    bake_bvh_ao_vcol(custom_objs, max_dist_mm=18.0, n_rays=24)
    audit_custom_meshes(custom_objs)

    # 3) Bake 4K Cycles OptiX maps (pid, 16-bit pos, nrm, contact AO) for Armor Atlas + 2K (pos, nrm, ao) for Thermal Barrel!
    bake_cycles_maps("HH_Armor", armor_atlas_objs, preserved_occluders + ob_th_list, res=4096, modes=("pid", "pos", "nrm", "ao"))
    bake_cycles_maps("HH_Thermal", [ob_th_list[0]], preserved_occluders + armor_atlas_objs + [ob_th_list[1]], res=2048, modes=("pos", "nrm", "ao"))

    # 4) Transform custom CAD objects from Orthogonal Rifle MM -> HK416 World Space & skin 100% to WPN_root!
    for ob in custom_objs:
        me = ob.data
        for v in me.vertices:
            v.co = T_MM_TO_WORLD @ v.co
        me.update()
        vg = ob.vertex_groups.new(name="WPN_root")
        vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
        ob.parent = armature
        mod = ob.modifiers.new(name="Armature", type="ARMATURE")
        mod.object = armature

    # Save master editable .blend!
    bpy.ops.wm.save_as_mainfile(filepath=str(EDITABLE_BLEND))
    print("SAVED_V4_BLEND:", EDITABLE_BLEND, flush=True)

    # Export SK_HK416_HeavyHydraulic_Manny.fbx (preserving exact HK416_Manny skeleton & bare arms!)
    bpy.ops.object.select_all(action="DESELECT")
    armature.select_set(True)
    export_meshes = []
    for o in bpy.data.objects:
        if o.type != "MESH":
            continue
        if o in custom_objs or (o.parent == armature) or any(m.type == "ARMATURE" and m.object == armature for m in o.modifiers):
            if any(k in o.name for k in ("SK_AssaultRifle", "SK_Manny", "SM_AssaultRifle", "Motion_Reference", "CS_Cube", "controller")):
                continue
            o.hide_viewport = False
            o.select_set(True)
            export_meshes.append(o.name)
    bpy.context.view_layer.objects.active = armature
    fbx_out = EXP_DIR / "SK_HK416_HeavyHydraulic_Manny.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        colors_type="SRGB",
        use_tspace=False,
    )
    print(f"EXPORTED_V4_SKM_FBX: {fbx_out} meshes={len(export_meshes)}", flush=True)

    # Export sleek kinetic beam FBX
    export_kinetic_beam_fbx()
    print("V4_PHASE_BUILD_COMPLETE", flush=True)


def run_render_qa():
    bpy.ops.wm.open_mainfile(filepath=str(EDITABLE_BLEND))
    bind_baked_preview_materials()
    # Adjust preserved native HK416 preview materials in Cycles to match UE 5.8 concept tones
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        mn = mat.name
        bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        if "Upper_body" in mn:
            bsdf.inputs["Base Color"].default_value = (0.28, 0.275, 0.26, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.82
            bsdf.inputs["Roughness"].default_value = 0.33
        elif "Lower_body" in mn or "FactoryStock" in mn or "FactoryRearGrip" in mn or "Magazine" in mn or "FactorySights" in mn:
            bsdf.inputs["Base Color"].default_value = (0.055, 0.058, 0.064, 1.0)
            bsdf.inputs["Metallic"].default_value = 0.25 if "Lower" in mn or "Mag" in mn else 0.06
            bsdf.inputs["Roughness"].default_value = 0.44
    bpy.ops.wm.save_as_mainfile(filepath=str(EDITABLE_BLEND))
    render_cycles_verification()
    print("V4_PHASE_RENDER_COMPLETE", flush=True)


if __name__ == "__main__":
    if PHASE == "render":
        run_render_qa()
    else:
        run_build_and_bake()
