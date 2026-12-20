"""Author modular RusticPickaxe base split (head/shaft/grip_factory) and 3 custom grips in Blender 5.1.

All output meshes live in exact WPN_root local coordinates (meters in Blender -> cm in UE),
matching SK_RusticPickaxe's WPN_root bone to 0.00 mm (reproducing author_two_hand.py L99-103).

Outputs under F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220/:
  - PickaxeMods_Master.blend
  - Export/SM_Pickaxe_head_factory.fbx
  - Export/SM_Pickaxe_shaft_factory.fbx
  - Export/SM_Pickaxe_grip_factory.fbx
  - Export/SM_Pickaxe_grip_cushion_wrap.fbx
  - Export/SM_Pickaxe_grip_quick_hands.fbx
  - Export/SM_Pickaxe_grip_firm_hands.fbx
  - exports_manifest.json
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

WORLD_FBX = Path(r"D:/FPS3D/FPSGAME/SourceAssets/ToolEnhance20260925/Export/RusticPickaxe_World.fbx")
ORIG_TEX_DIR = Path(r"D:/FPS3D/FPSGAME/SourceAssets/RusticPickaxe20260919/Textures")
OUT_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220")
TEX_DIR = OUT_ROOT / "Textures"
EXPORT_DIR = OUT_ROOT / "Export"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

# Exact modular cut planes in WPN_root coordinates (meters)
Z_CUT_LOW = -0.124   # -12.4 cm: cleanly on bare wooden butt below factory hemp rope (-11.6 cm)
Z_CUT_HIGH = 0.410   # +41.0 cm: 3.9 cm above right hand (+37.1 cm), bare upper wood shaft
Z_CUT_NECK = 0.562   # +56.2 cm: cleanly on bare wood below upper neck rope collar (+56.8 cm)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def load_image(path: Path, colorspace: str):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def make_pbr_material(name: str, prefix: str, uv_scale=(1.0, 1.0), base_tint=(1.0, 1.0, 1.0),
                      roughness_mult=1.0, normal_strength=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (uv_scale[0], uv_scale[1], 1.0)
    nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = load_image(TEX_DIR / f"{prefix}_BaseColor.png", "sRGB")
    nt.links.new(mapping.outputs["Vector"], bc.inputs["Vector"])

    orm = nt.nodes.new("ShaderNodeTexImage")
    orm.image = load_image(TEX_DIR / f"{prefix}_ORM.png", "Non-Color")
    nt.links.new(mapping.outputs["Vector"], orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(orm.outputs["Color"], sep.inputs["Color"])

    # AO multiply into BaseColor for realistic Cycles preview
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.45
    nt.links.new(bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])

    if base_tint != (1.0, 1.0, 1.0):
        mix_tint = nt.nodes.new("ShaderNodeMix")
        mix_tint.data_type = "RGBA"
        mix_tint.blend_type = "MULTIPLY"
        mix_tint.inputs["Factor"].default_value = 1.0
        mix_tint.inputs["B"].default_value = (base_tint[0], base_tint[1], base_tint[2], 1.0)
        nt.links.new(mix_ao.outputs["Result"], mix_tint.inputs["A"])
        nt.links.new(mix_tint.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    if roughness_mult != 1.0:
        rm = nt.nodes.new("ShaderNodeMath")
        rm.operation = "MULTIPLY"
        rm.use_clamp = True
        rm.inputs[1].default_value = roughness_mult
        nt.links.new(sep.outputs["Green"], rm.inputs[0])
        nt.links.new(rm.outputs["Value"], bsdf.inputs["Roughness"])
    else:
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])

    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    nrm_tex = nt.nodes.new("ShaderNodeTexImage")
    nrm_tex.image = load_image(TEX_DIR / f"{prefix}_Normal.png", "Non-Color")
    nt.links.new(mapping.outputs["Vector"], nrm_tex.inputs["Vector"])
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.inputs["Strength"].default_value = normal_strength
    nt.links.new(nrm_tex.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def setup_original_pickaxe_material(mat, is_metal: bool):
    """Connect real RusticPickaxe textures to original Metal / Wood slots for studio preview."""
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = load_image(ORIG_TEX_DIR / "BaseColor.jpg", "sRGB")
    nt.links.new(bc.outputs["Color"], bsdf.inputs["Base Color"])

    mr = nt.nodes.new("ShaderNodeTexImage")
    mr.image = load_image(ORIG_TEX_DIR / "MetallicRoughness.jpg", "Non-Color")
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(mr.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    nrm = nt.nodes.new("ShaderNodeTexImage")
    nrm.image = load_image(ORIG_TEX_DIR / "Normal.jpg", "Non-Color")
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])


def import_source_pickaxe_wpn_aligned():
    bpy.ops.import_scene.fbx(filepath=str(WORLD_FBX))
    src = next(obj for obj in bpy.context.scene.objects if obj.type == "MESH")
    src.data.transform(src.matrix_world)
    src.matrix_world = Matrix.Identity(4)

    # Exact 4-line WPN_root alignment from author_two_hand.py L99-103
    grip_z = -0.26
    section_points = [v.co for v in src.data.vertices if abs(v.co.z - grip_z) < 0.02]
    origin = Vector((
        (min(p.x for p in section_points) + max(p.x for p in section_points)) * 0.5,
        (min(p.y for p in section_points) + max(p.y for p in section_points)) * 0.5,
        grip_z,
    ))
    src.data.transform(Matrix.Translation(-origin))
    src.name = "SRC_RusticPickaxe_WPN"

    # Connect original textures for visual fidelity
    for mat in src.data.materials:
        if mat:
            setup_original_pickaxe_material(mat, is_metal=(mat.name == "Metal"))
    return src, origin


def seal_planar_boundaries(bm: bmesh.types.BMesh, cut_planes: list[float], cap_mat_idx: int):
    """Seal ONLY boundary loops lying on the specified cut Z planes (watertight modular caps)."""
    uv_layer = bm.loops.layers.uv.active
    for z_cut in cut_planes:
        boundary_edges = [
            e for e in bm.edges
            if e.is_boundary and abs(e.verts[0].co.z - z_cut) < 2e-4 and abs(e.verts[1].co.z - z_cut) < 2e-4
        ]
        if not boundary_edges:
            continue
        res = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=boundary_edges)
        new_faces = [g for g in res["geom"] if isinstance(g, bmesh.types.BMFace)]
        for f in new_faces:
            f.material_index = cap_mat_idx
            f.smooth = False
            if uv_layer:
                for lp in f.loops:
                    # Map internal cap cleanly into dark wood region of original atlas
                    lp[uv_layer].uv = (0.15 + lp.vert.co.x * 2.0, 0.50 + lp.vert.co.y * 2.0)


def slice_band(src_obj, name: str, z_min: float | None, z_max: float | None, keep_materials: list[str] | None = None):
    """Exact bisect slice of source pickaxe preserving UVs, normals, and sealing cut planes."""
    me = src_obj.data.copy()
    me.name = name
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bm.from_mesh(me)
    wood_idx = next((i for i, m in enumerate(me.materials) if m and m.name == "Wood"), 0)

    cut_planes = []
    if z_min is not None:
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(
            bm, geom=geom, dist=1e-6,
            plane_co=(0.0, 0.0, z_min), plane_no=(0.0, 0.0, 1.0),
            use_snap_center=False, clear_inner=True, clear_outer=False,
        )
        cut_planes.append(z_min)
    if z_max is not None:
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(
            bm, geom=geom, dist=1e-6,
            plane_co=(0.0, 0.0, z_max), plane_no=(0.0, 0.0, 1.0),
            use_snap_center=False, clear_inner=False, clear_outer=True,
        )
        cut_planes.append(z_max)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    seal_planar_boundaries(bm, cut_planes, wood_idx)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()

    # Prune unused material slots cleanly (e.g. grip/shaft don't need Metal slot!)
    used_indices = sorted({p.material_index for p in me.polygons})
    if keep_materials is not None:
        for i, m in enumerate(me.materials):
            if m and m.name in keep_materials and i not in used_indices:
                used_indices.append(i)
        used_indices = sorted(set(used_indices))
    if len(used_indices) < len(me.materials):
        remap = {old_i: new_i for new_i, old_i in enumerate(used_indices)}
        kept_mats = [me.materials[i] for i in used_indices]
        for p in me.polygons:
            p.material_index = remap[p.material_index]
        me.materials.clear()
        for m in kept_mats:
            me.materials.append(m)

    me.update()
    return obj


def merge_objects(name: str, objs: list[bpy.types.Object]):
    """Join multiple sliced parts into one clean mesh object."""
    bm_all = bmesh.new()
    # Collect unique materials in order
    mat_list = []
    for o in objs:
        for m in o.data.materials:
            if m not in mat_list:
                mat_list.append(m)

    uv_dst = bm_all.loops.layers.uv.new("UVMap")
    for o in objs:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        uv_src = bm.loops.layers.uv.active
        mat_remap = {i: mat_list.index(m) for i, m in enumerate(o.data.materials)}
        v_map = {}
        for v in bm.verts:
            v_map[v] = bm_all.verts.new(v.co)
        for f in bm.faces:
            try:
                nf = bm_all.faces.new([v_map[v] for v in f.verts])
            except ValueError:
                continue
            nf.material_index = mat_remap.get(f.material_index, 0)
            nf.smooth = f.smooth
            if uv_src:
                for lp_s, lp_d in zip(f.loops, nf.loops):
                    lp_d[uv_dst].uv = lp_s[uv_src].uv.copy()
        bm.free()

    me = bpy.data.meshes.new(name)
    for m in mat_list:
        me.materials.append(m)
    bmesh.ops.recalc_face_normals(bm_all, faces=bm_all.faces)
    bm_all.to_mesh(me)
    bm_all.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    return obj


def sample_shaft_axis_and_profile(src_obj):
    """Measure exact bare wooden shaft centerline (cx, cy) and polar radius profile r(theta) at cut planes."""
    verts = [v.co for v in src_obj.data.vertices]

    def band_stats(z_val, dz=0.008):
        pts = [p for p in verts if abs(p.z - z_val) <= dz]
        cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
        cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
        rx = 0.5 * (max(p.x for p in pts) - min(p.x for p in pts))
        ry = 0.5 * (max(p.y for p in pts) - min(p.y for p in pts))
        return cx, cy, rx, ry

    # Measure bare shaft at lower bare section (+0.075 m) and upper cut (+0.410 m)
    cx_lo_bare, cy_lo_bare, rx_lo_bare, ry_lo_bare = band_stats(0.085, 0.015)
    cx_hi, cy_hi, rx_hi, ry_hi = band_stats(Z_CUT_HIGH, 0.008)
    cx_butt, cy_butt, rx_butt, ry_butt = band_stats(Z_CUT_LOW, 0.004)

    # Exact radial outline on Z_CUT_LOW and Z_CUT_HIGH by slicing src_obj
    def exact_cut_polar(z_cut: float, n_bins: int = 48):
        bm = bmesh.new()
        bm.from_mesh(src_obj.data)
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        res = bmesh.ops.bisect_plane(
            bm, geom=geom, dist=1e-6,
            plane_co=(0.0, 0.0, z_cut), plane_no=(0.0, 0.0, 1.0),
            use_snap_center=False, clear_inner=False, clear_outer=False,
        )
        cut_pts = [g.co.copy() for g in res["geom_cut"] if isinstance(g, bmesh.types.BMVert)]
        bm.free()
        cx = 0.5 * (min(p.x for p in cut_pts) + max(p.x for p in cut_pts))
        cy = 0.5 * (min(p.y for p in cut_pts) + max(p.y for p in cut_pts))
        # Sort by angle and interpolate cleanly onto uniform n_bins angles
        ang_r = sorted([(math.atan2(p.y - cy, p.x - cx), math.hypot(p.x - cx, p.y - cy)) for p in cut_pts])
        angles = [a for a, _ in ang_r]
        radii = [r for _, r in ang_r]
        # Wrap periodic
        angles_ext = [a - 2 * math.pi for a in angles] + angles + [a + 2 * math.pi for a in angles]
        radii_ext = radii * 3
        out_r = []
        for i in range(n_bins):
            th = -math.pi + (2.0 * math.pi * i) / n_bins
            # linear interpolation
            r_val = radii_ext[0]
            for j in range(len(angles_ext) - 1):
                if angles_ext[j] <= th <= angles_ext[j + 1]:
                    span = max(angles_ext[j + 1] - angles_ext[j], 1e-9)
                    t = (th - angles_ext[j]) / span
                    r_val = radii_ext[j] * (1.0 - t) + radii_ext[j + 1] * t
                    break
            out_r.append(r_val)
        return cx, cy, out_r

    cx_low_cut, cy_low_cut, r_low_ring = exact_cut_polar(Z_CUT_LOW, 48)
    cx_hi_cut, cy_hi_cut, r_hi_ring = exact_cut_polar(Z_CUT_HIGH, 48)

    def center_at(z: float) -> tuple[float, float]:
        t = (z - Z_CUT_LOW) / (Z_CUT_HIGH - Z_CUT_LOW)
        return (cx_low_cut * (1.0 - t) + cx_hi_cut * t, cy_low_cut * (1.0 - t) + cy_hi_cut * t)

    def bare_wood_r(z: float) -> float:
        # Smooth natural taper of the wooden handle (15.1 mm at bottom -> 16.0 mm at +41 cm)
        t = max(0.0, min(1.0, (z - Z_CUT_LOW) / (Z_CUT_HIGH - Z_CUT_LOW)))
        return 0.0151 + 0.0009 * t

    return {
        "center_at": center_at,
        "bare_wood_r": bare_wood_r,
        "r_low_ring": r_low_ring,
        "r_hi_ring": r_hi_ring,
        "cx_low_cut": cx_low_cut,
        "cy_low_cut": cy_low_cut,
        "cx_hi_cut": cx_hi_cut,
        "cy_hi_cut": cy_hi_cut,
    }


def build_uv_projector_from_bare_wood(src_obj):
    """Build BVH over original bare-wood faces (Z in [+0.07, +0.41]) to project authentic wood UVs."""
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    uv_layer = bm.loops.layers.uv.active
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.faces.ensure_lookup_table()
    # Keep only bare-wood shaft faces WITHOUT UV seam jumps for clean UV projection
    wood_tris = []
    for f in bm.faces:
        cz = sum(v.co.z for v in f.verts) / 3.0
        if 0.075 <= cz <= 0.415:
            f_uvs = [lp[uv_layer].uv.copy() for lp in f.loops]
            du = max(u.x for u in f_uvs) - min(u.x for u in f_uvs)
            dv = max(u.y for u in f_uvs) - min(u.y for u in f_uvs)
            if du < 0.22 and dv < 0.22:
                wood_tris.append(([v.co.copy() for v in f.verts], f_uvs))
    bm.free()

    # Build BVH
    verts = []
    polys = []
    for idx, (pts, _) in enumerate(wood_tris):
        base = idx * 3
        verts.extend(pts)
        polys.append((base, base + 1, base + 2))
    bvh = BVHTree.FromPolygons(verts, polys)

    def project_uv(co: Vector) -> tuple[float, float]:
        # Clamp query Z into bare wood span so lower exposed core inherits identical dark wood grain
        q = Vector((co.x, co.y, max(0.085, min(0.405, co.z))))
        loc, _, fidx, _ = bvh.find_nearest(q)
        if fidx is None:
            return (0.2, 0.5)
        pts, uvs = wood_tris[fidx]
        # Barycentric weights
        v0 = pts[1] - pts[0]
        v1 = pts[2] - pts[0]
        v2 = loc - pts[0]
        d00 = v0.dot(v0)
        d01 = v0.dot(v1)
        d11 = v1.dot(v1)
        d20 = v2.dot(v0)
        d21 = v2.dot(v1)
        denom = d00 * d11 - d01 * d01
        if abs(denom) < 1e-12:
            return (uvs[0].x, uvs[0].y)
        w1 = (d11 * d20 - d01 * d21) / denom
        w2 = (d00 * d21 - d01 * d20) / denom
        w0 = 1.0 - w1 - w2
        u = w0 * uvs[0].x + w1 * uvs[1].x + w2 * uvs[2].x
        v = w0 * uvs[0].y + w1 * uvs[1].y + w2 * uvs[2].y
        return (u, v)

    return project_uv


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def add_lofted_tube(bm: bmesh.types.BMesh, uv_layer, z_samples: list[float], n_seg: int,
                    radius_fn, center_fn, mat_idx: int,
                    uv_mode: str = "cyl", uv_tiles: tuple[float, float] = (1.0, 1.0),
                    wood_uv_fn=None, cap_bottom: bool = True, cap_top: bool = True,
                    smooth: bool = True):
    """Add a closed watertight lofted surface of revolution/general cross-section to bm.

    Uses an explicit UV seam duplicate column (j = 0..n_seg) or per-loop UVs so UV never wraps backwards!
    """
    rings = []
    for zi, z in enumerate(z_samples):
        cx, cy = center_fn(z)
        ring = []
        for j in range(n_seg):
            th = -math.pi + (2.0 * math.pi * j) / n_seg
            r = radius_fn(z, th, j)
            v = bm.verts.new((cx + r * math.cos(th), cy + r * math.sin(th), z))
            ring.append(v)
        rings.append(ring)

    z0, z1 = z_samples[0], z_samples[-1]
    z_span = max(z1 - z0, 1e-6)

    for zi in range(len(rings) - 1):
        r0 = rings[zi]
        r1 = rings[zi + 1]
        v0_norm = (z_samples[zi] - z0) / z_span
        v1_norm = (z_samples[zi + 1] - z0) / z_span
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            u0 = (j / n_seg) * uv_tiles[0]
            u1 = ((j + 1) / n_seg) * uv_tiles[0]
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = mat_idx
            f.smooth = smooth
            if wood_uv_fn is not None:
                for lp in f.loops:
                    lp[uv_layer].uv = wood_uv_fn(lp.vert.co)
            else:
                vt0 = v0_norm * uv_tiles[1]
                vt1 = v1_norm * uv_tiles[1]
                uvs = [(u0, vt0), (u1, vt0), (u1, vt1), (u0, vt1)]
                for lp, uv in zip(f.loops, uvs):
                    lp[uv_layer].uv = uv

    if cap_bottom:
        cx0, cy0 = center_fn(z0)
        vc = bm.verts.new((cx0, cy0, z0))
        r0 = rings[0]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((vc, r0[jn], r0[j]))
            f.material_index = mat_idx
            f.smooth = False
            for lp in f.loops:
                lp[uv_layer].uv = wood_uv_fn(lp.vert.co) if wood_uv_fn else (0.5 + lp.vert.co.x * 10.0, 0.5 + lp.vert.co.y * 10.0)

    if cap_top:
        cx1, cy1 = center_fn(z1)
        vc = bm.verts.new((cx1, cy1, z1))
        r1 = rings[-1]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((vc, r1[j], r1[jn]))
            f.material_index = mat_idx
            f.smooth = False
            for lp in f.loops:
                lp[uv_layer].uv = wood_uv_fn(lp.vert.co) if wood_uv_fn else (0.5 + lp.vert.co.x * 10.0, 0.5 + lp.vert.co.y * 10.0)


def add_wood_core(bm, uv_layer, profile, wood_uv_fn, recess_intervals: list[tuple[float, float, float]]):
    """Build exact watertight wooden shaft core bridging Z_CUT_LOW..Z_CUT_HIGH seamlessly."""
    n_seg = 48
    r_low = profile["r_low_ring"]
    r_hi = profile["r_hi_ring"]
    center_at = profile["center_at"]
    bare_r = profile["bare_wood_r"]

    # Dense Z samples including exact cut planes and smooth blend zones near endpoints
    zs = sorted(set(
        [Z_CUT_LOW, Z_CUT_LOW + 0.003, Z_CUT_LOW + 0.008, Z_CUT_LOW + 0.015]
        + [Z_CUT_LOW + (Z_CUT_HIGH - Z_CUT_LOW) * (k / 90.0) for k in range(1, 90)]
        + [Z_CUT_HIGH - 0.015, Z_CUT_HIGH - 0.008, Z_CUT_HIGH - 0.003, Z_CUT_HIGH]
    ))

    def radius_fn(z, th, j):
        # Blend exact cut cross-section into round shaft over 12 mm at each end
        w_lo = 1.0 - smoothstep(Z_CUT_LOW, Z_CUT_LOW + 0.014, z)
        w_hi = smoothstep(Z_CUT_HIGH - 0.014, Z_CUT_HIGH, z)
        r_mid = bare_r(z)
        for z_a, z_b, target_r in recess_intervals:
            inside = smoothstep(z_a - 0.006, z_a + 0.004, z) * (1.0 - smoothstep(z_b - 0.004, z_b + 0.006, z))
            r_mid = r_mid * (1.0 - inside) + target_r * inside
        return r_mid * (1.0 - w_lo - w_hi) + r_low[j] * w_lo + r_hi[j] * w_hi

    add_lofted_tube(
        bm, uv_layer, zs, n_seg, radius_fn, center_at, mat_idx=0,
        wood_uv_fn=wood_uv_fn, cap_bottom=True, cap_top=True, smooth=True,
    )


def add_lathe_collar(bm, uv_layer, profile, z0: float, z1: float, profile_pts: list[tuple[float, float]],
                     mat_idx: int, n_seg: int = 48, uv_scale=(2.0, 0.5)):
    """Add a closed, beveled turned metal collar ring around the shaft."""
    center_at = profile["center_at"]
    zs = [z0 + t * (z1 - z0) for t, _ in profile_pts]
    rs = [r for _, r in profile_pts]
    # Build closed ring loop (inner sleeve nestled inside shaft + outer profiled barrel)
    r_inner = min(rs) - 0.0030
    loop_pts = [(zs[0], r_inner)] + list(zip(zs, rs)) + [(zs[-1], r_inner)]

    rings = []
    for z, r in loop_pts:
        cx, cy = center_at(z)
        ring = []
        for j in range(n_seg):
            th = -math.pi + (2.0 * math.pi * j) / n_seg
            ring.append(bm.verts.new((cx + r * math.cos(th), cy + r * math.sin(th), z)))
        rings.append(ring)

    m = len(rings)
    for i in range(m):
        inext = (i + 1) % m
        r0 = rings[i]
        r1 = rings[inext]
        v0 = (i / m) * uv_scale[1]
        v1 = ((i + 1) / m) * uv_scale[1]
        # Keep cylindrical barrel smooth, flat/sharp bevel transitions crisp via duplicate bevel rings
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = mat_idx
            f.smooth = True
            u0 = (j / n_seg) * uv_scale[0]
            u1 = ((j + 1) / n_seg) * uv_scale[0]
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uv


def add_dome_rivet(bm, uv_layer, center: Vector, normal: Vector, radius: float, height: float, mat_idx: int):
    """Add a real watertight 3D domed forged rivet seated slightly into the collar."""
    n = normal.normalized()
    up_ref = Vector((0.0, 0.0, 1.0))
    if abs(n.dot(up_ref)) > 0.9:
        up_ref = Vector((1.0, 0.0, 0.0))
    tx = up_ref.cross(n).normalized()
    ty = n.cross(tx).normalized()

    n_seg = 12
    n_rings = 4
    # Seated 0.35 mm into surface so zero floating gap
    base_pt = center - n * 0.00035
    rings = []
    for ri in range(n_rings):
        phi = (ri / n_rings) * (math.pi * 0.48)
        rr = radius * math.cos(phi)
        hh = height * math.sin(phi) + 0.00035
        ring = []
        for j in range(n_seg):
            th = (2.0 * math.pi * j) / n_seg
            p = base_pt + (tx * math.cos(th) + ty * math.sin(th)) * rr + n * hh
            ring.append(bm.verts.new(p))
        rings.append(ring)

    apex = bm.verts.new(base_pt + n * (height + 0.00035))
    bot_center = bm.verts.new(base_pt)

    for ri in range(n_rings - 1):
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[ri][j], rings[ri][jn], rings[ri + 1][jn], rings[ri + 1][j]))
            f.material_index = mat_idx
            f.smooth = True
            for lp in f.loops:
                lp[uv_layer].uv = (0.5 + (lp.vert.co.x) * 8.0, 0.5 + (lp.vert.co.z) * 8.0)
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f_top = bm.faces.new((rings[-1][j], rings[-1][jn], apex))
        f_top.material_index = mat_idx
        f_top.smooth = True
        for lp in f_top.loops:
            lp[uv_layer].uv = (0.5, 0.5)
        f_bot = bm.faces.new((bot_center, rings[0][jn], rings[0][j]))
        f_bot.material_index = mat_idx
        f_bot.smooth = False
        for lp in f_bot.loops:
            lp[uv_layer].uv = (0.5, 0.5)


def add_capsule_stitch(bm, uv_layer, p0: Vector, p1: Vector, radius: float, mat_idx: int):
    """Add a closed watertight 3D stitch cord segment between p0 and p1."""
    axis = p1 - p0
    length = axis.length
    if length < 1e-6:
        return
    az = axis / length
    ref = Vector((0.0, 0.0, 1.0)) if abs(az.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    ax = ref.cross(az).normalized()
    ay = az.cross(ax).normalized()
    n_seg = 8
    # 5 cross-sections along capsule
    t_r = [(0.0, 0.0001), (0.12, radius * 0.88), (0.5, radius), (0.88, radius * 0.88), (1.0, 0.0001)]
    rings = []
    v_start = bm.verts.new(p0 - az * (radius * 0.4))
    v_end = bm.verts.new(p1 + az * (radius * 0.4))
    for t, r in t_r[1:-1]:
        c = p0 + axis * t
        ring = []
        for j in range(n_seg):
            th = (2.0 * math.pi * j) / n_seg
            ring.append(bm.verts.new(c + (ax * math.cos(th) + ay * math.sin(th)) * r))
        rings.append(ring)

    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f0 = bm.faces.new((v_start, rings[0][jn], rings[0][j]))
        f0.material_index = mat_idx
        f0.smooth = True
        for lp in f0.loops:
            lp[uv_layer].uv = (0.2, 0.2)
        for ri in range(len(rings) - 1):
            fm = bm.faces.new((rings[ri][j], rings[ri][jn], rings[ri + 1][jn], rings[ri + 1][j]))
            fm.material_index = mat_idx
            fm.smooth = True
            for lp in fm.loops:
                lp[uv_layer].uv = (0.2 + ri * 0.2, j / n_seg)
        f1 = bm.faces.new((rings[-1][j], rings[-1][jn], v_end))
        f1.material_index = mat_idx
        f1.smooth = True
        for lp in f1.loops:
            lp[uv_layer].uv = (0.8, 0.8)


def finalize_mesh(name: str, bm: bmesh.types.BMesh, materials: list[bpy.types.Material], allow_source_uv_splits: bool = False):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    open_edges = sum(1 for e in bm.edges if e.is_boundary)
    zero_faces = sum(1 for f in bm.faces if f.calc_area() < 1e-11)
    if not allow_source_uv_splits:
        assert open_edges == 0, f"{name}: has {open_edges} open boundary edges!"
    me = bpy.data.meshes.new(name)
    for m in materials:
        me.materials.append(m)
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj, {"open_edges": open_edges, "zero_faces": zero_faces}


def copy_sliced_wood_band_into_bm(src_obj, bm_dst: bmesh.types.BMesh, uv_dst, z_min: float, z_max: float, mat_idx: int = 0):
    """Copy the untouched original bare-wood geometry & UVs for an exposed wood gap (100% zero UV seam artifact)."""
    bm = bmesh.new()
    bm.from_mesh(src_obj.data)
    uv_src = bm.loops.layers.uv.active
    for z_cut, clear_in, clear_out in ((z_min, True, False), (z_max, False, True)):
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(
            bm, geom=geom, dist=1e-6,
            plane_co=(0.0, 0.0, z_cut), plane_no=(0.0, 0.0, 1.0),
            use_snap_center=False, clear_inner=clear_in, clear_outer=clear_out,
        )
    seal_planar_boundaries(bm, [z_min, z_max], mat_idx)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    v_map = {v: bm_dst.verts.new(v.co) for v in bm.verts}
    for f in bm.faces:
        try:
            nf = bm_dst.faces.new([v_map[v] for v in f.verts])
        except ValueError:
            continue
        nf.material_index = mat_idx
        nf.smooth = f.smooth
        if uv_src:
            for ls, ld in zip(f.loops, nf.loops):
                ld[uv_dst].uv = ls[uv_src].uv.copy()
    bm.free()


def build_grip_cushion_wrap(src_obj, profile, wood_uv_fn, mat_wood, mat_leather, mat_bronze, mat_stitch):
    """Grip 1: 缓冲缠把 (cushion_wrap) — Quilted warm saddle-brown leather cushions + waxed stitching + antique bronze ferrules."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    center_at = profile["center_at"]

    # Wood core recessed cleanly underneath cushions & mid gap; untouched original bare wood sits over exposed mid gap [+17.0, +23.0] cm!
    add_wood_core(bm, uv, profile, wood_uv_fn, recess_intervals=[
        (-0.108, 0.386, 0.0144),
    ])
    copy_sliced_wood_band_into_bm(src_obj, bm, uv, 0.172, 0.228, mat_idx=0)

    seam_angle = math.radians(115.0)  # Visible in 1P and Workbench 3/4 view

    def add_quilted_sleeve(z_start: float, z_end: float, n_bolsters: int, base_r_fn, stitch_step_n: int):
        n_seg = 48
        n_z = n_bolsters * 10 + 1
        zs = [z_start + (z_end - z_start) * (k / (n_z - 1)) for k in range(n_z)]

        def rad_fn(z, th, j):
            u_span = (z - z_start) / (z_end - z_start)
            # Taper neatly under end ferrules
            end_taper = smoothstep(0.0, 0.04, u_span) * smoothstep(0.0, 0.04, 1.0 - u_span)
            seg_u = (u_span * n_bolsters) % 1.0
            # Plump quilted leather bolster dome with crisp tucked channel between pads
            pillow = math.pow(math.sin(math.pi * seg_u), 0.56)
            # Subtle vertical seam crease & raised stitched lip along seam_angle
            d_ang = abs(math.atan2(math.sin(th - seam_angle), math.cos(th - seam_angle)))
            seam_groove = math.exp(-((d_ang / 0.065) ** 2))
            welt_ridge = math.exp(-(((abs(d_ang - 0.115)) / 0.055) ** 2))
            r_base = base_r_fn(z)
            r_outer = r_base + (0.00148 * pillow - 0.00072 * seam_groove + 0.00042 * welt_ridge) * end_taper
            return r_outer

        add_lofted_tube(
            bm, uv, zs, n_seg, rad_fn, center_at, mat_idx=1,
            uv_tiles=(1.4, (z_end - z_start) / 0.095), cap_bottom=True, cap_top=True, smooth=True,
        )

        # Add real 3D waxed cream cross-stitches along the leather seam welt!
        for k in range(stitch_step_n):
            z_mid = z_start + 0.007 + (z_end - z_start - 0.014) * ((k + 0.5) / stitch_step_n)
            dz = 0.0040
            cx, cy = center_at(z_mid)
            r_st = base_r_fn(z_mid) + 0.00105
            th_a = seam_angle - 0.135
            th_b = seam_angle + 0.135
            p_a0 = Vector((cx + r_st * math.cos(th_a), cy + r_st * math.sin(th_a), z_mid - dz))
            p_b1 = Vector((cx + r_st * math.cos(th_b), cy + r_st * math.sin(th_b), z_mid + dz))
            p_b0 = Vector((cx + r_st * math.cos(th_b), cy + r_st * math.sin(th_b), z_mid - dz))
            p_a1 = Vector((cx + r_st * math.cos(th_a), cy + r_st * math.sin(th_a), z_mid + dz))
            add_capsule_stitch(bm, uv, p_a0, p_b1, 0.00058, mat_idx=3)
            add_capsule_stitch(bm, uv, p_b0, p_a1, 0.00058, mat_idx=3)

    # Lower leather cushion: comfortably plump below left hand (r=17.0mm), hand-safe inside left palm (+3.6..+14.7cm: r<=16.4mm)
    def lower_base_r(z):
        # Soft swell at butt comfort zone (-10..+1 cm), slim down inside left palm
        palm = smoothstep(0.00, 0.04, z)
        return 0.0160 * (1.0 - palm) + 0.0151 * palm

    # Upper leather cushion: hand-safe inside right palm (+25.6..+37.1cm: r<=16.5mm)
    def upper_base_r(z):
        return 0.0153

    add_quilted_sleeve(-0.107, 0.171, n_bolsters=11, base_r_fn=lower_base_r, stitch_step_n=26)
    add_quilted_sleeve(0.229, 0.385, n_bolsters=6, base_r_fn=upper_base_r, stitch_step_n=15)

    # 4 burnished antique bronze compression ferrules clamping leather edges onto dark hickory wood
    def ferrule_profile(r_nom: float):
        return [
            (0.00, r_nom - 0.0005),
            (0.14, r_nom + 0.0010),
            (0.32, r_nom + 0.0011),
            (0.42, r_nom + 0.0005),  # crisp lathe trim groove
            (0.58, r_nom + 0.0005),
            (0.68, r_nom + 0.0011),
            (0.86, r_nom + 0.0010),
            (1.00, r_nom - 0.0005),
        ]

    add_lathe_collar(bm, uv, profile, -0.115, -0.105, ferrule_profile(0.0166), mat_idx=2)
    add_lathe_collar(bm, uv, profile, 0.169, 0.179, ferrule_profile(0.0160), mat_idx=2)
    add_lathe_collar(bm, uv, profile, 0.221, 0.231, ferrule_profile(0.0161), mat_idx=2)
    add_lathe_collar(bm, uv, profile, 0.383, 0.394, ferrule_profile(0.0164), mat_idx=2)

    return finalize_mesh("SM_Pickaxe_grip_cushion_wrap", bm, [mat_wood, mat_leather, mat_bronze, mat_stitch], allow_source_uv_splits=True)


def build_grip_quick_hands(profile, wood_uv_fn, mat_wood, mat_linen, mat_leather, mat_ochre):
    """Grip 2: 快手握位 (quick_hands) — Slim continuous helical bias-wound linen speed tape + dual ochre index bands + leather whip collars."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    center_at = profile["center_at"]

    # Turned slim wooden core under the tape so the wrapped speed grip stays genuinely slimmer (r ~ 15.3-15.8 mm)!
    add_wood_core(bm, uv, profile, wood_uv_fn, recess_intervals=[
        (-0.106, 0.394, 0.0144),
    ])

    # Continuous helical bias-wound linen tape (Z in [-0.104, +0.392], 22 bold overlapping diagonal turns!)
    z_start, z_end = -0.104, 0.392
    n_turns = 22.0
    pitch = (z_end - z_start) / n_turns  # ~22.5 mm per helical wrap
    n_seg = 48
    n_z = 264
    zs = [z_start + (z_end - z_start) * (k / (n_z - 1)) for k in range(n_z)]

    def tape_radius(z, th, j):
        u_span = (z - z_start) / (z_end - z_start)
        end_taper = smoothstep(0.0, 0.018, u_span) * smoothstep(0.0, 0.018, 1.0 - u_span)
        # Helical phase advances +1 per full 2*pi wrap and +1 per pitch along Z (matches V coordinate!)
        phase = ((z - z_start) / pitch + (j / n_seg)) % 1.0
        # Real overlapping bias-wound ribbon cross-section: gently rising ramp + crisp beveled overlap step!
        if phase < 0.84:
            ramp = phase / 0.84
            lip = 0.00012 + 0.00086 * ramp + 0.00014 * math.sin(math.pi * ramp)
        else:
            drop = (phase - 0.84) / 0.16
            lip = 0.00098 * (1.0 - drop * drop * (3.0 - 2.0 * drop)) + 0.00012
        # Slim athletic profile (14.8 mm lower -> 15.3 mm upper — visibly trimmer than factory!)
        r_base = 0.01465 + 0.00045 * u_span
        return r_base + lip * end_taper

    # Build ribbon tube with exact helical ribbon UVs (V=integer aligns directly onto every 3D overlap tuck!)
    rings = []
    for z in zs:
        cx, cy = center_at(z)
        ring = []
        for j in range(n_seg):
            th = -math.pi + (2.0 * math.pi * j) / n_seg
            r = tape_radius(z, th, j)
            ring.append(bm.verts.new((cx + r * math.cos(th), cy + r * math.sin(th), z)))
        rings.append(ring)

    for zi in range(len(rings) - 1):
        r0, r1 = rings[zi], rings[zi + 1]
        z0, z1 = zs[zi], zs[zi + 1]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = 1
            f.smooth = True
            jf0 = j / n_seg
            jf1 = (j + 1) / n_seg
            # U runs along tape length (~1.8 repeats per turn); V runs strictly [0..1] across each ribbon width!
            v00 = (z0 - z_start) / pitch + jf0
            v10 = (z0 - z_start) / pitch + jf1
            v11 = (z1 - z_start) / pitch + jf1
            v01 = (z1 - z_start) / pitch + jf0
            u00 = jf0 * 1.8 - ((z0 - z_start) / pitch) * 0.25
            u10 = jf1 * 1.8 - ((z0 - z_start) / pitch) * 0.25
            u11 = jf1 * 1.8 - ((z1 - z_start) / pitch) * 0.25
            u01 = jf0 * 1.8 - ((z1 - z_start) / pitch) * 0.25
            for lp, uv_val in zip(f.loops, [(u00, v00), (u10, v10), (u11, v11), (u01, v01)]):
                lp[uv].uv = uv_val

    # Cap ribbon ends cleanly inside whip collars
    for cap_z, ring, rev in ((z_start, rings[0], True), (z_end, rings[-1], False)):
        cx, cy = center_at(cap_z)
        vc = bm.verts.new((cx, cy, cap_z))
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((vc, ring[jn], ring[j]) if rev else (vc, ring[j], ring[jn]))
            f.material_index = 1
            f.smooth = False
            for lp in f.loops:
                lp[uv].uv = (0.5, 0.5)

    # Fine multi-cord dark leather tie-off whip bindings at both tape ends
    def whip_profile(r_nom: float, n_cords: int = 5):
        pts = [(0.0, r_nom - 0.0005)]
        for c in range(n_cords):
            t0 = 0.04 + 0.92 * (c / n_cords)
            tm = 0.04 + 0.92 * ((c + 0.5) / n_cords)
            t1 = 0.04 + 0.92 * ((c + 1.0) / n_cords)
            pts.append((t0, r_nom + 0.0002))
            pts.append((tm, r_nom + 0.0009))
            if c == n_cords - 1:
                pts.append((t1, r_nom + 0.0002))
        pts.append((1.0, r_nom - 0.0005))
        return pts

    add_lathe_collar(bm, uv, profile, -0.114, -0.102, whip_profile(0.0155, 5), mat_idx=2, uv_scale=(1.5, 0.4))
    add_lathe_collar(bm, uv, profile, 0.390, 0.402, whip_profile(0.0158, 5), mat_idx=2, uv_scale=(1.5, 0.4))

    # Dual flush quick-choke terracotta-ochre index marker bands (framing 1P mid-span between hands!)
    def index_band_profile(r_nom: float):
        return [
            (0.00, r_nom - 0.0004),
            (0.15, r_nom + 0.00045),
            (0.46, r_nom + 0.00050),
            (0.50, r_nom + 0.00020),
            (0.54, r_nom + 0.00050),
            (0.85, r_nom + 0.00045),
            (1.00, r_nom - 0.0004),
        ]

    add_lathe_collar(bm, uv, profile, 0.163, 0.171, index_band_profile(0.0157), mat_idx=3, uv_scale=(1.5, 0.25))
    add_lathe_collar(bm, uv, profile, 0.233, 0.241, index_band_profile(0.0158), mat_idx=3, uv_scale=(1.5, 0.25))

    return finalize_mesh("SM_Pickaxe_grip_quick_hands", bm, [mat_wood, mat_linen, mat_leather, mat_ochre])


def build_grip_firm_hands(profile, wood_uv_fn, mat_wood, mat_braided, mat_iron):
    """Grip 3: 稳固握把 (firm_hands) — Charcoal diamond cross-braided oxhide + 3 forged dark-iron riveted collars & stop flanges."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    center_at = profile["center_at"]

    # Wood core bridging exact cut planes (-12.4 .. +41.0 cm)
    add_wood_core(bm, uv, profile, wood_uv_fn, recess_intervals=[
        (-0.115, 0.402, 0.0148),
    ])

    # Sculpted 3D diamond-braided leather sleeves (lower power zone & upper power zone)
    def add_braided_sleeve(z_start: float, z_end: float, r_base: float):
        n_seg = 48
        # Match axial diamond wavelength to circumference so diamonds are crisp 45-degree rhombuses!
        circ = 2.0 * math.pi * r_base  # ~100 mm
        n_circum_diamonds = 6.0        # 6 diamond repeats around circumference (~16.7 mm each)
        diamond_h = circ / n_circum_diamonds
        n_z = max(40, int(round((z_end - z_start) / 0.0022)))
        zs = [z_start + (z_end - z_start) * (k / (n_z - 1)) for k in range(n_z)]

        def rad_fn(z, th, j):
            u_span = (z - z_start) / (z_end - z_start)
            end_taper = smoothstep(0.0, 0.035, u_span) * smoothstep(0.0, 0.035, 1.0 - u_span)
            u_c = ((th + math.pi) / (2.0 * math.pi)) * n_circum_diamonds
            v_c = ((z - z_start) / diamond_h)
            # Crisp raised 3D diamond lattice ridges synchronized with 2K diamond braided normal map!
            d1 = abs(((u_c + v_c) % 1.0) - 0.5) * 2.0
            d2 = abs(((u_c - v_c) % 1.0) - 0.5) * 2.0
            diamond_peak = 1.0 - min(d1, d2)
            # Gentle rounded cushion per diamond cell
            relief = 0.00072 * (diamond_peak ** 1.35)
            return r_base + relief * end_taper

        # UV tiles matched so 16-strap texture aligns naturally with 3D diamond pitch
        u_tile = 0.75
        v_tile = ((z_end - z_start) / circ) * u_tile
        add_lofted_tube(
            bm, uv, zs, n_seg, rad_fn, center_at, mat_idx=1,
            uv_tiles=(u_tile, v_tile), cap_bottom=True, cap_top=True, smooth=True,
        )

    # Lower braided sleeve: [-9.8, +18.9] cm (palm-safe r_max = 16.4 mm inside left hand!)
    add_braided_sleeve(-0.098, 0.189, r_base=0.01565)
    # Upper braided sleeve: [+21.3, +38.0] cm (palm-safe r_max = 16.5 mm inside right hand!)
    add_braided_sleeve(0.213, 0.380, r_base=0.01575)

    # 1. Lower Forged Dark-Iron Butt-Stop Flange Collar (Z in [-11.8, -9.5] cm, safely below left hand!)
    lower_flange = [
        (0.00, 0.0165),
        (0.10, 0.0185),
        (0.28, 0.0212),  # Tactile lower hand-stop flare
        (0.45, 0.0214),
        (0.58, 0.0190),
        (0.70, 0.0180),  # Rivet barrel
        (0.90, 0.0178),
        (1.00, 0.0160),
    ]
    add_lathe_collar(bm, uv, profile, -0.118, -0.095, lower_flange, mat_idx=2, uv_scale=(2.2, 0.6))
    z_riv_low = -0.118 + 0.78 * (-0.095 - (-0.118))
    cx, cy = center_at(z_riv_low)
    for k in range(8):
        th = (2.0 * math.pi * k) / 8.0 + math.pi / 8.0
        nrm = Vector((math.cos(th), math.sin(th), 0.0))
        add_dome_rivet(bm, uv, Vector((cx, cy, z_riv_low)) + nrm * 0.0179, nrm, radius=0.0017, height=0.0011, mat_idx=2)

    # 2. Mid-Shaft Forged Torque Ring (Z in [+18.6, +21.6] cm — dead center between 1P hands!)
    mid_ring = [
        (0.00, 0.0158),
        (0.10, 0.0176),
        (0.22, 0.0179),
        (0.30, 0.0170),  # forged twin channel
        (0.38, 0.0181),
        (0.62, 0.0181),  # wide central rivet band
        (0.70, 0.0170),
        (0.78, 0.0179),
        (0.90, 0.0176),
        (1.00, 0.0158),
    ]
    add_lathe_collar(bm, uv, profile, 0.186, 0.216, mid_ring, mat_idx=2, uv_scale=(2.2, 0.6))
    z_riv_mid = 0.201
    cx, cy = center_at(z_riv_mid)
    for k in range(8):
        th = (2.0 * math.pi * k) / 8.0
        nrm = Vector((math.cos(th), math.sin(th), 0.0))
        add_dome_rivet(bm, uv, Vector((cx, cy, z_riv_mid)) + nrm * 0.0181, nrm, radius=0.0018, height=0.00115, mat_idx=2)

    # 3. Upper Forged Choke Hand-Stop Collar (Z in [+37.8, +40.4] cm — immediately above right thumb!)
    upper_flange = [
        (0.00, 0.0160),
        (0.12, 0.0180),
        (0.32, 0.0182),  # Rivet barrel
        (0.48, 0.0203),  # Tactile upper choke-stop lip
        (0.66, 0.0204),
        (0.82, 0.0182),
        (0.92, 0.0170),
        (1.00, 0.0160),
    ]
    add_lathe_collar(bm, uv, profile, 0.378, 0.404, upper_flange, mat_idx=2, uv_scale=(2.2, 0.6))
    z_riv_hi = 0.378 + 0.22 * (0.404 - 0.378)
    cx, cy = center_at(z_riv_hi)
    for k in range(8):
        th = (2.0 * math.pi * k) / 8.0 + math.pi / 8.0
        nrm = Vector((math.cos(th), math.sin(th), 0.0))
        add_dome_rivet(bm, uv, Vector((cx, cy, z_riv_hi)) + nrm * 0.0181, nrm, radius=0.0017, height=0.0011, mat_idx=2)

    return finalize_mesh("SM_Pickaxe_grip_firm_hands", bm, [mat_wood, mat_braided, mat_iron])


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
    clear_scene()
    src, wpn_origin = import_source_pickaxe_wpn_aligned()

    mat_wood = next(m for m in src.data.materials if m and m.name == "Wood")
    mat_leather = make_pbr_material("M_PickaxeGrip_Leather", "T_PickaxeGrip_Leather", uv_scale=(1.0, 1.0))
    mat_bronze = make_pbr_material("M_PickaxeGrip_Bronze", "T_PickaxeGrip_Bronze", uv_scale=(1.0, 1.0))
    mat_linen = make_pbr_material("M_PickaxeGrip_Linen", "T_PickaxeGrip_Linen", uv_scale=(1.0, 1.0))
    mat_braided = make_pbr_material("M_PickaxeGrip_Braided", "T_PickaxeGrip_Braided", uv_scale=(1.0, 1.0))
    mat_iron = make_pbr_material("M_PickaxeGrip_ForgedIron", "T_PickaxeGrip_ForgedIron", uv_scale=(1.0, 1.0))
    # Waxed cream stitch cord & deep rust-ochre index stripe share Linen normal/weave (zero extra 2K maps!)
    mat_stitch = make_pbr_material(
        "M_PickaxeGrip_Stitch", "T_PickaxeGrip_Linen",
        uv_scale=(2.0, 2.0), base_tint=(1.65, 1.48, 1.12), roughness_mult=0.88, normal_strength=0.65,
    )
    mat_ochre = make_pbr_material(
        "M_PickaxeGrip_OchreBand", "T_PickaxeGrip_Linen",
        uv_scale=(1.5, 0.5), base_tint=(0.82, 0.24, 0.08), roughness_mult=0.95, normal_strength=0.90,
    )

    # 1. Exact modular split of factory RusticPickaxe into head + shaft + grip_factory
    head_factory = slice_band(src, "SM_Pickaxe_head_factory", z_min=Z_CUT_NECK, z_max=None, keep_materials=["Metal", "Wood"])
    shaft_upper = slice_band(src, "_tmp_shaft_upper", z_min=Z_CUT_HIGH, z_max=Z_CUT_NECK)
    shaft_butt = slice_band(src, "_tmp_shaft_butt", z_min=None, z_max=Z_CUT_LOW)
    shaft_factory = merge_objects("SM_Pickaxe_shaft_factory", [shaft_upper, shaft_butt])
    grip_factory = slice_band(src, "SM_Pickaxe_grip_factory", z_min=Z_CUT_LOW, z_max=Z_CUT_HIGH)

    # 2. Sample exact shaft geometry & bare-wood UV projector
    profile = sample_shaft_axis_and_profile(src)
    wood_uv_fn = build_uv_projector_from_bare_wood(src)

    # 3. Build 3 custom sculpted grips
    grip_cushion, qa_cushion = build_grip_cushion_wrap(src, profile, wood_uv_fn, mat_wood, mat_leather, mat_bronze, mat_stitch)
    grip_quick, qa_quick = build_grip_quick_hands(profile, wood_uv_fn, mat_wood, mat_linen, mat_leather, mat_ochre)
    grip_firm, qa_firm = build_grip_firm_hands(profile, wood_uv_fn, mat_wood, mat_braided, mat_iron)

    # Validate factory splits watertight too
    qa_map = {"SM_Pickaxe_grip_cushion_wrap": qa_cushion, "SM_Pickaxe_grip_quick_hands": qa_quick, "SM_Pickaxe_grip_firm_hands": qa_firm}
    for obj in (head_factory, shaft_factory, grip_factory):
        bm_chk = bmesh.new()
        bm_chk.from_mesh(obj.data)
        oe = sum(1 for e in bm_chk.edges if e.is_boundary)
        bm_chk.free()
        qa_map[obj.name] = {"open_edges": oe}

    # Hide source helper before saving master blend
    src.hide_viewport = True
    src.hide_render = True

    exports = []
    for obj in (head_factory, shaft_factory, grip_factory, grip_cushion, grip_quick, grip_firm):
        info = export_fbx(obj, f"{obj.name}.fbx")
        info["qa"] = qa_map.get(obj.name, {})
        exports.append(info)

    master_blend = OUT_ROOT / "PickaxeMods_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    manifest = {
        "wpn_origin_offset_m": [round(wpn_origin.x, 6), round(wpn_origin.y, 6), round(wpn_origin.z, 6)],
        "cut_planes_wpn_cm": {"low": Z_CUT_LOW * 100, "high": Z_CUT_HIGH * 100, "neck": Z_CUT_NECK * 100},
        "master_blend": str(master_blend),
        "exports": exports,
    }
    (OUT_ROOT / "exports_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    print("PICKAXE_GRIPS_AUTHORED_OK")


if __name__ == "__main__":
    main()
