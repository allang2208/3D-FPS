"""Blender 5.1 Meshy GLB Processor for Random Event #12: 「危梁悬索绞盘 (shoringWinch)」
Processes archived Meshy 100k quad-remeshed GLB into UE 5.8 Nanite-ready assets:
  - Normalizes true front (+Y raw -> +X UE via -90 deg Z rotation), centers XY,
    scales height to 320.0 cm above ground so the suspended iron-banded oak chest hangs high
    at eye/head height (~130..205 cm) for unmistakable tension & difficulty while clearing all 8
    dry shoring/hazard transition rooms (M1/M4/M5/M6/M8/M11/M13/M21, min ceiling 540 cm in M6).
  - Builds a seamless outward-flared limestone foundation skirt extending down to Z = -12.0 cm
    (with visible slab perimeter nested at Z = -2.5 cm) using matched perimeter UVs so uneven
    quarry cavern floors NEVER show any air gap under any corner.
  - Measures exact 3D suspended chest bounds & centroid in UE cm coordinates.
  - Generates a dedicated single-draw-call chest-orbiting golden VFX mesh
    (SM_DungeonEvent_ShoringWinch_GoldHalo.fbx) matching M_DungeonEvent_GoldPillarVFX's exact
    R/G/B/A vertex color contract (+0 MB new shader/texture VRAM), wrapping soft Fresnel golden
    auras, 12 orbital helical light ribbons, and 72 rising WPO gold motes RIGHT AROUND the
    elevated suspended chest with ZERO floor disc.
  - Exports SM_DungeonEvent_ShoringWinch.fbx, SM_DungeonEvent_ShoringWinch_GoldHalo.fbx,
    2K/4K PBR PNG textures, shoring_winch_metadata.json, and a quick Blender preview image.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
import mathutils
from mathutils import Vector
import numpy as np

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/ShoringWinch")
GLB_PATH = SRC_DIR / "Raw" / "Meshy_AI_Wooden_Crane_Quad_100k_20261209_texture_remesh_quad.glb"
TEX_DIR = SRC_DIR / "Textures"
FBX_PATH = SRC_DIR / "SM_DungeonEvent_ShoringWinch.fbx"
HALO_FBX_PATH = SRC_DIR / "SM_DungeonEvent_ShoringWinch_GoldHalo.fbx"
META_PATH = SRC_DIR / "shoring_winch_metadata.json"
QA_DIR = Path(r"D:/FPS3D/FPSGAME/Work/ShoringWinch/blender_check")

TARGET_HEIGHT_M = 3.55       # 355 cm tall gantry -> suspended chest hangs high at ~135..208 cm (above eye level!)
GROUND_BURY_M = 0.028        # Seat visible raw stone bottom at -2.8 cm
SKIRT_DEPTH_M = 0.145        # Extend solid limestone foundation skirt down to -14.5 cm for uneven slopes
SKIRT_FLARE_M = 0.075        # Gentle +7.5 cm outward rocky taper below floor line


def save_blender_image_png(img: bpy.types.Image, dst: Path) -> tuple[int, int]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    img.filepath_raw = str(dst)
    img.file_format = "PNG"
    img.save()
    return (int(img.size[0]), int(img.size[1]))


def add_limestone_ground_skirt(obj: bpy.types.Object) -> dict:
    """Adds a watertight, UV-matched outward-flared limestone foundation skirt below the base slab
    so uneven mine cavern floors never show floating edges under any corner."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active
    if uv_layer is None:
        uv_layer = bm.loops.layers.uv.new("UVMap")

    # Collect outer perimeter samples of the lower stone slab (z in [-0.04, +0.11] m) across 96 angular sectors
    n_sec = 96
    sector_best = [None] * n_sec  # (r_xy, x, y, z, uv_x, uv_y)

    # Precompute average UV per vertex for lower slab vertices
    vert_uv = {}
    for f in bm.faces:
        for l in f.loops:
            v = l.vert
            if v.co.z <= 0.12 and v.index not in vert_uv:
                vert_uv[v.index] = (float(l[uv_layer].uv.x), float(l[uv_layer].uv.y))

    for v in bm.verts:
        if -0.05 <= v.co.z <= 0.105:
            ang = math.atan2(v.co.y, v.co.x)
            sec = int(((ang + math.pi) / (2.0 * math.pi)) * n_sec) % n_sec
            r = math.hypot(v.co.x, v.co.y)
            cur = sector_best[sec]
            if cur is None or r > cur[0]:
                uv = vert_uv.get(v.index, (0.5, 0.5))
                sector_best[sec] = (r, float(v.co.x), float(v.co.y), float(v.co.z), uv[0], uv[1])

    # Fill any empty sector by nearest neighbor
    valid_secs = [i for i in range(n_sec) if sector_best[i] is not None]
    if len(valid_secs) < 16:
        raise RuntimeError(f"Insufficient base slab perimeter sectors found: {len(valid_secs)}")
    for i in range(n_sec):
        if sector_best[i] is None:
            best_j = min(valid_secs, key=lambda j: min(abs(i - j), n_sec - abs(i - j)))
            sector_best[i] = sector_best[best_j]

    # Build 3 rings:
    #   Ring 0 (top tuck, cleanly recessed 2.5 cm inside stone rim at Z=+0.032 m -> buried inside solid stone slab!)
    #   Ring 1 (ground bevel shoulder at Z=-0.012 m, flared outward +3.5 cm with subtle organic rock irregularity)
    #   Ring 2 (deep foundation anchor at Z=-0.125 m, flared outward +8.5 cm)
    #   + closed bottom cap at Z=-0.125 m (watertight, 0 open edges!)
    ring0, ring1, ring2 = [], [], []
    uvs_ring = []
    for i in range(n_sec):
        r, x, y, z, u, v = sector_best[i]
        # Smooth adjacent radii slightly for clean organic limestone shelf
        prev_r = sector_best[(i - 1) % n_sec][0]
        next_r = sector_best[(i + 1) % n_sec][0]
        r_sm = 0.25 * prev_r + 0.50 * r + 0.25 * next_r
        ang = math.atan2(y, x)
        ux, uy = math.cos(ang), math.sin(ang)

        # Deterministic rocky micro-undulation around skirt edge
        rock_n = 0.012 * math.sin(ang * 7.0 + 0.6) + 0.008 * math.cos(ang * 13.0 - 1.1)

        p0 = Vector((ux * max(0.10, r_sm - 0.028), uy * max(0.10, r_sm - 0.028), 0.026))
        p1 = Vector((ux * (r_sm + 0.008 + rock_n), uy * (r_sm + 0.008 + rock_n), -0.016))
        p2 = Vector((ux * (r_sm + SKIRT_FLARE_M + rock_n * 1.4), uy * (r_sm + SKIRT_FLARE_M + rock_n * 1.4), -SKIRT_DEPTH_M))

        ring0.append(bm.verts.new(p0))
        ring1.append(bm.verts.new(p1))
        ring2.append(bm.verts.new(p2))
        uvs_ring.append((u, v))

    # Stitch outer wall rings (outward normals)
    def stitch_ring(ra, rb, v_shift_a=0.0, v_shift_b=0.0):
        for i in range(n_sec):
            jn = (i + 1) % n_sec
            v0, v1, v2, v3 = ra[i], ra[jn], rb[jn], rb[i]
            f = bm.faces.new((v0, v3, v2, v1))
            f.smooth = True
            f.material_index = 0
            u0, w0 = uvs_ring[i]
            u1, w1 = uvs_ring[jn]
            for lp, uv_pt in zip(f.loops, ((u0, w0), (u0, w0), (u1, w1), (u1, w1))):
                lp[uv_layer].uv = uv_pt

    stitch_ring(ring0, ring1)
    stitch_ring(ring1, ring2)

    # Close top cap (buried inside slab at Z=+0.032) & bottom cap (at Z=-0.125) so skirt shell is 100% closed manifold
    c_top = bm.verts.new(Vector((0.0, 0.0, 0.032)))
    c_bot = bm.verts.new(Vector((0.0, 0.0, -SKIRT_DEPTH_M)))
    for i in range(n_sec):
        jn = (i + 1) % n_sec
        u0, w0 = uvs_ring[i]
        ft = bm.faces.new((c_top, ring0[i], ring0[jn]))
        ft.material_index = 0
        for lp in ft.loops:
            lp[uv_layer].uv = (u0, w0)
        fb = bm.faces.new((c_bot, ring2[jn], ring2[i]))
        fb.material_index = 0
        for lp in fb.loops:
            lp[uv_layer].uv = (u0, w0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[-n_sec * 4:])
    bm.to_mesh(me)
    bm.free()
    me.update()
    return {
        "skirt_sectors": n_sec,
        "skirt_bottom_z_cm": round(-SKIRT_DEPTH_M * 100.0, 2),
        "skirt_flare_cm": round(SKIRT_FLARE_M * 100.0, 2),
    }


def measure_suspended_chest_cm(me: bpy.types.Mesh) -> dict:
    """Measures exact 3D bounding box & centroid of the elevated suspended chest in UE cm coordinates,
    strictly excluding side timber legs, winch, and overhead rope/pulley."""
    verts = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    # 1) Isolate central open bay strictly inside the left/right timber legs (|Y| < 0.44m, |X| < 0.46m)
    bay = verts[(np.abs(verts[:, 0]) < 0.46) & (np.abs(verts[:, 1]) < 0.44) & (verts[:, 2] >= 1.15) & (verts[:, 2] <= 2.45)]
    if len(bay) < 500:
        raise RuntimeError(f"Suspended chest bay vertex count too low: {len(bay)}")

    # 2) Z-histogram peak isolates chunky chest body and drops thin vertical rope/hook above
    z_bins = np.linspace(1.15, 2.45, 53)
    counts, edges = np.histogram(bay[:, 2], bins=z_bins)
    peak_idx = int(np.argmax(counts))
    peak_cnt = counts[peak_idx]
    lo_i = peak_idx
    while lo_i > 0 and counts[lo_i - 1] >= peak_cnt * 0.20:
        lo_i -= 1
    hi_i = peak_idx
    while hi_i < len(counts) - 1 and counts[hi_i + 1] >= peak_cnt * 0.20:
        hi_i += 1

    z_lo = float(edges[lo_i])
    z_hi = float(edges[hi_i + 1])
    chest = bay[(bay[:, 2] >= z_lo) & (bay[:, 2] <= z_hi)]

    # 3) Robust 1st..99th percentile bounds eliminate any stray rope knot outliers while keeping full chest body
    cmin_bl = np.percentile(chest, 1.0, axis=0)
    cmax_bl = np.percentile(chest, 99.0, axis=0)
    ccen_bl = 0.5 * (cmin_bl + cmax_bl)
    chext_bl = 0.5 * (cmax_bl - cmin_bl)

    return {
        "chest_verts": int(len(chest)),
        "blender_center_m": [round(float(x), 4) for x in ccen_bl],
        "blender_half_ext_m": [round(float(x), 4) for x in chext_bl],
        "ue_center_cm": [round(float(ccen_bl[0] * 100.0), 2), round(float(-ccen_bl[1] * 100.0), 2), round(float(ccen_bl[2] * 100.0), 2)],
        "ue_min_cm": [round(float(cmin_bl[0] * 100.0), 2), round(float(-cmax_bl[1] * 100.0), 2), round(float(cmin_bl[2] * 100.0), 2)],
        "ue_max_cm": [round(float(cmax_bl[0] * 100.0), 2), round(float(-cmin_bl[1] * 100.0), 2), round(float(cmax_bl[2] * 100.0), 2)],
        "ue_half_ext_cm": [round(float(chext_bl[0] * 100.0), 2), round(float(chext_bl[1] * 100.0), 2), round(float(chext_bl[2] * 100.0), 2)],
    }


def build_chest_gold_halo_fbx(chest_info: dict) -> dict:
    """Builds SM_DungeonEvent_ShoringWinch_GoldHalo.fbx centered at the EXACT suspended chest centroid!
    Reuses existing /Game/Dungeons/UniversalEvents/VFX/M_DungeonEvent_GoldPillarVFX (0 MB new VRAM):
      - 2 nested soft Fresnel golden ovoid aura shells wrapping the chest tightly
      - 12 orbital helical golden ribbons swirling around the suspended chest & rope sling
      - 72 WPO-animated rising/orbiting golden dust motes centered on the chest
      - ZERO ground ring or floor-to-ceiling beam -> golden magic orbits purely around the high chest!
    """
    cx, cy, cz = chest_info["blender_center_m"]
    hx, hy, hz = chest_info["blender_half_ext_m"]
    # Convert to centimeters for Blender cm-unit VFX export (matching build_event_vfx_and_audio.py!)
    cx_cm, cy_cm, cz_cm = cx * 100.0, cy * 100.0, cz * 100.0
    hx_cm, hy_cm, hz_cm = hx * 100.0, hy * 100.0, hz * 100.0

    scene = bpy.context.scene
    old_scale = scene.unit_settings.scale_length
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01  # 1 Blender unit = 1 cm

    halo_mesh = bpy.data.meshes.new("SM_DungeonEvent_ShoringWinch_GoldHalo")
    halo_obj = bpy.data.objects.new("SM_DungeonEvent_ShoringWinch_GoldHalo", halo_mesh)
    scene.collection.objects.link(halo_obj)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")

    def add_ovoid_aura(rx: float, ry: float, rz: float, segs: int, rings: int, peak_i: float, color_temp: float):
        grid = []
        for ir in range(rings + 1):
            v_t = ir / float(rings)
            # Latitude phi from -pi/2 (bottom pole) to +pi/2 (top pole), avoiding degenerate zero-radius poles
            phi = -0.46 * math.pi + 0.92 * math.pi * v_t
            cphi = math.cos(phi)
            sphi = math.sin(phi)
            # Smooth polar feather so top & bottom vanish seamlessly
            polar_fade = math.sin(v_t * math.pi) ** 1.35
            alpha = max(0.0, min(1.0, peak_i * polar_fade))
            temp = max(0.0, min(1.0, color_temp * (1.0 - 0.30 * abs(sphi))))
            row = []
            for iseg in range(segs):
                ang = 2.0 * math.pi * iseg / float(segs)
                px = cx_cm + rx * cphi * math.cos(ang)
                py = cy_cm + ry * cphi * math.sin(ang)
                pz = cz_cm + rz * sphi
                v = bm.verts.new(Vector((px, py, pz)))
                row.append((v, iseg / float(segs), v_t, alpha, temp))
            grid.append(row)

        for ir in range(rings):
            for iseg in range(segs):
                jn = (iseg + 1) % segs
                v0, u0, t0, a0, k0 = grid[ir][iseg]
                v1, u1, t1, a1, k1 = grid[ir][jn]
                v2, u2, t2, a2, k2 = grid[ir + 1][jn]
                v3, u3, t3, a3, k3 = grid[ir + 1][iseg]
                u1_w = 1.0 if jn == 0 else u1
                u2_w = 1.0 if jn == 0 else u2
                f = bm.faces.new((v0, v1, v2, v3))
                for lp, (uv_p, col_p) in zip(
                    f.loops,
                    (
                        ((u0, t0), (a0, 1.0, 0.15, k0)),
                        ((u1_w, t1), (a1, 1.0, 0.15, k1)),
                        ((u2_w, t2), (a2, 1.0, 0.15, k2)),
                        ((u3, t3), (a3, 1.0, 0.15, k3)),
                    ),
                ):
                    lp[uv_layer].uv = uv_p
                    lp[col_layer] = col_p

    # 1) Outer soft golden aura cocoon wrapping the elevated suspended chest
    add_ovoid_aura(rx=hx_cm + 34.0, ry=hy_cm + 34.0, rz=hz_cm + 38.0, segs=32, rings=16, peak_i=0.42, color_temp=0.45)
    # 2) Inner bright burnished-gold hugging shell right around chest & rope cradle
    add_ovoid_aura(rx=hx_cm + 16.0, ry=hy_cm + 16.0, rz=hz_cm + 18.0, segs=28, rings=14, peak_i=0.60, color_temp=0.88)

    # 3) 12 Orbital Helical Golden Light Ribbons swirling around the suspended chest (VCB=0.45)
    base_rad = max(hx_cm, hy_cm)
    num_ribbons = 12
    rib_rings = 16
    for s in range(num_ribbons):
        base_ang = 2.0 * math.pi * s / float(num_ribbons) + (0.18 if s % 2 else -0.10)
        r_mid = base_rad + 14.0 + (s % 3) * 11.0
        half_w = 11.0 + (s % 2) * 5.0
        z_span_lo = -hz_cm - 28.0 - (s % 2) * 10.0
        z_span_hi = +hz_cm + 42.0 + (s % 3) * 14.0
        twist = (1.65 if s % 2 == 0 else -1.35)
        peak_i = 0.56 if s % 2 == 0 else 0.44

        rows = []
        for iz in range(rib_rings + 1):
            vz = iz / float(rib_rings)
            z = cz_cm + z_span_lo + (z_span_hi - z_span_lo) * vz
            ang = base_ang + twist * vz
            # Slight barrel bulge around chest equator, gently hugging inward at top/bottom
            bulge = 0.78 + 0.28 * math.sin(vz * math.pi)
            rad = r_mid * bulge
            px = cx_cm + rad * math.cos(ang)
            py = cy_cm + rad * math.sin(ang)
            # Ribbon tangent lies partly vertical + partly tangential for graceful orbital swirl
            tx = -math.sin(ang)
            ty = math.cos(ang)
            w_cur = half_w * (0.45 + 0.55 * math.sin(vz * math.pi))
            fade = (math.sin(vz * math.pi)) ** 1.35
            a_c = peak_i * fade
            temp = max(0.0, min(1.0, 0.90 - 0.42 * vz))

            vl = bm.verts.new(Vector((px - tx * w_cur, py - ty * w_cur, z - w_cur * 0.25)))
            vm = bm.verts.new(Vector((px, py, z)))
            vr = bm.verts.new(Vector((px + tx * w_cur, py + ty * w_cur, z + w_cur * 0.25)))
            rows.append(((vl, vm, vr), vz, a_c, temp))

        for iz in range(rib_rings):
            (vl0, vm0, vr0), t0, a0, k0 = rows[iz]
            (vl1, vm1, vr1), t1, a1, k1 = rows[iz + 1]
            f1 = bm.faces.new((vl0, vm0, vm1, vl1))
            for lp, uv_p, col_p in zip(
                f1.loops,
                ((0.0, t0), (0.5, t0), (0.5, t1), (0.0, t1)),
                ((0.0, 0.0, 0.45, k0), (a0, 0.0, 0.45, k0), (a1, 0.0, 0.45, k1), (0.0, 0.0, 0.45, k1)),
            ):
                lp[uv_layer].uv = uv_p
                lp[col_layer] = col_p
            f2 = bm.faces.new((vm0, vr0, vr1, vm1))
            for lp, uv_p, col_p in zip(
                f2.loops,
                ((0.5, t0), (1.0, t0), (1.0, t1), (0.5, t1)),
                ((a0, 0.0, 0.45, k0), (0.0, 0.0, 0.45, k0), (0.0, 0.0, 0.45, k1), (a1, 0.0, 0.45, k1)),
            ):
                lp[uv_layer].uv = uv_p
                lp[col_layer] = col_p

    # 4) 72 Rising & Orbiting WPO Golden Dust Motes clustered around the elevated chest (VCB=1.0)
    rng = random.Random(20261209)
    num_motes = 72
    for m in range(num_motes):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        rad = rng.uniform(base_rad * 0.72, base_rad + 46.0)
        z_off = rng.uniform(-hz_cm - 22.0, hz_cm + 36.0)
        mx = cx_cm + rad * math.cos(ang)
        my = cy_cm + rad * math.sin(ang)
        mz = cz_cm + z_off
        sz = rng.uniform(2.4, 5.2)
        phase_u = (m / float(num_motes)) + rng.uniform(0.0, 0.01)
        temp_m = rng.uniform(0.75, 1.0)
        bright_m = rng.uniform(0.72, 1.0)

        # Two crossed diamond quads per mote so visible from 360 degrees
        for rot_q in (ang, ang + math.pi * 0.5):
            qx, qy = math.cos(rot_q) * sz, math.sin(rot_q) * sz
            v0 = bm.verts.new(Vector((mx, my, mz - sz)))
            v1 = bm.verts.new(Vector((mx + qx, my + qy, mz)))
            v2 = bm.verts.new(Vector((mx, my, mz + sz)))
            v3 = bm.verts.new(Vector((mx - qx, my - qy, mz)))
            f = bm.faces.new((v0, v1, v2, v3))
            for lp in f.loops:
                lp[uv_layer].uv = (phase_u, 0.5)
                lp[col_layer] = (bright_m, 0.0, 1.0, temp_m)

    bm.to_mesh(halo_mesh)
    bm.free()
    halo_mesh.update()
    halo_mesh.calc_loop_triangles()
    halo_tris = len(halo_mesh.loop_triangles)

    # Export in cm matching SM_DungeonEvent_GoldPillar.fbx!
    bpy.ops.object.select_all(action="DESELECT")
    halo_obj.select_set(True)
    bpy.context.view_layer.objects.active = halo_obj
    bpy.ops.export_scene.fbx(
        filepath=str(HALO_FBX_PATH),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        mesh_smooth_type="FACE",
        bake_space_transform=False,
        colors_type="LINEAR",
        use_mesh_modifiers=False,
    )

    bpy.data.objects.remove(halo_obj, do_unlink=True)
    bpy.data.meshes.remove(halo_mesh, do_unlink=True)
    scene.unit_settings.scale_length = old_scale
    return {"halo_fbx": str(HALO_FBX_PATH), "halo_tris": halo_tris}


def main() -> None:
    if not GLB_PATH.exists():
        raise FileNotFoundError(f"Missing archived Meshy GLB: {GLB_PATH}")
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("No mesh objects found in GLB")

    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SM_DungeonEvent_ShoringWinch"

    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)

    bc_img = bpy.data.images.get("texture_0")
    orm_img = bpy.data.images.get("texture_0_metallic_roughness")
    nrm_img = bpy.data.images.get("normal")
    if not (bc_img and orm_img and nrm_img):
        raise RuntimeError(f"Missing expected Meshy textures: {[i.name for i in bpy.data.images]}")

    bc_size = save_blender_image_png(bc_img, TEX_DIR / "T_CAV_ShoringWinch_BC.png")
    orm_size = save_blender_image_png(orm_img, TEX_DIR / "T_CAV_ShoringWinch_ORM.png")
    nrm_size = save_blender_image_png(nrm_img, TEX_DIR / "T_CAV_ShoringWinch_N.png")

    # Rotate -90 deg around Z so raw +Y true front (chest lock hasp + winch on right) faces +X (UE Actor Forward!)
    me = obj.data
    rot_z_neg90 = mathutils.Matrix.Rotation(-math.pi * 0.5, 4, "Z")
    me.transform(rot_z_neg90)

    verts_co = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    min_v = verts_co.min(axis=0)
    max_v = verts_co.max(axis=0)
    ext = max_v - min_v
    raw_h = float(ext[2])
    scale = (TARGET_HEIGHT_M + GROUND_BURY_M) / raw_h

    cx = 0.5 * (min_v[0] + max_v[0])
    cy = 0.5 * (min_v[1] + max_v[1])
    min_z = float(min_v[2])
    mat_norm = (
        mathutils.Matrix.Translation(Vector((0.0, 0.0, -GROUND_BURY_M)))
        @ mathutils.Matrix.Scale(scale, 4)
        @ mathutils.Matrix.Translation(Vector((-cx, -cy, -min_z)))
    )
    me.transform(mat_norm)
    me.update()

    # Single clean named material slot
    mat_body = bpy.data.materials.new("M_CAV_ShoringWinch_Body")
    mat_body.use_nodes = True
    me.materials.clear()
    me.materials.append(mat_body)
    for p in me.polygons:
        p.material_index = 0

    # Measure elevated suspended chest BEFORE adding skirt (identical coords, cleaner bay)
    chest_info = measure_suspended_chest_cm(me)

    # Add seamless outward-flared limestone foundation skirt extending to Z = -12.5 cm
    skirt_info = add_limestone_ground_skirt(obj)

    # Final bounds & triangle count
    me.calc_loop_triangles()
    total_tris = len(me.loop_triangles)
    verts_co = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    fmin = verts_co.min(axis=0)
    fmax = verts_co.max(axis=0)
    fext = fmax - fmin

    # Export main hero static mesh FBX
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(FBX_PATH),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="X",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        bake_space_transform=False,
        path_mode="COPY",
        embed_textures=False,
    )

    # Export dedicated chest-orbiting golden halo VFX mesh FBX
    halo_info = build_chest_gold_halo_fbx(chest_info)

    # Quick Blender verification render (+X front 3/4 view + ground plane at Z=0 + wireframe golden sphere marker at chest!)
    bsdf_b = mat_body.node_tree.nodes.get("Principled BSDF")
    tex_node = mat_body.node_tree.nodes.new("ShaderNodeTexImage")
    tex_node.image = bc_img
    mat_body.node_tree.links.new(tex_node.outputs["Color"], bsdf_b.inputs["Base Color"])
    bsdf_b.inputs["Roughness"].default_value = 0.65

    # Add mock quarry ground plane at Z=0 to verify zero ground gap
    bpy.ops.mesh.primitive_plane_add(size=6.0, location=(0.0, 0.0, 0.0))
    gnd = bpy.context.active_object
    mg = bpy.data.materials.new("MockGround")
    mg.use_nodes = True
    mg.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.14, 0.13, 0.12, 1.0)
    mg.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
    gnd.data.materials.append(mg)

    # Add semi-transparent glowing golden marker at measured chest center to verify halo alignment
    cc = chest_info["blender_center_m"]
    he = chest_info["blender_half_ext_m"]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0, location=(cc[0], cc[1], cc[2]))
    sph = bpy.context.active_object
    sph.scale = (he[0] + 0.24, he[1] + 0.24, he[2] + 0.26)
    ms = bpy.data.materials.new("MockHalo")
    ms.use_nodes = True
    ms.blend_method = "BLEND" if hasattr(ms, "blend_method") else "HASHED"
    bs = ms.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (1.0, 0.72, 0.16, 1.0)
    bs.inputs["Emission Color"].default_value = (1.0, 0.72, 0.16, 1.0)
    bs.inputs["Emission Strength"].default_value = 2.4
    bs.inputs["Alpha"].default_value = 0.22
    sph.data.materials.append(ms)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 900
    scene.render.resolution_y = 900
    world = bpy.data.worlds.new("W")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.04, 0.045, 0.055, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.9

    ld = bpy.data.lights.new("Key", type="POINT")
    ld.energy = 600.0
    lo = bpy.data.objects.new("Key", ld)
    lo.location = (3.4, -2.2, 2.8)
    scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 45
    cam = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    # Front-right 3/4 from +X (player approach direction!)
    target = Vector((0.0, 0.0, 1.72))
    cam.location = Vector((5.1, -2.3, 1.85))
    cam.rotation_euler = (target - cam.location).normalized().to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(QA_DIR / "shoring_winch_front_and_halo_check.png")
    bpy.ops.render.render(write_still=True)

    meta = {
        "fbx": str(FBX_PATH),
        "halo_fbx": halo_info["halo_fbx"],
        "total_tris": total_tris,
        "halo_tris": halo_info["halo_tris"],
        "target_height_cm": round(TARGET_HEIGHT_M * 100.0, 1),
        "ground_bury_cm": round(-GROUND_BURY_M * 100.0, 2),
        "bounds_min_cm": [round(float(x * 100.0), 2) for x in fmin],
        "bounds_max_cm": [round(float(x * 100.0), 2) for x in fmax],
        "extent_cm": [round(float(x * 100.0), 2) for x in fext],
        "skirt": skirt_info,
        "chest": chest_info,
        "textures": {
            "bc": [str(TEX_DIR / "T_CAV_ShoringWinch_BC.png"), list(bc_size)],
            "orm": [str(TEX_DIR / "T_CAV_ShoringWinch_ORM.png"), list(orm_size)],
            "n": [str(TEX_DIR / "T_CAV_ShoringWinch_N.png"), list(nrm_size)],
        },
    }
    META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SHORING_WINCH_PREP_JSON:" + json.dumps(meta, ensure_ascii=False))


if __name__ == "__main__":
    main()
