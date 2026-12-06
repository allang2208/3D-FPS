"""Blender 5.1 headless hero weapon authoring for AHammerMinerZombie (矿工（短锤）):
  - SM_MinerShortHammer: 46 cm stout forged octagonal mine single-jack drilling short hammer
    * Origin (0,0,0) at RightHand 5-finger palm grip pocket (+Z shaft, +X main striking face)
    * Chunky 16.5 cm octagonal forged steel head (6.8x6.8 cm chamfered flat face + crowned rear poll)
    * Forged overstrike steel collar + twin iron langet cheek straps + 4 brass rivets + eye wedge
    * Hickory oval shaft + tight spiral leather friction wrap + brass retaining rings + iron butt cap & lanyard ring
    * 2-piece convex collision hulls (UCX_SM_MinerShortHammer_00 handle + UCX_SM_MinerShortHammer_01 head)
  - Saves master blend, exports FBX, and renders a 4-view Cycles QA sheet (including scale comparison vs Pickaxe & Rock Hammer).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

SRC_PROPS = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Props")
TEX_DIR = SRC_PROPS / "Textures"
PROPS_MASTER = SRC_PROPS / "MineProps_Master.blend"
EXP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Exports\Props")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HammerMiner\V1_20261206")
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


def make_pbr_mat(name: str, prefix: str, uv_scale: float = 1.8):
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

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = load_img(f"{prefix}_BC", "sRGB")
    nt.links.new(mp.outputs["Vector"], t_bc.inputs["Vector"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = load_img(f"{prefix}_ORM", "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"
    mix_ao.blend_type = "MULTIPLY"
    mix_ao.inputs["Factor"].default_value = 0.55
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = load_img(f"{prefix}_N", "Non-Color")
    nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def set_smooth_and_uv(obj: bpy.types.Object, angle_deg: float = 34.0) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.faces_shade_smooth()
    bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.015)
    bpy.ops.object.mode_set(mode="OBJECT")

    mesh = obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.edges.ensure_lookup_table()
    rad = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) <= rad
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


def add_tube(bm: bmesh.types.BMesh, points: list[Vector], radii: list[float], segs: int = 20,
             mat_idx: int = 0, cap_ends: bool = True, oval_ratio: float = 1.0) -> None:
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
            ref = Vector((1, 0, 0)) if abs(t.x) < 0.9 else Vector((0, 1, 0))
            n = (ref - t * ref.dot(t)).normalized()
        else:
            n = prev_n - t * prev_n.dot(t)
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


def add_spiral_leather_wrap(bm: bmesh.types.BMesh, z_start: float, z_end: float,
                            rx: float, ry: float, turns: float = 6.5,
                            strap_thick: float = 0.0014, mat_idx: int = 2) -> None:
    n_z = max(28, int(turns * 9))
    segs = 22
    rings = []
    for iz in range(n_z + 1):
        tz = iz / n_z
        z = z_start + tz * (z_end - z_start)
        end_taper = min(1.0, tz / 0.08, (1.0 - tz) / 0.08)
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            phase = (tz * turns - s / segs) % 1.0
            ridge = 0.52 + 0.48 * math.sin(phase * math.pi)
            dr = strap_thick * ridge * end_taper
            ring.append(bm.verts.new(Vector((math.cos(ang) * (rx + dr), math.sin(ang) * (ry + dr), z))))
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


def add_cylinder_at(bm: bmesh.types.BMesh, mat4: Matrix, radius: float, depth: float,
                    segs: int = 24, mat_idx: int = 0) -> None:
    res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=segs,
        radius1=radius, radius2=radius, depth=depth, matrix=mat4,
    )
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx


def add_box_at(bm: bmesh.types.BMesh, mat4: Matrix, size: Vector, bevel: float = 0.0, mat_idx: int = 0) -> None:
    m = mat4 @ Matrix.Diagonal((size.x, size.y, size.z, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = res["verts"]
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_idx
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, affect="EDGES", clamp_overlap=True)


def add_torus_ring(bm: bmesh.types.BMesh, center: Vector, major_r: float, minor_r: float,
                   rot_euler: Euler, major_segs: int = 20, minor_segs: int = 10, mat_idx: int = 1) -> None:
    rot_m = rot_euler.to_matrix().to_4x4()
    xf = Matrix.Translation(center) @ rot_m
    rings = []
    for i in range(major_segs):
        a = 2.0 * math.pi * i / major_segs
        ca, sa = math.cos(a), math.sin(a)
        ring = []
        for j in range(minor_segs):
            b = 2.0 * math.pi * j / minor_segs
            cb, sb = math.cos(b), math.sin(b)
            r = major_r + minor_r * cb
            p = xf @ Vector((r * ca, r * sa, minor_r * sb))
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for i in range(major_segs):
        ni = (i + 1) % major_segs
        r0, r1 = rings[i], rings[ni]
        for j in range(minor_segs):
            nj = (j + 1) % minor_segs
            try:
                f = bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
                f.material_index = mat_idx
            except ValueError:
                pass


def build_short_hammer(mats: dict) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    """Build 46 cm stout forged octagonal mine single-jack drilling short hammer + 2-part UCX collision."""
    bm = bmesh.new()
    # Material slots: 0=Wood, 1=Iron, 2=Leather, 3=Brass

    # 1) Ergonomic swelled hickory shaft: Z from -0.125 m (butt) to +0.320 m (through eye)
    pts, rads = [], []
    n_s = 22
    for i in range(n_s):
        t = i / (n_s - 1)
        z = -0.125 + t * 0.445
        # Subtle anti-slip butt flare -> contoured grip waist -> sturdy upper flare into steel eye
        r = 0.0176
        if t < 0.14:
            r += 0.0046 * ((1.0 - t / 0.14) ** 1.35)
        elif t < 0.45:
            # Slight ergonomic palm swell around Z=0 (t ~ 0.28)
            r += 0.0008 * math.sin(((t - 0.14) / 0.31) * math.pi)
        elif t > 0.68:
            r += 0.0052 * (((t - 0.68) / 0.32) ** 1.45)
        pts.append(Vector((0.0, 0.0, z)))
        rads.append(r)
    add_tube(bm, pts, rads, segs=20, mat_idx=0, oval_ratio=0.78)

    # 2) Tight spiral leather friction grip wrap around palm zone (-8.6 cm .. +7.0 cm) + brass end ferrules
    add_spiral_leather_wrap(bm, -0.086, 0.070, rx=0.0182, ry=0.0144, turns=6.5, strap_thick=0.0014, mat_idx=2)
    for ring_z in (-0.088, 0.072):
        add_cylinder_at(
            bm,
            Matrix.Translation((0.0, 0.0, ring_z)) @ Matrix.Diagonal((1.0, 0.79, 1.0, 1.0)),
            0.0195, 0.0065, segs=22, mat_idx=3,
        )

    # 3) Forged iron pommel butt cap + brass eyelet lug + heavy hanging lanyard ring (Z = -0.128 .. -0.148)
    add_cylinder_at(
        bm,
        Matrix.Translation((0.0, 0.0, -0.124)) @ Matrix.Diagonal((1.0, 0.78, 1.0, 1.0)),
        0.0230, 0.014, segs=22, mat_idx=1,
    )
    add_cylinder_at(bm, Matrix.Translation((0.0, 0.0, -0.133)), 0.0072, 0.010, segs=14, mat_idx=3)
    add_torus_ring(
        bm,
        center=Vector((0.0, 0.0, -0.146)),
        major_r=0.0125,
        minor_r=0.0028,
        rot_euler=Euler((math.radians(90.0), 0.0, 0.0), "XYZ"),
        major_segs=18,
        minor_segs=8,
        mat_idx=1,
    )

    # 4) Heavy stepped forged steel overstrike collar right under hammerhead (Z = +0.205 .. +0.246 m)
    add_cylinder_at(
        bm,
        Matrix.Translation((0.0, 0.0, 0.226)) @ Matrix.Diagonal((1.0, 0.80, 1.0, 1.0)),
        0.0238, 0.042, segs=22, mat_idx=1,
    )
    # Collar upper reinforcement lip
    add_cylinder_at(
        bm,
        Matrix.Translation((0.0, 0.0, 0.244)) @ Matrix.Diagonal((1.0, 0.82, 1.0, 1.0)),
        0.0258, 0.009, segs=22, mat_idx=1,
    )

    # 5) Twin forged iron cheek-straps (langets) extending down ±X handle faces with 4 brass rivets
    for side in (-1.0, 1.0):
        add_box_at(
            bm,
            Matrix.Translation((side * 0.0205, 0.0, 0.188)),
            Vector((0.0048, 0.0185, 0.118)),
            bevel=0.0012,
            mat_idx=1,
        )
        for rz in (0.148, 0.182):
            m_riv = Matrix.Translation((side * 0.0236, 0.0, rz)) @ Matrix.Rotation(math.radians(90.0), 4, "Y")
            add_cylinder_at(bm, m_riv, 0.0038, 0.0036, segs=12, mat_idx=3)

    # 6) Chunky one-piece forged octagonal mine single-jack drilling hammerhead (Z center = +0.282 m)
    #    Total span: 16.5 cm (-0.080 .. +0.085 m); front flat octagonal face 6.8x6.8 cm; rear crowned octagonal face!
    hz = 0.282
    stations = [
        # (x,      half_y, half_z, chamfer_ratio)
        (-0.080,  0.022,  0.022,  0.34),  # rear domed/crowned poll apex
        (-0.075,  0.031,  0.031,  0.31),  # rear chamfer edge
        (-0.062,  0.0335, 0.0335, 0.30),  # rear heavy poll collar
        (-0.046,  0.030,  0.0295, 0.31),  # rear neck pinch
        (-0.028,  0.036,  0.035,  0.33),  # central eye bulge back
        ( 0.000,  0.038,  0.0365, 0.34),  # central eye crown (stout industrial mass!)
        ( 0.028,  0.036,  0.035,  0.33),  # central eye bulge front
        ( 0.048,  0.0305, 0.0305, 0.31),  # front neck pinch before face
        ( 0.062,  0.0355, 0.0355, 0.30),  # flared octagonal main striking collar
        ( 0.078,  0.0350, 0.0350, 0.30),  # main striking head shoulder
        ( 0.085,  0.0295, 0.0295, 0.30),  # crisp chamfered flat front striking face!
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

    # 7) Forged top eye collar plate + protruding cross-wedged iron & brass wedges (Z = +0.320 .. +0.332 m)
    add_box_at(bm, Matrix.Translation((0.0, 0.0, hz + 0.038)), Vector((0.032, 0.021, 0.008)), bevel=0.0018, mat_idx=1)
    add_box_at(bm, Matrix.Translation((0.0, 0.0, hz + 0.043)), Vector((0.024, 0.007, 0.008)), bevel=0.0014, mat_idx=3)

    mesh = bpy.data.meshes.new("SM_MinerShortHammer")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SM_MinerShortHammer", mesh)
    bpy.context.collection.objects.link(obj)
    for m in (mats["Wood"], mats["Iron"], mats["Leather"], mats["Brass"]):
        obj.data.materials.append(m)
    set_smooth_and_uv(obj, angle_deg=34.0)

    # 8) Two clean convex collision hulls (UCX) for authentic T-shape Chaos drop-on-death
    ucx_objs = []
    for idx, (loc, dims) in enumerate((
        (Vector((0.0, 0.0, 0.065)), Vector((0.048, 0.040, 0.420))),   # Handle hull
        (Vector((0.002, 0.0, 0.282)), Vector((0.168, 0.076, 0.076))), # Head hull
    )):
        ubm = bmesh.new()
        bmesh.ops.create_cube(ubm, size=1.0, matrix=Matrix.Translation(loc) @ Matrix.Diagonal((dims.x, dims.y, dims.z, 1.0)))
        umesh = bpy.data.meshes.new(f"UCX_SM_MinerShortHammer_{idx:02d}")
        ubm.to_mesh(umesh)
        ubm.free()
        uobj = bpy.data.objects.new(f"UCX_SM_MinerShortHammer_{idx:02d}", umesh)
        bpy.context.collection.objects.link(uobj)
        ucx_objs.append(uobj)

    return obj, ucx_objs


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


def render_review_sheet(short_hammer: bpy.types.Object) -> None:
    """Render Cycles studio QA sheet: 3 angles of SM_MinerShortHammer + comparison vs SM_MinerHammer & SM_MinerPickaxe."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.view_settings.view_transform = "AgX"

    # Link reference copies of SM_MinerHammer and SM_MinerPickaxe from MineProps_Master.blend for direct visual scale QA!
    refs = []
    if PROPS_MASTER.exists():
        with bpy.data.libraries.load(str(PROPS_MASTER), link=False) as (df, dt):
            dt.objects = [n for n in ("SM_MinerHammer", "SM_MinerPickaxe") if n in df.objects]
        for ro in dt.objects:
            if ro:
                bpy.context.collection.objects.link(ro)
                refs.append(ro)

    # Create 2 showcase duplicates of SM_MinerShortHammer so we see side, 3/4, and head-closeup in one clean frame!
    dup_34 = short_hammer.copy()
    dup_34.data = short_hammer.data
    bpy.context.collection.objects.link(dup_34)

    dup_front = short_hammer.copy()
    dup_front.data = short_hammer.data
    bpy.context.collection.objects.link(dup_front)

    # Studio lineup (left to right): Pickaxe (ref) | Lantern Hammer (ref) | NEW ShortHammer Side | NEW ShortHammer 3/4 | NEW ShortHammer Head-Front
    for ro in refs:
        if ro.name.startswith("SM_MinerPickaxe"):
            ro.location = (-0.54, 0.0, 0.26)
            ro.rotation_euler = (0.0, 0.0, math.radians(-10))
        elif ro.name.startswith("SM_MinerHammer"):
            ro.location = (-0.22, 0.0, 0.16)
            ro.rotation_euler = (0.0, 0.0, math.radians(-10))

    short_hammer.location = (0.08, 0.0, 0.16)
    short_hammer.rotation_euler = (0.0, 0.0, 0.0)  # Pure side profile (+X right)

    dup_34.location = (0.34, 0.0, 0.16)
    dup_34.rotation_euler = (math.radians(8), math.radians(-10), math.radians(-38))

    dup_front.location = (0.58, 0.0, 0.18)
    dup_front.rotation_euler = (math.radians(14), math.radians(18), math.radians(-82))

    world = bpy.data.worlds.new("HammerReviewWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (0.075, 0.082, 0.095, 1.0)
    bg.inputs["Strength"].default_value = 0.75

    for lname, loc, energy, size, color in [
        ("Key", (1.3, -2.0, 1.7), 340.0, 1.2, (1.0, 0.96, 0.90)),
        ("Fill", (-1.7, -1.5, 1.0), 130.0, 1.8, (0.78, 0.86, 1.0)),
        ("Rim", (0.1, 1.9, 1.5), 240.0, 1.2, (1.0, 0.91, 0.80)),
    ]:
        ldata = bpy.data.lights.new(lname, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(lname, ldata)
        bpy.context.collection.objects.link(lobj)
        lobj.location = loc
        direction = Vector((0.06, 0.0, 0.34)) - Vector(loc)
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    cam_data = bpy.data.cameras.new("Cam")
    cam_data.lens = 52.0
    cam = bpy.data.objects.new("Cam", cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = (0.04, -2.15, 0.44)
    cam.rotation_euler = (Vector((0.04, 0.0, 0.36)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam

    out_png = REV_DIR / "short_hammer_review.png"
    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)

    # Clean up showcase duplicates/refs and restore short_hammer to exact zero origin before saving master .blend
    for tmp in [dup_34, dup_front] + refs:
        bpy.data.objects.remove(tmp, do_unlink=True)
    short_hammer.location = (0.0, 0.0, 0.0)
    short_hammer.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()


def main() -> None:
    clear_scene()
    mats = {
        "Wood": make_pbr_mat("M_MineProp_Wood", "T_MineProp_Wood", uv_scale=1.6),
        "Iron": make_pbr_mat("M_MineProp_Iron", "T_MineProp_Iron", uv_scale=2.0),
        "Leather": make_pbr_mat("M_MineProp_Leather", "T_MineProp_Leather", uv_scale=2.2),
        "Brass": make_pbr_mat("M_MineProp_Brass", "T_MineProp_Brass", uv_scale=2.0),
    }

    short_hammer, ucx_objs = build_short_hammer(mats)
    export_fbx([short_hammer] + ucx_objs, EXP_DIR / "SM_MinerShortHammer.fbx")

    for uo in ucx_objs:
        uo.hide_render = True
    render_review_sheet(short_hammer)

    tris = sum(max(1, len(p.vertices) - 2) for p in short_hammer.data.polygons)
    bb = [short_hammer.matrix_world @ Vector(c) for c in short_hammer.bound_box]
    dims_cm = [
        round((max(p.x for p in bb) - min(p.x for p in bb)) * 100.0, 1),
        round((max(p.y for p in bb) - min(p.y for p in bb)) * 100.0, 1),
        round((max(p.z for p in bb) - min(p.z for p in bb)) * 100.0, 1),
    ]
    z_min_cm = round(min(p.z for p in bb) * 100.0, 1)
    z_max_cm = round(max(p.z for p in bb) * 100.0, 1)
    stats = {
        "name": "SM_MinerShortHammer",
        "tris": tris,
        "dims_cm_xyz": dims_cm,
        "z_range_cm": [z_min_cm, z_max_cm],
        "ucx_hulls": len(ucx_objs),
        "materials": [m.name for m in short_hammer.data.materials],
        "fbx": str(EXP_DIR / "SM_MinerShortHammer.fbx"),
        "review_png": str(REV_DIR / "short_hammer_review.png"),
    }
    (SRC_PROPS / "short_hammer_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC_PROPS / "SM_MinerShortHammer_Master.blend"))
    print("SHORT_HAMMER_COMPLETE:", json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
