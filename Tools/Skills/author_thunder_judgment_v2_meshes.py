"""Blender 5.1 Hero High-Poly Procedural Sculpting for Thunder Judgment V2 R2 (天劫雷狱 · 六柱封魔阵).

Upgrades all 5 meshes from low-poly prototypes to cinema/AAA hero quality with 3 clean material slots:
  - Slot 0: Mat_BasaltStone     -> Carved, stratified ancient obsidian-basalt monolith + ruptured earth plinth
  - Slot 1: Mat_ForgedBronze    -> Chamfered dark-bronze/iron arrestor collars, rivets, Gothic conductor prongs
  - Slot 2: Mat_ThunderCrystal  -> Recessed runic energy conduit bars + suspended faceted thunder-quartz crystal heart

Exports to SourceAssets/ThunderJudgmentPrisonV2_20261129/Meshes/:
  1. SM_TJ_PrisonPylon_01.fbx   (~8,000-14,000 tris, 4.8m tall, -0.65m ground skirt, cathedral twin-wing finial)
  2. SM_TJ_PrisonPylon_02.fbx   (~8,000-14,000 tris, 4.8m tall, -0.65m ground skirt, sheared storm-blade asymmetric variant)
  3. SM_TJ_PylonCrownRing.fbx   (~3,500 tris, ornate dual-rail bronze astrolabe cage + 6 faceted quartz insulators)
  4. SM_TJ_SingularityCore.fbx  (1,280 tris, silky-smooth spherical UV singularity core, radius 1.0m)
  5. SM_TJ_RubbleDebris.fbx     (~480 tris, angular stratified basalt rock chunk)

Also renders a studio multi-angle Workbench preview sheet to:
  F:/FPSGAMEData/ArtReviews/ThunderJudgmentV2_20261129/R2/pylon_r2_beauty_review.png
"""
import json
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector, Euler, noise

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "SourceAssets" / "ThunderJudgmentPrisonV2_20261129" / "Meshes"
OUT_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/ThunderJudgmentV2_20261129/R2")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_preview_materials():
    def mat(name, rgba, metallic=0.0, rough=0.6, emit=None):
        m = bpy.data.materials.new(name=name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Metallic"].default_value = metallic
            bsdf.inputs["Roughness"].default_value = rough
            if emit and "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = emit
                bsdf.inputs["Emission Strength"].default_value = 3.5
        m.diffuse_color = rgba
        return m

    return [
        mat("Mat_BasaltStone", (0.09, 0.10, 0.13, 1.0), metallic=0.04, rough=0.72),
        mat("Mat_ForgedBronze", (0.28, 0.24, 0.20, 1.0), metallic=0.88, rough=0.34),
        mat("Mat_ThunderCrystal", (0.35, 0.80, 1.0, 1.0), metallic=0.10, rough=0.12, emit=(0.35, 0.82, 1.0, 1.0)),
    ]


def ensure_layers(bm):
    uv_layer = bm.loops.layers.uv.verify()
    col_layer = bm.loops.layers.color.get("Col")
    if col_layer is None:
        col_layer = bm.loops.layers.color.new("Col")
    return uv_layer, col_layer


def set_face_mat_and_smooth(faces, mat_idx, smooth=False):
    for f in faces:
        f.material_index = mat_idx
        f.smooth = smooth


def box_project_uvs(bm, uv_layer, scale=0.55):
    """Clean triplanar box-projection UVs for every face so 4K PBR normal/albedo maps never stretch."""
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            p = loop.vert.co
            if az >= ax and az >= ay:
                u, v = p.x * scale, p.y * scale
            elif ax >= ay:
                u, v = p.y * scale, p.z * scale
            else:
                u, v = p.x * scale, p.z * scale
            loop[uv_layer].uv = (u, v)


def paint_vertex_colors(bm, col_layer, z_min=-0.65, z_max=4.85):
    """Encode 4-channel material masks:
      R = carved edge/rune highlight, G = ground-rupture root dust, B = crevice AO, A = normalized height 0..1.
    """
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    span = max(0.01, z_max - z_min)
    for f in bm.faces:
        mi = f.material_index
        fn = f.normal
        for loop in f.loops:
            co = loop.vert.co
            h = max(0.0, min(1.0, (co.z - z_min) / span))
            r_xy = math.hypot(co.x, co.y)
            # Ground dust around base plinth
            root_dust = max(0.0, min(1.0, 1.0 - (co.z - 0.05) / 0.78))
            # Edge/rune channel mask
            if mi == 2:
                edge_r = 1.0
            elif mi == 1:
                edge_r = 0.65 if abs(fn.z) > 0.5 else 0.35
            else:
                # Highlight recessed vertical grooves and cleaved ridges
                ang = math.atan2(co.y, co.x)
                groove = 1.0 if abs(math.sin(ang * 3.0)) < 0.20 else 0.0
                edge_r = 0.72 * groove + (0.28 if abs(fn.z) > 0.55 else 0.0)
            # Crevice AO: darker under overhangs, in deep grooves, and near plinth joins
            ao = 0.0
            if fn.z < -0.25:
                ao += 0.55
            if mi == 0 and r_xy < 0.36 and 0.65 < co.z < 3.5:
                ao += 0.38
            if abs(co.z - 0.85) < 0.14 or abs(co.z - 2.15) < 0.14 or abs(co.z - 3.45) < 0.14:
                ao += 0.35
            ao = max(0.0, min(1.0, ao))
            loop[col_layer] = (edge_r, root_dust, ao, h)


def add_prism_loft(bm, rings, mat_idx, smooth=False, cap_bottom=True, cap_top=True):
    """Loft a closed multi-ring profile where each ring is list[Vector] of equal length N."""
    created_faces = []
    v_rings = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(v_rings[0])
    for r in range(len(v_rings) - 1):
        r0, r1 = v_rings[r], v_rings[r + 1]
        for i in range(n):
            j = (i + 1) % n
            try:
                f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                created_faces.append(f)
            except ValueError:
                pass
    if cap_bottom:
        try:
            created_faces.append(bm.faces.new(list(reversed(v_rings[0]))))
        except ValueError:
            pass
    if cap_top:
        try:
            created_faces.append(bm.faces.new(v_rings[-1]))
        except ValueError:
            pass
    set_face_mat_and_smooth(created_faces, mat_idx, smooth)
    return created_faces


def add_beveled_box(bm, center, size_xyz, rot_euler, mat_idx, bevel_w=0.015, bevel_segs=2):
    mat = Matrix.Translation(center) @ rot_euler.to_matrix().to_4x4() @ Matrix.Diagonal((size_xyz[0], size_xyz[1], size_xyz[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    verts = ret["verts"]
    vset = set(verts)
    edges = [e for e in bm.edges if e.verts[0] in vset and e.verts[1] in vset]
    if bevel_w > 0.0 and edges:
        bev = bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=bevel_segs, affect='EDGES', clamp_overlap=True)
        for v in bev.get("verts", []):
            vset.add(v)
    faces = [f for f in bm.faces if all(v in vset for v in f.verts)]
    set_face_mat_and_smooth(faces, mat_idx, False)
    return faces


def add_forged_rivet(bm, pos, normal_dir, radius=0.028, height=0.026, mat_idx=1):
    z_axis = normal_dir.normalized()
    up = Vector((0, 0, 1)) if abs(z_axis.z) < 0.9 else Vector((1, 0, 0))
    x_axis = up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed().to_4x4()
    xf = Matrix.Translation(pos) @ rot
    # Hexagonal beveled rivet bolt head
    rings = []
    for z, r_mul in [(0.0, 1.05), (height * 0.65, 1.0), (height, 0.68)]:
        ring = []
        for k in range(6):
            a = k * math.pi / 3.0
            ring.append(xf @ Vector((math.cos(a) * radius * r_mul, math.sin(a) * radius * r_mul, z)))
        rings.append(ring)
    return add_prism_loft(bm, rings, mat_idx, smooth=False, cap_bottom=False, cap_top=True)


def eval_cubic_bezier(p0, p1, p2, p3, steps=16):
    pts = []
    for i in range(steps + 1):
        t = i / float(steps)
        mt = 1.0 - t
        pt = (mt ** 3) * p0 + 3.0 * (mt ** 2) * t * p1 + 3.0 * mt * (t ** 2) * p2 + (t ** 3) * p3
        pts.append(pt)
    return pts


def add_curved_prong(bm, path_pts, radii_xy, mat_idx=1, sides=8):
    """Sweep an octagonal chamfered tapered Gothic blade-horn along a smooth 3D curve."""
    rings = []
    m = len(path_pts)
    for idx, pt in enumerate(path_pts):
        if idx == 0:
            tang = (path_pts[1] - path_pts[0]).normalized()
        elif idx == m - 1:
            tang = (path_pts[-1] - path_pts[-2]).normalized()
        else:
            tang = (path_pts[idx + 1] - path_pts[idx - 1]).normalized()
        rad_out = Vector((pt.x, pt.y, 0.0))
        if rad_out.length < 1e-4:
            rad_out = Vector((1.0, 0.0, 0.0))
        rad_out.normalize()
        side = tang.cross(rad_out)
        if side.length < 1e-4:
            side = Vector((0.0, 1.0, 0.0))
        side.normalize()
        rad_out = side.cross(tang).normalized()
        rx, ry = radii_xy[idx]
        ring = []
        # Diamond-beveled forged sword-like cross section (razor dorsal spine + beveled cheeks)
        profile = [
            (1.18, 0.0), (0.62, 0.65), (0.0, 1.0), (-0.65, 0.62),
            (-1.05, 0.0), (-0.65, -0.62), (0.0, -1.0), (0.62, -0.65),
        ]
        for cx, cy in profile:
            ring.append(pt + rad_out * (cx * rx) + side * (cy * ry))
        rings.append(ring)
    return add_prism_loft(bm, rings, mat_idx, smooth=False, cap_bottom=True, cap_top=True)


def add_faceted_crystal(bm, center, radius, height, rot_euler, mat_idx=2, sides=6):
    """Sharp bi-pyramidal faceted thunder-quartz crystal shard."""
    xf = Matrix.Translation(center) @ rot_euler.to_matrix().to_4x4()
    v_bot = bm.verts.new(xf @ Vector((0, 0, -height * 0.42)))
    v_top = bm.verts.new(xf @ Vector((0, 0, height * 0.58)))
    ring_lo = []
    ring_hi = []
    for k in range(sides):
        a = (2.0 * math.pi * k) / sides
        asym = 1.0 + 0.14 * math.sin(k * 2.1 + 0.4)
        ring_lo.append(bm.verts.new(xf @ Vector((math.cos(a) * radius * 0.88 * asym, math.sin(a) * radius * 0.88 * asym, -height * 0.15))))
        ring_hi.append(bm.verts.new(xf @ Vector((math.cos(a) * radius * 1.05 * asym, math.sin(a) * radius * 1.05 * asym, height * 0.24))))
    faces = []
    for k in range(sides):
        j = (k + 1) % sides
        faces.append(bm.faces.new((v_bot, ring_lo[j], ring_lo[k])))
        faces.append(bm.faces.new((ring_lo[k], ring_lo[j], ring_hi[j], ring_hi[k])))
        faces.append(bm.faces.new((ring_hi[k], ring_hi[j], v_top)))
    set_face_mat_and_smooth(faces, mat_idx, False)
    return faces


def build_hero_pylon(name: str, variant: int, mats):
    """Sculpt a high-detail 4.8m ancient rune-forged basalt & dark-bronze thunder prison obelisk."""
    bm = bmesh.new()
    rng = random.Random(20261129 + variant * 137)
    seed_off = Vector((variant * 13.7, variant * 7.3, variant * 3.1))

    # ── 1. PRECISION-DRESSED ARCHITECTURAL MARBLE MONOLITH SHAFT (Slot 0) ──
    # 36 angular segments: 6 razor-flat dressed marble rune faces + 6 crisp chamfered recessed conduit channels + classical moldings!
    segs = 36
    z_levels = [
        (-0.65, 0.72), (-0.28, 0.70), (0.00, 0.68), (0.14, 0.65),
        (0.22, 0.59), (0.58, 0.56), (0.70, 0.51), (0.76, 0.46),
        (0.98, 0.435), (1.06, 0.418), (1.48, 0.405), (1.96, 0.392),
        (2.04, 0.405), (2.26, 0.388), (2.34, 0.376), (2.78, 0.362),
        (3.26, 0.348), (3.34, 0.362), (3.58, 0.405), (3.64, 0.375),
        (3.78, 0.320), (3.86, 0.215),
    ]
    rings = []
    for zi, (z, base_r) in enumerate(z_levels):
        ring = []
        # Subtle classical architectural cornice lip near bronze collars (zero crude lumpy rock waves!)
        collar_molding = 0.0
        for cz in (0.74, 2.02, 3.32, 3.60):
            if abs(z - cz) < 0.04:
                collar_molding = 0.012
        for k in range(segs):
            ang = (2.0 * math.pi * k) / segs
            # Crisp precision-cut hexagonal monolith faces (flat dressed marble panels centered at 30, 90, 150, 210, 270, 330 deg!)
            face_ang = ((ang) % (math.pi / 3.0)) - math.pi / 6.0
            hex_flat = 1.0 / max(0.866025, math.cos(face_ang))
            r = base_r * (0.94 * hex_flat + 0.06) + collar_molding

            # Carve 6 razor-clean vertical conduit channels at k = 0, 6, 12, 18, 24, 30
            if 0.72 < z < 3.62:
                local_k = min(k % 6, 6 - (k % 6))
                if local_k == 0:
                    r -= 0.068  # crisp recessed conduit channel floor
                elif local_k == 1:
                    r += 0.014  # sharp beveled architectural trim rib flanking the channel

            # Ultra-subtle dressed stone character ONLY on buried/base plinth (ZERO lumpy distortion on marble rune bays!)
            if z < 0.22:
                n_pt = Vector((math.cos(ang) * 2.2, math.sin(ang) * 2.2, z * 1.5)) + seed_off
                r += noise.noise(n_pt) * 0.014
            ring.append(Vector((math.cos(ang) * r, math.sin(ang) * r, z)))
        rings.append(ring)
    add_prism_loft(bm, rings, mat_idx=0, smooth=False, cap_bottom=True, cap_top=True)

    # ── 2. STEPPED CLASSICAL MARBLE PLINTH & 6 CHAMFERED ARCHITECTURAL BUTTRESSES (Slot 0) ──
    for b_idx in range(6):
        ang = b_idx * (math.pi / 3.0) + math.pi / 6.0
        ca, sa = math.cos(ang), math.sin(ang)
        butt_h = 1.04 if variant == 1 else (0.98 + 0.12 * (b_idx % 2))
        butt_w = 0.26
        butt_d = 0.44
        # Crisp dressed classical temple buttress pedestal with sharp beveled slopes (keeps upper shaft rune bays 100% clear!)
        b_rings = []
        for tz, rw, rd, off_r in [
            (-0.62, butt_w * 1.16, butt_d * 1.12, 0.43),
            (0.02, butt_w * 1.06, butt_d * 1.02, 0.41),
            (0.24, butt_w * 1.02, butt_d * 0.94, 0.39),
            (butt_h * 0.68, butt_w * 0.86, butt_d * 0.68, 0.36),
            (butt_h * 0.90, butt_w * 0.62, butt_d * 0.34, 0.35),
            (butt_h, butt_w * 0.32, butt_d * 0.08, 0.34),
        ]:
            pts = []
            for sx, sy in [(-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5)]:
                lx = off_r + sx * rd
                ly = sy * rw
                wx = lx * ca - ly * sa
                wy = lx * sa + ly * ca
                pts.append(Vector((wx, wy, tz)))
            b_rings.append(pts)
        add_prism_loft(bm, b_rings, mat_idx=0, smooth=False, cap_bottom=True, cap_top=True)

        # Clean faceted marble base-shard accents at corners (angles offset onto conduit corners k*60 deg so plinth emblem stays unobstructed!)
        tooth_ang = b_idx * (math.pi / 3.0)
        ca_t, sa_t = math.cos(tooth_ang), math.sin(tooth_ang)
        t_rad = 0.64
        t_h = 0.58 if variant == 1 else 0.66
        t_rings = []
        for tz, r_off, tw, td in [
            (-0.55, t_rad + 0.06, 0.26, 0.24),
            (0.02, t_rad + 0.04, 0.24, 0.22),
            (t_h * 0.65, t_rad - 0.03, 0.16, 0.14),
            (t_h, t_rad - 0.09, 0.04, 0.04),
        ]:
            pts = []
            for k6 in range(6):
                a6 = k6 * math.pi / 3.0 + 0.2
                lx = r_off + math.cos(a6) * td * 0.5
                ly = math.sin(a6) * tw * 0.5
                pts.append(Vector((lx * ca_t - ly * sa_t, lx * sa_t + ly * ca_t, tz)))
            t_rings.append(pts)
        add_prism_loft(bm, t_rings, mat_idx=0, smooth=False, cap_bottom=True, cap_top=True)

    # ── 3. REFINED ARCHITECTURAL CAPITAL CORBELS (clean stepped stone capitals beneath bronze collars, zero collar poke!) ──
    corbel_angles = [0.0, math.pi] if variant == 1 else [0.0, 2.0 * math.pi / 3.0, 4.0 * math.pi / 3.0]
    for p_idx, a_sp in enumerate(corbel_angles):
        ca, sa = math.cos(a_sp), math.sin(a_sp)
        for cz_b, c_rad_o in [(0.74, 0.44), (2.03, 0.39), (3.34, 0.37)]:
            add_beveled_box(
                bm,
                Vector((ca * c_rad_o, sa * c_rad_o, cz_b)),
                (0.08, 0.14, 0.08),
                Euler((0, 0, a_sp), 'XYZ'),
                mat_idx=0,
                bevel_w=0.014,
                bevel_segs=2,
            )

    # ── 4. THREE HEAVY FORGED CELESTIAL-GOLD CONTAINMENT COLLARS (72-SEG SILK-SMOOTH + CYLINDRICAL FRIEZE UV) + 36 HEX RIVETS (Slot 1) ──
    collar_uv_quads = []
    collar_faces_all = []
    collar_v_stops = [0.00, 0.032, 0.045, 0.205, 0.218, 0.250]  # 1 exact chased twin-channel + milgrain + diamond frieze band!
    for cz, c_rad, c_thick, c_h in [(0.86, 0.50, 0.088, 0.23), (2.15, 0.44, 0.080, 0.21), (3.48, 0.45, 0.098, 0.28)]:
        c_segs = 72
        prof = [
            (cz - c_h * 0.50, c_rad - 0.02),
            (cz - c_h * 0.42, c_rad + c_thick * 1.00),
            (cz - c_h * 0.22, c_rad + c_thick * 0.72),
            (cz + c_h * 0.22, c_rad + c_thick * 0.72),
            (cz + c_h * 0.42, c_rad + c_thick * 1.00),
            (cz + c_h * 0.50, c_rad - 0.02),
        ]
        v_rings = []
        for pz, pr in prof:
            ring = []
            for k in range(c_segs):
                a = (2.0 * math.pi * k) / c_segs
                # Smooth 6-fold subtle boss flare around collar circumference (liquid-smooth for metallic gold specular!)
                boss = 0.038 * (max(0.0, math.cos(a * 6.0)) ** 2.0)
                ring.append(bm.verts.new(Vector((math.cos(a) * (pr + boss), math.sin(a) * (pr + boss), pz))))
            v_rings.append(ring)
        tiles_u = 3.0
        for r_idx in range(len(v_rings) - 1):
            r0, r1 = v_rings[r_idx], v_rings[r_idx + 1]
            v0, v1 = collar_v_stops[r_idx], collar_v_stops[r_idx + 1]
            for k in range(c_segs):
                kn = (k + 1) % c_segs
                f = bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
                f.material_index = 1
                f.smooth = True
                collar_faces_all.append(f)
                u0 = (k / float(c_segs)) * tiles_u
                u1 = ((k + 1) / float(c_segs)) * tiles_u
                collar_uv_quads.append((f, u0, u1, v0, v1))

        for k in range(6):
            a = k * (math.pi / 3.0) + math.pi / 6.0
            ca, sa = math.cos(a), math.sin(a)
            br_pos = Vector((ca * (c_rad + c_thick * 0.65), sa * (c_rad + c_thick * 0.65), cz))
            add_beveled_box(bm, br_pos, (0.11, 0.14, c_h * 1.38), Euler((0, 0, a), 'XYZ'), mat_idx=1, bevel_w=0.014, bevel_segs=2)
            for z_off in (-c_h * 0.34, c_h * 0.34):
                r_pos = Vector((ca * (c_rad + c_thick * 1.15), sa * (c_rad + c_thick * 1.15), cz + z_off))
                add_forged_rivet(bm, r_pos, Vector((ca, sa, 0.0)), radius=0.026, height=0.024, mat_idx=1)

    # ── 5. SMOOTH 16-SEGMENT BEZIER GOTHIC LIGHTNING-ARRESTOR HORNS + TESLA COIL RINGS (Slot 1) ──
    for k in range(6):
        a = k * (math.pi / 3.0)
        ca, sa = math.cos(a), math.sin(a)
        is_major = (k % 2 == 0) if variant == 1 else (k % 2 == 1)
        if is_major:
            p0 = Vector((ca * 0.38, sa * 0.38, 3.45))
            p1 = Vector((ca * 0.72, sa * 0.72, 3.92))
            p2 = Vector((ca * 0.68, sa * 0.68, 4.46))
            p3 = Vector((ca * 0.22, sa * 0.22, 4.92))
            path = eval_cubic_bezier(p0, p1, p2, p3, steps=16)
            radii = []
            for i in range(len(path)):
                u = i / float(len(path) - 1)
                taper = (1.0 - u * 0.88) ** 0.85
                radii.append((0.088 * taper, 0.056 * taper))
            add_curved_prong(bm, path, radii, mat_idx=1)
            # 3 sleek stepped forged Tesla coil insulator collars along each sweeping horn
            for p_idx in (5, 9, 12):
                pt = path[p_idx]
                tang = (path[p_idx + 1] - path[p_idx - 1]).normalized()
                u = p_idx / float(len(path) - 1)
                add_forged_rivet(bm, pt - tang * 0.024, tang, radius=0.105 * (1.0 - u * 0.42), height=0.048, mat_idx=1)
        else:
            p0 = Vector((ca * 0.39, sa * 0.39, 3.47))
            p1 = Vector((ca * 0.60, sa * 0.60, 3.84))
            p2 = Vector((ca * 0.50, sa * 0.50, 4.22))
            p3 = Vector((ca * 0.28, sa * 0.28, 4.50))
            path = eval_cubic_bezier(p0, p1, p2, p3, steps=12)
            radii = []
            for i in range(len(path)):
                u = i / float(len(path) - 1)
                taper = (1.0 - u * 0.86) ** 0.85
                radii.append((0.064 * taper, 0.044 * taper))
            add_curved_prong(bm, path, radii, mat_idx=1)

    # ── 6. FLUSH RECESSED RUNES / PLASMA CONDUIT BARS + SUSPENDED FACETED THUNDER-QUARTZ HEART (Slot 2) ──
    for k in range(6):
        a = k * (math.pi / 3.0)
        ca, sa = math.cos(a), math.sin(a)
        # Flush recessed glowing plasma conduit ribs nested cleanly inside the 6 corner channels (aligned to dressed marble groove depth!)
        for seg_z, seg_h, seg_r in [(1.50, 0.94, 0.382), (2.80, 0.94, 0.340)]:
            bar_pos = Vector((ca * seg_r, sa * seg_r, seg_z))
            add_beveled_box(bm, bar_pos, (0.040, 0.040, seg_h), Euler((0, 0, a), 'XYZ'), mat_idx=2, bevel_w=0.008, bevel_segs=1)
        # Glowing crystal energy seam joints nestled directly beneath the upper bronze collars
        for jz, jr in [(2.03, 0.398), (3.34, 0.368)]:
            j_pos = Vector((ca * jr, sa * jr, jz))
            add_beveled_box(bm, j_pos, (0.045, 0.14, 0.036), Euler((0, 0, a), 'XYZ'), mat_idx=2, bevel_w=0.006, bevel_segs=1)

    # Hero Floating Faceted Thunder-Quartz Crystal Heart cradled inside the bronze arrestor prongs!
    add_faceted_crystal(bm, Vector((0, 0, 4.26)), radius=0.23, height=0.92, rot_euler=Euler((0, 0, 0.25), 'XYZ'), mat_idx=2, sides=6)
    for s_idx in range(3):
        sa_ang = s_idx * (2.0 * math.pi / 3.0) + variant * 0.55
        s_pos = Vector((math.cos(sa_ang) * 0.17, math.sin(sa_ang) * 0.17, 4.02))
        s_rot = Euler((0.36 * math.sin(sa_ang), -0.36 * math.cos(sa_ang), sa_ang), 'XYZ')
        add_faceted_crystal(bm, s_pos, radius=0.088, height=0.40, rot_euler=s_rot, mat_idx=2, sides=6)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer, col_layer = ensure_layers(bm)
    box_project_uvs(bm, uv_layer, scale=0.62)
    # Apply exact seamless 360-deg cylindrical chased-frieze UVs onto the 3 forged gold collars BEFORE splitting sharp bevel creases!
    for f, u0, u1, v0, v1 in collar_uv_quads:
        if f.is_valid and len(f.loops) == 4:
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)
    # Split only sharp horizontal profile bevel creases (> 28 deg) on collars -> liquid-smooth circular gold specular + crisp chamfer rims!
    collar_face_set = set(f for f in collar_faces_all if f.is_valid)
    sharp_collar_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 2
        and e.link_faces[0] in collar_face_set
        and e.link_faces[1] in collar_face_set
        and e.calc_face_angle(0.0) > math.radians(28.0)
    ]
    if sharp_collar_edges:
        bmesh.ops.split_edges(bm, edges=sharp_collar_edges)
    paint_vertex_colors(bm, col_layer, z_min=-0.65, z_max=4.88)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    for m in mats:
        obj.data.materials.append(m)
    bpy.context.collection.objects.link(obj)
    return obj


def build_hero_crown_ring(name: str, mats):
    """Ornate High-Res Forged Celestial-Gold Astrolabe Ring (96-seg liquid-smooth + continuous chased frieze UVs) + 6 Faceted Quartz Insulator Nodes (Slots 0=Gold, 1=Crystal)."""
    bm = bmesh.new()
    segs = 96
    ring_uv_quads = []
    ring_faces_all = []
    # Profile V mapping (8 profile edges around beveled octagon):
    # p=3 is the main outer vertical face (v=0.00..0.25 = 1 complete chased gold frieze with twin channels, milgrain pearls & diamond filigree!)
    # p=7 is the inner vertical face (v=0.00..0.25 = matching inner chased frieze!)
    # Top/bottom bevels & caps map cleanly into brushed hammered gold borders!
    prof_v_ranges = [
        (0.000, 0.032),  # p=0: bottom-inner 45-deg bevel
        (0.032, 0.145),  # p=1: bottom flat face
        (0.218, 0.250),  # p=2: bottom-outer 45-deg bevel
        (0.000, 0.250),  # p=3: HERO OUTER VERTICAL FACE (full chased frieze!)
        (0.000, 0.032),  # p=4: top-outer 45-deg bevel
        (0.032, 0.145),  # p=5: top flat face
        (0.218, 0.250),  # p=6: top-inner 45-deg bevel
        (0.000, 0.250),  # p=7: HERO INNER VERTICAL FACE (full chased frieze!)
    ]
    # Twin stepped concentric beveled celestial-gold rails (radius 0.86m & 0.72m -> clears 0.45m pylon shaft generously!)
    for r_mid, w_half, h_half, tiles_u in [(0.86, 0.052, 0.068, 4.0), (0.72, 0.036, 0.044, 3.0)]:
        prof = [
            (r_mid - w_half, -h_half * 0.65),
            (r_mid - w_half * 0.65, -h_half),
            (r_mid + w_half * 0.65, -h_half),
            (r_mid + w_half, -h_half * 0.65),
            (r_mid + w_half, h_half * 0.65),
            (r_mid + w_half * 0.65, h_half),
            (r_mid - w_half * 0.65, h_half),
            (r_mid - w_half, h_half * 0.65),
        ]
        # Build ring as swept closed torus-polygon
        v_rings = []
        for k in range(segs):
            a = (2.0 * math.pi * k) / segs
            ca, sa = math.cos(a), math.sin(a)
            # Subtle 6-fold ornamental outward crest (smooth C2 cosine^2 profile -> liquid gold specular!)
            crest = 1.0 + 0.042 * (max(0.0, math.cos(a * 6.0)) ** 2.0)
            v_rings.append([bm.verts.new(Vector((ca * pr * crest, sa * pr * crest, pz))) for pr, pz in prof])
        pn = len(prof)
        for k in range(segs):
            kn = (k + 1) % segs
            u0 = (k / float(segs)) * tiles_u
            u1 = ((k + 1) / float(segs)) * tiles_u
            for p in range(pn):
                pn_next = (p + 1) % pn
                f = bm.faces.new((v_rings[k][p], v_rings[kn][p], v_rings[kn][pn_next], v_rings[k][pn_next]))
                f.material_index = 0
                f.smooth = True
                ring_faces_all.append(f)
                v0, v1 = prof_v_ranges[p]
                ring_uv_quads.append((f, u0, u1, v0, v1))

    # 12 forged radial bridge spokes + 24 hex rivets + 6 horned conductor finials holding faceted crystals
    for k in range(12):
        a = (2.0 * math.pi * k) / 12.0
        ca, sa = math.cos(a), math.sin(a)
        add_beveled_box(bm, Vector((ca * 0.79, sa * 0.79, 0.0)), (0.16, 0.046, 0.064), Euler((0, 0, a), 'XYZ'), mat_idx=0, bevel_w=0.008, bevel_segs=1)
        add_forged_rivet(bm, Vector((ca * 0.86, sa * 0.86, 0.068)), Vector((0, 0, 1)), radius=0.022, height=0.018, mat_idx=0)
        add_forged_rivet(bm, Vector((ca * 0.86, sa * 0.86, -0.068)), Vector((0, 0, -1)), radius=0.022, height=0.018, mat_idx=0)
        if k % 2 == 0:
            # Outer gold horned crest + glowing faceted quartz insulator crystal
            add_beveled_box(bm, Vector((ca * 0.96, sa * 0.96, 0.0)), (0.15, 0.088, 0.14), Euler((0, 0, a), 'XYZ'), mat_idx=0, bevel_w=0.014, bevel_segs=2)
            add_faceted_crystal(bm, Vector((ca * 1.04, sa * 1.04, 0.0)), radius=0.058, height=0.28, rot_euler=Euler((0, 0, a), 'XYZ'), mat_idx=1, sides=6)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer, col_layer = ensure_layers(bm)
    box_project_uvs(bm, uv_layer, scale=0.95)
    # Apply continuous 360-deg cylindrical chased-frieze UVs to both concentric golden rails BEFORE sharp bevel split!
    for f, u0, u1, v0, v1 in ring_uv_quads:
        if f.is_valid and len(f.loops) == 4:
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)
    # Split only sharp profile chamfer creases (> 28 deg) so circular gold rim is 100% liquid-smooth!
    ring_face_set = set(f for f in ring_faces_all if f.is_valid)
    sharp_ring_edges = [
        e for e in bm.edges
        if len(e.link_faces) == 2
        and e.link_faces[0] in ring_face_set
        and e.link_faces[1] in ring_face_set
        and e.calc_face_angle(0.0) > math.radians(28.0)
    ]
    if sharp_ring_edges:
        bmesh.ops.split_edges(bm, edges=sharp_ring_edges)
    for f in bm.faces:
        for loop in f.loops:
            loop[col_layer] = (1.0 if f.material_index == 1 else 0.55, 0.0, 0.12, 0.78)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mats[1])  # Slot 0: ForgedBronze
    obj.data.materials.append(mats[2])  # Slot 1: ThunderCrystal
    bpy.context.collection.objects.link(obj)
    return obj


def build_singularity_core(name: str, mats):
    """High-resolution smooth spherical UV Singularity Core (radius 1.0m, 1,280 tris)."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer, col_layer = ensure_layers(bm)
    for f in bm.faces:
        f.smooth = True
        f.material_index = 0
        for loop in f.loops:
            p = loop.vert.co.normalized()
            u = 0.5 + math.atan2(p.y, p.x) / (2.0 * math.pi)
            v = 0.5 - math.asin(max(-1.0, min(1.0, p.z))) / math.pi
            loop[uv_layer].uv = (u, v)
            loop[col_layer] = (1.0, 0.0, 0.0, 1.0)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mats[2])
    bpy.context.collection.objects.link(obj)
    return obj


def build_hero_rubble(name: str, mats):
    """Sharp angular cleaved volcanic basalt shard slab (~450 tris, never a round potato)."""
    bm = bmesh.new()
    # Fused cluster of 3 sharp bevel-fractured hexagonal basalt splinters
    specs = [
        (Vector((0.0, 0.0, 0.0)), (0.42, 0.24, 0.18), Euler((0.18, -0.25, 0.30), 'XYZ'), 0.032),
        (Vector((0.14, 0.08, 0.06)), (0.28, 0.18, 0.14), Euler((-0.32, 0.40, 1.10), 'XYZ'), 0.022),
        (Vector((-0.12, -0.07, -0.04)), (0.24, 0.20, 0.12), Euler((0.45, 0.22, -0.75), 'XYZ'), 0.020),
    ]
    for pos, sz, rot, bw in specs:
        add_beveled_box(bm, pos, sz, rot, mat_idx=0, bevel_w=bw, bevel_segs=2)
    for v in bm.verts:
        n_val = noise.noise(v.co * 7.5 + Vector((4.1, 2.3, 9.7))) * 0.042
        v.co += v.co.normalized() * n_val

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer, col_layer = ensure_layers(bm)
    box_project_uvs(bm, uv_layer, scale=1.4)
    for f in bm.faces:
        f.smooth = False
        f.material_index = 0
        for loop in f.loops:
            loop[col_layer] = (0.18, 0.45, 0.20, 0.40)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mats[0])
    bpy.context.collection.objects.link(obj)
    return obj


def export_fbx(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out = OUT_DIR / f"{obj.name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        bake_space_transform=False,
        object_types={"MESH"},
        add_leaf_bones=False,
        path_mode="AUTO",
    )
    tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
    print(f"TJ_R2_FBX_EXPORTED {obj.name} tris={tris} mats={len(obj.data.materials)} -> {out}")
    return {"name": obj.name, "tris": tris, "materials": [m.name for m in obj.data.materials], "fbx": str(out)}


def render_studio_preview(p1, p2, crown, debris):
    """Render a clean Workbench studio beauty shot to inspect geometry silhouettes & craftsmanship."""
    # Stage side-by-side cleanly for inspection (after FBX export!)
    p1.location = (-1.65, 0.0, 0.0)
    p2.location = (0.45, 0.0, 0.0)
    crown.location = (2.45, 0.0, 2.35)
    crown.rotation_euler = Euler((0.42, 0.18, 0.35), 'XYZ')
    debris.location = (2.45, 0.0, 0.65)
    debris.scale = (1.8, 1.8, 1.8)

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 48.0
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = (0.55, -11.6, 2.75)
    direction = Vector((0.35, 0.0, 2.35)) - cam.location
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.camera = cam

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.cavity_ridge_factor = 1.6
    scene.display.shading.cavity_valley_factor = 1.8
    scene.world = bpy.data.worlds.new("DarkStudio")
    scene.world.color = (0.045, 0.055, 0.085)
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 960
    scene.render.filepath = str(REVIEW_DIR / "pylon_r2_beauty_review.png")
    bpy.ops.render.render(write_still=True)

    # Close-up hero shot of Pylon 1 finial & collar detail
    cam.location = (-0.25, -3.7, 4.15)
    direction = Vector((-1.65, 0.0, 4.05)) - cam.location
    cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 960
    scene.render.filepath = str(REVIEW_DIR / "pylon_r2_finial_closeup.png")
    bpy.ops.render.render(write_still=True)
    print("TJ_R2_PREVIEW_RENDERED", REVIEW_DIR)


def main():
    clear_scene()
    mats = make_preview_materials()

    p1 = build_hero_pylon("SM_TJ_PrisonPylon_01", 1, mats)
    p2 = build_hero_pylon("SM_TJ_PrisonPylon_02", 2, mats)
    crown = build_hero_crown_ring("SM_TJ_PylonCrownRing", mats)
    core = build_singularity_core("SM_TJ_SingularityCore", mats)
    debris = build_hero_rubble("SM_TJ_RubbleDebris", mats)

    # Export each mesh at exact world origin (0,0,0) BEFORE staging the preview render!
    summary = [export_fbx(o) for o in (p1, p2, crown, core, debris)]
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_DIR / "TJ_PrisonV2_HeroMeshes.blend"))
    (OUT_DIR / "geometry.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Hide core so beauty shot showcases both hero pylons, crown ring, and cleaved basalt debris
    core.hide_render = True
    render_studio_preview(p1, p2, crown, debris)
    print("TJ_R2_ALL_MESHES_DONE")


if __name__ == "__main__":
    main()
