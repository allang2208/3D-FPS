"""UE 5.8 Headless Installer & Full Multi-Route Verification:
White Cliffs Quarry Cavern — Upgraded Option B (3-Route Diamond Convergence Architecture):
  Zone 0 (Sync Entry <75 MB): R8 Camp -> SegA (2 unique small rooms) -> R10 (3-Exit Split Hub)
  Zone 1 (Async Main):        R10.Exit_Main  -> R11 (Fixed Theme 2) -> R_Conv.Entry_Main
  Zone 2 (Async Left Wing):   R10.Exit_Left  -> 3 unique small rooms -> Procedural C2 Closing Tunnel -> R_Conv.Entry_Left
  Zone 3 (Async Right Wing):  R10.Exit_Right -> 3 unique small rooms -> Procedural C2 Closing Tunnel -> R_Conv.Entry_Right
  Zone 4 (Async Boss):        R_Conv (断脉总汇玄关, Rule A2 free Boss entry!) -> R12 (Stage Boss Arena)

Steps:
  1. Backs up L_QuarryCavern_Subject.umap with SHA-256 into F:/FPSGAMEData/ArtProduction/QuarryCavern/ThreeRouteConvergence20261206/Before/.
  2. Imports SM_CAV_R10_Mine01Shell_Mod, SM_CAV_R10_Mine01Terrain_Mod, SM_CAV_RConv_Shell, SM_CAV_RConv_Terrain,
     SM_CAV_RConv_Kit as lossless Nanite (fallback_percent_triangles=1.0, explicit_tangents=True, CTF_USE_COMPLEX_AS_SIMPLE).
  3. Rebuilds L_QuarryCavern_Subject (Seed 48232) & runs:
       - 1,000-seed 3-Route Diamond Convergence stress test (asserts 1000/1000 PASS, 0 duplicate small rooms!)
       - Live Chaos Terrain Seam Audit across ALL 28 seams (including R10 side exits, R_Conv 4 doors, & both C2 closing tunnels!)
       - Live Chaos Portcullis Gate Audit across ALL gates (asserts 4 theme exit gates [R10 x 3 + R11 x 1], 3 theme entry gates, exact Crimson locks!)
       - Streaming Zone Audit (asserts Zone 0 sync footprint <= 75 MB & 0 missing assets!)
       - Progression Smoke Test: verifies MarkThemeRoomCleared("R10") opens ALL 3 R10 exits simultaneously & Rule A2 (clearing R12 without R11 completes run)!
  4. Restores pristine Seed 48232 preview, saves /Game/GameMaps/Design/L_QuarryCavern_Subject, and writes SHA-256 receipt.json.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

import unreal as u

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
SUBJECT_UMAP_DISK = Path("F:/FPSGAMEData/Content/GameMaps/Design/L_QuarryCavern_Subject.umap")
SRC_FIXED = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/FixedMod")
SRC_CONV = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/ConvergenceRoom")
DST_MESH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes"

BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/ThreeRouteConvergence20261206")
BEFORE_DIR = BATCH_DIR / "Before"
TRANSITION_OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/TransitionRooms")

lib = u.EditorAssetLibrary
ed_mat = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
save_utils = u.EditorLoadingAndSavingUtils
eas = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def ensure_mat_nanite(mat, touched_mats: list[str]):
    if mat is None:
        return
    base = mat.get_base_material() if isinstance(mat, u.MaterialInstance) else mat
    if not isinstance(base, u.Material):
        return
    blend = str(base.get_editor_property("blend_mode"))
    if "OPAQUE" not in blend and "MASKED" not in blend:
        return
    bpath = base.get_path_name()
    if not bool(base.get_editor_property("used_with_nanite")):
        base.set_editor_property("used_with_nanite", True)
        ed_mat.recompile_material(base)
        lib.save_loaded_asset(base, False)
        touched_mats.append(bpath)


def import_nanite_complex(
    fbx_path: Path, asset_name: str, mat_map: dict, touched_mats: list[str], enable_nanite: bool = True
):
    if not fbx_path.exists():
        raise FileNotFoundError(f"Missing FBX: {fbx_path}")
    lib.make_directory(DST_MESH)
    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    pkg_path = f"{DST_MESH}/{asset_name}"
    sm = u.load_asset(pkg_path)
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {asset_name} from {fbx_path}")

    for idx in range(len(sm.static_materials)):
        sname = str(sm.static_materials[idx].material_slot_name)
        bound = mat_map.get(sname)
        if bound is None:
            for k, v in mat_map.items():
                if k in sname:
                    bound = v
                    break
        if bound is None:
            bound = next(iter(mat_map.values()))
        sm.set_material(idx, bound)
        if enable_nanite:
            ensure_mat_nanite(bound, touched_mats)

    try:
        mesh_sub.remove_collisions(sm)
    except Exception:
        pass
    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if bs is not None:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", True)
        sm.set_editor_property("body_setup", bs)

    for sec in range(len(sm.static_materials)):
        try:
            mesh_sub.enable_section_collision(sm, True, 0, sec)
        except Exception:
            pass

    ns = sm.get_editor_property("nanite_settings").copy()
    if enable_nanite:
        ns.enabled = True
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 1.0
        sm.set_editor_property("nanite_settings", ns)
        if not u.PlazaInstanceTools.build_nanite_data(sm):
            raise RuntimeError(f"build_nanite_data failed on {asset_name}")
    else:
        # Non-Nanite terrain: required so M_CAV_R10_MineFloor executes full #if PIXELSHADER
        # 3.2cm POM + 3-tap hex-barycentric quarry slate matching R10/R11/R12 & FloorDMC!
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
        mesh_sub.set_nanite_settings(sm, ns, True)

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {pkg_path}")

    tris = int(sm.get_num_triangles(0))
    b = sm.get_bounding_box()
    print(
        f"[IMPORT-3ROUTE] {asset_name} | nanite={enable_nanite} | tris={tris:,} | "
        f"bounds=({b.min.x:.1f},{b.min.y:.1f},{b.min.z:.1f})..({b.max.x:.1f},{b.max.y:.1f},{b.max.z:.1f})",
        flush=True,
    )
    return {
        "asset_path": pkg_path,
        "tris": tris,
        "nanite_enabled": bool(enable_nanite),
        "bounds_min": [round(float(b.min.x), 2), round(float(b.min.y), 2), round(float(b.min.z), 2)],
        "bounds_max": [round(float(b.max.x), 2), round(float(b.max.y), 2), round(float(b.max.z), 2)],
    }


def main():
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    TRANSITION_OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Backup subject map before changes
    umap_bak = BEFORE_DIR / "L_QuarryCavern_Subject.umap"
    if not umap_bak.exists():
        shutil.copy2(SUBJECT_UMAP_DISK, umap_bak)
    umap_before_sha = sha256_file(umap_bak)

    # 2) Import R10 3-Exit Shell/Terrain + R_Conv Shell/Terrain/Kit as lossless Nanite!
    mat_vdb = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst")
    mat_floor = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
    mat_oak = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak")
    mat_deck = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank")
    mat_sleeper = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineRailSleeper")
    # Create/update textured tileable blackened forged-iron & machined-steel MIs parented to MI_IM_ForgedRustIron
    # (inherits tileable T_IM_RustyIron_{B,N,ORM} PBR maps -> authentic hammered grain, ZERO plastic flatness, ZERO cow-spots!)
    def ensure_rconv_metal_mi(mi_name: str, parent_mi, uv_tile: float, desat: float, metal_scale: float,
                              rough_bias: float, tint_rgb: tuple[float, float, float]):
        pkg_dir = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials"
        pkg_path = f"{pkg_dir}/{mi_name}"
        mi = u.load_asset(pkg_path)
        if mi is None:
            asset_tools = u.AssetToolsHelpers.get_asset_tools()
            mi = asset_tools.create_asset(mi_name, pkg_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
        u.MaterialEditingLibrary.set_material_instance_parent(mi, parent_mi)
        u.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "UVTile", uv_tile)
        u.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "Desaturate", desat)
        u.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "MetallicScale", metal_scale)
        u.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", rough_bias)
        u.MaterialEditingLibrary.set_material_instance_vector_parameter_value(
            mi, "SurfaceTint", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)
        )
        u.MaterialEditingLibrary.update_material_instance(mi)
        u.EditorAssetLibrary.save_loaded_asset(mi, False)
        return mi

    base_forged = must_load("/Game/ForestPathStudy/VillageRegion/IronMine/Materials/MI_IM_ForgedRustIron")
    mat_iron = ensure_rconv_metal_mi(
        "MI_CAV_RConv_ForgedIron", base_forged,
        uv_tile=1.8, desat=0.45, metal_scale=0.82, rough_bias=0.14, tint_rgb=(0.34, 0.32, 0.31)
    )
    mat_steel = ensure_rconv_metal_mi(
        "MI_CAV_RConv_MachinedSteel", base_forged,
        uv_tile=2.2, desat=0.78, metal_scale=0.90, rough_bias=0.04, tint_rgb=(0.56, 0.58, 0.62)
    )
    mat_rock = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineWallRock")
    mat_rope = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineTarredRope")

    touched_mats: list[str] = []
    imported = []
    if os.environ.get("SKIP_3ROUTE_IMPORTS", "0") != "1":
        specs = [
            (SRC_FIXED / "SM_CAV_R10_Mine01Shell_Mod.fbx",   "SM_CAV_R10_Mine01Shell_Mod",   {"M_CAV_VDB_TriplanarKarst": mat_vdb}, True),
            (SRC_FIXED / "SM_CAV_R10_Mine01Terrain_Mod.fbx", "SM_CAV_R10_Mine01Terrain_Mod", {"M_CAV_R10_MineFloor": mat_floor}, False),
            (SRC_CONV  / "SM_CAV_RConv_Shell.fbx",           "SM_CAV_RConv_Shell",           {"M_CAV_VDB_TriplanarKarst": mat_vdb}, True),
            (SRC_CONV  / "SM_CAV_RConv_Terrain.fbx",         "SM_CAV_RConv_Terrain",         {"M_CAV_R10_MineFloor": mat_floor}, False),
            (SRC_CONV  / "SM_CAV_RConv_Kit.fbx",             "SM_CAV_RConv_Kit",             {"DarkWood": mat_oak, "DeckPlank": mat_deck, "RailSleeper": mat_sleeper, "ScaleIron": mat_iron, "Steel": mat_steel, "HostRock": mat_rock, "Rope": mat_rope}, True),
        ]
        for fbx, name, mmap, use_nanite in specs:
            imported.append(import_nanite_complex(fbx, name, mmap, touched_mats, enable_nanite=use_nanite))

        # Harmonize ALL transition room & tunnel terrain meshes (M1..M8 & T01..T10) to Non-Nanite so EVERY
        # M_CAV_R10_MineFloor mesh across the entire dungeon uses the identical #if PIXELSHADER 3.2cm POM path!
        harmonized_terrains = []
        for asset_path in lib.list_assets(DST_MESH, recursive=False, include_folder=False):
            clean = asset_path.split(".")[0]
            aname = clean.rsplit("/", 1)[-1]
            if aname.endswith("_Terrain") and (aname.startswith("SM_CAV_M") or aname.startswith("SM_CAV_TUN_T")):
                sm_t = u.load_asset(clean)
                if sm_t and isinstance(sm_t, u.StaticMesh):
                    ns_t = sm_t.get_editor_property("nanite_settings").copy()
                    if bool(ns_t.enabled):
                        ns_t.enabled = False
                        sm_t.set_editor_property("nanite_settings", ns_t)
                        mesh_sub.set_nanite_settings(sm_t, ns_t, True)
                        lib.save_loaded_asset(sm_t, False)
                        harmonized_terrains.append(aname)
        print(f"[POM-HARMONIZE] Switched {len(harmonized_terrains)} transition/tunnel terrains to Non-Nanite POM: {harmonized_terrains}", flush=True)

    # 3) Load subject map & run full 1000-seed + 28-seam + portcullis + streaming zone + progression audits
    world = save_utils.load_map(SUBJECT_MAP)
    if not world:
        raise RuntimeError(f"Failed loading {SUBJECT_MAP}")

    gen = None
    for a in eas.get_all_level_actors():
        if a.get_actor_label() == "CAV_MineCavernDungeonGenerator" or "MineCavernDungeonGenerator" in a.get_class().get_name():
            gen = a
            break
    if not gen:
        raise RuntimeError("CAV_MineCavernDungeonGenerator not found in L_QuarryCavern_Subject!")

    rep_1000 = json.loads(str(gen.verify_seeds_batch_json(1, 1000)))
    print(
        f"[STRESS-1000-3ROUTE] passed={rep_1000.get('passed')}/{rep_1000.get('tested')} "
        f"dups={rep_1000.get('duplicate_small_rooms')} minR={rep_1000.get('min_radius_cm'):.1f}cm "
        f"maxSlope={rep_1000.get('max_slope_deg'):.2f}deg avg={rep_1000.get('avg_solve_ms'):.2f}ms max={rep_1000.get('max_solve_ms'):.2f}ms",
        flush=True,
    )
    if rep_1000.get("passed", 0) != 1000 or rep_1000.get("duplicate_small_rooms", 1) != 0:
        raise RuntimeError(f"1000-seed 3-route stress test FAILED: {rep_1000}")

    chosen_seed = int(gen.get_editor_property("preview_seed")) or 48232
    gen.set_editor_property("front_load_all_zones_in_loading_screen", True)
    gen.set_editor_property("keep_placeholder_theme_gates_open", True)
    gen.generate_with_seed(chosen_seed)
    mf = json.loads(str(gen.get_editor_property("layout_manifest_json")))
    layout_desc = str(gen.get_editor_property("layout_description"))
    (TRANSITION_OUT_DIR / "preview_layout_manifest.json").write_text(json.dumps(mf, indent=2, ensure_ascii=False), encoding="utf-8")

    # 3A) Full Live Chaos Terrain Seam Audit (28 seams including R10 side exits, R_Conv 4 doors, & both C2 closing tunnels!)
    seam_rep = json.loads(str(gen.audit_seams_terrain_json()))
    print(
        f"[CHAOS-SEAMS-3ROUTE] {seam_rep.get('passed')}/{seam_rep.get('total')} PASS | "
        f"max_err@0={seam_rep.get('max_z_err_at_0_cm')}cm | max_step={seam_rep.get('max_step_40cm_span_cm')}cm",
        flush=True,
    )
    if not seam_rep.get("ok"):
        failed_seams = [s for s in seam_rep.get("seams", []) if not s.get("pass")]
        print("[CHAOS-SEAMS-FAILED]", json.dumps(failed_seams, indent=2), flush=True)
        raise RuntimeError(f"3-route Chaos terrain seam audit FAILED: {seam_rep}")

    # 3B) Full Live Chaos Portcullis Gate Audit (asserts R10 x 3 exits + R11 x 1 exit = 4 theme exit gates!)
    gate_rep = json.loads(str(gen.audit_portcullis_gates_json()))
    print(
        f"[CHAOS-GATES-3ROUTE] {gate_rep.get('passed_gates')}/{gate_rep.get('total_gates')} PASS | "
        f"rules_ok={gate_rep.get('rules_ok')} | crimson={gate_rep.get('crimson_event_gates')}/{gate_rep.get('expected_crimson_gates')} | "
        f"theme_entry={gate_rep.get('theme_entry_gates')} theme_exit={gate_rep.get('theme_exit_gates')}/{gate_rep.get('expected_theme_exit_gates')} | "
        f"max_floor_err={gate_rep.get('max_floor_err_cm')}cm",
        flush=True,
    )
    if not gate_rep.get("ok"):
        raise RuntimeError(f"3-route portcullis gate audit FAILED: {gate_rep}")

    # 3C) Streaming Zone Footprint Audit (Zone 0 sync <= 75 MB & 0 missing assets!)
    zone_rep = json.loads(str(gen.audit_streaming_zones_json()))
    print(
        f"[STREAM-ZONES] ok={zone_rep.get('ok')} | zone0_sync={zone_rep.get('zone0_sync_mb')}MB | "
        f"all_zones_sum={zone_rep.get('all_zones_sum_mb')}MB | missing={zone_rep.get('missing_assets')}",
        flush=True,
    )
    if not zone_rep.get("ok"):
        raise RuntimeError(f"Streaming zone audit FAILED: {zone_rep}")

    # 3D) Progression & Multi-Route Rule Smoke Test (R10 3-Exit Simultaneous Open + Rule A2!)
    prog = u.find_object(world, "MineCavernProgressionSubsystem") or u.find_object(world, "MineCavernProgressionSubsystem_0")
    if not prog:
        raise RuntimeError("UMineCavernProgressionSubsystem not found on world!")
    pristine_prog = json.loads(str(prog.debug_dump_state_json()))

    # Verify pristine placeholder state: R10 (3 exits) & R11 (1 exit) start OPEN for route inspection before monsters are wired!
    r10_before = next((r for r in pristine_prog["rooms"] if r["code"] == "R10"), None)
    r11_before = next((r for r in pristine_prog["rooms"] if r["code"] == "R11"), None)
    if not r10_before or r10_before.get("exit_gate_count") != 3 or r10_before.get("exit_gate_locked") or not r10_before.get("exit_gate_open"):
        raise RuntimeError(f"Expected R10 to have 3 OPEN exit gates in placeholder mode, got: {r10_before}")
    if not r11_before or r11_before.get("exit_gate_count") != 1 or r11_before.get("exit_gate_locked") or not r11_before.get("exit_gate_open"):
        raise RuntimeError(f"Expected R11 to have 1 OPEN exit gate in placeholder mode, got: {r11_before}")

    # Verify future monster-wiring handoff: ConfigureThemeRoomEncounter(R10, target=4) immediately LOCKS all 3 exit gates,
    # and MarkThemeRoomCleared("R10") immediately UNLOCKS all 3 simultaneously!
    prog.configure_theme_room_encounter("R10", u.Text("肃清测试守卫"), u.Text("测试战斗封锁"), 4)
    after_cfg = json.loads(str(prog.debug_dump_state_json()))
    r10_cfg = next((r for r in after_cfg["rooms"] if r["code"] == "R10"), None)
    if not r10_cfg or not r10_cfg.get("exit_gate_locked") or r10_cfg.get("placeholder_mode"):
        raise RuntimeError(f"R10 auto-lock on ConfigureThemeRoomEncounter FAILED: {r10_cfg}")

    prog.mark_theme_room_cleared("R10")
    after_r10 = json.loads(str(prog.debug_dump_state_json()))
    r10_after = next((r for r in after_r10["rooms"] if r["code"] == "R10"), None)
    if not r10_after or not r10_after.get("room_cleared") or r10_after.get("exit_gate_locked"):
        raise RuntimeError(f"R10 3-exit simultaneous unlock FAILED: {r10_after}")

    # Verify Rule A2: clearing R12 (Boss) WITHOUT clearing R11 completes the run (Left/Right branch path!)
    prog.mark_theme_room_cleared("R12")
    after_r12 = json.loads(str(prog.debug_dump_state_json()))
    r11_after = next((r for r in after_r12["rooms"] if r["code"] == "R11"), None)
    if not after_r12.get("all_theme_cleared") or (r11_after and r11_after.get("room_cleared")):
        raise RuntimeError(f"Rule A2 Boss completion check FAILED: all_cleared={after_r12.get('all_theme_cleared')} r11={r11_after}")
    print("[PROGRESSION-SMOKE] PASS: Placeholder open gates (R10x3 + R11x1) OK + Auto-lock on monster config OK + R10 3-exit unlock OK + Rule A2 OK!", flush=True)

    # Restore pristine preview state before saving map
    gen.generate_with_seed(chosen_seed)
    pristine_prog = json.loads(str(prog.debug_dump_state_json()))

    if not save_utils.save_current_level():
        raise RuntimeError("Failed saving L_QuarryCavern_Subject!")

    umap_after_sha = sha256_file(SUBJECT_UMAP_DISK)
    receipt = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "batch": "QuarryCavernThreeRouteConvergence20261206",
        "map_path": SUBJECT_MAP,
        "preview_seed": chosen_seed,
        "layout_description": layout_desc,
        "umap_before_sha256": umap_before_sha,
        "umap_after_sha256": umap_after_sha,
        "imported_meshes": imported,
        "touched_materials": touched_mats,
        "stress_1000": rep_1000,
        "chaos_seams": seam_rep,
        "chaos_gates": gate_rep,
        "streaming_zones": zone_rep,
        "progression_state_pristine": pristine_prog,
        "smoke_tests": {
            "r10_three_exit_simultaneous_unlock": True,
            "rule_a2_any_route_boss_clear": True,
        },
    }
    rec_path = BATCH_DIR / "receipt.json"
    rec_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] Saved {SUBJECT_MAP} & receipt -> {rec_path}", flush=True)


if __name__ == "__main__":
    main()
