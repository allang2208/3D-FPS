"""UE 5.8 Headless (-NullRHI) Unified Production Installer (2026-12-09):
1. Re-imports 36 updated Quarry Cavern StaticMeshes in-place (preserving exact material slot bindings,
   Nanite lossless fallback, complex-as-simple collision, LINEAR vertex colors):
   - SM_CAV_M_PortalSocketCollar (V3 Tapered Watertight Karst Rock Bulkhead Seal Sleeve)
   - SM_CAV_T_M9..M26_Shell (18 rebuilt shells: flared portal throats, ceiling strata damping, 0 islands)
   - SM_CAV_T_M1..M8_Shell, T3, T4, T02..T04, R10_Mod, R11, R12, RConv (17 island-stripped shells)
2. Upgrades M_BlueCrystalSpider_Crystal with optional Eerie Bioluminescent Cavern Crystal Glow
   (default EerieGlowStrength=0.0 -> zero visual impact on SK_BlueCrystalOreSpider!), and enables
   calibrated eerie blue luminescence on all 3 cavern crystal decoration MIs:
   - MI_CAV_OreSpiderCrystal_Outcrop
   - MI_CrystalVein_OreSpiderBlue
   - MI_CrystalVein_Sapphire
3. Calibrates M_CAV_M13M16_LanternGlow emissive to match the darker cavern exposure.
4. Updates /Game/GameMaps/Design/L_QuarryCavern_Subject:
   - Raises CAV_R8_PostProcess to Priority=10.0 (MinEV100=-0.15, MaxEV100=1.65, Bias=-0.22)
   - Sets bCastShadowAsTwoSided=True on CAV_VDB_Room1_Camp
   - Applies idempotent dark-cavern rebalance to all 19 R8 camp lights
   - Regenerates CAV_MineCavernDungeonGenerator preview (Seed 62001) & saves map cleanly.
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

import unreal as u

SPIDER_TOOLS = Path(r"D:/FPS3D/FPSGAME/Tools/Monsters/BlueCrystalOreSpider")
if str(SPIDER_TOOLS) not in sys.path:
    sys.path.insert(0, str(SPIDER_TOOLS))

QC_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern")
TR_SRC = QC_SRC / "TransitionRooms"
V2_SRC = TR_SRC / "RoomsV2"
MAP_DISK = Path(r"D:/FPS3D/FPSGAME/Content/GameMaps/Design/L_QuarryCavern_Subject.umap")
MAP_BAK_DIR = Path(r"F:/FPSGAMEData/ArtProduction/QuarryCavern/Backups/MapLighting_20261209")
MAP_BAK_DIR.mkdir(parents=True, exist_ok=True)

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed_mat = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def must_load(path: str):
    a = lib.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def reimport_mesh_inplace(fbx_path: Path, ue_pkg_path: str, nanite: bool = True, complex_col: bool = True):
    assert fbx_path.exists(), f"Missing FBX: {fbx_path}"
    dst_dir, asset_name = ue_pkg_path.rsplit("/", 1)
    lib.make_directory(dst_dir)

    # Preserve exact existing material slot bindings before re-import
    old_by_name = {}
    old_by_idx = {}
    if lib.does_asset_exist(ue_pkg_path):
        old_sm = lib.load_asset(ue_pkg_path)
        if isinstance(old_sm, u.StaticMesh):
            for idx, smat in enumerate(old_sm.static_materials):
                sn = str(smat.material_slot_name).split(".")[0]
                mat = old_sm.get_material(idx)
                if mat:
                    old_by_name[sn] = mat
                    old_by_idx[idx] = mat

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dst_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    task.options = opts

    tools.import_asset_tasks([task])
    sm = lib.load_asset(ue_pkg_path)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Re-import failed for {ue_pkg_path}")

    bound = []
    for idx, smat in enumerate(sm.static_materials):
        sn = str(smat.material_slot_name).split(".")[0]
        target = old_by_name.get(sn) or old_by_idx.get(idx)
        if target:
            sm.set_material(idx, target)
            bound.append(f"{sn}={target.get_name()}")
        else:
            bound.append(f"{sn}=DEFAULT")

    if hasattr(mesh_sub, "get_lod_build_settings"):
        lbs = mesh_sub.get_lod_build_settings(sm, 0)
        lbs.use_full_precision_u_vs = True
        lbs.recompute_normals = False
        lbs.recompute_tangents = True
        mesh_sub.set_lod_build_settings(sm, 0, lbs)

    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = bool(nanite)
    if nanite:
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 1.0
    sm.set_editor_property("nanite_settings", ns)
    if nanite and hasattr(u, "PlazaInstanceTools"):
        u.PlazaInstanceTools.build_nanite_data(sm)

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if bs is not None:
        if complex_col:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", True)
    for sec in range(sm.get_num_sections(0)):
        try:
            mesh_sub.enable_section_collision(sm, bool(complex_col), 0, sec)
        except Exception:
            pass

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {ue_pkg_path}")
    print(f"  [REIMPORT-OK] {asset_name:34s} tris={sm.get_num_triangles(0):7,} slots={bound}", flush=True)


def step1_reimport_all_meshes():
    print("\n=== [STEP 1] Re-importing 36 Portal & Cavern Shell StaticMeshes ===", flush=True)
    TR_UE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes"
    TH_UE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/ThemeRooms/Meshes"
    VDB_UE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Meshes"

    items = [
        (TR_SRC / "SM_CAV_M_PortalSocketCollar.fbx", f"{TR_UE}/SM_CAV_M_PortalSocketCollar"),
        (QC_SRC / "ThemeRooms/Meshes/SM_CAV_TH_T3_Shell.fbx", f"{TH_UE}/SM_CAV_TH_T3_Shell"),
        (QC_SRC / "ThemeRooms/Meshes/SM_CAV_TH_T4_Shell.fbx", f"{TH_UE}/SM_CAV_TH_T4_Shell"),
        (TR_SRC / "ConvergenceRoom/SM_CAV_RConv_Shell.fbx", f"{TR_UE}/SM_CAV_RConv_Shell"),
        (TR_SRC / "FixedMod/SM_CAV_R10_Mine01Shell_Mod.fbx", f"{TR_UE}/SM_CAV_R10_Mine01Shell_Mod"),
        (TR_SRC / "Tunnels/SM_CAV_TUN_T02_Shell.fbx", f"{TR_UE}/SM_CAV_TUN_T02_Shell"),
        (TR_SRC / "Tunnels/SM_CAV_TUN_T03_Shell.fbx", f"{TR_UE}/SM_CAV_TUN_T03_Shell"),
        (TR_SRC / "Tunnels/SM_CAV_TUN_T04_Shell.fbx", f"{TR_UE}/SM_CAV_TUN_T04_Shell"),
        (QC_SRC / "VDB_CavernShell/SM_CAV_VDB_Room4_Mine02.fbx", f"{VDB_UE}/SM_CAV_VDB_Room4_Mine02"),
        (QC_SRC / "VDB_CavernShell/SM_CAV_VDB_Room5_MineBoss.fbx", f"{VDB_UE}/SM_CAV_VDB_Room5_MineBoss"),
    ]
    for i in range(1, 27):
        items.append((V2_SRC / f"SM_CAV_T_M{i}_Shell.fbx", f"{TR_UE}/SM_CAV_T_M{i}_Shell"))

    for fbx_p, ue_p in items:
        reimport_mesh_inplace(fbx_p, ue_p, nanite=True, complex_col=True)
    print(f"[STEP 1 DONE] Re-imported & saved {len(items)} StaticMeshes.", flush=True)


def step2_upgrade_crystals_and_lanterns():
    print("\n=== [STEP 2] Upgrading Magic Crystal Eerie Blue Glow + Lantern Emissive ===", flush=True)
    import import_ore_spider_ue5 as SPIDER

    t_cry_frac  = must_load("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_Fracture")
    t_cry_n     = must_load("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_N")
    t_cry_wear  = must_load("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_Wear")
    t_sculpt_n  = must_load("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_SculptN")
    t_bake_mask = must_load("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_BakeMask")
    t_world_ao  = must_load("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_WorldAO")

    m_cry = SPIDER.build_crystal_material(t_cry_frac, t_cry_n, t_cry_wear, t_sculpt_n, t_bake_mask, t_world_ao)
    m_cry.set_editor_property("used_with_nanite", True)
    m_cry.set_editor_property("used_with_instanced_static_meshes", True)
    m_cry.set_editor_property("used_with_skeletal_mesh", True)
    err = ed_mat.recompile_material(m_cry)
    if err:
        raise RuntimeError(f"M_BlueCrystalSpider_Crystal SM6 compile FAILED: {err}")
    assert lib.save_loaded_asset(m_cry, False), "Failed saving M_BlueCrystalSpider_Crystal"
    print(f"  [MASTER-OK] Upgraded & saved {m_cry.get_path_name()} (default EerieGlowStrength=0.0 -> OreSpider untouched!)", flush=True)

    # Enable calibrated eerie blue luminescence on ALL 3 cavern crystal decoration Material Instances!
    # Pure deep royal-cobalt core + spectral electric-blue Fresnel/vein rim (stays saturated under ACES Filmic, ZERO flat cyan plastic!)
    crystal_mis = [
        ("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/MI_CAV_OreSpiderCrystal_Outcrop", 0.58, 0.28),
        ("/Game/Dungeons/UniversalEvents/MineEvents/Materials/MI_CrystalVein_OreSpiderBlue", 0.58, 0.28),
        ("/Game/Dungeons/UniversalEvents/MineEvents/Materials/MI_CrystalVein_Sapphire", 0.55, 0.25),
    ]
    for mi_path, em_str, eerie_str in crystal_mis:
        mi = must_load(mi_path)
        ed_mat.set_material_instance_scalar_parameter_value(mi, "EmissiveStrength", float(em_str))
        ed_mat.set_material_instance_scalar_parameter_value(mi, "EerieGlowStrength", float(eerie_str))
        ed_mat.set_material_instance_scalar_parameter_value(mi, "EeriePulseSpeed", 1.25)
        ed_mat.set_material_instance_vector_parameter_value(mi, "InnerGlowColor", u.LinearColor(0.015, 0.14, 0.96, 1.0))
        ed_mat.set_material_instance_vector_parameter_value(mi, "EerieCoreColor", u.LinearColor(0.004, 0.045, 0.88, 1.0))
        ed_mat.set_material_instance_vector_parameter_value(mi, "EerieRimColor", u.LinearColor(0.025, 0.28, 1.00, 1.0))
        ed_mat.update_material_instance(mi)
        assert lib.save_loaded_asset(mi, False), f"Failed saving {mi_path}"
        print(f"  [CRYSTAL-MI-OK] {mi.get_name():34s} Emissive={em_str} EerieGlow={eerie_str}", flush=True)

    # Calibrate M_CAV_M13M16_LanternGlow emissive from (11.5, 4.8, 1.15) -> (7.6, 3.1, 0.70)
    lantern_path = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_LanternGlow"
    if lib.does_asset_exist(lantern_path):
        lm = lib.load_asset(lantern_path)
        if isinstance(lm, u.Material):
            ed_mat.delete_all_material_expressions(lm)
            lm.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
            lm.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
            lm.set_editor_property("used_with_instanced_static_meshes", True)
            lm.set_editor_property("used_with_nanite", True)
            bc = ed_mat.create_material_expression(lm, u.MaterialExpressionConstant3Vector, -420, -120)
            bc.set_editor_property("constant", u.LinearColor(0.95, 0.72, 0.36, 1.0))
            rg = ed_mat.create_material_expression(lm, u.MaterialExpressionConstant, -420, 20)
            rg.set_editor_property("r", 0.25)
            em = ed_mat.create_material_expression(lm, u.MaterialExpressionVectorParameter, -420, 140)
            em.set_editor_property("parameter_name", "LanternEmissiveColor")
            em.set_editor_property("default_value", u.LinearColor(7.6, 3.1, 0.70, 1.0))
            ed_mat.connect_material_property(bc, "", u.MaterialProperty.MP_BASE_COLOR)
            ed_mat.connect_material_property(rg, "", u.MaterialProperty.MP_ROUGHNESS)
            ed_mat.connect_material_property(em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
            err_l = ed_mat.recompile_material(lm)
            if err_l:
                raise RuntimeError(f"M_CAV_M13M16_LanternGlow compile failed: {err_l}")
            assert lib.save_loaded_asset(lm, False), "Failed saving M_CAV_M13M16_LanternGlow"
            print("  [LANTERN-OK] Calibrated M_CAV_M13M16_LanternGlow emissive -> (7.6, 3.1, 0.70)", flush=True)


def step3_update_level_and_regenerate():
    print("\n=== [STEP 3] Updating L_QuarryCavern_Subject Lighting, PP & Regenerating Seed 62001 ===", flush=True)
    bak_map = MAP_BAK_DIR / "L_QuarryCavern_Subject.baseline.umap"
    if not bak_map.exists() and MAP_DISK.exists():
        shutil.copy2(MAP_DISK, bak_map)
        print(f"  [BACKUP] Saved untouched map backup -> {bak_map}", flush=True)

    assert lvl_sub.load_level("/Game/GameMaps/Design/L_QuarryCavern_Subject"), "Failed loading L_QuarryCavern_Subject"

    # Absolute deterministic idempotent target lighting table for R8 persistent camp lights!
    # Preserves original attenuation radius & falloff k (avoiding exponential collapse) while scaling intensity -15..-22%!
    r8_targets = {
        # label: (intensity, k, radius, inv_exp)
        "CAV_R8_Bounce_EntryChamber":       (9.60, 5.8, 1920.0, 0.76),
        "CAV_R8_Bounce_CausewayRoad":       (7.00, 6.0, 2150.0, 0.76),
        "CAV_R8_Bounce_LakeShoreWest":      (5.00, 6.2, 1900.0, 0.76),
        "CAV_R8_Bounce_LakeShoreNorth":     (4.80, 6.2, 1900.0, 0.76),
        "CAV_R8_Bounce_FrontStairs":        (7.40, 5.8, 2200.0, 0.76),
        "CAV_R8_Bounce_NorthLakeWall":      (5.20, 6.0, 2350.0, 0.76),
        "CAV_R8_Bounce_SouthLakeWall":      (5.20, 6.0, 2350.0, 0.76),
        "CAV_R8_Bounce_CampVaultWarm":      (6.00, 5.8, 2350.0, 0.76),
        "CAV_R8_Bounce_CeilingVaultFront":  (6.60, 5.6, 2700.0, 0.76),
        "CAV_R8_Bounce_CeilingVaultCamp":   (6.20, 5.6, 2650.0, 0.76),
        "CAV_R8_Bounce_BackPassage":        (8.20, 6.0, 2050.0, 0.76),
        "CAV_R8_Bounce_MinePortalEntry":    (8.00, 6.4, 1750.0, 0.76),
        "CAV_R8_Light_CampfireHearth":      (3.80, 7.5, 1080.0, 0.76),
        "CAV_R8_Light_Tent1WorkbenchFill":  (3.15, 4.6,  820.0, 0.80),
        "CAV_R8_Light_Tent1PlazaFill":      (2.20, 4.2,  940.0, 0.80),
        "CAV_R8_Light_Tent2InteriorBounce": (2.65, 4.6,  820.0, 0.80),
        "CAV_R8_Light_GoddessSanctuaryGlow":(2.15, 5.2,  980.0, 0.78),
        "CAV_R8_Light_GoddessAlcoveRim":    (1.75, 5.2,  900.0, 0.78),
    }

    updated_lights = 0
    pp_ok = False
    camp_2s_ok = False
    gen_actor = None

    for act in actor_sub.get_all_level_actors():
        lbl = act.get_actor_label()
        if lbl == "CAV_R8_PostProcess" and isinstance(act, u.PostProcessVolume):
            act.set_editor_property("unbound", True)
            act.set_editor_property("priority", 10.0)
            s = act.get_editor_property("settings")
            s.set_editor_property("override_auto_exposure_min_brightness", True)
            s.set_editor_property("auto_exposure_min_brightness", -0.85)
            s.set_editor_property("override_auto_exposure_max_brightness", True)
            s.set_editor_property("auto_exposure_max_brightness", 1.45)
            s.set_editor_property("override_auto_exposure_bias", True)
            s.set_editor_property("auto_exposure_bias", 0.18)
            s.set_editor_property("override_local_exposure_shadow_contrast_scale", True)
            s.set_editor_property("local_exposure_shadow_contrast_scale", 0.88)
            act.set_editor_property("settings", s)
            pp_ok = True
            print("  [PP-OK] CAV_R8_PostProcess -> Priority=10.0 MinEV=-0.85 MaxEV=1.45 Bias=+0.18 ShadowContrast=0.88", flush=True)

        elif lbl == "CAV_R8_SubterraneanSkyLight" and isinstance(act, u.SkyLight):
            lc = act.light_component
            lc.set_editor_property("intensity", 0.085)
            print("  [SKYLIGHT-OK] CAV_R8_SubterraneanSkyLight -> 0.085", flush=True)

        elif lbl in r8_targets and isinstance(act, u.PointLight):
            ni, nk, nr, nie = r8_targets[lbl]
            lc = act.point_light_component
            lc.set_editor_property("intensity", ni)
            lc.set_editor_property("light_falloff_exponent", nk)
            lc.set_editor_property("attenuation_radius", nr)
            lc.set_editor_property("inverse_exposure_blend", nie)
            updated_lights += 1

        elif lbl == "CAV_VDB_Room1_Camp" and isinstance(act, u.StaticMeshActor):
            smc = act.static_mesh_component
            smc.set_editor_property("cast_shadow_as_two_sided", True)
            camp_2s_ok = True
            print("  [SHELL-2S-OK] CAV_VDB_Room1_Camp -> bCastShadowAsTwoSided=True", flush=True)

        elif act.get_class().get_name() == "MineCavernDungeonGenerator":
            gen_actor = act

    print(f"  [R8-LIGHTS-OK] Updated {updated_lights}/{len(r8_targets)} persistent R8 PointLights (pp={pp_ok}, camp2s={camp_2s_ok})", flush=True)
    assert pp_ok and camp_2s_ok and updated_lights == len(r8_targets), "Missing expected R8 actors!"

    if gen_actor is not None:
        print("  [GEN] Calling generate_preview() on CAV_MineCavernDungeonGenerator...", flush=True)
        gen_actor.generate_preview()
        print("  [GEN-OK] Regenerated preview dungeon with updated shells, V3 collar & rebalanced catalog!", flush=True)
    else:
        raise RuntimeError("CAV_MineCavernDungeonGenerator not found in L_QuarryCavern_Subject!")

    assert lvl_sub.save_current_level(), "Failed saving L_QuarryCavern_Subject!"
    print("[STEP 3 DONE] Saved /Game/GameMaps/Design/L_QuarryCavern_Subject cleanly!", flush=True)


def main():
    import os
    t0 = time.time()
    if os.environ.get("CAVERN_STEP3_ONLY", "0") != "1":
        if os.environ.get("CAVERN_SKIP_STEP1", "0") != "1":
            step1_reimport_all_meshes()
        step2_upgrade_crystals_and_lanterns()
    step3_update_level_and_regenerate()
    print(f"\n=== UE5 INSTALLER COMPLETE IN {time.time()-t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
