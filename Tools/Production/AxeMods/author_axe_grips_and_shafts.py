"""Split SM_BattleAxe (from BattleAxe_SingleHand_Split.blend in exact WPN_root coordinates) into:
  - SM_Axe_head_factory   (Z >= 44.0 cm: full Metal axe head + dark neck rope + top wood plug)
  - SM_Axe_shaft_factory  (Z in [-13.0, -7.0] butt U [+12.2, +44.0] S-curved hardwood shaft)
  - SM_Axe_grip_factory   (Z in [-7.0, +12.2] factory rope wrap + UV1 + ShaftWood slot)
and author all 3 custom Axe grips + all 3 custom Axe shafts (reusing our 2K PBR texture library
from F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220/Textures/ for +0.00 MB VRAM):
  - SM_Axe_grip_cushion_wrap, SM_Axe_grip_quick_hands, SM_Axe_grip_firm_hands
  - SM_Axe_shaft_long_haft (+12 cm head_offset_cm, -4 cm counterweight butt -> 94 cm total)
  - SM_Axe_shaft_ash_haft (fluted blonde ash ergonomic S-shaft)
  - SM_Axe_shaft_ironbound_haft (charred ironwood + 3 forged iron hoops + twin riveted langets + iron butt)

Saves master editable scene to F:/FPSGAMEData/ArtProduction/SourceAssets/Items/AxeMods20261220/AxeMods_Master.blend
and exports watertight, zero-warning FBX files + right-hand clearance audit report."""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SPLIT_BLEND = Path(r"D:/FPS3D/FPSGAME/SourceAssets/ToolEnhance20260925/Viewmodel/BattleAxe_SingleHand_Split.blend")
AXE_TEX_DIR = Path(r"D:/FPS3D/FPSGAME/SourceAssets/BattleAxeReplace20260919/Input/Meshy_AI_Weathered_Battle_Axe_0918025738_texture_fbx")
PICK_TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220/Textures")

OUT_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/AxeMods20261220")
MASTER_BLEND = OUT_ROOT / "AxeMods_Master.blend"
EXPORT_DIR = OUT_ROOT / "Export"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/AxeMods_20261220")
EXPORT_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

# Clean split planes in WPN_root local meters
Z_BOT = -0.070   # -7.0 cm: right below factory grip & right pinky
Z_MID =  0.122   # +12.2 cm: top rim of factory rope grip
Z_TOP =  0.440   # +44.0 cm: bottom rim of upper dark-rope neck collar (all Metal >= 45.36 cm)
LONG_HEAD_OFFSET_Z = 0.120  # +12.0 cm head elevation on long_haft

# Measured S-curved centerline of SM_BattleAxe in WPN_root meters: (z, cx, cy, rx, ry)
SHAFT_CTRL = [
    (-0.130, -0.0140, 0.0002, 0.0325, 0.0265),
    (-0.070, -0.0038, 0.0000, 0.0315, 0.0320),
    (-0.030, -0.0018, 0.0000, 0.0292, 0.0300),
    ( 0.000, -0.0003, 0.0001, 0.0285, 0.0294),
    ( 0.050,  0.0021, 0.0001, 0.0286, 0.0294),
    ( 0.090,  0.0044, 0.0000, 0.0292, 0.0292),
    ( 0.122,  0.0054, 0.0001, 0.0270, 0.0264),
    ( 0.170,  0.0098, 0.0001, 0.0268, 0.0262),
    ( 0.230,  0.0160, 0.0001, 0.0262, 0.0262),
    ( 0.290,  0.0203, 0.0002, 0.0264, 0.0266),
    ( 0.350,  0.0252, 0.0001, 0.0272, 0.0264),
    ( 0.400,  0.0232, 0.0001, 0.0284, 0.0264),
    ( 0.440,  0.0205, 0.0000, 0.0308, 0.0302),
    ( 0.460,  0.0202, 0.0000, 0.0315, 0.0310),
]


def sample_shaft(z: float) -> tuple[float, float, float, float]:
    """Smooth piecewise-linear centerline & cross-section (cx, cy, rx, ry) at height z (meters)."""
    if z <= SHAFT_CTRL[0][0]:
        # Straight tangent extension downward for long_haft counterweight butt
        dz = z - SHAFT_CTRL[0][0]
        return SHAFT_CTRL[0][1] + dz * 0.06, SHAFT_CTRL[0][2], SHAFT_CTRL[0][3], SHAFT_CTRL[0][4]
    if z >= SHAFT_CTRL[-1][0]:
        return SHAFT_CTRL[-1][1], SHAFT_CTRL[-1][2], SHAFT_CTRL[-1][3], SHAFT_CTRL[-1][4]
    for i in range(len(SHAFT_CTRL) - 1):
        z0, cx0, cy0, rx0, ry0 = SHAFT_CTRL[i]
        z1, cx1, cy1, rx1, ry1 = SHAFT_CTRL[i + 1]
        if z0 <= z <= z1:
            t = (z - z0) / max(1e-9, z1 - z0)
            # Smoothstep for buttery wood transitions
            ts = t * t * (3.0 - 2.0 * t)
            return (
                cx0 + (cx1 - cx0) * ts,
                cy0 + (cy1 - cy0) * ts,
                rx0 + (rx1 - rx0) * ts,
                ry0 + (ry1 - ry0) * ts,
            )
    return SHAFT_CTRL[-1][1], SHAFT_CTRL[-1][2], SHAFT_CTRL[-1][3], SHAFT_CTRL[-1][4]


def sample_shaft_long(z: float) -> tuple[float, float, float, float]:
    """Elongated shaft centerline matching lower grip exactly up to Z_MID, then rising +12 cm to head!"""
    if z <= Z_MID:
        return sample_shaft(z)
    # Map [Z_MID .. Z_TOP + 0.12] smoothly back into [Z_MID .. Z_TOP] so top arrives cleanly at (0.0205, 0.0)!
    u = (z - Z_MID) / ((Z_TOP + LONG_HEAD_OFFSET_Z) - Z_MID)
    z_equiv = Z_MID + max(0.0, min(1.0, u)) * (Z_TOP - Z_MID)
    cx, cy, rx, ry = sample_shaft(z_equiv)
    return cx, cy, rx * 0.96, ry * 0.96


def load_image(path: Path, colorspace: str):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def make_battle_axe_material(name: str):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = load_image(AXE_TEX_DIR / "Meshy_AI_Weathered_Battle_Axe_0918025738_texture.png", "sRGB")
    nt.links.new(bc.outputs["Color"], bsdf.inputs["Base Color"])

    met = nt.nodes.new("ShaderNodeTexImage")
    met.image = load_image(AXE_TEX_DIR / "Meshy_AI_Weathered_Battle_Axe_0918025738_texture_metallic.png", "Non-Color")
    nt.links.new(met.outputs["Color"], bsdf.inputs["Metallic"])

    rgh = nt.nodes.new("ShaderNodeTexImage")
    rgh.image = load_image(AXE_TEX_DIR / "Meshy_AI_Weathered_Battle_Axe_0918025738_texture_roughness.png", "Non-Color")
    nt.links.new(rgh.outputs["Color"], bsdf.inputs["Roughness"])

    nrm = nt.nodes.new("ShaderNodeTexImage")
    nrm.image = load_image(AXE_TEX_DIR / "Meshy_AI_Weathered_Battle_Axe_0918025738_texture_normal.png", "Non-Color")
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_pbr_material(name: str, prefix: str, uv_map: str = "UVMap", ao_str: float = 0.40):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    uvm = nt.nodes.new("ShaderNodeUVMap")
    uvm.uv_map = uv_map

    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = load_image(PICK_TEX_DIR / f"{prefix}_BaseColor.png", "sRGB")
    nt.links.new(uvm.outputs["UV"], bc.inputs["Vector"])

    orm = nt.nodes.new("ShaderNodeTexImage")
    orm.image = load_image(PICK_TEX_DIR / f"{prefix}_ORM.png", "Non-Color")
    nt.links.new(uvm.outputs["UV"], orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = ao_str
    nt.links.new(bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    nrm = nt.nodes.new("ShaderNodeTexImage")
    nrm.image = load_image(PICK_TEX_DIR / f"{prefix}_Normal.png", "Non-Color")
    nt.links.new(uvm.outputs["UV"], nrm.inputs["Vector"])
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nrm_node.uv_map = uv_map
    nt.links.new(nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_solid_material(name: str, rgba, rough: float = 0.65, metal: float = 0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = rgba
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def assign_shaft_uv1(bm: bmesh.types.BMesh, uv_shaft, center_fn=sample_shaft):
    """Consistent cylindrical UV1 (UVMap_Shaft) running straight along shaft height so all 16 grip x shaft combos share seamless wood grain!"""
    for f in bm.faces:
        # Unwrap per-face cleanly avoiding seam jump
        angles = []
        zs = []
        for lp in f.loops:
            p = lp.vert.co
            cx, cy, _, _ = center_fn(p.z)
            ang = math.atan2(p.y - cy, p.x - cx)
            angles.append(ang)
            zs.append(p.z)
        # Fix +/-pi wrap within a face
        a0 = angles[0]
        fixed = []
        for a in angles:
            da = a - a0
            if da > math.pi:
                a -= 2.0 * math.pi
            elif da < -math.pi:
                a += 2.0 * math.pi
            fixed.append(a)
        for lp, a, z in zip(f.loops, fixed, zs):
            u_c = (a / (2.0 * math.pi)) + 0.5
            v_c = (z + 0.17) / 0.40  # ~2.5 repeats over 1.0 m straight vertical grain
            lp[uv_shaft].uv = (u_c, v_c)


def apply_box_uv(faces, uv_layer, scale: float = 14.0):
    for f in faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            p = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_layer].uv = (p.x * scale + 0.5, p.y * scale + 0.5)
            elif ax >= ay:
                lp[uv_layer].uv = (p.y * scale + 0.5, p.z * scale + 0.5)
            else:
                lp[uv_layer].uv = (p.x * scale + 0.5, p.z * scale + 0.5)


def add_lofted_solid(bm, uv_layer, sections: list[list[Vector]], mat_idx: int,
                     smooth: bool = True, uv_tiles=(1.0, 1.0), close_caps: bool = True):
    rings = [[bm.verts.new(p) for p in sec] for sec in sections]
    m = len(rings[0])
    n = len(rings)
    faces = []
    for i in range(n - 1):
        r0, r1 = rings[i], rings[i + 1]
        v0 = (i / max(1, n - 1)) * uv_tiles[1]
        v1 = ((i + 1) / max(1, n - 1)) * uv_tiles[1]
        for j in range(m):
            jn = (j + 1) % m
            f = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            f.material_index = mat_idx
            f.smooth = smooth
            u0 = (j / m) * uv_tiles[0]
            u1 = ((j + 1) / m) * uv_tiles[0]
            for lp, uvv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uvv
            faces.append(f)
    if close_caps:
        caps = []
        c0 = sum(sections[0], Vector()) / m
        vc0 = bm.verts.new(c0)
        for j in range(m):
            jn = (j + 1) % m
            f = bm.faces.new((vc0, rings[0][jn], rings[0][j]))
            f.material_index = mat_idx
            f.smooth = False
            caps.append(f)
            faces.append(f)
        c1 = sum(sections[-1], Vector()) / m
        vc1 = bm.verts.new(c1)
        for j in range(m):
            jn = (j + 1) % m
            f = bm.faces.new((vc1, rings[-1][j], rings[-1][jn]))
            f.material_index = mat_idx
            f.smooth = False
            caps.append(f)
            faces.append(f)
        bmesh.ops.recalc_face_normals(bm, faces=caps)
        apply_box_uv(caps, uv_layer, scale=16.0)
    return faces


def add_cylinder_along(bm, uv_layer, p0: Vector, p1: Vector, r0: float, r1: float,
                       n_seg: int, mat_idx: int, smooth: bool = True, uv_tiles=(1.0, 1.0)):
    axis = p1 - p0
    az = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(az.z) < 0.9 else Vector((1, 0, 0))
    ax = ref.cross(az).normalized()
    ay = az.cross(ax).normalized()
    sections = []
    for t, r in ((0.0, r0), (0.08, r0), (0.92, r1), (1.0, r1)):
        c = p0 + axis * t
        sections.append([
            c + (ax * math.cos(2 * math.pi * j / n_seg) + ay * math.sin(2 * math.pi * j / n_seg)) * r
            for j in range(n_seg)
        ])
    return add_lofted_solid(bm, uv_layer, sections, mat_idx, smooth=smooth, uv_tiles=uv_tiles)


def add_collar_along(bm, uv_layer, z0: float, z1: float, profile_pts: list[tuple[float, float]],
                     mat_idx: int, center_fn=sample_shaft, n_seg: int = 40,
                     rx_mul: float = 1.0, ry_mul: float = 1.0, uv_scale=(2.0, 0.5), smooth: bool = True):
    """Closed turned collar hugging the curved axe shaft centerline cleanly."""
    zs = [z0 + t * (z1 - z0) for t, _ in profile_pts]
    drs = [dr for _, dr in profile_pts]  # radial offset relative to shaft (rx, ry)
    dr_in = min(drs) - 0.0040
    loop = [(zs[0], dr_in)] + list(zip(zs, drs)) + [(zs[-1], dr_in)]
    rings = []
    for z, dr in loop:
        cx, cy, rx, ry = center_fn(z)
        ax = max(0.004, rx * rx_mul + dr)
        ay = max(0.004, ry * ry_mul + dr)
        rings.append([
            bm.verts.new((cx + ax * math.cos(2 * math.pi * j / n_seg),
                          cy + ay * math.sin(2 * math.pi * j / n_seg), z))
            for j in range(n_seg)
        ])
    m = len(rings)
    faces = []
    for i in range(m):
        inext = (i + 1) % m
        v0, v1 = (i / m) * uv_scale[1], ((i + 1) / m) * uv_scale[1]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[inext][jn], rings[inext][j]))
            f.material_index = mat_idx
            f.smooth = smooth
            u0, u1 = (j / n_seg) * uv_scale[0], ((j + 1) / n_seg) * uv_scale[0]
            for lp, uvv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uvv
            faces.append(f)
    return faces


def add_rivet(bm, uv_layer, pos: Vector, normal: Vector, r: float, h: float, mat_idx: int):
    n = normal.normalized()
    add_cylinder_along(bm, uv_layer, pos - n * 0.0012, pos + n * (h * 0.65), r, r * 0.85, 10, mat_idx, smooth=True)
    add_cylinder_along(bm, uv_layer, pos + n * (h * 0.55), pos + n * h, r * 0.82, r * 0.35, 10, mat_idx, smooth=True)


def finalize_mesh(name: str, bm: bmesh.types.BMesh, materials: list, center_fn=sample_shaft, require_watertight: bool = True):
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_shaft = bm.loops.layers.uv.get("UVMap_Shaft")
    if uv_shaft is None:
        uv_shaft = bm.loops.layers.uv.new("UVMap_Shaft")
    assign_shaft_uv1(bm, uv_shaft, center_fn=center_fn)
    open_edges = sum(1 for e in bm.edges if e.is_boundary)
    zero_faces = sum(1 for f in bm.faces if f.calc_area() < 1e-11)
    if require_watertight:
        assert open_edges == 0, f"{name} has {open_edges} open boundary edges!"
    me = bpy.data.meshes.new(name)
    for m in materials:
        me.materials.append(m)
    bm.to_mesh(me)
    bm.free()
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj, {"open_edges": open_edges, "zero_faces": zero_faces}


def slice_factory_part(src_verts, src_polys, src_uvs, src_mats, name: str, z_ranges: list[tuple[float, float]],
                       mat_wood, mat_metal, mat_shaft_wood=None, extra_shaft_wood_cuff: bool = False):
    """Exact bisect-slice of factory BattleAxe into watertight head / shaft / grip StaticMeshes."""
    bm = bmesh.new()
    uv0 = bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.new("UVMap_Shaft")

    # Build fresh copy of source mesh
    bverts = [bm.verts.new(v) for v in src_verts]
    for poly_vi, poly_uv, mi in zip(src_polys, src_uvs, src_mats):
        try:
            f = bm.faces.new([bverts[i] for i in poly_vi])
            f.material_index = mi
            f.smooth = True
            for lp, uvv in zip(f.loops, poly_uv):
                lp[uv0].uv = uvv
        except ValueError:
            pass

    # Clean bisect at every cut boundary z in z_ranges
    cut_zs = set()
    for za, zb in z_ranges:
        if za > -0.125:
            cut_zs.add(za)
        if zb < 0.645:
            cut_zs.add(zb)
    for cz in sorted(cut_zs):
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(
            bm, geom=geom, plane_co=(0.0, 0.0, cz), plane_no=(0.0, 0.0, 1.0),
            clear_inner=False, clear_outer=False, dist=1e-5,
        )

    # Keep faces whose centroid lies inside any z_range
    to_del = []
    for f in bm.faces:
        cz = f.calc_center_median().z
        keep = any(za - 1e-5 <= cz <= zb + 1e-5 for za, zb in z_ranges)
        if not keep:
            to_del.append(f)
    bmesh.ops.delete(bm, geom=to_del, context="FACES")

    # Cap any open cut loops cleanly (with triangles via centroid vertex so zero n-gons & zero open edges!)
    open_e = [e for e in bm.edges if e.is_boundary]
    if open_e:
        res_fill = bmesh.ops.holes_fill(bm, edges=open_e, sides=0)
        cap_faces = res_fill.get("faces", [])
        for f in cap_faces:
            f.material_index = 0
            f.smooth = False
        ng = [f for f in bm.faces if len(f.verts) > 4]
        if ng:
            bmesh.ops.triangulate(bm, faces=ng)
        apply_box_uv(cap_faces, uv0, scale=8.0)

    # Remap materials cleanly
    used_mi = sorted({f.material_index for f in bm.faces})
    mats = []
    remap = {}
    for mi in used_mi:
        remap[mi] = len(mats)
        mats.append(mat_wood if mi == 0 else mat_metal)
    for f in bm.faces:
        f.material_index = remap[f.material_index]

    # For SM_Axe_grip_factory, add thin ShaftWood end-core cuffs (hidden inside shaft join) so ShaftWood slot exists for shaft cross-part override!
    if extra_shaft_wood_cuff and mat_shaft_wood is not None:
        sw_idx = len(mats)
        mats.append(mat_shaft_wood)
        for z_cuff in (Z_BOT + 0.002, Z_MID - 0.002):
            cx, cy, rx, ry = sample_shaft(z_cuff)
            add_collar_along(bm, uv0, z_cuff - 0.0018, z_cuff + 0.0018, [(0.0, -0.0018), (0.5, -0.0012), (1.0, -0.0018)], sw_idx, n_seg=24)

    return finalize_mesh(name, bm, mats, require_watertight=True)


# ==============================================================================
# 3 CUSTOM AXE GRIPS (Z in [-7.0, +12.2] cm, right-hand safe r <= 3.00 cm!)
# ==============================================================================
def build_axe_grip_cushion_wrap(mat_sw, mat_leather, mat_bronze, mat_stitch):
    """1. 缓冲缠把 (cushion_wrap): padded oiled saddle-leather spiral wrap + waxed linen stitch seams + antique-bronze bolsters."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Exposed ShaftWood core at ends (seamlessly inherits walnut/ash/ironwood via ShaftWood override!)
    core_secs = []
    for k in range(17):
        z = Z_BOT + (Z_MID - Z_BOT) * (k / 16.0)
        cx, cy, rx, ry = sample_shaft(z)
        core_secs.append([
            Vector((cx + rx * 0.90 * math.cos(2 * math.pi * j / 28),
                    cy + ry * 0.90 * math.sin(2 * math.pi * j / 28), z))
            for j in range(28)
        ])
    add_lofted_solid(bm, uv, core_secs, mat_idx=0, smooth=True, uv_tiles=(1.5, 1.5))

    # Padded spiral-ribbed leather sleeve (Z in [-5.8, +11.0] cm, max radius ~2.96 cm < factory 3.15 cm!)
    n_z, n_seg = 42, 40
    l_secs = []
    for k in range(n_z):
        u_z = k / (n_z - 1)
        z = -0.059 + (0.111 - (-0.059)) * u_z
        cx, cy, rx, ry = sample_shaft(z)
        # Taper softly at bolsters, keep snug ergonomic cushion in hand zone
        end_taper = min(1.0, u_z / 0.07, (1.0 - u_z) / 0.07)
        taper = 0.88 + 0.12 * end_taper
        pts = []
        for j in range(n_seg):
            th = (2 * math.pi * j) / n_seg
            spiral = math.sin(2 * math.pi * (8.0 * u_z + th / (2 * math.pi)))
            pillow = 0.0014 * (0.5 + 0.5 * spiral) * end_taper
            ax = rx * 0.97 * taper + pillow
            ay = ry * 0.97 * taper + pillow
            pts.append(Vector((cx + ax * math.cos(th), cy + ay * math.sin(th), z)))
        l_secs.append(pts)
    add_lofted_solid(bm, uv, l_secs, mat_idx=1, smooth=True, uv_tiles=(2.0, 2.5))

    # Waxed linen whip-stitch ribs along +/-X edges
    for side_th in (0.0, math.pi):
        for k in range(18):
            z = -0.052 + (0.104 - (-0.052)) * (k / 17.0)
            cx, cy, rx, ry = sample_shaft(z)
            px = cx + (rx * 0.985 + 0.0012) * math.cos(side_th)
            py = cy + (ry * 0.985 + 0.0012) * math.sin(side_th)
            add_cylinder_along(
                bm, uv,
                Vector((px, py - 0.0022, z - 0.0012)),
                Vector((px, py + 0.0022, z + 0.0012)),
                0.0011, 0.0011, 8, mat_idx=3, smooth=True,
            )

    # Chamfered antique-bronze top & bottom bolsters
    b_prof = [(0.0, -0.0015), (0.18, 0.0015), (0.50, 0.0022), (0.82, 0.0015), (1.0, -0.0015)]
    add_collar_along(bm, uv, -0.068, -0.056, b_prof, mat_idx=2, rx_mul=0.98, ry_mul=0.98)
    add_collar_along(bm, uv,  0.108,  0.120, b_prof, mat_idx=2, rx_mul=0.99, ry_mul=0.99)

    return finalize_mesh("SM_Axe_grip_cushion_wrap", bm, [mat_sw, mat_leather, mat_bronze, mat_stitch])


def build_axe_grip_quick_hands(mat_sw, mat_linen, mat_leather, mat_ochre):
    """2. 快手握位 (quick_hands): slimmed athletic diagonal linen speed-tape + twin dark-leather locator rings + ochre bands."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Exposed ShaftWood core: meets shafts cleanly at Z_BOT/Z_MID cuffs, recessed to 0.78 inside wrapped zone (zero Z-fighting!)
    core_secs = []
    for k in range(21):
        u_c = k / 20.0
        z = Z_BOT + (Z_MID - Z_BOT) * u_c
        cx, cy, rx, ry = sample_shaft(z)
        in_wrap = -0.054 <= z <= 0.104
        c_mul = 0.78 if in_wrap else 0.92
        core_secs.append([
            Vector((cx + rx * c_mul * math.cos(2 * math.pi * j / 28),
                    cy + ry * c_mul * math.sin(2 * math.pi * j / 28), z))
            for j in range(28)
        ])
    add_lofted_solid(bm, uv, core_secs, mat_idx=0, smooth=True, uv_tiles=(1.5, 1.5))

    # Diagonal wrapped natural linen tape (slim r ~ 2.78 cm — agile, zero Z-fighting!)
    n_z, n_seg = 42, 36
    tape_secs = []
    for k in range(n_z):
        u_z = k / (n_z - 1)
        z = -0.058 + (0.108 - (-0.058)) * u_z
        cx, cy, rx, ry = sample_shaft(z)
        waist = 1.0 - 0.045 * math.sin(math.pi * u_z)
        end_t = min(1.0, u_z / 0.06, (1.0 - u_z) / 0.06)
        pts = []
        for j in range(n_seg):
            th = (2 * math.pi * j) / n_seg
            diag = math.sin(2 * math.pi * (11.0 * u_z - th / (2 * math.pi)))
            bump = 0.0012 * (0.5 + 0.5 * diag) * end_t
            ax = rx * 0.92 * waist + bump
            ay = ry * 0.92 * waist + bump
            pts.append(Vector((cx + ax * math.cos(th), cy + ay * math.sin(th), z)))
        tape_secs.append(pts)
    add_lofted_solid(bm, uv, tape_secs, mat_idx=1, smooth=True, uv_tiles=(2.2, 3.0))

    # Twin dark-leather index/pinky locator rings + ochre accent trim bands
    l_prof = [(0.0, -0.0020), (0.25, 0.0010), (0.50, 0.0018), (0.75, 0.0010), (1.0, -0.0020)]
    add_collar_along(bm, uv, -0.065, -0.054, l_prof, mat_idx=2, rx_mul=0.96, ry_mul=0.96)
    add_collar_along(bm, uv,  0.103,  0.114, l_prof, mat_idx=2, rx_mul=0.97, ry_mul=0.97)
    o_prof = [(0.0, -0.0015), (0.50, 0.0010), (1.0, -0.0015)]
    add_collar_along(bm, uv, -0.054, -0.048, o_prof, mat_idx=3, rx_mul=0.94, ry_mul=0.94)
    add_collar_along(bm, uv,  0.096,  0.103, o_prof, mat_idx=3, rx_mul=0.95, ry_mul=0.95)

    return finalize_mesh("SM_Axe_grip_quick_hands", bm, [mat_sw, mat_linen, mat_leather, mat_ochre])


def build_axe_grip_firm_hands(mat_sw, mat_braided, mat_iron):
    """3. 稳固握把 (firm_hands): charcoal diamond-braided bullhide + heavy forged-iron riveted anti-slip stop collars."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    core_secs = []
    for k in range(17):
        z = Z_BOT + (Z_MID - Z_BOT) * (k / 16.0)
        cx, cy, rx, ry = sample_shaft(z)
        core_secs.append([
            Vector((cx + rx * 0.90 * math.cos(2 * math.pi * j / 28),
                    cy + ry * 0.90 * math.sin(2 * math.pi * j / 28), z))
            for j in range(28)
        ])
    add_lofted_solid(bm, uv, core_secs, mat_idx=0, smooth=True, uv_tiles=(1.5, 1.5))

    # Braided charcoal bullhide sleeve with subtle tactile diamond cross-ribbing
    n_z, n_seg = 40, 36
    b_secs = []
    for k in range(n_z):
        u_z = k / (n_z - 1)
        z = -0.056 + (0.106 - (-0.056)) * u_z
        cx, cy, rx, ry = sample_shaft(z)
        end_t = min(1.0, u_z / 0.07, (1.0 - u_z) / 0.07)
        pts = []
        for j in range(n_seg):
            th = (2 * math.pi * j) / n_seg
            d1 = math.sin(2 * math.pi * (6.0 * u_z + 3.0 * th / (2 * math.pi)))
            d2 = math.sin(2 * math.pi * (6.0 * u_z - 3.0 * th / (2 * math.pi)))
            bump = 0.0012 * (0.5 + 0.25 * (d1 + d2)) * end_t
            ax = rx * 0.96 + bump
            ay = ry * 0.96 + bump
            pts.append(Vector((cx + ax * math.cos(th), cy + ay * math.sin(th), z)))
        b_secs.append(pts)
    add_lofted_solid(bm, uv, b_secs, mat_idx=1, smooth=True, uv_tiles=(2.2, 2.4))

    # Heavy forged-iron riveted anti-slip stop collars above & below right hand!
    ir_prof = [(0.0, -0.0015), (0.18, 0.0022), (0.42, 0.0028), (0.58, 0.0028), (0.82, 0.0022), (1.0, -0.0015)]
    for z0, z1 in ((-0.068, -0.054), (0.104, 0.118)):
        add_collar_along(bm, uv, z0, z1, ir_prof, mat_idx=2, rx_mul=0.98, ry_mul=0.98, smooth=False)
        zm = 0.5 * (z0 + z1)
        cx, cy, rx, ry = sample_shaft(zm)
        for ri in range(8):
            th = (2 * math.pi * ri) / 8.0 + math.pi / 8.0
            n = Vector((math.cos(th), math.sin(th), 0.0))
            p = Vector((cx + (rx * 0.98 + 0.0025) * math.cos(th), cy + (ry * 0.98 + 0.0025) * math.sin(th), zm))
            add_rivet(bm, uv, p, n, 0.0028, 0.0024, mat_idx=2)

    return finalize_mesh("SM_Axe_grip_firm_hands", bm, [mat_sw, mat_braided, mat_iron])


# ==============================================================================
# 3 CUSTOM AXE SHAFTS (All carry UV1 UVMap_Shaft + ShaftWood cross-part match!)
# ==============================================================================
def build_axe_shaft_long_haft(mat_walnut, mat_iron, mat_bronze):
    """1. 加长握柄 (long_haft): 8-facet dark walnut elongated haft (+12 cm head_offset_cm, -4 cm forged counterweight butt -> 94 cm)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Upper elongated octagonal dark walnut shaft: Z in [Z_MID - 0.004 .. Z_TOP + LONG_HEAD_OFFSET_Z + 0.004]
    z_hi0 = Z_MID - 0.004
    z_hi1 = Z_TOP + LONG_HEAD_OFFSET_Z + 0.004  # +56.4 cm!
    up_secs = []
    n_seg = 16
    for k in range(33):
        u_z = k / 32.0
        z = z_hi0 + (z_hi1 - z_hi0) * u_z
        cx, cy, rx, ry = sample_shaft_long(z)
        # Subtle octagonal blacksmith facet chamfer along mid-shaft, rounding cleanly at ends
        oct_w = math.sin(math.pi * u_z) * 0.72
        pts = []
        for j in range(n_seg):
            th = (2 * math.pi * j) / n_seg
            # Octagonal radius modulation
            a8 = ((th + math.pi / 8.0) % (math.pi / 4.0)) - (math.pi / 8.0)
            oct_r = 0.94 / max(0.88, math.cos(a8))
            fac = 1.0 + oct_w * (oct_r - 1.0)
            pts.append(Vector((cx + rx * fac * math.cos(th), cy + ry * fac * math.sin(th), z)))
        up_secs.append(pts)
    add_lofted_solid(bm, uv, up_secs, mat_idx=0, smooth=False, uv_tiles=(1.6, 3.0))

    # Heavy Forged-Iron Brass-Riveted Extension Coupler Sleeve (Z in [34.0, 42.5] cm)!
    c_prof = [(0.0, -0.0010), (0.10, 0.0032), (0.25, 0.0028), (0.50, 0.0036), (0.75, 0.0028), (0.90, 0.0032), (1.0, -0.0010)]
    add_collar_along(bm, uv, 0.340, 0.425, c_prof, mat_idx=1, center_fn=sample_shaft_long, n_seg=32, smooth=False)
    for zr in (0.358, 0.407):
        cx, cy, rx, ry = sample_shaft_long(zr)
        for ri in range(6):
            th = (2 * math.pi * ri) / 6.0 + (math.pi / 6.0 if zr > 0.38 else 0.0)
            n = Vector((math.cos(th), math.sin(th), 0.0))
            p = Vector((cx + (rx + 0.0030) * math.cos(th), cy + (ry + 0.0030) * math.sin(th), zr))
            add_rivet(bm, uv, p, n, 0.0030, 0.0028, mat_idx=2)

    # Lower extended counterweight butt (Z in [-17.0, Z_BOT + 0.004] cm): walnut taper + forged-iron weighted pommel!
    lo_secs = []
    for k in range(11):
        u_z = k / 10.0
        z = -0.145 + (Z_BOT + 0.004 - (-0.145)) * u_z
        cx, cy, rx, ry = sample_shaft_long(z)
        flare = 1.0 + 0.14 * (1.0 - u_z)
        lo_secs.append([
            Vector((cx + rx * 0.96 * flare * math.cos(2 * math.pi * j / 16),
                    cy + ry * 0.96 * flare * math.sin(2 * math.pi * j / 16), z))
            for j in range(16)
        ])
    add_lofted_solid(bm, uv, lo_secs, mat_idx=0, smooth=False, uv_tiles=(1.4, 1.0))

    # Heavy Forged-Iron Counterweight Butt Cap (-17.0 .. -13.8 cm) + antique bronze trim ring
    cap_secs = []
    for z, scale_r in ((-0.170, 0.55), (-0.163, 0.98), (-0.146, 1.12), (-0.136, 1.04)):
        cx, cy, rx, ry = sample_shaft_long(z)
        cap_secs.append([
            Vector((cx + rx * scale_r * math.cos(2 * math.pi * j / 12),
                    cy + ry * scale_r * math.sin(2 * math.pi * j / 12), z))
            for j in range(12)
        ])
    add_lofted_solid(bm, uv, cap_secs, mat_idx=1, smooth=False, uv_tiles=(1.5, 0.8))
    add_collar_along(bm, uv, -0.142, -0.132, [(0.0, -0.001), (0.5, 0.0032), (1.0, -0.001)], mat_idx=2, center_fn=sample_shaft_long, n_seg=28)

    return finalize_mesh("SM_Axe_shaft_long_haft", bm, [mat_walnut, mat_iron, mat_bronze], center_fn=sample_shaft_long)


def build_axe_shaft_ash_haft(mat_ash, mat_bronze):
    """2. 白蜡轻柄 (ash_haft): pale blonde Ash ergonomic S-curved haft with 4 weight-relief fuller grooves + refined bronze collars."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Upper fluted blonde Ash shaft (Z in [Z_MID - 0.004 .. Z_TOP + 0.004])
    z0, z1 = Z_MID - 0.004, Z_TOP + 0.004
    up_secs = []
    n_seg = 40
    for k in range(33):
        u_z = k / 32.0
        z = z0 + (z1 - z0) * u_z
        cx, cy, rx, ry = sample_shaft(z)
        waist = 1.0 - 0.09 * math.sin(math.pi * u_z)
        flute_env = math.sin(math.pi * max(0.0, min(1.0, (u_z - 0.10) / 0.80))) ** 1.4 if 0.10 < u_z < 0.90 else 0.0
        pts = []
        for j in range(n_seg):
            th = (2 * math.pi * j) / n_seg
            # 4 carved concave weight-relief fuller grooves at +/-45, +/-135 deg
            flute = max(0.0, math.cos(4.0 * (th - math.pi / 4.0))) ** 2.5
            r_sc = waist * (1.0 - 0.085 * flute * flute_env)
            pts.append(Vector((cx + rx * r_sc * math.cos(th), cy + ry * r_sc * math.sin(th), z)))
        up_secs.append(pts)
    add_lofted_solid(bm, uv, up_secs, mat_idx=0, smooth=True, uv_tiles=(1.5, 2.5))

    # Sleek antique-bronze trim collars at upper & lower transitions
    b_prof = [(0.0, -0.0018), (0.25, 0.0014), (0.50, 0.0018), (0.75, 0.0014), (1.0, -0.0018)]
    add_collar_along(bm, uv, 0.123, 0.135, b_prof, mat_idx=1, rx_mul=0.98, ry_mul=0.98)
    add_collar_along(bm, uv, 0.426, 0.438, b_prof, mat_idx=1, rx_mul=0.98, ry_mul=0.98)

    # Refined sculpted blonde Ash teardrop fawn's-foot pommel butt (Z in [-12.6, Z_BOT + 0.004])
    lo_secs = []
    for k in range(13):
        u_z = k / 12.0
        z = -0.126 + (Z_BOT + 0.004 - (-0.126)) * u_z
        cx, cy, rx, ry = sample_shaft(z)
        if u_z < 0.25:
            sx, sy = 0.65 + 1.40 * u_z, 0.55 + 1.40 * u_z
            dx = -0.006 * (1.0 - u_z / 0.25)
        else:
            sx, sy = 1.04 - 0.08 * u_z, 0.90 + 0.06 * u_z
            dx = -0.005 * (1.0 - u_z)
        lo_secs.append([
            Vector((cx + dx + rx * sx * math.cos(2 * math.pi * j / 28),
                    cy + ry * sy * math.sin(2 * math.pi * j / 28), z))
            for j in range(28)
        ])
    add_lofted_solid(bm, uv, lo_secs, mat_idx=0, smooth=True, uv_tiles=(1.4, 0.9))
    add_collar_along(bm, uv, -0.078, -0.069, b_prof, mat_idx=1, rx_mul=0.97, ry_mul=0.97)

    return finalize_mesh("SM_Axe_shaft_ash_haft", bm, [mat_ash, mat_bronze])


def build_axe_shaft_ironbound_haft(mat_ironwood, mat_iron):
    """3. 铁箍硬木柄 (ironbound_haft): charred Ironwood + 3 heavy forged-iron barrel hoops + twin riveted langet cheek straps + armored iron butt."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # Stout charred Ironwood upper shaft
    z0, z1 = Z_MID - 0.004, Z_TOP + 0.004
    up_secs = []
    for k in range(25):
        u_z = k / 24.0
        z = z0 + (z1 - z0) * u_z
        cx, cy, rx, ry = sample_shaft(z)
        up_secs.append([
            Vector((cx + rx * 1.01 * math.cos(2 * math.pi * j / 28),
                    cy + ry * 1.01 * math.sin(2 * math.pi * j / 28), z))
            for j in range(28)
        ])
    add_lofted_solid(bm, uv, up_secs, mat_idx=0, smooth=True, uv_tiles=(1.5, 2.5))

    # 3 Heavy Forged-Iron Barrel Hoops (Z = 16.0, 27.5, 39.0 cm)
    h_prof = [(0.0, -0.0012), (0.14, 0.0036), (0.40, 0.0042), (0.60, 0.0042), (0.86, 0.0036), (1.0, -0.0012)]
    for zc in (0.160, 0.275, 0.390):
        add_collar_along(bm, uv, zc - 0.012, zc + 0.012, h_prof, mat_idx=1, n_seg=32, rx_mul=1.01, ry_mul=1.01, smooth=False)

    # Twin Forged-Iron Riveted Langet Cheek Straps along +/-Y flanks (Z in [13.5, 43.0] cm)
    for sy in (-1.0, 1.0):
        strap_secs = []
        for k in range(17):
            z = 0.135 + (0.430 - 0.135) * (k / 16.0)
            cx, cy, rx, ry = sample_shaft(z)
            yc = cy + sy * (ry * 1.01 + 0.0016)
            hw = 0.0085
            ht = 0.0024
            strap_secs.append([
                Vector((cx - hw, yc - ht, z)),
                Vector((cx + hw, yc - ht, z)),
                Vector((cx + hw, yc + ht, z)),
                Vector((cx - hw, yc + ht, z)),
            ])
        s_faces = add_lofted_solid(bm, uv, strap_secs, mat_idx=1, smooth=False, uv_tiles=(0.5, 2.0))
        apply_box_uv(s_faces, uv, scale=16.0)
        # 5 Forged iron dome rivets per langet strap
        for zr in (0.160, 0.218, 0.275, 0.332, 0.390):
            cx, cy, rx, ry = sample_shaft(zr)
            p = Vector((cx, cy + sy * (ry * 1.01 + 0.0036), zr))
            add_rivet(bm, uv, p, Vector((0.0, sy, 0.0)), 0.0030, 0.0026, mat_idx=1)

    # Charred Ironwood lower butt + armored forged-iron pommel cap
    lo_secs = []
    for k in range(9):
        u_z = k / 8.0
        z = -0.115 + (Z_BOT + 0.004 - (-0.115)) * u_z
        cx, cy, rx, ry = sample_shaft(z)
        lo_secs.append([
            Vector((cx + rx * 0.99 * math.cos(2 * math.pi * j / 24),
                    cy + ry * 0.99 * math.sin(2 * math.pi * j / 24), z))
            for j in range(24)
        ])
    add_lofted_solid(bm, uv, lo_secs, mat_idx=0, smooth=True, uv_tiles=(1.4, 0.8))

    cap_secs = []
    for z, sc in ((-0.134, 0.62), (-0.128, 1.05), (-0.106, 1.08), (-0.098, 1.02)):
        cx, cy, rx, ry = sample_shaft(z)
        cap_secs.append([
            Vector((cx + rx * sc * math.cos(2 * math.pi * j / 16),
                    cy + ry * sc * math.sin(2 * math.pi * j / 16), z))
            for j in range(16)
        ])
    add_lofted_solid(bm, uv, cap_secs, mat_idx=1, smooth=False, uv_tiles=(1.4, 0.8))

    return finalize_mesh("SM_Axe_shaft_ironbound_haft", bm, [mat_ironwood, mat_iron])


def audit_hand_clearance(grip_objs: list, hands_verts, hands_faces) -> dict:
    """Exact BVH penetration audit of right hand vs each grip (percentage of hand verts inside grip mesh)."""
    h_bm = bmesh.new()
    bvs = [h_bm.verts.new(v) for v in hands_verts]
    for f in hands_faces:
        try:
            h_bm.faces.new([bvs[i] for i in f])
        except ValueError:
            pass
    # Only check right-hand verts in grip band Z in [-7.5, +12.5] cm and radial < 7 cm
    probe_pts = [
        Vector(v) for v in hands_verts
        if -0.075 <= v[2] <= 0.125 and math.hypot(v[0], v[1]) <= 0.070
    ]
    h_bm.free()

    res = {}
    for obj in grip_objs:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bvh = BVHTree.FromBMesh(bm)
        inside = 0
        max_pen_mm = 0.0
        for p in probe_pts:
            loc, nrm, _, dist = bvh.find_nearest(p)
            if loc is not None and (p - loc).dot(nrm) < 0.0:
                inside += 1
                max_pen_mm = max(max_pen_mm, dist * 1000.0)
        bm.free()
        res[obj.name] = {
            "hand_verts_checked": len(probe_pts),
            "inside_verts": inside,
            "inside_pct": round(100.0 * inside / max(1, len(probe_pts)), 2),
            "max_pen_mm": round(max_pen_mm, 2),
        }
    return res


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
        "tris": tris,
        "uv_layers": [u.name for u in me.uv_layers],
        "materials": [m.name for m in me.materials if m],
        "bounds_cm_min": [round(min(xs) * 100, 3), round(min(ys) * 100, 3), round(min(zs) * 100, 3)],
        "bounds_cm_max": [round(max(xs) * 100, 3), round(max(ys) * 100, 3), round(max(zs) * 100, 3)],
    }


def main():
    # 1. Extract factory BattleAxe mesh & posed 1P hands from BattleAxe_SingleHand_Split.blend
    bpy.ops.wm.open_mainfile(filepath=str(SPLIT_BLEND))
    scene = bpy.context.scene
    rig = bpy.data.objects["SK_Harvest_Axe_Rig"]
    axe = bpy.data.objects["Harvest_Axe"]
    arms = bpy.data.objects["SK_Manny_Arms_Export"]

    wpn_rest = rig.matrix_world @ rig.data.bones["WPN_root"].matrix_local
    to_wpn = wpn_rest.inverted() @ axe.matrix_world
    me_src = axe.data
    uv_src = me_src.uv_layers.active
    src_verts = [to_wpn @ v.co for v in me_src.vertices]
    src_polys = [list(p.vertices) for p in me_src.polygons]
    src_uvs = [[tuple(uv_src.data[li].uv) for li in p.loop_indices] for p in me_src.polygons]
    src_mats = [int(p.material_index) for p in me_src.polygons]

    # Posed 1P Manny hands in Idle frame 0
    idle_act = next((a for a in bpy.data.actions if "Idle" in a.name), None)
    if idle_act:
        rig.animation_data_create()
        rig.animation_data.action = idle_act
        if hasattr(idle_act, "slots") and idle_act.slots:
            rig.animation_data.action_slot = idle_act.slots[0]
    scene.frame_set(0)
    deps = bpy.context.evaluated_depsgraph_get()
    rig_ev = rig.evaluated_get(deps)
    arms_ev = arms.evaluated_get(deps)
    arms_me = arms_ev.to_mesh()
    wpn_pose = rig_ev.matrix_world @ rig_ev.pose.bones["WPN_root"].matrix
    to_wpn_pose = wpn_pose.inverted() @ arms_ev.matrix_world
    hands_verts = [tuple(to_wpn_pose @ v.co) for v in arms_me.vertices]
    hands_faces = [tuple(p.vertices) for p in arms_me.polygons]
    arms_ev.to_mesh_clear()

    # 2. Build clean AxeMods_Master.blend
    bpy.ops.wm.read_factory_settings(use_empty=True)

    mat_wood = make_battle_axe_material("Wood")
    mat_metal = make_battle_axe_material("Metal")
    mat_shaft_wood = make_battle_axe_material("ShaftWood")

    mat_leather = make_pbr_material("M_PickaxeGrip_Leather", "T_PickaxeGrip_Leather", ao_str=0.45)
    mat_bronze = make_pbr_material("M_PickaxeGrip_Bronze", "T_PickaxeGrip_Bronze", ao_str=0.40)
    mat_linen = make_pbr_material("M_PickaxeGrip_Linen", "T_PickaxeGrip_Linen", ao_str=0.42)
    mat_braided = make_pbr_material("M_PickaxeGrip_Braided", "T_PickaxeGrip_Braided", ao_str=0.45)
    mat_iron = make_pbr_material("M_PickaxeGrip_ForgedIron", "T_PickaxeGrip_ForgedIron", ao_str=0.42)
    mat_stitch = make_solid_material("M_PickaxeGrip_Stitch", (0.76, 0.68, 0.52, 1.0), rough=0.72, metal=0.0)
    mat_ochre = make_solid_material("M_PickaxeGrip_OchreBand", (0.58, 0.34, 0.12, 1.0), rough=0.78, metal=0.0)

    mat_walnut = make_pbr_material("M_PickaxeShaft_Walnut", "T_PickaxeShaft_Walnut", uv_map="UVMap_Shaft", ao_str=0.40)
    mat_ash = make_pbr_material("M_PickaxeShaft_Ash", "T_PickaxeShaft_Ash", uv_map="UVMap_Shaft", ao_str=0.35)
    mat_ironwood = make_pbr_material("M_PickaxeShaft_Ironwood", "T_PickaxeShaft_Ironwood", uv_map="UVMap_Shaft", ao_str=0.45)

    # Factory 3-part split
    head_fac, qa_hf = slice_factory_part(src_verts, src_polys, src_uvs, src_mats, "SM_Axe_head_factory", [(Z_TOP, 0.70)], mat_wood, mat_metal)
    shaft_fac, qa_sf = slice_factory_part(src_verts, src_polys, src_uvs, src_mats, "SM_Axe_shaft_factory", [(-0.20, Z_BOT), (Z_MID, Z_TOP)], mat_wood, mat_metal)
    grip_fac, qa_gf = slice_factory_part(src_verts, src_polys, src_uvs, src_mats, "SM_Axe_grip_factory", [(Z_BOT, Z_MID)], mat_wood, mat_metal, mat_shaft_wood=mat_shaft_wood, extra_shaft_wood_cuff=True)

    # 3 Custom Grips
    g_cush, qa_gc = build_axe_grip_cushion_wrap(mat_shaft_wood, mat_leather, mat_bronze, mat_stitch)
    g_quick, qa_gq = build_axe_grip_quick_hands(mat_shaft_wood, mat_linen, mat_leather, mat_ochre)
    g_firm, qa_gfi = build_axe_grip_firm_hands(mat_shaft_wood, mat_braided, mat_iron)

    # 3 Custom Shafts
    s_long, qa_sl = build_axe_shaft_long_haft(mat_walnut, mat_iron, mat_bronze)
    s_ash, qa_sa = build_axe_shaft_ash_haft(mat_ash, mat_bronze)
    s_iron, qa_si = build_axe_shaft_ironbound_haft(mat_ironwood, mat_iron)

    # Hand clearance audit across all 4 grips!
    clearance = audit_hand_clearance([grip_fac, g_cush, g_quick, g_firm], hands_verts, hands_faces)
    (REVIEW_DIR / "axe_hand_clearance_report.json").write_text(json.dumps(clearance, indent=2, ensure_ascii=False), encoding="utf-8")

    exports = []
    for obj, qa in (
        (head_fac, qa_hf),
        (shaft_fac, qa_sf),
        (grip_fac, qa_gf),
        (g_cush, qa_gc),
        (g_quick, qa_gq),
        (g_firm, qa_gfi),
        (s_long, qa_sl),
        (s_ash, qa_sa),
        (s_iron, qa_si),
    ):
        info = export_fbx(obj, f"{obj.name}.fbx")
        info["qa"] = qa
        exports.append(info)

    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
    manifest = {"master_blend": str(MASTER_BLEND), "clearance": clearance, "exports": exports}
    (OUT_ROOT / "axe_grips_shafts_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"clearance": clearance, "count": len(exports)}, indent=2, ensure_ascii=False))
    for e in exports:
        print(f"  {e['name']:30s} tris={e['tris']:5d} uvs={e['uv_layers']} mats={e['materials']} z=[{e['bounds_cm_min'][2]:.2f},{e['bounds_cm_max'][2]:.2f}]")
    print("AXE_GRIPS_AND_SHAFTS_OK")


if __name__ == "__main__":
    main()
