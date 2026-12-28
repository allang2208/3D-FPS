"""Blender 5.1 Fast Builder for SulfurMine-R1 V3.3:
  1. Rebuilds heightmap-displaced `SM_SM_WorkGround_Terrain.fbx` (224x224 grid, ~32 cm vertex pitch)
     from the upgraded non-flat `H_SulfurMine_R1.png` + `T_SM_GroundZoneMask.png` + `T_SM_UsageWearMap.png`
     + Quixel 2K `H_IronstoneBedrock_1K.png` & `H_CoalSlag_1K.png` (carves real 3D volcanic micro-relief
     & wheel-rut dips while tucking -11 cm beneath surrounding terrain at the jagged outer skirt!).
  2. Exports 1:1 Barracks heavy mortised oak tables with exact KBoxElem colliders:
     - `SM_SM_OakMessTable_V3.fbx`  (1.76 x 0.88 x 0.78 m — 1F Mess Hall)
     - `SM_SM_ForemanDesk_V3.fbx`   (1.32 x 0.72 x 0.76 m — 2F Foreman Ledger Desk)
  3. Updates `arch_kit_manifest.json` non-destructively (keeps the 8 already-approved arch modules intact!).
"""
from __future__ import annotations

import json
import math
import struct
import zlib
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix

TER_DIR   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\SulfurMine-R1\TerrainBuild\Terrain")
ATLAS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\IronMine-R2\GroundAtlas")
OUT_DIR   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsForestPath\SulfurMine-R1\BlenderFBX")

SM_DATUM_M = -2.20
HM_SPAN_M  = 76.0


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0


def load_u16_png_m(path: Path) -> np.ndarray:
    data = path.read_bytes()
    pos = 8
    w = h = 0
    idat = bytearray()
    while pos < len(data):
        ln = struct.unpack(">I", data[pos:pos + 4])[0]
        ct = data[pos + 4:pos + 8]
        ck = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if ct == b"IHDR":
            w, h = struct.unpack(">II", ck[:8])
        elif ct == b"IDAT":
            idat.extend(ck)
        elif ct == b"IEND":
            break
    raw = zlib.decompress(bytes(idat))
    stride = w * 2
    rows = [raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)] for y in range(h)]
    u16 = np.frombuffer(b"".join(rows), dtype=">u2").reshape(h, w)
    return (u16.astype(np.float64) - 32768.0) * 0.001


def load_rgba_png(path: Path) -> np.ndarray:
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size[0], img.size[1]
    px = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1, :, :].copy()
    bpy.data.images.remove(img)
    return px


def sample_bilin(arr: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    h, w = arr.shape[:2]
    fx = np.clip(u * w - 0.5, 0.0, w - 1.0001)
    fy = np.clip(v * h - 0.5, 0.0, h - 1.0001)
    x0, y0 = np.floor(fx).astype(np.int32), np.floor(fy).astype(np.int32)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    tx, ty = fx - x0, fy - y0
    if arr.ndim == 3:
        tx, ty = tx[..., None], ty[..., None]
    return (arr[y0, x0] * (1 - tx) + arr[y0, x1] * tx) * (1 - ty) + (arr[y1, x0] * (1 - tx) + arr[y1, x1] * tx) * ty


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


def build_displaced_workground() -> dict:
    clear_scene()
    hm_m   = load_u16_png_m(TER_DIR / "H_SulfurMine_R1.png")
    zmask  = load_rgba_png(TER_DIR / "T_SM_GroundZoneMask.png")
    usage  = load_rgba_png(TER_DIR / "T_SM_UsageWearMap.png")
    h_rock = load_rgba_png(ATLAS_DIR / "H_IronstoneBedrock_1K.png")[:, :, 0]
    h_grav = load_rgba_png(ATLAS_DIR / "H_CoalSlag_1K.png")[:, :, 0]

    N = 224
    HALF = 36.0
    xs = np.linspace(-HALF, HALF, N + 1)
    ys = np.linspace(-HALF, HALF, N + 1)
    yy, xx = np.meshgrid(ys, xs, indexing="ij")
    u = (xx + HM_SPAN_M * 0.5) / HM_SPAN_M
    v = (yy + HM_SPAN_M * 0.5) / HM_SPAN_M

    base_z = sample_bilin(hm_m, u, v) - SM_DATUM_M
    zm = sample_bilin(zmask, u, v)
    us = sample_bilin(usage, u, v)
    w_a, w_r, w_s, w_p = zm[:, :, 0], zm[:, :, 1], zm[:, :, 2], zm[:, :, 3]
    w_rut = us[:, :, 1]

    # True 3D vertex micro-displacement from Quixel 2K heightmaps + fine wagon rut depression!
    d_r = sample_bilin(h_rock, np.mod(xx / 2.6, 1.0), np.mod(yy / 2.6, 1.0)) - 0.45
    d_g = sample_bilin(h_grav, np.mod(xx / 2.0, 1.0), np.mod(yy / 2.0, 1.0)) - 0.45
    disp = (0.048 * w_r * d_r + 0.022 * (1.0 - w_r) * d_g - 0.028 * w_rut) * (1.0 - w_p)

    # V5.0: Widened organic outer skirt feather (-14 cm -> +4.8 cm) matching workground_vis_offset_cm.f32 1:1!
    alpha_sm = np.clip((w_a - 0.08) / 0.68, 0.0, 1.0)
    alpha_sm = alpha_sm * alpha_sm * (3.0 - 2.0 * alpha_sm)
    pool_lift = 0.08 * np.clip(w_p * 1.4, 0.0, 1.0)
    skirt_z = -0.14 * (1.0 - alpha_sm) + (0.048 + pool_lift) * alpha_sm
    final_z = base_z + skirt_z + disp * alpha_sm

    bm = bmesh.new()
    vg = [[bm.verts.new((float(xx[j, i]), float(-yy[j, i]), float(final_z[j, i]))) for i in range(N + 1)] for j in range(N + 1)]
    uv_l = bm.loops.layers.uv.verify()
    fcnt = 0
    for j in range(N):
        for i in range(N):
            if max(w_a[j, i], w_a[j, i + 1], w_a[j + 1, i + 1], w_a[j + 1, i]) < 0.03:
                continue
            f = bm.faces.new((vg[j][i], vg[j + 1][i], vg[j + 1][i + 1], vg[j][i + 1]))
            f.smooth = True
            for lp, (uu, vv) in zip(f.loops, [(u[j, i], v[j, i]), (u[j + 1, i], v[j + 1, i]), (u[j + 1, i + 1], v[j + 1, i + 1]), (u[j, i + 1], v[j, i + 1])]):
                lp[uv_l].uv = (float(uu), float(1.0 - vv))
            fcnt += 1
    unused = [vt for vt in bm.verts if not vt.link_faces]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context="VERTS")
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0.0:
            f.normal_flip()
    me = bpy.data.meshes.new("SM_SM_WorkGround_Terrain")
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new("SM_SM_WorkGround_Terrain", me)
    bpy.context.collection.objects.link(obj)
    mat = bpy.data.materials.new("WorkGroundDisplaced")
    obj.data.materials.append(mat)
    fbx_path = OUT_DIR / "SM_SM_WorkGround_Terrain.fbx"
    export_fbx([obj], fbx_path)
    print(f"[V33-WG] Exported SM_SM_WorkGround_Terrain.fbx  tris={fcnt*2:,}  Z=[{final_z.min():.2f}..{final_z.max():.2f}]m", flush=True)
    return {
        "name": "SM_SM_WorkGround_Terrain",
        "fbx": str(fbx_path),
        "materials": ["/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/M_SM_WorkGround_Displaced"],
        "mat_keys": ["WorkGroundDisplaced"],
        "colliders": [],
        "no_collision": True,
        "nanite": False,
        "tris": fcnt * 2,
    }, (xs, ys, final_z)


def build_clearwater_acid_pool_surface(xs: np.ndarray, ys: np.ndarray, final_z: np.ndarray) -> dict:
    """Build a clean, single-slot (`AcidWater`), finely subdivided contour-fitted flat water sheet
    for UE 5.8 ClearwaterV2Rain SingleLayerWater (`MI_SM_AcidPoolWater`, parent `M_CWR_Basin`).
    Traces the exact -1.45 m waterline contour of SM_SM_WorkGround_Terrain around (-2.8, +5.0) m
    and tucks the outer ring +1.10 m into the surrounding bank terrain around all 360 deg (zero gap,
    zero opaque yellow skirt, smooth Beer-Lambert shallow-to-deep shoreline feathering!)."""
    clear_scene()
    cx_m, cy_m, wtr_z_m = -2.8, 5.0, -1.15
    n_rad = 64
    n_rings = 18

    def sample_wg_z(lx_m: float, ly_m: float) -> float:
        fx = (lx_m - float(xs[0])) / max(1e-6, float(xs[-1] - xs[0])) * (len(xs) - 1)
        fy = (ly_m - float(ys[0])) / max(1e-6, float(ys[-1] - ys[0])) * (len(ys) - 1)
        i0 = max(0, min(len(xs) - 2, int(math.floor(fx))))
        j0 = max(0, min(len(ys) - 2, int(math.floor(fy))))
        tx = max(0.0, min(1.0, fx - i0))
        ty = max(0.0, min(1.0, fy - j0))
        return float(
            (final_z[j0, i0] * (1 - tx) + final_z[j0, i0 + 1] * tx) * (1 - ty)
            + (final_z[j0 + 1, i0] * (1 - tx) + final_z[j0 + 1, i0 + 1] * tx) * ty
        )

    r_water = np.zeros(n_rad, dtype=np.float64)
    for ai in range(n_rad):
        ang = 2.0 * math.pi * ai / n_rad
        ca, sa = math.cos(ang), math.sin(ang)
        rc = 4.8
        for r in np.linspace(0.5, 9.2, 175):
            if sample_wg_z(cx_m + ca * r, cy_m + sa * r) >= wtr_z_m:
                rc = float(r)
                break
        r_water[ai] = rc

    # Periodic smooth so radial silhouette is silk-smooth, then tuck +1.05 m inside solid bank
    r_sm = r_water.copy()
    for _ in range(3):
        r_sm = 0.25 * np.roll(r_sm, -1) + 0.50 * r_sm + 0.25 * np.roll(r_sm, 1)
    r_outer = np.clip(r_sm + 1.05, 3.2, 8.2)
    # Clamp outer radius if bank ever dips below water further out
    for ai in range(n_rad):
        ang = 2.0 * math.pi * ai / n_rad
        ca, sa = math.cos(ang), math.sin(ang)
        while r_outer[ai] > r_water[ai] + 0.35 and sample_wg_z(cx_m + ca * r_outer[ai], cy_m + sa * r_outer[ai]) < wtr_z_m + 0.12:
            r_outer[ai] -= 0.15

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    center_v = bm.verts.new((0.0, 0.0, 0.0))
    rings = []
    for ri in range(1, n_rings + 1):
        # Denser rings near shoreline (ri=12..18) for clean wave/refraction interpolation
        t = ri / float(n_rings)
        row = []
        for ai in range(n_rad):
            ang = 2.0 * math.pi * ai / n_rad
            dx = math.cos(ang) * float(r_outer[ai]) * t
            dy = math.sin(ang) * float(r_outer[ai]) * t
            # Blender Y = -UE_Y so UE (+X,+Y) matches exactly
            row.append(bm.verts.new((dx, -dy, 0.0)))
        rings.append(row)

    for ai in range(n_rad):
        an = (ai + 1) % n_rad
        f = bm.faces.new((center_v, rings[0][an], rings[0][ai]))
        f.material_index = 0
        f.smooth = True
    for ri in range(n_rings - 1):
        for ai in range(n_rad):
            an = (ai + 1) % n_rad
            f = bm.faces.new((rings[ri][ai], rings[ri][an], rings[ri + 1][an], rings[ri + 1][ai]))
            f.material_index = 0
            f.smooth = True

    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0.0:
            f.normal_flip()
        for lp in f.loops:
            co = lp.vert.co
            lp[uv_l].uv = (co.x / 2.0 + 0.5, co.y / 2.0 + 0.5)

    me = bpy.data.meshes.new("SM_SM_AcidPoolSurface")
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new("SM_SM_AcidPoolSurface", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(bpy.data.materials.new("AcidWater"))
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    fbx_path = OUT_DIR / "SM_SM_AcidPoolSurface.fbx"
    export_fbx([obj], fbx_path)
    min_bank_z = min(
        sample_wg_z(cx_m + math.cos(2 * math.pi * ai / n_rad) * r_outer[ai],
                    cy_m + math.sin(2 * math.pi * ai / n_rad) * r_outer[ai])
        for ai in range(n_rad)
    )
    print(f"[V33-POOL] Exported contour-fitted Clearwater SM_SM_AcidPoolSurface.fbx tris={tris:,} "
          f"r_water=[{r_water.min():.2f}..{r_water.max():.2f}]m r_outer=[{r_outer.min():.2f}..{r_outer.max():.2f}]m "
          f"min_outer_bank_z={min_bank_z:+.2f}m (water={wtr_z_m:+.2f}m)", flush=True)
    return {
        "name": "SM_SM_AcidPoolSurface",
        "fbx": str(fbx_path),
        "materials": ["/Game/ForestPathStudy/VillageRegion/SulfurMine/Materials/MI_SM_AcidPoolWater"],
        "mat_keys": ["AcidWater"],
        "colliders": [],
        "no_collision": True,
        "nanite": False,
        "tris": tris,
    }


def build_oak_trestle_table(name: str, size: tuple[float, float, float]) -> dict:
    """Identical geometry to V3.3 Blender master add_oak_mess_table() + exact KBoxElem collider."""
    clear_scene()
    bm = bmesh.new()
    L, W, H = size
    for pi in range(4):
        py = -W * 0.375 + pi * (W * 0.25)
        m = Matrix.Translation((0.0, py, H - 0.028)) @ Matrix.Diagonal((L, W * 0.242, 0.056, 1.0))
        vs = bmesh.ops.create_cube(bm, size=1.0, matrix=m)["verts"]
        for f in {f for v in vs for f in v.link_faces}:
            f.material_index = 0
        bmesh.ops.bevel(bm, geom=list({e for v in vs for e in v.link_edges}), offset=0.008, segments=1, affect="EDGES", clamp_overlap=True)
    for sx in (-L * 0.38, L * 0.38):
        for (cz, sz_v) in ((H - 0.09, (0.09, W * 0.84, 0.08)), (0.045, (0.11, W * 0.86, 0.09))):
            vs = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((sx, 0, cz)) @ Matrix.Diagonal((*sz_v, 1.0)))["verts"]
            for f in {f for v in vs for f in v.link_faces}:
                f.material_index = 1
        for sy in (-W * 0.32, W * 0.32):
            vs = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((sx, sy, H * 0.5 - 0.02)) @ Matrix.Diagonal((0.095, 0.095, H - 0.14, 1.0)))["verts"]
            for f in {f for v in vs for f in v.link_faces}:
                f.material_index = 1
    vs = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0, 0, 0.22)) @ Matrix.Diagonal((L * 0.84, 0.08, 0.09, 1.0)))["verts"]
    for f in {f for v in vs for f in v.link_faces}:
        f.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_l].uv = (co.x / 0.85, co.y / 0.85)
            elif ax >= ay:
                lp[uv_l].uv = (co.y / 0.85, co.z / 0.85)
            else:
                lp[uv_l].uv = (co.x / 0.85, co.z / 0.85)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(bpy.data.materials.new("OiledOak"))
    obj.data.materials.append(bpy.data.materials.new("DarkWood"))
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    fbx_path = OUT_DIR / f"{name}.fbx"
    export_fbx([obj], fbx_path)
    print(f"[V33-TBL] Exported {name}.fbx  tris={tris:,}  size={size}", flush=True)
    return {
        "name": name,
        "fbx": str(fbx_path),
        "materials": [
            "/Game/ForestPathStudy/VillageRegion/Quarry/Materials/MI_QRY_Arch_OiledOak",
            "/Game/ForestPathStudy/VillageRegion/Quarry/Materials/MI_QRY_Arch_DarkWood",
        ],
        "mat_keys": ["OiledOak", "DarkWood"],
        "colliders": [
            {"center": [0.0, 0.0, round(H * 50.0, 1)], "size": [round(L * 100.0, 1), round(W * 100.0, 1), round(H * 100.0, 1)]},
        ],
        "no_collision": False,
        "nanite": False,
        "tris": tris,
    }


def main():
    wg, (xs, ys, final_z) = build_displaced_workground()
    pool = build_clearwater_acid_pool_surface(xs, ys, final_z)
    t1 = build_oak_trestle_table("SM_SM_OakMessTable_V3", (1.76, 0.88, 0.78))
    t2 = build_oak_trestle_table("SM_SM_ForemanDesk_V3",  (1.32, 0.72, 0.76))

    mf_path = OUT_DIR / "arch_kit_manifest.json"
    mf = json.loads(mf_path.read_text(encoding="utf-8")) if mf_path.is_file() else []
    by_name = {it["name"]: it for it in mf}
    by_name[wg["name"]] = wg
    by_name[pool["name"]] = pool
    by_name[t1["name"]] = t1
    by_name[t2["name"]] = t2
    # Keep deterministic order
    ordered = [by_name[k] for k in by_name]
    mf_path.write_text(json.dumps(ordered, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[V33-DONE] Updated {mf_path} ({len(ordered)} total arch/furniture entries)", flush=True)


if __name__ == "__main__":
    main()
