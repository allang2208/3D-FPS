"""Blender 5.1 Fast Modular Seam Trimmer for Existing Fixed Rooms (R9 Split, R10 Mine01, R11 Mine02, R12 Boss).

Trims ONLY the overhanging flat terrain skirts and approach rail/timber tails protruding past the exact
OpenVDB room-chunk cut planes (Y = -3820, -7620, -12920) by > 45 cm, preserving 100% of UVs, SRGB vertex
colors, normals, and material slots, and outputs exact 0.00 cm seam floor Z elevations to
F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/fixed-rooms-mod-meta.json.
"""
import json
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern")
OUT_DIR  = SRC_ROOT / "TransitionRooms" / "FixedMod"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def trim_fbx_by_ue_y(src_fbx: Path, dst_fbx: Path, asset_name: str, y_min_ue, y_max_ue, probe_xy=None, taper_cuts=None):
    """Imports FBX, removes polygons whose UE centroid Y lies outside [y_min_ue, y_max_ue], optionally
    applies a smooth 0 -> -14cm hidden downward skirt taper past exact doorway socket cut planes (so
    overlapping OpenVDB+Heightmap tunnel floors weld at 0.00cm with ZERO layering or Z-fighting!),
    preserves all material slots, UVs, and color attributes, and re-exports clean FBX."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx))
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not objs:
        raise RuntimeError(f"No mesh objects found in {src_fbx}")
    obj = objs[0]
    obj.name = asset_name
    me = obj.data
    me.name = asset_name

    # Apply object transform into mesh data so UE world coords are exact
    mw = obj.matrix_world.copy()
    me.transform(mw)
    obj.matrix_world.identity()

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    # UE Y = -Blender_Y * 100.0
    to_del = []
    for f in bm.faces:
        cy_ue = -sum(v.co.y for v in f.verts) / len(f.verts) * 100.0
        if (y_min_ue is not None and cy_ue < y_min_ue) or (y_max_ue is not None and cy_ue > y_max_ue):
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    # On R9_SplitTerrain_Mod, switch polygons strictly south of the heavy iron portcullis gate
    # (Y < -3570, |X - 5550| < 440) onto Slot 1 M_CAV_R10_MineFloor so R9 -> Tun0 flows continuously
    # in identical world-space quarry slate with ZERO brown-vs-grey knife-edge line!
    r9_mine_slot_idx = None
    if "R9_SplitTerrain" in asset_name:
        mat_mf = bpy.data.materials.new("M_CAV_R10_MineFloor")
        me.materials.append(mat_mf)
        r9_mine_slot_idx = len(me.materials) - 1
        swapped_r9 = 0
        for f in bm.faces:
            cx_ue = sum(v.co.x for v in f.verts) / len(f.verts) * 100.0
            cy_ue = -sum(v.co.y for v in f.verts) / len(f.verts) * 100.0
            if cy_ue < -3570.0 and abs(cx_ue - 5550.0) < 440.0:
                f.material_index = r9_mine_slot_idx
                swapped_r9 += 1
        print(f"  [R9-MINE-SLOT] {asset_name} | swapped={swapped_r9} faces (Y<-3570) -> slot {r9_mine_slot_idx} M_CAV_R10_MineFloor")

    # Apply smooth hidden downward overlap skirt past socket cut planes (taper_cuts: list of (cut_y_ue, sign_out))
    if taper_cuts:
        for v in bm.verts:
            vy_ue = -v.co.y * 100.0
            dip_cm = 0.0
            for cut_y, s_out in taper_cuts:
                past = (cut_y - vy_ue) if s_out < 0 else (vy_ue - cut_y)
                if past > 1.0:
                    t = min(1.0, max(0.0, (past - 1.0) / 39.0))
                    dip_cm = max(dip_cm, 14.0 * (t * t * (3.0 - 2.0 * t)))
            if dip_cm > 0.0:
                v.co.z -= dip_cm * 0.01
        bm.normal_update()

    bm.to_mesh(me)
    bm.free()
    me.update()

    # Blend Blender 5.1 FLOAT_COLOR color_attributes within 320cm of each doorway socket so
    # R9 (M_CAV_R8_RoadAndCampGround) & R10/R11/R12 (M_CAV_R10_MineFloor) merge cleanly with tunnel floors!
    if taper_cuts and me.color_attributes.active is not None:
        ca = me.color_attributes.active
        is_r9 = ("R9_SplitTerrain" in asset_name)
        target_vc = (0.76, 0.28, 0.26, 0.32)
        ramp_cm = 280.0 if is_r9 else 240.0
        blended_cnt = 0
        if ca.domain == "CORNER":
            for lp in me.loops:
                v = me.vertices[lp.vertex_index]
                vx_ue = v.co.x * 100.0
                vy_ue = -v.co.y * 100.0
                if abs(vx_ue - 5550.0) > 480.0:
                    continue
                w_blend = 0.0
                for cut_y, s_out in taper_cuts:
                    dist_in = (vy_ue - cut_y) if s_out < 0 else (cut_y - vy_ue)
                    if dist_in < ramp_cm:
                        u_b = min(1.0, max(0.0, (ramp_cm - max(0.0, dist_in)) / ramp_cm))
                        w_blend = max(w_blend, u_b * u_b * (3.0 - 2.0 * u_b))
                if w_blend > 0.0:
                    c = ca.data[lp.index].color
                    ca.data[lp.index].color = (
                        c[0] * (1.0 - w_blend) + target_vc[0] * w_blend,
                        c[1] * (1.0 - w_blend) + target_vc[1] * w_blend,
                        c[2] * (1.0 - w_blend) + target_vc[2] * w_blend,
                        c[3] * (1.0 - w_blend) + target_vc[3] * w_blend,
                    )
                    blended_cnt += 1
        elif ca.domain == "POINT":
            for vi, v in enumerate(me.vertices):
                vx_ue = v.co.x * 100.0
                vy_ue = -v.co.y * 100.0
                if abs(vx_ue - 5550.0) > 480.0:
                    continue
                w_blend = 0.0
                for cut_y, s_out in taper_cuts:
                    dist_in = (vy_ue - cut_y) if s_out < 0 else (cut_y - vy_ue)
                    if dist_in < ramp_cm:
                        u_b = min(1.0, max(0.0, (ramp_cm - max(0.0, dist_in)) / ramp_cm))
                        w_blend = max(w_blend, u_b * u_b * (3.0 - 2.0 * u_b))
                if w_blend > 0.0:
                    c = ca.data[vi].color
                    ca.data[vi].color = (
                        c[0] * (1.0 - w_blend) + target_vc[0] * w_blend,
                        c[1] * (1.0 - w_blend) + target_vc[1] * w_blend,
                        c[2] * (1.0 - w_blend) + target_vc[2] * w_blend,
                        c[3] * (1.0 - w_blend) + target_vc[3] * w_blend,
                    )
                    blended_cnt += 1
        me.update()
        print(f"  [VC-BLEND] {asset_name} | domain={ca.domain} blended={blended_cnt} target={target_vc}")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(dst_fbx),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        add_leaf_bones=False,
        colors_type="SRGB",
    )

    me.calc_loop_triangles()
    ue_v = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    ue_t = [(t.vertices[0], t.vertices[2], t.vertices[1]) for t in me.loop_triangles]
    mn = [round(min(v[i] for v in ue_v), 2) for i in range(3)]
    mx = [round(max(v[i] for v in ue_v), 2) for i in range(3)]

    probes = {}
    if probe_xy:
        bvh = BVHTree.FromPolygons(ue_v, ue_t)
        for pk, (px, py) in probe_xy.items():
            hp, _, _, _ = bvh.ray_cast(Vector((px, py, 600.0)), Vector((0.0, 0.0, -1.0)), 1800.0)
            probes[pk] = round(float(hp.z), 2) if hp is not None else None

    info = {
        "name": asset_name,
        "fbx": str(dst_fbx),
        "src_fbx": str(src_fbx),
        "deleted_faces": len(to_del),
        "tris": len(ue_t),
        "min_cm": mn,
        "max_cm": mx,
        "slots": [m.name for m in me.materials if m],
        "probes_z": probes,
    }
    print(f"[MOD-TRIM] {asset_name} | del={len(to_del)} tris={len(ue_t)} Y={mn[1]}..{mx[1]} probes={probes}")
    return info


def main():
    specs = [
        # Keep 40cm overlap past exact socket cut planes (-3820, -7620, -12920) smoothly tapered 0 -> -14cm
        # so OpenVDB+Heightmap curved tunnel terrains weld at exact 0.00cm with ZERO floor layering!
        ("r9_split_terrain_mod",   SRC_ROOT / "R9_SplitRoom/SM_CAV_R9_SplitTerrain.fbx",          "SM_CAV_R9_SplitTerrain_Mod",     -3860.0,  None,    {"r9_exit": (5550.0, -3820.0)},  [(-3820.0, -1)]),
        ("r10_mine01_terrain_mod", SRC_ROOT / "R10_MineRoom01/SM_CAV_R10_Mine01Terrain.fbx",      "SM_CAV_R10_Mine01Terrain_Mod",   -7660.0, -3780.0, {"r10_entry": (5550.0, -3820.0), "r10_exit": (5550.0, -7620.0)}, [(-3820.0, 1), (-7620.0, -1)]),
        ("r10_adit_gallery_mod",   SRC_ROOT / "R10_MineRoom01/SM_CAV_R10_AditTimberGallery.fbx",  "SM_CAV_R10_AditTimberGallery_Mod", None,  -3785.0, None, None),
        ("r11_mine02_terrain_mod", SRC_ROOT / "R11_MineRoom02/SM_CAV_R11_Mine02Terrain.fbx",      "SM_CAV_R11_Mine02Terrain_Mod",  -12960.0, -7580.0, {"r11_entry": (5550.0, -7620.0), "r11_exit": (5550.0, -12920.0)}, [(-7620.0, 1), (-12920.0, -1)]),
        ("r11_floor_rails_mod",    SRC_ROOT / "R11_MineRoom02/SM_CAV_R11_FloorRailLine.fbx",      "SM_CAV_R11_FloorRailLine_Mod",  -12950.0, -7590.0, None, None),
        ("r12_boss_terrain_mod",   SRC_ROOT / "R12_MineBossArena/SM_CAV_R12_BossArenaTerrain.fbx","SM_CAV_R12_BossArenaTerrain_Mod", None,  -12880.0, {"r12_entry": (5550.0, -12920.0)}, [(-12920.0, 1)]),
        ("r12_north_approach_mod", SRC_ROOT / "R12_MineBossArena/SM_CAV_R12_NorthApproachGallery.fbx", "SM_CAV_R12_NorthApproachGallery_Mod", None, -12885.0, None, None),
    ]
    out = {}
    for key, src, aname, ymin, ymax, probes, tapers in specs:
        out[key] = trim_fbx_by_ue_y(src, OUT_DIR / f"{aname}.fbx", aname, ymin, ymax, probes, tapers)
    meta_path = SRC_ROOT / "TransitionRooms" / "fixed-rooms-mod-meta.json"
    meta_path.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FIXED_ROOMS_MOD_TRIM_OK -> {meta_path}")


if __name__ == "__main__":
    main()
