"""Step 0b: Measure exact M1911 (SK_N9_Manny) bone hierarchy, coordinate system, cross-section slices,
hand grip envelope, SM_M1911_GripSurface exact bounds, and live M1911 muzzle/optic/ext_mag bounds
directly from F: production ground-truth FBX/.blend files in Blender 5.1.
"""
import json
import math
from collections import defaultdict
from pathlib import Path
import bpy
from mathutils import Vector

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\RefExport")
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_JSON = OUT_DIR / "m1911_blender_anatomy.json"

SK_SINGLE = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolFamily_20261217\Game_R3\Export\M1911\Single\SK_N9_Manny.fbx")
GRIP_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolGripSurfaces_20261226\Model_R1\m1911\M1911_GripSurface_HiLo.blend")
EXT_MAG_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolFamily_20261217\Game_R3\Export\M1911\SM_M1911_Ext.fbx")

ATTACH_FBXS = {
    "SM_NT4S_M1911": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\FBX\NT4S_M1911\SM_NT4S_M1911_LOD0.fbx"),
    "SM_KESTREL9K_M1911": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\FBX\KESTREL9K_M1911\SM_KESTREL9K_M1911_LOD0.fbx"),
    "SM_VEX30M_M1911": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Suppressors_20261220\Model_R2\FBX\VEX30M_M1911\SM_VEX30M_M1911_LOD0.fbx"),
    "SM_M73B_M1911": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\FBX\M73B_M1911\SM_M73B_M1911_LOD0.fbx"),
    "SM_KRS42_M1911": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\MuzzleBrakes_20261220\Model_R2\FBX\KRS42_M1911\SM_KRS42_M1911_LOD0.fbx"),
    "SM_HX10_M1911": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Holographic_20261223\Model_R2\FBX\M1911\SM_HX10_M1911_LOD0.fbx"),
    "SM_RD01_M1911": Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PanoramicRedDot_20261220\Model_R2\FBX\M1911\SM_RD01_M1911_LOD0.fbx"),
    "SM_M1911_Ext": EXT_MAG_FBX,
}


def bbox(pts):
    if not pts:
        return None
    xs = [p.x for p in pts]; ys = [p.y for p in pts]; zs = [p.z for p in pts]
    return {
        "count": len(pts),
        "min_mm": [round(min(xs) * 1000, 3), round(min(ys) * 1000, 3), round(min(zs) * 1000, 3)],
        "max_mm": [round(max(xs) * 1000, 3), round(max(ys) * 1000, 3), round(max(zs) * 1000, 3)],
        "size_mm": [round((max(xs) - min(xs)) * 1000, 3), round((max(ys) - min(ys)) * 1000, 3), round((max(zs) - min(zs)) * 1000, 3)],
    }


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SK_SINGLE), use_custom_normals=True, ignore_leaf_bones=False)

report = {"wpn_bones": {}, "wpn_vertex_groups": {}, "weapon_slots": {}, "all_materials": [], "static_refs": {}, "grip_surface": {}, "slices": {}, "frame_axes": {}}

arm = next((o for o in bpy.data.objects if o.type == "ARMATURE"), None)
mesh_obj = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices), default=None)

if arm:
    for b in arm.data.bones:
        bn = b.name
        if any(k in bn.lower() for k in ("wpn", "n9", "1911", "slide", "barrel", "hammer", "trigger", "mag", "catch", "bolt", "safety", "eject", "bullet", "sight", "muzzle", "grip", "clip")):
            hl = arm.matrix_world @ b.head_local
            tl = arm.matrix_world @ b.tail_local
            # Also store local axes of WPN_root
            bm = (arm.matrix_world @ b.matrix_local).to_3x3()
            report["wpn_bones"][bn] = {
                "parent": b.parent.name if b.parent else None,
                "head_mm": [round(hl.x * 1000, 3), round(hl.y * 1000, 3), round(hl.z * 1000, 3)],
                "tail_mm": [round(tl.x * 1000, 3), round(tl.y * 1000, 3), round(tl.z * 1000, 3)],
                "x_axis": [round(bm.col[0].x, 4), round(bm.col[0].y, 4), round(bm.col[0].z, 4)],
                "y_axis": [round(bm.col[1].x, 4), round(bm.col[1].y, 4), round(bm.col[1].z, 4)],
                "z_axis": [round(bm.col[2].x, 4), round(bm.col[2].y, 4), round(bm.col[2].z, 4)],
            }
    if "WPN_FrontSight" in report["wpn_bones"] and "WPN_RearSight" in report["wpn_bones"]:
        fs = Vector(report["wpn_bones"]["WPN_FrontSight"]["head_mm"])
        rs = Vector(report["wpn_bones"]["WPN_RearSight"]["head_mm"])
        d = fs - rs
        report["frame_axes"]["sight_vec_mm"] = [round(d.x, 3), round(d.y, 3), round(d.z, 3)]
        report["frame_axes"]["forward_unit"] = [round(c, 4) for c in d.normalized()]

if mesh_obj:
    me = mesh_obj.data
    mw = mesh_obj.matrix_world
    vgs = {vg.index: vg.name for vg in mesh_obj.vertex_groups}
    report["all_materials"] = [m.name if m else "" for m in me.materials]
    report["morph_count"] = len(me.shape_keys.key_blocks) if me.shape_keys else 0
    vg_pts = defaultdict(list)
    mat_pts = defaultdict(list)
    mat_vgs = defaultdict(lambda: defaultdict(int))
    wpn_pts = []
    hand_pts = []

    for v in me.vertices:
        wp = mw @ v.co
        best_g, best_w = "", 0.0
        for g in v.groups:
            if g.weight > best_w:
                best_w = g.weight
                best_g = vgs.get(g.group, "")
        if any(k in best_g.lower() for k in ("wpn", "n9", "1911", "slide", "barrel", "hammer", "trigger", "mag", "safety", "sight", "bullet", "clip")):
            vg_pts[best_g].append(wp)
            wpn_pts.append(wp)
        elif any(k in best_g.lower() for k in ("hand", "thumb", "index", "middle", "ring", "pinky")):
            hand_pts.append(wp)

    for p in me.polygons:
        mi = p.material_index
        mn = me.materials[mi].name if mi < len(me.materials) and me.materials[mi] else f"slot_{mi}"
        if not any(k in mn.lower() for k in ("manny", "arm", "hand", "skin", "bare")):
            for vi in p.vertices:
                wp = mw @ me.vertices[vi].co
                mat_pts[mn].append(wp)
                for g in me.vertices[vi].groups:
                    if g.weight > 0.5:
                        mat_vgs[mn][vgs.get(g.group, "")] += 1

    for k, pts in sorted(vg_pts.items()):
        report["wpn_vertex_groups"][k] = bbox(pts)
    for k, pts in sorted(mat_pts.items()):
        report["weapon_slots"][k] = {"bbox": bbox(pts), "top_vgs": dict(sorted(mat_vgs[k].items(), key=lambda kv: -kv[1])[:8])}
    report["wpn_all_bbox"] = bbox(wpn_pts)
    report["hand_bbox"] = bbox(hand_pts)

    # Cross-section slices of slide & frame along Y (assuming Y is barrel axis, let's check both X and Y)
    if "WPN_Slide" in vg_pts:
        spts = vg_pts["WPN_Slide"]
        # Determine dominant horizontal axis of slide
        sx_span = max(p.x for p in spts) - min(p.x for p in spts)
        sy_span = max(p.y for p in spts) - min(p.y for p in spts)
        dom = "Y" if sy_span >= sx_span else "X"
        report["frame_axes"]["dominant_slide_axis"] = dom
        # Slice every 15mm along dominant axis for slide and root
        for grp_name in ("WPN_Slide", "WPN_root", "WPN_Barrel"):
            gpts = vg_pts.get(grp_name, [])
            if not gpts:
                continue
            slices = {}
            coords = [p.y * 1000 if dom == "Y" else p.x * 1000 for p in gpts]
            cmin, cmax = int(math.floor(min(coords) / 15.0) * 15), int(math.ceil(max(coords) / 15.0) * 15)
            for c in range(cmin, cmax + 1, 15):
                sub = [p for p in gpts if abs((p.y * 1000 if dom == "Y" else p.x * 1000) - c) <= 5.0]
                if len(sub) >= 4:
                    lat = [p.x * 1000 if dom == "Y" else p.y * 1000 for p in sub]
                    zs = [p.z * 1000 for p in sub]
                    slices[str(c)] = {
                        "lat_mm": [round(min(lat), 2), round(max(lat), 2)],
                        "z_mm": [round(min(zs), 2), round(max(zs), 2)],
                    }
            report["slices"][grp_name] = slices

# Inspect SM_M1911_GripSurface from M1911_GripSurface_HiLo.blend
if GRIP_BLEND.is_file():
    bpy.ops.wm.open_mainfile(filepath=str(GRIP_BLEND))
    for o in bpy.data.objects:
        if o.type == "MESH":
            mw = o.matrix_world
            pts = [mw @ v.co for v in o.data.vertices]
            report["grip_surface"][o.name] = {
                "tris": sum(len(p.vertices) - 2 for p in o.data.polygons),
                "bbox": bbox(pts),
            }

# Inspect all attachment reference FBXs
for tag, fbx in ATTACH_FBXS.items():
    if not fbx.is_file():
        report["static_refs"][tag] = {"exists": False}
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx), use_custom_normals=True)
    pts = []
    tris = 0
    for o in bpy.data.objects:
        if o.type == "MESH":
            mw = o.matrix_world
            for v in o.data.vertices:
                pts.append(mw @ v.co)
            tris += sum(len(p.vertices) - 2 for p in o.data.polygons)
    report["static_refs"][tag] = {"exists": True, "tris": tris, "bbox": bbox(pts)}

OUT_JSON.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print("STEP0B_M1911_ANATOMY_OK", OUT_JSON)
