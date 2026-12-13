"""Blender 5.1 procedural authoring script for the freestanding Purple Vortex Return Portal VFX meshes.

Outputs 3 clean FBX meshes (ZERO stone outer frame — pure standalone dimensional vortex VFX!)
to F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/PurpleVortexPortal/20261213/:
  1. SM_PurpleVortex_CoreLens.fbx  - Arched-oval parabolic concave vortex lens (~216x308 cm, -36 cm center depth)
                                     with polar-normalized UV0 (0.5,0.5 = eye center, r=1 at arched rim) & VC.r feather.
  2. SM_PurpleVortex_RimMist.fbx   - Dual-zone swirling rim veil + ground-hugging floor mist apron (~254x332 cm).
  3. SM_PurpleVortex_Motes.fbx     - 84 micro stardust spark cards orbiting around the vortex with per-spark UV1/VC seed.

Coordinate convention:
  - Origin (0,0,0) = exact floor center directly beneath portal aperture.
  - Local +X = Front facing player (exporting at 1 unit = 1 cm via global_scale=1.0 -> UE cm).
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

OUT_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/PurpleVortexPortal/20261213")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01  # 1 Blender unit = 1 UE cm


def arch_outline_point(angle_rad: float, half_w: float, z_bot: float, z_spring: float, z_top: float) -> tuple[float, float]:
    """Smooth arched doorway contour (flat grounded sill, gently rounded lower corners, gothic-semicircular top).

    angle_rad=0 -> right (+Y), pi/2 -> top (+Z), pi -> left (-Y), -pi/2 -> bottom sill (-Z).
    """
    ca = math.cos(angle_rad)
    sa = math.sin(angle_rad)
    # Soft arched doorway envelope: upper half is tall arch, lower half gently tapers to grounded flat-ish sill
    y = half_w * ca * (1.0 - 0.06 * max(0.0, -sa))
    z_mid = 0.5 * (z_bot + z_top)
    if sa >= 0.0:
        # Upper arch (elliptical vaulted arch up to z_top)
        z = z_mid + (z_top - z_mid) * (sa ** 0.88)
    else:
        # Lower sill softly grounded near z_bot
        z = z_mid - (z_mid - z_bot) * ((-sa) ** 0.72)
    return y, z


def export_bmesh_fbx(bm: bmesh.types.BMesh, name: str, mat_name: str, fbx_path: Path) -> dict:
    clear_scene()
    mesh = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new(mat_name)
    mat.use_nodes = True
    mesh.materials.append(mat)
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
        embed_textures=False,
    )
    return {
        "name": name,
        "fbx": str(fbx_path),
        "verts": len(mesh.vertices),
        "tris": sum(len(p.vertices) - 2 for p in mesh.polygons),
    }


def build_core_lens() -> dict:
    """Concave parabolic arched-oval vortex lens: ~216 cm wide x 308 cm tall, -36 cm center depth."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    vc_layer = bm.loops.layers.color.new("Color")

    half_w = 108.0
    z_bot = 14.0
    z_spring = 198.0
    z_top = 322.0
    z_eye = 166.0
    max_depth = 36.0  # concave inward along -X at center for genuine 3D parallax!

    n_rad = 22
    n_ang = 64

    # Center eye vertex
    v_center = bm.verts.new(Vector((-max_depth, 0.0, z_eye)))
    rings: list[list[bmesh.types.BMVert]] = []
    ring_meta: list[tuple[float, list[tuple[float, float]]]] = []

    for ri in range(1, n_rad + 1):
        # Denser rings near eye & outer rim for ultra-smooth silhouette & curvature
        t = ri / float(n_rad)
        r_frac = t ** 0.92
        ring_verts = []
        ring_uvs = []
        # Concave parabola: -max_depth at r=0, tapering gently to 0 at r=1 with subtle outer flare
        depth_x = -max_depth * ((1.0 - r_frac * r_frac) ** 1.35)
        for ai in range(n_ang):
            ang = (2.0 * math.pi * ai) / float(n_ang)
            oy, oz = arch_outline_point(ang, half_w, z_bot, z_spring, z_top)
            py = oy * r_frac
            pz = z_eye + (oz - z_eye) * r_frac
            ring_verts.append(bm.verts.new(Vector((depth_x, py, pz))))
            u = 0.5 + 0.5 * r_frac * math.cos(ang)
            v = 0.5 + 0.5 * r_frac * math.sin(ang)
            ring_uvs.append((u, v))
        rings.append(ring_verts)
        ring_meta.append((r_frac, ring_uvs))

    def set_loop_data(face, uv_list, r_list):
        for loop, (u, v), rf in zip(face.loops, uv_list, r_list):
            loop[uv_layer].uv = (u, v)
            # Smooth feather mask in VC.r (1.0 across core/arms, smoothly 0.0 at outer perimeter)
            edge_fade = 1.0 - max(0.0, min(1.0, (rf - 0.80) / 0.20))
            edge_fade = edge_fade * edge_fade * (3.0 - 2.0 * edge_fade)
            loop[vc_layer] = (edge_fade, rf, 1.0, 1.0)

    # Inner fan around center eye
    r0_frac, r0_uvs = ring_meta[0]
    for ai in range(n_ang):
        aj = (ai + 1) % n_ang
        f = bm.faces.new((v_center, rings[0][ai], rings[0][aj]))
        set_loop_data(f, [(0.5, 0.5), r0_uvs[ai], r0_uvs[aj]], [0.0, r0_frac, r0_frac])

    # Concentric quad rings
    for ri in range(len(rings) - 1):
        ra_frac, ra_uvs = ring_meta[ri]
        rb_frac, rb_uvs = ring_meta[ri + 1]
        for ai in range(n_ang):
            aj = (ai + 1) % n_ang
            f = bm.faces.new((rings[ri][ai], rings[ri + 1][ai], rings[ri + 1][aj], rings[ri][aj]))
            set_loop_data(
                f,
                [ra_uvs[ai], rb_uvs[ai], rb_uvs[aj], ra_uvs[aj]],
                [ra_frac, rb_frac, rb_frac, ra_frac],
            )

    return export_bmesh_fbx(
        bm,
        "SM_PurpleVortex_CoreLens",
        "M_PurpleVortex_Core",
        OUT_DIR / "SM_PurpleVortex_CoreLens.fbx",
    )


def build_rim_mist() -> dict:
    """Two-zone volumetric violet rim halo + ground-hugging floor mist rolling forward from the sill."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    vc_layer = bm.loops.layers.color.new("Color")

    # Zone A: Forward-projecting curved rim mist collar wrapping around the arched aperture
    half_w = 124.0
    z_bot = 8.0
    z_spring = 204.0
    z_top = 334.0
    z_eye = 166.0

    n_ang = 56
    r_stops = [0.48, 0.66, 0.80, 0.94, 1.10, 1.26]
    x_stops = [-8.0, 2.0, 10.0, 12.0, 8.0, 0.0]
    a_stops = [0.0, 0.34, 0.70, 0.38, 0.10, 0.0]

    rings = []
    for ri, (rf, px, af) in enumerate(zip(r_stops, x_stops, a_stops)):
        rv = []
        for ai in range(n_ang):
            ang = (2.0 * math.pi * ai) / float(n_ang)
            oy, oz = arch_outline_point(ang, half_w, z_bot, z_spring, z_top)
            py = oy * rf
            pz = max(3.0, z_eye + (oz - z_eye) * rf)
            # Slightly extra forward puff near the bottom mist sill
            sill_boost = max(0.0, -math.sin(ang)) * 18.0 * (1.0 if ri in (1, 2) else 0.3)
            rv.append(bm.verts.new(Vector((px + sill_boost, py, pz))))
        rings.append(rv)

    for ri in range(len(rings) - 1):
        v0 = ri / float(len(rings) - 1)
        v1 = (ri + 1) / float(len(rings) - 1)
        for ai in range(n_ang):
            aj = (ai + 1) % n_ang
            u0 = ai / float(n_ang)
            u1 = (ai + 1) / float(n_ang)
            f = bm.faces.new((rings[ri][ai], rings[ri + 1][ai], rings[ri + 1][aj], rings[ri][aj]))
            uvs = [(u0, v0), (u0, v1), (u1, v1), (u1, v0)]
            als = [a_stops[ri], a_stops[ri + 1], a_stops[ri + 1], a_stops[ri]]
            for loop, uv, a in zip(f.loops, uvs, als):
                loop[uv_layer].uv = uv
                # VC.r = alpha mask, VC.g = 0.0 (vertical rim zone)
                loop[vc_layer] = (a, 0.0, 1.0, 1.0)

    # Zone B: Ground-hugging curling floor mist sheet drifting forward onto dark vault flagstones (Z = 4..44 cm)
    nx, ny = 10, 14
    grid = []
    for ix in range(nx):
        tx = ix / float(nx - 1)  # 0 = rear (-45cm) -> 1 = forward (+115cm)
        x_pos = -45.0 + tx * 160.0
        row = []
        for iy in range(ny):
            ty = iy / float(ny - 1)  # 0..1 across -145..+145 cm width
            y_pos = -145.0 + ty * 290.0
            # Gentle dome & sill wave hugging the floor (highest right under portal sill, flattening forward)
            dx = (x_pos - 12.0) / 95.0
            dy = y_pos / 138.0
            d2 = dx * dx + dy * dy
            z_pos = 4.0 + 34.0 * math.exp(-d2 * 1.45) + 4.0 * math.sin(ty * math.pi * 3.0)
            row.append(bm.verts.new(Vector((x_pos, y_pos, z_pos))))
        grid.append(row)

    for ix in range(nx - 1):
        for iy in range(ny - 1):
            pts = [grid[ix][iy], grid[ix + 1][iy], grid[ix + 1][iy + 1], grid[ix][iy + 1]]
            f = bm.faces.new(pts)
            for loop, vert in zip(f.loops, pts):
                u = (vert.co.y + 145.0) / 290.0
                v = (vert.co.x + 45.0) / 160.0
                dx = (vert.co.x - 18.0) / 92.0
                dy = vert.co.y / 135.0
                rad = math.sqrt(dx * dx + dy * dy)
                a = max(0.0, 1.0 - rad)
                a = a * a * (3.0 - 2.0 * a) * 0.92
                loop[uv_layer].uv = (u, v)
                # VC.r = alpha mask, VC.g = 1.0 (floor mist zone)
                loop[vc_layer] = (a, 1.0, 1.0, 1.0)

    return export_bmesh_fbx(
        bm,
        "SM_PurpleVortex_RimMist",
        "M_PurpleVortex_Mist",
        OUT_DIR / "SM_PurpleVortex_RimMist.fbx",
    )


def build_orbital_motes() -> dict:
    """84 GPU-animated orbital lavender/amethyst spark cards (single draw call, zero CPU tick!)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    vc_layer = bm.loops.layers.color.new("Color")

    rng = random.Random(20261213)
    z_eye = 166.0
    n_motes = 84

    for i in range(n_motes):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        r_norm = rng.uniform(0.28, 1.08)
        oy, oz = arch_outline_point(ang, 114.0, 14.0, 200.0, 326.0)
        py = oy * r_norm
        pz = max(14.0, z_eye + (oz - z_eye) * r_norm)
        px = rng.uniform(-22.0, 48.0)

        # Crisp micro-spark size (2.0..4.4 cm) for fine floating arcane stardust
        sz = rng.uniform(2.0, 4.4)
        phase = rng.random()
        speed_norm = rng.uniform(0.35, 1.0)
        tint_mix = rng.random()  # 0=deep amethyst, 1=bright silver-lavender

        # Build two crossed micro-planes per mote so they read brightly from all 360 angles without billboarding artifacts!
        for plane_yaw in (0.0, math.pi * 0.5):
            cy = math.cos(plane_yaw)
            sy = math.sin(plane_yaw)
            # Tangent vector in XY and Z
            t1 = Vector((sy * sz, cy * sz, 0.0))
            t2 = Vector((0.0, 0.0, sz))
            ctr = Vector((px, py, pz))
            v0 = bm.verts.new(ctr - t1 - t2)
            v1 = bm.verts.new(ctr + t1 - t2)
            v2 = bm.verts.new(ctr + t1 + t2)
            v3 = bm.verts.new(ctr - t1 + t2)
            f = bm.faces.new((v0, v1, v2, v3))
            for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
                loop[uv_layer].uv = uv
                loop[vc_layer] = (phase, speed_norm, tint_mix, 1.0)

    return export_bmesh_fbx(
        bm,
        "SM_PurpleVortex_Motes",
        "M_PurpleVortex_Motes",
        OUT_DIR / "SM_PurpleVortex_Motes.fbx",
    )


def main() -> None:
    metas = [
        build_core_lens(),
        build_rim_mist(),
        build_orbital_motes(),
    ]
    manifest = {"schema_version": 1, "meshes": metas}
    (OUT_DIR / "meshes_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("PURPLE_VORTEX_MESHES_OK", json.dumps(metas))


if __name__ == "__main__":
    main()
