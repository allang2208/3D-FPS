"""Blender 5.1 AAA Multi-Layer Central Mana Core VFX Assembly for Dual-Phase Boss 「魔晶构造体」.

Replaces the crude 2-lens core with a true volumetric multi-layered dark-fantasy centerpiece (+0 MB texture VRAM):
  1. SM_Construct_CoreAbyssPit.fbx          - Recessed obsidian-indigo void cavity backing for deep contrast
  2. SM_Construct_CoreSingularity.fbx       - Nested faceted crystal star-heart + refractive lensing halo
  3. SM_Construct_CoreVortexSwirl.fbx       - 3 depth-staggered concave swirling vortex shells (VC.b = layer phase!)
  4. SM_Construct_CoreArcRings.fbx          - Dual tilted fractured sapphire crystal + luminous plasma astrolabe rings
  5. SM_Construct_CoreCoronaRays.fbx        - Soft volumetric radial light-rays & wispy energy crown (zero hard edges)

All meshes centered at (0,0,0), facing -Y Front (matches Phase 1 & Phase 2 Boss orientation), authored at Phase 2
native chest-core scale (R ~ 24-32 cm; scaled ~1.85x for Phase 1 mountain fissure core!).

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python-exit-code 1 ^
      --python D:/FPS3D/FPSGAME/Tools/Monsters/MagicCrystalConstruct/author_construct_core_vfx.py
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MagicCrystalConstruct")
VFX_DIR  = SRC_ROOT / "Exports" / "VFX"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\MagicCrystalConstruct\V1_20261209")
VFX_DIR.mkdir(parents=True, exist_ok=True)
PROD_DIR.mkdir(parents=True, exist_ok=True)


def clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if x < lo else (hi if x > hi else x)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01  # 1 Blender unit = 1 cm (1:1 UE5!)


def make_mat(name: str, rgba: tuple[float, float, float, float]) -> bpy.types.Material:
    m = bpy.data.materials.new(name=name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
    return m


def export_fbx(obj: bpy.types.Object, path: Path) -> dict:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        object_types={"MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        colors_type="SRGB",
    )
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    return {"path": str(path), "verts": len(obj.data.vertices), "tris": tris}


def build_core_abyss_pit(mat_abyss) -> bpy.types.Object:
    """Deep concave obsidian-sapphire pit backing so the glowing vortex floats over dark void contrast."""
    bm = bmesh.new()
    ret = bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=16, radius=24.0)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    for v in ret["verts"]:
        # Flattened slightly along Y (front-back) and shifted slightly backward (+Y in Blender)
        v.co = Vector((v.co.x * 1.04, v.co.y * 0.48 + 9.0, v.co.z * 1.12))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.material_index = 0
        f.smooth = True
        for lp in f.loops:
            c = lp.vert.co
            lp[uv_layer].uv = (0.5 + clamp(c.x / 52.0, -0.5, 0.5), 0.5 + clamp(c.z / 56.0, -0.5, 0.5))
            lp[col_layer] = (0.0, 0.0, 0.0, 1.0)
    mesh = bpy.data.meshes.new("SM_Construct_CoreAbyssPit")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat_abyss)
    obj = bpy.data.objects.new("SM_Construct_CoreAbyssPit", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_core_singularity(mat_heart) -> bpy.types.Object:
    """Nested crystalline star-heart gem + 6 subtle crystal energy spikes + outer lensing sphere."""
    rng = random.Random(202612099)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    l_tag = bm.verts.layers.float.new("tag")

    # 1) Inner faceted crystalline singularity kernel (sharp diamond icosphere, tag=1.0 -> blazing ice-white core!)
    ret1 = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=9.2)
    for v in ret1["verts"]:
        d = v.co.normalized()
        # Subtle crystalline angularity (octahedral + hexagonal resonance)
        ang_mod = 1.0 + 0.14 * (abs(d.x) ** 3 + abs(d.y) ** 3 + abs(d.z) ** 3) + rng.uniform(-0.04, 0.04)
        v.co = d * (9.2 * ang_mod)
        v[l_tag] = 1.0
    vset1 = set(ret1["verts"])
    for f in bm.faces:
        if f.verts[0] in vset1:
            f.material_index = 0
            f.smooth = False  # Crisp jewel facets!

    # 2) 8 sharp radial micro-star spires jutting delicately from the singularity core (tag=0.75)
    dirs = [
        Vector((1, 0, 0)), Vector((-1, 0, 0)),
        Vector((0, 0, 1)), Vector((0, 0, -1)),
        Vector((0.7, -0.25, 0.68)), Vector((-0.7, -0.25, 0.68)),
        Vector((0.7, -0.25, -0.68)), Vector((-0.7, -0.25, -0.68)),
    ]
    for d in dirs:
        dn = d.normalized()
        up = Vector((0, 1, 0)) if abs(dn.y) < 0.9 else Vector((1, 0, 0))
        tx = dn.cross(up).normalized()
        ty = dn.cross(tx).normalized()
        r0 = 3.2
        ln = 15.8 if abs(dn.z) > 0.9 or abs(dn.x) > 0.9 else 13.0
        base_ring = [bm.verts.new(dn * 5.0 + (tx * math.cos(k * math.tau / 4) + ty * math.sin(k * math.tau / 4)) * r0) for k in range(4)]
        tip_v = bm.verts.new(dn * ln)
        bot_v = bm.verts.new(dn * 2.0)
        for v in base_ring + [tip_v, bot_v]:
            v[l_tag] = 0.78 if v is tip_v else 0.95
        for k in range(4):
            kn = (k + 1) % 4
            f1 = bm.faces.new((base_ring[k], base_ring[kn], tip_v))
            f2 = bm.faces.new((base_ring[kn], base_ring[k], bot_v))
            f1.material_index = f2.material_index = 0
            f1.smooth = f2.smooth = False

    # 3) Outer smooth gravitational lensing plasma shell (R=15.5 cm, tag=0.15 -> soft luminous blue aura!)
    ret3 = bmesh.ops.create_uvsphere(bm, u_segments=28, v_segments=16, radius=15.2)
    for v in ret3["verts"]:
        v.co = Vector((v.co.x, v.co.y * 0.85, v.co.z * 1.06))
        v[l_tag] = 0.15
    vset3 = set(ret3["verts"])
    for f in bm.faces:
        if f.verts[0] in vset3:
            f.material_index = 0
            f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        for lp in f.loops:
            v = lp.vert
            c = v.co
            lp[uv_layer].uv = (0.5 + clamp(c.x / 34.0, -0.5, 0.5), 0.5 + clamp(c.z / 34.0, -0.5, 0.5))
            t = v[l_tag]
            lp[col_layer] = (t, 1.0, t, 1.0)

    mesh = bpy.data.meshes.new("SM_Construct_CoreSingularity")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat_heart)
    obj = bpy.data.objects.new("SM_Construct_CoreSingularity", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_core_vortex_swirl(mat_vortex) -> bpy.types.Object:
    """3 depth-staggered sculpted concave swirling vortex shells in 1 single draw call!
    VertexColor.b encodes layer depth (0.0 = outer mist, 0.5 = mid spiral filaments, 1.0 = deep inner swirl).
    UV0 is clean centered radial polar disk [0..1] x [0..1]."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    l_layer = bm.verts.layers.float.new("layer_id")
    l_rad = bm.verts.layers.float.new("rad_frac")

    # 3 nested concave vortex domes offset along Y (front -Y -> deep +Y) + rear vent swirl
    layer_specs = [
        # (radius_x, radius_z, y_offset, dome_depth, layer_val)
        (29.5, 31.5, -5.0,  7.5, 0.00),  # Outer broad swirling sapphire corona veil
        (24.0, 25.5, -1.0,  9.5, 0.50),  # Mid sharp domain-warped plasma filaments
        (18.5, 19.5,  3.5, 10.5, 1.00),  # Deep fast-spinning event-horizon funnel
    ]
    n_ang = 36
    n_rad = 10

    for rx, rz, y_off, d_depth, lval in layer_specs:
        # Build smooth open-backed concave vortex funnel (two-sided shader, zero hard silhouette edges!)
        # Center vertex + concentric rings with slight twist curvature
        v_ctr = bm.verts.new(Vector((0.0, y_off + d_depth, 0.0)))
        v_ctr[l_layer] = lval
        v_ctr[l_rad] = 0.0
        rings = []
        for ri in range(1, n_rad + 1):
            rf = ri / float(n_rad)
            # Concave funnel bowl curving backward into cavity at center, flaring gently forward at rim
            bowl_y = y_off + d_depth * ((1.0 - rf) ** 1.65)
            ring = []
            for ai in range(n_ang):
                ang = ai * (math.tau / n_ang)
                px = math.cos(ang) * rx * rf
                pz = math.sin(ang) * rz * rf
                v = bm.verts.new(Vector((px, bowl_y, pz)))
                v[l_layer] = lval
                v[l_rad] = rf
                ring.append(v)
            rings.append(ring)

        # Center fan
        r0 = rings[0]
        for ai in range(n_ang):
            an = (ai + 1) % n_ang
            f = bm.faces.new((v_ctr, r0[an], r0[ai]))
            f.material_index = 0
            f.smooth = True
        # Concentric quads
        for ri in range(n_rad - 1):
            ra, rb = rings[ri], rings[ri + 1]
            for ai in range(n_ang):
                an = (ai + 1) % n_ang
                f = bm.faces.new((ra[ai], ra[an], rb[an], rb[ai]))
                f.material_index = 0
                f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        for lp in f.loops:
            v = lp.vert
            # Normalized disk UV [0..1] per layer using its radius
            lval = v[l_layer]
            rx = 29.5 if lval < 0.25 else (24.0 if lval < 0.75 else 18.5)
            rz = 31.5 if lval < 0.25 else (25.5 if lval < 0.75 else 19.5)
            u_c = 0.5 + clamp(v.co.x / (2.0 * rx), -0.5, 0.5)
            v_c = 0.5 + clamp(v.co.z / (2.0 * rz), -0.5, 0.5)
            lp[uv_layer].uv = (u_c, v_c)
            rf = v[l_rad]
            lp[col_layer] = (1.0 - rf, 1.0, lval, 1.0)

    mesh = bpy.data.meshes.new("SM_Construct_CoreVortexSwirl")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat_vortex)
    obj = bpy.data.objects.new("SM_Construct_CoreVortexSwirl", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def add_arc_ribbon(bm, radius: float, width: float, tilt_mat: Matrix, segs: int, mat_idx: int, arc_span: tuple[float, float], col_b: float):
    l_uv_u = bm.verts.layers.float.get("rib_u") or bm.verts.layers.float.new("rib_u")
    l_uv_v = bm.verts.layers.float.get("rib_v") or bm.verts.layers.float.new("rib_v")
    l_cb = bm.verts.layers.float.get("rib_b") or bm.verts.layers.float.new("rib_b")
    a0, a1 = arc_span
    prev = None
    for i in range(segs + 1):
        u = i / float(segs)
        ang = a0 + (a1 - a0) * u
        ca, sa = math.cos(ang), math.sin(ang)
        # Taper ribbon width organically at ends
        taper = math.sin(u * math.pi) ** 0.55 if (a1 - a0) < math.tau - 0.05 else 1.0
        hw = width * 0.5 * taper
        # Slightly twisted radial-normal ribbon so visible both face-on and edge-on
        p_in  = tilt_mat @ Vector((ca * (radius - hw), -hw * 0.35, sa * (radius - hw)))
        p_out = tilt_mat @ Vector((ca * (radius + hw),  hw * 0.35, sa * (radius + hw)))
        v0 = bm.verts.new(p_in);  v0[l_uv_u] = u; v0[l_uv_v] = 0.0; v0[l_cb] = col_b
        v1 = bm.verts.new(p_out); v1[l_uv_u] = u; v1[l_uv_v] = 1.0; v1[l_cb] = col_b
        if prev is not None:
            f = bm.faces.new((prev[0], v0, v1, prev[1]))
            f.material_index = mat_idx
            f.smooth = True
        prev = (v0, v1)


def add_orbit_crystal_shard(bm, center: Vector, tangent: Vector, normal: Vector, length: float, rad: float, mat_idx: int, rng: random.Random):
    """Small jagged double-terminated floating crystal shard riding along the containment ring."""
    tx = tangent.normalized()
    ty = normal.normalized()
    tz = tx.cross(ty).normalized()
    sides = 5
    mid_ring = []
    for k in range(sides):
        a = k * (math.tau / sides) + rng.uniform(-0.15, 0.15)
        r = rad * rng.uniform(0.80, 1.20)
        p = center + (ty * math.cos(a) + tz * math.sin(a)) * r
        mid_ring.append(bm.verts.new(p))
    v_f = bm.verts.new(center + tx * (length * 0.55))
    v_b = bm.verts.new(center - tx * (length * 0.45))
    for k in range(sides):
        kn = (k + 1) % sides
        f1 = bm.faces.new((mid_ring[k], mid_ring[kn], v_f))
        f2 = bm.faces.new((mid_ring[kn], mid_ring[k], v_b))
        f1.material_index = f2.material_index = mat_idx
        f1.smooth = f2.smooth = False


def build_core_arc_rings(mat_crystal, mat_corona) -> bpy.types.Object:
    """Dual tilted gyroscopic fractured crystal + glowing plasma containment rings orbiting the core."""
    rng = random.Random(202612098)
    bm = bmesh.new()
    l_u = bm.verts.layers.float.new("rib_u")
    l_v = bm.verts.layers.float.new("rib_v")
    l_b = bm.verts.layers.float.new("rib_b")

    # Ring A (tilted +24 deg X, +18 deg Y, R=24.5 cm): 2 luminous plasma arcs + 6 orbiting sapphire micro-shards
    mA = Matrix.Rotation(math.radians(24), 3, "X") @ Matrix.Rotation(math.radians(18), 3, "Z")
    add_arc_ribbon(bm, 23.5, 4.2, mA, 32, mat_idx=1, arc_span=(0.15, math.pi * 0.92), col_b=0.25)
    add_arc_ribbon(bm, 23.5, 4.2, mA, 32, mat_idx=1, arc_span=(math.pi + 0.15, math.tau - 0.12), col_b=0.25)
    for i in range(6):
        ang = i * (math.tau / 6.0) + 0.25
        pos = mA @ Vector((math.cos(ang) * 24.0, 0.0, math.sin(ang) * 24.0))
        tan = mA @ Vector((-math.sin(ang), 0.0, math.cos(ang)))
        nrm = mA @ Vector((math.cos(ang), 0.2, math.sin(ang)))
        add_orbit_crystal_shard(bm, pos, tan, nrm, rng.uniform(6.5, 10.5), rng.uniform(1.6, 2.5), mat_idx=0, rng=rng)

    # Ring B (counter-tilted -32 deg X, -26 deg Z, R=30.0 cm): 3 delicate outer plasma threads + 5 shards
    mB = Matrix.Rotation(math.radians(-32), 3, "X") @ Matrix.Rotation(math.radians(-26), 3, "Z")
    for k in range(3):
        a0 = k * (math.tau / 3.0) + 0.20
        add_arc_ribbon(bm, 29.5, 3.4, mB, 24, mat_idx=1, arc_span=(a0, a0 + math.tau * 0.24), col_b=0.75)
    for i in range(5):
        ang = i * (math.tau / 5.0) + 0.55
        pos = mB @ Vector((math.cos(ang) * 30.2, 0.0, math.sin(ang) * 30.2))
        tan = mB @ Vector((-math.sin(ang), 0.0, math.cos(ang)))
        nrm = mB @ Vector((math.cos(ang), -0.2, math.sin(ang)))
        add_orbit_crystal_shard(bm, pos, tan, nrm, rng.uniform(5.5, 8.8), rng.uniform(1.3, 2.1), mat_idx=0, rng=rng)

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    for f in bm.faces:
        for lp in f.loops:
            v = lp.vert
            if f.material_index == 1:
                lp[uv_layer].uv = (v[l_u], v[l_v])
                lp[col_layer] = (1.0, 1.0, v[l_b], 1.0)
            else:
                lp[uv_layer].uv = (v.co.x / 30.0, v.co.z / 30.0)
                lp[col_layer] = (0.05, 0.90, 0.5, 0.92)  # Pure sapphire crystal VC

    mesh = bpy.data.meshes.new("SM_Construct_CoreArcRings")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat_crystal)
    mesh.materials.append(mat_corona)
    obj = bpy.data.objects.new("SM_Construct_CoreArcRings", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_core_corona_rays(mat_corona) -> bpy.types.Object:
    """Soft volumetric radial light-rays & wispy energy flare cards radiating gently from the core cavity."""
    rng = random.Random(202612097)
    bm = bmesh.new()
    l_u = bm.verts.layers.float.new("ray_u")
    l_v = bm.verts.layers.float.new("ray_v")
    l_s = bm.verts.layers.float.new("ray_s")

    # 12 staggered radial volumetric light-ray fins flaring forward-outward from the core (facing -Y)
    n_rays = 12
    for i in range(n_rays):
        ang = i * (math.tau / n_rays) + rng.uniform(-0.10, 0.10)
        seed = (i + 0.5) / float(n_rays)
        r_in = 6.0
        r_out = rng.uniform(34.0, 48.0)
        w_in = 3.2
        w_out = rng.uniform(11.0, 16.5)
        fwd_flare = rng.uniform(-16.0, -7.0)  # Projects forward out of chest/mountain cavity!
        ca, sa = math.cos(ang), math.sin(ang)
        rad_dir = Vector((ca, 0.0, sa))
        tan_dir = Vector((-sa, 0.0, ca))
        # Tilt each fin slightly so crossing views still catch volumetric glow!
        tilt = Vector((0.0, 1.0, 0.0)) * (0.35 if (i % 2 == 0) else -0.35)
        w_ax = (tan_dir + tilt).normalized()

        p0 = rad_dir * r_in - w_ax * (w_in * 0.5)
        p1 = rad_dir * r_in + w_ax * (w_in * 0.5)
        p2 = rad_dir * r_out + Vector((0.0, fwd_flare, 0.0)) + w_ax * (w_out * 0.5)
        p3 = rad_dir * r_out + Vector((0.0, fwd_flare, 0.0)) - w_ax * (w_out * 0.5)
        vs = [bm.verts.new(p) for p in (p0, p1, p2, p3)]
        uvs = [(0.0, 0.0), (0.0, 1.0), (1.0, 1.0), (1.0, 0.0)]
        for v, (uu, vv) in zip(vs, uvs):
            v[l_u] = uu; v[l_v] = vv; v[l_s] = seed
        f = bm.faces.new(vs)
        f.material_index = 0
        f.smooth = True

    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")
    for f in bm.faces:
        for lp in f.loops:
            v = lp.vert
            lp[uv_layer].uv = (v[l_u], v[l_v])
            lp[col_layer] = (1.0 - v[l_u], 1.0, v[l_s], 1.0)

    mesh = bpy.data.meshes.new("SM_Construct_CoreCoronaRays")
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(mat_corona)
    obj = bpy.data.objects.new("SM_Construct_CoreCoronaRays", mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def main():
    clear_scene()
    mat_abyss   = make_mat("Mat_CoreAbyss", (0.01, 0.02, 0.06, 1.0))
    mat_heart   = make_mat("Mat_CoreHeart", (0.45, 0.85, 1.0, 1.0))
    mat_vortex  = make_mat("Mat_VortexCore", (0.10, 0.45, 0.95, 1.0))
    mat_crystal = make_mat("Mat_BlueCrystal", (0.05, 0.22, 0.72, 1.0))
    mat_corona  = make_mat("Mat_CoreCorona", (0.15, 0.62, 1.0, 1.0))

    manifest = {"feature": "MagicCrystalConstruct_CoreVFX_V2_20261209", "meshes": {}}
    builders = [
        ("SM_Construct_CoreAbyssPit",    lambda: build_core_abyss_pit(mat_abyss)),
        ("SM_Construct_CoreSingularity", lambda: build_core_singularity(mat_heart)),
        ("SM_Construct_CoreVortexSwirl", lambda: build_core_vortex_swirl(mat_vortex)),
        ("SM_Construct_CoreArcRings",    lambda: build_core_arc_rings(mat_crystal, mat_corona)),
        ("SM_Construct_CoreCoronaRays",  lambda: build_core_corona_rays(mat_corona)),
    ]
    for name, fn in builders:
        obj = fn()
        manifest["meshes"][name] = export_fbx(obj, VFX_DIR / f"{name}.fbx")
        print(f"[CORE VFX EXPORTED] {name}: {manifest['meshes'][name]['tris']} tris -> {VFX_DIR / (name + '.fbx')}")

    out_json = PROD_DIR / "core_vfx_manifest.json"
    out_json.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[ALL 5 CORE VFX MESHES COMPLETE]", out_json)


if __name__ == "__main__":
    main()
