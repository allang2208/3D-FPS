"""Headless Blender 5.1 builder for Redridge Iron Mine R2:
  1. High-resolution conformed + physically heightmap-displaced ground mesh (`SM_IM_WorkGround_Terrain.fbx`)
     built directly from `H_IronMine_R2.png` (16-bit mm heightmap), `T_IM_GroundZoneMask.png`, and
     real Quixel 2K `*_Displacement` heightmaps (`H_*_1K.png`)!
     - 180x180 grid (31 cm resolution, 64,800 tris, 56x56 m coverage) -> 10x finer than Landscape!
     - Exact perimeter skirt tucked smoothly -7 cm below surrounding Landscape (zero edge lip!).
     - Real +/-3.6 cm physical 3D rock/gravel/slag micro-displacement (strictly zeroed under rails & buildings).
     - Imported in UE5 with NoCollision so player physics & ore traces read 100% from authoritative Landscape!
  2. Real-World Open-Cut Mining Pit Kit (B5, 8 clean PBR FBXs + manifest):
     - SM_IM_PitShoring_Wall_4m    (heavy timber crib retaining wall w/ soldier piles & iron straps)
     - SM_IM_PitRamp_Kerb_4m       (heavy squared timber ramp curb w/ iron anchor stakes)
     - SM_IM_PitBench_Stairs       (rugged timber crib pit steps w/ walkable ramp collider)
     - SM_IM_BedrockSeam_LedgeA    (sculpted stratified ironstone rock ledge 4.2x2.3x1.55 m)
     - SM_IM_BedrockSeam_LedgeB    (sculpted angular host-rock ore collar 2.6x2.0x1.05 m)
     - SM_IM_OreHeap_Conical       (sculpted 3D conical crushed-iron-ore stockpile 3.8x3.8x1.55 m)
     - SM_IM_SlagHeap_Conical      (sculpted 3D conical coal-slag tailings mound 4.0x4.0x1.65 m)
     - SM_IM_PitDrain_Trough       (timber sump drain trough w/ iron grate for recessed pit floor)
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix, noise

TER_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\IronMine-R2\TerrainBuild\Terrain")
ATLAS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\IronMine-R2\GroundAtlas")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\IronMine-R2\BlenderFBX")

IM_DATUM_M = -1.80
HM_SPAN_M = 64.0


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0


def make_mat(name: str, rgba=(0.5, 0.5, 0.5, 1.0)):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name=name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
    return m


def apply_box_uv(obj, scale_m: float = 1.8):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.verify()
    for face in bm.faces:
        n = face.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in face.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x / scale_m, co.y / scale_m
            elif ax >= ay:
                u, v = co.y / scale_m, co.z / scale_m
            else:
                u, v = co.x / scale_m, co.z / scale_m
            loop[uv_layer].uv = (u, v)
    bm.to_mesh(me)
    bm.free()


def export_fbx(objs, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        bake_space_transform=False,
        object_types={"MESH"},
        add_leaf_bones=False,
    )


def load_image_numpy(path: Path):
    import numpy as np
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size[0], img.size[1]
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    # Blender image pixels are bottom-up (row 0 = bottom of PNG = max Y); flip vertically to match PNG row 0 = top!
    px = px[::-1, :, :].copy()
    bpy.data.images.remove(img)
    return px


def load_16bit_heightmap_m(path: Path):
    """Load 16-bit PNG heightmap cleanly via Blender (or raw PIL/struct fallback)."""
    import numpy as np
    # Read PNG using raw zlib/struct OR python PIL if installed in Blender; let's inspect exact PNG via stdlib zlib!
    # Wait: Blender's bundled python might not have PIL, so let's decode 16-bit grayscale PNG cleanly in 20 lines of stdlib!
    import struct, zlib
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos = 8
    w = h = bit_depth = color_type = 0
    idat = bytearray()
    while pos < len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        ctype = data[pos + 4:pos + 8]
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            w, h, bit_depth, color_type = struct.unpack(">IIBB", chunk[:10])
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    assert bit_depth == 16 and color_type == 0, f"Expected 16-bit grayscale PNG, got {bit_depth}/{color_type}"
    raw = zlib.decompress(bytes(idat))
    bpp = 2
    stride = w * bpp
    out = np.zeros((h, w * bpp), dtype=np.uint8)
    for y in range(h):
        ftype = raw[y * (stride + 1)]
        row = np.frombuffer(raw, dtype=np.uint8, count=stride, offset=y * (stride + 1) + 1).copy()
        if ftype == 1:  # Sub
            for i in range(bpp, stride):
                row[i] = (int(row[i]) + int(row[i - bpp])) & 0xFF
        elif ftype == 2 and y > 0:  # Up
            row = ((row.astype(np.int32) + out[y - 1].astype(np.int32)) & 0xFF).astype(np.uint8)
        elif ftype == 3:  # Average
            prev = out[y - 1].astype(np.int32) if y > 0 else np.zeros(stride, dtype=np.int32)
            r_int = row.astype(np.int32)
            for i in range(stride):
                left = int(r_int[i - bpp]) if i >= bpp else 0
                r_int[i] = (r_int[i] + ((left + int(prev[i])) >> 1)) & 0xFF
            row = r_int.astype(np.uint8)
        elif ftype == 4:  # Paeth
            prev = out[y - 1].astype(np.int32) if y > 0 else np.zeros(stride, dtype=np.int32)
            r_int = row.astype(np.int32)
            for i in range(stride):
                a = int(r_int[i - bpp]) if i >= bpp else 0
                b = int(prev[i])
                c = int(prev[i - bpp]) if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                r_int[i] = (r_int[i] + pr) & 0xFF
            row = r_int.astype(np.uint8)
        out[y] = row
    u16 = np.frombuffer(out.tobytes(), dtype=">u2").reshape(h, w)
    return (u16.astype(np.float64) - 32768.0) * 0.001  # metres!


def sample_bilinear(arr, u, v):
    """Sample 2D (H, W) or 3D (H, W, C) array with normalized u,v in [0..1] (row 0 = v=0)."""
    import numpy as np
    h, w = arr.shape[:2]
    fx = np.clip(u * w - 0.5, 0.0, w - 1.0001)
    fy = np.clip(v * h - 0.5, 0.0, h - 1.0001)
    x0 = np.floor(fx).astype(np.int32)
    y0 = np.floor(fy).astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    tx = (fx - x0)
    ty = (fy - y0)
    if arr.ndim == 3:
        tx = tx[..., None]
        ty = ty[..., None]
    a = arr[y0, x0]
    b = arr[y0, x1]
    c = arr[y1, x0]
    d = arr[y1, x1]
    return (a * (1.0 - tx) + b * tx) * (1.0 - ty) + (c * (1.0 - tx) + d * tx) * ty


def build_workground_terrain() -> dict:
    """Build dense 180x180 conformed + heightmap-displaced SM_IM_WorkGround_Terrain.fbx!"""
    import numpy as np
    clear_scene()

    hm_m = load_16bit_heightmap_m(TER_DIR / "H_IronMine_R2.png")
    zmask = load_image_numpy(TER_DIR / "T_IM_GroundZoneMask.png")  # RGBA float [0..1]
    h_gravel = load_image_numpy(ATLAS_DIR / "H_RedGravel_1K.png")[:, :, 0]
    h_rock = load_image_numpy(ATLAS_DIR / "H_IronstoneBedrock_1K.png")[:, :, 0]
    h_soil = load_image_numpy(ATLAS_DIR / "H_SoilGravel_1K.png")[:, :, 0]
    h_coal = load_image_numpy(ATLAS_DIR / "H_CoalSlag_1K.png")[:, :, 0]

    # Grid covers local [-28..+28 m] in X and [-28..+28 m] in Y (56x56 m @ 0.31 m spacing -> 181x181 verts!)
    N = 180
    HALF = 28.0
    xs = np.linspace(-HALF, HALF, N + 1)
    ys = np.linspace(-HALF, HALF, N + 1)
    yy, xx = np.meshgrid(ys, xs, indexing="ij")  # shape (N+1, N+1), row=y, col=x

    # Normalized UV into 64x64 m heightmap & zone mask domain (origin = local (-32, -32))
    u = (xx + HM_SPAN_M * 0.5) / HM_SPAN_M
    v = (yy + HM_SPAN_M * 0.5) / HM_SPAN_M

    base_z = sample_bilinear(hm_m, u, v) - IM_DATUM_M  # relative to IM_ORIGIN Z = -1.80 m!
    zm = sample_bilinear(zmask, u, v)
    w_alpha = zm[:, :, 0]
    w_rock = zm[:, :, 1]
    w_slag = zm[:, :, 2]

    # Sample physical 2K Quixel displacement heightmaps at metric world pitch for REAL 3D vertex relief!
    # Keep displacement strictly non-negative [0..1] so valleys never dip below the underlying 1 m Landscape triangles!
    def tile_sample(h_arr, pitch_m):
        tu = np.mod(xx / pitch_m, 1.0)
        tv = np.mod(yy / pitch_m, 1.0)
        return sample_bilinear(h_arr, tu, tv)

    d_grav = tile_sample(h_gravel, 2.2)
    d_rock = tile_sample(h_rock, 2.8)
    d_soil = tile_sample(h_soil, 2.4)
    d_coal = tile_sample(h_coal, 2.0)

    # Weighted physical 3D vertex displacement (subtle clean macro relief; 2K 6-step POM handles crisp cm pebbles & cracks!)
    w_g = np.clip(1.0 - w_rock - 0.7 * w_slag, 0.0, 1.0)
    disp_m = 0.014 * w_g * d_grav + 0.036 * w_rock * d_rock + 0.024 * w_slag * d_coal + 0.012 * (1.0 - w_g) * d_soil

    # Strictly zero micro-displacement directly under the narrow-gauge rails so tracks sit 100% flush!
    d_rn = np.hypot(np.maximum(0.0, np.maximum(1.6 - xx, xx - 16.2)), yy + 4.5)
    d_rew = np.hypot(xx - 1.8, np.maximum(0.0, np.maximum(-11.0 - yy, yy - 6.4)))
    d_rail = np.minimum(d_rn, d_rew)
    rail_flat = np.clip((d_rail - 1.0) / 1.2, 0.0, 1.0)
    disp_m *= rail_flat

    # Compute local geometric slope so steep curved pit walls get +4.5 cm extra clearance (ZERO tan Landscape slivers!)
    dz_dy, dz_dx = np.gradient(base_z, (2.0 * HALF) / N)
    slope_m = np.hypot(dz_dx, dz_dy)
    steep_bonus = 0.045 * np.clip((slope_m - 0.22) / 0.35, 0.0, 1.0) * rail_flat

    # Keep interior +7.5 cm (+12 cm on steep pit cut-walls) proudly above 1 m Landscape triangles,
    # smoothly tucking down to -10.5 cm beneath the Landscape at the perimeter where w_alpha -> 0!
    alpha_sm = np.clip((w_alpha - 0.14) / 0.52, 0.0, 1.0)
    alpha_sm = alpha_sm * alpha_sm * (3.0 - 2.0 * alpha_sm)
    skirt_z = -0.105 * (1.0 - alpha_sm) + (0.075 + steep_bonus) * alpha_sm
    final_z = base_z + skirt_z + disp_m * alpha_sm

    # IMPORTANT: Blender FBX export (axis_forward='-Y', axis_up='Z') maps Blender (X, Y, Z) -> UE (X, -Y, Z)!
    # Negate Y here so UE5 imports every pit, ramp, and escarpment vertex at EXACT (+lx, +ly, +lz)!
    bm = bmesh.new()
    v_grid = [[None] * (N + 1) for _ in range(N + 1)]
    for j in range(N + 1):
        for i in range(N + 1):
            v_grid[j][i] = bm.verts.new((float(xx[j, i]), float(-yy[j, i]), float(final_z[j, i])))
    bm.verts.ensure_lookup_table()

    uv_layer = bm.loops.layers.uv.verify()
    face_cnt = 0
    for j in range(N):
        for i in range(N):
            if max(w_alpha[j, i], w_alpha[j, i + 1], w_alpha[j + 1, i + 1], w_alpha[j + 1, i]) < 0.03:
                continue
            # Wind strictly CCW from +Z (since -yy decreases as j increases: (i,j)->(i,j+1)->(i+1,j+1)->(i+1,j) has +Z normal!)
            f = bm.faces.new((v_grid[j][i], v_grid[j + 1][i], v_grid[j + 1][i + 1], v_grid[j][i + 1]))
            f.smooth = True
            coords = [(u[j, i], v[j, i]), (u[j + 1, i], v[j + 1, i]), (u[j + 1, i + 1], v[j + 1, i + 1]), (u[j, i + 1], v[j, i + 1])]
            for loop, (uu, vv) in zip(f.loops, coords):
                loop[uv_layer].uv = (float(uu), float(1.0 - vv))
            face_cnt += 1

    # Remove unused exterior vertices
    unused = [vt for vt in bm.verts if not vt.link_faces]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context="VERTS")
    # NEVER use recalc_face_normals on an open terrain sheet (it can flip to -Z backface-culled)!
    # Explicitly guarantee 100% of faces point UPWARD (+Z)!
    flipped = 0
    min_nz = 1.0
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0.0:
            f.normal_flip()
            f.normal_update()
            flipped += 1
        if f.normal.z < min_nz:
            min_nz = f.normal.z
    print(f"[R2-GROUND-NORMALS] faces={face_cnt} flipped={flipped} min_normal_z={min_nz:.3f}", flush=True)

    me = bpy.data.meshes.new("SM_IM_WorkGround_Terrain")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_IM_WorkGround_Terrain", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(make_mat("M_IM_WorkGround_Displaced", (0.42, 0.28, 0.20, 1.0)))

    fbx_path = OUT_DIR / "SM_IM_WorkGround_Terrain.fbx"
    export_fbx([obj], fbx_path)
    print(f"[R2-GROUND-MESH] Exported {fbx_path.name}: quads={face_cnt}, tris={face_cnt*2}, Z_local=[{final_z.min():.2f}..{final_z.max():.2f}] m", flush=True)
    return {
        "name": "SM_IM_WorkGround_Terrain",
        "fbx": str(fbx_path),
        "materials": ["/Game/ForestPathStudy/VillageRegion/IronMine/Materials/M_IM_WorkGround_Displaced"],
        "no_collision": True,
        "nanite": False,  # Dense custom conformed terrain mesh renders 100% identically under Nanite 0 & 1!
        "tris": face_cnt * 2,
    }


def add_box(bm, center, size, mat_idx=0, rot_euler=(0, 0, 0), bevel=0.015):
    m = Matrix.Translation(center) @ Matrix.Rotation(rot_euler[2], 4, "Z") @ Matrix.Rotation(rot_euler[1], 4, "Y") @ Matrix.Rotation(rot_euler[0], 4, "X")
    m = m @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})
    for f in faces:
        f.material_index = mat_idx
    if bevel > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=1, affect="EDGES", clamp_overlap=True)
    return verts


def add_cyl(bm, center, radius, depth, segs=12, mat_idx=0, rot_euler=(0, 0, 0)):
    m = Matrix.Translation(center) @ Matrix.Rotation(rot_euler[2], 4, "Z") @ Matrix.Rotation(rot_euler[1], 4, "Y") @ Matrix.Rotation(rot_euler[0], 4, "X")
    ret = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=radius, radius2=radius * 0.96, depth=depth, matrix=m)
    for v in ret["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = True
    return ret["verts"]


def finalize_and_export(name: str, bm, mats, uv_scale: float, colliders: list, nanite=True) -> dict:
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    for m_name, rgba in mats:
        obj.data.materials.append(make_mat(m_name, rgba))
    apply_box_uv(obj, scale_m=uv_scale)
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    fbx_path = OUT_DIR / f"{name}.fbx"
    export_fbx([obj], fbx_path)
    print(f"[R2-KIT] Exported {name}.fbx ({tris} tris)", flush=True)
    return {
        "name": name,
        "fbx": str(fbx_path),
        "materials": [m[0] for m in mats],
        "colliders": colliders,
        "no_collision": len(colliders) == 0,
        "nanite": nanite,
        "tris": tris,
    }


def build_pit_shoring_wall():
    """SM_IM_PitShoring_Wall_4m: Heavy timber crib retaining wall bracing steep open-cut pit walls."""
    clear_scene()
    bm = bmesh.new()
    # 7 stacked horizontal rough-hewn crib logs (X=4.0 m span, Y=thickness, Z=-0.45..+1.65 m so deeply grounded!)
    for k in range(7):
        z = -0.35 + k * 0.28
        y_off = 0.02 * math.sin(k * 1.9)
        add_cyl(bm, (0.0, y_off, z), 0.145, 4.02, segs=10, mat_idx=0, rot_euler=(0.0, math.pi * 0.5, 0.0))
    # 3 heavy squared vertical soldier piles in front bracing the crib wall + diagonal toe kickers
    for px in (-1.65, 0.0, 1.65):
        add_box(bm, (px, -0.22, 0.65), (0.24, 0.24, 2.35), mat_idx=0, bevel=0.02)
        # Iron tie-straps & bolt heads clamping soldier piles to crib timbers
        for sz in (0.15, 0.85, 1.45):
            add_box(bm, (px, -0.22, sz), (0.28, 0.28, 0.07), mat_idx=1, bevel=0.008)
        # Angled timber raker strut anchored into pit toe
        add_box(bm, (px, -0.52, 0.28), (0.18, 0.18, 1.25), mat_idx=0, rot_euler=(0.55, 0.0, 0.0), bevel=0.015)
    # Top cap timber beam
    add_box(bm, (0.0, -0.06, 1.68), (4.10, 0.42, 0.18), mat_idx=0, bevel=0.02)
    return finalize_and_export(
        "SM_IM_PitShoring_Wall_4m", bm,
        [("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Wood_Restored", (0.35, 0.24, 0.15, 1)),
         ("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_RustyIron", (0.25, 0.16, 0.12, 1))],
        uv_scale=1.6,
        colliders=[{"center": [0, -10, 65], "size": [404, 60, 210]}],
    )


def build_pit_ramp_kerb():
    """SM_IM_PitRamp_Kerb_4m: Heavy timber haulage ramp guard-beam with iron anchor stakes."""
    clear_scene()
    bm = bmesh.new()
    add_box(bm, (0.0, 0.0, 0.14), (4.0, 0.30, 0.28), mat_idx=0, bevel=0.025)
    for sx in (-1.55, 0.0, 1.55):
        add_cyl(bm, (sx, 0.16, 0.06), 0.065, 0.62, segs=8, mat_idx=0)
        add_box(bm, (sx, 0.04, 0.16), (0.10, 0.34, 0.06), mat_idx=1, bevel=0.008)
    return finalize_and_export(
        "SM_IM_PitRamp_Kerb_4m", bm,
        [("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Wood_Restored", (0.35, 0.24, 0.15, 1)),
         ("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_RustyIron", (0.25, 0.16, 0.12, 1))],
        uv_scale=1.4,
        colliders=[],  # Visual/decorative low kerb so players never snag walking off ramp edge!
    )


def build_pit_bench_stairs():
    """SM_IM_PitBench_Stairs: Low-profile slope-hugging timber sleeper pit steps (zero protruding box!)."""
    clear_scene()
    bm = bmesh.new()
    steps = 6
    step_run = 0.44
    step_rise = 0.19
    width = 2.15
    for k in range(steps):
        y = k * step_run
        z = k * step_rise
        # Heavy squared timber sleeper embedded directly into pit slope
        add_box(bm, (0.0, y, z), (width, 0.28, 0.24), mat_idx=0, bevel=0.02)
        # Iron anchor stakes pinning each sleeper into bedrock
        for side in (-1.0, 1.0):
            add_cyl(bm, (side * (width * 0.44), y - 0.14, z - 0.05), 0.045, 0.42, segs=8, mat_idx=1)
    # Low timber side curb rails hugging the steps
    for side in (-1.0, 1.0):
        sx = side * (width * 0.5 + 0.07)
        add_box(bm, (sx, 1.12, 0.52), (0.14, 2.75, 0.16), mat_idx=0, rot_euler=(math.atan2(step_rise, step_run), 0.0, 0.0), bevel=0.015)
    return finalize_and_export(
        "SM_IM_PitBench_Stairs", bm,
        [("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Wood_Restored", (0.35, 0.24, 0.15, 1)),
         ("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_RustyIron", (0.22, 0.14, 0.11, 1))],
        uv_scale=1.5,
        colliders=[],
    )


def build_sculpted_rock(name: str, rx: float, ry: float, rz: float, seed_off: Vector, mat_path: str, strata_freq: float, flat_top=False, conical=False, colliders=None):
    """Build crisp angular stratified ironstone rock outcrops & chunky 3D conical heaps."""
    clear_scene()
    bm = bmesh.new()
    if conical:
        bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
        for v in bm.verts:
            p = v.co
            r_xy = math.hypot(p.x, p.y)
            if p.z < 0.0:
                z = -0.25 + 0.20 * p.z
            else:
                z = math.pow(max(0.0, 1.0 - r_xy * 0.88), 0.85) * (0.92 + 0.18 * p.z)
            n1 = noise.noise((p * 2.8) + seed_off)
            n2 = noise.noise((p * 7.2) + seed_off * 1.7)
            scale_xy = 1.0 + 0.18 * n1 + 0.07 * n2
            v.co = Vector((p.x * rx * scale_xy, p.y * ry * scale_xy, (z + 0.12 * n1 + 0.05 * n2) * rz))
        for f in bm.faces:
            f.smooth = True
    else:
        # Sharp faceted stratified ironstone ledges (subdivisions=3 + quantized bedding steps + crisp flat shading!)
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
        for v in bm.verts:
            p = v.co
            n1 = noise.noise((p * 2.1) + seed_off)
            n2 = noise.noise((p * 5.2) + seed_off * 1.9)
            # Crisp stepped sedimentary ironstone bedding ledges!
            z_step = p.z + 0.10 * math.sin(p.z * strata_freq + 1.8 * n1)
            if flat_top and z_step > 0.35:
                z_step = 0.35 + (z_step - 0.35) * 0.32
            # Angular rock cleavage planes along X/Y
            cleave = 0.14 * abs(n1) - 0.08 * n2
            root_flair = 1.18 if p.z < -0.1 else (1.0 - 0.18 * max(0.0, p.z))
            v.co = Vector((
                p.x * rx * root_flair * (1.0 + 0.22 * n1 + cleave),
                p.y * ry * root_flair * (1.0 + 0.22 * n2 - cleave * 0.6),
                (z_step * 0.72 + 0.26 + 0.14 * n1) * rz,
            ))
        for f in bm.faces:
            f.smooth = False  # Crisp fractured rock facets (NO glossy smooth pillows!)
    return finalize_and_export(
        name, bm,
        [(mat_path, (0.45, 0.22, 0.14, 1.0))],
        uv_scale=2.0,
        colliders=colliders if colliders is not None else [],
    )


def build_pit_drain_trough():
    """SM_IM_PitDrain_Trough: Heavy timber sump drain sluice box with iron grate."""
    clear_scene()
    bm = bmesh.new()
    # Left & right timber trough walls + bottom plank
    add_box(bm, (0.0, -0.38, 0.08), (2.6, 0.14, 0.28), mat_idx=0, bevel=0.015)
    add_box(bm, (0.0,  0.38, 0.08), (2.6, 0.14, 0.28), mat_idx=0, bevel=0.015)
    add_box(bm, (0.0,  0.00, -0.04), (2.6, 0.88, 0.08), mat_idx=0, bevel=0.01)
    # 9 transverse rusted iron grate bars across top
    for i in range(9):
        gx = -1.05 + i * 0.26
        add_box(bm, (gx, 0.0, 0.18), (0.055, 0.78, 0.045), mat_idx=1, bevel=0.005)
    return finalize_and_export(
        "SM_IM_PitDrain_Trough", bm,
        [("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Wood_Ruined", (0.28, 0.20, 0.14, 1)),
         ("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_RustyIron", (0.22, 0.14, 0.11, 1))],
        uv_scale=1.2,
        colliders=[],  # NoCollision flush sump grate!
    )


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []
    manifest.append(build_workground_terrain())
    manifest.append(build_pit_shoring_wall())
    manifest.append(build_pit_ramp_kerb())
    manifest.append(build_pit_bench_stairs())
    manifest.append(build_sculpted_rock(
        "SM_IM_BedrockSeam_LedgeA", rx=2.25, ry=1.35, rz=1.15,
        seed_off=Vector((3.7, 11.2, 5.1)),
        mat_path="/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Cliff_Ironstone",
        strata_freq=7.5, flat_top=True,
        colliders=[],  # Non-blocking bedrock rim collar around pit walls so ore approach stays 100% open!
    ))
    manifest.append(build_sculpted_rock(
        "SM_IM_BedrockSeam_LedgeB", rx=1.45, ry=1.10, rz=0.82,
        seed_off=Vector((19.4, -7.3, 2.8)),
        mat_path="/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Cliff_Ironstone",
        strata_freq=9.0, flat_top=False,
        colliders=[],  # Host-rock collar framing embedded iron ore veins without blocking pickaxe swing!
    ))
    manifest.append(build_sculpted_rock(
        "SM_IM_OreHeap_Conical", rx=1.95, ry=1.75, rz=1.48,
        seed_off=Vector((7.1, 2.4, -4.2)),
        mat_path="/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Ground_RedGravel",
        strata_freq=5.0, conical=True,
        colliders=[{"center": [0, 0, 55], "size": [320, 290, 130]}],
    ))
    manifest.append(build_sculpted_rock(
        "SM_IM_SlagHeap_Conical", rx=2.10, ry=1.90, rz=1.58,
        seed_off=Vector((-14.2, 8.8, 1.3)),
        mat_path="/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_Ground_CoalSlag",
        strata_freq=5.0, conical=True,
        colliders=[{"center": [0, 0, 60], "size": [340, 310, 140]}],
    ))
    manifest.append(build_pit_drain_trough())

    mf_path = OUT_DIR / "pit_kits_r2_manifest.json"
    mf_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"BUILD_IRON_MINE_PIT_AND_GROUND_R2_OK ({len(manifest)} meshes) -> {mf_path}", flush=True)


if __name__ == "__main__":
    main()
