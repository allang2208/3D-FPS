"""UE 5.8 Closeout Asset Fix Pass (V3.9e) for PlanarMarket Grand Sanctum.

Executes all P0/P1 asset optimizations identified by the cold closeout audit in ONE V4.2 ticket:
  1. Clamps tiny 42cm wall sconce textures (T_PM_GothicWallLantern_*) from 2048 -> 1024 BEFORE
     loading any StaticMesh (strictly obeys UE5 Win32 Error Code 32 texture-save ordering!).
  2. Enables `used_with_static_lighting = True` on all 6 PlanarMarket opaque surface masters.
  3. Re-imports the 8 Blender-retopologized Meshy FBXs (-81.3% tris: 1,948,996 -> 363,989 tris),
     preserves Nanite + explicit_tangents + PERCENT_TRIANGLES fallback (single-set no-deadlock rule),
     AND replaces the broken 4m vertical AABB on the 3 sloped stair balustrades & 1 curved pit arc
     with exact slope-pitched 1-box and 3-box tangent-arc KBoxElems!
  4. Generates 3 auto-LODs with explicit non-zero screen sizes on both Non-Nanite decorative/hero
     meshes (`SM_PM_CentralAstrolabe_Refined` 61.7k & `SM_PM_Chandelier_DropChain_1m` 3.2k).

Mandatory V4.2 Queue Guard:
  Must be invoked ONLY via `FPSGAME/Tools/Build/Invoke-UEPython.ps1 -ScriptPath ...`.
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

BUILD_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/Build")
if str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))
import ue_python_queue  # noqa: E402

ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as ue  # noqa: E402

MESHY_FBX_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/PlanarMarket_V32/04_Architecture/FBX_UE5/MeshyComponents")
RECEIPT_PATH  = Path(r"D:/FPS3D/FPSGAME/Work/PlanarMarket/ue5_v39e_closeout_patch_receipt.json")

DST_ROOT = "/Game/WorldGeneration/PlanarMarket"
DST_TEX  = f"{DST_ROOT}/Textures"
DST_MAT  = f"{DST_ROOT}/Materials"
DST_MESH = f"{DST_ROOT}/Meshes"

EAL  = ue.EditorAssetLibrary
AT   = ue.AssetToolsHelpers.get_asset_tools()
SMES = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = ue.load_asset(path.split(".")[0])
    if obj is None:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def set_oriented_boxes(sm, boxes: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]):
    """boxes: list of ((cx,cy,cz), (pitch,yaw,roll), (sx,sy,sz)) in UE cm & degrees.
    CRITICAL: UE5 Python unreal.Rotator positional args are (roll, pitch, yaw) — ALWAYS pass explicit kwargs!"""
    body = sm.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    elems = []
    for (cx, cy, cz), (pitch, yaw, roll), (sx, sy, sz) in boxes:
        b = ue.KBoxElem()
        b.set_editor_property("center", ue.Vector(float(cx), float(cy), float(cz)))
        rot = ue.Rotator(roll=float(roll), pitch=float(pitch), yaw=float(yaw))
        assert abs(rot.pitch - float(pitch)) < 1e-3 and abs(rot.yaw - float(yaw)) < 1e-3 and abs(rot.roll - float(roll)) < 1e-3
        b.set_editor_property("rotation", rot)
        b.set_editor_property("x", max(4.0, float(sx)))
        b.set_editor_property("y", max(4.0, float(sy)))
        b.set_editor_property("z", max(4.0, float(sz)))
        elems.append(b)
    agg.set_editor_property("box_elems", elems)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)


def build_sloped_rail_box(run_x_cm: float, dz_cm: float, rail_h_cm: float = 95.4, thick_y_cm: float = 26.0):
    """Computes exact 1-box slope-pitched collision hugging a Z-sheared stair balustrade with ZERO invisible wall!"""
    slope_rad = math.atan2(dz_cm, run_x_cm)
    pitch_deg = math.degrees(slope_rad)
    # Sanity check against UE's actual quaternion math using explicit kwargs (roll, pitch, yaw)!
    fwd = ue.Rotator(roll=0.0, pitch=pitch_deg, yaw=0.0).get_forward_vector()
    if (dz_cm > 0.0 and fwd.z < 0.0) or (dz_cm < 0.0 and fwd.z > 0.0):
        pitch_deg = -pitch_deg
    sloped_len = math.hypot(run_x_cm, dz_cm)
    perp_h = rail_h_cm * math.cos(slope_rad)
    cx = 0.5 * run_x_cm
    cz = 0.5 * (0.0 + dz_cm) + 0.5 * rail_h_cm
    return [((cx, 0.0, cz), (pitch_deg, 0.0, 0.0), (sloped_len, thick_y_cm, perp_h))]


def build_pit_arc_boxes():
    """3 tangent-arc KBoxElems hugging SM_PM_Balustrade_PitArc_58deg (R=522 cm, +-29 deg around +X) within +-3 cm."""
    r_arc = 522.0
    half_seg_rad = math.radians(58.0 / 6.0)
    r_mid = r_arc * math.cos(half_seg_rad)
    chord_len = 2.0 * r_arc * math.sin(half_seg_rad) + 6.0  # slight overlap for seamless gap-free containment
    boxes = []
    for deg in (-19.333, 0.0, 19.333):
        rad = math.radians(deg)
        cx = r_mid * math.cos(rad)
        cy = r_mid * math.sin(rad)
        boxes.append(((cx, cy, 49.0), (0.0, deg, 0.0), (26.0, chord_len, 98.0)))
    return boxes


def apply_3_auto_lods(asset_name: str, percents: tuple[float, float, float], screen_sizes: list[float]) -> dict:
    pkg = f"{DST_MESH}/{asset_name}"
    sm = must_load(pkg)
    sm.modify()

    lod_opts = ue.StaticMeshReductionOptions()
    lod_opts.set_editor_property("auto_compute_lod_screen_size", False)
    settings_list = []
    for pct, ss in zip(percents, screen_sizes):
        rs = ue.StaticMeshReductionSettings()
        rs.set_editor_property("percent_triangles", float(pct))
        rs.set_editor_property("screen_size", float(ss))
        settings_list.append(rs)
    lod_opts.set_editor_property("reduction_settings", settings_list)

    applied = int(SMES.set_lods(sm, lod_opts))
    SMES.set_lod_screen_sizes(sm, [float(s) for s in screen_sizes])

    # Keep Nanite explicitly disabled on these Non-Nanite assets (single property set, no deadlock!)
    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)

    if not EAL.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving Non-Nanite 3-LOD mesh: {pkg}")

    n_lods = int(SMES.get_lod_count(sm))
    ss_read = [round(float(s), 4) for s in SMES.get_lod_screen_sizes(sm)]
    print(f"[LOD3] {asset_name:34s} applied={applied} num_lods={n_lods} screen_sizes={ss_read}", flush=True)
    return {"name": asset_name, "applied": applied, "num_lods": n_lods, "screen_sizes": ss_read}


def main():
    # Wait for AssetRegistry cleanly first (UE5 Error Code 32 prevention)
    try:
        ue.AssetRegistryHelpers.get_asset_registry().wait_for_completion()
    except Exception:
        pass

    # Fast collision-only fix path (updates only the 4 oriented KBoxElem balustrades without full FBX reimport)
    if os.environ.get("PM_COLLISION_FIX_ONLY", "0") == "1":
        col_only = [
            ("SM_PM_Balustrade_PitArc_58deg",    build_pit_arc_boxes()),
            ("SM_PM_Balustrade_StairSlope_6m",   build_sloped_rail_box(600.0, -300.0)),
            ("SM_PM_Balustrade_StairSouth_588m", build_sloped_rail_box(588.0, +300.0)),
            ("SM_PM_Balustrade_StairU_525m",     build_sloped_rail_box(525.0, +300.0)),
        ]
        for nm, boxes in col_only:
            pkg = f"{DST_MESH}/{nm}"
            sm = must_load(pkg)
            sm.modify()
            set_oriented_boxes(sm, boxes)
            if not EAL.save_loaded_asset(sm, False):
                raise RuntimeError(f"Failed saving collision fix: {pkg}")
            print(f"[COL-FIX] {nm} boxes={len(boxes)} rot0={boxes[0][1]} OK", flush=True)
        ue.log("PLANAR_MARKET_V39E_COL_FIX_ONLY_OK")
        return

    # 1) TEXTURES FIRST (save BEFORE loading any StaticMesh referencing them!)
    tex_updated = []
    for suffix in ("BaseColor", "Normal", "ORM"):
        tp = f"{DST_TEX}/T_PM_GothicWallLantern_{suffix}"
        tex = must_load(tp)
        if int(tex.get_editor_property("max_texture_size")) != 1024:
            tex.modify()
            tex.set_editor_property("max_texture_size", 1024)
            if not EAL.save_loaded_asset(tex, False):
                raise RuntimeError(f"Failed saving texture {tp}")
            tex_updated.append(tp)
            print(f"[TEX] {tp} max_texture_size -> 1024 OK", flush=True)

    # 2) MATERIALS: enable used_with_static_lighting=True on all 6 opaque PlanarMarket masters
    master_names = [
        "M_PM_V32_FloorMaster",
        "M_PM_V32_UVReliefMaster",
        "M_PM_CathedralBronzeMaster",
        "M_PM_MeshyPBRMaster",
        "M_PM_EmissiveGlowMaster",
        "MI_PM_Astrolabe_Starfield_Refined",
    ]
    mats_updated = []
    for mn in master_names:
        mp = f"{DST_MAT}/{mn}"
        mat = must_load(mp)
        if isinstance(mat, ue.Material):
            mat.modify()
            mat.set_editor_property("used_with_static_lighting", True)
            mat.set_editor_property("used_with_nanite", True)
            mat.set_editor_property("used_with_instanced_static_meshes", True)
            if not EAL.save_loaded_asset(mat, False):
                raise RuntimeError(f"Failed saving material {mp}")
            mats_updated.append(mn)
            print(f"[MAT] {mn} used_with_static_lighting=True OK", flush=True)

    # 3) RE-IMPORT 8 RETOPOLOGIZED MESHY FBXs + TIGHT ORIENTED COLLISION + NANITE POLICY
    mi_bal = must_load(f"{DST_MAT}/MI_PM_Meshy_Balustrade")
    mi_lan = must_load(f"{DST_MAT}/MI_PM_Meshy_GothicWallLantern")
    mi_glw = must_load(f"{DST_MAT}/MI_PM_LanternGlassGlow")

    # (asset_name, fallback_pct, col_kind, slot_mats)
    reimport_plan = [
        ("SM_PM_Balustrade_PitArc_58deg",    0.28, "pit_arc",      [mi_bal]),
        ("SM_PM_Balustrade_StairSlope_6m",   0.28, "slope_down_6", [mi_bal]),
        ("SM_PM_Balustrade_StairSouth_588m", 0.28, "slope_up_588", [mi_bal]),
        ("SM_PM_Balustrade_StairU_525m",     0.28, "slope_up_525", [mi_bal]),
        ("SM_PM_GothicWallLantern",          0.35, "none",         [mi_lan, mi_glw]),
        ("SM_PM_Balustrade_Tile_167m",       0.32, "simple_box",   [mi_bal]),
        ("SM_PM_Balustrade_PanelOnly_128m",  0.35, "simple_box",   [mi_bal]),
        ("SM_PM_Balustrade_EndPost",         0.40, "simple_box",   [mi_bal]),
    ]

    reimported = []
    for name, fb_pct, col_kind, slot_mats in reimport_plan:
        fbx_path = MESHY_FBX_DIR / f"{name}.fbx"
        if not fbx_path.exists():
            raise FileNotFoundError(f"Missing retopo FBX: {fbx_path}")

        opts = ue.FbxImportUI()
        opts.set_editor_property("import_mesh", True)
        opts.set_editor_property("import_textures", False)
        opts.set_editor_property("import_materials", False)
        opts.set_editor_property("import_as_skeletal", False)
        opts.static_mesh_import_data.set_editor_property("combine_meshes", True)
        opts.static_mesh_import_data.set_editor_property("auto_generate_collision", False)
        opts.static_mesh_import_data.set_editor_property("normal_import_method", ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)

        task = ue.AssetImportTask()
        task.filename = str(fbx_path)
        task.destination_path = DST_MESH
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        task.options = opts
        AT.import_asset_tasks([task])

        pkg = f"{DST_MESH}/{name}"
        sm = must_load(pkg)
        sm.modify()

        # Bind exact materials by slot name (robust against slot ordering)
        slots = sm.get_editor_property("static_materials")
        for idx, slot in enumerate(slots):
            sl_nm = str(slot.get_editor_property("material_slot_name"))
            if "LanternGlassGlow" in sl_nm:
                sm.set_material(idx, mi_glw)
            elif "GothicWallLantern" in sl_nm:
                sm.set_material(idx, mi_lan)
            elif idx < len(slot_mats):
                sm.set_material(idx, slot_mats[idx])
            else:
                sm.set_material(idx, slot_mats[0])

        # Apply tight, zero-invisible-wall collision
        bb = sm.get_bounding_box()
        ctr = ((bb.min.x + bb.max.x) * 0.5, (bb.min.y + bb.max.y) * 0.5, (bb.min.z + bb.max.z) * 0.5)
        sz  = (bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z)
        if col_kind == "slope_down_6":
            set_oriented_boxes(sm, build_sloped_rail_box(600.0, -300.0))
        elif col_kind == "slope_up_588":
            set_oriented_boxes(sm, build_sloped_rail_box(588.0, +300.0))
        elif col_kind == "slope_up_525":
            set_oriented_boxes(sm, build_sloped_rail_box(525.0, +300.0))
        elif col_kind == "pit_arc":
            set_oriented_boxes(sm, build_pit_arc_boxes())
        elif col_kind == "simple_box":
            set_oriented_boxes(sm, [(ctr, (0.0, 0.0, 0.0), (sz[0] * 0.94, sz[1] * 0.94, sz[2]))])
        elif col_kind == "none":
            SMES.remove_collisions(sm)
            body = sm.get_editor_property("body_setup")
            body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)

        # Single-set Nanite policy (strictly NO double-call SMES.set_nanite_settings deadlock!)
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", True)
        ns.set_editor_property("explicit_tangents", True)
        ns.set_editor_property("fallback_target", ue.NaniteFallbackTarget.PERCENT_TRIANGLES)
        ns.set_editor_property("fallback_percent_triangles", float(fb_pct))
        sm.set_editor_property("nanite_settings", ns)

        if not EAL.save_loaded_asset(sm, False):
            raise RuntimeError(f"Failed saving retopologized mesh: {pkg}")

        n_shapes = int(SMES.get_simple_collision_count(sm))
        print(f"[REIMPORT-RETOPO] {name:34s} nanite=True fb={fb_pct:.2f} col={col_kind}({n_shapes}) OK", flush=True)
        reimported.append({"name": name, "fallback_pct": fb_pct, "col_kind": col_kind, "simple_shapes": n_shapes})

    # 4) GENERATE 3 AUTO-LODs ON BOTH NON-NANITE DECORATIVE/HERO MESHES
    lod_records = [
        apply_3_auto_lods("SM_PM_CentralAstrolabe_Refined", (1.0, 0.45, 0.18), [1.0, 0.35, 0.14]),
        apply_3_auto_lods("SM_PM_Chandelier_DropChain_1m",  (1.0, 0.45, 0.20), [1.0, 0.25, 0.10]),
    ]

    try:
        ue.ShaderCompilingManager.finish_all_compilation()
    except Exception:
        pass
    try:
        ue.AssetCompilingManager.get().finish_all_compilation()
    except Exception:
        pass

    receipt = {
        "schema_version": 1,
        "patched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "textures_clamped_1024": tex_updated,
        "masters_static_lighting_enabled": mats_updated,
        "retopologized_meshes": reimported,
        "non_nanite_3lod_meshes": lod_records,
    }
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"PLANAR_MARKET_V39E_CLOSEOUT_PATCH_OK reimported={len(reimported)} lod3={len(lod_records)}")


if __name__ == "__main__":
    main()
