"""Step 7a: Author bespoke Golden Bullet VFX meshes for Desert Eagle Sovereign Pyre.
Outputs 5 clean FBX static meshes (UE centimeter units, scale=1.0) into:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleSovereignPyre_20261227/VFX/
    1. SM_DE50_GoldCrosshair.fbx  - Overhead Royal Gold Targeting Crosshair (YZ plane facing +X)
    2. SM_DE50_GoldPillar.fbx     - 14m Fluted Sky-Piercing Golden Verdict Pillar (Z=0..1400 cm)
    3. SM_DE50_GoldShockRing.fbx  - Crowned Expanding Golden Shockwave Ring (R=48..100 cm)
    4. SM_DE50_GoldCore.fbx       - Smooth Explosion Core / Embedded Gold Bullet Sphere (R=100 cm)
    5. SM_DE50_GoldSpark.fbx      - Elongated Faceted Diamond Spark / Molten Gold Shard (+X axis)
"""
import math
import os
import bpy
import bmesh
from mathutils import Vector

OUT_DIR = r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleSovereignPyre_20261227/VFX"
os.makedirs(OUT_DIR, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Scene scale = 0.01 (1 Blender unit = 1 cm when exported with global_scale=1.0 to UE)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01


def export_fbx(obj, filename):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    path = os.path.join(OUT_DIR, filename)
    bpy.ops.export_scene.fbx(
        filepath=path,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
    )
    print(f"EXPORTED {path} ({len(obj.data.polygons)} polys)")


def add_quad_yz(bm, uv_layer, pts_yz, uvs):
    """Add a quad lying in the YZ plane (X=0) facing +X, with explicit UVs."""
    verts = [bm.verts.new(Vector((0.0, p[0], p[1]))) for p in pts_yz]
    face = bm.faces.new(verts)
    for loop, uv in zip(face.loops, uvs):
        loop[uv_layer].uv = uv
    return face


def build_gold_crosshair():
    """Royal watchmaker targeting crosshair lying in YZ plane facing +X.
    UV.x = normalized radial distance (0..1), UV.y = element tier (0=outer, 0.5=bracket, 1.0=inner/core).
    """
    reset_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    max_r = 28.5

    def polar(r, deg):
        rad = math.radians(deg)
        return (r * math.cos(rad), r * math.sin(rad))

    # 1. Outer segmented compass ring: 4 crisp arcs centered at 45, 135, 225, 315 deg
    r_in, r_out = 18.8, 21.6
    for base_deg in (45.0, 135.0, 225.0, 315.0):
        segs = 14
        half_span = 26.0
        for i in range(segs):
            a0 = base_deg - half_span + (2.0 * half_span * i / segs)
            a1 = base_deg - half_span + (2.0 * half_span * (i + 1) / segs)
            # Slight taper at arc tips for sculpted horological silhouette
            t0 = abs((i / segs) - 0.5) * 2.0
            t1 = abs(((i + 1) / segs) - 0.5) * 2.0
            w0 = 0.5 * (r_out - r_in) * (1.0 - 0.42 * (t0 ** 3))
            w1 = 0.5 * (r_out - r_in) * (1.0 - 0.42 * (t1 ** 3))
            rm = 0.5 * (r_in + r_out)
            pts = [polar(rm - w0, a0), polar(rm + w0, a0), polar(rm + w1, a1), polar(rm - w1, a1)]
            uvs = [((rm - w0) / max_r, 0.12), ((rm + w0) / max_r, 0.05), ((rm + w1) / max_r, 0.05), ((rm - w1) / max_r, 0.12)]
            add_quad_yz(bm, uv_layer, pts, uvs)

        # Diagonal fine royal accent ticks protruding outward at 45/135/225/315 deg
        tw = 1.05
        ra, rb = 21.8, 25.8
        rad = math.radians(base_deg)
        dir_v = Vector((math.cos(rad), math.sin(rad)))
        perp_v = Vector((-math.sin(rad), math.cos(rad)))
        p0 = dir_v * ra - perp_v * tw
        p1 = dir_v * ra + perp_v * tw
        p2 = dir_v * rb + perp_v * (tw * 0.25)
        p3 = dir_v * rb - perp_v * (tw * 0.25)
        add_quad_yz(bm, uv_layer, [p0, p1, p2, p3], [(ra / max_r, 0.22), (ra / max_r, 0.22), (rb / max_r, 0.08), (rb / max_r, 0.08)])

    # 2. Four cardinal inward-pointing spearhead crosshair brackets (0, 90, 180, 270 deg)
    for deg in (0.0, 90.0, 180.0, 270.0):
        rad = math.radians(deg)
        d = Vector((math.cos(rad), math.sin(rad)))
        p = Vector((-math.sin(rad), math.cos(rad)))
        # Inner tapered needle + outer flared tail
        r0, r1, r2 = 10.2, 22.8, 28.5
        w0, w1, w2 = 0.45, 2.35, 1.35
        add_quad_yz(
            bm, uv_layer,
            [d * r0 - p * w0, d * r0 + p * w0, d * r1 + p * w1, d * r1 - p * w1],
            [(r0 / max_r, 0.85), (r0 / max_r, 0.85), (r1 / max_r, 0.55), (r1 / max_r, 0.55)],
        )
        add_quad_yz(
            bm, uv_layer,
            [d * r1 - p * w1, d * r1 + p * w1, d * r2 + p * w2, d * r2 - p * w2],
            [(r1 / max_r, 0.55), (r1 / max_r, 0.55), (r2 / max_r, 0.30), (r2 / max_r, 0.30)],
        )

    # 3. Inner delicate royal diamond frame (4 rotated bars, r=7.8..9.4 cm)
    r_d_in, r_d_out = 7.4, 9.0
    corners = [0.0, 90.0, 180.0, 270.0]
    for i in range(4):
        a0 = corners[i]
        a1 = corners[(i + 1) % 4]
        pts = [polar(r_d_in, a0), polar(r_d_out, a0), polar(r_d_out, a1), polar(r_d_in, a1)]
        uvs = [(r_d_in / max_r, 0.78), (r_d_out / max_r, 0.70), (r_d_out / max_r, 0.70), (r_d_in / max_r, 0.78)]
        add_quad_yz(bm, uv_layer, pts, uvs)

    # 4. Central blazing 4-point star jewel pinpoint (r=0..3.4 cm)
    center = bm.verts.new(Vector((0.0, 0.0, 0.0)))
    star_pts = []
    for i in range(8):
        ang = i * 45.0
        r = 3.6 if (i % 2 == 0) else 1.55
        y, z = polar(r, ang)
        star_pts.append(bm.verts.new(Vector((0.0, y, z))))
    for i in range(8):
        v1 = star_pts[i]
        v2 = star_pts[(i + 1) % 8]
        f = bm.faces.new([center, v1, v2])
        f.loops[0][uv_layer].uv = (0.0, 1.0)
        f.loops[1][uv_layer].uv = (0.12, 0.92)
        f.loops[2][uv_layer].uv = (0.12, 0.92)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_DE50_GoldCrosshair")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_DE50_GoldCrosshair", mesh)
    bpy.context.collection.objects.link(obj)
    export_fbx(obj, "SM_DE50_GoldCrosshair.fbx")


def build_gold_pillar():
    """14m sky-piercing tapered golden light pillar (open cylinder Z=0..1400 cm)."""
    reset_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 48
    rings = 14
    height = 1400.0
    r_bot = 52.0
    r_top = 78.0

    grid = []
    for iz in range(rings + 1):
        v = iz / rings
        z = v * height
        # Subtle hourglass pinch near base then proud upward flare
        r = r_bot + (r_top - r_bot) * (v ** 1.15) - 6.0 * math.sin(v * math.pi)
        row = []
        for iseg in range(segs + 1):
            u = iseg / segs
            ang = u * 2.0 * math.pi
            row.append(bm.verts.new(Vector((r * math.cos(ang), r * math.sin(ang), z))))
        grid.append(row)

    for iz in range(rings):
        v0 = iz / rings
        v1 = (iz + 1) / rings
        for iseg in range(segs):
            u0 = iseg / segs
            u1 = (iseg + 1) / segs
            f = bm.faces.new([grid[iz][iseg], grid[iz][iseg + 1], grid[iz + 1][iseg + 1], grid[iz + 1][iseg]])
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_DE50_GoldPillar")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_DE50_GoldPillar", mesh)
    bpy.context.collection.objects.link(obj)
    export_fbx(obj, "SM_DE50_GoldPillar.fbx")


def build_gold_shock_ring():
    """Crowned razor expanding shockwave ring (R=45..100 cm, V=0..1 radial)."""
    reset_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 48
    radii = [(45.0, 0.0), (68.0, 4.5), (84.0, 11.0), (94.0, 6.5), (100.0, 0.0)]

    grid = []
    for ir, (r, z) in enumerate(radii):
        row = []
        for iseg in range(segs + 1):
            ang = (iseg / segs) * 2.0 * math.pi
            row.append(bm.verts.new(Vector((r * math.cos(ang), r * math.sin(ang), z))))
        grid.append(row)

    for ir in range(len(radii) - 1):
        v0 = ir / (len(radii) - 1)
        v1 = (ir + 1) / (len(radii) - 1)
        for iseg in range(segs):
            u0 = iseg / segs
            u1 = (iseg + 1) / segs
            f = bm.faces.new([grid[ir][iseg], grid[ir][iseg + 1], grid[ir + 1][iseg + 1], grid[ir + 1][iseg]])
            f.smooth = True
            f.loops[0][uv_layer].uv = (u0, v0)
            f.loops[1][uv_layer].uv = (u1, v0)
            f.loops[2][uv_layer].uv = (u1, v1)
            f.loops[3][uv_layer].uv = (u0, v1)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_DE50_GoldShockRing")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_DE50_GoldShockRing", mesh)
    bpy.context.collection.objects.link(obj)
    export_fbx(obj, "SM_DE50_GoldShockRing.fbx")


def build_gold_core():
    """Smooth 32x20 UV sphere (R=100 cm) for detonation orb and embedded gold bullet core."""
    reset_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=100.0)
    for f in bm.faces:
        f.smooth = True
        for loop in f.loops:
            co = loop.vert.co.normalized()
            u = 0.5 + math.atan2(co.y, co.x) / (2.0 * math.pi)
            v = 0.5 + math.asin(max(-1.0, min(1.0, co.z))) / math.pi
            loop[uv_layer].uv = (u, v)
    mesh = bpy.data.meshes.new("SM_DE50_GoldCore")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_DE50_GoldCore", mesh)
    bpy.context.collection.objects.link(obj)
    export_fbx(obj, "SM_DE50_GoldCore.fbx")


def build_gold_spark():
    """Elongated faceted diamond spark / gold shard aligned along +X (length=20cm, width=3.4cm).
    Works both as delicate orbiting gold dust motes (uniform small scale) and velocity-stretched burst sparks!
    """
    reset_scene()
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    v_tip_f = bm.verts.new(Vector((11.0, 0.0, 0.0)))
    v_tip_b = bm.verts.new(Vector((-9.0, 0.0, 0.0)))
    r = 1.85
    mid = [
        bm.verts.new(Vector((1.5, r, 0.0))),
        bm.verts.new(Vector((1.5, 0.0, r))),
        bm.verts.new(Vector((1.5, -r, 0.0))),
        bm.verts.new(Vector((1.5, 0.0, -r))),
    ]
    for i in range(4):
        m0 = mid[i]
        m1 = mid[(i + 1) % 4]
        f1 = bm.faces.new([v_tip_f, m0, m1])
        f1.loops[0][uv_layer].uv = (1.0, 0.5)
        f1.loops[1][uv_layer].uv = (0.55, i / 4.0)
        f1.loops[2][uv_layer].uv = (0.55, (i + 1) / 4.0)

        f2 = bm.faces.new([v_tip_b, m1, m0])
        f2.loops[0][uv_layer].uv = (0.0, 0.5)
        f2.loops[1][uv_layer].uv = (0.55, (i + 1) / 4.0)
        f2.loops[2][uv_layer].uv = (0.55, i / 4.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_DE50_GoldSpark")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_DE50_GoldSpark", mesh)
    bpy.context.collection.objects.link(obj)
    export_fbx(obj, "SM_DE50_GoldSpark.fbx")


if __name__ == "__main__":
    build_gold_crosshair()
    build_gold_pillar()
    build_gold_shock_ring()
    build_gold_core()
    build_gold_spark()
    print("ALL_5_GOLDEN_BULLET_VFX_MESHES_OK")
