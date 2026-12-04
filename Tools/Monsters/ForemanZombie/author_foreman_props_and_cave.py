"""Blender 5.1 headless hero prop & companion spawner authoring for ForemanZombie + AMineCave:
  1. SM_ForemanHelmet (+ UCX_SM_ForemanHelmet):
     - Oversized dark bronze-iron hard hat fitted for the 230 cm Foreman's wider bald skull (~30 cm wide)
     - Prominent tarnished brass dorsal crest + twin lateral reinforcing ribs + bolted brow badge
     - Heavy brass carbide/electric headlamp housing + warm glowing lens + protective wire cage + braided cable
  2. Option A — Braided Leather Bullwhip (Dual-State Hybrid Architecture):
     - SM_ForemanWhip_Handle (30 cm wrapped leather & oiled oak handle, brass pommel + ring, stepped brass collar)
     - SM_ForemanWhip_Seg (100 cm seamless unit tapered-ready braided leather spline segment along +X [0..100 cm],
       16-sided smooth-shaded cylinder with seamless diamond-plait UV, driven by BOTH PhysicsConstraint nodes in Idle/Walk/Howl/Death
       AND deterministic 3D S-Wave trajectory during Whip Attack!)
     - SM_ForemanWhip_Popper (18 cm tapered braided leather fall + fringed rawhide cracker tip at whip end)
  3. SM_MineCave (+ UCX_SM_MineCave_01..05):
     - Destructible companion spawner (~420 x 340 x 295 cm, rock skirt grounded to Z=-15 cm)
     - Sculpted stratified dark-slate rock cavern shell + pitch-black recessed adit tunnel
     - Heavy bolted mining timber portal frame (twin posts, header beam, angled knee braces, recessed inner shoring ribs, iron corner brackets)
     - Rusted narrow-gauge minecart rails emerging onto gravel sleepers out front
     - Clustered glowing emerald/jade mine crystals sprouting around the rocky arch

All assets exported cleanly in UE5 centimeters via standard 1.0m Blender -> 100x FBX scale (matching MineZombies props).
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

SRC_PROPS = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie\Props")
TEX_DIR = SRC_PROPS / "Textures"
EXP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie\Exports\Props")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ForemanZombie\PropsAndCave")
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


def make_pbr_mat(name: str, prefix: str, uv_scale: float = 1.0, emissive_prefix: str | None = None, emissive_strength: float = 0.0):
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

    if emissive_prefix:
        t_em = nt.nodes.new("ShaderNodeTexImage")
        t_em.image = load_img(emissive_prefix, "sRGB")
        nt.links.new(mp.outputs["Vector"], t_em.inputs["Vector"])
        nt.links.new(t_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emissive_strength
    return mat


def make_emissive_mat(name: str, color: tuple[float, float, float], strength: float):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.14
    bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
    bsdf.inputs["Emission Strength"].default_value = strength
    return mat


def make_void_mat(name: str):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.008, 0.010, 0.010, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.98
    return mat


def finalize_mesh(obj: bpy.types.Object, angle_deg: float = 38.0, do_smart_uv: bool = True) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.mesh.faces_shade_smooth()
    if do_smart_uv:
        bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.012)
    bpy.ops.object.mode_set(mode="OBJECT")

    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.edges.ensure_lookup_table()
    rad = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = e.calc_face_angle(0.0) <= rad
    bm.to_mesh(me)
    bm.free()
    me.update()


def add_lathe(bm: bmesh.types.BMesh, profile_rz: list[tuple[float, float]], segs: int = 36,
              mat_idx: int = 0, scale_x: float = 1.0, scale_y: float = 1.0,
              xform: Matrix | None = None, close_caps: bool = False) -> None:
    rings = []
    for r, z in profile_rz:
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            p = Vector((r * math.cos(a) * scale_x, r * math.sin(a) * scale_y, z))
            if xform is not None:
                p = xform @ p
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            try:
                f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
                f.material_index = mat_idx
            except ValueError:
                pass
    if close_caps and rings:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            verts = list(reversed(ring)) if rev else ring
            try:
                f = bm.faces.new(verts)
                f.material_index = mat_idx
            except ValueError:
                pass


def add_box(bm: bmesh.types.BMesh, size_xyz: tuple[float, float, float], xform: Matrix, mat_idx: int = 0, bevel_w: float = 0.0) -> None:
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res["verts"]
    sx, sy, sz = size_xyz
    scale_m = Matrix.Diagonal((sx, sy, sz, 1.0))
    for v in verts:
        v.co = xform @ (scale_m @ v.co)
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if bevel_w > 0.0:
        edges = list({e for f in faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)


def add_cylinder_between(bm: bmesh.types.BMesh, p0: Vector, p1: Vector, r0: float, r1: float,
                         segs: int = 16, mat_idx: int = 0, cap_ends: bool = True) -> None:
    d = p1 - p0
    L = d.length
    if L < 1e-6:
        return
    q = d.normalized().to_track_quat("Z", "X")
    xf = Matrix.Translation(p0) @ q.to_matrix().to_4x4()
    add_lathe(bm, [(r0, 0.0), (r1, L)], segs=segs, mat_idx=mat_idx, xform=xf, close_caps=cap_ends)


# ---------------------------------------------------------------------------
# 1. SM_ForemanHelmet (+ UCX_SM_ForemanHelmet)
# ---------------------------------------------------------------------------
def build_foreman_helmet(mats: dict) -> tuple[bpy.types.Object, bpy.types.Object]:
    """Heavy oversized ribbed bronze-iron & brass Foreman hard hat (~30x36x22 cm, +X forward)."""
    bm = bmesh.new()
    # Scale ~1.22x bigger than regular miner helmet to fit the 230 cm Foreman's wider bald skull
    # Main dome profile (outer + rolled brim + inner shell)
    outer = [
        (0.145, -0.020),  # inner lower sweat edge
        (0.156, -0.022),  # brim roll lip
        (0.172, -0.026),  # wide flaring brim
        (0.168, -0.014),  # brim upper curl
        (0.152, 0.008),
        (0.150, 0.048),
        (0.142, 0.092),
        (0.122, 0.132),
        (0.088, 0.162),
        (0.044, 0.178),
        (0.005, 0.184),
    ]
    # Elliptical skull proportion (longer along +X front-to-back, slightly wider for Foreman)
    # Build custom brim extension toward +X front visor!
    rings = []
    segs = 44
    for ri, (r, z) in enumerate(outer):
        ring = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            ca, sa = math.cos(a), math.sin(a)
            # Front visor peak along +X (ca > 0)
            visor_ext = 0.0
            visor_drop = 0.0
            if ri in (1, 2, 3) and ca > 0.0:
                visor_ext = 0.046 * (ca ** 1.6)
                visor_drop = -0.012 * (ca ** 1.8)
            elif ri in (1, 2, 3) and ca < 0.0:
                # Rear neck guard lip
                visor_ext = 0.016 * ((-ca) ** 1.5)
                visor_drop = -0.008 * ((-ca) ** 1.6)
            px = (r * 1.12 + visor_ext) * ca
            py = (r * 0.96) * sa
            pz = z + visor_drop
            ring.append(bm.verts.new(Vector((px, py, pz))))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(segs):
            ni = (i + 1) % segs
            f = bm.faces.new((r0[i], r0[ni], r1[ni], r1[i]))
            f.material_index = 0
    f_top = bm.faces.new(rings[-1])
    f_top.material_index = 0

    # Inner dark shell dome so underside looks solid when dropped on the floor
    inner = [
        (0.145, -0.020),
        (0.142, 0.020),
        (0.136, 0.075),
        (0.114, 0.125),
        (0.078, 0.158),
        (0.005, 0.174),
    ]
    add_lathe(bm, list(reversed(inner)), segs=36, mat_idx=0, scale_x=1.10, scale_y=0.94, close_caps=True)

    # Continuous smooth swept BRASS dorsal crest + twin lateral reinforcing ribs hugging the exact dome ellipsoid!
    def add_swept_dome_rib(lat_y_frac: float, ang_lo_deg: float, ang_hi_deg: float, half_w: float, height_h: float, steps: int = 28):
        # Swept trapezoidal profile tightly embedded 2 mm into dome so zero gap or stair-stepping!
        prof_yz = [(-half_w * 1.15, -0.004), (-half_w * 0.72, height_h), (half_w * 0.72, height_h), (half_w * 1.15, -0.004)]
        rings_rib = []
        for k in range(steps + 1):
            t = k / steps
            ang = math.radians(ang_lo_deg + (ang_hi_deg - ang_lo_deg) * t)
            # Ellipsoidal dome centerline matching outer shell (rx=0.165, ry=0.144, rz=0.162 around z0=0.022)
            # Taper rib height smoothly at both ends
            end_taper = math.sin(math.pi * t) ** 0.35
            sa, ca = math.sin(ang), math.cos(ang)
            cx = 0.166 * sa * math.sqrt(max(0.05, 1.0 - lat_y_frac * lat_y_frac * 0.72))
            cy = 0.144 * lat_y_frac * (0.68 + 0.32 * ca)
            cz = 0.022 + 0.162 * ca * math.sqrt(max(0.08, 1.0 - lat_y_frac * lat_y_frac * 0.55))
            center = Vector((cx, cy, cz))
            normal = Vector((cx / (0.166 ** 2), cy / (0.144 ** 2), (cz - 0.022) / (0.162 ** 2))).normalized()
            # Tangent along front-to-back arc
            tang = Vector((ca, 0.0, -sa)).normalized()
            side = normal.cross(tang).normalized()
            normal = tang.cross(side).normalized()
            ring = []
            for py, pz in prof_yz:
                p = center + side * py + normal * (pz * end_taper)
                ring.append(bm.verts.new(p))
            rings_rib.append(ring)
        for k in range(len(rings_rib) - 1):
            r0, r1 = rings_rib[k], rings_rib[k + 1]
            for j in range(len(r0)):
                nj = (j + 1) % len(r0)
                f = bm.faces.new((r0[j], r0[nj], r1[nj], r1[j]))
                f.material_index = 1
        for rcap, rev in ((rings_rib[0], True), (rings_rib[-1], False)):
            f = bm.faces.new(list(reversed(rcap)) if rev else rcap)
            f.material_index = 1

    # Central prominent Foreman dorsal brass ridge + twin lateral reinforcing ribs
    add_swept_dome_rib(0.0, -76.0, 68.0, half_w=0.014, height_h=0.015, steps=32)
    add_swept_dome_rib(0.48, -56.0, 52.0, half_w=0.008, height_h=0.009, steps=22)
    add_swept_dome_rib(-0.48, -56.0, 52.0, half_w=0.008, height_h=0.009, steps=22)

    # Brass rim band & 12 brass rivets around the lower crown
    for i in range(12):
        a = 2.0 * math.pi * i / 12.0
        ca, sa = math.cos(a), math.sin(a)
        p = Vector((0.170 * ca, 0.145 * sa, 0.014))
        q = Vector((ca, sa, 0.1)).normalized().to_track_quat("Z", "X")
        add_lathe(bm, [(0.006, 0.0), (0.005, 0.006), (0.002, 0.008)], segs=10, mat_idx=1,
                  xform=Matrix.Translation(p) @ q.to_matrix().to_4x4(), close_caps=True)

    # Heavy Foreman Brass Headlamp mounted on front brow (+X)
    lamp_base = Matrix.Translation((0.168, 0.0, 0.068)) @ Matrix.Rotation(math.radians(96.0), 4, "Y")
    # Mounting bracket plate (brass)
    add_box(bm, (0.064, 0.072, 0.014), Matrix.Translation((0.162, 0.0, 0.064)) @ Matrix.Rotation(math.radians(14.0), 4, "Y"), mat_idx=1, bevel_w=0.003)
    # Lamp barrel & flared bezel (brass)
    lamp_prof = [
        (0.022, 0.0), (0.032, 0.008), (0.034, 0.038), (0.042, 0.056),
        (0.042, 0.064), (0.035, 0.064), (0.032, 0.052),
    ]
    add_lathe(bm, lamp_prof, segs=24, mat_idx=1, xform=lamp_base, close_caps=True)
    # Warm glowing headlamp lens (emissive slot 2)
    lens_xf = lamp_base @ Matrix.Translation((0.0, 0.0, 0.054))
    add_lathe(bm, [(0.032, 0.0), (0.024, 0.007), (0.004, 0.010)], segs=24, mat_idx=2, xform=lens_xf, close_caps=True)
    # Protective cross-bar brass cage over headlamp lens
    for rot_x in (0.0, 90.0):
        bar_xf = lamp_base @ Matrix.Translation((0.0, 0.0, 0.064)) @ Matrix.Rotation(math.radians(rot_x), 4, "Z")
        add_box(bm, (0.078, 0.004, 0.004), bar_xf, mat_idx=1)

    # Braided rubber/leather headlamp power cable curving to rear-right battery clip
    cable_pts = [
        Vector((0.165, 0.025, 0.055)),
        Vector((0.140, 0.115, 0.035)),
        Vector((0.055, 0.155, 0.015)),
        Vector((-0.075, 0.148, 0.008)),
        Vector((-0.162, 0.065, 0.006)),
    ]
    for k in range(len(cable_pts) - 1):
        add_cylinder_between(bm, cable_pts[k], cable_pts[k + 1], 0.0055, 0.0055, segs=10, mat_idx=3)

    me = bpy.data.meshes.new("SM_ForemanHelmet")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_ForemanHelmet", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats["HelmetShell"])
    obj.data.materials.append(mats["Brass"])
    obj.data.materials.append(mats["HeadlampLens"])
    obj.data.materials.append(mats["WhipLeather"])
    finalize_mesh(obj, angle_deg=36.0)

    # Clean convex UCX collision hull (single tight hull covering dome + visor + headlamp for headshot hits & floor roll!)
    bm_c = bmesh.new()
    bmesh.ops.create_icosphere(bm_c, subdivisions=2, radius=1.0)
    for v in bm_c.verts:
        v.co.x = v.co.x * 0.205 + 0.018
        v.co.y = v.co.y * 0.162
        v.co.z = v.co.z * 0.105 + 0.078
    me_c = bpy.data.meshes.new("UCX_SM_ForemanHelmet")
    bm_c.to_mesh(me_c)
    bm_c.free()
    ucx = bpy.data.objects.new("UCX_SM_ForemanHelmet", me_c)
    bpy.context.collection.objects.link(ucx)
    return obj, ucx


# ---------------------------------------------------------------------------
# 2. Option A — Braided Leather Bullwhip (Handle + Seamless Spline Segment + Popper)
# ---------------------------------------------------------------------------
def build_whip_handle(mats: dict) -> bpy.types.Object:
    """32 cm heavy mining foreman bullwhip handle: palm grip at origin (0,0,0), extends along +Z (0 -> +22 cm, pommel at -10 cm)."""
    bm = bmesh.new()
    # Profile along +Z (grip center at Z=0 so RightHand weapon socket holds palm naturally, whip tail exits at Z=+0.22 m!)
    # Brass pommel cap (-0.115 .. -0.088)
    pommel = [
        (0.004, -0.118), (0.022, -0.112), (0.026, -0.100), (0.023, -0.088),
    ]
    add_lathe(bm, pommel, segs=24, mat_idx=1, close_caps=True)

    # Hanging brass pommel ring at Z=-0.125
    ring_segs = 18
    for i in range(ring_segs):
        a0 = 2.0 * math.pi * i / ring_segs
        a1 = 2.0 * math.pi * (i + 1) / ring_segs
        p0 = Vector((0.020 * math.cos(a0), 0.0, -0.132 + 0.020 * math.sin(a0)))
        p1 = Vector((0.020 * math.cos(a1), 0.0, -0.132 + 0.020 * math.sin(a1)))
        add_cylinder_between(bm, p0, p1, 0.0038, 0.0038, segs=8, mat_idx=1, cap_ends=False)

    # Thick braided-leather wrapped grip (-0.088 .. +0.115) with ergonomic swell
    grip = [
        (0.021, -0.088), (0.022, -0.055), (0.0235, 0.0), (0.0225, 0.055),
        (0.0205, 0.095), (0.020, 0.115),
    ]
    add_lathe(bm, grip, segs=28, mat_idx=0, close_caps=True)

    # Stepped brass bolster collar & transition ferrule (+0.115 .. +0.165)
    collar = [
        (0.020, 0.115), (0.026, 0.120), (0.026, 0.134), (0.022, 0.138),
        (0.021, 0.155), (0.0175, 0.165),
    ]
    add_lathe(bm, collar, segs=24, mat_idx=1, close_caps=True)

    # Tapered heavy braided-leather thong root extending to +0.23 m (seamless socket anchor for spline / physics chain!)
    thong_root = [
        (0.0175, 0.165), (0.0155, 0.195), (0.0135, 0.230),
    ]
    add_lathe(bm, thong_root, segs=24, mat_idx=0, close_caps=True)

    # Spiral brass binding rings along grip for unmistakable Foreman hero detail
    for zb in (-0.068, 0.072):
        add_lathe(bm, [(0.0225, zb - 0.005), (0.0245, zb), (0.0225, zb + 0.005)], segs=24, mat_idx=1, close_caps=True)

    me = bpy.data.meshes.new("SM_ForemanWhip_Handle")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_ForemanWhip_Handle", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats["WhipLeather"])
    obj.data.materials.append(mats["Brass"])
    finalize_mesh(obj, angle_deg=38.0)
    return obj


def build_whip_spline_segment(mats: dict) -> bpy.types.Object:
    """100 cm seamless braided-leather cylinder along +X (0.0 -> 1.0 m, radius=0.014 m = 1.4 cm)
    for UE5 USplineMeshComponent (ForwardAxis=X, tapered cleanly via SetStartScale / SetEndScale!).
    Explicit cylindrical UV ensures zero seam discontinuity across chained spline segments!"""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs_r = 16
    segs_x = 12
    radius = 0.014  # 1.4 cm base radius (scaled by 1.0 -> 0.22 along whip length in UE5!)

    rings = []
    for ix in range(segs_x + 1):
        u = ix / segs_x
        x = u * 1.0  # 0.0 .. 1.0 m (= 0 .. 100 cm in UE5)
        ring = []
        for ir in range(segs_r):
            a = 2.0 * math.pi * ir / segs_r
            ring.append(bm.verts.new(Vector((x, radius * math.cos(a), radius * math.sin(a)))))
        rings.append(ring)

    for ix in range(segs_x):
        u0 = ix / segs_x
        u1 = (ix + 1) / segs_x
        r0, r1 = rings[ix], rings[ix + 1]
        for ir in range(segs_r):
            nir = (ir + 1) % segs_r
            f = bm.faces.new((r0[ir], r1[ir], r1[nir], r0[nir]))
            f.material_index = 0
            f.smooth = True
            v0 = ir / segs_r
            v1 = (ir + 1) / segs_r
            # Map circumference to U (1 wrap around braid), length to V (3.5 repeats per meter)
            f.loops[0][uv_layer].uv = (v0, u0 * 3.5)
            f.loops[1][uv_layer].uv = (v0, u1 * 3.5)
            f.loops[2][uv_layer].uv = (v1, u1 * 3.5)
            f.loops[3][uv_layer].uv = (v1, u0 * 3.5)

    me = bpy.data.meshes.new("SM_ForemanWhip_Seg")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_ForemanWhip_Seg", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats["WhipLeather"])
    finalize_mesh(obj, angle_deg=65.0, do_smart_uv=False)
    return obj


def build_whip_popper(mats: dict) -> bpy.types.Object:
    """20 cm braided leather fall + brass knot + frayed whip cracker tip along +X."""
    bm = bmesh.new()
    xf = Matrix.Rotation(math.radians(90.0), 4, "Y")  # Z -> +X
    # Brass keeper ring at base
    add_lathe(bm, [(0.0055, 0.0), (0.0072, 0.008), (0.0055, 0.016)], segs=16, mat_idx=1, xform=xf, close_caps=True)
    # Tapered braided fall -> knot -> cracker strands
    fall = [(0.0052, 0.016), (0.0038, 0.090), (0.0028, 0.145), (0.0055, 0.156), (0.0022, 0.166)]
    add_lathe(bm, fall, segs=14, mat_idx=0, xform=xf, close_caps=True)
    # 3 frayed leather tassel cracker strands fanning out at tip
    for dy, dz in ((0.0, 0.005), (-0.0045, -0.0035), (0.0045, -0.0035)):
        add_cylinder_between(bm, Vector((0.164, 0.0, 0.0)), Vector((0.210, dy, dz)), 0.0018, 0.0005, segs=6, mat_idx=0)

    me = bpy.data.meshes.new("SM_ForemanWhip_Popper")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_ForemanWhip_Popper", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats["WhipLeather"])
    obj.data.materials.append(mats["Brass"])
    finalize_mesh(obj, angle_deg=45.0)
    return obj


# ---------------------------------------------------------------------------
# 3. SM_MineCave (+ UCX_SM_MineCave_01..05) — Companion Destructible Spawner
# ---------------------------------------------------------------------------
def build_mine_cave(mats: dict) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    """Destructible mining adit cavern (~440W x 380D x 320H cm, front portal facing +X!).
    Constructed as a TRUE hollow horseshoe rock arch around an unobstructed pitch-black mine adit
    (opening width 148 cm Y in [-0.74, +0.74], height 212 cm Z in [0, 2.12]) + bolted oak timber frames
    + rusted narrow-gauge rails + proud glowing emerald crystal clusters."""
    bm = bmesh.new()

    def add_rock_boulder(center: Vector, radii: Vector, rot_deg: tuple[float, float, float],
                         noise_amp: float = 0.18, subdiv: int = 4, clamp_corridor: str = "none"):
        res = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
        verts = res["verts"]
        rm = Euler(tuple(math.radians(a) for a in rot_deg)).to_matrix().to_4x4()
        for v in verts:
            n = v.co.normalized()
            # Stratified jagged dark basalt cleavage (sharp terraced rock look)
            d1 = math.sin(n.x * 3.5 + center.x * 2.3) * math.cos(n.y * 3.9 + center.y * 1.9)
            d2 = math.sin(n.z * 7.2 + n.x * 3.1) * 0.55
            d3 = math.cos((n.x - n.y) * 10.4 + n.z * 5.2) * 0.25
            d4 = math.sin((n.x + n.z) * 16.0) * 0.10
            disp = 1.0 + noise_amp * (d1 * 0.50 + d2 * 0.40 + d3 + d4)
            local = Vector((v.co.x * radii.x * disp, v.co.y * radii.y * disp, v.co.z * radii.z * disp))
            wp = center + (rm @ local)
            # Clamp cleanly away from the open tunnel interior based on boulder role (ZERO faces crossing tunnel!)
            if clamp_corridor == "back":
                wp.x = min(wp.x, -0.55)
            elif clamp_corridor == "left":
                if wp.x > -0.60 and wp.z < 2.28:
                    wp.y = max(wp.y, 0.86)
            elif clamp_corridor == "right":
                if wp.x > -0.60 and wp.z < 2.28:
                    wp.y = min(wp.y, -0.86)
            elif clamp_corridor == "roof":
                if wp.x > -0.60 and abs(wp.y) < 1.05:
                    wp.z = max(wp.z, 2.28)
            v.co = wp
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = 0

    # 1) BACK cliff mass (strictly behind X <= -0.55 so interior tunnel is 100% deep & clear!)
    add_rock_boulder(Vector((-1.45, 0.0, 1.40)), Vector((0.92, 1.88, 1.52)), (3, -6, 5), 0.18, 4, "back")
    add_rock_boulder(Vector((-1.78, 0.85, 0.85)), Vector((0.78, 0.92, 1.05)), (10, -12, 16), 0.20, 3, "back")
    add_rock_boulder(Vector((-1.78, -0.88, 0.82)), Vector((0.80, 0.90, 1.02)), (-8, -14, -18), 0.20, 3, "back")

    # 2) LEFT & RIGHT flanking rock walls (strictly outside |Y| >= 0.86!)
    for sy, role in ((1.0, "left"), (-1.0, "right")):
        add_rock_boulder(Vector((-0.05, sy * 1.56, 1.15)), Vector((1.15, 0.72, 1.25)), (sy * 6, 4, sy * -10), 0.18, 4, role)
        add_rock_boulder(Vector((0.68, sy * 1.48, 0.98)), Vector((0.72, 0.60, 1.12)), (sy * 9, 8, sy * -14), 0.19, 4, role)
        add_rock_boulder(Vector((1.06, sy * 1.44, 0.44)), Vector((0.52, 0.54, 0.56)), (sy * -8, 6, sy * 18), 0.20, 3, role)
        add_rock_boulder(Vector((-0.85, sy * 1.72, 0.78)), Vector((0.95, 0.65, 0.95)), (sy * 5, -8, sy * 12), 0.18, 3, role)
        # Foreground mine rubble boulders beside the tracks
        add_rock_boulder(Vector((1.48, sy * 1.15, 0.16)), Vector((0.30, 0.28, 0.24)), (14, sy * 16, 26), 0.22, 3, "none")
        add_rock_boulder(Vector((1.82, sy * 0.96, 0.09)), Vector((0.18, 0.17, 0.14)), (-12, sy * 10, -22), 0.22, 2, "none")

    # 3) ARCH ROOF cap boulders (strictly above Z >= 2.28 over portal!)
    add_rock_boulder(Vector((-0.18, 0.0, 2.74)), Vector((1.18, 1.62, 0.62)), (-4, 6, -3), 0.19, 4, "roof")
    add_rock_boulder(Vector((0.48, 0.0, 2.66)), Vector((0.76, 1.38, 0.48)), (5, 9, 4), 0.20, 4, "roof")
    add_rock_boulder(Vector((0.12, 0.78, 2.58)), Vector((0.86, 0.85, 0.54)), (12, -4, 15), 0.20, 3, "roof")
    add_rock_boulder(Vector((0.08, -0.82, 2.54)), Vector((0.88, 0.84, 0.52)), (-10, 8, -14), 0.20, 3, "roof")

    # Ground gravel base apron strictly below Z <= 0.04 so rails & floor stay crisp
    add_rock_boulder(Vector((-0.20, 0.0, -0.09)), Vector((2.10, 2.05, 0.12)), (0, 0, 0), 0.08, 3, "none")

    # 4) Pitch-black deep recessed mine adit interior (X = -0.62 .. +0.76, |Y| <= 0.82, Z = 0.0 .. 2.22)
    add_box(bm, (0.14, 1.74, 2.30), Matrix.Translation((-0.58, 0.0, 1.12)), mat_idx=4)
    add_box(bm, (1.42, 0.10, 2.30), Matrix.Translation((0.10, -0.84, 1.12)), mat_idx=4)
    add_box(bm, (1.42, 0.10, 2.30), Matrix.Translation((0.10, 0.84, 1.12)), mat_idx=4)
    add_box(bm, (1.42, 1.76, 0.10), Matrix.Translation((0.10, 0.0, 2.24)), mat_idx=4)
    add_box(bm, (1.48, 1.66, 0.05), Matrix.Translation((0.12, 0.0, 0.01)), mat_idx=4)

    # 5) Heavy bolted mining TIMBER PORTAL frames (front hero frame at X=+0.96 + inner rib at X=+0.30)
    for fx, s_scale in ((0.96, 1.0), (0.32, 0.94)):
        for sy in (-1.0, 1.0):
            post_xf = Matrix.Translation((fx, sy * 0.78 * s_scale, 1.04)) @ Matrix.Rotation(math.radians(sy * 3.0), 4, "X")
            add_box(bm, (0.24 * s_scale, 0.22 * s_scale, 2.24), post_xf, mat_idx=1, bevel_w=0.012)
            brace_xf = (
                Matrix.Translation((fx, sy * 0.56 * s_scale, 1.88))
                @ Matrix.Rotation(math.radians(sy * 45.0), 4, "X")
            )
            add_box(bm, (0.17 * s_scale, 0.14 * s_scale, 0.56), brace_xf, mat_idx=1, bevel_w=0.008)
        add_box(bm, (0.28 * s_scale, 2.16 * s_scale, 0.26 * s_scale), Matrix.Translation((fx, 0.0, 2.18)), mat_idx=1, bevel_w=0.014)

    # Overhead lagging timber beams spanning front to back
    for iy in range(-3, 4):
        add_box(bm, (0.94, 0.18, 0.09), Matrix.Translation((0.62, iy * 0.23, 2.32)), mat_idx=1, bevel_w=0.006)
    # Rusted iron corner strap brackets + heavy bolts on front portal
    for sy in (-1.0, 1.0):
        add_box(bm, (0.30, 0.30, 0.055), Matrix.Translation((0.96, sy * 0.76, 2.04)), mat_idx=2, bevel_w=0.004)
        add_box(bm, (0.30, 0.055, 0.34), Matrix.Translation((0.96, sy * 0.89, 2.16)), mat_idx=2, bevel_w=0.004)
        for bx in (0.86, 1.06):
            add_box(bm, (0.045, 0.045, 0.045), Matrix.Translation((bx, sy * 0.92, 2.18)), mat_idx=2)

    # 6) Wooden sleepers + rusted narrow-gauge MINECART RAILS emerging from dark tunnel (X = -0.35 .. +2.25)
    for ix in range(9):
        sx = -0.32 + ix * 0.31
        jitter_z = math.sin(ix * 2.1) * 0.006
        jitter_yaw = math.radians(math.sin(ix * 1.7) * 2.2)
        add_box(bm, (0.12, 1.14, 0.06), Matrix.Translation((sx, 0.0, 0.03 + jitter_z)) @ Matrix.Rotation(jitter_yaw, 4, "Z"), mat_idx=1, bevel_w=0.005)
    for sy in (-1.0, 1.0):
        ry = sy * 0.36
        add_box(bm, (2.68, 0.036, 0.065), Matrix.Translation((0.94, ry, 0.088)), mat_idx=2)
        add_box(bm, (2.68, 0.060, 0.024), Matrix.Translation((0.94, ry, 0.125)), mat_idx=2, bevel_w=0.003)

    # 7) PROUD CLUSTERED GLOWING EMERALD MINE CRYSTALS mounted cleanly ON & PROUD OF the outer arch & cliff face!
    def add_crystal_prism(base: Vector, direction: Vector, length: float, radius: float):
        q = direction.normalized().to_track_quat("Z", "X")
        xf = Matrix.Translation(base) @ q.to_matrix().to_4x4()
        prof = [(radius * 1.12, -0.08), (radius, length * 0.72), (radius * 0.04, length)]
        add_lathe(bm, prof, segs=6, mat_idx=3, xform=xf, close_caps=True)

    crystal_clusters = [
        # Upper arch crown hero emerald clusters (proud above X=+0.95..1.25, Z=2.55..3.25)
        (Vector((0.92, 0.54, 2.52)), [(0.45, 0.25, 0.86, 0.62, 0.095), (0.62, 0.45, 0.64, 0.44, 0.072), (0.30, -0.10, 0.94, 0.38, 0.062)]),
        (Vector((0.88, -0.62, 2.48)), [(0.48, -0.32, 0.82, 0.56, 0.088), (0.64, -0.52, 0.56, 0.40, 0.068), (0.35, -0.05, 0.92, 0.34, 0.056)]),
        # Left & right cliff shoulder glowing emerald outcrops (strictly proud at X=+1.18..1.35)
        (Vector((1.22, 1.38, 1.18)), [(0.68, 0.44, 0.58, 0.52, 0.082), (0.78, 0.18, 0.42, 0.36, 0.058), (0.48, 0.68, 0.68, 0.34, 0.055)]),
        (Vector((1.20, -1.38, 1.06)), [(0.68, -0.46, 0.56, 0.54, 0.084), (0.78, -0.20, 0.38, 0.38, 0.060), (0.46, -0.66, 0.68, 0.32, 0.052)]),
        # Foreground track-side emerald outcrops
        (Vector((1.46, 1.18, 0.28)), [(0.62, 0.36, 0.70, 0.36, 0.060), (0.76, 0.52, 0.42, 0.25, 0.044)]),
        (Vector((1.44, -1.16, 0.26)), [(0.60, -0.38, 0.72, 0.34, 0.058), (0.74, -0.54, 0.44, 0.24, 0.042)]),
    ]
    for base_pt, specs in crystal_clusters:
        for dx, dy, dz, L, R in specs:
            add_crystal_prism(base_pt, Vector((dx, dy, dz)), L, R)

    me = bpy.data.meshes.new("SM_MineCave")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_MineCave", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mats["CaveRock"])
    obj.data.materials.append(mats["CaveTimber"])
    obj.data.materials.append(mats["CaveIron"])
    obj.data.materials.append(mats["CaveCrystal"])
    obj.data.materials.append(mats["CaveVoid"])
    finalize_mesh(obj, angle_deg=34.0)

    # Multi-hull convex UCX collision (4 boxes framing back, left, right, roof — leaving +X doorway 100% OPEN!)
    ucx_defs = [
        ("UCX_SM_MineCave_01", Vector((-1.35, 0.0, 1.32)), (1.55, 3.60, 2.85)),   # Back cliff mass
        ("UCX_SM_MineCave_02", Vector((0.40, 1.48, 1.15)), (1.95, 1.18, 2.38)),   # Left rock & post pillar
        ("UCX_SM_MineCave_03", Vector((0.40, -1.48, 1.15)), (1.95, 1.18, 2.38)),  # Right rock & post pillar
        ("UCX_SM_MineCave_04", Vector((0.25, 0.0, 2.66)), (2.05, 2.90, 0.86)),    # Top arch roof & header
    ]
    ucx_objs = []
    for uname, ctr, sz in ucx_defs:
        bm_u = bmesh.new()
        add_box(bm_u, sz, Matrix.Translation(ctr), mat_idx=0)
        me_u = bpy.data.meshes.new(uname)
        bm_u.to_mesh(me_u)
        bm_u.free()
        uo = bpy.data.objects.new(uname, me_u)
        bpy.context.collection.objects.link(uo)
        ucx_objs.append(uo)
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
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        bake_space_transform=True,
    )


def render_qa_sheets(helmet, handle, seg, popper, cave) -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 36
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1440
    scene.render.resolution_y = 760
    scene.render.image_settings.file_format = "PNG"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.05, 0.058, 0.068, 1.0)
    bg.inputs[1].default_value = 0.65

    # Sheet 1: Props (Helmet + Whip Handle + Whip Seg + Popper) framed completely in view!
    cave.hide_render = True
    orig = [(o, o.location.copy(), o.rotation_euler.copy()) for o in (helmet, handle, seg, popper)]
    helmet.location = (-0.56, 0.0, 0.14)
    helmet.rotation_euler = (0.0, 0.0, math.radians(-38.0))
    handle.location = (-0.06, 0.0, 0.18)
    handle.rotation_euler = (math.radians(8.0), math.radians(82.0), math.radians(-12.0))
    seg.location = (0.16, 0.0, 0.18)
    seg.rotation_euler = (0.0, 0.0, math.radians(-4.0))
    popper.location = (1.16, -0.07, 0.18)
    popper.rotation_euler = (0.0, 0.0, math.radians(-4.0))

    lights = []
    for lname, loc, energy, size, col in [
        ("Key", (0.8, -2.4, 1.8), 420.0, 1.4, (1.0, 0.96, 0.90)),
        ("Fill", (-1.8, -1.8, 1.0), 140.0, 1.8, (0.76, 0.86, 1.0)),
        ("Rim", (0.2, 2.0, 1.6), 240.0, 1.2, (1.0, 0.90, 0.78)),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy, ld.size, ld.color = energy, size, col
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0.28, 0.0, 0.18)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        lights.append(lo)

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 42.0
    cam = bpy.data.objects.new("Cam", cd)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (0.28, -2.65, 0.48)
    cam.rotation_euler = (Vector((0.28, 0.0, 0.16)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(REV_DIR / "01_foreman_props_qa.png")
    bpy.ops.render.render(write_still=True)

    # Restore props
    for o, loc, rot in orig:
        o.location, o.rotation_euler = loc, rot
        o.hide_render = True

    # Sheet 2: MineCave wide hero 3/4 view (entire portal + dark tunnel + rails + proud glowing crystals!)
    cave.hide_render = False
    for lo in lights:
        bpy.data.objects.remove(lo, do_unlink=True)
    for lname, loc, energy, size, col in [
        ("CaveKey", (6.5, -5.2, 6.0), 3400.0, 3.5, (1.0, 0.94, 0.86)),
        ("CaveFill", (-2.5, -6.5, 3.8), 950.0, 4.5, (0.65, 0.80, 1.0)),
        ("CaveRim", (-4.5, 5.5, 5.2), 1600.0, 3.5, (0.45, 1.0, 0.72)),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy, ld.size, ld.color = energy, size, col
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (Vector((0.3, 0.0, 1.35)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cd.lens = 38.0
    cam.location = (6.8, -4.4, 2.75)
    cam.rotation_euler = (Vector((0.25, 0.0, 1.25)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(REV_DIR / "02_mine_cave_qa.png")
    bpy.ops.render.render(write_still=True)

    for o, _, _ in orig:
        o.hide_render = False
    bpy.context.view_layer.update()


def main() -> None:
    clear_scene()
    mats = {
        "HelmetShell": make_pbr_mat("MI_Foreman_HelmetShell", "T_ForemanHelmet", uv_scale=1.6),
        "Brass": make_pbr_mat("MI_Foreman_Brass", "T_ForemanBrass", uv_scale=2.0),
        "HeadlampLens": make_emissive_mat("MI_Foreman_HeadlampLens", (1.0, 0.84, 0.48), 11.0),
        "WhipLeather": make_pbr_mat("MI_Foreman_WhipLeather", "T_ForemanWhipLeather", uv_scale=1.0),
        "CaveRock": make_pbr_mat("MI_MineCave_Rock", "T_MineCave_Rock", uv_scale=4.2),
        "CaveTimber": make_pbr_mat("MI_MineCave_Timber", "T_MineCave_Timber", uv_scale=1.8),
        "CaveIron": make_pbr_mat("MI_MineCave_Iron", "T_MineCave_Iron", uv_scale=2.0),
        "CaveCrystal": make_pbr_mat("MI_MineCave_Crystal", "T_MineCave_Crystal", uv_scale=1.4,
                                    emissive_prefix="T_MineCave_Crystal_E", emissive_strength=5.5),
        "CaveVoid": make_void_mat("MI_MineCave_Void"),
    }

    helmet, helmet_ucx = build_foreman_helmet(mats)
    handle = build_whip_handle(mats)
    seg = build_whip_spline_segment(mats)
    popper = build_whip_popper(mats)
    cave, cave_ucx = build_mine_cave(mats)

    export_fbx([helmet, helmet_ucx], EXP_DIR / "SM_ForemanHelmet.fbx")
    export_fbx([handle], EXP_DIR / "SM_ForemanWhip_Handle.fbx")
    export_fbx([seg], EXP_DIR / "SM_ForemanWhip_Seg.fbx")
    export_fbx([popper], EXP_DIR / "SM_ForemanWhip_Popper.fbx")
    export_fbx([cave, *cave_ucx], EXP_DIR / "SM_MineCave.fbx")

    helmet_ucx.hide_render = True
    for u in cave_ucx:
        u.hide_render = True
    render_qa_sheets(helmet, handle, seg, popper, cave)

    stats = {}
    for o in (helmet, handle, seg, popper, cave):
        tris = sum(max(1, len(p.vertices) - 2) for p in o.data.polygons)
        bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
        dims = [
            round((max(p.x for p in bb) - min(p.x for p in bb)) * 100.0, 1),
            round((max(p.y for p in bb) - min(p.y for p in bb)) * 100.0, 1),
            round((max(p.z for p in bb) - min(p.z for p in bb)) * 100.0, 1),
        ]
        stats[o.name] = {"tris": tris, "dims_cm": dims, "materials": [m.name for m in o.data.materials]}

    (SRC_PROPS / "props_and_cave_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC_PROPS / "ForemanPropsAndCave_Master.blend"))
    print("FOREMAN_PROPS_AND_CAVE_COMPLETE:", json.dumps(stats, indent=2), flush=True)


if __name__ == "__main__":
    main()
