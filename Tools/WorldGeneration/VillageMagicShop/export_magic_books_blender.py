"""Blender 5.1 script: secondary-develop 10 titled magic books (SM_MagicBook_01..10)
directly from SM_Spellbook_Alchemy_Closed.fbx.

Canonical upright UE cm orientation after export (axis_forward='-Y', axis_up='Z'):
  X in [-2.85, +2.85] cm  (book thickness = 5.70 cm; +X = front cover, -X = back cover)
  Y in [-7.76, +7.76] cm  (book depth = 15.52 cm; -Y = SPINE facing shopper, +Y = fore-edge pages)
  Z in [0.00, 24.18] cm   (book height = 24.18 cm; Z=0 bottom edge seats flush on shelf!)

UVs are cleanly remapped per book to cell (col, row) of the 2x5 T_MagicBooks10 atlas:
  Front cover (+X) -> [0.000, 0.420]
  Spine (-Y)       -> [0.420, 0.580]
  Back cover (-X)  -> [0.580, 0.840]
  Pages (+Y, +-Z)  -> [0.840, 1.000]
"""
import json
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector

SRC_FBX = Path(r"d:\FPS3D\FPSGAME\SourceAssets\SpellbookEvildeer20261009\Export\SM_Spellbook_Alchemy_Closed.fbx")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\Exchange\Books")
OUT_DIR.mkdir(parents=True, exist_ok=True)

TITLES = [
    ("01", "以太星轨论", "Aetheris Orbits"),
    ("02", "元素炼金典", "Elemental Alchemy"),
    ("03", "圣光祈祷录", "Canticles of Light"),
    ("04", "永冻霜咏集", "Glacial Cantos"),
    ("05", "炽焰符文谱", "Pyromancer Codex"),
    ("06", "风暴导魔学", "Tempest Conduits"),
    ("07", "秘境位面志", "Planar Atlas"),
    ("08", "星象占验书", "Zodiac Magica"),
    ("09", "古木附魔卷", "Sylvan Runes"),
    ("10", "秘法构装纪", "Arcane Constructs"),
]


def load_source_book_mesh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(SRC_FBX))
    src = next(o for o in bpy.data.objects if o.type == "MESH")
    bpy.context.view_layer.objects.active = src
    src.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Inspect original Blender meters bounds:
    # Original: X in [0, 0.1552] (spine at X=0, fore-edge at X=0.1552)
    #           Y in [-0.1209, +0.1209] (height along Y)
    #           Z in [-0.0285, +0.0285] (thickness along Z; +Z = front cover)
    # Remember props_geom / UE export convention:
    # UE (X_ue, Y_ue, Z_ue) -> Blender (X_b = X_ue/100, Y_b = -Y_ue/100, Z_b = Z_ue/100)
    # Wait: let's verify export_scene.fbx(axis_forward='-Y', axis_up='Z')!
    # In props_geom.py: cm(p) = (p[0]/100, -p[1]/100, p[2]/100) and export uses axis_forward='-Y', axis_up='Z'.
    # So to get desired UE local coords:
    #   X_ue = thickness (+X_ue = front cover)  -> X_b = +Z_orig
    #   Y_ue = depth (-Y_ue = spine, +Y_ue = pages) -> Y_b = -(X_orig - x_mid)  (since Y_b = -Y_ue, spine at X_orig=0 -> Y_b = +half_d -> Y_ue = -half_d!)
    #   Z_ue = height (Z_ue=0 at bottom, +Z_ue = top) -> Z_b = Y_orig - y_min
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
        # Map to canonical upright Blender coords corresponding to UE (X=thick, Y=depth[-spine..+pages], Z=0..height)
        nx = oz - z_mid
        ny = -(ox - x_mid)
        nz = oy - y_min
        v.co = Vector((nx, ny, nz))
    # Since determinant of ((0,0,1), (-1,0,0), (0,1,0)) = +1, winding is preserved!
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(src.data)
    bm.free()
    src.data.update()

    # Measure final Blender bounds (in meters -> UE cm = *100 with Y negated)
    bxs = [v.co.x for v in src.data.vertices]
    bys = [v.co.y for v in src.data.vertices]
    bzs = [v.co.z for v in src.data.vertices]
    bounds = (min(bxs), max(bxs), min(bys), max(bys), min(bzs), max(bzs))
    return src, bounds


def remap_uvs_for_cell(mesh, bounds, idx):
    min_x, max_x, min_y, max_y, min_z, max_z = bounds
    span_x = max(1e-5, max_x - min_x)
    span_y = max(1e-5, max_y - min_y)
    span_z = max(1e-5, max_z - min_z)

    col = idx % 2
    row = idx // 2
    # In PIL/image coords row=0 is top (V=1.0), row=4 is bottom (V=0.0).
    u_cell0 = col * 0.5
    u_cell1 = (col + 1) * 0.5
    # Row heights in 2048 px: rows 0..3 = 409 px, row 4 = 412 px
    y_px0 = row * 409
    y_px1 = (row + 1) * 409 if row < 4 else 2048
    v_top = 1.0 - (y_px0 + 4) / 2048.0
    v_bot = 1.0 - (y_px1 - 4) / 2048.0

    def map_uv(local_u, local_v, sub_u0, sub_u1):
        # Clamp safely inside sub-region margin to avoid bleeding
        pad_u = 0.004
        lu = max(0.0, min(1.0, local_u))
        lv = max(0.0, min(1.0, local_v))
        u_in_cell = sub_u0 + pad_u + lu * (sub_u1 - sub_u0 - 2 * pad_u)
        u = u_cell0 + u_in_cell * (u_cell1 - u_cell0)
        v = v_bot + lv * (v_top - v_bot)
        return (u, v)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.active or bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")

    # Classify each face cleanly:
    # In Blender coords:
    #   +X = front cover (right side when looking at spine from +Y_b)
    #   -X = back cover
    #   +Y_b = SPINE (because Y_ue = -Y_b, so spine is Y_ue < 0 => Y_b > 0!)
    #   -Y_b = FORE-EDGE PAGES (Y_ue > 0 => Y_b < 0)
    #   Z = [0, 0.2418] (bottom to top)
    for f in bm.faces:
        n = f.normal
        c = f.calc_center_median()
        # Normalized coords in [0, 1]
        # Page block sits recessed inside covers: |x| < 0.72 * half_x and y < max_y - 0.14*span_y
        in_page_x = abs(c.x) < 0.38 * span_x
        near_spine = c.y > max_y - 0.15 * span_y

        if (n.y > 0.35 and near_spine) or (c.y > max_y - 0.08 * span_y):
            region = "spine"
        elif in_page_x and (n.y < -0.35 or abs(n.z) > 0.55):
            region = "pages"
        elif n.x > 0.35 or (c.x > 0.15 * span_x and not in_page_x):
            region = "front"
        elif n.x < -0.35 or (c.x < -0.15 * span_x and not in_page_x):
            region = "back"
        elif c.y < min_y + 0.14 * span_y and abs(c.x) < 0.42 * span_x:
            region = "pages"
        else:
            region = "front" if c.x >= 0 else "back"

        for loop in f.loops:
            co = loop.vert.co
            lz = (co.z - min_z) / span_z  # 0=bottom, 1=top
            if region == "front":
                # Looking at front cover (+X face): spine (+Y_b) is on LEFT (u=0), fore-edge (-Y_b) is on RIGHT (u=1)
                lu = (max_y - co.y) / span_y
                uv = map_uv(lu, lz, 0.000, 0.420)
            elif region == "spine":
                # Looking at spine (+Y_b face): back cover (-X) on LEFT (u=0), front cover (+X) on RIGHT (u=1)
                lu = (co.x - min_x) / span_x
                uv = map_uv(lu, lz, 0.420, 0.580)
            elif region == "back":
                # Looking at back cover (-X face): fore-edge (-Y_b) on LEFT (u=0), spine (+Y_b) on RIGHT (u=1)
                lu = (co.y - min_y) / span_y
                uv = map_uv(lu, lz, 0.580, 0.840)
            else:
                # Pages: horizontal striations run along Z (V); thickness across U
                lu = (co.x - min_x) / span_x
                uv = map_uv(lu, lz, 0.840, 1.000)
            loop[uv_layer].uv = uv
            loop[col_layer] = (1.0, 1.0, 1.0, 1.0)

    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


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
    base_obj, bounds = load_source_book_mesh()
    min_x, max_x, min_y, max_y, min_z, max_z = bounds
    size_cm = [
        round((max_x - min_x) * 100.0, 2),
        round((max_y - min_y) * 100.0, 2),
        round((max_z - min_z) * 100.0, 2),
    ]
    print(f"Normalized book size_cm={size_cm}, bounds_m={[round(x,4) for x in bounds]}")

    # Single shared material slot name 'MagicBooks10'
    mat = bpy.data.materials.new("MagicBooks10")
    base_obj.data.materials.clear()
    base_obj.data.materials.append(mat)

    assets = []
    for idx, (num, zh, lat) in enumerate(TITLES):
        asset_name = f"SM_MagicBook_{num}"
        book = base_obj.copy()
        book.data = base_obj.data.copy()
        book.name = asset_name
        bpy.context.collection.objects.link(book)
        remap_uvs_for_cell(book.data, bounds, idx)

        lods = []
        for lvl, ratio in ((0, 1.0), (1, 0.58), (2, 0.30)):
            lod_obj = book if lvl == 0 else make_lod_copy(book, f"{asset_name}_LOD{lvl}", ratio)
            out_fbx = OUT_DIR / f"{asset_name}_LOD{lvl}.fbx"
            export_obj(lod_obj, out_fbx)
            tris = sum(max(1, len(p.vertices) - 2) for p in lod_obj.data.polygons)
            lods.append({"level": lvl, "file": str(out_fbx), "triangles": tris})
            if lvl > 0:
                bpy.data.objects.remove(lod_obj, do_unlink=True)

        bpy.data.objects.remove(book, do_unlink=True)
        assets.append({
            "name": asset_name,
            "title_zh": zh,
            "title_latin": lat,
            "dest_subdir": "Books",
            "size_cm": size_cm,
            "lods": lods,
            "colliders": [{
                "center": [0.0, 0.0, round(size_cm[2] * 0.5, 2)],
                "size": size_cm,
                "yaw": 0.0,
            }],
            "complex_collision": False,
        })

    manifest_path = OUT_DIR / "books-manifest.json"
    manifest_path.write_text(json.dumps({"assets": assets}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Exported {len(assets)} books -> {manifest_path}")


if __name__ == "__main__":
    main()
