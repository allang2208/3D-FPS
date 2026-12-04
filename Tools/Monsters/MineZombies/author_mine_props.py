"""Blender 5.1 headless hero prop authoring for MineZombies:
  - SM_MinerHelmet (with UCX collision hull, headlamp bezel/lens/cable, inner sweatband)
  - SM_MinerPickaxe (92 cm heavy forged double-ended mining pickaxe + langet straps + grip wrap)
  - SM_MinerHammer (40 cm forged rock/drilling hammer with iron ferrule + chamfered head)
  - SM_MinerLantern (28 cm vintage hurricane kerosene oil lantern, origin at bail handle grip)
  - SM_MinerLantern_Projectile (same lantern centered at center of mass for 360 deg spinning throw)

All units exported in UE5 centimeters (Blender meters * 100 or scene unit_scale=0.01 -> FBX cm).
Outputs:
  - Master .blend: F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MineZombies/Props/MineProps_Master.blend
  - FBX exports:   F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MineZombies/Exports/Props/*.fbx
  - Review render: F:/FPSGAMEData/ArtReviews/MineZombies/V1_20261202/props_review.png
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

SRC_PROPS = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Props")
TEX_DIR = SRC_PROPS / "Textures"
EXP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Exports\Props")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\MineZombies\V1_20261202")
EXP_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def load_img(name: str, colorspace: str = "sRGB"):
    path = TEX_DIR / f"{name}.png"
    img = bpy.data.images.load(str(path), check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def make_pbr_mat(name: str, prefix: str, uv_scale: float = 1.0, emissive_prefix: str | None = None, emissive_strength: float = 0.0, alpha: float = 1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    # BaseColor
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_img(f"{prefix}_BC", "sRGB")
    nt.links.new(mp.outputs["Vector"], t_bc.inputs["Vector"])

    # ORM
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = load_img(f"{prefix}_ORM", "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    # Multiply AO into BC subtly for Cycles preview
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # Normal
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_img(f"{prefix}_N", "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if emissive_prefix:
        t_em = nt.nodes.new("ShaderNodeTexImage")
        t_em.image = load_img(emissive_prefix, "sRGB")
        nt.links.new(mp.outputs["Vector"], t_em.inputs["Vector"])
        nt.links.new(t_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emissive_strength

    if alpha < 0.999:
        bsdf.inputs["Alpha"].default_value = alpha
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.72
        bsdf.inputs["IOR"].default_value = 1.52

    return mat


def make_emissive_mat(name: str, color: tuple[float, float, float], strength: float):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.12
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def set_smooth_and_uv(obj: bpy.types.Object, angle_deg: float = 38.0, cube_scale: float = 0.35) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.faces_shade_smooth()
    bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.015)
    bpy.ops.object.mode_set(mode="OBJECT")
    # Weighted normals + smooth shading with sharp edge preservation via bevel/crease
    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.edges.ensure_lookup_table()
    # Mark edges sharper than angle_deg as sharp for crisp specular highlights
    rad = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if e.calc_face_angle(0.0) > rad:
                e.smooth = False
            else:
                e.smooth = True
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def add_lathe(bm: bmesh.types.BMesh, profile_rz: list[tuple[float, float]], segs: int = 36,
              mat_idx: int = 0, scale_x: float = 1.0, scale_y: float = 1.0,
              x_fn=None, z_fn=None, close_caps: bool = False) -> None:
    rings = []
    for r, z in profile_rz:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            px = r * ca * scale_x
            py = r * sa * scale_y
            pz = z
            if x_fn:
                px = x_fn(px, py, pz, a)
            if z_fn:
                pz = z_fn(px, py, pz, a)
            ring.append(bm.verts.new((px, py, pz)))
        rings.append(ring)
    for j in range(len(rings) - 1):
        r0, r1 = rings[j], rings[j + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            try:
                f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
                f.material_index = mat_idx
            except ValueError:
                pass
    if close_caps and len(rings) >= 2:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            if any(v.co.xy.length > 1e-4 for v in ring):
                try:
                    f = bm.faces.new(tuple(reversed(ring)) if rev else tuple(ring))
                    f.material_index = mat_idx
                except ValueError:
                    pass


def add_tube(bm: bmesh.types.BMesh, points: list[Vector], radii: list[float], segs: int = 14,
             mat_idx: int = 0, cap_ends: bool = True, oval_ratio: float = 1.0,
             ref_axis: Vector | None = None) -> None:
    rings = []
    prev_n = None
    for idx, p in enumerate(points):
        if idx == 0:
            t = (points[1] - points[0]).normalized()
        elif idx == len(points) - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[idx + 1] - points[idx - 1]).normalized()
        if prev_n is None:
            ref = ref_axis if ref_axis is not None else (Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0)))
            n = (ref - t * ref.dot(t)).normalized()
        else:
            n = (prev_n - t * prev_n.dot(t))
            if n.length < 1e-5:
                ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
                n = (ref - t * ref.dot(t)).normalized()
            else:
                n.normalize()
        b = t.cross(n).normalized()
        prev_n = n
        r = radii[idx]
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            offset = (n * math.cos(a) + b * (math.sin(a) * oval_ratio)) * r
            ring.append(bm.verts.new(p + offset))
        rings.append(ring)
    for j in range(len(rings) - 1):
        r0, r1 = rings[j], rings[j + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
                f.material_index = mat_idx
            except ValueError:
                pass
    if cap_ends and len(rings) >= 2:
        try:
            f0 = bm.faces.new(tuple(reversed(rings[0])))
            f0.material_index = mat_idx
        except ValueError:
            pass
        try:
            f1 = bm.faces.new(tuple(rings[-1]))
            f1.material_index = mat_idx
        except ValueError:
            pass


def add_spiral_leather_wrap(bm: bmesh.types.BMesh, z_start: float, z_end: float, rx: float, ry: float,
                            turns: float = 6.5, strap_thick: float = 0.0014, mat_idx: int = 2,
                            bend_fn=None) -> None:
    """Flush tight wrapped leather grip sleeve hugging an oval wooden shaft with subtle spiral seam ridges."""
    n_z = max(24, int(turns * 8))
    segs = 20
    thick = min(0.0014, strap_thick * 0.55)
    rings = []
    for iz in range(n_z + 1):
        tz = iz / n_z
        z = z_start + tz * (z_end - z_start)
        bx = bend_fn(z) if bend_fn else 0.0
        # Smooth end taper so sleeve blends cleanly into wood at both ends
        end_taper = min(1.0, tz / 0.08, (1.0 - tz) / 0.08)
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            # Helical phase produces realistic overlapping leather tape seams with zero protrusion!
            phase = (tz * turns - s / segs) % 1.0
            ridge = 0.55 + 0.45 * math.sin(phase * math.pi)
            dr = thick * ridge * end_taper
            px = bx + math.cos(ang) * (rx + dr)
            py = math.sin(ang) * (ry + dr)
            ring.append(bm.verts.new(Vector((px, py, z))))
        rings.append(ring)
    for j in range(len(rings) - 1):
        r0, r1 = rings[j], rings[j + 1]
        for s in range(segs):
            ns = (s + 1) % segs
            try:
                f = bm.faces.new((r0[s], r0[ns], r1[ns], r1[s]))
                f.material_index = mat_idx
            except ValueError:
                pass


def add_cylinder_at(bm: bmesh.types.BMesh, mat4: Matrix, radius: float, depth: float, segs: int = 24, mat_idx: int = 0) -> None:
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=radius, depth=depth, matrix=mat4
    )
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_box_at(bm: bmesh.types.BMesh, mat4: Matrix, size: Vector, bevel: float = 0.0, mat_idx: int = 0) -> None:
    m = mat4 @ Matrix.Diagonal((size.x, size.y, size.z, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = res["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)


# ============================================================================
# 1. SM_MinerHelmet (origin at skull crown seat, +X forward, +Z up)
# ============================================================================
def build_helmet(mats: dict) -> tuple[bpy.types.Object, bpy.types.Object]:
    bm = bmesh.new()
    # Materials: 0=HelmetEnamel, 1=Iron, 2=Brass, 3=HeadlampLens

    # Double-walled miner helmet shell with front bill & flared rear rain-guard brim
    outer_prof = [
        (0.004, 0.132), (0.032, 0.130), (0.062, 0.118), (0.084, 0.096),
        (0.097, 0.066), (0.102, 0.032), (0.104, 0.008),
        # Flared brim
        (0.120, 0.002), (0.126, -0.004), (0.122, -0.008),
        # Inner brim & interior dome wall (gives solid thickness when knocked off!)
        (0.098, 0.001), (0.094, 0.030), (0.088, 0.065), (0.070, 0.096), (0.038, 0.118), (0.004, 0.124)
    ]

    def brim_x(px, py, pz, a):
        # Elongate front visor (+X) and subtle rear brim (-X) near brim height
        if pz < 0.015:
            brim_w = max(0.0, 1.0 - abs(pz) / 0.020)
            ca = math.cos(a)
            if ca > 0.15:
                px += 0.026 * (ca ** 1.6) * brim_w
            elif ca < -0.2:
                px += 0.012 * ((-ca) ** 1.4) * brim_w * (-1.0)
        return px

    def brim_z(px, py, pz, a):
        # Gentle downward dip on front visor and rear brim
        if pz < 0.010 and math.hypot(px, py) > 0.105:
            ca = math.cos(a)
            pz -= 0.008 * max(0.0, ca) + 0.005 * max(0.0, -ca)
        return pz

    add_lathe(bm, outer_prof, segs=44, mat_idx=0, scale_x=1.14, scale_y=1.04, x_fn=brim_x, z_fn=brim_z, close_caps=True)

    # Central reinforcing top crest rib running front-to-back (classic vintage miner hard hat!)
    crest_pts = []
    crest_rad = []
    for i in range(17):
        t = i / 16.0
        ang = -0.34 * math.pi + t * 0.68 * math.pi  # -61 deg back to +61 deg front
        cx = math.sin(ang) * 0.118
        cz = math.cos(ang) * 0.132 + 0.002
        crest_pts.append(Vector((cx, 0.0, cz)))
        taper = math.sin(t * math.pi)
        crest_rad.append(0.006 + 0.008 * taper)
    add_tube(bm, crest_pts, crest_rad, segs=12, mat_idx=0, oval_ratio=0.72)

    # Twin subtle side stiffening flutes tucked cleanly into shell
    for side in (-1.0, 1.0):
        flute_pts = []
        flute_rad = []
        for i in range(13):
            t = i / 12.0
            ang = -0.24 * math.pi + t * 0.48 * math.pi
            cx = math.sin(ang) * 0.108
            cy = side * (0.051 + 0.015 * math.sin(t * math.pi))
            cz = math.cos(ang) * 0.114 + 0.002
            flute_pts.append(Vector((cx, cy, cz)))
            flute_rad.append(0.0025 + 0.0032 * math.sin(t * math.pi))
        add_tube(bm, flute_pts, flute_rad, segs=10, mat_idx=0, oval_ratio=0.55)

    # 8 perimeter iron rivets around the lower shell rim
    for i in range(8):
        a = (i + 0.5) * (2.0 * math.pi / 8.0)
        rx = math.cos(a) * 0.118
        ry = math.sin(a) * 0.107
        rz = 0.014
        m = Matrix.Translation((rx, ry, rz)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.radians(90), 4, "Y")
        add_cylinder_at(bm, m, 0.0038, 0.004, segs=10, mat_idx=1)

    # Inner dark leather suspension sweatband ring
    sweat_prof = [(0.095, -0.002), (0.095, 0.022), (0.092, 0.022), (0.092, -0.002)]
    add_lathe(bm, sweat_prof, segs=32, mat_idx=1, scale_x=1.12, scale_y=1.02, close_caps=False)

    # Front riveted headlamp mounting bracket
    add_box_at(bm, Matrix.Translation((0.118, 0.0, 0.036)) @ Matrix.Rotation(math.radians(-14), 4, "Y"),
               Vector((0.012, 0.038, 0.042)), bevel=0.002, mat_idx=1)

    # Headlamp cylindrical housing + stepped brass bezel + glowing convex lens (pitched -7 deg down)
    lamp_pivot = Matrix.Translation((0.136, 0.0, 0.042)) @ Matrix.Rotation(math.radians(97), 4, "Y")
    # Main iron housing cylinder
    add_cylinder_at(bm, lamp_pivot, 0.024, 0.038, segs=28, mat_idx=1)
    # Rear cap dome
    add_cylinder_at(bm, lamp_pivot @ Matrix.Translation((0, 0, -0.021)), 0.020, 0.008, segs=24, mat_idx=1)
    # Flared brass front bezel ring
    add_cylinder_at(bm, lamp_pivot @ Matrix.Translation((0, 0, 0.021)), 0.0285, 0.010, segs=28, mat_idx=2)
    # Slightly protruding glowing glass lens disc
    add_cylinder_at(bm, lamp_pivot @ Matrix.Translation((0, 0, 0.0245)), 0.0242, 0.005, segs=28, mat_idx=3)
    # Top switch toggle + side brass nut
    add_box_at(bm, Matrix.Translation((0.134, 0.0, 0.068)), Vector((0.012, 0.010, 0.008)), bevel=0.0015, mat_idx=2)

    # Contour-hugging power wire routing flush along the right side of the helmet shell to rear clip
    wire_pts = []
    for i in range(13):
        t = i / 12.0
        a = math.radians(12.0 + t * 168.0)  # +12 deg (side of lamp) -> +180 deg (rear clip)
        wz = 0.038 * (1.0 - t) + 0.016 * t
        r_base = 0.102 + (0.032 - wz) * 0.08  # exact outer shell profile radius at wz
        r_w = r_base + 0.0018
        wire_pts.append(Vector((math.cos(a) * r_w * 1.14, math.sin(a) * r_w * 1.04, wz)))
    add_tube(bm, wire_pts, [0.0028] * len(wire_pts), segs=8, mat_idx=1)
    add_box_at(bm, Matrix.Translation((-0.123, 0.0, 0.016)), Vector((0.010, 0.018, 0.016)), bevel=0.0015, mat_idx=1)

    mesh = bpy.data.meshes.new("SM_MinerHelmet")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SM_MinerHelmet", mesh)
    bpy.context.collection.objects.link(obj)
    for m in (mats["HelmetEnamel"], mats["Iron"], mats["Brass"], mats["HeadlampLens"]):
        obj.data.materials.append(m)
    set_smooth_and_uv(obj, angle_deg=38.0)

    # Apply seamless azimuthal-equidistant dome UVs on enamel shell (mat_idx == 0) so ZERO vertical side seam appears!
    bm_uv = bmesh.new()
    bm_uv.from_mesh(obj.data)
    uv_lay = bm_uv.loops.layers.uv.verify()
    for f in bm_uv.faces:
        if f.material_index == 0:
            for lp in f.loops:
                co = lp.vert.co
                nx = co.x / 1.14
                ny = co.y / 1.04
                horiz = math.hypot(nx, ny)
                theta = math.atan2(horiz, max(0.005, co.z + 0.015))  # 0 at crown -> ~pi/2 at brim
                r_uv = min(0.47, (theta / (math.pi * 0.54)) * 0.46)
                az = math.atan2(ny, nx)
                lp[uv_lay].uv = (0.5 + r_uv * math.cos(az), 0.5 + r_uv * math.sin(az))
    bm_uv.to_mesh(obj.data)
    bm_uv.free()
    obj.data.update()

    # Build clean convex hull collision UCX_SM_MinerHelmet_00 for headshot knockoff physics
    ucx_bm = bmesh.new()
    bmesh.ops.create_icosphere(ucx_bm, subdivisions=2, radius=1.0)
    for v in ucx_bm.verts:
        v.co.x *= 0.142
        v.co.y *= 0.124
        v.co.z = v.co.z * 0.072 + 0.062
    ucx_mesh = bpy.data.meshes.new("UCX_SM_MinerHelmet_00")
    ucx_bm.to_mesh(ucx_mesh)
    ucx_bm.free()
    ucx_obj = bpy.data.objects.new("UCX_SM_MinerHelmet_00", ucx_mesh)
    bpy.context.collection.objects.link(ucx_obj)

    return obj, ucx_obj


# ============================================================================
# 2. SM_MinerPickaxe (92 cm, origin at right-hand grip, shaft +Z, spike +X)
# ============================================================================
def build_pickaxe(mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    # Materials: 0=Wood, 1=Iron

    # Wooden shaft: Z from -0.26 m (butt) to +0.66 m (head top), total 0.92 m
    shaft_pts = []
    shaft_rad = []
    n_s = 22
    for i in range(n_s):
        t = i / (n_s - 1)
        z = -0.26 + t * 0.92
        # Subtle organic hand-worn swell at butt, tapered grip, flared eye head
        r = 0.0185
        if t < 0.08:
            r += 0.0035 * (1.0 - t / 0.08)
        elif t > 0.80:
            r += 0.0080 * ((t - 0.80) / 0.20) ** 1.4
        # Slight subtle natural bend in wood
        bend_x = 0.003 * math.sin(t * math.pi)
        shaft_pts.append(Vector((bend_x, 0.0, z)))
        shaft_rad.append(r)
    add_tube(bm, shaft_pts, shaft_rad, segs=18, mat_idx=0, oval_ratio=0.76)

    # Smooth continuous spiral leather grip wraps (primary lower grip & upper left-hand grip)
    bend_fn = lambda z: 0.003 * math.sin(((z + 0.26) / 0.92) * math.pi)
    add_spiral_leather_wrap(bm, -0.09, 0.08, rx=0.0188, ry=0.0144, turns=6.5, strap_thick=0.0028, mat_idx=2, bend_fn=bend_fn)
    add_spiral_leather_wrap(bm, 0.22, 0.35, rx=0.0188, ry=0.0144, turns=5.0, strap_thick=0.0026, mat_idx=2, bend_fn=bend_fn)

    # Forged iron head central eye block at Z = +0.595 m
    head_z = 0.595
    add_box_at(bm, Matrix.Translation((0.0, 0.0, head_z)), Vector((0.068, 0.052, 0.062)), bevel=0.006, mat_idx=1)
    # Top iron wedge sticking slightly out above eye
    add_box_at(bm, Matrix.Translation((0.0, 0.0, head_z + 0.036)), Vector((0.038, 0.026, 0.016)), bevel=0.003, mat_idx=1)

    # Side reinforcement cheek straps (langets) extending down handle with rivets
    for side in (-1.0, 1.0):
        add_box_at(bm, Matrix.Translation((side * 0.024, 0.0, head_z - 0.068)),
                   Vector((0.006, 0.022, 0.115)), bevel=0.0015, mat_idx=1)
        for rz in (head_z - 0.048, head_z - 0.098):
            m = Matrix.Translation((side * 0.0275, 0.0, rz)) @ Matrix.Rotation(math.radians(90), 4, "Y")
            add_cylinder_at(bm, m, 0.0042, 0.004, segs=10, mat_idx=1)

    # Front curved sharp pick spike (+X, arching gently downward)
    spike_rings = []
    for i in range(13):
        t = i / 12.0
        px = 0.030 + t * 0.255
        pz = head_z + 0.006 - (t ** 1.85) * 0.072
        # Diamond cross-section tapering cleanly to a forged tip
        wy = (1.0 - 0.88 * t) * 0.019
        wz = (1.0 - 0.88 * t) * 0.023
        if i == 12:
            wy, wz = 0.002, 0.002
        ring = [
            bm.verts.new((px, 0.0, pz + wz)),
            bm.verts.new((px, wy, pz)),
            bm.verts.new((px, 0.0, pz - wz)),
            bm.verts.new((px, -wy, pz)),
        ]
        spike_rings.append(ring)
    for j in range(len(spike_rings) - 1):
        r0, r1 = spike_rings[j], spike_rings[j + 1]
        for k in range(4):
            nk = (k + 1) % 4
            f = bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
            f.material_index = 1
    bm.faces.new(tuple(spike_rings[-1])).material_index = 1

    # Rear curved mattock / chisel blade (-X, widens laterally into beveled flat blade)
    blade_rings = []
    for i in range(13):
        t = i / 12.0
        px = -0.030 - t * 0.235
        pz = head_z + 0.005 - (t ** 1.80) * 0.065
        wy = 0.017 + 0.013 * (t ** 0.7)  # widens to ~6.0 cm wide chisel blade
        wz = 0.022 * (1.0 - 0.84 * t)    # thins down to sharp edge
        if i == 12:
            wz = 0.0022
        ring = [
            bm.verts.new((px, -wy * 0.75, pz + wz)),
            bm.verts.new((px, wy * 0.75, pz + wz)),
            bm.verts.new((px, wy, pz)),
            bm.verts.new((px, wy * 0.75, pz - wz)),
            bm.verts.new((px, -wy * 0.75, pz - wz)),
            bm.verts.new((px, -wy, pz)),
        ]
        blade_rings.append(ring)
    for j in range(len(blade_rings) - 1):
        r0, r1 = blade_rings[j], blade_rings[j + 1]
        for k in range(6):
            nk = (k + 1) % 6
            f = bm.faces.new((r0[k], r1[k], r1[nk], r0[nk]))
            f.material_index = 1
    bm.faces.new(tuple(reversed(blade_rings[-1]))).material_index = 1

    mesh = bpy.data.meshes.new("SM_MinerPickaxe")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SM_MinerPickaxe", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats["Wood"])
    obj.data.materials.append(mats["Iron"])
    obj.data.materials.append(mats["Leather"])
    set_smooth_and_uv(obj, angle_deg=36.0)
    return obj


# ============================================================================
# 3. SM_MinerHammer (40 cm, origin at hand grip, shaft +Z, strike face +X)
# ============================================================================
def build_hammer(mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    # Materials: 0=Wood, 1=Iron, 2=Leather

    # Hickory shaft: Z from -0.12 m (butt) to +0.292 m (top through eye)
    pts, rads = [], []
    for i in range(18):
        t = i / 17.0
        z = -0.12 + t * 0.412
        r = 0.0165
        if t < 0.14:
            r += 0.0038 * (1.0 - t / 0.14)
        elif t > 0.76:
            r += 0.0042 * ((t - 0.76) / 0.24)
        pts.append(Vector((0.0, 0.0, z)))
        rads.append(r)
    add_tube(bm, pts, rads, segs=18, mat_idx=0, oval_ratio=0.78)

    # Smooth spiral leather wrap around handle grip
    add_spiral_leather_wrap(bm, -0.075, 0.065, rx=0.0168, ry=0.0132, turns=6.0, strap_thick=0.0025, mat_idx=2)

    # Forged iron neck ferrule sleeve tightly hugging oval handle under hammer head
    add_cylinder_at(bm, Matrix.Translation((0, 0, 0.204)) @ Matrix.Diagonal((1.0, 0.78, 1.0, 1.0)), 0.0202, 0.036, segs=20, mat_idx=1)

    # Continuous one-piece forged octagonal drilling/rock hammer head lofted along X!
    hz = 0.252
    # Stations: (x, half_width_y, half_height_z, chamfer_ratio)
    stations = [
        (-0.086, 0.020, 0.007, 0.25),  # rear rock-splitting wedge tip
        (-0.078, 0.024, 0.014, 0.28),
        (-0.056, 0.028, 0.026, 0.30),
        (-0.030, 0.030, 0.028, 0.32),  # waist bulge around eye
        ( 0.000, 0.031, 0.030, 0.32),  # eye center
        ( 0.030, 0.030, 0.028, 0.32),
        ( 0.052, 0.026, 0.025, 0.30),  # neck before striking poll
        ( 0.066, 0.029, 0.029, 0.30),  # flared octagonal sledge face collar
        ( 0.082, 0.028, 0.028, 0.30),
        ( 0.088, 0.023, 0.023, 0.30),  # chamfered striking face
    ]
    h_rings = []
    for sx, wy, wz, ch in stations:
        cy = wy * (1.0 - ch)
        cz = wz * (1.0 - ch)
        ring = [
            bm.verts.new((sx, -cy, hz + wz)),
            bm.verts.new((sx,  cy, hz + wz)),
            bm.verts.new((sx,  wy, hz + cz)),
            bm.verts.new((sx,  wy, hz - cz)),
            bm.verts.new((sx,  cy, hz - wz)),
            bm.verts.new((sx, -cy, hz - wz)),
            bm.verts.new((sx, -wy, hz - cz)),
            bm.verts.new((sx, -wy, hz + cz)),
        ]
        h_rings.append(ring)
    for j in range(len(h_rings) - 1):
        r0, r1 = h_rings[j], h_rings[j + 1]
        for k in range(8):
            nk = (k + 1) % 8
            f = bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
            f.material_index = 1
    bm.faces.new(tuple(reversed(h_rings[0]))).material_index = 1
    bm.faces.new(tuple(h_rings[-1])).material_index = 1

    # Top forged wedge inside eye
    add_box_at(bm, Matrix.Translation((0.0, 0.0, hz + 0.033)), Vector((0.026, 0.016, 0.010)), bevel=0.002, mat_idx=1)

    mesh = bpy.data.meshes.new("SM_MinerHammer")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SM_MinerHammer", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats["Wood"])
    obj.data.materials.append(mats["Iron"])
    obj.data.materials.append(mats["Leather"])
    set_smooth_and_uv(obj, angle_deg=36.0)
    return obj


# ============================================================================
# 4. SM_MinerLantern (28 cm vintage hurricane kerosene oil lantern)
#    z_shift = -0.28 puts bail handle top at Z=0 (hand grip);
#    z_shift = -0.11 puts center of mass at Z=0 (spinning thrown projectile).
# ============================================================================
def build_lantern(name: str, z_shift: float, mats: dict) -> bpy.types.Object:
    bm = bmesh.new()
    # Materials: 0=Iron, 1=Brass, 2=LanternGlass, 3=LanternFlame

    # 1) Stepped rolled-iron fuel tank base (z: 0.000 -> 0.062)
    tank_prof = [
        (0.002, 0.000), (0.064, 0.000), (0.068, 0.004), (0.066, 0.012),
        (0.060, 0.018), (0.062, 0.036), (0.056, 0.052), (0.042, 0.060),
        (0.032, 0.064), (0.032, 0.072), (0.038, 0.074), (0.038, 0.078),
        (0.026, 0.080),
    ]
    add_lathe(bm, tank_prof, segs=36, mat_idx=0, close_caps=True)

    # Brass fuel filler cap on tank shoulder + brass wick knob on side
    add_cylinder_at(bm, Matrix.Translation((0.046, 0.0, 0.057)) @ Matrix.Rotation(math.radians(24), 4, "Y"), 0.009, 0.010, segs=16, mat_idx=1)
    add_cylinder_at(bm, Matrix.Translation((-0.056, 0.0, 0.066)) @ Matrix.Rotation(math.radians(90), 4, "Y"), 0.003, 0.026, segs=12, mat_idx=1)
    add_cylinder_at(bm, Matrix.Translation((-0.069, 0.0, 0.066)) @ Matrix.Rotation(math.radians(90), 4, "Y"), 0.009, 0.004, segs=16, mat_idx=1)

    # Brass burner cone & wick holder inside globe base
    burner_prof = [(0.026, 0.078), (0.024, 0.090), (0.016, 0.098), (0.010, 0.100)]
    add_lathe(bm, burner_prof, segs=24, mat_idx=1, close_caps=True)

    # Inner glowing teardrop kerosene flame core (z: 0.100 -> 0.148)
    flame_prof = [
        (0.002, 0.099), (0.010, 0.104), (0.014, 0.114), (0.013, 0.126),
        (0.008, 0.138), (0.003, 0.147), (0.0005, 0.151)
    ]
    add_lathe(bm, flame_prof, segs=18, mat_idx=3, close_caps=True)

    # 2) Bulged pear-shaped hurricane glass globe (z: 0.080 -> 0.180)
    globe_prof = [
        (0.032, 0.080), (0.038, 0.092), (0.046, 0.112), (0.048, 0.130),
        (0.044, 0.150), (0.036, 0.168), (0.032, 0.180),
        # Inner wall for authentic glass refraction & solid thickness
        (0.030, 0.180), (0.034, 0.168), (0.042, 0.150), (0.046, 0.130),
        (0.044, 0.112), (0.036, 0.092), (0.030, 0.080),
    ]
    add_lathe(bm, globe_prof, segs=36, mat_idx=2, close_caps=False)

    # 3) Upper globe-retainer plate, vented chimney hood & bell cap (z: 0.178 -> 0.236)
    hood_prof = [
        (0.030, 0.178), (0.044, 0.178), (0.046, 0.182), (0.036, 0.186),
        (0.034, 0.198), (0.048, 0.204), (0.050, 0.208), (0.036, 0.214),
        (0.024, 0.226), (0.016, 0.232), (0.002, 0.235)
    ]
    add_lathe(bm, hood_prof, segs=32, mat_idx=0, close_caps=True)

    # 4) Twin curved hollow side air-draft tubes (iconic hurricane lantern silhouette!)
    for side in (-1.0, 1.0):
        tube_pts = [
            Vector((0.0, side * 0.056, 0.046)),
            Vector((0.0, side * 0.068, 0.066)),
            Vector((0.0, side * 0.072, 0.110)),
            Vector((0.0, side * 0.070, 0.156)),
            Vector((0.0, side * 0.062, 0.188)),
            Vector((0.0, side * 0.046, 0.206)),
            Vector((0.0, side * 0.028, 0.212)),
        ]
        add_tube(bm, tube_pts, [0.0068] * len(tube_pts), segs=12, mat_idx=0)
        # Side mounting ear brackets for bail handle
        add_box_at(bm, Matrix.Translation((0.0, side * 0.064, 0.184)), Vector((0.012, 0.012, 0.014)), bevel=0.002, mat_idx=0)

    # 5) Protective horizontal wire guard ring + 2 vertical cross-bars
    ring_pts = [Vector((math.cos(2 * math.pi * i / 28) * 0.054, math.sin(2 * math.pi * i / 28) * 0.054, 0.128)) for i in range(29)]
    add_tube(bm, ring_pts, [0.0024] * len(ring_pts), segs=8, mat_idx=0, cap_ends=False)
    for side in (-1.0, 1.0):
        bar_pts = [
            Vector((side * 0.044, 0.0, 0.078)),
            Vector((side * 0.054, 0.0, 0.110)),
            Vector((side * 0.055, 0.0, 0.140)),
            Vector((side * 0.044, 0.0, 0.180)),
        ]
        add_tube(bm, bar_pts, [0.0024] * len(bar_pts), segs=8, mat_idx=0)

    # 6) Tall arched wire bail carrying handle (top apex at Z = 0.280)
    bail_pts = []
    for i in range(21):
        t = i / 20.0
        a = t * math.pi  # 0 (+Y) -> pi (-Y)
        by = math.cos(a) * 0.066
        bz = 0.184 + math.sin(a) * 0.096
        bail_pts.append(Vector((0.0, by, bz)))
    add_tube(bm, bail_pts, [0.0032] * len(bail_pts), segs=10, mat_idx=0)

    # Shift Z so origin is at grip (z_shift=-0.28) or CoM (z_shift=-0.115)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector((0.0, 0.0, z_shift)))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for m in (mats["Iron"], mats["Brass"], mats["LanternGlass"], mats["LanternFlame"]):
        obj.data.materials.append(m)
    set_smooth_and_uv(obj, angle_deg=38.0)
    return obj


def export_fbx(objs: list[bpy.types.Object], path: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )


def render_review_sheet(helmet, pickaxe, hammer, lantern) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.view_settings.view_transform = "AgX"

    # Arrange props nicely on a clean studio line for review
    orig_locs = [o.location.copy() for o in (helmet, pickaxe, hammer, lantern)]
    orig_rots = [o.rotation_euler.copy() for o in (helmet, pickaxe, hammer, lantern)]

    helmet.location = (-0.64, 0.0, 0.16)
    helmet.rotation_euler = (0.0, 0.0, math.radians(-32))

    pickaxe.location = (-0.12, 0.0, 0.30)
    pickaxe.rotation_euler = (math.radians(6), math.radians(-8), math.radians(-18))

    hammer.location = (0.34, 0.0, 0.24)
    hammer.rotation_euler = (math.radians(5), math.radians(8), math.radians(-22))

    lantern.location = (0.68, 0.0, 0.42)
    lantern.rotation_euler = (0.0, 0.0, math.radians(-22))

    # Neutral dark-studio world + 3-point lighting
    world = bpy.data.worlds.new("PropReviewWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.08, 0.085, 0.095, 1.0)
    bg.inputs["Strength"].default_value = 0.7

    for lname, loc, energy, size, color in [
        ("Key", (1.4, -2.2, 1.8), 320.0, 1.3, (1.0, 0.96, 0.90)),
        ("Fill", (-1.8, -1.6, 1.0), 110.0, 1.8, (0.78, 0.86, 1.0)),
        ("Rim", (0.0, 2.0, 1.6), 200.0, 1.2, (1.0, 0.90, 0.78)),
    ]:
        ldata = bpy.data.lights.new(lname, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(lname, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = loc
        direction = Vector((0.02, 0.0, 0.44)) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 50.0
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = (0.02, -2.55, 0.56)
    cam.rotation_euler = (Vector((0.02, 0.0, 0.46)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    scene.render.filepath = str(REV_DIR / "props_review.png")
    bpy.ops.render.render(write_still=True)

    # Restore original zero transforms and update depsgraph before measuring/saving
    for o, loc, rot in zip((helmet, pickaxe, hammer, lantern), orig_locs, orig_rots):
        o.location = loc
        o.rotation_euler = rot
    bpy.context.view_layer.update()


def main() -> None:
    clear_scene()
    mats = {
        "HelmetEnamel": make_pbr_mat("MI_MineProp_HelmetEnamel", "T_MineProp_Helmet", uv_scale=1.8),
        "Iron": make_pbr_mat("MI_MineProp_Iron", "T_MineProp_Iron", uv_scale=2.0),
        "Wood": make_pbr_mat("MI_MineProp_Wood", "T_MineProp_Wood", uv_scale=1.6),
        "Leather": make_pbr_mat("MI_MineProp_Leather", "T_MineProp_Leather", uv_scale=2.2),
        "Brass": make_pbr_mat("MI_MineProp_Brass", "T_MineProp_Brass", uv_scale=2.0),
        "HeadlampLens": make_emissive_mat("MI_MineProp_HeadlampLens", (1.0, 0.86, 0.56), 10.0),
        "LanternGlass": make_pbr_mat("MI_MineProp_LanternGlass", "T_MineProp_LanternGlass", uv_scale=1.0,
                                     emissive_prefix="T_MineProp_LanternGlass_Emissive", emissive_strength=3.2, alpha=0.38),
        "LanternFlame": make_emissive_mat("MI_MineProp_LanternFlame", (1.0, 0.58, 0.14), 18.0),
    }

    helmet, helmet_ucx = build_helmet(mats)
    pickaxe = build_pickaxe(mats)
    hammer = build_hammer(mats)
    lantern = build_lantern("SM_MinerLantern", z_shift=-0.28, mats=mats)
    lantern_proj = build_lantern("SM_MinerLantern_Projectile", z_shift=-0.115, mats=mats)

    # Export clean zero-origin FBX files (100x scale handled cleanly by UE import or scene units)
    export_fbx([helmet, helmet_ucx], EXP_DIR / "SM_MinerHelmet.fbx")
    export_fbx([pickaxe], EXP_DIR / "SM_MinerPickaxe.fbx")
    export_fbx([hammer], EXP_DIR / "SM_MinerHammer.fbx")
    export_fbx([lantern], EXP_DIR / "SM_MinerLantern.fbx")
    export_fbx([lantern_proj], EXP_DIR / "SM_MinerLantern_Projectile.fbx")

    # Hide UCX and projectile duplicate for review render
    helmet_ucx.hide_render = True
    lantern_proj.hide_render = True
    render_review_sheet(helmet, pickaxe, hammer, lantern)

    stats = {}
    for o in (helmet, pickaxe, hammer, lantern, lantern_proj):
        tris = sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        dims = Vector((max(p.x for p in bb) - min(p.x for p in bb),
                       max(p.y for p in bb) - min(p.y for p in bb),
                       max(p.z for p in bb) - min(p.z for p in bb)))
        stats[o.name] = {
            "tris": tris,
            "dims_cm": [round(dims.x * 100, 1), round(dims.y * 100, 1), round(dims.z * 100, 1)],
            "materials": [m.name for m in o.data.materials],
        }
    (SRC_PROPS / "props_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC_PROPS / "MineProps_Master.blend"))
    print("PROPS COMPLETE:", json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
