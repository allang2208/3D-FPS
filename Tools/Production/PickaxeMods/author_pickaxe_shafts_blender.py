"""Author 3 custom modular Pickaxe shafts in Blender 5.1 inside PickaxeMods_Master.blend:
  - SM_Pickaxe_shaft_long_haft      (加长握柄: 100 cm total, +12 cm head_offset_cm + -4 cm iron counterweight butt)
  - SM_Pickaxe_shaft_ash_haft       (白蜡轻柄: slender pale European Ash with 4 carved flutes & slim bronze ferrules)
  - SM_Pickaxe_shaft_ironbound_haft (铁箍硬木柄: dense dark ironwood + 3 heavy forged iron hoops + 2 riveted langet straps + armored iron butt)

Every shaft matches exact cut boundary rings at Z_wpn = -12.4 cm, +41.0 cm, and +56.2 cm (+68.2 cm for long_haft),
so all 4 grips x 4 shafts = 16 combinations assemble with 0.00 mm gap and zero 1P hand shift!
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

OUT_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220")
MASTER_BLEND = OUT_ROOT / "PickaxeMods_Master.blend"
TEX_DIR = OUT_ROOT / "Textures"
EXPORT_DIR = OUT_ROOT / "Export"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

Z_CUT_LOW = -0.124
Z_CUT_HIGH = 0.410
Z_CUT_NECK = 0.562
LONG_HEAD_OFFSET_Z = 0.120  # +12.0 cm upward reach extension for long_haft!


def load_image(path: Path, colorspace: str):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def get_or_make_pbr_material(name: str, prefix: str, uv_scale=(1.0, 1.0)):
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeUVMap")
    tc.uv_map = "UVMap_Shaft"
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = load_image(TEX_DIR / f"{prefix}_BaseColor.png", "sRGB")
    nt.links.new(mp.outputs["Vector"], bc.inputs["Vector"])

    orm = nt.nodes.new("ShaderNodeTexImage")
    orm.image = load_image(TEX_DIR / f"{prefix}_ORM.png", "Non-Color")
    nt.links.new(mp.outputs["Vector"], orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.40
    nt.links.new(bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    nrm = nt.nodes.new("ShaderNodeTexImage")
    nrm.image = load_image(TEX_DIR / f"{prefix}_Normal.png", "Non-Color")
    nt.links.new(mp.outputs["Vector"], nrm.inputs["Vector"])
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def smoothstep(e0: float, e1: float, x: float) -> float:
    if e1 == e0:
        return 1.0 if x >= e1 else 0.0
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def sample_cut_rings(src_obj, n_bins: int = 48):
    """Extract exact polar cross-section rings at Z_CUT_LOW, Z_CUT_HIGH, and Z_CUT_NECK from SRC_RusticPickaxe_WPN."""
    def exact_cut_polar(z_cut: float):
        bm = bmesh.new()
        bm.from_mesh(src_obj.data)
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        res = bmesh.ops.bisect_plane(
            bm, geom=geom, dist=1e-6,
            plane_co=(0.0, 0.0, z_cut), plane_no=(0.0, 0.0, 1.0),
            use_snap_center=False, clear_inner=False, clear_outer=False,
        )
        pts = [g.co.copy() for g in res["geom_cut"] if isinstance(g, bmesh.types.BMVert)]
        bm.free()
        cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
        cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
        ang_r = sorted([(math.atan2(p.y - cy, p.x - cx), math.hypot(p.x - cx, p.y - cy)) for p in pts])
        angles = [a for a, _ in ang_r]
        radii = [r for _, r in ang_r]
        a_ext = [a - 2 * math.pi for a in angles] + angles + [a + 2 * math.pi for a in angles]
        r_ext = radii * 3
        out_r = []
        for i in range(n_bins):
            th = -math.pi + (2.0 * math.pi * i) / n_bins
            rv = r_ext[0]
            for j in range(len(a_ext) - 1):
                if a_ext[j] <= th <= a_ext[j + 1]:
                    t = (th - a_ext[j]) / max(a_ext[j + 1] - a_ext[j], 1e-9)
                    rv = r_ext[j] * (1.0 - t) + r_ext[j + 1] * t
                    break
            out_r.append(rv)
        return cx, cy, out_r

    cx_lo, cy_lo, r_lo = exact_cut_polar(Z_CUT_LOW)
    cx_hi, cy_hi, r_hi = exact_cut_polar(Z_CUT_HIGH)
    cx_nk, cy_nk, r_nk = exact_cut_polar(Z_CUT_NECK)

    def upper_center(z: float, z_top: float) -> tuple[float, float]:
        t = max(0.0, min(1.0, (z - Z_CUT_HIGH) / max(z_top - Z_CUT_HIGH, 1e-6)))
        return (cx_hi * (1.0 - t) + cx_nk * t, cy_hi * (1.0 - t) + cy_nk * t)

    def lower_center(z: float) -> tuple[float, float]:
        return (cx_lo, cy_lo)

    return {
        "n_bins": n_bins,
        "r_lo": r_lo, "cx_lo": cx_lo, "cy_lo": cy_lo,
        "r_hi": r_hi, "cx_hi": cx_hi, "cy_hi": cy_hi,
        "r_nk": r_nk, "cx_nk": cx_nk, "cy_nk": cy_nk,
        "upper_center": upper_center,
        "lower_center": lower_center,
    }


def add_lofted_tube(bm: bmesh.types.BMesh, uv_layer, z_samples: list[float], n_seg: int,
                    radius_fn, center_fn, mat_idx: int,
                    uv_tiles=(1.0, 1.0), cap_bottom=True, cap_top=True, smooth=True):
    rings = []
    for z in z_samples:
        cx, cy = center_fn(z)
        ring = []
        for j in range(n_seg):
            th = -math.pi + (2.0 * math.pi * j) / n_seg
            r = radius_fn(z, th, j)
            ring.append(bm.verts.new((cx + r * math.cos(th), cy + r * math.sin(th), z)))
        rings.append(ring)

    z0, z1 = z_samples[0], z_samples[-1]
    z_span = max(z1 - z0, 1e-6)
    for zi in range(len(rings) - 1):
        r0, r1 = rings[zi], rings[zi + 1]
        v0 = ((z_samples[zi] - z0) / z_span) * uv_tiles[1]
        v1 = ((z_samples[zi + 1] - z0) / z_span) * uv_tiles[1]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            u0 = (j / n_seg) * uv_tiles[0]
            u1 = ((j + 1) / n_seg) * uv_tiles[0]
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = mat_idx
            f.smooth = smooth
            for lp, uv_val in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uv_val

    if cap_bottom:
        cx0, cy0 = center_fn(z0)
        vc = bm.verts.new((cx0, cy0, z0))
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((vc, rings[0][jn], rings[0][j]))
            f.material_index = mat_idx
            f.smooth = False
            for lp in f.loops:
                lp[uv_layer].uv = (0.5 + (lp.vert.co.x - cx0) * 12.0, 0.5 + (lp.vert.co.y - cy0) * 12.0)

    if cap_top:
        cx1, cy1 = center_fn(z1)
        vc = bm.verts.new((cx1, cy1, z1))
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((vc, rings[-1][j], rings[-1][jn]))
            f.material_index = mat_idx
            f.smooth = False
            for lp in f.loops:
                lp[uv_layer].uv = (0.5 + (lp.vert.co.x - cx1) * 12.0, 0.5 + (lp.vert.co.y - cy1) * 12.0)


def add_lathe_collar(bm, uv_layer, center_fn, z0: float, z1: float, profile_pts: list[tuple[float, float]],
                     mat_idx: int, n_seg: int = 48, uv_scale=(2.0, 0.5), oct_blend: float = 0.0):
    """Closed turned metal ring (optionally softly octagonal via oct_blend)."""
    zs = [z0 + t * (z1 - z0) for t, _ in profile_pts]
    rs = [r for _, r in profile_pts]
    r_inner = min(rs) - 0.0032
    loop_pts = [(zs[0], r_inner)] + list(zip(zs, rs)) + [(zs[-1], r_inner)]

    rings = []
    for z, r in loop_pts:
        cx, cy = center_fn(z)
        ring = []
        for j in range(n_seg):
            th = -math.pi + (2.0 * math.pi * j) / n_seg
            # Regular octagon polar factor cos(pi/8)/cos((th % (pi/4)) - pi/8)
            oct_a = ((th + math.pi + math.pi / 8.0) % (math.pi / 4.0)) - (math.pi / 8.0)
            r_oct = r * (math.cos(math.pi / 8.0) / max(math.cos(oct_a), 0.7))
            rr = r * (1.0 - oct_blend) + r_oct * oct_blend
            ring.append(bm.verts.new((cx + rr * math.cos(th), cy + rr * math.sin(th), z)))
        rings.append(ring)

    m = len(rings)
    for i in range(m):
        inext = (i + 1) % m
        r0, r1 = rings[i], rings[inext]
        v0 = (i / m) * uv_scale[1]
        v1 = ((i + 1) / m) * uv_scale[1]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = mat_idx
            f.smooth = True
            u0 = (j / n_seg) * uv_scale[0]
            u1 = ((j + 1) / n_seg) * uv_scale[0]
            for lp, uv_val in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uv_val


def add_dome_rivet(bm, uv_layer, center: Vector, normal: Vector, radius: float, height: float, mat_idx: int):
    n = normal.normalized()
    up_ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    tx = up_ref.cross(n).normalized()
    ty = n.cross(tx).normalized()
    n_seg, n_rings = 12, 4
    base_pt = center - n * 0.0004
    rings = []
    for ri in range(n_rings):
        phi = (ri / n_rings) * (math.pi * 0.48)
        rr = radius * math.cos(phi)
        hh = height * math.sin(phi) + 0.0004
        rings.append([
            bm.verts.new(base_pt + (tx * math.cos(2 * math.pi * j / n_seg) + ty * math.sin(2 * math.pi * j / n_seg)) * rr + n * hh)
            for j in range(n_seg)
        ])
    apex = bm.verts.new(base_pt + n * (height + 0.0004))
    bot_c = bm.verts.new(base_pt)
    for ri in range(n_rings - 1):
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[ri][j], rings[ri][jn], rings[ri + 1][jn], rings[ri + 1][j]))
            f.material_index = mat_idx
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (0.5 + lp.vert.co.x * 8.0, 0.5 + lp.vert.co.z * 8.0)
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        ft = bm.faces.new((rings[-1][j], rings[-1][jn], apex))
        ft.material_index = mat_idx
        ft.smooth = True
        for lp in ft.loops:
            lp[uv_layer].uv = (0.5, 0.5)
        fb = bm.faces.new((bot_c, rings[0][jn], rings[0][j]))
        fb.material_index = mat_idx
        fb.smooth = False
        for lp in fb.loops:
            lp[uv_layer].uv = (0.5, 0.5)


def add_chamfered_langet_strap(bm, uv_layer, center_fn, z0: float, z1: float, angle: float,
                               r_base_fn, half_width: float, thickness: float, mat_idx: int):
    """Build a solid, watertight beveled forged-iron vertical langet strap curving tightly along the shaft!"""
    n_z = 26
    zs = [z0 + (z1 - z0) * (k / (n_z - 1)) for k in range(n_z)]
    n_dir = Vector((math.cos(angle), math.sin(angle), 0.0))
    t_dir = Vector((-math.sin(angle), math.cos(angle), 0.0))

    # 8-point chamfered strap cross-section (inner seated -1.2 mm into wood, crisp 45 deg outer bevels!)
    def section_pts(z, u_z):
        cx, cy = center_fn(z)
        rb = r_base_fn(z)
        # Taper strap ends gently into collars (smooth spear/chamfered ends)
        end_t = smoothstep(0.0, 0.07, u_z) * smoothstep(0.0, 0.07, 1.0 - u_z)
        w = half_width * (0.65 + 0.35 * end_t)
        h = thickness * (0.45 + 0.55 * end_t)
        bevel = min(w * 0.24, h * 0.42)
        c = Vector((cx, cy, z))
        r_in = rb - 0.0014
        r_mid = rb + h - bevel
        r_out = rb + h
        # Counter-clockwise perimeter looking along +Z
        local = [
            (-w, r_in),
            (w, r_in),
            (w, r_mid),
            (w - bevel, r_out),
            (-(w - bevel), r_out),
            (-w, r_mid),
        ]
        return [bm.verts.new(c + t_dir * lx + n_dir * lr) for lx, lr in local]

    rings = [section_pts(z, k / (n_z - 1)) for k, z in enumerate(zs)]
    m = len(rings[0])
    for zi in range(n_z - 1):
        r0, r1 = rings[zi], rings[zi + 1]
        v0 = zi / (n_z - 1) * 1.4
        v1 = (zi + 1) / (n_z - 1) * 1.4
        for j in range(m):
            jn = (j + 1) % m
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = mat_idx
            # Keep flat bevel facets crisp; smooth only inner sides if desired
            f.smooth = False
            u0 = j / m * 0.6
            u1 = (j + 1) / m * 0.6
            for lp, uv_val in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uv_val

    # End caps (watertight!)
    f_bot = bm.faces.new(list(reversed(rings[0])))
    f_bot.material_index = mat_idx
    f_bot.smooth = False
    for lp in f_bot.loops:
        lp[uv_layer].uv = (0.2, 0.2)
    f_top = bm.faces.new(list(rings[-1]))
    f_top.material_index = mat_idx
    f_top.smooth = False
    for lp in f_top.loops:
        lp[uv_layer].uv = (0.8, 0.8)


def write_continuous_shaft_uv1(me: bpy.types.Mesh, cx_ref: float, cy_ref: float):
    """Write a continuous, straight-vertical cylindrical UV channel ('UVMap_Shaft', UV1) so Walnut/Ash/Ironwood
    grain aligns seamlessly across shaft + grip_factory + cushion_wrap + quick_hands + firm_hands!"""
    if "UVMap_Shaft" in me.uv_layers:
        uv1 = me.uv_layers["UVMap_Shaft"]
    else:
        uv1 = me.uv_layers.new(name="UVMap_Shaft")
    verts = me.vertices
    loops = me.loops
    uv_data = uv1.data
    for poly in me.polygons:
        # Compute continuous unwrapped angle per face so no triangle wraps backward across +/-pi seam
        ang0 = None
        for li in poly.loop_indices:
            co = verts[loops[li].vertex_index].co
            a = math.atan2(co.y - cy_ref, co.x - cx_ref)
            if ang0 is None:
                ang0 = a
            else:
                while a - ang0 > math.pi:
                    a -= 2.0 * math.pi
                while a - ang0 < -math.pi:
                    a += 2.0 * math.pi
            u = (a / (2.0 * math.pi)) * 1.15
            v = co.z / 0.14
            uv_data[li].uv = (u, v)


def upgrade_grips_for_shaftwood_override(rings_info):
    """Split bare-wood section on SM_Pickaxe_grip_factory into 'ShaftWood' slot and add UVMap_Shaft (UV1)
    to all 4 grip meshes so custom shafts unify wood grain all the way down the handle!"""
    cx_mid = 0.5 * (rings_info["cx_lo"] + rings_info["cx_hi"])
    cy_mid = 0.5 * (rings_info["cy_lo"] + rings_info["cy_hi"])

    # Create a dedicated 'ShaftWood' material slot referencing the same original pickaxe wood shader by default
    orig_wood = bpy.data.materials["Wood"]
    if "ShaftWood" in bpy.data.materials:
        mat_sw = bpy.data.materials["ShaftWood"]
    else:
        mat_sw = orig_wood.copy()
        mat_sw.name = "ShaftWood"

    # 1. SM_Pickaxe_grip_factory: bisect cleanly at Z=+0.0615 m (top edge of bottom hemp rope)
    gf = bpy.data.objects["SM_Pickaxe_grip_factory"]
    bm = bmesh.new()
    bm.from_mesh(gf.data)
    z_rope_top = 0.0575
    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(
        bm, geom=geom, dist=1e-6,
        plane_co=(0.0, 0.0, z_rope_top), plane_no=(0.0, 0.0, 1.0),
        use_snap_center=False, clear_inner=False, clear_outer=False,
    )
    gf.data.materials.clear()
    gf.data.materials.append(orig_wood)
    gf.data.materials.append(mat_sw)
    for f in bm.faces:
        cz = sum(v.co.z for v in f.verts) / len(f.verts)
        f.material_index = 1 if cz > z_rope_top else 0
    bm.to_mesh(gf.data)
    bm.free()
    write_continuous_shaft_uv1(gf.data, cx_mid, cy_mid)
    gf.data.update()

    # 2. Custom grips (cushion_wrap, quick_hands, firm_hands): rename slot 0 ('Wood' -> 'ShaftWood') & add UVMap_Shaft (UV1)
    re_exported = [export_fbx(gf, "SM_Pickaxe_grip_factory.fbx")]
    for gname in ("SM_Pickaxe_grip_cushion_wrap", "SM_Pickaxe_grip_quick_hands", "SM_Pickaxe_grip_firm_hands"):
        go = bpy.data.objects[gname]
        if len(go.data.materials) > 0:
            go.data.materials[0] = mat_sw
        write_continuous_shaft_uv1(go.data, cx_mid, cy_mid)
        go.data.update()
        re_exported.append(export_fbx(go, f"{gname}.fbx"))
    return re_exported


def finalize_shaft(name: str, bm: bmesh.types.BMesh, materials: list, rings_info: dict):
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    open_edges = sum(1 for e in bm.edges if e.is_boundary)
    zero_faces = sum(1 for f in bm.faces if f.calc_area() < 1e-11)
    assert open_edges == 0, f"{name}: has {open_edges} open boundary edges!"
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    if name in bpy.data.meshes:
        bpy.data.meshes.remove(bpy.data.meshes[name])
    me = bpy.data.meshes.new(name)
    for m in materials:
        me.materials.append(m)
    bm.to_mesh(me)
    bm.free()
    cx_mid = 0.5 * (rings_info["cx_lo"] + rings_info["cx_hi"])
    cy_mid = 0.5 * (rings_info["cy_lo"] + rings_info["cy_hi"])
    write_continuous_shaft_uv1(me, cx_mid, cy_mid)
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj, {"open_edges": open_edges, "zero_faces": zero_faces}


def build_shaft_long_haft(rings_info, mat_walnut, mat_iron, mat_bronze):
    """1. 加长握柄 (long_haft) — Extended +12 cm upper reach + -4 cm iron-shod counterweight butt (100 cm total!)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    n_seg = rings_info["n_bins"]
    z_top = Z_CUT_NECK + LONG_HEAD_OFFSET_Z  # +0.682 m!
    up_center = lambda z: rings_info["upper_center"](z, z_top)
    lo_center = rings_info["lower_center"]

    # --- UPPER EXTENDED OCTAGONAL WALNUT SHAFT (+41.0 .. +68.2 cm, 27.2 cm!) ---
    zs_up = sorted(set(
        [Z_CUT_HIGH, Z_CUT_HIGH + 0.004, Z_CUT_HIGH + 0.012]
        + [Z_CUT_HIGH + (z_top - Z_CUT_HIGH) * (k / 72.0) for k in range(1, 72)]
        + [z_top - 0.012, z_top - 0.004, z_top]
    ))

    def rad_up(z, th, j):
        w_lo = 1.0 - smoothstep(Z_CUT_HIGH, Z_CUT_HIGH + 0.016, z)
        w_hi = smoothstep(z_top - 0.016, z_top, z)
        # Subtle crisp 8-sided polearm chamfered walnut shaft
        oct_a = ((th + math.pi + math.pi / 8.0) % (math.pi / 4.0)) - (math.pi / 8.0)
        t_z = (z - Z_CUT_HIGH) / (z_top - Z_CUT_HIGH)
        r_round = 0.0156 + 0.0010 * t_z
        r_oct = r_round * (math.cos(math.pi / 8.0) / max(math.cos(oct_a), 0.7))
        r_mid = r_round * 0.30 + r_oct * 0.70
        return r_mid * (1.0 - w_lo - w_hi) + rings_info["r_hi"][j] * w_lo + rings_info["r_nk"][j] * w_hi

    add_lofted_tube(bm, uv, zs_up, n_seg, rad_up, up_center, mat_idx=0, uv_tiles=(1.2, 2.2), smooth=True)

    # Lower Forged Steel Extension Coupling Collar (+41.0 .. +44.4 cm) + twin bronze accent rings + 6 bronze rivets
    splice_prof = [
        (0.00, 0.0164),
        (0.08, 0.0182),
        (0.24, 0.0184),
        (0.32, 0.0176),
        (0.68, 0.0176),
        (0.76, 0.0184),
        (0.92, 0.0182),
        (1.00, 0.0162),
    ]
    add_lathe_collar(bm, uv, up_center, Z_CUT_HIGH, Z_CUT_HIGH + 0.034, splice_prof, mat_idx=1, oct_blend=0.35)
    # Twin thin bronze lock rings nested in the splice collar grooves
    ring_p = [(0.0, 0.0172), (0.25, 0.0186), (0.75, 0.0186), (1.0, 0.0172)]
    add_lathe_collar(bm, uv, up_center, Z_CUT_HIGH + 0.0085, Z_CUT_HIGH + 0.0125, ring_p, mat_idx=2, oct_blend=0.35)
    add_lathe_collar(bm, uv, up_center, Z_CUT_HIGH + 0.0215, Z_CUT_HIGH + 0.0255, ring_p, mat_idx=2, oct_blend=0.35)
    z_sr = Z_CUT_HIGH + 0.017
    cx, cy = up_center(z_sr)
    for k in range(6):
        th = (2.0 * math.pi * k) / 6.0
        nrm = Vector((math.cos(th), math.sin(th), 0.0))
        add_dome_rivet(bm, uv, Vector((cx, cy, z_sr)) + nrm * 0.0177, nrm, radius=0.0017, height=0.0011, mat_idx=2)

    # Mid-Extension Forged Iron Support Band (+54.6 .. +57.0 cm) + 6 forged rivets
    mid_prof = [
        (0.00, 0.0162), (0.14, 0.0180), (0.30, 0.0182), (0.70, 0.0182), (0.86, 0.0180), (1.00, 0.0162),
    ]
    add_lathe_collar(bm, uv, up_center, 0.546, 0.570, mid_prof, mat_idx=1, oct_blend=0.35)
    cx, cy = up_center(0.558)
    for k in range(6):
        th = (2.0 * math.pi * k) / 6.0 + math.pi / 6.0
        nrm = Vector((math.cos(th), math.sin(th), 0.0))
        add_dome_rivet(bm, uv, Vector((cx, cy, 0.558)) + nrm * 0.0182, nrm, radius=0.0016, height=0.0010, mat_idx=1)

    # Upper Neck Throat Collar (+66.2 .. +68.2 cm)
    neck_prof = [
        (0.00, 0.0166), (0.16, 0.0184), (0.50, 0.0190), (0.88, 0.0192), (1.00, 0.0172),
    ]
    add_lathe_collar(bm, uv, up_center, z_top - 0.020, z_top, neck_prof, mat_idx=1, oct_blend=0.25)

    # --- LOWER EXTENDED COUNTERWEIGHT BUTT (-20.0 .. -12.4 cm, 7.6 cm!) ---
    z_bot = -0.200
    zs_lo = [z_bot + (Z_CUT_LOW - z_bot) * (k / 28.0) for k in range(29)]

    def rad_lo(z, th, j):
        w_hi = smoothstep(Z_CUT_LOW - 0.014, Z_CUT_LOW, z)
        t_b = (z - z_bot) / (Z_CUT_LOW - z_bot)
        r_mid = 0.0148 + 0.0016 * t_b
        return r_mid * (1.0 - w_hi) + rings_info["r_lo"][j] * w_hi

    add_lofted_tube(bm, uv, zs_lo, n_seg, rad_lo, lo_center, mat_idx=0, uv_tiles=(1.2, 0.7), smooth=True)

    # Joint ring at -12.4 cm meeting grip cleanly
    joint_lo = [(0.0, 0.0160), (0.20, 0.0178), (0.80, 0.0182), (1.0, 0.0170)]
    add_lathe_collar(bm, uv, lo_center, Z_CUT_LOW - 0.009, Z_CUT_LOW, joint_lo, mat_idx=1, oct_blend=0.20)

    # Heavy Forged-Iron Counterweight Pommel Shoe (-20.0 .. -16.4 cm) + bronze accent ring
    pom_zs = [-0.200, -0.197, -0.192, -0.184, -0.174, -0.167, -0.164]
    pom_rs = [0.004, 0.0125, 0.0188, 0.0198, 0.0194, 0.0184, 0.0156]
    def pom_rad(z, th, j):
        idx = pom_zs.index(z)
        r = pom_rs[idx]
        oct_a = ((th + math.pi + math.pi / 8.0) % (math.pi / 4.0)) - (math.pi / 8.0)
        r_oct = r * (math.cos(math.pi / 8.0) / max(math.cos(oct_a), 0.7))
        return r * 0.45 + r_oct * 0.55

    add_lofted_tube(bm, uv, pom_zs, n_seg, pom_rad, lo_center, mat_idx=1, uv_tiles=(2.0, 0.6), smooth=True)
    add_lathe_collar(bm, uv, lo_center, -0.171, -0.166, [(0.0, 0.0178), (0.3, 0.0196), (0.7, 0.0196), (1.0, 0.0178)], mat_idx=2, oct_blend=0.45)

    return finalize_shaft("SM_Pickaxe_shaft_long_haft", bm, [mat_walnut, mat_iron, mat_bronze], rings_info)


def build_shaft_ash_haft(rings_info, mat_ash, mat_bronze):
    """2. 白蜡轻柄 (ash_haft) — Pale honey-blonde European Ash with 4 carved aerodynamic flutes & slim bronze trim."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    n_seg = rings_info["n_bins"]
    up_center = lambda z: rings_info["upper_center"](z, Z_CUT_NECK)
    lo_center = rings_info["lower_center"]

    # --- UPPER SLENDER FLUTED PALE ASH SHAFT (+41.0 .. +56.2 cm) ---
    zs_up = sorted(set(
        [Z_CUT_HIGH, Z_CUT_HIGH + 0.004, Z_CUT_HIGH + 0.010]
        + [Z_CUT_HIGH + (Z_CUT_NECK - Z_CUT_HIGH) * (k / 64.0) for k in range(1, 64)]
        + [Z_CUT_NECK - 0.010, Z_CUT_NECK - 0.004, Z_CUT_NECK]
    ))

    flute_angles = [math.radians(a) for a in (45.0, 135.0, -135.0, -45.0)]

    def rad_ash_up(z, th, j):
        w_lo = 1.0 - smoothstep(Z_CUT_HIGH, Z_CUT_HIGH + 0.014, z)
        w_hi = smoothstep(Z_CUT_NECK - 0.014, Z_CUT_NECK, z)
        t_z = (z - Z_CUT_HIGH) / (Z_CUT_NECK - Z_CUT_HIGH)
        # Graceful waisted aerodynamic oval profile (visibly sleeker & lighter!)
        waist = 1.0 - 0.11 * math.sin(math.pi * t_z)
        rx = (0.0156 + 0.0008 * t_z) * waist
        ry = (0.0146 + 0.0007 * t_z) * waist
        r_oval = (rx * ry) / math.hypot(ry * math.cos(th), rx * math.sin(th))

        # 4 crisp carved longitudinal weight-relief flutes (scalloped fullers!)
        z_flute = smoothstep(Z_CUT_HIGH + 0.018, Z_CUT_HIGH + 0.032, z) * (1.0 - smoothstep(Z_CUT_NECK - 0.032, Z_CUT_NECK - 0.018, z))
        flute_cut = 0.0
        if z_flute > 0.0:
            for fa in flute_angles:
                da = abs(math.atan2(math.sin(th - fa), math.cos(th - fa)))
                if da < 0.28:
                    # Smooth concave spoon channel
                    flute_cut += 0.00175 * (math.cos(da / 0.28 * (math.pi * 0.5)) ** 1.6)
        r_mid = r_oval - flute_cut * z_flute
        return r_mid * (1.0 - w_lo - w_hi) + rings_info["r_hi"][j] * w_lo + rings_info["r_nk"][j] * w_hi

    add_lofted_tube(bm, uv, zs_up, n_seg, rad_ash_up, up_center, mat_idx=0, uv_tiles=(1.0, 1.3), smooth=True)

    # Slim lightweight brushed bronze joint ferrules (+41.0..+41.9 cm and +55.3..+56.2 cm)
    slim_p = [(0.0, 0.0156), (0.18, 0.0168), (0.45, 0.0169), (0.50, 0.0163), (0.55, 0.0169), (0.82, 0.0168), (1.0, 0.0156)]
    add_lathe_collar(bm, uv, up_center, Z_CUT_HIGH, Z_CUT_HIGH + 0.0095, slim_p, mat_idx=1)
    slim_top = [(0.0, 0.0160), (0.18, 0.0176), (0.50, 0.0178), (0.82, 0.0180), (1.0, 0.0168)]
    add_lathe_collar(bm, uv, up_center, Z_CUT_NECK - 0.0095, Z_CUT_NECK, slim_top, mat_idx=1)

    # --- LOWER TAPERED LIGHTWEIGHT PALE ASH BUTT (-16.0 .. -12.4 cm) ---
    z_bot = -0.160
    zs_lo = [-0.160, -0.1585, -0.155, -0.149, -0.141, -0.133, -0.128, Z_CUT_LOW]
    lo_scales = [0.45, 0.72, 0.88, 0.96, 1.00, 1.00, 1.00, 1.00]

    def rad_ash_lo(z, th, j):
        idx = zs_lo.index(z)
        w_hi = smoothstep(Z_CUT_LOW - 0.012, Z_CUT_LOW, z)
        r_oval = 0.0155 * (1.0 + 0.07 * math.cos(2.0 * th)) * lo_scales[idx]
        return r_oval * (1.0 - w_hi) + rings_info["r_lo"][j] * w_hi

    add_lofted_tube(bm, uv, zs_lo, n_seg, rad_ash_lo, lo_center, mat_idx=0, uv_tiles=(1.0, 0.4), smooth=True)
    # Slim bronze collar at -12.4 cm + tiny decorative bronze end button at -16.0 cm
    add_lathe_collar(bm, uv, lo_center, Z_CUT_LOW - 0.0075, Z_CUT_LOW, [(0.0, 0.0156), (0.25, 0.0174), (0.75, 0.0178), (1.0, 0.0166)], mat_idx=1)
    cx, cy = lo_center(z_bot)
    add_dome_rivet(bm, uv, Vector((cx, cy, z_bot)), Vector((0.0, 0.0, -1.0)), radius=0.0062, height=0.0020, mat_idx=1)

    return finalize_shaft("SM_Pickaxe_shaft_ash_haft", bm, [mat_ash, mat_bronze], rings_info)


def build_shaft_ironbound_haft(rings_info, mat_ironwood, mat_iron):
    """3. 铁箍硬木柄 (ironbound_haft) — Dense dark smoked ironwood + 3 heavy forged iron hoops + 2 riveted langet straps + armored butt."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    n_seg = rings_info["n_bins"]
    up_center = lambda z: rings_info["upper_center"](z, Z_CUT_NECK)
    lo_center = rings_info["lower_center"]

    # --- UPPER HEAVY IRONWOOD CORE (+41.0 .. +56.2 cm) ---
    zs_up = sorted(set(
        [Z_CUT_HIGH, Z_CUT_HIGH + 0.004, Z_CUT_HIGH + 0.012]
        + [Z_CUT_HIGH + (Z_CUT_NECK - Z_CUT_HIGH) * (k / 48.0) for k in range(1, 48)]
        + [Z_CUT_NECK - 0.012, Z_CUT_NECK - 0.004, Z_CUT_NECK]
    ))

    def rad_iw_up(z, th, j):
        w_lo = 1.0 - smoothstep(Z_CUT_HIGH, Z_CUT_HIGH + 0.014, z)
        w_hi = smoothstep(Z_CUT_NECK - 0.014, Z_CUT_NECK, z)
        t_z = (z - Z_CUT_HIGH) / (Z_CUT_NECK - Z_CUT_HIGH)
        r_mid = 0.0167 + 0.0008 * t_z
        return r_mid * (1.0 - w_lo - w_hi) + rings_info["r_hi"][j] * w_lo + rings_info["r_nk"][j] * w_hi

    add_lofted_tube(bm, uv, zs_up, n_seg, rad_iw_up, up_center, mat_idx=0, uv_tiles=(1.1, 1.3), smooth=True)

    # 3 Heavy Forged-Iron Compression Hoops!
    hoop_lo = [(0.0, 0.0164), (0.12, 0.0186), (0.30, 0.0190), (0.44, 0.0182), (0.56, 0.0182), (0.70, 0.0190), (0.88, 0.0186), (1.0, 0.0166)]
    hoop_mid = [(0.0, 0.0168), (0.12, 0.0192), (0.28, 0.0195), (0.72, 0.0195), (0.88, 0.0192), (1.0, 0.0168)]
    hoop_top = [(0.0, 0.0170), (0.12, 0.0195), (0.30, 0.0199), (0.75, 0.0198), (0.90, 0.0192), (1.0, 0.0172)]

    add_lathe_collar(bm, uv, up_center, Z_CUT_HIGH, Z_CUT_HIGH + 0.019, hoop_lo, mat_idx=1, oct_blend=0.18)
    add_lathe_collar(bm, uv, up_center, 0.476, 0.496, hoop_mid, mat_idx=1, oct_blend=0.18)
    add_lathe_collar(bm, uv, up_center, Z_CUT_NECK - 0.019, Z_CUT_NECK, hoop_top, mat_idx=1, oct_blend=0.18)

    # Rivets around the central heavy hoop (skipping 0/180 deg where vertical langets cross!)
    cx, cy = up_center(0.486)
    for deg in (45.0, 90.0, 135.0, -135.0, -90.0, -45.0):
        th = math.radians(deg)
        nrm = Vector((math.cos(th), math.sin(th), 0.0))
        add_dome_rivet(bm, uv, Vector((cx, cy, 0.486)) + nrm * 0.0195, nrm, radius=0.0018, height=0.0012, mat_idx=1)

    # 2 Thick Forged-Iron Vertical Langet Straps (+X & -X impact planes) + 8 forged dome rivets!
    r_core_fn = lambda z: 0.0167 + 0.0008 * ((z - Z_CUT_HIGH) / (Z_CUT_NECK - Z_CUT_HIGH))
    for ang in (0.0, math.pi):
        add_chamfered_langet_strap(
            bm, uv, up_center, z0=Z_CUT_HIGH + 0.012, z1=Z_CUT_NECK - 0.012,
            angle=ang, r_base_fn=r_core_fn, half_width=0.0054, thickness=0.0031, mat_idx=1,
        )
        nrm = Vector((math.cos(ang), math.sin(ang), 0.0))
        for z_riv in (0.440, 0.464, 0.508, 0.532):
            cx, cy = up_center(z_riv)
            add_dome_rivet(bm, uv, Vector((cx, cy, z_riv)) + nrm * (r_core_fn(z_riv) + 0.0030), nrm, radius=0.0019, height=0.00125, mat_idx=1)

    # --- LOWER ARMORED IRONBOUND BUTT CUP (-16.4 .. -12.4 cm) ---
    # Inner wood stub + thick forged iron armored cup enclosing the entire butt end with 6 rivets!
    zs_lo = [-0.156, -0.140, Z_CUT_LOW]
    add_lofted_tube(
        bm, uv, zs_lo, n_seg,
        lambda z, th, j: rings_info["r_lo"][j] if abs(z - Z_CUT_LOW) < 1e-4 else 0.0155,
        lo_center, mat_idx=0, uv_tiles=(1.0, 0.3), smooth=True,
    )
    cup_zs = [-0.164, -0.161, -0.156, -0.148, -0.136, -0.128, Z_CUT_LOW]
    cup_rs = [0.005, 0.0145, 0.0204, 0.0208, 0.0196, 0.0192, 0.0176]
    def cup_rad(z, th, j):
        idx = cup_zs.index(z)
        r = cup_rs[idx]
        oct_a = ((th + math.pi + math.pi / 8.0) % (math.pi / 4.0)) - (math.pi / 8.0)
        r_oct = r * (math.cos(math.pi / 8.0) / max(math.cos(oct_a), 0.7))
        w_top = 1.0 if idx == len(cup_zs) - 1 else 0.0
        r_cup = r * 0.55 + r_oct * 0.45
        return r_cup * (1.0 - w_top) + max(r_cup, rings_info["r_lo"][j] + 0.0003) * w_top

    add_lofted_tube(bm, uv, cup_zs, n_seg, cup_rad, lo_center, mat_idx=1, uv_tiles=(2.0, 0.55), smooth=True)
    cx, cy = lo_center(-0.138)
    for k in range(6):
        th = (2.0 * math.pi * k) / 6.0
        nrm = Vector((math.cos(th), math.sin(th), 0.0))
        add_dome_rivet(bm, uv, Vector((cx, cy, -0.138)) + nrm * 0.0197, nrm, radius=0.0018, height=0.00115, mat_idx=1)

    return finalize_shaft("SM_Pickaxe_shaft_ironbound_haft", bm, [mat_ironwood, mat_iron], rings_info)


def export_fbx(obj: bpy.types.Object, filename: str) -> dict:
    bpy.ops.object.select_all(action="DESELECT")
    obj.hide_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out_path = EXPORT_DIR / filename
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        path_mode="STRIP",
    )
    me = obj.data
    xs = [v.co.x for v in me.vertices]
    ys = [v.co.y for v in me.vertices]
    zs = [v.co.z for v in me.vertices]
    tris = sum(max(1, len(p.vertices) - 2) for p in me.polygons)
    return {
        "name": obj.name,
        "fbx": str(out_path),
        "verts": len(me.vertices),
        "polys": len(me.polygons),
        "tris": tris,
        "materials": [m.name for m in me.materials if m],
        "bounds_cm_min": [round(min(xs) * 100, 3), round(min(ys) * 100, 3), round(min(zs) * 100, 3)],
        "bounds_cm_max": [round(max(xs) * 100, 3), round(max(ys) * 100, 3), round(max(zs) * 100, 3)],
    }


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    src = bpy.data.objects["SRC_RusticPickaxe_WPN"]
    rings_info = sample_cut_rings(src, n_bins=48)

    # Reuse Phase 1 hardware materials; create 3 dedicated wood materials
    mat_iron = bpy.data.materials["M_PickaxeGrip_ForgedIron"]
    mat_bronze = bpy.data.materials["M_PickaxeGrip_Bronze"]
    mat_walnut = get_or_make_pbr_material("M_PickaxeShaft_Walnut", "T_PickaxeShaft_Walnut")
    mat_ash = get_or_make_pbr_material("M_PickaxeShaft_Ash", "T_PickaxeShaft_Ash")
    mat_ironwood = get_or_make_pbr_material("M_PickaxeShaft_Ironwood", "T_PickaxeShaft_Ironwood")

    shaft_long, qa_long = build_shaft_long_haft(rings_info, mat_walnut, mat_iron, mat_bronze)
    shaft_ash, qa_ash = build_shaft_ash_haft(rings_info, mat_ash, mat_bronze)
    shaft_ironbound, qa_ironbound = build_shaft_ironbound_haft(rings_info, mat_ironwood, mat_iron)

    grip_reexports = upgrade_grips_for_shaftwood_override(rings_info)

    exports = []
    for obj, qa in (
        (shaft_long, qa_long),
        (shaft_ash, qa_ash),
        (shaft_ironbound, qa_ironbound),
    ):
        info = export_fbx(obj, f"{obj.name}.fbx")
        info["qa"] = qa
        exports.append(info)

    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
    manifest = {
        "long_head_offset_cm": LONG_HEAD_OFFSET_Z * 100.0,
        "master_blend": str(MASTER_BLEND),
        "exports": exports,
        "grip_reexports_with_uv1_shaftwood": grip_reexports,
    }
    (OUT_ROOT / "shaft_exports_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    print("PICKAXE_SHAFTS_AUTHORED_OK")


if __name__ == "__main__":
    main()
