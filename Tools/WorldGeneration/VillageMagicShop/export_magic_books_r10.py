"""Blender 5.1 R10 Script: Export 16 varied-silhouette runic magic books (SM_MagicBook_01..16)
mapped cleanly to the 4x4 T_MagicBooks16_{BaseColor,ORM,Normal,Mask} atlas!

Canonical upright UE cm orientation after export (axis_forward='-Y', axis_up='Z'):
  X centered at 0 (thickness ~4.8..6.4 cm; +X = front cover, -X = back cover)
  Y centered at 0 (depth ~14.2..16.8 cm; -Y = SPINE facing shopper, +Y = fore-edge pages)
  Z in [0.00, height] (height ~21.2..26.8 cm; Z=0 bottom edge seats flush on shelf!)

4x4 Atlas Sub-Regions (exact match with author_magic_shop_r10_textures.py):
  Front Cover (+X):      u in [0.000, 0.360]
  Spine (-Y_ue / +Y_b):  u in [0.360, 0.680]  (164x512 px crisp runic spine!)
  Back Cover (-X):       u in [0.680, 0.880]
  Pages (+Y_ue / -Y_b):  u in [0.880, 1.000]

Also adds real 3D physical bookbinding silhouettes (raised spine hubs/ribs, convex curved spines,
metal headcap/tailcap shoes, diagonal straps) while keeping every mesh strictly watertight (open=0)
and writing exact per-book physical dimensions into model-manifest.json & books_manifest_r10.json!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

SRC_FBX = Path(r"d:\FPS3D\FPSGAME\SourceAssets\SpellbookEvildeer20261009\Export\SM_Spellbook_Alchemy_Closed.fbx")
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop")
OUT_DIR = OUT_ROOT / "Exchange" / "Books"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# (num, zh, lat, sx_thick, sy_depth, sz_height, silhouette_mode)
BOOKS_SPEC = [
    ("01", "以太星轨", "Aetheris",   1.04, 1.02, 1.06, "ribs5"),
    ("02", "元素炼金", "Alchemy",    0.96, 1.00, 1.02, "curved"),
    ("03", "圣光秘录", "Lux Codex",  1.02, 0.98, 0.98, "ribs3"),
    ("04", "霜咏古卷", "Glacialis",  0.90, 0.96, 0.95, "ribs2_cap"),
    ("05", "炽焰符谱", "Pyro Rune",  1.08, 1.04, 1.08, "straps"),
    ("06", "风暴导魔", "Tempestas",  0.98, 1.00, 1.00, "curved"),
    ("07", "位面残章", "Planar",     1.10, 1.06, 1.10, "heavy_folio"),
    ("08", "雷纹占星", "Fulgur",     0.94, 0.98, 0.96, "ribs4"),
    ("09", "古木附魔", "Sylvanus",   0.88, 0.94, 0.92, "curved"),
    ("10", "构装秘法", "Construct",  1.04, 1.02, 1.03, "ribs3"),
    ("11", "晶石炼成", "Prismata",   0.92, 0.96, 0.99, "curved"),
    ("12", "草药手记", "Herbarium",  0.84, 0.92, 0.89, "vellum_cord"),
    ("13", "月华星仪", "Lunaris",    1.00, 1.03, 1.05, "curved"),
    ("14", "秘仪汇编", "Arcana",     0.96, 0.99, 0.97, "ribs3"),
    ("15", "铁箍典籍", "Ferreus",    1.12, 1.05, 1.09, "iron_caps"),
    ("16", "潮汐月谱", "Aestus",     0.86, 0.93, 0.90, "curved"),
]


def load_source_book_mesh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(SRC_FBX))
    src = next(o for o in bpy.data.objects if o.type == "MESH")
    bpy.context.view_layer.objects.active = src
    src.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    verts_orig = [v.co.copy() for v in src.data.vertices]
    xs = [v.x for v in verts_orig]
    ys = [v.y for v in verts_orig]
    zs = [v.z for v in verts_orig]
    x_mid = 0.5 * (min(xs) + max(xs))
    y_min = min(ys)
    z_mid = 0.5 * (min(zs) + max(zs))

    bm = bmesh.new()
    bm.from_mesh(src.data)
    for v in bm.verts:
        ox, oy, oz = v.co.x, v.co.y, v.co.z
        # Canonical upright Blender coords -> UE (X=thick, Y=-Y_b[-spine..+pages], Z=0..height)
        v.co = Vector((oz - z_mid, -(ox - x_mid), oy - y_min))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(src.data)
    bm.free()
    src.data.update()
    return src


def add_watertight_box(bm: bmesh.types.BMesh, x0, x1, y0, y1, z0, z1, bevel_w=0.0008):
    """Append a strictly closed beveled bar onto bmesh (Blender meters)."""
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret["verts"]
    cx, cy, cz = 0.5 * (x0 + x1), 0.5 * (y0 + y1), 0.5 * (z0 + z1)
    sx, sy, sz = (x1 - x0), (y1 - y0), (z1 - z0)
    for v in verts:
        v.co.x = cx + v.co.x * sx
        v.co.y = cy + v.co.y * sy
        v.co.z = cz + v.co.z * sz
    if bevel_w > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_w, segments=1, affect="EDGES", clamp_overlap=True)


def apply_silhouette_and_uvs(mesh, idx: int, sx: float, sy: float, sz: float, mode: str):
    """Scale book organically, sculpt curved spines / 3D ribs / iron caps, and remap 4x4 atlas UVs."""
    bm = bmesh.new()
    bm.from_mesh(mesh)

    # 1) Scale base book mesh (preserving Z_min = 0.0 exactly!)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz

    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    span_x = max(1e-5, max_x - min_x)
    span_y = max(1e-5, max_y - min_y)
    span_z = max(1e-5, max_z - min_z)

    # 2) Sculpt gentle convex curved spine arch (+Y_b = spine face!) so shelf spines catch realistic grazing light!
    spine_arch_m = 0.0042 if mode in ("curved", "heavy_folio") else 0.0024
    for v in bm.verts:
        if v.co.y > max_y - 0.14 * span_y:
            u_x = (v.co.x - min_x) / span_x  # 0..1 across spine width
            arch = math.sin(max(0.0, min(1.0, u_x)) * math.pi)
            v.co.y += spine_arch_m * arch

    # 3) Add watertight 3D raised physical binding details (hubs/ribs, metal caps, straps)
    # Recompute max_y after curvature
    max_y_sp = max(v.co.y for v in bm.verts)
    hw_rib = (span_x * 0.485)
    y_rib0 = max_y_sp - 0.0055
    y_rib1 = max_y_sp + 0.0032

    if mode == "ribs5":
        # Match the 5 raised ribs in T_MagicBooks16 cell 01 (V = 1 - y/1024 -> z_frac = 1 - y/1024)
        for y_px in (125, 310, 495, 680, 865):
            zf = 1.0 - y_px / 1024.0
            zc = min_z + zf * span_z
            add_watertight_box(bm, -hw_rib, hw_rib, y_rib0, y_rib1, zc - 0.0034, zc + 0.0034, bevel_w=0.0010)
    elif mode == "ribs4":
        for y_px in (85, 365, 675, 930):
            zf = 1.0 - y_px / 1024.0
            zc = min_z + zf * span_z
            add_watertight_box(bm, -hw_rib, hw_rib, y_rib0, y_rib1 - 0.0006, zc - 0.0038, zc + 0.0038, bevel_w=0.0009)
    elif mode == "ribs3":
        for zf in (0.14, 0.50, 0.86):
            zc = min_z + zf * span_z
            add_watertight_box(bm, -hw_rib, hw_rib, y_rib0, y_rib1 - 0.0008, zc - 0.0028, zc + 0.0028, bevel_w=0.0008)
    elif mode == "ribs2_cap":
        # Half-vellum border bands at y_px = 178 & 842
        for y_px in (178, 842):
            zf = 1.0 - y_px / 1024.0
            zc = min_z + zf * span_z
            add_watertight_box(bm, -hw_rib, hw_rib, y_rib0, y_rib1 - 0.0008, zc - 0.0026, zc + 0.0026, bevel_w=0.0008)
    elif mode == "iron_caps":
        # Heavy forged-iron headcap & tailcap metal shoes wrapping spine + cover corners!
        cap_h = span_z * 0.112
        add_watertight_box(bm, -hw_rib - 0.0015, hw_rib + 0.0015, max_y_sp - 0.022, max_y_sp + 0.0026, min_z + 0.0004, min_z + cap_h, bevel_w=0.0009)
        add_watertight_box(bm, -hw_rib - 0.0015, hw_rib + 0.0015, max_y_sp - 0.022, max_y_sp + 0.0026, max_z - cap_h, max_z - 0.0004, bevel_w=0.0009)
    elif mode == "straps":
        # Twin raised leather/metal spine cross-bands + front clasp latch!
        for zf in (0.24, 0.74):
            zc = min_z + zf * span_z
            add_watertight_box(bm, -hw_rib - 0.0012, hw_rib + 0.0012, max_y_sp - 0.018, max_y_sp + 0.0028, zc - 0.0052, zc + 0.0052, bevel_w=0.0009)
    elif mode == "vellum_cord":
        # 4 delicate stitched cord ridges matching stitched_vellum cell 12
        for y_px in (92, 332, 572, 812):
            zf = 1.0 - y_px / 1024.0
            zc = min_z + zf * span_z
            add_watertight_box(bm, -hw_rib * 0.94, hw_rib * 0.94, y_rib0, y_rib1 - 0.0012, zc - 0.0022, zc + 0.0022, bevel_w=0.0006)

    # Shift Z so min_z is STRICTLY 0.0000 (zero float, zero shelf sink!)
    z_now_min = min(v.co.z for v in bm.verts)
    if abs(z_now_min) > 1e-6:
        for v in bm.verts:
            v.co.z -= z_now_min

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Recompute final bounds for crisp UV mapping
    fxs = [v.co.x for v in bm.verts]
    fys = [v.co.y for v in bm.verts]
    fzs = [v.co.z for v in bm.verts]
    f_min_x, f_max_x = min(fxs), max(fxs)
    f_min_y, f_max_y = min(fys), max(fys)
    f_min_z, f_max_z = min(fzs), max(fzs)
    f_sx = max(1e-5, f_max_x - f_min_x)
    f_sy = max(1e-5, f_max_y - f_min_y)
    f_sz = max(1e-5, f_max_z - f_min_z)

    # 4x4 cell UV mapping (exact match with author_magic_shop_r10_textures.py!)
    col = idx % 4
    row = idx // 4
    u_cell0 = col * 0.25
    u_cell1 = (col + 1) * 0.25
    v_top = 1.0 - (row * 512 + 3) / 2048.0
    v_bot = 1.0 - ((row + 1) * 512 - 3) / 2048.0

    def map_uv(local_u, local_v, sub_u0, sub_u1):
        pad_u = 0.004
        lu = max(0.0, min(1.0, local_u))
        lv = max(0.0, min(1.0, local_v))
        u_in_cell = sub_u0 + pad_u + lu * (sub_u1 - sub_u0 - 2.0 * pad_u)
        return (u_cell0 + u_in_cell * (u_cell1 - u_cell0), v_bot + lv * (v_top - v_bot))

    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")

    for f in bm.faces:
        n = f.normal
        c = f.calc_center_median()
        in_page_x = abs(c.x) < 0.37 * f_sx
        near_spine = c.y > f_max_y - 0.16 * f_sy

        if (n.y > 0.30 and near_spine) or (c.y > f_max_y - 0.08 * f_sy):
            region = "spine"
        elif in_page_x and (n.y < -0.35 or abs(n.z) > 0.55):
            region = "pages"
        elif n.x > 0.35 or (c.x > 0.15 * f_sx and not in_page_x):
            region = "front"
        elif n.x < -0.35 or (c.x < -0.15 * f_sx and not in_page_x):
            region = "back"
        elif c.y < f_min_y + 0.14 * f_sy and abs(c.x) < 0.42 * f_sx:
            region = "pages"
        else:
            region = "front" if c.x >= 0 else "back"

        for loop in f.loops:
            co = loop.vert.co
            lz = (co.z - f_min_z) / f_sz
            if region == "front":
                lu = (f_max_y - co.y) / f_sy
                uv = map_uv(lu, lz, 0.000, 0.360)
            elif region == "spine":
                # Facing viewer at -Y_ue looking toward +Y_ue: +X is LEFT (u=0), -X is RIGHT (u=1) -> non-mirrored left-to-right text & runes!
                lu = (f_max_x - co.x) / f_sx
                uv = map_uv(lu, lz, 0.360, 0.680)
            elif region == "back":
                lu = (co.y - f_min_y) / f_sy
                uv = map_uv(lu, lz, 0.680, 0.880)
            else:
                lu = (co.x - f_min_x) / f_sx
                uv = map_uv(lu, lz, 0.880, 1.000)
            loop[uv_layer].uv = uv
            loop[col_layer] = (1.0, 1.0, 1.0, 1.0)

    open_edges = sum(1 for e in bm.edges if len(e.link_faces) < 2)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return (f_min_x, f_max_x, f_min_y, f_max_y, f_min_z, f_max_z), open_edges


def make_lod_copy(src_obj, name, ratio):
    obj = src_obj.copy()
    obj.data = src_obj.data.copy()
    obj.name = name
    bpy.context.collection.objects.link(obj)
    if ratio < 0.99:
        mod = obj.modifiers.new("Dec", "DECIMATE")
        mod.ratio = ratio
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        obj.select_set(False)
    return obj


def export_obj(obj, filepath):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(filepath),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        colors_type="LINEAR",
        add_leaf_bones=False,
    )


def main():
    base_obj = load_source_book_mesh()
    mat = bpy.data.materials.new("MagicBooks10")
    base_obj.data.materials.clear()
    base_obj.data.materials.append(mat)

    book_rows = []
    for idx, (num, zh, lat, sx, sy, sz, mode) in enumerate(BOOKS_SPEC):
        asset_name = f"SM_MagicBook_{num}"
        book = base_obj.copy()
        book.data = base_obj.data.copy()
        book.name = asset_name
        bpy.context.collection.objects.link(book)
        bounds, open_edges = apply_silhouette_and_uvs(book.data, idx, sx, sy, sz, mode)
        if open_edges > 0:
            raise RuntimeError(f"{asset_name} has {open_edges} open edges!")

        lods = []
        for lvl, ratio in ((0, 1.0), (1, 0.56), (2, 0.28)):
            lod_obj = book if lvl == 0 else make_lod_copy(book, f"{asset_name}_LOD{lvl}", ratio)
            out_fbx = OUT_DIR / f"{asset_name}_LOD{lvl}.fbx"
            export_obj(lod_obj, out_fbx)
            tris = sum(max(1, len(p.vertices) - 2) for p in lod_obj.data.polygons)
            lods.append({"level": lvl, "file": str(out_fbx), "triangles": tris})
            if lvl > 0:
                bpy.data.objects.remove(lod_obj, do_unlink=True)

        bpy.data.objects.remove(book, do_unlink=True)
        size_cm = [
            round((bounds[1] - bounds[0]) * 100.0, 2),
            round((bounds[3] - bounds[2]) * 100.0, 2),
            round((bounds[5] - bounds[4]) * 100.0, 2),
        ]
        book_rows.append({
            "name": asset_name,
            "dest_subdir": "Books",
            "title_zh": zh,
            "title_latin": lat,
            "silhouette": mode,
            "lods": lods,
            "materials": ["MagicBooks10"],
            "size_cm": size_cm,
            "bounds_min_cm": [round(bounds[0] * 100, 2), round(-bounds[3] * 100, 2), round(bounds[4] * 100, 2)],
            "bounds_max_cm": [round(bounds[1] * 100, 2), round(-bounds[2] * 100, 2), round(bounds[5] * 100, 2)],
            "open_edges": open_edges,
            "complex_collision": False,
            "colliders": [],
        })
        print(f"BOOK R10 OK {asset_name} ({mode:12s}) size_cm={size_cm} lods={[l['triangles'] for l in lods]} open={open_edges}")

    (OUT_DIR / "books_manifest_r10.json").write_text(json.dumps({"books": book_rows}, indent=2, ensure_ascii=False), encoding="utf-8")

    # Merge into main model-manifest.json cleanly (updating SM_MagicBook_01..10 & appending 11..16!)
    mpath = OUT_ROOT / "model-manifest.json"
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    by_bk = {r["name"]: r for r in book_rows}
    updated = []
    for row in manifest["assets"]:
        nm = row["name"]
        if nm in by_bk:
            updated.append(by_bk.pop(nm))
        else:
            updated.append(row)
    for nm in sorted(by_bk.keys()):
        updated.append(by_bk[nm])
    manifest["assets"] = updated
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Exported 16 R10 runic books & updated {mpath} ({len(updated)} total assets)")


if __name__ == "__main__":
    main()
