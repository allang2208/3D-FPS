"""Author all 3 custom modular Lumber Axe fittings inside AxeMods_Master.blend:
  - SM_Axe_fitting_wedge_kit     (楔紧件: forged crown cap + bronze expansion wedge + chamfered iron cheek clamps + bronze hex bolts + throat collar)
  - SM_Axe_fitting_whetstone_kit (磨石保养件: dual buckled oiled-leather neck straps + beveled blue-slate whetstone + turned bronze oil vial)
  - SM_Axe_fitting_lucky_charm   (幸运挂饰: 3-UV-channel [UVMap, SourceUV, TasselSkin] full USwordTasselMeshComponent 8-point WPO pendant physics!)

All 3 fittings are authored in exact 'head'-relative coordinates matching SM_Axe_head_factory,
and mount via "parent_slot": "head" in axe-modules.json so they AUTOMATICALLY ride +12.0 cm higher
when long_haft is equipped! Reuses all 2K PBR textures from PickaxeMods20261220 (+0.00 MB VRAM)."""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

OUT_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/AxeMods20261220")
MASTER_BLEND = OUT_ROOT / "AxeMods_Master.blend"
PICK_TEX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/PickaxeMods20261220/Textures")
EXPORT_DIR = OUT_ROOT / "Export"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

# Exact Axe neck & plug centers measured directly from BattleAxe_SingleHand_Split.blend
CX_NECK = 0.0202
CY_NECK = 0.0000
CX_PLUG = 0.0208
CY_PLUG = 0.0000

# 8-point natural gravity-hanging chain in Blender cm (UE space negates Y -> +0.20 cm!)
AXE_LUCKY_GUIDES_BLENDER_CM = [
    [-2.65, -0.20, 47.40],  # P0: Pin at fixed bronze standoff eyelet (InverseMass = 0.0)
    [-2.98, -0.20, 46.20],  # P1: Chain link 0 end (Seg 0 rigid bronze link)
    [-3.20, -0.20, 45.00],  # P2: Lantern top bail (Seg 1 rigid bronze link)
    [-3.20, -0.20, 39.60],  # P3: Lantern bottom finial (Seg 2 HEAVY RIGID crystal + bronze cage + fortune coin!)
    [-3.20, -0.20, 38.45],  # P4: Bottom of crimson Chinese fortune knot (Seg 3 rigid knot hinge)
    [-3.20, -0.20, 37.10],  # P5: Upper silk tassel skirt (Seg 4 bronze bell cap + upper silk)
    [-3.20, -0.20, 35.75],  # P6: Mid silk tassel skirt (Seg 5)
    [-3.20, -0.20, 34.40],  # P7: Bottom silk tassel tips (Seg 6)
]


def load_image(path: Path, colorspace: str):
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def get_or_make_pbr_material(name: str, prefix: str, ao_str: float = 0.40):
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
    bc = nt.nodes.new("ShaderNodeTexImage")
    bc.image = load_image(PICK_TEX_DIR / f"{prefix}_BaseColor.png", "sRGB")
    nt.links.new(tc.outputs["UV"], bc.inputs["Vector"])

    orm = nt.nodes.new("ShaderNodeTexImage")
    orm.image = load_image(PICK_TEX_DIR / f"{prefix}_ORM.png", "Non-Color")
    nt.links.new(tc.outputs["UV"], orm.inputs["Vector"])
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
    nt.links.new(tc.outputs["UV"], nrm.inputs["Vector"])
    nrm_node = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nrm.outputs["Color"], nrm_node.inputs["Color"])
    nt.links.new(nrm_node.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def apply_box_uv(faces, uv_layer, scale: float = 16.0):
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
                    mat_idx: int, smooth: bool = False, uv_scale: float = 16.0):
    before_faces = set(bm.faces)
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    xf = Matrix.Translation(center) @ rot_mat @ Matrix.Diagonal((size.x, size.y, size.z, 1.0))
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
        apply_box_uv(caps, uv_layer, scale=18.0)
    return faces


def add_chamfered_plate_y(bm, uv_layer, center: Vector, hx: float, hz: float, thick_y: float,
                          chamfer: float, mat_idx: int, uv_scale: float = 18.0):
    secs = []
    for dy, shrink in ((-thick_y * 0.50, 0.88), (-thick_y * 0.34, 1.00), (thick_y * 0.34, 1.00), (thick_y * 0.50, 0.88)):
        sx, sz = hx * shrink, hz * shrink
        c = min(chamfer, sx * 0.45, sz * 0.45)
        secs.append([
            center + Vector((-sx + c, dy, -sz)),
            center + Vector((sx - c, dy, -sz)),
            center + Vector((sx, dy, -sz + c)),
            center + Vector((sx, dy, sz - c)),
            center + Vector((sx - c, dy, sz)),
            center + Vector((-sx + c, dy, sz)),
            center + Vector((-sx, dy, sz - c)),
            center + Vector((-sx, dy, -sz + c)),
        ])
    faces = add_lofted_solid(bm, uv_layer, secs, mat_idx=mat_idx, smooth=False, uv_tiles=(1.2, 0.4))
    bmesh.ops.recalc_face_normals(bm, faces=faces)
    apply_box_uv(faces, uv_layer, scale=uv_scale)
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


def add_torus(bm, uv_layer, center: Vector, rot_mat: Matrix, major_r: float, minor_r: float,
              n_major: int, n_minor: int, mat_idx: int, smooth: bool = True, uv_tiles=(2.0, 1.0)):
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
                    n_seg: int = 44, rx_scale: float = 1.0, ry_scale: float = 1.0, uv_scale=(2.2, 0.5)):
    zs = [z0 + t * (z1 - z0) for t, _ in profile_pts]
    rs = [r for _, r in profile_pts]
    r_in = min(rs) - 0.0036
    loop = [(zs[0], r_in)] + list(zip(zs, rs)) + [(zs[-1], r_in)]
    rings = []
    for z, r in loop:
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
    n = normal.normalized()
    add_cylinder_along(bm, uv_layer, center - n * 0.0008, center + n * (height * 0.35), radius * 1.28, radius * 1.22, 16, mat_idx, smooth=True)
    add_cylinder_along(bm, uv_layer, center + n * (height * 0.25), center + n * height, radius, radius * 0.90, 6, mat_idx, smooth=False)


def add_square_hole_coin(bm, uv_layer, center: Vector, rot_mat: Matrix,
                         r_outer: float, r_inner_rim: float, s_hole: float, s_hole_rim: float,
                         thick_rim: float, thick_field: float, mat_idx: int, n_seg: int = 24):
    prof = [
        ("sq", s_hole,            thick_rim * 0.45),
        ("sq", s_hole_rim,        thick_rim * 0.48),
        ("sq", s_hole_rim * 1.12, thick_field * 0.50),
        ("ci", r_inner_rim,       thick_field * 0.50),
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
            th = (2.0 * math.pi * j) / n_seg + math.pi / 4.0
            ct, st = math.cos(th), math.sin(th)
            rr = (val / max(abs(ct), abs(st), 1e-6)) if mode == "sq" else val
            ring.append(bm.verts.new(center + (rot_mat @ Vector((rr * ct, ly, rr * st)))))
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


def build_axe_fitting_wedge_kit(mat_iron, mat_bronze):
    """1. 楔紧件 (wedge_kit) — Forged crown cap + bronze expansion wedge + octagonal bolted cheek clamps + under-eye lock collar."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    id_m = Matrix.Identity(4)

    # 1. Forged-Iron Stepped Eye Crown Cap over top wood plug (Z in [60.6, 62.6] cm, center (2.08, 0.0) cm)
    crown_secs = []
    for z, rx, ry in (
        (0.606, 0.0305, 0.0285),
        (0.610, 0.0335, 0.0310),
        (0.621, 0.0320, 0.0295),
        (0.626, 0.0265, 0.0245),
    ):
        pts = []
        for j in range(16):
            th = (2 * math.pi * j) / 16.0
            c, s = math.cos(th), math.sin(th)
            sc = 1.0 / ((abs(c) ** 2.6 + abs(s) ** 2.6) ** (1.0 / 2.6))
            pts.append(Vector((CX_PLUG + rx * c * sc, CY_PLUG + ry * s * sc, z)))
        crown_secs.append(pts)
    add_lofted_solid(bm, uv, crown_secs, mat_idx=0, smooth=False, uv_tiles=(2.0, 0.8))

    # 2. Proud Hammered Antique-Bronze Central Expansion Wedge (Z in [62.0, 64.5] cm) + twin dark-iron locking pins!
    wedge_secs = []
    for z, hx, hy in (
        (0.619, 0.0195, 0.0052),
        (0.628, 0.0218, 0.0070),
        (0.640, 0.0235, 0.0090),
        (0.645, 0.0210, 0.0068),
    ):
        b = min(hx, hy) * 0.25
        wedge_secs.append([
            Vector((CX_PLUG - hx + b, CY_PLUG - hy, z)),
            Vector((CX_PLUG + hx - b, CY_PLUG - hy, z)),
            Vector((CX_PLUG + hx, CY_PLUG - hy + b, z)),
            Vector((CX_PLUG + hx, CY_PLUG + hy - b, z)),
            Vector((CX_PLUG + hx - b, CY_PLUG + hy, z)),
            Vector((CX_PLUG - hx + b, CY_PLUG + hy, z)),
            Vector((CX_PLUG - hx, CY_PLUG + hy - b, z)),
            Vector((CX_PLUG - hx, CY_PLUG - hy + b, z)),
        ])
    add_lofted_solid(bm, uv, wedge_secs, mat_idx=1, smooth=False, uv_tiles=(1.5, 0.8))

    for sx in (-0.0145, 0.0145):
        add_beveled_box(bm, uv, Vector((CX_PLUG + sx, CY_PLUG, 0.631)), Vector((0.0054, 0.0285, 0.0092)), id_m, 0.0011, mat_idx=0, uv_scale=20.0)

    # 3. Heavy Forged-Iron Chamfered Cheek Clamp Plates + Yoke Straps on BOTH +/-Y cheeks of the axe eye!
    # Axe eye/poll spans X in [-3.49, +5.3], Y in [-2.93, +2.96], Z in [52.5, 61.2] cm.
    cx_clamp = 0.0145
    for sy in (-1.0, 1.0):
        y_face = sy * 0.0318
        add_chamfered_plate_y(
            bm, uv, Vector((cx_clamp, y_face, 0.568)), hx=0.0365, hz=0.0185, thick_y=0.0072,
            chamfer=0.0075, mat_idx=0, uv_scale=16.0,
        )
        # Vertical yoke tongue bridging crown cap -> cheek clamp -> throat collar!
        add_chamfered_plate_y(
            bm, uv, Vector((CX_PLUG, sy * 0.0306, 0.567)), hx=0.0125, hz=0.0445, thick_y=0.0076,
            chamfer=0.0050, mat_idx=0, uv_scale=16.0,
        )
        # Twin heavy dark-iron washers + antique-bronze hex through-bolts on each cheek plate!
        for bx in (-0.0245, 0.0245):
            bp = Vector((cx_clamp + bx, y_face + sy * 0.0032, 0.568))
            add_cylinder_along(bm, uv, bp - Vector((0, sy * 0.001, 0)), bp + Vector((0, sy * 0.0020, 0)), 0.0068, 0.0064, 16, mat_idx=0, smooth=True)
            add_hex_bolt(bm, uv, bp + Vector((0, sy * 0.0012, 0)), Vector((0, sy, 0)), 0.0050, 0.0046, mat_idx=1)
        # Lower bronze anchor rivet securing yoke into throat lock collar
        add_hex_bolt(bm, uv, Vector((CX_PLUG, sy * 0.0358, 0.520)), Vector((0, sy, 0)), 0.0038, 0.0038, mat_idx=1)

    # 4. Heavy Under-Eye Forged-Iron Throat Lock Collar (Z in [50.9, 53.1] cm, seated directly beneath axe head eye!)
    throat_prof = [
        (0.00, 0.0295), (0.14, 0.0342), (0.34, 0.0352), (0.48, 0.0334),
        (0.54, 0.0334), (0.68, 0.0352), (0.86, 0.0344), (1.00, 0.0298),
    ]
    add_collar_ring(bm, uv, CX_NECK, CY_NECK, 0.509, 0.531, throat_prof, mat_idx=0, rx_scale=1.02, ry_scale=1.01)
    # Bronze locking wedge pin protruding cleanly on the rear (-X) poll side (zero interference with blade!)
    add_cylinder_along(bm, uv, Vector((CX_NECK - 0.041, CY_NECK, 0.520)), Vector((CX_NECK + 0.034, CY_NECK, 0.520)), 0.0034, 0.0034, 12, mat_idx=1)

    return finalize_fitting("SM_Axe_fitting_wedge_kit", bm, [mat_iron, mat_bronze])


def build_axe_fitting_whetstone_kit(mat_whetstone, mat_leather, mat_bronze):
    """2. 磨石保养件 (whetstone_kit) — Dual buckled oiled-leather straps + rear-mounted beveled slate whetstone + turned bronze oil vial."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    id_m = Matrix.Identity(4)

    # 1. Dual Oiled-Leather Harness Straps cinched around dark-rope neck collar (Z in [45.1, 49.6] cm)
    strap_prof = [(0.0, 0.0305), (0.15, 0.0346), (0.50, 0.0352), (0.85, 0.0346), (1.0, 0.0305)]
    add_collar_ring(bm, uv, CX_NECK, CY_NECK, 0.451, 0.464, strap_prof, mat_idx=1, rx_scale=1.02, ry_scale=1.01, uv_scale=(2.4, 0.4))
    add_collar_ring(bm, uv, CX_NECK, CY_NECK, 0.481, 0.494, strap_prof, mat_idx=1, rx_scale=1.02, ry_scale=1.01, uv_scale=(2.4, 0.4))

    # Open 4-bar antique-brass pin buckles on BOTH +/-Y cheeks of both straps
    for zb in (0.4575, 0.4875):
        for sy_b in (-1.0, 1.0):
            bx_c, by_c = CX_NECK + 0.003, CY_NECK + sy_b * 0.0360
            add_beveled_box(bm, uv, Vector((bx_c, by_c, zb + 0.0056)), Vector((0.0155, 0.0040, 0.0030)), id_m, 0.0006, mat_idx=2, uv_scale=22.0)
            add_beveled_box(bm, uv, Vector((bx_c, by_c, zb - 0.0056)), Vector((0.0155, 0.0040, 0.0030)), id_m, 0.0006, mat_idx=2, uv_scale=22.0)
            add_beveled_box(bm, uv, Vector((bx_c - 0.0064, by_c, zb)), Vector((0.0030, 0.0040, 0.0138)), id_m, 0.0006, mat_idx=2, uv_scale=22.0)
            add_beveled_box(bm, uv, Vector((bx_c + 0.0064, by_c, zb)), Vector((0.0030, 0.0040, 0.0138)), id_m, 0.0006, mat_idx=2, uv_scale=22.0)
            add_cylinder_along(bm, uv, Vector((bx_c - 0.0058, by_c + sy_b * 0.0014, zb)), Vector((bx_c + 0.0058, by_c + sy_b * 0.0014, zb)), 0.0012, 0.0010, 10, mat_idx=2)

    # 2. Beveled Slate-Blue Wet Honing Whetstone strapped cleanly on the -X rear neck (opposite the bearded axe blade, Z in [44.6, 50.1] cm -> 100% above Z_TOP=44.0!)
    ws_center = Vector((CX_NECK - 0.0445, CY_NECK - 0.001, 0.474))
    ws_rot = Matrix.Rotation(math.radians(-4.0), 4, "Y") @ Matrix.Rotation(math.radians(6.0), 4, "Z")

    ws_secs = []
    for k in range(11):
        u_z = k / 10.0
        lz = -0.0265 + 0.053 * u_z
        dish = 0.0016 * math.sin(math.pi * u_z)
        hx, hy, bv = 0.0080, 0.0132, 0.0020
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
        end_s = 0.86 if k in (0, 10) else 1.0
        ws_secs.append([ws_center + (ws_rot @ Vector((p.x * end_s, p.y * end_s, p.z))) for p in pts_l])
    ws_faces = add_lofted_solid(bm, uv, ws_secs, mat_idx=0, smooth=False, uv_tiles=(1.4, 1.6))
    apply_box_uv(ws_faces, uv, scale=18.0)

    # Oiled dark-leather holster cradle + bottom catch-cup + twin bronze-studded retention bands
    add_beveled_box(bm, uv, ws_center + (ws_rot @ Vector((0.0076, 0.0, 0.0))), Vector((0.0052, 0.0296, 0.051)), ws_rot, 0.0013, mat_idx=1, uv_scale=15.0)
    add_beveled_box(bm, uv, ws_center + (ws_rot @ Vector((0.0, 0.0, -0.0265))), Vector((0.0205, 0.0302, 0.0068)), ws_rot, 0.0015, mat_idx=1, uv_scale=15.0)
    for lz_s in (-0.0115, 0.0135):
        add_beveled_box(bm, uv, ws_center + (ws_rot @ Vector((0.0, 0.0, lz_s))), Vector((0.0208, 0.0310, 0.0088)), ws_rot, 0.0013, mat_idx=1, uv_scale=15.0)
        add_cylinder_along(
            bm, uv,
            ws_center + (ws_rot @ Vector((-0.0096, 0.0, lz_s))),
            ws_center + (ws_rot @ Vector((-0.0124, 0.0, lz_s))),
            0.0028, 0.0023, 14, mat_idx=2,
        )

    # 3. Turned Antique-Bronze Honing-Oil Vial mounted cleanly on the viewer-facing rear-cheek (-X/-Y quadrant, completely clear of bearded axe blade!)
    vial_base = Vector((CX_NECK - 0.0245, CY_NECK - 0.0340, 0.451))
    vial_rot = Matrix.Rotation(math.radians(-4.0), 4, "X") @ Matrix.Rotation(math.radians(-4.0), 4, "Y")
    vial_prof = [
        (0.000, 0.0054), (0.002, 0.0084), (0.007, 0.0092), (0.027, 0.0092),
        (0.032, 0.0058), (0.036, 0.0046), (0.040, 0.0060), (0.044, 0.0058), (0.046, 0.0040),
    ]
    vial_secs = [
        [vial_base + (vial_rot @ Vector((rr * math.cos(2 * math.pi * j / 20), rr * math.sin(2 * math.pi * j / 20), lz))) for j in range(20)]
        for lz, rr in vial_prof
    ]
    add_lofted_solid(bm, uv, vial_secs, mat_idx=2, smooth=True, uv_tiles=(1.6, 1.0))
    # Oiled leather saddle loop + bronze rivet clamping vial to neck strap
    saddle_rot = Matrix.Rotation(math.radians(-38.0), 4, "Z") @ vial_rot
    add_beveled_box(bm, uv, vial_base + Vector((0.0045, 0.0045, 0.017)), Vector((0.014, 0.021, 0.012)), saddle_rot, 0.0014, mat_idx=1, uv_scale=16.0)
    add_cylinder_along(bm, uv, vial_base + Vector((-0.002, -0.0085, 0.017)), vial_base + Vector((-0.004, -0.0108, 0.017)), 0.0022, 0.0019, 12, mat_idx=2)

    return finalize_fitting("SM_Axe_fitting_whetstone_kit", bm, [mat_whetstone, mat_leather, mat_bronze])


def _tag_new_faces(bm, before_faces: set, uv_skin, seg_idx: float, blend: float = 0.0):
    added = [f for f in bm.faces if f not in before_faces]
    for f in added:
        for lp in f.loops:
            lp[uv_skin].uv = (seg_idx, blend)
    return added


def _tag_new_faces_silk_z(bm, before_faces: set, uv_skin, z_top_rigid_m: float, guides_z_m: list[float]):
    added = [f for f in bm.faces if f not in before_faces]
    z5, z6 = guides_z_m[5], guides_z_m[6]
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


def build_axe_fitting_lucky_charm(mat_gem_phys, mat_bronze_phys, mat_crimson_phys):
    """3. 幸运挂饰 (lucky_charm) — Full USwordTasselMeshComponent 8-point WPO pendant physics (exact Pickaxe mirror!):
      - Fixed (UV2 Skin.x = 8.0): 3-turn crimson neck cord + bronze anchor clasp & standoff eyelet at P0 (-2.65, -0.20, 47.40) cm
      - Seg 0..1: 2 rigid interlocking bronze chain links
      - Seg 2 (HEAVY RIGID): 6-rib bronze filigree cage + emerald-jade crystal + ancient square-hole brass fortune coin
      - Seg 3: crimson Chinese fortune knot hinge
      - Seg 4..6: rigid bronze bell cap + smoothly Z-skinned flared crimson silk tassel."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    uv_src = bm.loops.layers.uv.new("SourceUV")
    uv_skin = bm.loops.layers.uv.new("TasselSkin")

    g_m = [Vector((p[0] * 0.01, p[1] * 0.01, p[2] * 0.01)) for p in AXE_LUCKY_GUIDES_BLENDER_CM]
    gz_m = [p.z for p in g_m]
    p0, p1, p2, p3, p4, p5, p6, p7 = g_m

    r_x90 = Matrix.Rotation(math.radians(90.0), 4, "X")
    r_y90 = Matrix.Rotation(math.radians(90.0), 4, "Y")

    # 1. FIXED NECK COLLAR + BRONZE STANDOFF BAIL (Skin.x = 8.0 -> 0 WPO displacement!)
    bf = set(bm.faces)
    for z_turn in (0.464, 0.474, 0.484):
        cord_prof = [(0.0, 0.0305), (0.25, 0.0342), (0.50, 0.0350), (0.75, 0.0342), (1.0, 0.0305)]
        add_collar_ring(bm, uv, CX_NECK, CY_NECK, z_turn - 0.0046, z_turn + 0.0046, cord_prof, mat_idx=2, rx_scale=1.02, ry_scale=1.01, uv_scale=(3.2, 0.4))

    lug_p = Vector((CX_NECK - 0.0345, -0.0020, 0.4740))
    add_beveled_box(bm, uv, lug_p, Vector((0.0095, 0.0125, 0.0165)), Matrix.Identity(4), 0.0015, mat_idx=1, uv_scale=22.0)
    add_cylinder_along(bm, uv, lug_p + Vector((-0.0025, 0.0, 0.0)), p0 + Vector((0.0032, 0.0, 0.0)), 0.0026, 0.0022, 12, mat_idx=1, smooth=True)
    add_torus(bm, uv, p0 + Vector((0.0022, 0.0, 0.0)), r_x90, 0.0044, 0.0014, 20, 10, mat_idx=1)
    _tag_new_faces(bm, bf, uv_skin, 8.0, 0.0)

    # 2. CHAIN LINK 0 (Seg 0 rigid bronze link P0 -> P1)
    bf = set(bm.faces)
    d01 = (p1 - p0).normalized()
    rot01 = Matrix.Rotation(math.atan2(-d01.x, -d01.z), 4, "Y")
    add_torus(bm, uv, (p0 + p1) * 0.5, rot01 @ r_y90, 0.0068, 0.0016, 22, 10, mat_idx=1)
    _tag_new_faces(bm, bf, uv_skin, 0.0, 0.0)

    # 3. CHAIN LINK 1 (Seg 1 rigid bronze link P1 -> P2)
    bf = set(bm.faces)
    d12 = (p2 - p1).normalized()
    rot12 = Matrix.Rotation(math.atan2(-d12.x, -d12.z), 4, "Y")
    add_torus(bm, uv, (p1 + p2) * 0.5, rot12 @ r_x90, 0.0065, 0.0016, 22, 10, mat_idx=1)
    _tag_new_faces(bm, bf, uv_skin, 1.0, 0.0)

    # 4. HERO PENDANT: CRYSTAL + 6-RIB FILIGREE CAGE + ANCIENT SQUARE-HOLE FORTUNE COIN (Seg 2 HEAVY RIGID!)
    bf = set(bm.faces)
    gem_center = (p2 + p3) * 0.5  # (-3.20, -0.20, 42.30) cm
    gem_rot = Matrix.Rotation(math.radians(15.0), 4, "Z")

    add_torus(bm, uv, p2 + Vector((0.0, 0.0, -0.0016)), r_y90, 0.0040, 0.0013, 18, 8, mat_idx=1)
    add_torus(bm, uv, p3 + Vector((0.0, 0.0,  0.0016)), r_x90, 0.0038, 0.0012, 18, 8, mat_idx=1)

    gem_secs = [
        [gem_center + (gem_rot @ Vector((rr * math.cos(2 * math.pi * j / 6), rr * math.sin(2 * math.pi * j / 6), lz))) for j in range(6)]
        for lz, rr in ((-0.0262, 0.0012), (-0.0170, 0.0102), (-0.0042, 0.0120), (0.0084, 0.0115), (0.0180, 0.0094), (0.0254, 0.0012))
    ]
    add_lofted_solid(bm, uv, gem_secs, mat_idx=0, smooth=False, uv_tiles=(1.5, 1.5))

    for sign, z_cap_0, z_cap_1 in ((1.0, 0.0152, 0.0265), (-1.0, -0.0268, -0.0155)):
        c_secs = []
        for t in (0.0, 0.25, 0.55, 0.85, 1.0):
            lz = z_cap_0 + t * (z_cap_1 - z_cap_0)
            rr = 0.0118 * (1.0 - 0.65 * t) if sign > 0 else 0.0040 + 0.0078 * t
            c_secs.append([gem_center + (gem_rot @ Vector((rr * math.cos(2 * math.pi * j / 12), rr * math.sin(2 * math.pi * j / 12), lz))) for j in range(12)])
        add_lofted_solid(bm, uv, c_secs, mat_idx=1, smooth=True, uv_tiles=(1.5, 0.6))

    for rib_i in range(6):
        ang = (2.0 * math.pi * rib_i) / 6.0
        rib_pts = [gem_center + (gem_rot @ Vector((rr * math.cos(ang), rr * math.sin(ang), lz))) for lz, rr in ((-0.021, 0.0088), (-0.013, 0.0126), (0.0, 0.0134), (0.013, 0.0124), (0.020, 0.0086))]
        for k in range(len(rib_pts) - 1):
            add_cylinder_along(bm, uv, rib_pts[k], rib_pts[k + 1], 0.00135, 0.00135, 8, mat_idx=1, smooth=True)
    add_torus(bm, uv, gem_center + Vector((0, 0, 0.002)), gem_rot, 0.0128, 0.0015, 24, 8, mat_idx=1)

    # Ancient Round-Outer Square-Hole Brass Fortune Coin rigidly coupled on Seg 2
    coin_ring_p = gem_center + (gem_rot @ Vector((-0.0128, -0.002, 0.006)))
    add_torus(bm, uv, coin_ring_p, gem_rot @ r_x90, 0.0038, 0.0011, 16, 8, mat_idx=1)
    coin_c = coin_ring_p + Vector((-0.0082, -0.0048, -0.0100))
    coin_rot = Matrix.Rotation(math.radians(-18.0), 4, "Z") @ Matrix.Rotation(math.radians(8.0), 4, "Y")
    add_square_hole_coin(
        bm, uv, coin_c, coin_rot,
        r_outer=0.0094, r_inner_rim=0.0072, s_hole=0.0028, s_hole_rim=0.0039,
        thick_rim=0.0024, thick_field=0.0013, mat_idx=1, n_seg=24,
    )
    _tag_new_faces(bm, bf, uv_skin, 2.0, 0.0)

    # 5. CRIMSON CHINESE FORTUNE KNOT HINGE (Seg 3 rigid knot bridging P3 -> P4)
    bf = set(bm.faces)
    knot_c = (p3 + p4) * 0.5
    add_torus(bm, uv, p3 + Vector((0, 0, -0.0024)), r_y90, 0.0036, 0.0011, 16, 8, mat_idx=1)
    add_torus(bm, uv, knot_c, Matrix.Rotation(math.radians(52.0), 4, "X"), 0.0052, 0.0022, 18, 10, mat_idx=2)
    add_torus(bm, uv, knot_c, Matrix.Rotation(math.radians(-52.0), 4, "X"), 0.0052, 0.0022, 18, 10, mat_idx=2)
    _tag_new_faces(bm, bf, uv_skin, 3.0, 0.0)

    # 6. BRONZE TASSEL BELL CAP (Seg 4 rigid metal cap)
    bf = set(bm.faces)
    add_cylinder_along(bm, uv, p4 - Vector((0, 0, 0.0082)), p4 + Vector((0, 0, 0.0008)), 0.0060, 0.0038, 16, mat_idx=1)
    _tag_new_faces(bm, bf, uv_skin, 4.0, 0.0)

    # 7. FLARED MULTI-RIBBED CRIMSON SILK TASSEL SKIRT (Smoothly Z-skinned across Seg 4 -> 5 -> 6!)
    bf = set(bm.faces)
    tas_secs = []
    n_tseg = 24
    z_silk_top = p4.z - 0.0072
    z_silk_bot = p7.z
    for k in range(13):
        u_t = k / 12.0
        lz = z_silk_top + (z_silk_bot - z_silk_top) * u_t
        r_base = 0.0046 + 0.0056 * (u_t ** 0.78)
        pts = []
        for j in range(n_tseg):
            th = (2 * math.pi * j) / n_tseg
            ripple = 1.0 + 0.10 * math.cos(12.0 * th) * (0.3 + 0.7 * u_t)
            rr = r_base * ripple
            pts.append(Vector((p4.x + rr * math.cos(th), p4.y + rr * math.sin(th), lz)))
        tas_secs.append(pts)
    add_lofted_solid(bm, uv, tas_secs, mat_idx=2, smooth=True, uv_tiles=(2.0, 1.5))
    _tag_new_faces_silk_z(bm, bf, uv_skin, z_top_rigid_m=p4.z - 0.0084, guides_z_m=gz_m)

    for f in bm.faces:
        for lp in f.loops:
            lp[uv_src].uv = lp[uv].uv

    return finalize_fitting(
        "SM_Axe_fitting_lucky_charm",
        bm,
        [mat_gem_phys, mat_bronze_phys, mat_crimson_phys],
        extra_info={"guides_blender_cm": AXE_LUCKY_GUIDES_BLENDER_CM},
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
        "tris": tris,
        "uv_layers": [u.name for u in me.uv_layers],
        "materials": [m.name for m in me.materials if m],
        "bounds_cm_min": [round(min(xs) * 100, 3), round(min(ys) * 100, 3), round(min(zs) * 100, 3)],
        "bounds_cm_max": [round(max(xs) * 100, 3), round(max(ys) * 100, 3), round(max(zs) * 100, 3)],
    }


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))

    mat_iron = bpy.data.materials["M_PickaxeGrip_ForgedIron"]
    mat_bronze = bpy.data.materials["M_PickaxeGrip_Bronze"]
    mat_leather = bpy.data.materials["M_PickaxeGrip_Leather"]

    mat_whet = get_or_make_pbr_material("M_PickaxeFit_Whetstone", "T_PickaxeFit_Whetstone", ao_str=0.45)
    mat_gem_phys = get_or_make_pbr_material("M_AxeFit_LuckyGem_Physics", "T_PickaxeFit_LuckyGem", ao_str=0.25)
    mat_bronze_phys = get_or_make_pbr_material("M_AxeFit_LuckyBronze_Physics", "T_PickaxeGrip_Bronze", ao_str=0.40)
    mat_crimson_phys = get_or_make_pbr_material("M_AxeFit_CrimsonCord_Physics", "T_PickaxeFit_CrimsonCord", ao_str=0.45)

    f_wedge, qa_w = build_axe_fitting_wedge_kit(mat_iron, mat_bronze)
    f_whet, qa_wh = build_axe_fitting_whetstone_kit(mat_whet, mat_leather, mat_bronze)
    f_lucky, qa_l = build_axe_fitting_lucky_charm(mat_gem_phys, mat_bronze_phys, mat_crimson_phys)

    exports = []
    for obj, qa in ((f_wedge, qa_w), (f_whet, qa_wh), (f_lucky, qa_l)):
        info = export_fbx(obj, f"{obj.name}.fbx")
        info["qa"] = qa
        exports.append(info)

    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
    (OUT_ROOT / "axe_fittings_manifest.json").write_text(json.dumps({"exports": exports}, indent=2, ensure_ascii=False), encoding="utf-8")
    for e in exports:
        print(f"  {e['name']:32s} tris={e['tris']:5d} uvs={e['uv_layers']} mats={e['materials']} z=[{e['bounds_cm_min'][2]:.2f},{e['bounds_cm_max'][2]:.2f}]")
    print("AXE_FITTINGS_AUTHORED_OK")


if __name__ == "__main__":
    main()
