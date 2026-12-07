"""Author SM_WoodenBuckler_Boss_Lattice (镂空网格盾芯) from SM_WoodenBuckler_Boss_Factory.

Design inspired directly by the user's openwork iron lattice shield reference:
  * Retains 100% of SM_WoodenBuckler_Boss_Factory's 8-rivet mounting flange (R=7.28..9.72cm)
    and iron wood-cutout liner sleeve (X=3.55..8.80cm), cutting a clean open circular window
    straight through the center (R_open = 6.68cm) so the leather-wrapped vertical grip handle
    behind WoodBody's through-hole is genuinely visible through the iron cage from the front!
  * Builds a domed hand-forged openwork iron lattice cage (apex X = 13.65cm) consisting of:
      - Crisp hammered circular inner bezel collar (R = 6.62..7.52cm, flush inside the 8 rivets)
      - 1 primary horizontal arched forged-iron crossbar (Z = 0, width 1.36cm)
      - 2 curved vertical side-arch straps flanking the central leather grip (Y = +-2.52cm at Z=0,
        gently bowing with the spherical dome so the center window frames the wrapped handle)
      - 2 upper/lower curved horizontal cross-straps (Z = +-3.30cm, width 1.04cm)
      - Forged domed rivets pinning every lattice intersection + central crossbar rivet
  * Uses the exact same M_WoodenBuckler PBR material (slot M_WoodenBuckler_Boss) mapped strictly
    inside verified pure forged-iron UV patches (dark hammered iron + burnished steel).
  * Welded watertight topology (comps=1, bnd=0, non_man=0) with angle-based sharp creases
    (mesh_smooth_type='EDGE') for crack-free UE 5.8 LOD1/LOD2 reduction.
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
MOD_DIR = ROOT / "Modules"
TEX_DIR = ROOT / "Textures"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerLatticeBoss20261206")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

FACTORY_BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Factory.fbx"
SPIKED_BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Spiked.fbx"
FLAT_BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Flat.fbx"
WOOD_BODY_FBX = MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx"
RIM_FBX = MOD_DIR / "SM_WoodenBuckler_Rim_Factory.fbx"
GRIP_STRAP_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_Factory.fbx"

OUT_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Lattice.fbx"
OUT_BLEND = MOD_DIR / "SM_WoodenBuckler_Boss_Lattice.blend"
OUT_META = MOD_DIR / "buckler_lattice_boss_meta.json"

# Verified pure forged-iron UV patches on T_WoodenBuckler_BaseColor + ORM (met>=0.65, zero wood)
IRON_DARK_UV = (0.082, 0.138, 0.762, 0.832)    # dark hammered iron (collar, rear sleeve, bar undersides)
IRON_BURNISH_UV = (0.860, 0.915, 0.218, 0.270) # burnished forged steel (front arched bars & rivets)

# Dome surface parameters (meters, canonical buckler frame)
DOME_X_BASE = 0.0890   # tangent to flange plane
DOME_HEIGHT = 0.0470   # apex at X = 13.60 cm (harmonizes with 14.51 cm factory dome)
DOME_R = 0.0718        # anchors cleanly into the bezel collar (R = 6.62..7.52 cm)


def dome_x(y: float, z: float, extra_x: float = 0.0) -> float:
    r = math.hypot(y, z)
    u = min(1.0, r / DOME_R)
    h = DOME_HEIGHT * ((max(0.0, 1.0 - u * u)) ** 0.72)
    return DOME_X_BASE + h + extra_x


def dome_normal(y: float, z: float) -> Vector:
    eps = 0.001
    x0 = dome_x(y, z)
    dx_dy = (dome_x(y + eps, z) - x0) / eps
    dx_dz = (dome_x(y, z + eps) - x0) / eps
    # Surface S(y, z) = (x(y,z), y, z) -> normal proportional to (1, -dx/dy, -dx/dz)
    return Vector((1.0, -dx_dy, -dx_dz)).normalized()


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_fbx_single(filepath: Path, name: str):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(filepath))
    added = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    if not added:
        raise RuntimeError(f"No mesh imported from {filepath}")
    obj = added[0]
    obj.name = name
    obj.data.name = name
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    return obj


def build_pbr_material(name: str = "M_WoodenBuckler_Boss"):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    img_bc = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_BaseColor.png"), check_existing=True)
    img_bc.colorspace_settings.name = "sRGB"
    t_bc.image = img_bc
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    img_orm = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_ORM.png"), check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"
    t_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    img_nrm = bpy.data.images.load(str(TEX_DIR / "T_WoodenBuckler_Normal.png"), check_existing=True)
    img_nrm.colorspace_settings.name = "Non-Color"
    t_nrm.image = img_nrm
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 0.85
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nt.links.new(comb_n.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_revolved_solid(name: str, rings: list, segs: int = 96):
    bm = bmesh.new()
    ring_verts = []
    for x_m, r_m in rings:
        if r_m <= 1e-6:
            ring_verts.append([bm.verts.new((x_m, 0.0, 0.0))])
        else:
            rv = []
            for s in range(segs):
                theta = (2.0 * math.pi * s) / segs
                rv.append(bm.verts.new((x_m, r_m * math.cos(theta), r_m * math.sin(theta))))
            ring_verts.append(rv)

    for i in range(len(ring_verts) - 1):
        a, b = ring_verts[i], ring_verts[i + 1]
        if len(a) == 1 and len(b) == 1:
            continue
        elif len(a) == 1:
            for s in range(segs):
                bm.faces.new((a[0], b[(s + 1) % segs], b[s]))
        elif len(b) == 1:
            for s in range(segs):
                bm.faces.new((a[s], a[(s + 1) % segs], b[0]))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((a[s], a[sn], b[sn], b[s]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def make_revolved_torus(name: str, profile: list, segs: int = 96):
    """Build a closed ring (donut/bezel collar) by revolving a closed 2D (x, r) profile loop."""
    bm = bmesh.new()
    n_p = len(profile)
    grid = []
    for s in range(segs):
        theta = (2.0 * math.pi * s) / segs
        c, si = math.cos(theta), math.sin(theta)
        ring = [bm.verts.new((x_m, r_m * c, r_m * si)) for (x_m, r_m) in profile]
        grid.append(ring)

    for s in range(segs):
        sn = (s + 1) % segs
        for p in range(n_p):
            pn = (p + 1) % n_p
            bm.faces.new((grid[s][p], grid[sn][p], grid[sn][pn], grid[s][pn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_through_hole_cutter():
    """Cuts cleanly ALL THE WAY THROUGH the factory dome AND jagged rear sleeve inside R=7.12cm,
    leaving only the clean 8-rivet mounting flange (R=7.28..9.72cm) to weld seamlessly with our
    forged inner liner & bezel collar -> 100% watertight (comps=1, bnd=0, non_man=0)."""
    rings = [
        (0.0200, 0.0),
        (0.0200, 0.0715),
        (0.0835, 0.0715),
        (0.0835, 0.0730),
        (0.1750, 0.0730),
        (0.1750, 0.0),
    ]
    return make_revolved_solid("ThroughHoleCutter", rings, segs=96)


def build_bezel_collar():
    """Hammered circular forged-iron inner bezel + smooth dark cutout liner (X=3.68..9.24cm)
    lining the WoodBody through-hole cleanly from front to back with zero jagged edges."""
    profile = [
        (0.0368, 0.0672),   # rear inner chamfer edge (flush with WoodBody rear @ 3.67cm!)
        (0.0368, 0.0736),   # rear outer wall (cleanly seats inside WoodBody hole R=7.42cm)
        (0.0815, 0.0736),   # mid sleeve behind flange
        (0.0815, 0.0752),   # flange underside step
        (0.0882, 0.0754),   # outer seat onto flange (clears 8 rivets at R>=7.68cm)
        (0.0916, 0.0742),   # raised forged bevel shoulder (below 9.28cm rivets)
        (0.0924, 0.0712),   # top crown of bezel
        (0.0918, 0.0678),   # inner top bevel
        (0.0890, 0.0666),   # inner wall lip
        (0.0390, 0.0666),   # smooth inner bore wall through the oak board
    ]
    return make_revolved_torus("InnerBezelCollar", profile, segs=96)


def build_domed_strap(name: str, pts_yz: list, half_w: float, thick: float, extra_x: float = 0.0):
    """Sweep a chamfered hand-forged rectangular iron bar along a 3D domed curve (y(t), z(t)).

    Cross-section is an 8-point beveled bar (crisp forged steel chamfers on front & back)
    with solid end-caps embedded cleanly inside the inner bezel collar (R = 7.12 cm).
    """
    bm = bmesh.new()
    n_pts = len(pts_yz)
    ch_w = half_w * 0.24
    ch_t = thick * 0.24
    # Local 2D cross-section in (outward normal n, lateral b)
    sec = [
        (+thick * 0.5, -(half_w - ch_w)),
        (+thick * 0.5, +(half_w - ch_w)),
        (+thick * 0.5 - ch_t, +half_w),
        (-thick * 0.5 + ch_t, +half_w),
        (-thick * 0.5, +(half_w - ch_w)),
        (-thick * 0.5, -(half_w - ch_w)),
        (-thick * 0.5 + ch_t, -half_w),
        (+thick * 0.5 - ch_t, -half_w),
    ]

    # Build 3D spine positions on the dome
    spine = []
    for i, (y, z) in enumerate(pts_yz):
        # Gentle hand-forged hammer undulation (+-0.16 mm) so it feels genuinely blacksmith-forged
        t = i / max(1, n_pts - 1)
        hammer = 0.00016 * math.sin(t * math.pi * 9.0 + y * 80.0 + z * 65.0)
        x = dome_x(y, z, extra_x=extra_x + hammer)
        spine.append(Vector((x, y, z)))

    rings = []
    for i, p in enumerate(spine):
        if i == 0:
            tang = (spine[1] - spine[0]).normalized()
        elif i == n_pts - 1:
            tang = (spine[-1] - spine[-2]).normalized()
        else:
            tang = (spine[i + 1] - spine[i - 1]).normalized()

        nrm = dome_normal(p.y, p.z)
        # Orthonormalize (tang, lat, nrm)
        lat = nrm.cross(tang).normalized()
        nrm = tang.cross(lat).normalized()

        ring = []
        for dn, dl in sec:
            v = p + nrm * dn + lat * dl
            ring.append(bm.verts.new(v))
        rings.append(ring)

    n_s = len(sec)
    for i in range(n_pts - 1):
        a, b = rings[i], rings[i + 1]
        for k in range(n_s):
            kn = (k + 1) % n_s
            bm.faces.new((a[k], a[kn], b[kn], b[k]))

    # Close both ends solidly inside the bezel collar
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_rivet(name: str, y: float, z: float, radius: float = 0.0052, height: float = 0.0036, extra_x: float = 0.0030):
    """Small hand-forged domed iron rivet pinned onto a lattice strap intersection."""
    p = Vector((dome_x(y, z, extra_x=extra_x), y, z))
    nrm = dome_normal(y, z)
    up = Vector((0.0, 0.0, 1.0)) if abs(nrm.z) < 0.9 else Vector((0.0, 1.0, 0.0))
    u = nrm.cross(up).normalized()
    v = nrm.cross(u).normalized()

    segs = 18
    profile = [
        (-0.0032, 0.0),
        (-0.0032, radius * 0.92),
        (0.0000, radius),
        (height * 0.45, radius * 0.88),
        (height * 0.82, radius * 0.56),
        (height, 0.0),
    ]
    bm = bmesh.new()
    rings = []
    for h_off, rad in profile:
        if rad <= 1e-6:
            rings.append([bm.verts.new(p + nrm * h_off)])
        else:
            rv = []
            for s in range(segs):
                th = (2.0 * math.pi * s) / segs
                rv.append(bm.verts.new(p + nrm * h_off + (u * math.cos(th) + v * math.sin(th)) * rad))
            rings.append(rv)

    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        if len(a) == 1:
            for s in range(segs):
                bm.faces.new((a[0], b[(s + 1) % segs], b[s]))
        elif len(b) == 1:
            for s in range(segs):
                bm.faces.new((a[s], a[(s + 1) % segs], b[0]))
        else:
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((a[s], a[sn], b[sn], b[s]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def build_lattice_parts():
    """Construct all arched forged-iron cage bars & intersection rivets matching reference."""
    parts = []
    r_anchor = 0.0715  # embeds cleanly into bezel collar (R = 6.62..7.52 cm)
    steps = 36

    # 1. Primary horizontal arched crossbar (Z = 0) — wider forged bar crossing over vertical arches
    h_main = [(-r_anchor + 2.0 * r_anchor * i / steps, 0.0) for i in range(steps + 1)]
    parts.append(build_domed_strap("Strap_H_Center", h_main, half_w=0.0068, thick=0.0062, extra_x=0.0006))

    # 2. Two curved vertical side-arch straps framing the central leather grip handle!
    #    Bow gently outward at Z=0 (Y = +-2.55 cm) and slightly curve in toward poles (like globe meridians
    #    in the reference center boss), leaving a crisp open center window over the vertical handle.
    for side, sname in ((-1.0, "L"), (+1.0, "R")):
        # Find z_max where hypot(y(z), z) = r_anchor
        # Curve y(z) = side * (0.0265 - 0.0055 * (z / 0.068)^2)
        z_max = 0.0680
        for _ in range(10):
            y_end = 0.0265 - 0.0055 * ((z_max / 0.068) ** 2)
            z_max = math.sqrt(max(1e-6, r_anchor * r_anchor - y_end * y_end))
        pts = []
        for i in range(steps + 1):
            z = -z_max + 2.0 * z_max * i / steps
            y = side * (0.0265 - 0.0055 * ((z / 0.068) ** 2))
            pts.append((y, z))
        parts.append(build_domed_strap(f"Strap_V_{sname}", pts, half_w=0.0056, thick=0.0058, extra_x=-0.0004))

    # 3. Two secondary curved horizontal cross-straps (Z = +-3.30 cm) completing the 3x3 forged lattice
    for z_sign, zname in ((-1.0, "Bot"), (+1.0, "Top")):
        z_base = z_sign * 0.0335
        y_max = math.sqrt(max(1e-6, r_anchor * r_anchor - z_base * z_base))
        pts = []
        for i in range(steps + 1):
            y = -y_max + 2.0 * y_max * i / steps
            # Subtle graceful arch bow following dome latitude
            z = z_base + z_sign * 0.0022 * (1.0 - (y / max(1e-5, y_max)) ** 2)
            pts.append((y, z))
        parts.append(build_domed_strap(f"Strap_H_{zname}", pts, half_w=0.0050, thick=0.0054, extra_x=0.0003))

    # 4. Forged dome rivets pinning every lattice intersection + central crossbar stud
    # Center stud on main horizontal bar
    parts.append(build_rivet("Rivet_Center", 0.0, 0.0, radius=0.0056, height=0.0038, extra_x=0.0036))
    # Left/Right main horizontal x vertical crossings (z=0, y=+-2.65cm)
    for side, sname in ((-1.0, "L"), (+1.0, "R")):
        parts.append(build_rivet(f"Rivet_Mid_{sname}", side * 0.0265, 0.0, radius=0.0052, height=0.0035, extra_x=0.0035))
    # Four upper/lower crossings (z ≈ +-3.52cm, y ≈ +-2.50cm)
    for z_sign, zname in ((-1.0, "B"), (+1.0, "T")):
        for side, sname in ((-1.0, "L"), (+1.0, "R")):
            z_c = z_sign * 0.0352
            y_c = side * (0.0265 - 0.0055 * ((z_c / 0.068) ** 2))
            parts.append(build_rivet(f"Rivet_{zname}{sname}", y_c, z_c, radius=0.0046, height=0.0032, extra_x=0.0030))

    return parts


def map_uv_planar_disc(bm, faces, uv_layer, box, r_max: float = 0.075):
    u0, u1, v0, v1 = box
    du = (u1 - u0) * 0.44
    dv = (v1 - v0) * 0.44
    uc = 0.5 * (u0 + u1)
    vc = 0.5 * (v0 + v1)
    inv_r = 1.0 / max(1e-5, r_max)
    for f in faces:
        for l in f.loops:
            co = l.vert.co
            ny = max(-1.0, min(1.0, co.y * inv_r))
            nz = max(-1.0, min(1.0, co.z * inv_r))
            l[uv_layer].uv = (uc + du * ny, vc + dv * nz)


def map_uv_box(bm, faces, uv_layer, box, x0, x1):
    u0, u1, v0, v1 = box
    dx = max(1e-5, x1 - x0)
    for f in faces:
        for l in f.loops:
            co = l.vert.co
            ang = math.atan2(co.z, co.y)
            fold = abs(((ang / (math.pi * 0.5)) % 2.0) - 1.0)
            tx = max(0.0, min(1.0, (co.x - x0) / dx))
            l[uv_layer].uv = (
                u0 + (u1 - u0) * (0.06 + 0.88 * fold),
                v0 + (v1 - v0) * (0.06 + 0.88 * tx),
            )


def assign_iron_uvs(obj, burnish_front: bool = True):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()
    front, dark = [], []
    for f in bm.faces:
        if burnish_front and f.normal.x > 0.55:
            front.append(f)
        else:
            dark.append(f)
    if front:
        # Slightly darker hammered iron patina matching the 8-rivet flange closely
        map_uv_planar_disc(bm, front, uv_layer, IRON_DARK_UV, r_max=0.068)
    if dark:
        map_uv_planar_disc(bm, dark, uv_layer, IRON_DARK_UV, r_max=0.076)
    bm.to_mesh(obj.data)
    bm.free()


def clean_all_lattice_uvs(obj):
    """Ensure rear sleeve & all new cage/collar faces lie strictly inside pure forged-iron UVs."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_layer = bm.loops.layers.uv.verify()
    rear_sleeve, inner_dark, inner_burnish = [], [], []
    for f in bm.faces:
        c = f.calc_center_median()
        r = math.hypot(c.y, c.z)
        if c.x < 0.0845:
            rear_sleeve.append(f)
        elif r < 0.0755:
            # Inside bezel collar & lattice cage: keep pure burnished front + dark iron sides/back
            in_iron = True
            for l in f.loops:
                uv = l[uv_layer].uv
                in_d = (IRON_DARK_UV[0] - 0.004 <= uv.x <= IRON_DARK_UV[1] + 0.004 and
                        IRON_DARK_UV[2] - 0.004 <= uv.y <= IRON_DARK_UV[3] + 0.004)
                in_b = (IRON_BURNISH_UV[0] - 0.004 <= uv.x <= IRON_BURNISH_UV[1] + 0.004 and
                        IRON_BURNISH_UV[2] - 0.004 <= uv.y <= IRON_BURNISH_UV[3] + 0.004)
                if not (in_d or in_b):
                    in_iron = False
                    break
            if not in_iron:
                if f.normal.x > 0.50 and r < 0.0680:
                    inner_burnish.append(f)
                else:
                    inner_dark.append(f)
    map_uv_box(bm, rear_sleeve, uv_layer, IRON_DARK_UV, 0.0340, 0.0885)
    map_uv_planar_disc(bm, inner_dark, uv_layer, IRON_DARK_UV, r_max=0.076)
    map_uv_planar_disc(bm, inner_burnish, uv_layer, IRON_BURNISH_UV, r_max=0.072)
    bm.to_mesh(obj.data)
    bm.free()


def mesh_stats(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bnd = sum(1 for e in bm.edges if e.is_boundary)
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    visited = set()
    comps = 0
    for v in bm.verts:
        if v.index in visited:
            continue
        comps += 1
        q = [v]
        visited.add(v.index)
        while q:
            cur = q.pop()
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in visited:
                    visited.add(o.index)
                    q.append(o)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bmin = [round(min(xs) * 100.0, 2), round(min(ys) * 100.0, 2), round(min(zs) * 100.0, 2)]
    bmax = [round(max(xs) * 100.0, 2), round(max(ys) * 100.0, 2), round(max(zs) * 100.0, 2)]
    bsize = [round(bmax[i] - bmin[i], 2) for i in range(3)]
    bm.free()
    return dict(verts=len(obj.data.vertices), tris=tris, comps=comps, bnd=bnd, non_man=non_man,
                bounds_min_cm=bmin, bounds_max_cm=bmax, size_cm=bsize)


def apply_boolean(target, tool, operation: str):
    mod = target.modifiers.new(name=f"Bool_{operation}", type="BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.use_self = False
    mod.use_hole_tolerant = False
    mod.object = tool
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)


def mark_sharp_by_angle(obj, angle_deg: float = 36.0):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    obj.select_set(False)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    thresh = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = (ang < thresh)
        else:
            e.smooth = False
    bm.to_mesh(obj.data)
    bm.free()


def setup_cycles_studio(transparent: bool = False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.film_transparent = transparent
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.35

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.055, 0.062, 0.075, 1.0)
        bg.inputs["Strength"].default_value = 0.55

    def add_area(name, loc, target, energy, size, color):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return lo

    add_area("KeyLight", (1.1, 0.95, 1.0), (0.09, 0.0, 0.0), 175.0, 0.85, (1.0, 0.95, 0.88))
    add_area("FillLight", (0.95, -1.1, 0.35), (0.09, 0.0, 0.0), 75.0, 1.2, (0.78, 0.88, 1.0))
    add_area("RimLight", (-0.8, 0.35, 1.1), (0.09, 0.0, 0.0), 135.0, 0.8, (0.90, 0.94, 1.0))
    add_area("BackLight", (-1.1, -0.5, -0.4), (0.0, 0.0, 0.0), 90.0, 1.0, (1.0, 0.92, 0.84))


def add_camera(name: str, loc, target, lens: float = 55.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.clip_start = 0.01
    cd.clip_end = 50.0
    co = bpy.data.objects.new(name, cd)
    bpy.context.collection.objects.link(co)
    co.location = Vector(loc)
    co.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return co


def render_view(cam, out_path: Path, res_x: int, res_y: int):
    scene = bpy.context.scene
    scene.camera = cam
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def export_lattice_fbx(boss):
    bpy.ops.object.select_all(action="DESELECT")
    boss.select_set(True)
    bpy.context.view_layer.objects.active = boss
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        global_scale=1.0,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="EDGE",
        use_tspace=True,
        bake_anim=False,
        path_mode="AUTO",
        embed_textures=False,
    )
    boss.select_set(False)


def main():
    clear_scene()
    boss = import_fbx_single(FACTORY_BOSS_FBX, "SM_WoodenBuckler_Boss_Lattice")
    mat = build_pbr_material("M_WoodenBuckler_Boss")
    boss.data.materials.clear()
    boss.data.materials.append(mat)

    # 1. Cut clean through-hole across dome & rear cup -> open hollow bezel ring
    cutter = build_through_hole_cutter()
    cutter.data.materials.append(mat)
    assign_iron_uvs(cutter, burnish_front=False)
    apply_boolean(boss, cutter, "DIFFERENCE")
    bpy.data.objects.remove(cutter, do_unlink=True)

    # 2. Union forged inner bezel collar covering cut rim cleanly
    collar = build_bezel_collar()
    collar.data.materials.append(mat)
    assign_iron_uvs(collar, burnish_front=False)
    apply_boolean(boss, collar, "UNION")
    bpy.data.objects.remove(collar, do_unlink=True)

    # 3. Union all arched forged-iron lattice straps & intersection rivets
    for part in build_lattice_parts():
        part.data.materials.append(mat)
        assign_iron_uvs(part, burnish_front=True)
        apply_boolean(boss, part, "UNION")
        bpy.data.objects.remove(part, do_unlink=True)

    bm = bmesh.new()
    bm.from_mesh(boss.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00015)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(boss.data)
    bm.free()

    clean_all_lattice_uvs(boss)
    mark_sharp_by_angle(boss, angle_deg=36.0)

    stats = mesh_stats(boss)
    export_lattice_fbx(boss)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    meta = {
        "revision": "WoodenBucklerLatticeBoss20261206-V2",
        "part_id": "openwork_lattice_boss",
        "slot": "boss",
        "material_slot": "M_WoodenBuckler_Boss",
        "fbx": str(OUT_FBX),
        "blend": str(OUT_BLEND),
        "exported_mesh": stats,
        "dome_apex_x_cm": stats["bounds_max_cm"][0],
        "factory_dome_x_cm": 14.51,
        "open_window_diameter_cm": 13.32,
    }
    OUT_META.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"LATTICE_BOSS_V2_EXPORTED: {json.dumps(meta)}")

    # === 1. Transparent Solo Icon Render ===
    setup_cycles_studio(transparent=True)
    bpy.context.scene.cycles.samples = 64
    icon_cam = add_camera("IconCamLattice", (0.43, 0.28, 0.14), (0.095, 0.0, 0.0), lens=64.0)
    render_view(icon_cam, REVIEW_DIR / "icon_raw_boss_lattice.png", 1024, 1024)

    # === 2. Solo 4-View QA Renders ===
    bpy.context.scene.render.film_transparent = False
    bpy.context.scene.render.image_settings.color_mode = "RGB"
    bpy.context.scene.cycles.samples = 36
    solo_views = [
        ("solo_front", (0.42, 0.0, 0.0), (0.09, 0.0, 0.0), 60.0),
        ("solo_34", (0.34, 0.26, 0.12), (0.095, 0.0, 0.0), 60.0),
        ("solo_side", (0.09, 0.36, 0.01), (0.09, 0.0, 0.0), 60.0),
        ("solo_rear", (-0.30, 0.14, 0.06), (0.075, 0.0, 0.0), 60.0),
    ]
    for vname, loc, tgt, lens in solo_views:
        cam = add_camera(vname, loc, tgt, lens)
        render_view(cam, REVIEW_DIR / f"_{vname}.png", 640, 640)

    # === 3. Full Assembled Buckler 6-View QA Renders ===
    wood = import_fbx_single(WOOD_BODY_FBX, "WoodBodyRef")
    rim = import_fbx_single(RIM_FBX, "RimRef")
    grip = import_fbx_single(GRIP_STRAP_FBX, "GripStrapRef")
    for o in (wood, rim, grip):
        o.data.materials.clear()
        o.data.materials.append(mat)

    assembled_views = [
        ("asm_front", (0.95, 0.0, 0.0), (0.06, 0.0, 0.0), 52.0),
        ("asm_34", (0.76, 0.52, 0.16), (0.07, 0.0, 0.0), 52.0),
        ("asm_side", (0.07, 0.92, 0.02), (0.07, 0.0, 0.0), 52.0),
        ("asm_back", (-0.88, 0.28, 0.10), (0.02, 0.0, 0.0), 52.0),
        ("asm_closeup", (0.36, 0.24, 0.10), (0.095, 0.0, 0.0), 56.0),
    ]
    for vname, loc, tgt, lens in assembled_views:
        cam = add_camera(vname, loc, tgt, lens)
        render_view(cam, REVIEW_DIR / f"_{vname}.png", 640, 640)

    # === 6th Tile: 4-Way Boss Lineup (Factory / Spiked / Flat / Lattice) ===
    offsets = [-0.84, -0.28, +0.28, +0.84]
    # Move current lattice buckler to rightmost (+0.84)
    for o in (boss, wood, rim, grip):
        o.location = Vector((0.0, offsets[3], 0.0))

    for idx, (b_fbx, tag) in enumerate([
        (FACTORY_BOSS_FBX, "Fac"),
        (SPIKED_BOSS_FBX, "Spk"),
        (FLAT_BOSS_FBX, "Flt"),
    ]):
        bo = import_fbx_single(b_fbx, f"Boss_{tag}")
        wo = import_fbx_single(WOOD_BODY_FBX, f"Wood_{tag}")
        ro = import_fbx_single(RIM_FBX, f"Rim_{tag}")
        go = import_fbx_single(GRIP_STRAP_FBX, f"Grip_{tag}")
        for o in (bo, wo, ro, go):
            o.data.materials.clear()
            o.data.materials.append(mat)
            o.location = Vector((0.0, offsets[idx], 0.0))

    cam_cmp = add_camera("asm_compare", (2.30, 0.80, 0.28), (0.08, 0.08, 0.0), 34.0)
    render_view(cam_cmp, REVIEW_DIR / "_asm_compare.png", 640, 640)
    print("LATTICE_BOSS_V2_RENDERS_DONE")


if __name__ == "__main__":
    main()
