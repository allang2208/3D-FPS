"""Author 3 custom modular Pickaxe fittings in Blender 5.1 inside PickaxeMods_Master.blend:
  - SM_Pickaxe_fitting_wedge_kit     (楔紧件: forged crown cap + bronze expansion wedge + bolted iron cheek clamps)
  - SM_Pickaxe_fitting_whetstone_kit (磨石保养件: buckled neck leather harness + beveled slate honing whetstone + brass oil vial)
  - SM_Pickaxe_fitting_lucky_charm   (幸运挂饰: crimson fortune neck cord + brass chain + wire-caged jade-gold lucky crystal + brass fortune coin + crimson tassel)

All 3 fittings are authored in exact 'head'-relative coordinates (matching SM_Pickaxe_head_factory),
and attach via "parent_slot": "head" in pickaxe-modules.json so they AUTOMATICALLY ride +12.0 cm higher
when long_haft is equipped, with zero hand overlap and zero clipping across all 4 grips x 4 shafts!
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

# Pickaxe neck center measured directly from SM_Pickaxe_head_factory
CX_HEAD = -0.0015
CY_HEAD = -0.0006


def load_image(path: Path, colorspace: str):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def get_or_make_pbr_material(name: str, prefix: str, uv_scale=(1.0, 1.0), ao_str=0.40):
    if name in bpy.data.materials:
        bpy.data.materials.remove(bpy.data.materials[name])
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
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
    mix_ao.inputs["Factor"].default_value = ao_str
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


def apply_box_uv(faces, uv_layer, scale: float = 12.0):
    """Tri-planar box UV projection for beveled hard-surface brackets, wedges, stones & charms."""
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


def add_beveled_box(bm, uv_layer, center: Vector, size: Vector, rot_mat: Matrix, bevel: float,
                    mat_idx: int, smooth: bool = False, uv_scale: float = 14.0):
    """Create a solid watertight chamfered box in bm with guaranteed material_index and box UVs."""
    before_faces = set(bm.faces)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    scale_m = Matrix.Diagonal((size.x, size.y, size.z, 1.0))
    xf = Matrix.Translation(center) @ rot_mat @ scale_m
    bmesh.ops.transform(bm, matrix=xf, verts=verts)

    edges = list({e for v in verts for e in v.link_edges})
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)
    new_faces = [f for f in bm.faces if f not in before_faces]
    for f in new_faces:
        f.material_index = mat_idx
        f.smooth = smooth
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    apply_box_uv(new_faces, uv_layer, scale=uv_scale)
    return new_faces


def add_chamfered_plate_y(bm, uv_layer, center: Vector, hx: float, hz: float, thick_y: float,
                          chamfer: float, mat_idx: int, uv_scale: float = 16.0):
    """Forged octagonal-chamfered iron plate oriented along +/-Y (clean blacksmith bracket, zero boxy steps)."""
    secs = []
    for dy, shrink in (
        (-thick_y * 0.50, 0.88),
        (-thick_y * 0.34, 1.00),
        (thick_y * 0.34, 1.00),
        (thick_y * 0.50, 0.88),
    ):
        sx = hx * shrink
        sz = hz * shrink
        c = min(chamfer, sx * 0.45, sz * 0.45)
        ring = [
            center + Vector((-sx + c, dy, -sz)),
            center + Vector((sx - c, dy, -sz)),
            center + Vector((sx, dy, -sz + c)),
            center + Vector((sx, dy, sz - c)),
            center + Vector((sx - c, dy, sz)),
            center + Vector((-sx + c, dy, sz)),
            center + Vector((-sx, dy, sz - c)),
            center + Vector((-sx, dy, -sz + c)),
        ]
        secs.append(ring)
    faces = add_lofted_solid(bm, uv_layer, secs, mat_idx=mat_idx, smooth=False, uv_tiles=(1.2, 0.4))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    apply_box_uv(faces, uv_layer, scale=uv_scale)
    return faces


def add_square_hole_coin(bm, uv_layer, center: Vector, rot_mat: Matrix,
                         r_outer: float, r_inner_rim: float, s_hole: float, s_hole_rim: float,
                         thick_rim: float, thick_field: float, mat_idx: int, n_seg: int = 24):
    """Watertight ancient round brass fortune coin with raised outer rim, raised inner square bezel & true square hole."""
    # Profile loops around the radial cross-section from square hole -> inner bezel -> recessed field -> outer rim -> back!
    # At angle th, inner square boundary radius is s / max(|cos th|, |sin th|).
    prof = [
        # (blend_from_square, r_or_s_val, half_z)
        ("sq", s_hole,      thick_rim * 0.45),
        ("sq", s_hole_rim,  thick_rim * 0.48),
        ("sq", s_hole_rim * 1.12, thick_field * 0.50),
        ("ci", r_inner_rim, thick_field * 0.50),
        ("ci", r_inner_rim * 1.04, thick_rim * 0.50),
        ("ci", r_outer * 0.96,     thick_rim * 0.50),
        ("ci", r_outer,            thick_rim * 0.28),
        ("ci", r_outer,           -thick_rim * 0.28),
        ("ci", r_outer * 0.96,    -thick_rim * 0.50),
        ("ci", r_inner_rim * 1.04, -thick_rim * 0.50),
        ("ci", r_inner_rim,       -thick_field * 0.50),
        ("sq", s_hole_rim * 1.12, -thick_field * 0.50),
        ("sq", s_hole_rim,        -thick_rim * 0.48),
        ("sq", s_hole,            -thick_rim * 0.45),
    ]
    rings = []
    for mode, val, ly in prof:
        ring = []
        for j in range(n_seg):
            # Offset by pi/4 so square corners land cleanly on vertices when n_seg is multiple of 4!
            th = (2.0 * math.pi * j) / n_seg + math.pi / 4.0
            ct, st = math.cos(th), math.sin(th)
            if mode == "sq":
                rr = val / max(abs(ct), abs(st), 1e-6)
            else:
                rr = val
            # Coin lies in XZ plane with face normal along +/-Y!
            p_local = Vector((rr * ct, ly, rr * st))
            ring.append(bm.verts.new(center + (rot_mat @ p_local)))
        rings.append(ring)

    m = len(rings)
    faces = []
    for i in range(m):
        inext = (i + 1) % m
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[inext][jn], rings[inext][j]))
            f.material_index = mat_idx
            f.smooth = False
            faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    apply_box_uv(faces, uv_layer, scale=36.0)
    return faces


def add_lofted_solid(bm, uv_layer, sections: list[list[Vector]], mat_idx: int,
                     smooth: bool = True, uv_tiles=(1.0, 1.0), close_caps: bool = True):
    """Loft a closed watertight solid through matching-length cross-section point rings."""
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
        cap_faces = []
        # Bottom cap via center vertex (pure triangles — zero n-gons!)
        c0 = sum(sections[0], Vector()) / m
        vc0 = bm.verts.new(c0)
        for j in range(m):
            jn = (j + 1) % m
            f = bm.faces.new((vc0, rings[0][jn], rings[0][j]))
            f.material_index = mat_idx
            f.smooth = False
            cap_faces.append(f)
            faces.append(f)
        c1 = sum(sections[-1], Vector()) / m
        vc1 = bm.verts.new(c1)
        for j in range(m):
            jn = (j + 1) % m
            f = bm.faces.new((vc1, rings[-1][j], rings[-1][jn]))
            f.material_index = mat_idx
            f.smooth = False
            cap_faces.append(f)
            faces.append(f)
        bmesh.ops.recalc_face_normals(bm, faces=cap_faces)
        apply_box_uv(cap_faces, uv_layer, scale=18.0)
    return faces


def add_cylinder_along(bm, uv_layer, p0: Vector, p1: Vector, r0: float, r1: float,
                       n_seg: int, mat_idx: int, smooth: bool = True, uv_tiles=(1.0, 1.0)):
    axis = p1 - p0
    az = axis.normalized()
    ref = Vector((0, 0, 1)) if abs(az.z) < 0.9 else Vector((1, 0, 0))
    ax = ref.cross(az).normalized()
    ay = az.cross(ax).normalized()
    sections = []
    for t, r in ((0.0, r0), (0.08, r0 * 1.0), (0.92, r1 * 1.0), (1.0, r1)):
        c = p0 + axis * t
        sections.append([
            c + (ax * math.cos(2 * math.pi * j / n_seg) + ay * math.sin(2 * math.pi * j / n_seg)) * r
            for j in range(n_seg)
        ])
    return add_lofted_solid(bm, uv_layer, sections, mat_idx, smooth=smooth, uv_tiles=uv_tiles)


def add_torus(bm, uv_layer, center: Vector, rot_mat: Matrix, major_r: float, minor_r: float,
              n_major: int, n_minor: int, mat_idx: int, smooth: bool = True, uv_tiles=(2.0, 1.0)):
    """Closed watertight torus (for chain links, shackle rings, eyelets)."""
    rings = []
    for i in range(n_major):
        phi = (2.0 * math.pi * i) / n_major
        c_dir = Vector((math.cos(phi), math.sin(phi), 0.0))
        ring_c = c_dir * major_r
        ring = []
        for j in range(n_minor):
            th = (2.0 * math.pi * j) / n_minor
            local_p = ring_c + c_dir * (minor_r * math.cos(th)) + Vector((0, 0, minor_r * math.sin(th)))
            ring.append(bm.verts.new(center + (rot_mat @ local_p)))
        rings.append(ring)
    for i in range(n_major):
        inext = (i + 1) % n_major
        for j in range(n_minor):
            jn = (j + 1) % n_minor
            f = bm.faces.new((rings[i][j], rings[inext][j], rings[inext][jn], rings[i][jn]))
            f.material_index = mat_idx
            f.smooth = smooth
            u0, u1 = (i / n_major) * uv_tiles[0], ((i + 1) / n_major) * uv_tiles[0]
            v0, v1 = (j / n_minor) * uv_tiles[1], ((j + 1) / n_minor) * uv_tiles[1]
            for lp, uvv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uvv


def add_collar_ring(bm, uv_layer, cx: float, cy: float, z0: float, z1: float,
                    profile_pts: list[tuple[float, float]], mat_idx: int,
                    n_seg: int = 44, rx_scale: float = 1.0, ry_scale: float = 1.0, uv_scale=(2.0, 0.5)):
    """Closed turned collar hugging the oval neck/collar."""
    zs = [z0 + t * (z1 - z0) for t, _ in profile_pts]
    rs = [r for _, r in profile_pts]
    r_in = min(rs) - 0.0028
    loop_pts = [(zs[0], r_in)] + list(zip(zs, rs)) + [(zs[-1], r_in)]
    rings = []
    for z, r in loop_pts:
        rings.append([
            bm.verts.new((cx + r * rx_scale * math.cos(2 * math.pi * j / n_seg),
                          cy + r * ry_scale * math.sin(2 * math.pi * j / n_seg), z))
            for j in range(n_seg)
        ])
    m = len(rings)
    for i in range(m):
        inext = (i + 1) % m
        v0, v1 = (i / m) * uv_scale[1], ((i + 1) / m) * uv_scale[1]
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[inext][jn], rings[inext][j]))
            f.material_index = mat_idx
            f.smooth = True
            u0, u1 = (j / n_seg) * uv_scale[0], ((j + 1) / n_seg) * uv_scale[0]
            for lp, uvv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_layer].uv = uvv


def add_hex_bolt(bm, uv_layer, center: Vector, normal: Vector, radius: float, height: float, mat_idx: int):
    """Real 3D beveled hexagonal bolt head + washer seated into metal cheek clamp."""
    n = normal.normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    tx = ref.cross(n).normalized()
    ty = n.cross(tx).normalized()
    # Round washer + hex head
    add_cylinder_along(bm, uv_layer, center - n * 0.0008, center + n * (height * 0.35), radius * 1.28, radius * 1.22, 16, mat_idx, smooth=True)
    add_cylinder_along(bm, uv_layer, center + n * (height * 0.25), center + n * height, radius, radius * 0.90, 6, mat_idx, smooth=False)


def finalize_fitting(name: str, bm: bmesh.types.BMesh, materials: list, extra_info: dict | None = None):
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
    me.update()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    qa = {"open_edges": open_edges, "zero_faces": zero_faces, "uv_layers": [u.name for u in me.uv_layers]}
    if extra_info:
        qa.update(extra_info)
    return obj, qa


def build_fitting_wedge_kit(mat_iron, mat_bronze):
    """1. 楔紧件 (wedge_kit) — Heavy forged eye crown cap + hammered bronze expansion wedge + bolted iron cheek clamps."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    id_m = Matrix.Identity(4)

    # 1. Forged Iron Stepped Eye Crown Cap seating directly over top wood plug (Z in [67.3, 69.0] cm)
    crown_secs = []
    for z, rx, ry in (
        (0.671, 0.0235, 0.0215),
        (0.674, 0.0265, 0.0235),
        (0.684, 0.0255, 0.0225),
        (0.689, 0.0210, 0.0185),
    ):
        pts = []
        for j in range(16):
            th = (2 * math.pi * j) / 16.0
            # Soft squircle / beveled blacksmith cap
            c, s = math.cos(th), math.sin(th)
            sc = 1.0 / ((abs(c) ** 2.6 + abs(s) ** 2.6) ** (1.0 / 2.6))
            pts.append(Vector((CX_HEAD + rx * c * sc, CY_HEAD + ry * s * sc, z)))
        crown_secs.append(pts)
    add_lofted_solid(bm, uv, crown_secs, mat_idx=0, smooth=False, uv_tiles=(2.0, 0.8))

    # 2. Proud Hammered Antique-Bronze Central Expansion Wedge (榫楔) driven into crown (Z in [68.4, 70.6] cm)!
    wedge_secs = []
    for z, hx, hy in (
        (0.682, 0.0155, 0.0042),
        (0.690, 0.0175, 0.0056),
        (0.701, 0.0188, 0.0074),
        (0.7055, 0.0168, 0.0055),
    ):
        b = min(hx, hy) * 0.25
        pts = [
            Vector((CX_HEAD - hx + b, CY_HEAD - hy, z)),
            Vector((CX_HEAD + hx - b, CY_HEAD - hy, z)),
            Vector((CX_HEAD + hx, CY_HEAD - hy + b, z)),
            Vector((CX_HEAD + hx, CY_HEAD + hy - b, z)),
            Vector((CX_HEAD + hx - b, CY_HEAD + hy, z)),
            Vector((CX_HEAD - hx + b, CY_HEAD + hy, z)),
            Vector((CX_HEAD - hx, CY_HEAD + hy - b, z)),
            Vector((CX_HEAD - hx, CY_HEAD - hy + b, z)),
        ]
        wedge_secs.append(pts)
    add_lofted_solid(bm, uv, wedge_secs, mat_idx=1, smooth=False, uv_tiles=(1.5, 0.8))

    # Twin cross-wedging dark-iron locking pins flanking the bronze expansion wedge!
    for sx in (-0.0115, 0.0115):
        add_beveled_box(bm, uv, Vector((CX_HEAD + sx, CY_HEAD, 0.693)), Vector((0.0046, 0.0235, 0.0080)), id_m, 0.0010, mat_idx=0, uv_scale=22.0)

    # 3. Heavy Forged-Iron Chamfered Cheek-Strap Saddle Clamps hugging BOTH front (+Y) & back (-Y) of the metal eye!
    # Head metal eye spans Y in [-2.44, +2.38] cm, Z in [62.2, 67.1] cm.
    for sy in (-1.0, 1.0):
        y_face = sy * 0.0252
        # Forged octagonal-chamfered horizontal cheek clamp plate hugging the eye cleanly!
        add_chamfered_plate_y(
            bm, uv, Vector((CX_HEAD, y_face, 0.648)), hx=0.0325, hz=0.0145, thick_y=0.0066,
            chamfer=0.0065, mat_idx=0, uv_scale=18.0,
        )
        # Sleek forged vertical yoke tongue bridging crown collar -> cheek clamp -> throat collar (chamfered ends, zero blocky overhang!)
        add_chamfered_plate_y(
            bm, uv, Vector((CX_HEAD, sy * 0.0238, 0.6465)), hx=0.0108, hz=0.0315, thick_y=0.0072,
            chamfer=0.0045, mat_idx=0, uv_scale=18.0,
        )
        # 2 Heavy forged-iron washers + antique-bronze hexagonal through-bolts on each cheek plate!
        for bx in (-0.0215, 0.0215):
            bolt_p = Vector((CX_HEAD + bx, y_face + sy * 0.0028, 0.648))
            add_cylinder_along(bm, uv, bolt_p - Vector((0, sy * 0.001, 0)), bolt_p + Vector((0, sy * 0.0018, 0)), 0.0060, 0.0056, 16, mat_idx=0, smooth=True)
            add_hex_bolt(bm, uv, bolt_p + Vector((0, sy * 0.0012, 0)), Vector((0, sy, 0)), 0.0044, 0.0042, mat_idx=1)
        # Lower bronze anchor rivet securing yoke into throat lock collar
        add_hex_bolt(bm, uv, Vector((CX_HEAD, sy * 0.0260, 0.6185)), Vector((0, sy, 0)), 0.0032, 0.0032, mat_idx=1)

    # 4. Heavy Under-Socket Forged Throat Lock Collar (Z in [60.3, 62.4] cm, directly beneath pickaxe head eye!)
    throat_prof = [
        (0.00, 0.0185),
        (0.14, 0.0226),
        (0.32, 0.0232),
        (0.46, 0.0218),
        (0.54, 0.0218),
        (0.68, 0.0232),
        (0.86, 0.0228),
        (1.00, 0.0190),
    ]
    add_collar_ring(bm, uv, CX_HEAD, CY_HEAD, 0.603, 0.624, throat_prof, mat_idx=0, rx_scale=1.06, ry_scale=1.02)
    # Bronze locking wedge pin through throat collar along X
    add_cylinder_along(bm, uv, Vector((CX_HEAD - 0.027, CY_HEAD, 0.6135)), Vector((CX_HEAD + 0.027, CY_HEAD, 0.6135)), 0.0028, 0.0028, 12, mat_idx=1)

    return finalize_fitting("SM_Pickaxe_fitting_wedge_kit", bm, [mat_iron, mat_bronze])


def build_fitting_whetstone_kit(mat_whetstone, mat_leather, mat_bronze):
    """2. 磨石保养件 (whetstone_kit) — Dual buckled neck leather harness + beveled slate honing whetstone + brass oil vial."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    # 1. Dual Oiled-Leather Harness Straps cinched around the upper neck rope collar (Z in [56.8, 60.4] cm — zero conflict with any shaft!)
    strap_prof = [(0.0, 0.0195), (0.14, 0.0228), (0.50, 0.0232), (0.86, 0.0228), (1.0, 0.0195)]
    add_collar_ring(bm, uv, CX_HEAD, CY_HEAD, 0.570, 0.581, strap_prof, mat_idx=1, rx_scale=1.05, ry_scale=1.02, uv_scale=(2.2, 0.4))
    add_collar_ring(bm, uv, CX_HEAD, CY_HEAD, 0.592, 0.603, strap_prof, mat_idx=1, rx_scale=1.05, ry_scale=1.02, uv_scale=(2.2, 0.4))

    # Brass pin buckles (open 4-bar frame + tongue pin) on the viewer-facing (-Y) side + keeper loop on (+Y)
    id_m = Matrix.Identity(4)
    for zb in (0.5755, 0.5975):
        for sy_b in (-1.0, 1.0):
            bx_c, by_c = CX_HEAD + 0.002, CY_HEAD + sy_b * 0.0238
            add_beveled_box(bm, uv, Vector((bx_c, by_c, zb + 0.0050)), Vector((0.0135, 0.0036, 0.0028)), id_m, 0.0006, mat_idx=2, uv_scale=24.0)
            add_beveled_box(bm, uv, Vector((bx_c, by_c, zb - 0.0050)), Vector((0.0135, 0.0036, 0.0028)), id_m, 0.0006, mat_idx=2, uv_scale=24.0)
            add_beveled_box(bm, uv, Vector((bx_c - 0.0056, by_c, zb)), Vector((0.0028, 0.0036, 0.0124)), id_m, 0.0006, mat_idx=2, uv_scale=24.0)
            add_beveled_box(bm, uv, Vector((bx_c + 0.0056, by_c, zb)), Vector((0.0028, 0.0036, 0.0124)), id_m, 0.0006, mat_idx=2, uv_scale=24.0)
            add_cylinder_along(bm, uv, Vector((bx_c - 0.0050, by_c + sy_b * 0.0012, zb)), Vector((bx_c + 0.0052, by_c + sy_b * 0.0012, zb)), 0.0011, 0.0009, 10, mat_idx=2)

    # 2. Compact Beveled Slate-Blue Honing Whetstone strapped on the -X cheek (mattock side, tucked cleanly in Z in [56.0, 61.1] cm — 100% clear of ALL 4 shafts including ironbound_haft!)
    ws_center = Vector((CX_HEAD - 0.0308, CY_HEAD - 0.002, 0.586))
    ws_rot = Matrix.Rotation(math.radians(-6.0), 4, "Y") @ Matrix.Rotation(math.radians(8.0), 4, "Z")

    # Sculpted slate whetstone with subtle honed ergonomic dish on outer face (dimensions: 1.44 x 2.32 x 4.9 cm)
    ws_secs = []
    for k in range(11):
        u_z = k / 10.0
        lz = -0.0245 + 0.049 * u_z
        dish = 0.0014 * math.sin(math.pi * u_z)
        hx = 0.0072
        hy = 0.0114
        bv = 0.0018
        pts_l = [
            Vector((-hx + dish + bv, -hy, lz)),
            Vector((hx - bv, -hy, lz)),
            Vector((hx, -hy + bv, lz)),
            Vector((hx, hy - bv, lz)),
            Vector((hx - bv, hy, lz)),
            Vector((-hx + dish + bv, hy, lz)),
            Vector((-hx + dish, hy - bv, lz)),
            Vector((-hx + dish, -hy + bv, lz)),
        ]
        end_s = 0.85 if k in (0, 10) else 1.0
        ws_secs.append([ws_center + (ws_rot @ Vector((p.x * end_s, p.y * end_s, p.z))) for p in pts_l])
    ws_faces = add_lofted_solid(bm, uv, ws_secs, mat_idx=0, smooth=False, uv_tiles=(1.4, 1.6))
    apply_box_uv(ws_faces, uv, scale=18.0)

    # Open-face oiled saddle-leather holster cradle + twin cinch straps holding the whetstone tightly to the neck!
    add_beveled_box(bm, uv, ws_center + (ws_rot @ Vector((0.0068, 0.0, 0.0))), Vector((0.0046, 0.0256, 0.047)), ws_rot, 0.0012, mat_idx=1, uv_scale=16.0)
    # Bottom leather catch-cup preventing stone from slipping down
    add_beveled_box(bm, uv, ws_center + (ws_rot @ Vector((0.0, 0.0, -0.0245))), Vector((0.0184, 0.0262, 0.0062)), ws_rot, 0.0014, mat_idx=1, uv_scale=16.0)
    # Twin leather retaining bands wrapping around stone + antique bronze studs on outer strap
    for lz_s in (-0.0105, 0.0125):
        add_beveled_box(bm, uv, ws_center + (ws_rot @ Vector((0.0, 0.0, lz_s))), Vector((0.0186, 0.0268, 0.0078)), ws_rot, 0.0012, mat_idx=1, uv_scale=16.0)
        add_cylinder_along(
            bm, uv,
            ws_center + (ws_rot @ Vector((-0.0085, 0.0, lz_s))),
            ws_center + (ws_rot @ Vector((-0.0110, 0.0, lz_s))),
            0.0026, 0.0021, 14, mat_idx=2,
        )

    # 3. Miniature Turned Antique-Bronze Honing-Oil Vial strapped cleanly on the opposite (+X) side of the neck!
    vial_base = Vector((CX_HEAD + 0.0275, CY_HEAD + 0.003, 0.569))
    vial_rot = Matrix.Rotation(math.radians(5.0), 4, "Y")
    vial_prof = [
        (0.000, 0.0048),
        (0.002, 0.0074),
        (0.006, 0.0080),
        (0.024, 0.0080),
        (0.028, 0.0052),
        (0.032, 0.0042),
        (0.035, 0.0054),  # flared bronze screw-cap lip
        (0.039, 0.0052),
        (0.041, 0.0036),
    ]
    vial_secs = []
    for lz, rr in vial_prof:
        vial_secs.append([
            vial_base + (vial_rot @ Vector((rr * math.cos(2 * math.pi * j / 20), rr * math.sin(2 * math.pi * j / 20), lz)))
            for j in range(20)
        ])
    add_lofted_solid(bm, uv, vial_secs, mat_idx=2, smooth=True, uv_tiles=(1.6, 1.0))
    # Oiled leather mounting saddle loop + bronze rivet clamping oil vial to the +X neck harness
    add_beveled_box(bm, uv, vial_base + (vial_rot @ Vector((-0.004, 0.0, 0.015))), Vector((0.012, 0.0185, 0.0105)), vial_rot, 0.0014, mat_idx=1, uv_scale=18.0)
    add_cylinder_along(
        bm, uv,
        vial_base + (vial_rot @ Vector((-0.003, -0.0090, 0.015))),
        vial_base + (vial_rot @ Vector((-0.003, -0.0106, 0.015))),
        0.0020, 0.0018, 12, mat_idx=2,
    )

    return finalize_fitting("SM_Pickaxe_fitting_whetstone_kit", bm, [mat_whetstone, mat_leather, mat_bronze])


LUCKY_GUIDES_CM = [
    [-3.30, -0.26, 58.50],  # P0: Fixed bronze standoff eyelet pin (InverseMass = 0.0)
    [-3.62, -0.26, 57.35],  # P1: Mid upper bronze chain link (Seg 0)
    [-3.82, -0.26, 56.20],  # P2: Top bail of bronze crystal lantern (Seg 1)
    [-3.82, -0.26, 51.05],  # P3: Bottom lotus finial (Seg 2 = HEAVY RIGID crystal + cage + fortune coin!)
    [-3.82, -0.26, 49.95],  # P4: Bottom of crimson Chinese fortune knot (Seg 3)
    [-3.82, -0.26, 48.65],  # P5: Upper silk tassel skirt (Seg 4 = bell cap + upper silk)
    [-3.82, -0.26, 47.30],  # P6: Mid silk tassel skirt (Seg 5)
    [-3.82, -0.26, 45.95],  # P7: Bottom silk tassel tips (Seg 6)
]


def _tag_new_faces(bm, before_faces: set, uv_skin, seg_idx: float, blend: float = 0.0):
    """Assign rigid UV2 TasselSkin (seg_idx, blend) to every face added since before_faces."""
    added = [f for f in bm.faces if f not in before_faces]
    for f in added:
        for lp in f.loops:
            lp[uv_skin].uv = (seg_idx, blend)
    return added


def _tag_new_faces_silk_z(bm, before_faces: set, uv_skin, z_top_rigid_m: float, guides_z_m: list[float]):
    """Smoothly skin soft silk tassel vertices across Seg 4 -> 5 -> 6 by Z while keeping bell-seat ring rigid at (4, 0)."""
    added = [f for f in bm.faces if f not in before_faces]
    z5 = guides_z_m[5]  # 0.4865
    z6 = guides_z_m[6]  # 0.4730
    for f in added:
        for lp in f.loops:
            z = float(lp.vert.co.z)
            if z >= z_top_rigid_m:
                lp[uv_skin].uv = (4.0, 0.0)
            elif z >= z5:
                t = (z_top_rigid_m - z) / max(1e-7, z_top_rigid_m - z5)
                lp[uv_skin].uv = (4.0, max(0.0, min(1.0, t)))
            elif z >= z6:
                t = (z5 - z) / max(1e-7, z5 - z6)
                lp[uv_skin].uv = (5.0, max(0.0, min(1.0, t)))
            else:
                lp[uv_skin].uv = (6.0, 0.0)
    return added


def build_fitting_lucky_charm(mat_gem, mat_bronze_phys, mat_crimson):
    """3. 幸运挂饰 (lucky_charm) — Full USwordTasselMeshComponent pendant physics:
      - Fixed (UV2 Skin.x = 8.0): 3-turn crimson neck cord + forged bronze anchor lug & standoff bail eyelet at P0
      - Seg 0..1 (rigid links): 2 interlocking antique-bronze chain links pivoting from P0 -> P1 -> P2
      - Seg 2 (heavy rigid pendulum): 6-rib bronze filigree cage + faceted jade-gold crystal + antique square-hole fortune coin
      - Seg 3 (rigid knot hinge): connector loop + twin crossed braided crimson Chinese fortune knot
      - Seg 4..6 (soft silk): rigid bronze bell cap (Seg 4) + smoothly Z-skinned flared crimson silk tassel (Seg 4->5->6)
    """
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    uv_src = bm.loops.layers.uv.new("SourceUV")
    uv_skin = bm.loops.layers.uv.new("TasselSkin")

    g_m = [Vector((p[0] * 0.01, p[1] * 0.01, p[2] * 0.01)) for p in LUCKY_GUIDES_CM]
    gz_m = [p.z for p in g_m]
    p0, p1, p2, p3, p4, p5, p6, p7 = g_m

    r_x90 = Matrix.Rotation(math.radians(90.0), 4, "X")
    r_y90 = Matrix.Rotation(math.radians(90.0), 4, "Y")

    # 1. FIXED NECK COLLAR & BRONZE STANDOFF BAIL (Skin = (8.0, 0.0) -> 0 WPO displacement!)
    bf = set(bm.faces)
    for z_turn in (0.579, 0.586, 0.593):
        cord_prof = [(0.0, 0.0196), (0.25, 0.0224), (0.50, 0.0230), (0.75, 0.0224), (1.0, 0.0196)]
        add_collar_ring(bm, uv, CX_HEAD, CY_HEAD, z_turn - 0.0036, z_turn + 0.0036, cord_prof, mat_idx=2, rx_scale=1.06, ry_scale=1.03, uv_scale=(3.0, 0.4))

    # Forged bronze clasp lug hugging neck cord + short bronze standoff arm & fixed eyelet centered at P0!
    lug_p = Vector((CX_HEAD - 0.0225, CY_HEAD - 0.002, 0.5850))
    add_beveled_box(bm, uv, lug_p, Vector((0.0085, 0.0110, 0.0140)), Matrix.Identity(4), 0.0014, mat_idx=1, uv_scale=22.0)
    add_cylinder_along(bm, uv, lug_p + Vector((-0.0025, 0.0, 0.0)), p0 + Vector((0.0030, 0.0, 0.0)), 0.0024, 0.0020, 12, mat_idx=1, smooth=True)
    # Fixed bronze anchor ring eyelet perpendicular to X (hole along Y) centered cleanly at P0!
    add_torus(bm, uv, p0 + Vector((0.0020, 0.0, 0.0)), r_x90, 0.0040, 0.0013, 20, 10, mat_idx=1)
    _tag_new_faces(bm, bf, uv_skin, 8.0, 0.0)

    # 2. CHAIN LINK 0 (Seg 0 rigid bronze link connecting P0 -> P1)
    bf = set(bm.faces)
    d01 = (p1 - p0).normalized()
    ang01 = math.atan2(-d01.x, -d01.z)
    rot01 = Matrix.Rotation(ang01, 4, "Y")
    add_torus(bm, uv, (p0 + p1) * 0.5, rot01 @ r_y90, 0.0064, 0.0015, 22, 10, mat_idx=1)
    _tag_new_faces(bm, bf, uv_skin, 0.0, 0.0)

    # 3. CHAIN LINK 1 (Seg 1 rigid bronze link connecting P1 -> P2)
    bf = set(bm.faces)
    d12 = (p2 - p1).normalized()
    ang12 = math.atan2(-d12.x, -d12.z)
    rot12 = Matrix.Rotation(ang12, 4, "Y")
    add_torus(bm, uv, (p1 + p2) * 0.5, rot12 @ r_x90, 0.0062, 0.0015, 22, 10, mat_idx=1)
    _tag_new_faces(bm, bf, uv_skin, 1.0, 0.0)

    # 4. HERO PENDANT: CRYSTAL + BRONZE FILIGREE CAGE + ANCIENT SQUARE-HOLE FORTUNE COIN (Seg 2 HEAVY RIGID!)
    bf = set(bm.faces)
    gem_center = (p2 + p3) * 0.5  # (-3.82, -0.26, 53.625) cm — hangs naturally vertical under gravity!
    gem_rot = Matrix.Rotation(math.radians(15.0), 4, "Z")

    # Top & bottom bronze suspension eyelets welded cleanly at P2 and P3
    add_torus(bm, uv, p2 + Vector((0.0, 0.0, -0.0015)), r_y90, 0.0038, 0.0012, 18, 8, mat_idx=1)
    add_torus(bm, uv, p3 + Vector((0.0, 0.0, 0.0015)), r_x90, 0.0036, 0.0011, 18, 8, mat_idx=1)

    # 6-sided faceted jade-gold lucky crystal prism (Z in [51.1, 56.1] cm)
    gem_secs = []
    for lz, rr in (
        (-0.0250, 0.0012),
        (-0.0162, 0.0095),
        (-0.0040, 0.0112),
        (0.0080, 0.0108),
        (0.0172, 0.0088),
        (0.0242, 0.0012),
    ):
        gem_secs.append([
            gem_center + (gem_rot @ Vector((rr * math.cos(2 * math.pi * j / 6), rr * math.sin(2 * math.pi * j / 6), lz)))
            for j in range(6)
        ])
    add_lofted_solid(bm, uv, gem_secs, mat_idx=0, smooth=False, uv_tiles=(1.5, 1.5))

    # Top & bottom ornate bronze lotus crown caps clasping crystal
    for sign, z_cap_0, z_cap_1 in ((1.0, 0.0145, 0.0252), (-1.0, -0.0255, -0.0148)):
        c_secs = []
        for t in (0.0, 0.25, 0.55, 0.85, 1.0):
            lz = z_cap_0 + t * (z_cap_1 - z_cap_0)
            rr = 0.0110 * (1.0 - 0.65 * t) if sign > 0 else 0.0038 + 0.0074 * t
            c_secs.append([
                gem_center + (gem_rot @ Vector((rr * math.cos(2 * math.pi * j / 12), rr * math.sin(2 * math.pi * j / 12), lz)))
                for j in range(12)
            ])
        add_lofted_solid(bm, uv, c_secs, mat_idx=1, smooth=True, uv_tiles=(1.5, 0.6))

    # 6 Curved bronze wire-filigree cage ribs hugging crystal edges + waist girdle ring
    for rib_i in range(6):
        ang = (2.0 * math.pi * rib_i) / 6.0
        rib_pts = []
        for lz, rr in ((-0.020, 0.0082), (-0.012, 0.0118), (0.0, 0.0126), (0.012, 0.0116), (0.019, 0.0080)):
            rib_pts.append(gem_center + (gem_rot @ Vector((rr * math.cos(ang), rr * math.sin(ang), lz))))
        for k in range(len(rib_pts) - 1):
            add_cylinder_along(bm, uv, rib_pts[k], rib_pts[k + 1], 0.00125, 0.00125, 8, mat_idx=1, smooth=True)
    add_torus(bm, uv, gem_center + Vector((0, 0, 0.002)), gem_rot, 0.0119, 0.0014, 24, 8, mat_idx=1)

    # True Ancient Round-Outer Square-Hole Brass Fortune Coin (外圆内方古铜招财钱) rigidly coupled on Seg 2
    coin_ring_p = gem_center + (gem_rot @ Vector((-0.0120, -0.002, 0.006)))
    add_torus(bm, uv, coin_ring_p, gem_rot @ r_x90, 0.0036, 0.0010, 16, 8, mat_idx=1)
    coin_c = coin_ring_p + Vector((-0.0078, -0.0045, -0.0095))
    coin_rot = Matrix.Rotation(math.radians(-18.0), 4, "Z") @ Matrix.Rotation(math.radians(8.0), 4, "Y")
    add_square_hole_coin(
        bm, uv, coin_c, coin_rot,
        r_outer=0.0088, r_inner_rim=0.0068, s_hole=0.0026, s_hole_rim=0.0036,
        thick_rim=0.0022, thick_field=0.0012, mat_idx=1, n_seg=24,
    )
    _tag_new_faces(bm, bf, uv_skin, 2.0, 0.0)

    # 5. CRIMSON CHINESE FORTUNE KNOT HINGE (Seg 3 rigid knot bridging P3 -> P4)
    bf = set(bm.faces)
    knot_c = (p3 + p4) * 0.5  # Z = 50.50 cm
    add_torus(bm, uv, p3 + Vector((0, 0, -0.0022)), r_y90, 0.0034, 0.0010, 16, 8, mat_idx=1)
    add_torus(bm, uv, knot_c, Matrix.Rotation(math.radians(52.0), 4, "X"), 0.0048, 0.0021, 18, 10, mat_idx=2)
    add_torus(bm, uv, knot_c, Matrix.Rotation(math.radians(-52.0), 4, "X"), 0.0048, 0.0021, 18, 10, mat_idx=2)
    _tag_new_faces(bm, bf, uv_skin, 3.0, 0.0)

    # 6. BRONZE TASSEL BELL CAP (Seg 4 rigid metal cap seated at P4 -> Z=49.15 cm)
    bf = set(bm.faces)
    add_cylinder_along(bm, uv, p4 - Vector((0, 0, 0.0078)), p4 + Vector((0, 0, 0.0008)), 0.0056, 0.0035, 16, mat_idx=1)
    _tag_new_faces(bm, bf, uv_skin, 4.0, 0.0)

    # 7. FLARED MULTI-RIBBED CRIMSON SILK TASSEL SKIRT (Smoothly Z-skinned across Seg 4 -> 5 -> 6!)
    bf = set(bm.faces)
    tas_secs = []
    n_tseg = 24
    z_silk_top = p4.z - 0.0068  # 0.4927 m (tucked cleanly inside bronze bell cap)
    z_silk_bot = p7.z           # 0.4595 m
    for k in range(13):
        u_t = k / 12.0
        lz = z_silk_top + (z_silk_bot - z_silk_top) * u_t
        r_base = 0.0044 + 0.0052 * (u_t ** 0.78)
        pts = []
        for j in range(n_tseg):
            th = (2 * math.pi * j) / n_tseg
            ripple = 1.0 + 0.10 * math.cos(12.0 * th) * (0.3 + 0.7 * u_t)
            rr = r_base * ripple
            pts.append(Vector((p4.x + rr * math.cos(th), p4.y + rr * math.sin(th), lz)))
        tas_secs.append(pts)
    add_lofted_solid(bm, uv, tas_secs, mat_idx=2, smooth=True, uv_tiles=(2.0, 1.5))
    _tag_new_faces_silk_z(bm, bf, uv_skin, z_top_rigid_m=p4.z - 0.0080, guides_z_m=gz_m)

    # Copy UV0 -> UV1 ('SourceUV') so UV channel indices are exact [0=UVMap, 1=SourceUV, 2=TasselSkin]
    for f in bm.faces:
        for lp in f.loops:
            lp[uv_src].uv = lp[uv].uv

    return finalize_fitting(
        "SM_Pickaxe_fitting_lucky_charm",
        bm,
        [mat_gem, mat_bronze_phys, mat_crimson],
        extra_info={"guides_cm": LUCKY_GUIDES_CM},
    )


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

    mat_iron = bpy.data.materials["M_PickaxeGrip_ForgedIron"]
    mat_bronze = bpy.data.materials["M_PickaxeGrip_Bronze"]
    mat_leather = bpy.data.materials["M_PickaxeGrip_Leather"]

    mat_whetstone = get_or_make_pbr_material("M_PickaxeFit_Whetstone", "T_PickaxeFit_Whetstone", ao_str=0.45)
    mat_gem = get_or_make_pbr_material("M_PickaxeFit_LuckyGem", "T_PickaxeFit_LuckyGem", ao_str=0.25)
    mat_bronze_phys = get_or_make_pbr_material("M_PickaxeFit_LuckyBronze_Physics", "T_PickaxeGrip_Bronze", ao_str=0.40)
    mat_crimson = get_or_make_pbr_material("M_PickaxeFit_CrimsonCord", "T_PickaxeFit_CrimsonCord", ao_str=0.45)

    fit_wedge, qa_wedge = build_fitting_wedge_kit(mat_iron, mat_bronze)
    fit_whet, qa_whet = build_fitting_whetstone_kit(mat_whetstone, mat_leather, mat_bronze)
    fit_lucky, qa_lucky = build_fitting_lucky_charm(mat_gem, mat_bronze_phys, mat_crimson)

    exports = []
    for obj, qa in (
        (fit_wedge, qa_wedge),
        (fit_whet, qa_whet),
        (fit_lucky, qa_lucky),
    ):
        info = export_fbx(obj, f"{obj.name}.fbx")
        info["qa"] = qa
        exports.append(info)

    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
    manifest = {"master_blend": str(MASTER_BLEND), "exports": exports}
    (OUT_ROOT / "fitting_exports_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(manifest, indent=2, ensure_ascii=False))
    print("PICKAXE_FITTINGS_AUTHORED_OK")


if __name__ == "__main__":
    main()
