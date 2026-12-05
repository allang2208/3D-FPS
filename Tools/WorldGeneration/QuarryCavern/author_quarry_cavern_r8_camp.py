"""UE 5.8 Headless Scene Assembler, Legacy Road Cleanup & Lighting Auditor for:
  White Cliffs Quarry Cavern — R8 Dungeon Entry Camp (/Game/GameMaps/Design/L_QuarryCavern_Subject).

Key R8 Upgrades:
  1. FULL ROAD / GROUND UPGRADE & LEGACY DELETION:
     - Uses SM_CAV_R8_CampTerrain + M_CAV_R8_RoadAndCampGround (FPSGAME RoadUpgrade-R48 uneven
       heightfield relief + dry gravel vs wet dark mud & concave puddle water film).
     - ZERO old flat CAV_R4_PathStoneSlab_* slabs in the map!
     - After saving the new R8 map cleanly, DELETES obsolete conflicting R4 road/terrain/mist assets
       (SM_CAV_R4_CavernTerrain, M_CAV_R4_TerrainBed, M_CAV_R4_CavernMistCard, MI_CAV_R4_Mist*,
       MI_CAV_R4_stone_wall_medieval) so ZERO legacy conflicts remain!
  2. EXPANDED DUNGEON ENTRY CAMP:
     - Reused Abandoned Facility Goddess Statue (SM_GoddessStatue_Diana + SM_ShrineV2_Pedestal)
       placed in the sunlit camp center with exact DungeonStart.ShrineStatue tags.
     - Sculpted Explorer Tent 1 (Workshop Tent) housing the reused Abandoned Facility Entry Workbench
       (SM_WBStandalone_Workbench) + workshop clutter & hanging IES pendant lantern.
     - Sculpted Explorer Tent 2 (Quartermaster Tent + Side Supply Awning) housing sculpted expedition
       cot/bedroll, briefing table, stools, chest, hanging IES pendant lantern & stacked cargo.
     - Grounded Campfire hearth (SM_Campfire_WithRack + NS_CampfireTorchFire + firewood + seating).
  3. 100% UE5-LIGHTING-WORKFLOW COMPLIANCE:
     - ALL practical lights (campfire, tent pendants, shrine accent, braziers, torches) strictly use
       bUseInverseSquaredFalloff=False, ELightUnits::Unitless, k=6.5..8.0, tight AttenuationRadius,
       InverseExposureBlend=0.74..0.78, SpecularScale=0.16..0.22, VolumetricScatteringIntensity=0.0,
       CastShadows=False, MaxDrawDistance=3600..4400 cm, and IES_PendantCone inside both tents!
     - AgX-like filmic PPV (FilmSlope=0.87, FilmToe=0.55, FilmShoulder=0.29, BloomThreshold=1.50).
"""
import json
from pathlib import Path
import unreal as u

R3_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy")
R4_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R4_SinkholeGrotto")
R8_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
R9_SPLIT_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R9_SplitRoom")
R10_MINE01_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R10_MineRoom01")
R11_MINE02_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R11_MineRoom02")
R12_MINEBOSS_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R12_MineBossArena")
VDB_SHELL_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/VDB_CavernShell")
RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R8_CampGrotto")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"

OBSOLETE_R4_ASSETS_TO_DELETE = [
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Meshes/SM_CAV_R4_CavernTerrain",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/M_CAV_R4_TerrainBed",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/MI_CAV_R4_MistDeepArch",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/MI_CAV_R4_MistSunlit",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/M_CAV_R4_CavernMistCard",
    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/MI_CAV_R4_stone_wall_medieval",
]

lib = u.EditorAssetLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def add_subobject(actor, cls):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    bf = u.SubobjectDataBlueprintFunctionLibrary
    parent = sub.k2_gather_subobject_data_for_instance(actor)[0]
    handle, err = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = bf.get_associated_object(bf.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_subobject({cls}) failed: {err}")
    return obj


def set_prop_safe(obj, prop: str, val):
    try:
        obj.set_editor_property(prop, val)
        return True
    except Exception as exc:
        print(f"[PROP-SKIP] {obj.get_name()}.{prop}: {exc}")
        return False


def main():
    plan = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))
    r8_cat = json.loads((R8_SRC / "r8-assets-catalog.json").read_text(encoding="utf-8"))
    r4_cat = json.loads((R4_SRC / "r4-assets-catalog.json").read_text(encoding="utf-8"))
    r3_cat = json.loads((R3_SRC / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))

    # Load all mesh registries (R3 Fab scans + local meshes + R8 sculpted meshes + reused facility/camp meshes)
    mesh_objs = {}
    for role, entry in r3_cat["fab_meshes"].items():
        for vi, var in enumerate(entry["variants"]):
            k = role if len(entry["variants"]) == 1 else f"{role}_v{vi}"
            mesh_objs[k] = must_load(var["path"])
    for k, var in r3_cat["local_meshes"].items():
        sm = u.load_asset(var["path"].split(".")[0])
        if sm:
            mesh_objs[k] = sm
    for k, p in plan["reused_mesh_map"].items():
        mesh_objs[k] = must_load(p)
    for k, p in r8_cat["sculpted_meshes"].items():
        mesh_objs[k] = must_load(p)
    for k, info in r8_cat.get("exact_rock_meshes", {}).items():
        mesh_objs[k] = must_load(info["path"])
    mesh_objs["r8_terrain"] = must_load(r8_cat["terrain_mesh"])
    mesh_objs["r4_water_plane"] = must_load(r4_cat["water_plane"]["path"])
    mesh_objs["engine_cylinder"] = must_load("/Engine/BasicShapes/Cylinder")
    flame_vol_sm = u.load_asset("/Game/Weapons/WoodenTorch20261122/WindResponseR10/SM_HearthFlameVolume")

    # Load First Split Room assets when present (seamless attachment behind DeepArch!)
    split_plan_path = R9_SPLIT_SRC / "r9-split-room-plan.json"
    split_cat_path = R9_SPLIT_SRC / "r9-split-assets-catalog.json"
    split_plan = json.loads(split_plan_path.read_text(encoding="utf-8")) if split_plan_path.exists() else None
    split_cat = json.loads(split_cat_path.read_text(encoding="utf-8")) if split_cat_path.exists() else None
    if split_cat:
        mesh_objs["r9_split_terrain"] = must_load(split_cat["terrain_mesh"])
        for k, p in split_cat["kit_meshes"].items():
            mesh_objs[k] = must_load(p)
        mesh_objs["r2_mine_cart"] = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Meshes/SM_CAV_MineCart")

    # Load Unified 3-Room Watertight OpenVDB Karst Cavern Shell chunks when present!
    vdb_cat_path = VDB_SHELL_SRC / "vdb-cavern-assets-catalog.json"
    vdb_cat = json.loads(vdb_cat_path.read_text(encoding="utf-8")) if vdb_cat_path.exists() else None
    if vdb_cat:
        for cname, cpath in vdb_cat.get("chunks", {}).items():
            mesh_objs[cname] = must_load(cpath)

    # Load First Miners' Area ("Mine Room 01") assets when present (seamless -Y attachment behind Split Room Left Mine Portal!)
    mine01_plan_path = R10_MINE01_SRC / "r10-mine-room01-plan.json"
    mine01_cat_path  = R10_MINE01_SRC / "r10-mine01-assets-catalog.json"
    mine01_plan = json.loads(mine01_plan_path.read_text(encoding="utf-8")) if mine01_plan_path.exists() else None
    mine01_cat  = json.loads(mine01_cat_path.read_text(encoding="utf-8")) if mine01_cat_path.exists() else None
    if mine01_plan and mine01_cat:
        mesh_objs["r10_mine01_terrain"] = must_load(mine01_cat["terrain_mesh"])
        for k, p in mine01_cat["kit_meshes"].items():
            mesh_objs[k] = must_load(p)
        for k, p in mine01_plan.get("reused_mesh_map", {}).items():
            if k not in mesh_objs:
                mesh_objs[k] = must_load(p)

    # Load Second Miners' Area ("Mine Room 02 V2 · 宽阔龙门绞车决战大厅") when present!
    mine02_plan_path = R11_MINE02_SRC / "r11-mine-room02-plan.json"
    mine02_cat_path  = R11_MINE02_SRC / "r11-mine-room02-assets-catalog.json"
    mine02_plan = json.loads(mine02_plan_path.read_text(encoding="utf-8")) if mine02_plan_path.exists() else None
    mine02_cat  = json.loads(mine02_cat_path.read_text(encoding="utf-8")) if mine02_cat_path.exists() else None
    if mine02_plan and mine02_cat:
        mesh_objs["r11_mine02_terrain"] = must_load(mine02_cat["terrain_mesh"])
        for k, p in mine02_cat["kit_meshes"].items():
            mesh_objs[k] = must_load(p)

    # Load Room 5 — Mine Boss Arena ("深核巨窟 · 断脉矿炉领主殿", R12_MineBossArena) when present!
    mineboss_plan_path = R12_MINEBOSS_SRC / "r12-mine-boss-plan.json"
    mineboss_cat_path  = R12_MINEBOSS_SRC / "r12-mine-boss-assets-catalog.json"
    mineboss_plan = json.loads(mineboss_plan_path.read_text(encoding="utf-8")) if mineboss_plan_path.exists() else None
    mineboss_cat  = json.loads(mineboss_cat_path.read_text(encoding="utf-8")) if mineboss_cat_path.exists() else None
    if mineboss_plan and mineboss_cat:
        mesh_objs["r12_boss_terrain"] = must_load(mineboss_cat["terrain_mesh"])
        for k, p in mineboss_cat["kit_meshes"].items():
            mesh_objs[k] = must_load(p)

    mats_r4 = r4_cat["materials"]
    mat_water = must_load(mats_r4["water_mi"])
    mat_ceil_dark = must_load(mats_r4["mi_ceiling_dark"])
    mat_fg_sil = must_load(mats_r4["mi_fg_silhouette"])
    mat_local_wet = must_load(mats_r4["mi_local_override_wet"])
    mat_abyss = u.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Materials/M_CAV_AbyssMist") or mat_ceil_dark
    mat_tent_rope = must_load(r8_cat["materials"]["tent_rope"])
    mat_dark_iron = must_load(r8_cat["materials"]["tent_iron"])
    mat_karst_stalactite = must_load(r8_cat["materials"]["karst_stalactite"]) if "karst_stalactite" in r8_cat["materials"] else mat_local_wet
    mat_camp_rubble = must_load(r8_cat["materials"]["camp_rubble"]) if "camp_rubble" in r8_cat["materials"] else mat_local_wet
    mat_tavern_stew = u.load_asset("/Game/WorldGeneration/VillageTavern/DiningBowls/M_TavernBarleyStew") or mat_dark_iron
    ies_pendant = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone")

    r10_mats = (mine01_cat or {}).get("materials", {})
    mat_mine_wall      = must_load(r10_mats["mine_wall"])      if "mine_wall"      in r10_mats else mat_local_wet
    mat_mine_wall_pit  = must_load(r10_mats["mine_wall_pit"])  if "mine_wall_pit"  in r10_mats else mat_mine_wall
    mat_mine_boulder   = must_load(r10_mats["mine_boulder"])   if "mine_boulder"   in r10_mats else mat_local_wet
    mat_split_boulder  = must_load(r10_mats["split_boulder"])  if "split_boulder"  in r10_mats else mat_mine_boulder
    mat_mine_oak       = must_load(r10_mats["mine_oak"])       if "mine_oak"       in r10_mats else None
    mat_mine_burlap    = must_load(r10_mats["mine_burlap"])    if "mine_burlap"    in r10_mats else mat_mine_oak
    mat_mine_rope      = (must_load(r10_mats["mine_rope"]) if "mine_rope" in r10_mats
                          else u.load_asset("/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Materials/M_StableWeatheredRope") or mat_mine_burlap)
    quixel_mis = {}
    for qk, qp in r10_mats.get("quixel_mis", {}).items():
        quixel_mis[qk] = must_load(qp)
    # Alias Scene 1 & Split Room camp_q_* keys directly onto their matching texture-preserving Quixel cavern MIs!
    for alias, src_k in (
        ("camp_q_crate_a",     "qx_crate_a"),
        ("camp_q_crate_b",     "qx_crate_b"),
        ("camp_q_barrel",      "qx_barrel"),
        ("camp_q_chest",       "qx_chest"),
        ("camp_q_sack_jute",   "qx_sack_jute"),
        ("camp_q_sack_burlap", "qx_sack_burlap"),
    ):
        if src_k in quixel_mis:
            quixel_mis[alias] = quixel_mis[src_k]

    def resolve_mat_tag(tag: str, mesh_key: str = ""):
        if tag == "ceil_dark":
            return mat_ceil_dark
        if tag == "fg_sil":
            return mat_fg_sil
        if tag == "local_wet":
            return mat_local_wet
        if tag == "abyss":
            return mat_abyss
        if tag == "tent_rope":
            return mat_tent_rope
        if tag == "karst_stalactite":
            return mat_karst_stalactite
        if tag == "camp_rubble":
            return mat_camp_rubble
        if tag == "dark_iron":
            return mat_dark_iron
        if tag == "cauldron_stew":
            return mat_dark_iron
        if tag in ("mine_wall", "mine_wall_rock"):
            return mat_mine_wall
        if tag == "mine_wall_rock_pit":
            return mat_mine_wall_pit
        if tag == "mine_boulder":
            return mat_mine_boulder
        if tag == "split_boulder":
            return mat_split_boulder
        if tag == "mine_oak":
            return mat_mine_oak
        if tag == "mine_burlap":
            return quixel_mis.get(mesh_key, mat_mine_burlap)
        if tag == "mine_rope":
            return quixel_mis.get(mesh_key, mat_mine_rope)
        if tag == "cav_quixel":
            return quixel_mis.get(mesh_key)
        if tag == "mine_prop_harmonize":
            if mesh_key in quixel_mis:
                return quixel_mis[mesh_key]
            return mat_mine_oak
        return None

    # Verified Niagara realistic fire systems
    ns_hearth_wrap = u.load_asset("/Game/Weapons/WoodenTorch20261122/WindResponseR10/NS_HearthWrap")
    ns_campfire = u.load_asset("/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire")
    ns_hearth_fire = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/NS_StaffHearthFire")
    ns_torch_fire = u.load_asset("/Game/TorchFire/FX/NS_TorchFire_Standard")
    torch_fx_asset = ns_hearth_wrap or ns_torch_fire
    brazier_fx_asset = ns_hearth_fire or ns_torch_fire
    campfire_fx_asset = ns_campfire or ns_hearth_fire or ns_torch_fire

    # -------------------------------------------------------------------------
    # 0b) CAVERN-WIDE WOODEN FRAME & STRUCTURAL COLLISION HARDENING PASS (Rooms 1-4!)
    #     Ensures EVERY custom architectural/timber/frame StaticMesh across R8/R9/R10/R11 has:
    #       - CTF_USE_COMPLEX_AS_SIMPLE exact triangle collision
    #       - bDoubleSidedGeometry = True (zero thin-beam / railing / inverted-face slip-through!)
    #       - All LOD 0 material sections collision-enabled
    # -------------------------------------------------------------------------
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    hardened_paths = set()
    hardened_cnt = 0
    for hk, sm_h in mesh_objs.items():
        if not sm_h:
            continue
        sp = sm_h.get_path_name()
        if sp in hardened_paths or "/QuarryCavern/" not in sp:
            continue
        sn_l = sm_h.get_name().lower()
        if any(skip in sn_l for skip in ("terrain", "stalactite", "moss", "water", "railline", "rails", "rubble", "chips", "mpcg_")):
            continue
        hardened_paths.add(sp)
        changed = False
        bs = sm_h.get_editor_property("body_setup")
        if bs:
            if "USE_COMPLEX_AS_SIMPLE" not in str(bs.get_editor_property("collision_trace_flag")):
                bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
                changed = True
            try:
                if not bool(bs.get_editor_property("double_sided_geometry")):
                    bs.set_editor_property("double_sided_geometry", True)
                    changed = True
            except Exception:
                pass
            if changed:
                sm_h.set_editor_property("body_setup", bs)
        n_sec = sm_h.get_num_sections(0) if hasattr(sm_h, "get_num_sections") else 0
        for si in range(n_sec):
            try:
                if not mesh_sub.is_section_collision_enabled(sm_h, 0, si):
                    mesh_sub.enable_section_collision(sm_h, 0, si, True)
                    changed = True
            except Exception:
                pass
        if changed:
            try:
                sm_h.post_edit_change()
            except Exception:
                pass
            lib.save_loaded_asset(sm_h, False)
            hardened_cnt += 1
    print(f"[CAV-COLL] Hardened double-sided complex collision on {hardened_cnt} structural/timber StaticMeshes")

    # Structural wooden frames, crates, ladders & campfire racks that MUST ALWAYS have solid BlockAll collision!
    FORCE_SOLID_LABELS = {
        "CAV_R8_Camp_RoastSupports", "CAV_R8_Camp_RoastSpit", "CAV_R8_Camp_StewCauldron",
        "CAV_R8_Tent2_AwningStackedSack",
        "CAV_R10_Adit_Crate", "CAV_R10_Adit_Sack", "CAV_R10_Nook_StepLadder",
        "CAV_R10_Nook_Anvil", "CAV_R10_West_HoistPulley",
    }

    # -------------------------------------------------------------------------
    # 0) Create clean blank map & bind FPSGAMEGameMode
    # -------------------------------------------------------------------------
    lib.make_directory("/Game/GameMaps/Design")
    world = save_utils.new_blank_map(False)
    if not world:
        raise RuntimeError("Failed creating blank map for L_QuarryCavern_Subject")
    ws = world.get_world_settings()
    gm_cls = u.load_class(None, "/Script/FPSGAME.FPSGAMEGameMode")
    if ws and gm_cls:
        ws.set_editor_property("default_game_mode", gm_cls)

    # -------------------------------------------------------------------------
    # 1) ENCLOSED SUBTERRANEAN CAVERN AMBIENCE — ZERO SUNLIGHT, ZERO SKYSHAFT!
    #    100% ue5-lighting-workflow compliant (Unitless, k=4.5..8.0, InvExp=0.76..0.80, Vol=0.0!)
    # -------------------------------------------------------------------------
    # 1a) Abyssal Subterranean SkyLight (calibrated to 0.11 subtle cool whisper -> prevents crushed flat #000000
    #     while preserving deep horror crevices beneath catwalks, behind plinths & in deep karst alcoves!)
    sky = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(1350.0, 0.0, 1250.0), u.Rotator())
    sky.set_actor_label("CAV_R8_SubterraneanSkyLight")
    slc = sky.light_component
    slc.set_mobility(u.ComponentMobility.MOVABLE)
    slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    cubemap = u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
    if cubemap:
        slc.set_editor_property("cubemap", cubemap)
    slc.set_intensity(0.11)
    slc.set_editor_property("light_color", u.Color(r=102, g=136, b=178, a=255))
    set_prop_safe(slc, "lower_hemisphere_is_black", False)
    set_prop_safe(slc, "lower_hemisphere_color", u.LinearColor(0.012, 0.018, 0.030, 1.0))
    slc.set_cast_shadows(False)
    slc.set_editor_property("volumetric_scattering_intensity", 0.14)

    # 1b) Room 1 Chiaroscuro Subterranean Bounce Fills (empirically calibrated k=5.6..6.2 tight pools ->
    #     Campfire & Tents stay a warm safe refuge while outer lake cliffs, high stalactites & DeepArch loom ominously!)
    bounce_specs = [
        # (label, loc, intensity, radius, k_exp, rgb)
        ("CAV_R8_Bounce_EntryChamber",     (-1085.0,  165.0,  235.0), 12.20, 1920.0, 5.8, (202, 182, 158)),
        ("CAV_R8_Bounce_CausewayRoad",     ( -140.0, -160.0,  380.0),  8.80, 2150.0, 6.0, (128, 162, 200)),
        ("CAV_R8_Bounce_LakeShoreWest",    (  120.0,  420.0,  250.0),  6.20, 1900.0, 6.2, (108, 148, 196)),
        ("CAV_R8_Bounce_LakeShoreNorth",   (  280.0, -560.0,  260.0),  6.00, 1900.0, 6.2, (108, 148, 196)),
        ("CAV_R8_Bounce_FrontStairs",      (  680.0, -120.0,  460.0),  9.20, 2200.0, 5.8, (152, 174, 198)),
        ("CAV_R8_Bounce_NorthLakeWall",    (  520.0,-1080.0,  640.0),  6.50, 2350.0, 6.0, (106, 144, 190)),
        ("CAV_R8_Bounce_SouthLakeWall",    (  720.0, 1120.0,  640.0),  6.50, 2350.0, 6.0, (112, 148, 192)),
        ("CAV_R8_Bounce_CampVaultWarm",    ( 1620.0,   30.0,  760.0),  7.40, 2350.0, 5.8, (220, 180, 136)),
        ("CAV_R8_Bounce_CeilingVaultFront",(  520.0,   60.0, 1140.0),  8.80, 2700.0, 5.6, (110, 150, 200)),
        ("CAV_R8_Bounce_CeilingVaultCamp", ( 1760.0,  220.0, 1160.0),  8.20, 2650.0, 5.6, (120, 154, 196)),
        ("CAV_R8_Bounce_BackPassage",      ( 2460.0, -540.0,  460.0), 10.50, 2050.0, 6.0, (128, 160, 198)),
    ]
    for blbl, bloc, bint, brad, bexp, brgb in bounce_specs:
        bp = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(*bloc), u.Rotator())
        bp.set_actor_label(blbl)
        bpc = bp.point_light_component
        bpc.set_mobility(u.ComponentMobility.MOVABLE)
        bpc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        bpc.set_use_inverse_squared_falloff(False)
        bpc.set_light_falloff_exponent(float(bexp))
        bpc.set_intensity(float(bint))
        bpc.set_editor_property("light_color", u.Color(r=brgb[0], g=brgb[1], b=brgb[2], a=255))
        bpc.set_editor_property("attenuation_radius", float(brad))
        bpc.set_editor_property("source_radius", 180.0)
        bpc.set_editor_property("soft_source_radius", 240.0)
        set_prop_safe(bpc, "inverse_exposure_blend", 0.76)
        set_prop_safe(bpc, "specular_scale", 0.16)
        bpc.set_cast_shadows(False)
        bpc.set_editor_property("cast_volumetric_shadow", False)
        bpc.set_editor_property("volumetric_scattering_intensity", 0.0)
        bpc.set_editor_property("max_draw_distance", 5400.0)
        bpc.set_editor_property("max_distance_fade_range", 1100.0)

    # 1c) Deep Ominous Subterranean Atmospheric ExponentialHeightFog (swallows distant rock voids into abyssal indigo!)
    fog = actors_sub.spawn_actor_from_class(u.ExponentialHeightFog, u.Vector(1350.0, 0.0, 110.0), u.Rotator())
    fog.set_actor_label("CAV_R8_VolumetricCavernFog")
    fc = fog.component
    fc.set_editor_property("fog_density", 0.0108)
    fc.set_editor_property("fog_height_falloff", 0.12)
    fc.set_editor_property("fog_inscattering_luminance", u.LinearColor(0.0052, 0.0086, 0.0148, 1.0))
    fc.set_editor_property("fog_max_opacity", 0.44)
    fc.set_editor_property("start_distance", 300.0)
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.73)
    fc.set_editor_property("volumetric_fog_albedo", u.Color(r=172, g=188, b=214, a=255))
    fc.set_editor_property("volumetric_fog_extinction_scale", 1.55)
    fc.set_editor_property("volumetric_fog_distance", 8500.0)
    fc.set_editor_property("volumetric_fog_static_lighting_scattering_intensity", 0.78)

    # 1d) Subterranean Horror AgX-Like Filmic PostProcessVolume (locks dark shadow depth, prevents grey washout!)
    ppv = actors_sub.spawn_actor_from_class(u.PostProcessVolume, u.Vector(1350.0, 0.0, 200.0), u.Rotator())
    ppv.set_actor_label("CAV_R8_PostProcess")
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")
    for prop, val in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM),
        ("override_auto_exposure_min_brightness", True),
        ("auto_exposure_min_brightness", -0.35),
        ("override_auto_exposure_max_brightness", True),
        ("auto_exposure_max_brightness", 1.20),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", -0.05),
        ("override_auto_exposure_speed_up", True),
        ("auto_exposure_speed_up", 3.0),
        ("override_auto_exposure_speed_down", True),
        ("auto_exposure_speed_down", 1.5),
        ("override_bloom_intensity", True),
        ("bloom_intensity", 0.24),
        ("override_bloom_threshold", True),
        ("bloom_threshold", 1.45),
        ("override_vignette_intensity", True),
        ("vignette_intensity", 0.26),
        ("override_film_slope", True),
        ("film_slope", 0.88),
        ("override_film_toe", True),
        ("film_toe", 0.58),
        ("override_film_shoulder", True),
        ("film_shoulder", 0.28),
        ("override_local_exposure_highlight_contrast_scale", True),
        ("local_exposure_highlight_contrast_scale", 0.64),
        ("override_local_exposure_shadow_contrast_scale", True),
        ("local_exposure_shadow_contrast_scale", 0.92),
    ]:
        set_prop_safe(pps, prop, val)
    ppv.set_editor_property("settings", pps)

    # -------------------------------------------------------------------------
    # Spawn Helpers
    # -------------------------------------------------------------------------
    hero_mesh_count = 0

    def spawn_mesh(label, key, loc_xyz, rot_pyr=(0.0, 0.0, 0.0), scale_xyz=(1.0, 1.0, 1.0),
                   mat_override=None, solid=True, cast_shadow=True, affect_df=True,
                   hidden_in_game=False, visible=True, tags=None, mat_tag="default"):
        nonlocal hero_mesh_count
        sm = mesh_objs.get(key)
        if not sm:
            raise RuntimeError(f"Unknown mesh key: {key}")
        act = actors_sub.spawn_actor_from_class(
            u.StaticMeshActor,
            u.Vector(float(loc_xyz[0]), float(loc_xyz[1]), float(loc_xyz[2])),
            u.Rotator(roll=float(rot_pyr[2]), pitch=float(rot_pyr[0]), yaw=float(rot_pyr[1])),
        )
        act.set_actor_label(label)
        if tags:
            act.set_editor_property("tags", list(tags))
        smc = act.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sm)
        smc.set_editor_property("static_mesh", sm)
        act.set_actor_scale3d(u.Vector(float(scale_xyz[0]), float(scale_xyz[1]), float(scale_xyz[2])))
        if mat_override is not None:
            num_m = max(1, smc.get_num_materials())
            if mat_tag == "mine_prop_harmonize" and key not in quixel_mis:
                # Smart per-slot subterranean harmonization: preserves dark forged iron/steel hardware while
                # aging bright blond wood, quarry limestone/ashlar, sacks/gravel & rope to the unified Cavern palette!
                for si in range(num_m):
                    cm = smc.get_material(si)
                    sname = str(sm.static_materials[si].material_slot_name).lower() if si < len(sm.static_materials) else ""
                    mname = cm.get_name().lower() if cm else ""
                    tok = sname + " " + mname
                    if any(w in tok for w in ("iron", "steel", "metal", "anvil", "brass", "forged")):
                        continue
                    elif any(w in tok for w in ("rope", "cord", "twine")):
                        smc.set_material(si, mat_mine_rope)
                    elif any(w in tok for w in ("linen", "blanket", "cloth", "sack", "burlap", "jute", "canvas", "fabric")):
                        smc.set_material(si, mat_mine_burlap)
                    elif any(w in tok for w in ("stone", "gravel", "rock", "rubble", "sand", "dirt", "debris", "lime", "bed", "footing")):
                        smc.set_material(si, mat_mine_wall)
                    else:
                        smc.set_material(si, mat_mine_oak)
            elif mat_tag == "dark_iron":
                # Override forged/blue-black iron slots while keeping wooden handles intact!
                for si in range(num_m):
                    sname = str(sm.static_materials[si].material_slot_name).lower() if si < len(sm.static_materials) else ""
                    if "wood" in sname or "grip" in sname:
                        continue
                    smc.set_material(si, mat_dark_iron)
            elif mat_tag == "cauldron_stew":
                # Cast-iron cauldron exterior + hearty tavern barley stew interior!
                for si in range(num_m):
                    sname = str(sm.static_materials[si].material_slot_name).lower() if si < len(sm.static_materials) else ""
                    cm = smc.get_material(si)
                    mname = cm.get_name().lower() if cm else ""
                    if "liquid" in mname or "002" in sname:
                        smc.set_material(si, mat_tavern_stew)
                    else:
                        smc.set_material(si, mat_dark_iron)
            elif mat_tag == "mine_oak" and num_m > 1:
                # Preserve iron/metal brackets on multi-slot portals; override only wood/timber/oak slots!
                overrode = False
                for si in range(num_m):
                    cm = smc.get_material(si)
                    sname = str(sm.static_materials[si].material_slot_name).lower() if si < len(sm.static_materials) else ""
                    mname = cm.get_name().lower() if cm else ""
                    if any(w in sname or w in mname for w in ("wood", "oak", "timber", "plank", "log")):
                        smc.set_material(si, mat_override)
                        overrode = True
                if not overrode:
                    smc.set_material(0, mat_override)
            else:
                for si in range(num_m):
                    smc.set_material(si, mat_override)
        if solid or (label in FORCE_SOLID_LABELS):
            smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            smc.set_collision_profile_name("BlockAll")
        else:
            smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            smc.set_collision_profile_name("NoCollision")
        smc.set_editor_property("cast_shadow", bool(cast_shadow))
        smc.set_editor_property("affect_distance_field_lighting", bool(affect_df))
        smc.set_editor_property("receives_decals", False)
        if hidden_in_game:
            act.set_actor_hidden_in_game(True)
            smc.set_editor_property("hidden_in_game", True)
        if not visible:
            smc.set_visibility(False, True)
        smc.set_mobility(u.ComponentMobility.STATIC)
        hero_mesh_count += 1
        return act

    # -------------------------------------------------------------------------
    # 2) Road PCG R48 Uneven Camp Terrain & Snugly-Bounded SingleLayerWater Lake!
    # -------------------------------------------------------------------------
    spawn_mesh("CAV_R8_CampTerrain", "r8_terrain", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0),
               solid=True, cast_shadow=True, affect_df=True)

    cw = r4_cat["water_plane"]
    cw_sx = 6600.0 / max(1.0, cw["size_cm"][0])
    cw_sy = 5400.0 / max(1.0, cw["size_cm"][1])
    cw_cx = 0.5 * (cw["min_cm"][0] + cw["max_cm"][0]) * cw_sx
    cw_cy = 0.5 * (cw["min_cm"][1] + cw["max_cm"][1]) * cw_sy
    spawn_mesh("CAV_R8_SubterraneanLake", "r4_water_plane",
               (920.0 - cw_cx, 0.0 - cw_cy, 0.0), (0.0, 0.0, 0.0), (cw_sx, cw_sy, 1.0),
               mat_override=mat_water, solid=False, cast_shadow=False, affect_df=False)

    # -------------------------------------------------------------------------
    # 3) Unified 3-Room Watertight OpenVDB Karst Cavern Shell (0 single-sided paper cards!)
    #    + Legacy cliff loops (now empty when VDB shell is active) + Exterior Solid Backup Cap
    # -------------------------------------------------------------------------
    if vdb_cat:
        for cname in sorted(vdb_cat.get("chunks", {}).keys()):
            albl = cname.replace("SM_", "")  # e.g. CAV_VDB_Room1_Camp, CAV_VDB_Room2_Split, CAV_VDB_Room3_Mine01
            spawn_mesh(albl, cname, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0),
                       solid=True, cast_shadow=True, affect_df=True)

    for rec in plan["wall_cliffs"] + plan["ceiling_cliffs"]:
        spawn_mesh(rec["label"], rec["key"], rec["loc"], rec["rot_pyr"], rec["scale"],
                   mat_override=resolve_mat_tag(rec.get("mat_tag", "default")),
                   solid=rec["solid"], cast_shadow=rec["cast_shadow"], affect_df=rec["affect_df"])

    # Solid exterior backup light cap covering ALL 5 rooms (Scene 1 + Split + Mine01 + Mine02 + Boss Arena — invisible from inside!)
    spawn_mesh("CAV_R8_RoofSeal_SolidCap", "local_engine_cube",
               (3600.0, -9200.0, 3150.0), (0.0, 0.0, 0.0), (165.0, 275.0, 0.8),
               mat_override=mat_abyss, solid=True, cast_shadow=True, affect_df=False)

    for lbl, loc, sc in [
        ("CAV_R8_SideSeal_West",  (-2850.0, -9200.0, 1200.0), (0.8, 275.0, 52.0)),
        ("CAV_R8_SideSeal_East",  ( 9900.0, -9200.0, 1200.0), (0.8, 275.0, 52.0)),
        ("CAV_R8_SideSeal_North", ( 3600.0,-21800.0, 1200.0), (165.0, 0.8, 52.0)),
        ("CAV_R8_SideSeal_South", ( 3600.0,  3400.0, 1200.0), (165.0, 0.8, 52.0)),
    ]:
        spawn_mesh(lbl, "local_engine_cube", loc, (0.0, 0.0, 0.0), sc,
                   mat_override=mat_abyss, solid=True, cast_shadow=True, affect_df=False)

    # When Split Room is attached behind DeepArch, keep DeepArch OPEN into Connecting Tunnel!
    if not split_plan:
        spawn_mesh("CAV_R8_DeepArch_AbyssSeal", "local_engine_cube",
                   (3350.0, -1240.0, 320.0), (0.0, -34.0, 0.0), (0.40, 9.2, 7.2),
                   mat_override=mat_abyss, solid=True, cast_shadow=False, affect_df=False)

        arch_rect = actors_sub.spawn_actor_from_class(
            u.RectLight, u.Vector(3260.0, -1180.0, 310.0), u.Rotator(roll=0.0, pitch=-12.0, yaw=146.0)
        )
        arch_rect.set_actor_label("CAV_R8_DeepArch_CoolBounce")
        rlc = arch_rect.rect_light_component
        rlc.set_mobility(u.ComponentMobility.MOVABLE)
        rlc.set_intensity(28.0)
        rlc.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        rlc.set_editor_property("light_color", u.Color(r=140, g=174, b=206, a=255))
        rlc.set_editor_property("source_width", 420.0)
        rlc.set_editor_property("source_height", 380.0)
        rlc.set_editor_property("attenuation_radius", 1550.0)
        rlc.set_editor_property("volumetric_scattering_intensity", 0.15)
        rlc.set_editor_property("specular_scale", 0.0)
        rlc.set_cast_shadows(False)

    # -------------------------------------------------------------------------
    # 4) Rugged Organic Stone Stairs + Asymmetric Flank Rocks
    # -------------------------------------------------------------------------
    for rec in plan["visual_stairs"]:
        spawn_mesh(rec["label"], rec["key"], rec["loc"], rec["rot_pyr"], rec["scale"],
                   mat_override=resolve_mat_tag(rec.get("mat_tag", "default")),
                   solid=rec["solid"], cast_shadow=rec["cast_shadow"], affect_df=rec["affect_df"])

    # -------------------------------------------------------------------------
    # 5) Island Rock Skirt, Goddess Statue, Two Explorer Tents, Facility Workbench & Camp Props
    # -------------------------------------------------------------------------
    for rec in plan["hero_props"]:
        mtag = rec.get("mat_tag", "default")
        spawn_mesh(rec["label"], rec["key"], rec["loc"], rec["rot_pyr"], rec["scale"],
                   mat_override=resolve_mat_tag(mtag, rec["key"]),
                   mat_tag=mtag,
                   solid=rec["solid"], cast_shadow=rec["cast_shadow"], affect_df=rec["affect_df"],
                   tags=rec.get("tags"))

    tc = plan.get("hornbeam_trunk_collider")
    if tc:
        spawn_mesh("CAV_R8_Hero_HornbeamTrunkCollider", "engine_cylinder",
                   tc["loc"], (0.0, 0.0, 0.0), (tc["radius_cm"] / 50.0, tc["radius_cm"] / 50.0, tc["half_height_cm"] / 50.0),
                   mat_override=mat_ceil_dark, solid=True, cast_shadow=False, affect_df=False,
                   hidden_in_game=True, visible=False)

    # -------------------------------------------------------------------------
    # 6) UE5-LIGHTING-WORKFLOW Practical Lights — ZERO TORCHES! (Campfire + IES Tent Pendants + Iron Lanterns!)
    # -------------------------------------------------------------------------
    for fs in plan["fire_sites"]:
        name = fs["name"]
        kind = fs["kind"]
        if kind == "campfire_fx_light":
            flame_loc = fs["flame_loc"]
            light_loc = fs["light_loc"]
            if flame_vol_sm:
                fa = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(flame_loc[0], flame_loc[1], flame_loc[2] + 6.0), u.Rotator())
                fa.set_actor_label(f"CAV_R8_FlameVol_{name}")
                fsc = fa.static_mesh_component
                fsc.set_mobility(u.ComponentMobility.MOVABLE)
                fsc.set_static_mesh(flame_vol_sm)
                fa.set_actor_scale3d(u.Vector(2.2, 2.2, 2.0))
                fsc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
                fsc.set_collision_profile_name("NoCollision")
                fsc.set_editor_property("cast_shadow", False)
                fsc.set_mobility(u.ComponentMobility.STATIC)
            if campfire_fx_asset:
                na = actors_sub.spawn_actor_from_class(u.NiagaraActor, u.Vector(*flame_loc), u.Rotator())
                na.set_actor_label(f"CAV_R8_FireFX_{name}")
                na.niagara_component.set_asset(campfire_fx_asset)
                na.set_actor_scale3d(u.Vector(1.0, 1.0, 1.0))
        elif kind in ("wooden_torch", "brazier"):
            raise RuntimeError(f"Torches/braziers are forbidden in R9 enclosed cavern: {name}")
        else:
            light_loc = fs["light_loc"]

        # Spawn ue5-lighting-workflow compliant PointLight (Pitch=-90 deg when IES pendant!)
        l_rot = u.Rotator(roll=0.0, pitch=-90.0, yaw=0.0) if fs.get("ies") else u.Rotator()
        pl = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(*light_loc), l_rot)
        pl.set_actor_label(f"CAV_R8_Light_{name}")
        plc = pl.point_light_component
        plc.set_mobility(u.ComponentMobility.MOVABLE)
        plc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        plc.set_use_inverse_squared_falloff(False)
        plc.set_light_falloff_exponent(float(fs["falloff_exp"]))
        plc.set_intensity(float(fs["intensity"]))
        rgb = fs["rgb"]
        plc.set_editor_property("light_color", u.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
        plc.set_editor_property("attenuation_radius", float(fs["radius"]))
        plc.set_editor_property("source_radius", float(fs["source_radius"]))
        plc.set_editor_property("soft_source_radius", float(fs["soft_source_radius"]))
        set_prop_safe(plc, "inverse_exposure_blend", float(fs["inv_exp"]))
        set_prop_safe(plc, "specular_scale", float(fs["spec_scale"]))
        plc.set_cast_shadows(False)
        plc.set_editor_property("cast_volumetric_shadow", False)
        plc.set_editor_property("volumetric_scattering_intensity", 0.0)
        plc.set_editor_property("max_draw_distance", float(fs["max_draw"]))
        plc.set_editor_property("max_distance_fade_range", float(fs["fade_range"]))
        if fs.get("ies") and ies_pendant:
            set_prop_safe(plc, "ies_texture", ies_pendant)
            set_prop_safe(plc, "use_ies_brightness", False)

    # -------------------------------------------------------------------------
    # 7) Curated Batched HISMs (Organic Clusters, Cobbles, Ferns, Moss, Mushrooms, Vines)
    # -------------------------------------------------------------------------
    hism_host = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0.0, 0.0, 0.0), u.Rotator())
    hism_host.set_actor_label("CAV_R8_HISM_Dressing")
    hism_host.static_mesh_component.set_mobility(u.ComponentMobility.STATIC)

    batches = {}
    all_hism_insts = (
        list(plan["hism_instances"])
        + (list(split_plan["hism_instances"]) if (split_plan and split_cat) else [])
        + (list(mine01_plan["hism_instances"]) if (mine01_plan and mine01_cat) else [])
        + (list(mine02_plan["hism_instances"]) if (mine02_plan and mine02_cat) else [])
        + (list(mineboss_plan["hism_instances"]) if (mineboss_plan and mineboss_cat) else [])
    )
    for inst in all_hism_insts:
        bkey = (inst["key"], inst.get("mat_tag", "default"), bool(inst["solid"]), bool(inst["cast_shadow"]))
        xf = u.Transform(
            location=u.Vector(*inst["loc"]),
            rotation=u.Rotator(roll=float(inst["rot_pyr"][2]), pitch=float(inst["rot_pyr"][0]), yaw=float(inst["rot_pyr"][1])),
            scale=u.Vector(*inst["scale"]),
        )
        batches.setdefault(bkey, []).append(xf)

    total_hism_instances = 0
    for (mkey, mtag, solid, cast_shadow), xfs in batches.items():
        hism = add_subobject(hism_host, u.HierarchicalInstancedStaticMeshComponent)
        hism.set_mobility(u.ComponentMobility.STATIC)
        hism.set_static_mesh(mesh_objs[mkey])
        mo = resolve_mat_tag(mtag, mkey)
        if mo is not None:
            for si in range(max(1, hism.get_num_materials())):
                hism.set_material(si, mo)
        if solid:
            hism.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            hism.set_collision_profile_name("BlockAll")
        else:
            hism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            hism.set_collision_profile_name("NoCollision")
        hism.set_editor_property("cast_shadow", bool(cast_shadow))
        hism.set_editor_property("affect_distance_field_lighting", bool(solid))
        hism.set_editor_property("receives_decals", False)
        hism.add_instances(xfs, False)
        total_hism_instances += len(xfs)

    # -------------------------------------------------------------------------
    # 7b) SEAMLESSLY ATTACH FIRST SPLIT ROOM ("三岔分流岩厅") BEHIND DEEPARCH!
    # -------------------------------------------------------------------------
    if split_plan and split_cat:
        spawn_mesh("CAV_R9_SplitTerrain", "r9_split_terrain", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0),
                   solid=True, cast_shadow=True, affect_df=True)

        # Shallow dark reflective subterranean river stream water plane (scoped strictly to river ford X=5150..7750, Y=-3050..-2020!)
        sw_sx = 2600.0 / max(1.0, cw["size_cm"][0])
        sw_sy = 1030.0 / max(1.0, cw["size_cm"][1])
        sw_cx = 0.5 * (cw["min_cm"][0] + cw["max_cm"][0]) * sw_sx
        sw_cy = 0.5 * (cw["min_cm"][1] + cw["max_cm"][1]) * sw_sy
        spawn_mesh("CAV_R9_SubterraneanStreamWater", "r4_water_plane",
                   (6450.0 - sw_cx, -2535.0 - sw_cy, float(split_plan["water_z"])), (0.0, 0.0, 0.0), (sw_sx, sw_sy, 1.0),
                   mat_override=mat_water, solid=False, cast_shadow=False, affect_df=False)

        for rec in split_plan["wall_cliffs"] + split_plan["ceiling_cliffs"]:
            # Open Split Room's temporary Left Mine back plug when Mine Room 01 is seamlessly attached!
            if mine01_plan and mine01_cat and rec["label"] == "CAV_R9_Mine_EndBack":
                continue
            spawn_mesh(rec["label"], rec["key"], rec["loc"], rec["rot_pyr"], rec["scale"],
                       mat_override=resolve_mat_tag(rec.get("mat_tag", "default")),
                       solid=rec["solid"], cast_shadow=rec["cast_shadow"], affect_df=rec["affect_df"])

        for rec in split_plan["hero_props"]:
            mtag = "mine_oak" if (mine01_plan and rec["label"] == "CAV_R9_Mine_TimberPortal") else rec.get("mat_tag", "default")
            spawn_mesh(rec["label"], rec["key"], rec["loc"], rec["rot_pyr"], rec["scale"],
                       mat_override=resolve_mat_tag(mtag, rec["key"]),
                       solid=rec["solid"], cast_shadow=rec["cast_shadow"], affect_df=rec["affect_df"],
                       tags=rec.get("tags"), mat_tag=mtag)

        # Split Room ue5-lighting-workflow practical lights (0 torches, Unitless, k=6.2..6.8, InvExp=0.76, Vol=0.0, NoShadow!)
        for fs in split_plan["fire_sites"]:
            pl = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(*fs["light_loc"]), u.Rotator())
            pl.set_actor_label(f"CAV_R9_Light_{fs['name']}")
            plc = pl.point_light_component
            plc.set_mobility(u.ComponentMobility.MOVABLE)
            plc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            plc.set_use_inverse_squared_falloff(False)
            plc.set_light_falloff_exponent(float(fs["falloff_exp"]))
            plc.set_intensity(float(fs["intensity"]))
            rgb = fs["rgb"]
            plc.set_editor_property("light_color", u.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
            plc.set_editor_property("attenuation_radius", float(fs["radius"]))
            plc.set_editor_property("source_radius", float(fs["source_radius"]))
            plc.set_editor_property("soft_source_radius", float(fs["soft_source_radius"]))
            set_prop_safe(plc, "inverse_exposure_blend", float(fs["inv_exp"]))
            set_prop_safe(plc, "specular_scale", float(fs["spec_scale"]))
            plc.set_cast_shadows(False)
            plc.set_editor_property("cast_volumetric_shadow", False)
            plc.set_editor_property("volumetric_scattering_intensity", 0.0)
            plc.set_editor_property("max_draw_distance", float(fs["max_draw"]))
            plc.set_editor_property("max_distance_fade_range", float(fs["fade_range"]))

        # Room 2 Subterranean Horror Chiaroscuro Fills (calibrated for higher-albedo limestone walls ->
        # cohesive dark horror crossroad mean ~18-24 with eerie directional hints: Mine amber / River teal / Crystal violet!)
        split_bounces = [
            ("CAV_R9_Bounce_DeepArchLink", (3120.0, -1180.0, 310.0),  8.20, 1680.0, 6.4, (138, 164, 196)),
            ("CAV_R9_Bounce_TunnelMid",    (3580.0, -1720.0, 325.0),  8.50, 1720.0, 6.4, (132, 160, 196)),
            ("CAV_R9_Bounce_TunnelEntry",  (4240.0, -2450.0, 360.0),  7.80, 1680.0, 6.4, (136, 162, 194)),
            ("CAV_R9_Bounce_HubCenter",    (5460.0, -2450.0, 480.0), 10.80, 2200.0, 6.0, (146, 170, 198)),
            ("CAV_R9_Bounce_VaultCeiling", (5580.0, -2450.0, 820.0),  7.60, 2300.0, 6.2, (110, 150, 200)),
            ("CAV_R9_Bounce_MineArch",     (5550.0, -3380.0, 340.0), 10.20, 1620.0, 6.5, (212, 170, 124)),
            ("CAV_R9_Bounce_MineAlcove",   (5550.0, -3960.0, 250.0),  8.60, 1550.0, 6.6, (200, 168, 132)),
            ("CAV_R9_Bounce_RiverArch",    (6540.0, -2450.0, 340.0),  9.20, 1660.0, 6.5, (102, 166, 214)),
            ("CAV_R9_Bounce_RiverAlcove",  (7180.0, -2450.0, 240.0),  9.80, 1620.0, 6.5, ( 86, 156, 218)),
            ("CAV_R9_Bounce_CrystalCleft", (5550.0, -1420.0, 310.0),  8.80, 1620.0, 6.5, (116, 144, 222)),
            ("CAV_R9_Bounce_CrystalLower", (5550.0, -1040.0, 110.0),  9.60, 1500.0, 6.5, (106, 134, 228)),
        ]
        for blbl, bloc, bint, brad, bexp, brgb in split_bounces:
            bp = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(*bloc), u.Rotator())
            bp.set_actor_label(blbl)
            bpc = bp.point_light_component
            bpc.set_mobility(u.ComponentMobility.MOVABLE)
            bpc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            bpc.set_use_inverse_squared_falloff(False)
            bpc.set_light_falloff_exponent(float(bexp))
            bpc.set_intensity(float(bint))
            bpc.set_editor_property("light_color", u.Color(r=brgb[0], g=brgb[1], b=brgb[2], a=255))
            bpc.set_editor_property("attenuation_radius", float(brad))
            bpc.set_editor_property("source_radius", 160.0)
            bpc.set_editor_property("soft_source_radius", 220.0)
            set_prop_safe(bpc, "inverse_exposure_blend", 0.76)
            set_prop_safe(bpc, "specular_scale", 0.16)
            bpc.set_cast_shadows(False)
            bpc.set_editor_property("cast_volumetric_shadow", False)
            bpc.set_editor_property("volumetric_scattering_intensity", 0.0)
            bpc.set_editor_property("max_draw_distance", 4800.0)
            bpc.set_editor_property("max_distance_fade_range", 1000.0)

    # -------------------------------------------------------------------------
    # 7c) SEAMLESSLY ATTACH FIRST MINERS' AREA ("矿工一区 · 轨道转盘采掘厅") BEHIND SPLIT ROOM MINE PORTAL!
    # -------------------------------------------------------------------------
    if mine01_plan and mine01_cat:
        spawn_mesh("CAV_R10_Mine01Terrain", "r10_mine01_terrain", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0),
                   solid=True, cast_shadow=True, affect_df=True)

        for rec in mine01_plan["wall_cliffs"] + mine01_plan["ceiling_cliffs"]:
            spawn_mesh(rec["label"], rec["key"], rec["loc"], rec["rot_pyr"], rec["scale"],
                       mat_override=resolve_mat_tag(rec.get("mat_tag", "default")),
                       solid=rec["solid"], cast_shadow=rec["cast_shadow"], affect_df=rec["affect_df"])

        for rec in mine01_plan["hero_props"]:
            mtag = rec.get("mat_tag", "default")
            spawn_mesh(rec["label"], rec["key"], rec["loc"], rec["rot_pyr"], rec["scale"],
                       mat_override=resolve_mat_tag(mtag, rec["key"]),
                       solid=rec["solid"], cast_shadow=rec["cast_shadow"], affect_df=rec["affect_df"],
                       tags=rec.get("tags"), mat_tag=mtag)

        # Mine Room 01 HORROR CHIAROSCURO subterranean fills (empirically calibrated k=5.6..6.4 tight pools!)
        # Replaces flat overlapping R=22-34m fill with dramatic focal pools on Turntable, Mezzanine, Collapsed Drift & Backlit South Gate!
        m1_horror_overrides = {
            "CAV_R10_Bounce_EntryAditMid":   (13.50, 1680.0, 6.4, (180, 178, 174)),
            "CAV_R10_Bounce_EntryMouth":     (14.50, 1880.0, 6.1, (152, 172, 196)),
            "CAV_R10_Bounce_TurntableCtr":   (17.50, 2350.0, 5.8, (150, 174, 204)),
            "CAV_R10_Bounce_VaultCeiling":   (12.50, 2550.0, 6.0, (108, 150, 204)),
            "CAV_R10_Bounce_WestMezzanine":  (16.50, 1800.0, 6.3, (212, 176, 134)),
            "CAV_R10_Bounce_WestDeckUpper":  (16.50, 1650.0, 6.4, (214, 174, 130)),
            "CAV_R10_Bounce_WestRampNW":     (11.50, 1520.0, 6.4, (192, 168, 142)),
            "CAV_R10_Bounce_EastOreFace":    (18.50, 2050.0, 6.0, (130, 162, 200)),
            "CAV_R10_Bounce_EastCartB":      (12.00, 1580.0, 6.4, (156, 172, 190)),
            "CAV_R10_Bounce_NookNE":         (17.00, 1650.0, 6.4, (212, 174, 128)),
            "CAV_R10_Bounce_SouthExitArch":  (14.50, 1750.0, 6.3, (132, 162, 198)),
            "CAV_R10_Bounce_SouthExitDeep":  (20.50, 1750.0, 6.1, ( 98, 154, 224)),
        }
        for bl in mine01_plan["bounce_lights"]:
            ov = m1_horror_overrides.get(bl["label"])
            bi, br, bk, brgb = ov if ov else (float(bl["intensity"]) * 3.2, float(bl["radius"]) * 0.85, 6.2, bl["rgb"])
            bp = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(*bl["loc"]), u.Rotator())
            bp.set_actor_label(bl["label"])
            bpc = bp.point_light_component
            bpc.set_mobility(u.ComponentMobility.MOVABLE)
            bpc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            bpc.set_use_inverse_squared_falloff(False)
            bpc.set_light_falloff_exponent(float(bk))
            bpc.set_intensity(float(bi))
            bpc.set_editor_property("light_color", u.Color(r=brgb[0], g=brgb[1], b=brgb[2], a=255))
            bpc.set_editor_property("attenuation_radius", float(br))
            bpc.set_editor_property("source_radius", 160.0)
            bpc.set_editor_property("soft_source_radius", 220.0)
            set_prop_safe(bpc, "inverse_exposure_blend", 0.76)
            set_prop_safe(bpc, "specular_scale", 0.16)
            bpc.set_cast_shadows(False)
            bpc.set_editor_property("cast_volumetric_shadow", False)
            bpc.set_editor_property("volumetric_scattering_intensity", 0.0)
            bpc.set_editor_property("max_draw_distance", 4800.0)
            bpc.set_editor_property("max_distance_fade_range", 1000.0)

    # -------------------------------------------------------------------------
    # 7d) SEAMLESSLY ATTACH SECOND MINERS' AREA ("矿工二区 V2 · 宽阔龙门绞车决战大厅") BEHIND MINE01 SOUTH GATE!
    # -------------------------------------------------------------------------
    if mine02_plan and mine02_cat:
        spawn_mesh("CAV_R11_Mine02Terrain", "r11_mine02_terrain", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0),
                   solid=True, cast_shadow=True, affect_df=True)

        # Narrow dark reflective rock seepage water trench tucked strictly beneath West Catwalk (X=3060..3980, Y=-9200..-11500!)
        tw_sx = 920.0 / max(1.0, cw["size_cm"][0])
        tw_sy = 2300.0 / max(1.0, cw["size_cm"][1])
        tw_cx = 0.5 * (cw["min_cm"][0] + cw["max_cm"][0]) * tw_sx
        tw_cy = 0.5 * (cw["min_cm"][1] + cw["max_cm"][1]) * tw_sy
        spawn_mesh("CAV_R11_WestSumpWater", "r4_water_plane",
                   (3520.0 - tw_cx, -10350.0 - tw_cy, float(mine02_plan["water_z"])), (0.0, 0.0, 0.0), (tw_sx, tw_sy, 1.0),
                   mat_override=mat_water, solid=False, cast_shadow=False, affect_df=False)

        for rec in mine02_plan["hero_props"]:
            mtag = rec.get("mat_tag", "default")
            spawn_mesh(rec["label"], rec["key"], rec["loc"], rec["rot_pyr"], rec["scale"],
                       mat_override=resolve_mat_tag(mtag, rec["key"]),
                       solid=rec["solid"], cast_shadow=rec["cast_shadow"], affect_df=rec["affect_df"],
                       tags=rec.get("tags"), mat_tag=mtag)

        # Mine Room 02 HORROR CHIAROSCURO subterranean focal pools (empirically calibrated k=5.5..6.4 + MaxDraw=6000!)
        for bl in mine02_plan["bounce_lights"]:
            bp = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(*bl["loc"]), u.Rotator())
            bp.set_actor_label(bl["label"])
            bpc = bp.point_light_component
            bpc.set_mobility(u.ComponentMobility.MOVABLE)
            bpc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            bpc.set_use_inverse_squared_falloff(False)
            bpc.set_light_falloff_exponent(float(bl["falloff_exp"]))
            bpc.set_intensity(float(bl["intensity"]))
            brgb = bl["rgb"]
            bpc.set_editor_property("light_color", u.Color(r=brgb[0], g=brgb[1], b=brgb[2], a=255))
            bpc.set_editor_property("attenuation_radius", float(bl["radius"]))
            bpc.set_editor_property("source_radius", 160.0)
            bpc.set_editor_property("soft_source_radius", 220.0)
            set_prop_safe(bpc, "inverse_exposure_blend", 0.76)
            set_prop_safe(bpc, "specular_scale", 0.16)
            bpc.set_cast_shadows(False)
            bpc.set_editor_property("cast_volumetric_shadow", False)
            bpc.set_editor_property("volumetric_scattering_intensity", 0.0)
            bpc.set_editor_property("max_draw_distance", 6000.0)
            bpc.set_editor_property("max_distance_fade_range", 1200.0)

    # -------------------------------------------------------------------------
    # 7e) SEAMLESSLY ATTACH ROOM 5 — MINE BOSS ARENA ("深核巨窟 · 断脉矿炉领主殿", R12_MineBossArena)!
    # -------------------------------------------------------------------------
    if mineboss_plan and mineboss_cat:
        spawn_mesh("CAV_R12_BossArenaTerrain", "r12_boss_terrain", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0),
                   solid=True, cast_shadow=True, affect_df=True)

        # Recessed E & W outer perimeter seepage moats tucked strictly behind low stone retaining curbs!
        mw_sx = 1280.0 / max(1.0, cw["size_cm"][0])
        mw_sy = 4150.0 / max(1.0, cw["size_cm"][1])
        mw_cx = 0.5 * (cw["min_cm"][0] + cw["max_cm"][0]) * mw_sx
        mw_cy = 0.5 * (cw["min_cm"][1] + cw["max_cm"][1]) * mw_sy
        for m_lbl, m_x in (("CAV_R12_WestMoatWater", 3260.0), ("CAV_R12_EastMoatWater", 7840.0)):
            spawn_mesh(m_lbl, "r4_water_plane",
                       (m_x - mw_cx, -16350.0 - mw_cy, float(mineboss_plan["moat_water_z"])),
                       (0.0, 0.0, 0.0), (mw_sx, mw_sy, 1.0),
                       mat_override=mat_water, solid=False, cast_shadow=False, affect_df=False)

        for rec in mineboss_plan["hero_props"]:
            mtag = rec.get("mat_tag", "default")
            spawn_mesh(rec["label"], rec["key"], rec["loc"], rec["rot_pyr"], rec["scale"],
                       mat_override=resolve_mat_tag(mtag, rec["key"]),
                       solid=rec["solid"], cast_shadow=rec["cast_shadow"], affect_df=rec["affect_df"],
                       tags=rec.get("tags"), mat_tag=mtag)

        # Boss Spawn Marker Anchor (zero render cost, ready for DungeonBossEncounter wiring!)
        bs_loc = mineboss_plan["boss_spawn_loc"]
        bs_act = actors_sub.spawn_actor_from_class(u.TargetPoint, u.Vector(*bs_loc), u.Rotator(roll=0.0, pitch=0.0, yaw=90.0))
        bs_act.set_actor_label("CAV_R12_BossSpawnAnchor")
        bs_act.set_editor_property("tags", ["DungeonBoss.SpawnPoint", "MineBranch.BossArena"])

        # Room 5 3-Act Subterranean Horror Chiaroscuro Focal Pools (100% ue5-lighting-workflow!)
        for bl in mineboss_plan["bounce_lights"]:
            bp = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(*bl["loc"]), u.Rotator())
            bp.set_actor_label(bl["label"])
            bpc = bp.point_light_component
            bpc.set_mobility(u.ComponentMobility.MOVABLE)
            bpc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            bpc.set_use_inverse_squared_falloff(False)
            bpc.set_light_falloff_exponent(float(bl["falloff_exp"]))
            bpc.set_intensity(float(bl["intensity"]))
            brgb = bl["rgb"]
            bpc.set_editor_property("light_color", u.Color(r=brgb[0], g=brgb[1], b=brgb[2], a=255))
            bpc.set_editor_property("attenuation_radius", float(bl["radius"]))
            bpc.set_editor_property("source_radius", float(bl.get("source_radius", 170.0)))
            bpc.set_editor_property("soft_source_radius", float(bl.get("soft_source_radius", 240.0)))
            set_prop_safe(bpc, "inverse_exposure_blend", 0.76)
            set_prop_safe(bpc, "specular_scale", float(bl.get("spec_scale", 0.16)))
            bpc.set_cast_shadows(False)
            bpc.set_editor_property("cast_volumetric_shadow", False)
            bpc.set_editor_property("volumetric_scattering_intensity", 0.0)
            bpc.set_editor_property("max_draw_distance", 6800.0)
            bpc.set_editor_property("max_distance_fade_range", 1400.0)

    # -------------------------------------------------------------------------
    # 8) PlayerStart, Expanded NavMeshBoundsVolume (All 5 Rooms!) & Entry + Boss Vault Return Portals
    # -------------------------------------------------------------------------
    ps_cfg = plan["player_start"]
    ps = actors_sub.spawn_actor_from_class(
        u.PlayerStart, u.Vector(*ps_cfg["loc"]), u.Rotator(roll=0.0, pitch=0.0, yaw=float(ps_cfg["yaw"]))
    )
    ps.set_actor_label("CAV_R8_PlayerStart")

    nav_vol = actors_sub.spawn_actor_from_class(u.NavMeshBoundsVolume, u.Vector(3600.0, -9100.0, 200.0), u.Rotator())
    nav_vol.set_actor_label("CAV_R8_NavMeshBounds")
    nav_vol.set_actor_scale3d(u.Vector(74.0, 128.0, 22.0))

    portal_cls = u.load_class(None, "/Script/FPSGAME.SceneTestPortal")
    portal_frame_sm = u.load_asset("/Game/Props/GamedevPortal20260922/SM_GamedevPortal_Frame")
    portal_energy_sm = u.load_asset("/Game/Props/GamedevPortal20260922/SM_GamedevPortal_Energy")

    def style_scene_portal(p_act, label_text: str, color_rgba):
        """Pre-applies the real sculpted GamedevPortal frame/energy meshes & Chinese prompt text
        (mirrors ASceneTestPortal::Configure so Editor & D3D12 views never show raw white Cubes or '文本'!)."""
        if portal_frame_sm and portal_energy_sm:
            for comp in p_act.get_components_by_class(u.StaticMeshComponent):
                cn = comp.get_name()
                if cn == "Frame0":
                    comp.set_static_mesh(portal_frame_sm)
                    comp.set_relative_location(u.Vector(0.0, 0.0, 0.0), False, False)
                    comp.set_relative_rotation(u.Rotator(0.0, 0.0, 0.0), False, False)
                    comp.set_relative_scale3d(u.Vector(1.0, 1.0, 1.0))
                    comp.set_visibility(True)
                    comp.set_collision_profile_name("BlockAll")
                    comp.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
                    comp.set_editor_property("cast_shadow", True)
                elif cn == "Frame1":
                    comp.set_static_mesh(portal_energy_sm)
                    comp.set_relative_location(u.Vector(0.0, 0.0, 0.0), False, False)
                    comp.set_relative_rotation(u.Rotator(0.0, 0.0, 0.0), False, False)
                    comp.set_relative_scale3d(u.Vector(1.0, 1.0, 1.0))
                    comp.set_visibility(True)
                    comp.set_collision_profile_name("NoCollision")
                    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
                    comp.set_editor_property("cast_shadow", False)
                elif cn == "Frame2":
                    comp.set_visibility(False)
                    comp.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            b_pf = portal_frame_sm.get_bounding_box()
            sign_z = float(b_pf.max.z) + 45.0
        else:
            sign_z = 260.0
        for trc in p_act.get_components_by_class(u.TextRenderComponent):
            trc.set_text(f"{label_text}\n[E] 进入（2 米内）")
            trc.set_text_render_color(color_rgba)
            trc.set_relative_location(u.Vector(12.0, 0.0, sign_z), False, False)

    if portal_cls:
        for p in plan["portals"]:
            p_act = actors_sub.spawn_actor_from_class(
                portal_cls, u.Vector(*p["loc"]), u.Rotator(roll=0.0, pitch=0.0, yaw=float(p["yaw"]))
            )
            p_act.set_actor_label(p["label"])
            p_act.set_editor_property("tags", ["QuarryCavern.ReturnPortal"])
            style_scene_portal(p_act, p["text"], u.Color(r=110, g=220, b=255, a=255))
        # Stage Boss Arena (Room 5) intentionally has NO return portal in the Treasure Vault!

    # -------------------------------------------------------------------------
    # 9) STRICT UE-Side Integrity, 100% Rock/Cliff Collision, Zero-Sun/Zero-Torch/Zero-Tree Audit!
    # -------------------------------------------------------------------------
    all_actors = actors_sub.get_all_level_actors()
    null_mesh_count = 0
    default_mat_count = 0
    point_lights = 0
    shadow_point_lights = 0
    inv_sq_point_lights = 0
    sun_or_spot_lights = 0
    torches_or_trees = 0
    rock_collision_violations = []
    for a in all_actors:
        lbl = a.get_actor_label()
        if isinstance(a, (u.DirectionalLight, u.SpotLight, u.SkyAtmosphere)):
            sun_or_spot_lights += 1
        elif isinstance(a, u.StaticMeshActor) and lbl != "CAV_R8_HISM_Dressing":
            smc = a.static_mesh_component
            if not smc or not smc.static_mesh:
                null_mesh_count += 1
            else:
                sm = smc.static_mesh
                mname = sm.get_name()
                if any(f in lbl for f in ("Torch", "Hornbeam", "Brazier", "Lantern", "Lamp", "Gibbet")) or any(
                    f in mname for f in ("WrappedHearthTorch", "SM_Prop_Lantern", "lamp_medieval_iron", "SM_CAV_R9_LanternGibbet")
                ):
                    torches_or_trees += 1
                for si in range(max(1, smc.get_num_materials())):
                    m = smc.get_material(si)
                    if not m or "WorldGridMaterial" in m.get_name():
                        default_mat_count += 1
                # Assert 100% exact collision on EVERY VDB cavern shell, cliff wall, ceiling, jamb, cheek, tunnel, adit, mezzanine, turntable & stepping stone across ALL 3 rooms!
                if any(k in lbl for k in ("CAV_VDB_", "Wall_", "Ceil_", "DeepArch_Jamb", "DeepArch_Back", "DeepArch_Lintel", "IslandSkirt", "FrontStairFlank", "Alcove_MossRock", "Tun_", "_Jamb", "_Cheek", "_EndBack", "_ArchBrow", "WayfinderPlinth", "River_StepStone", "Adit_Wall", "Adit_Mouth", "AditTimberGallery", "EastDrift_Back", "West_MezzanineDeck", "Center_RailTurntable", "Mine01VaultShell", "FloorDuckboards", "R11_NorthDrift", "R11_NorthTerrace", "R11_HoistGantry", "R11_WestCatwalk", "R11_EastSwitchback", "R11_Mine02Terrain", "R12_BossArenaTerrain", "R12_NorthApproach", "R12_ArenaRing", "R12_FourCoverPillars", "R12_SouthBossDais", "R12_SouthFracturedMonolith", "R12_RewardGateArch")):
                    ce = smc.get_collision_enabled()
                    bs = sm.get_editor_property("body_setup")
                    tf = str(bs.get_editor_property("collision_trace_flag")) if bs else "NONE"
                    if ce != u.CollisionEnabled.QUERY_AND_PHYSICS or "USE_COMPLEX_AS_SIMPLE" not in tf:
                        rock_collision_violations.append(f"{lbl} ({mname}): ce={ce} tf={tf}")
        elif isinstance(a, u.StaticMeshActor) and lbl == "CAV_R8_HISM_Dressing":
            for h in a.get_components_by_class(u.HierarchicalInstancedStaticMeshComponent):
                sm = h.static_mesh
                if not sm:
                    continue
                mname = sm.get_name()
                if any(k in mname.lower() for k in ("boulder", "rock", "cliff")):
                    ce = h.get_collision_enabled()
                    bs = sm.get_editor_property("body_setup")
                    tf = str(bs.get_editor_property("collision_trace_flag")) if bs else "NONE"
                    if ce != u.CollisionEnabled.QUERY_AND_PHYSICS or "USE_COMPLEX_AS_SIMPLE" not in tf:
                        rock_collision_violations.append(f"HISM:{mname}({h.get_instance_count()}): ce={ce} tf={tf}")
        elif isinstance(a, u.PointLight):
            point_lights += 1
            plc = a.point_light_component
            if plc.cast_shadows:
                shadow_point_lights += 1
            if plc.get_editor_property("use_inverse_squared_falloff"):
                inv_sq_point_lights += 1

    if null_mesh_count > 0 or default_mat_count > 0:
        raise RuntimeError(f"UE integrity audit FAILED: null_meshes={null_mesh_count}, default_mats={default_mat_count}")
    if inv_sq_point_lights > 0 or shadow_point_lights > 0:
        raise RuntimeError(f"Lighting workflow violation: inv_sq_lights={inv_sq_point_lights}, shadow_point_lights={shadow_point_lights}")
    if sun_or_spot_lights > 0 or torches_or_trees > 0:
        raise RuntimeError(f"R9 constraint violation: sun_or_spot={sun_or_spot_lights}, torches_or_trees={torches_or_trees}")
    if rock_collision_violations:
        raise RuntimeError("Rock/cliff collision violations:\n  " + "\n  ".join(rock_collision_violations))

    # Mount Dedicated Reusable Mine PCG (`PCG_MineCavernMaster`) onto Mine Room 01 if graph asset exists
    # (Follow up full map rebuilds with Run-MinePCGGenerate.ps1 to execute PCGWorldPartitionBuilder and bake HISM instances!)
    try:
        if lib.does_asset_exist("/Game/ForestPathStudy/VillageRegion/QuarryCavern/MinePCG/PCG_MineCavernMaster"):
            import sys as _sys
            _this_dir = str(Path(__file__).resolve().parent)
            if _this_dir not in _sys.path:
                _sys.path.insert(0, _this_dir)
            import author_mine_room01_pcg as _mpcg
            _mpcg.mount_mine_room01_pcg(save_level=False)
            print("[CAV-R10] Mounted PCG_Mine01_MasterVolume (run Run-MinePCGGenerate.ps1 to bake HISM instances)")
    except Exception as _exc:
        print(f"[CAV-R10] Warning: Mine PCG mount skipped: {_exc}")

    if not save_utils.save_map(world, SUBJECT_MAP):
        raise RuntimeError(f"Failed saving map {SUBJECT_MAP}")

    # -------------------------------------------------------------------------
    # 10) DELETE Obsolete Conflicting R4 Road/Terrain/Mist Assets (0 Referencers!)
    # -------------------------------------------------------------------------
    deleted_assets = []
    skipped_assets = []
    for old_path in OBSOLETE_R4_ASSETS_TO_DELETE:
        if lib.does_asset_exist(old_path):
            refs = lib.find_package_referencers_for_asset(old_path, load_assets_to_confirm=False)
            # Only delete when nothing else in the project references it!
            clean_refs = [r for r in refs if r != old_path]
            if not clean_refs:
                ok = lib.delete_asset(old_path)
                if ok:
                    deleted_assets.append(old_path)
                else:
                    skipped_assets.append({"path": old_path, "reason": "delete_asset returned False"})
            else:
                skipped_assets.append({"path": old_path, "reason": f"referenced by {clean_refs[:3]}"})

    receipt = {
        "batch": "QuarryCavern-R8-DungeonEntryCamp",
        "map": SUBJECT_MAP,
        "reference_video": "https://youtu.be/OHw1u9rOCE0",
        "reused_facility_components": {
            "goddess_statue": "/Game/Dungeons/GoddessStatue20260922/Meshes/SM_GoddessStatue_Diana",
            "shrine_pedestal": "/Game/Dungeons/ShrineV2_20260927/Meshes/SM_ShrineV2_Pedestal",
            "entry_workbench": "/Game/Building/Workbench/Meshes/SM_WBStandalone_Workbench",
        },
        "reused_road_pcg_textures": [
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyColor",
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyNormal",
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyARH",
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TireColor",
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TireNormal",
            "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TireARH",
        ],
        "r8_assets": r8_cat,
        "r9_split_assets": split_cat,
        "r10_mine01_assets": mine01_cat,
        "deleted_obsolete_r4_assets": deleted_assets,
        "skipped_obsolete_r4_assets": skipped_assets,
        "blender_bvh_audit": plan["audit"],
        "split_room_bvh_audit": split_plan["audit"] if split_plan else None,
        "mine01_bvh_audit": mine01_plan["audit"] if mine01_plan else None,
        "ue_stats": {
            "total_actors": len(all_actors),
            "hero_static_meshes": hero_mesh_count,
            "hism_components": len(batches),
            "hism_instances": total_hism_instances,
            "point_lights": point_lights,
            "shadow_casting_point_lights": shadow_point_lights,
            "inverse_squared_point_lights": inv_sq_point_lights,
            "null_mesh_count": null_mesh_count,
            "default_mat_count": default_mat_count,
        },
        "player_start": ps_cfg,
        "open_command": f"open {SUBJECT_MAP}",
        "return_command": "open /Game/GameMaps/L_ForestPathVillage",
        "runtime_tested": False,
    }
    rpath = RECEIPT_DIR / "scene1-r8-camp-receipt.json"
    rpath.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"CAVERN_R8_CAMP_OK | actors={len(all_actors)} | hero_meshes={hero_mesh_count} | "
        f"hism={len(batches)} ({total_hism_instances} inst) | point_lights={point_lights} "
        f"(inv_sq={inv_sq_point_lights}, shadow={shadow_point_lights}) | deleted_old={len(deleted_assets)}"
    )


if __name__ == "__main__":
    main()
