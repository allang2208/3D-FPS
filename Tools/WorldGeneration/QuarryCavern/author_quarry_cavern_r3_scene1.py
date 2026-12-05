"""UE 5.8 Headless Authoring Script for White Cliffs Quarry Cavern Dungeon — Scene 1:
'白崖天坑溶洞 · 幽潭古木前厅' (White Cliffs Sinkhole Grotto)
Saved to: /Game/GameMaps/Design/L_QuarryCavern_Subject

100% faithfully replicates Magnet VFX's UE5 Cave Design Language (OHw1u9rOCE0) adapted to FPSGAME's
realistic White Cliffs limestone & damp subterranean karst palette:
  1. 360-degree enclosing monumental cavern bowl built purely from overlapping 3D Quixel Megascans
     cliff assemblies (zero procedural box/extruded tunnel geometry!).
  2. Light-tight vaulted ceiling with a natural jagged skylight chasm above (X=1680, Y=640, Z=1580)
     draped in hanging English Ivy & Mile-a-Minute Vines, letting an angled Directional Sunbeam
     (Pitch=-62.6, Yaw=-107.9) carve a dramatic diagonal volumetric god-ray shaft onto the central island.
  3. Expansive dark mirror-reflective subterranean pool (Z=0) over a solid walkable cobble seabed (Z=-58),
     reflecting the sunlit European Hornbeam tree, golden god-rays, and warm flickering shoreline torches.
  4. Playable 1st-person exploration route from iconic foreground silhouette framing (PlayerStart)
     -> entry rocky shelf & weathered quarry supplies -> descending ruin steps -> curved wet rocky
     causeway & stepping stones -> triple-flight mossy castle stone stairs -> sunlit terraced central
     island (Hornbeam oasis, 3D moss cushions, ferns, mushrooms, ancient medieval sanctuary stone altar,
     fire-ringed rim) -> back descending stairs -> mist-lit deep cavern continuation archway.
  5. Strict adherence to fpsgame-performance-development.md (HISM batching, Nanite meshes, budgeted
     local lights with MaxDrawDistance & only 3 hero shadow casters, bounded VRAM, Lumen + Hardware RT preserved).
"""
import json
import math
import random
from pathlib import Path

import unreal as u

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R3_MagnetCaveStudy")
RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/R3_SinkholeGrotto")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

SUBJECT_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
BASE_PKG = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto"
MAT_PKG = f"{BASE_PKG}/Materials"

lib = u.EditorAssetLibrary
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def load_catalog():
    return json.loads((SRC_ROOT / "r3-mesh-bounds-catalog.json").read_text(encoding="utf-8"))


def add_subobject(actor, cls):
    sub = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    bf = u.SubobjectDataBlueprintFunctionLibrary
    parent = sub.k2_gather_subobject_data_for_instance(actor)[0]
    handle, err = sub.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent, new_class=cls))
    obj = bf.get_associated_object(bf.get_data(handle))
    if not obj:
        raise RuntimeError(f"add_subobject({cls}) failed: {err}")
    return obj


def rot_xy(x, y, yaw_deg):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return x * c - y * s, x * s + y * c


def compute_centered_pos(target_xyz, yaw_deg, scale_xyz, min_cm, max_cm, z_mode="bottom", embed_cm=0.0):
    """Compute actor origin so the mesh's true XY geometric center lands on target_xy, and Z aligns
    either bottom ('bottom'), top ('top'), or center ('center') cleanly to target_z."""
    cx = 0.5 * (min_cm[0] + max_cm[0]) * scale_xyz[0]
    cy = 0.5 * (min_cm[1] + max_cm[1]) * scale_xyz[1]
    rx, ry = rot_xy(cx, cy, yaw_deg)
    ax = target_xyz[0] - rx
    ay = target_xyz[1] - ry
    if z_mode == "bottom":
        az = target_xyz[2] - min_cm[2] * scale_xyz[2] - embed_cm
    elif z_mode == "top":
        az = target_xyz[2] - max_cm[2] * scale_xyz[2] - embed_cm
    elif z_mode == "center":
        cz = 0.5 * (min_cm[2] + max_cm[2]) * scale_xyz[2]
        az = target_xyz[2] - cz - embed_cm
    else:
        az = target_xyz[2] - embed_cm
    return (ax, ay, az)


def main():
    cat = load_catalog()
    fab = cat["fab_meshes"]
    loc = cat["local_meshes"]
    mats = cat["materials"]

    # Helper to load StaticMesh + bounds metadata by key
    mesh_objs = {}
    mesh_meta = {}

    for role, entry in fab.items():
        for vi, var in enumerate(entry["variants"]):
            k = role if len(entry["variants"]) == 1 else f"{role}_v{vi}"
            sm = u.load_asset(var["path"].split(".")[0])
            if not sm:
                raise RuntimeError(f"Failed loading Fab mesh {k}: {var['path']}")
            mesh_objs[k] = sm
            mesh_meta[k] = var

    for key, var in loc.items():
        sm = u.load_asset(var["path"].split(".")[0])
        if sm:
            mesh_objs[key] = sm
            mesh_meta[key] = var

    # Load materials
    mat_water = u.load_asset(mats["water_master"].split(".")[0])
    mat_ceil_dark = u.load_asset(mats["mi_ceiling_dark"].split(".")[0])
    mat_fg_sil = u.load_asset(mats["mi_fg_silhouette"].split(".")[0])
    mat_local_wet = u.load_asset(mats["mi_local_override_wet"].split(".")[0])
    mat_mist_sun = u.load_asset(mats["mi_mist_sunlit"].split(".")[0])
    mat_mist_arch = u.load_asset(mats["mi_mist_deep_arch"].split(".")[0])
    mat_abyss = u.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Materials/M_CAV_AbyssMist")
    mat_ember = u.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Materials/M_CAV_BrazierEmber")
    mat_cone = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageFakeVolumetricCone")

    # Load Niagara fire systems
    ns_torch_fire = u.load_asset("/Game/TorchFire/FX/NS_TorchFire_Standard")
    ns_hearth_fire = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/NS_StaffHearthFire")
    ns_staff_torch = u.load_asset("/Game/WorldGeneration/TemperateHills/ShopLighting/NS_StaffTorchFire")
    torch_fx_asset = ns_torch_fire or ns_staff_torch
    brazier_fx_asset = ns_hearth_fire or ns_torch_fire

    # -------------------------------------------------------------------------
    # 0) Create clean blank map & set FPSGAMEGameMode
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
    # 1) Atmosphere, Volumetric God-Ray Sun, Cool Cavern SkyLight & Filmic PPV
    # -------------------------------------------------------------------------
    # 1a) SkyAtmosphere (gives authentic blue zenith sky visible through the jagged skylight chasm!)
    sky_atmo = actors_sub.spawn_actor_from_class(u.SkyAtmosphere, u.Vector(1500.0, 0.0, 2600.0), u.Rotator())
    sky_atmo.set_actor_label("CAV_R3_SkyAtmosphere")

    # 1b) Primary Directional Sun slicing diagonally from upper-right skylight (1680, 640, 1580)
    #     straight onto Hero Hornbeam & Central Island (1460, -40, 200)!
    #     Vector = (-220, -680, -1380) -> Pitch = -62.6 deg, Yaw = -107.9 deg!
    sun = actors_sub.spawn_actor_from_class(
        u.DirectionalLight, u.Vector(1680.0, 640.0, 2400.0), u.Rotator(roll=0.0, pitch=-62.6, yaw=-107.9)
    )
    sun.set_actor_label("CAV_R3_SkylightSunShaft")
    dlc = sun.light_component
    dlc.set_mobility(u.ComponentMobility.MOVABLE)
    dlc.set_intensity(17.5)
    dlc.set_editor_property("light_color", u.Color(r=255, g=228, b=190, a=255))
    dlc.set_editor_property("light_source_angle", 2.0)
    dlc.set_cast_shadows(True)
    dlc.set_editor_property("cast_volumetric_shadow", True)
    dlc.set_editor_property("volumetric_scattering_intensity", 9.0)
    dlc.set_editor_property("atmosphere_sun_light", True)
    dlc.set_editor_property("indirect_lighting_intensity", 1.35)

    # 1c) Skylight Beam Reinforcement SpotLight right above jagged skylight rim -> crisp volumetric god-ray cone!
    shaft_spot = actors_sub.spawn_actor_from_class(
        u.SpotLight, u.Vector(1790.0, 960.0, 2180.0), u.Rotator(roll=0.0, pitch=-62.6, yaw=-107.9)
    )
    shaft_spot.set_actor_label("CAV_R3_SkylightVolumetricSpot")
    spc = shaft_spot.spot_light_component
    spc.set_mobility(u.ComponentMobility.MOVABLE)
    spc.set_intensity(5200.0)
    spc.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    spc.set_editor_property("light_color", u.Color(r=255, g=224, b=176, a=255))
    spc.set_editor_property("attenuation_radius", 3800.0)
    spc.set_editor_property("inner_cone_angle", 14.0)
    spc.set_editor_property("outer_cone_angle", 31.0)
    spc.set_editor_property("source_radius", 65.0)
    spc.set_cast_shadows(True)
    spc.set_editor_property("cast_volumetric_shadow", True)
    spc.set_editor_property("volumetric_scattering_intensity", 5.5)
    spc.set_editor_property("indirect_lighting_intensity", 1.15)

    # 1d) Subtle Cool Slate-Blue SkyLight (preserves deep rich cavern shadows without crushing dark rocks to pure black!)
    sky = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(1200.0, 0.0, 2200.0), u.Rotator())
    sky.set_actor_label("CAV_R3_CoolCavernSkyLight")
    slc = sky.light_component
    slc.set_mobility(u.ComponentMobility.MOVABLE)
    slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    cubemap = u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
    if cubemap:
        slc.set_editor_property("cubemap", cubemap)
    slc.set_intensity(0.11)
    slc.set_editor_property("light_color", u.Color(r=142, g=168, b=196, a=255))
    slc.set_cast_shadows(True)
    slc.set_editor_property("volumetric_scattering_intensity", 0.35)

    # 1e) Volumetric ExponentialHeightFog (Magnet VFX signature atmospheric dust-beam medium!)
    fog = actors_sub.spawn_actor_from_class(u.ExponentialHeightFog, u.Vector(1200.0, 0.0, 120.0), u.Rotator())
    fog.set_actor_label("CAV_R3_VolumetricCavernFog")
    fc = fog.component
    fc.set_editor_property("fog_density", 0.0115)
    fc.set_editor_property("fog_height_falloff", 0.14)
    fc.set_editor_property("fog_inscattering_luminance", u.LinearColor(0.014, 0.018, 0.024, 1.0))
    fc.set_editor_property("fog_max_opacity", 0.42)
    fc.set_editor_property("start_distance", 280.0)
    fc.set_editor_property("enable_volumetric_fog", True)
    fc.set_editor_property("volumetric_fog_scattering_distribution", 0.74)
    fc.set_editor_property("volumetric_fog_albedo", u.Color(r=232, g=216, b=194, a=255))
    fc.set_editor_property("volumetric_fog_extinction_scale", 1.75)
    fc.set_editor_property("volumetric_fog_distance", 9500.0)
    fc.set_editor_property("volumetric_fog_static_lighting_scattering_intensity", 1.0)

    # 1f) Unbound PostProcessVolume (Realistic Filmic AgX-inspired high-contrast cavern look, zero neon glare!)
    ppv = actors_sub.spawn_actor_from_class(u.PostProcessVolume, u.Vector(1200.0, 0.0, 200.0), u.Rotator())
    ppv.set_actor_label("CAV_R3_PostProcess")
    ppv.set_editor_property("unbound", True)
    pps = ppv.get_editor_property("settings")
    for prop, val in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM),
        ("override_auto_exposure_min_brightness", True),
        ("auto_exposure_min_brightness", 0.16),
        ("override_auto_exposure_max_brightness", True),
        ("auto_exposure_max_brightness", 1.35),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", -0.22),
        ("override_auto_exposure_speed_up", True),
        ("auto_exposure_speed_up", 3.2),
        ("override_auto_exposure_speed_down", True),
        ("auto_exposure_speed_down", 1.6),
        ("override_bloom_intensity", True),
        ("bloom_intensity", 0.34),
        ("override_bloom_threshold", True),
        ("bloom_threshold", 1.05),
        ("override_vignette_intensity", True),
        ("vignette_intensity", 0.24),
        ("override_film_slope", True),
        ("film_slope", 0.86),
        ("override_film_toe", True),
        ("film_toe", 0.54),
        ("override_film_shoulder", True),
        ("film_shoulder", 0.30),
        ("override_local_exposure_highlight_contrast_scale", True),
        ("local_exposure_highlight_contrast_scale", 0.72),
        ("override_local_exposure_shadow_contrast_scale", True),
        ("local_exposure_shadow_contrast_scale", 0.80),
    ]:
        try:
            pps.set_editor_property(prop, val)
        except Exception as exc:
            print(f"[PPV-SKIP] {prop}: {exc}")
    ppv.set_editor_property("settings", pps)

    # -------------------------------------------------------------------------
    # Placement Helpers (Individual Actors for Hero Architecture + HISM Containers for Instancing!)
    # -------------------------------------------------------------------------
    placed_records = []

    def spawn_mesh(label, key, loc_xyz, rot_pyr=(0.0, 0.0, 0.0), scale_xyz=(1.0, 1.0, 1.0),
                   mat_override=None, solid=True, cast_shadow=True, affect_df=True, tags=None):
        sm = mesh_objs.get(key)
        if not sm:
            raise RuntimeError(f"Unknown mesh key: {key}")
        act = actors_sub.spawn_actor_from_class(
            u.StaticMeshActor,
            u.Vector(float(loc_xyz[0]), float(loc_xyz[1]), float(loc_xyz[2])),
            u.Rotator(roll=float(rot_pyr[2]), pitch=float(rot_pyr[0]), yaw=float(rot_pyr[1])),
        )
        act.set_actor_label(label)
        smc = act.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sm)
        smc.set_editor_property("static_mesh", sm)
        act.set_actor_scale3d(u.Vector(float(scale_xyz[0]), float(scale_xyz[1]), float(scale_xyz[2])))
        if mat_override is not None:
            for si in range(max(1, smc.get_num_materials())):
                smc.set_material(si, mat_override)
        if solid:
            smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            smc.set_collision_profile_name("BlockAll")
        else:
            smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            smc.set_collision_profile_name("NoCollision")
        smc.set_editor_property("cast_shadow", bool(cast_shadow))
        smc.set_editor_property("affect_distance_field_lighting", bool(affect_df))
        smc.set_editor_property("receives_decals", False)
        smc.set_mobility(u.ComponentMobility.STATIC)
        if tags:
            act.set_editor_property("tags", list(tags))
            smc.set_editor_property("component_tags", list(tags))
        placed_records.append({
            "label": label, "key": key, "loc": [round(v, 1) for v in loc_xyz],
            "rot_pyr": [round(v, 1) for v in rot_pyr], "scale": [round(v, 3) for v in scale_xyz],
            "solid": solid,
        })
        return act

    def spawn_centered(label, key, target_xyz, yaw_deg, scale_xyz=(1.0, 1.0, 1.0),
                       pitch_deg=0.0, roll_deg=0.0, z_mode="bottom", embed_cm=0.0,
                       mat_override=None, solid=True, cast_shadow=True, affect_df=True, tags=None):
        mm = mesh_meta[key]
        pos = compute_centered_pos(target_xyz, yaw_deg, scale_xyz, mm["min_cm"], mm["max_cm"], z_mode, embed_cm)
        return spawn_mesh(label, key, pos, (pitch_deg, yaw_deg, roll_deg), scale_xyz,
                          mat_override=mat_override, solid=solid, cast_shadow=cast_shadow,
                          affect_df=affect_df, tags=tags)

    # HISM batch container for repeated boulders, scree, ferns, moss, hanging vines, mist cards
    hism_host = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0.0, 0.0, 0.0), u.Rotator())
    hism_host.set_actor_label("CAV_R3_HISM_Dressing")
    hism_host.static_mesh_component.set_mobility(u.ComponentMobility.STATIC)
    hism_host.static_mesh_component.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    hism_batches = {}  # (key, mat_override_path, solid, cast_shadow) -> list of u.Transform

    def queue_hism(key, pos_xyz, rot_pyr=(0.0, 0.0, 0.0), scale_xyz=(1.0, 1.0, 1.0),
                   mat_override=None, solid=False, cast_shadow=True, centered=True, z_mode="bottom", embed_cm=0.0):
        mm = mesh_meta[key]
        if centered:
            p = compute_centered_pos(pos_xyz, rot_pyr[1], scale_xyz, mm["min_cm"], mm["max_cm"], z_mode, embed_cm)
        else:
            p = pos_xyz
        tr = u.Transform(
            location=u.Vector(float(p[0]), float(p[1]), float(p[2])),
            rotation=u.Rotator(roll=float(rot_pyr[2]), pitch=float(rot_pyr[0]), yaw=float(rot_pyr[1])),
            scale=u.Vector(float(scale_xyz[0]), float(scale_xyz[1]), float(scale_xyz[2])),
        )
        mkey = mat_override.get_path_name() if mat_override else ""
        bkey = (key, mkey, bool(solid), bool(cast_shadow))
        hism_batches.setdefault(bkey, []).append(tr)

    # -------------------------------------------------------------------------
    # 2) Subterranean Mirror Pool (Z = 0) & Walkable Dark Rocky Seabed (Z = -58)
    # -------------------------------------------------------------------------
    # Water plane: local_water_plane is 1500 x 1500 cm centered at origin -> scale (4.4, 3.8, 1.0) = 66m x 57m
    spawn_mesh(
        "CAV_R3_SubterraneanWaterPool", "local_water_plane",
        (950.0, 0.0, 0.0), (0.0, 0.0, 0.0), (4.4, 3.8, 1.0),
        mat_override=mat_water, solid=False, cast_shadow=False, affect_df=False,
    )
    # Solid walkable dark rocky seabed at Z = -58 cm (zero void fallback!)
    spawn_mesh(
        "CAV_R3_SeabedFloor", "local_engine_plane",
        (950.0, 0.0, -58.0), (0.0, 0.0, 0.0), (68.0, 58.0, 1.0),
        mat_override=mat_ceil_dark, solid=True, cast_shadow=False, affect_df=False,
    )

    # -------------------------------------------------------------------------
    # 3) 360-Degree Enclosing Monumental Quixel Cliff Cavern Bowl
    #    Reminder: One-sided cliffs face local +Y (frontYaw = +90 deg).
    #    To face target world direction D, set Yaw = D - 90 deg!
    # -------------------------------------------------------------------------
    # 3a) Back Amphitheater Cliff Wall (X ≈ +2950..+3650, facing -X => target=180 => Yaw=+90!)
    back_cliffs = [
        ("CAV_R3_BackCliff_CenterL", "cliff_nordic_massive_a", (3380.0, -1100.0, -160.0), 74.0, (1.00, 0.86, 0.72), None),
        ("CAV_R3_BackCliff_CenterR", "cliff_nordic_massive_a", (3420.0,  1250.0, -180.0), 106.0, (1.02, 0.88, 0.74), None),
        ("CAV_R3_BackCliff_MidArch", "cliff_nordic_massive_b", (3120.0,   180.0, -120.0), 92.0, (1.35, 1.35, 1.55), None),
        ("CAV_R3_BackCliff_Quarry1", "cliff_quarry_strata",    (2860.0,   920.0,  -80.0), 114.0, (1.85, 1.75, 2.35), None),
        ("CAV_R3_BackCliff_Quarry2", "cliff_quarry_strata",    (2980.0, -1620.0,  -90.0), 62.0, (1.90, 1.80, 2.50), None),
        ("CAV_R3_BackCliff_MossyR",  "rock_wall_mossy",        (2680.0,   380.0,  -60.0), 102.0, (1.65, 1.50, 2.15), None),
        ("CAV_R3_BackCliff_UpperR",  "cliff_nordic_huge_c",    (2780.0,  1150.0,  780.0), 118.0, (1.45, 1.45, 1.40), mat_ceil_dark),
        ("CAV_R3_BackCliff_UpperL",  "cliff_nordic_huge_c",    (2920.0,  -150.0,  860.0), 82.0, (1.55, 1.55, 1.45), mat_ceil_dark),
    ]
    for lbl, k, tgt, yaw, sc, mo in back_cliffs:
        spawn_centered(lbl, k, tgt, yaw, sc, z_mode="bottom", mat_override=mo, solid=True)

    # 3b) North / Left Enclosing Cliff Wall (Y ≈ -1750..-2350, facing +Y => target=+90 => Yaw=0!)
    left_cliffs = [
        ("CAV_R3_LeftCliff_Front",   "cliff_nordic_massive_b", ( -750.0, -1550.0, -140.0),  12.0, (1.35, 1.35, 1.55), mat_fg_sil),
        ("CAV_R3_LeftCliff_MidA",    "cliff_nordic_massive_a", (  680.0, -2150.0, -180.0),   4.0, (0.96, 0.80, 0.70), None),
        ("CAV_R3_LeftCliff_MidB",    "cliff_nordic_massive_b", ( 1950.0, -1980.0, -140.0),  22.0, (1.42, 1.35, 1.65), None),
        ("CAV_R3_LeftCliff_QuarryA", "cliff_quarry_strata",    (  120.0, -1520.0,  -80.0),  -8.0, (1.85, 1.75, 2.15), None),
        ("CAV_R3_LeftCliff_ForestB", "cliff_forest_large",     ( 1180.0, -1560.0,  -70.0),  10.0, (1.45, 1.60, 1.95), None),
        ("CAV_R3_LeftCliff_Mossy",   "rock_wall_mossy",        ( 1820.0, -1420.0,  -60.0),  24.0, (1.45, 1.45, 1.85), None),
        ("CAV_R3_LeftCliff_Upper",   "cliff_nordic_huge_c",    (  420.0, -1620.0,  760.0),   8.0, (1.60, 1.50, 1.45), mat_ceil_dark),
    ]
    for lbl, k, tgt, yaw, sc, mo in left_cliffs:
        spawn_centered(lbl, k, tgt, yaw, sc, z_mode="bottom", mat_override=mo, solid=True)

    # 3c) South / Right Enclosing Cliff Wall (Y ≈ +1750..+2350, facing -Y => target=-90 => Yaw=180!)
    right_cliffs = [
        ("CAV_R3_RightCliff_Front",  "cliff_nordic_massive_b", ( -620.0,  1580.0, -140.0), 166.0, (1.38, 1.38, 1.55), mat_fg_sil),
        ("CAV_R3_RightCliff_MidA",   "cliff_nordic_massive_a", (  780.0,  2180.0, -180.0), 178.0, (0.98, 0.82, 0.72), None),
        ("CAV_R3_RightCliff_MidB",   "cliff_nordic_massive_b", ( 2120.0,  2020.0, -140.0), 156.0, (1.45, 1.38, 1.65), None),
        ("CAV_R3_RightCliff_Quarry", "cliff_quarry_strata",    (  460.0,  1540.0,  -80.0), 184.0, (1.85, 1.75, 2.20), None),
        ("CAV_R3_RightCliff_Forest", "cliff_forest_large",     ( 1520.0,  1560.0,  -70.0), 168.0, (1.50, 1.65, 2.05), None),
        ("CAV_R3_RightCliff_Sharp",  "cliff_sharp_overhang",   ( 1160.0,  1680.0,  320.0), 174.0, (1.35, 1.55, 1.35), None),
    ]
    for lbl, k, tgt, yaw, sc, mo in right_cliffs:
        spawn_centered(lbl, k, tgt, yaw, sc, z_mode="bottom", mat_override=mo, solid=True)

    # 3d) West / Rear Entry Wall Behind Player (X ≈ -1750..-2050, facing +X => target=0 => Yaw=-90!)
    rear_cliffs = [
        ("CAV_R3_RearCliff_Center",  "cliff_nordic_massive_b", (-1920.0,   150.0, -120.0), -90.0, (1.45, 1.35, 1.55), mat_fg_sil),
        ("CAV_R3_RearCliff_Left",    "cliff_nordic_huge_c",    (-1580.0, -1120.0, -120.0), -64.0, (1.45, 1.40, 1.65), mat_fg_sil),
        ("CAV_R3_RearCliff_Right",   "cliff_nordic_huge_c",    (-1560.0,  1220.0, -120.0), -114.0, (1.45, 1.40, 1.65), mat_fg_sil),
        ("CAV_R3_RearCliff_Quarry",  "cliff_quarry_strata",    (-1520.0,   180.0,   40.0), -90.0, (1.35, 1.25, 1.55), mat_fg_sil),
    ]
    for lbl, k, tgt, yaw, sc, mo in rear_cliffs:
        spawn_centered(lbl, k, tgt, yaw, sc, z_mode="bottom", mat_override=mo, solid=True)

    # 3e) Dramatic Foreground Silhouette Framing Cliffs (Magnet VFX dark cave-mouth framing around PlayerStart!)
    #     PlayerStart is at (-980, +180, +195) looking toward (+1480, +20)!
    #     Keep central sightline corridor Y in [-240..+480] wide open at X=-980..-300,
    #     and place dramatic dark jagged rock profiles framing FAR-LEFT, FAR-RIGHT & OVERHEAD BROW!
    fg_cliffs = [
        ("CAV_R3_FG_LeftFraming",    "cliff_nordic_huge_c",    ( -560.0,  -880.0, -120.0),  -28.0, (0.98, 0.92, 1.28), mat_fg_sil),
        ("CAV_R3_FG_RightFraming",   "cliff_nordic_huge_c",    ( -320.0,  1060.0, -120.0),  152.0, (1.08, 0.96, 1.32), mat_fg_sil),
        ("CAV_R3_FG_RightLowRidge",  "cliff_forest_large",     (   60.0,   920.0,  -90.0),  148.0, (0.76, 0.85, 0.82), mat_fg_sil),
        # Overhead cave-mouth jagged rock brow right above PlayerStart (gives instant cave immersion on frame 1!)
        ("CAV_R3_FG_TopBrowL",       "cliff_nordic_huge_c",    ( -760.0,  -380.0,  980.0),   18.0, (1.15, 1.10, 0.85), mat_fg_sil),
        ("CAV_R3_FG_TopBrowR",       "cliff_nordic_huge_c",    ( -680.0,   520.0, 1020.0),  162.0, (1.18, 1.12, 0.88), mat_fg_sil),
    ]
    for lbl, k, tgt, yaw, sc, mo in fg_cliffs:
        pitch = 174.0 if "TopBrow" in lbl else 0.0
        zmode = "center" if "TopBrow" in lbl else "bottom"
        spawn_centered(lbl, k, tgt, yaw, sc, pitch_deg=pitch, z_mode=zmode, mat_override=mo, solid=True)

    # -------------------------------------------------------------------------
    # 4) Overhanging Vaulted Ceiling + Exact Jagged Skylight Aperture
    #    Skylight Center: (X = +1680, Y = +640, Z = +1580)
    #    Aperture Clear Zone: roughly X in [1280..2080], Y in [280..1000] (8.0m x 7.2m jagged hole!)
    #    Every roof rock is verified NOT to cross the clear ray core (1680,640,1580) -> (1460,-40,200)!
    # -------------------------------------------------------------------------
    # 4a) Visible Sculpted Hanging Ceiling Vault Slabs (360-closed huge_c & massive_b flipped upside down!)
    ceiling_slabs = [
        # West / foreground vault (X = -1500..+950)
        ("CAV_R3_Ceil_WestA",        "cliff_nordic_massive_b", ( -850.0,   -80.0, 1580.0),   12.0, (1.35, 1.55, 0.88), 6.0, 178.0),
        ("CAV_R3_Ceil_WestB",        "cliff_nordic_massive_b", ( -120.0,  -720.0, 1620.0),   -8.0, (1.38, 1.50, 0.90), -5.0, 182.0),
        ("CAV_R3_Ceil_WestC",        "cliff_nordic_massive_b", (  -80.0,   760.0, 1640.0),  172.0, (1.35, 1.48, 0.90), 5.0, 176.0),
        ("CAV_R3_Ceil_MidWest",      "cliff_nordic_massive_b", (  480.0,    20.0, 1660.0),   86.0, (1.28, 1.52, 0.86), -6.0, 180.0),
        # Left / North vault flanking skylight (Y < +200, X = +900..+2900)
        ("CAV_R3_Ceil_NorthA",       "cliff_nordic_massive_b", ( 1180.0, -1080.0, 1620.0),   14.0, (1.35, 1.48, 0.92), 8.0, 175.0),
        ("CAV_R3_Ceil_NorthB",       "cliff_nordic_massive_b", ( 2280.0, -1020.0, 1640.0),  -16.0, (1.38, 1.52, 0.92), -6.0, 184.0),
        ("CAV_R3_Ceil_NorthLip",     "cliff_nordic_huge_c",    ( 1620.0,  -360.0, 1590.0),   24.0, (1.18, 1.05, 0.82), 10.0, 174.0),
        # Right / South vault flanking skylight (Y > +1050)
        ("CAV_R3_Ceil_SouthA",       "cliff_nordic_massive_b", ( 1220.0,  1640.0, 1620.0),  168.0, (1.30, 1.45, 0.92), -8.0, 185.0),
        ("CAV_R3_Ceil_SouthB",       "cliff_nordic_massive_b", ( 2320.0,  1660.0, 1640.0),  192.0, (1.35, 1.45, 0.90), 6.0, 176.0),
        # East / Back vault behind skylight (X > +2220)
        ("CAV_R3_Ceil_BackA",        "cliff_nordic_massive_b", ( 2860.0,   520.0, 1650.0),   94.0, (1.38, 1.48, 0.94), 8.0, 178.0),
        ("CAV_R3_Ceil_BackB",        "cliff_nordic_huge_c",    ( 2560.0,  -220.0, 1600.0),   68.0, (1.35, 1.25, 0.88), -10.0, 182.0),
        # Jagged organic skylight aperture lips (irregular silhouette framing the god-ray hole!)
        ("CAV_R3_SkyLip_West",       "cliff_nordic_huge_c",    (  880.0,   540.0, 1560.0),  -72.0, (0.92, 0.90, 0.78), 14.0, 172.0),
        ("CAV_R3_SkyLip_East",       "cliff_nordic_huge_c",    ( 2420.0,   720.0, 1580.0),  108.0, (0.95, 0.92, 0.82), -12.0, 186.0),
        ("CAV_R3_SkyLip_South",      "cliff_nordic_huge_c",    ( 1720.0,  1380.0, 1540.0),  184.0, (1.02, 0.88, 0.80), -14.0, 178.0),
    ]
    for lbl, k, tgt, yaw, sc, pit, rol in ceiling_slabs:
        spawn_centered(lbl, k, tgt, yaw, sc, pitch_deg=pit, roll_deg=rol,
                       z_mode="center", mat_override=mat_ceil_dark, solid=False, cast_shadow=True, affect_df=True)

    # 4b) Exterior Light-Tight Blocker Skirt (invisible from inside, seals EVERY micro-seam outside
    #     the exact sunbeam projection at Z=2260: center (1788, 975) -> aperture X in [1340..2240], Y in [520..1430]!)
    #     Uses engine cubes scaled cleanly ABOVE Z=2260 cm and OUTSIDE walls X=-2450..+4050, Y=±2650!
    blocker_specs = [
        # Roof west of sunbeam (X: -2500..+1340, Y: -2700..+2700)
        ("CAV_R3_SealRoof_W",  ( -580.0,    0.0, 2260.0), (38.4, 54.0, 1.2)),
        # Roof east of sunbeam (X: +2240..+4100, Y: -2700..+2700)
        ("CAV_R3_SealRoof_E",  ( 3170.0,    0.0, 2260.0), (18.6, 54.0, 1.2)),
        # Roof north of sunbeam (X: +1340..+2240, Y: -2700..+520)
        ("CAV_R3_SealRoof_N",  ( 1790.0, -1090.0, 2260.0), ( 9.0, 32.2, 1.2)),
        # Roof south of sunbeam (X: +1340..+2240, Y: +1430..+2700)
        ("CAV_R3_SealRoof_S",  ( 1790.0,  2065.0, 2260.0), ( 9.0, 12.7, 1.2)),
        # 4 Outer vertical light-tight perimeter walls (outside all Megascans cliffs)
        ("CAV_R3_SealWall_W",  (-2450.0,    0.0, 1050.0), ( 1.4, 54.0, 25.0)),
        ("CAV_R3_SealWall_E",  ( 4050.0,    0.0, 1050.0), ( 1.4, 54.0, 25.0)),
        ("CAV_R3_SealWall_N",  (  800.0, -2650.0, 1050.0), (66.0,  1.4, 25.0)),
        ("CAV_R3_SealWall_S",  (  800.0,  2650.0, 1050.0), (66.0,  1.4, 25.0)),
    ]
    for lbl, pos, sc in blocker_specs:
        spawn_mesh(lbl, "local_engine_cube", pos, (0.0, 0.0, 0.0), sc,
                   mat_override=mat_abyss or mat_ceil_dark, solid=True, cast_shadow=True, affect_df=True)

    # -------------------------------------------------------------------------
    # 5) Walkable Entry Rocky Ledge, Curved Stepping Causeway & Central Sunlit Island
    # -------------------------------------------------------------------------
    # 5a) Entry Rocky Shelf under PlayerStart (-980, +180, Top Z = +105 cm)
    entry_rocks = [
        ("CAV_R3_EntryShelf_Main",   "island_rock_formation", (-1020.0,  180.0,  108.0),  12.0, (1.32, 1.25, 0.56), "top"),
        ("CAV_R3_EntryShelf_Back",   "island_rock_formation", (-1340.0,  180.0,  112.0), -18.0, (1.15, 1.30, 0.58), "top"),
        ("CAV_R3_EntryShelf_Left",   "local_shore_shelf",     ( -880.0, -140.0,  102.0),  28.0, (1.25, 1.25, 1.40), "top"),
        ("CAV_R3_EntryShelf_StepPad","local_shore_shelf",     ( -680.0,  110.0,   42.0), -14.0, (1.35, 1.30, 1.40), "top"),
    ]
    for lbl, k, tgt, yaw, sc, zm in entry_rocks:
        mo = mat_local_wet if k.startswith("local_") else None
        spawn_centered(lbl, k, tgt, yaw, sc, z_mode=zm, mat_override=mo, solid=True)

    # Entry descending stone steps (stairs_ruin_steps: local ascend = -Y -> to ascend -X / descend +X, Yaw = -90!)
    # Top at (-790, +150, +105) descending cleanly to (-660, +115, +38)
    spawn_centered(
        "CAV_R3_EntrySteps_Down", "stairs_ruin_steps",
        (-745.0, 140.0, 32.0), yaw_deg=-96.0, scale_xyz=(1.95, 1.25, 0.94),
        z_mode="bottom", embed_cm=2.0, solid=True,
    )

    # 5b) Curved Walkable Wet Rocky Causeway across left-center pool: (-620,+100) -> (+780,-145)
    #     Broad flat overlapping rock shelves & low submerged island tops at Z = +28..+40 cm (zero jumps needed!)
    causeway_nodes = [
        ("CAV_R3_Causeway_01", "local_shore_shelf",     (-490.0,   15.0, 38.0), -28.0, (1.38, 1.25, 1.50)),
        ("CAV_R3_Causeway_02", "island_rock_formation", (-260.0, -145.0, 34.0),  36.0, (0.72, 0.68, 0.34)),
        ("CAV_R3_Causeway_03", "local_shore_shelf",     ( -25.0, -275.0, 30.0), -18.0, (1.42, 1.22, 1.50)),
        ("CAV_R3_Causeway_04", "island_rock_formation", ( 225.0, -330.0, 30.0),  12.0, (0.74, 0.68, 0.34)),
        ("CAV_R3_Causeway_05", "local_shore_shelf",     ( 465.0, -285.0, 32.0),  22.0, (1.38, 1.24, 1.50)),
        ("CAV_R3_Causeway_06", "island_rock_formation", ( 695.0, -175.0, 36.0), -22.0, (0.76, 0.72, 0.38)),
    ]
    for lbl, k, tgt, yaw, sc in causeway_nodes:
        mo = mat_local_wet if k.startswith("local_") else None
        spawn_centered(lbl, k, tgt, yaw, sc, z_mode="top", mat_override=mo, solid=True)

    # 5c) Central Sunlit Terraced Hero Island (Center=(1480, 20), Broad Walkable Plateau Z = +200 cm!)
    #     4 interlocking giant flat-topped Nordic rock plateaus + lower submerged rocky shore collar
    island_core = [
        ("CAV_R3_Island_MainW",    "island_rock_formation", (1340.0,  -40.0, 202.0),  16.0, (1.36, 1.32, 0.86), "top"),
        ("CAV_R3_Island_MainE",    "island_rock_formation", (1660.0,   70.0, 206.0), 162.0, (1.38, 1.34, 0.88), "top"),
        ("CAV_R3_Island_North",    "island_rock_formation", (1510.0, -290.0, 194.0), -64.0, (1.18, 1.15, 0.82), "top"),
        ("CAV_R3_Island_South",    "island_rock_formation", (1490.0,  310.0, 196.0), 112.0, (1.22, 1.16, 0.84), "top"),
        # Lower submerged rocky shore embankment stepping down into dark water
        ("CAV_R3_Island_SkirtSW",  "island_rock_formation", (1020.0,  260.0,  78.0),  44.0, (1.05, 0.95, 0.56), "top"),
        ("CAV_R3_Island_SkirtSE",  "island_rock_formation", (1840.0,  460.0,  68.0), 132.0, (1.08, 0.96, 0.52), "top"),
        ("CAV_R3_Island_SkirtNW",  "island_rock_formation", (1120.0, -440.0,  82.0), -34.0, (1.02, 0.92, 0.58), "top"),
        ("CAV_R3_Island_SkirtNE",  "island_rock_formation", (1960.0, -340.0, 118.0), -118.0,(1.05, 0.95, 0.68), "top"),
        # Flat mossy limestone walkway paving slabs embedded on top of plateau for buttery-smooth walking!
        ("CAV_R3_Island_WalkPad1", "local_shore_shelf",     (1320.0,  -40.0, 201.0),   8.0, (1.25, 1.25, 1.20), "top"),
        ("CAV_R3_Island_WalkPad2", "local_shore_shelf",     (1600.0,   20.0, 204.0), -16.0, (1.30, 1.28, 1.20), "top"),
    ]
    for lbl, k, tgt, yaw, sc, zm in island_core:
        mo = mat_local_wet if k.startswith("local_") else None
        spawn_centered(lbl, k, tgt, yaw, sc, z_mode=zm, mat_override=mo, solid=True)

    # 5d) Grand Ancient Mossy Stone Staircase ascending Central Island (Magnet VFX sheet_20 signature!)
    #     Ascends toward +X (Yaw = +90 deg) from causeway (X=810, Y=-110, Z=+32) up to plateau (X=1220, Y=-60, Z=+202)
    #     3 tightly cascaded flights of Castle Stairs (raw size X=131 wide, Y=114 run, Z=64 rise)
    stair_flights = [
        ("CAV_R3_IslandStair_F1", ( 885.0, -105.0,  28.0), 84.0, (2.25, 1.32, 1.02)),
        ("CAV_R3_IslandStair_F2", (1015.0,  -92.0,  86.0), 86.0, (2.20, 1.32, 1.02)),
        ("CAV_R3_IslandStair_F3", (1145.0,  -78.0, 142.0), 88.0, (2.15, 1.32, 1.02)),
    ]
    for lbl, pos, yaw, sc in stair_flights:
        spawn_centered(lbl, "stairs_castle_mossy", pos, yaw, sc, z_mode="bottom", embed_cm=2.0, solid=True)

    # Ancient mossy medieval stone retaining walls hugging island terrace & flanking staircase (Magnet VFX stone steps feel!)
    island_walls = [
        ("CAV_R3_TerraceWall_L1", (1020.0, -255.0,  62.0),  -8.0, (1.25, 0.58, 1.35)),
        ("CAV_R3_TerraceWall_R1", (1030.0,   72.0,  62.0),   6.0, (1.25, 0.58, 1.35)),
        ("CAV_R3_TerraceWall_S1", (1340.0,  345.0, 108.0),  18.0, (1.40, 0.62, 1.15)),
        ("CAV_R3_TerraceWall_S2", (1640.0,  390.0, 105.0), -14.0, (1.35, 0.62, 1.15)),
        ("CAV_R3_TerraceWall_N1", (1520.0, -345.0, 102.0), 174.0, (1.35, 0.60, 1.12)),
    ]
    for lbl, pos, yaw, sc in island_walls:
        spawn_centered(lbl, "stone_wall_medieval", pos, yaw, sc, z_mode="bottom", embed_cm=8.0, solid=True)

    # 5e) Back Island Exit Steps & Walkable Rocky Bridge to Deep Cavern Archway (X=1780..2520, Y=-280..-820)
    #     Steps descend toward (+X, -Y) => ascend direction is (-X, +Y) = +142 deg => Yaw = 142 + 90 = 232 deg!
    spawn_centered(
        "CAV_R3_BackSteps_F1", "stairs_ruin_steps",
        (1820.0, -255.0, 136.0), yaw_deg=232.0, scale_xyz=(1.90, 1.22, 0.88), z_mode="bottom", embed_cm=2.0, solid=True
    )
    spawn_centered(
        "CAV_R3_BackSteps_F2", "stairs_ruin_steps",
        (1955.0, -370.0,  78.0), yaw_deg=232.0, scale_xyz=(1.90, 1.22, 0.88), z_mode="bottom", embed_cm=2.0, solid=True
    )
    back_bridge = [
        ("CAV_R3_ArchApproach_01", "local_shore_shelf",     (2110.0, -510.0,  96.0), -38.0, (1.35, 1.28, 1.45)),
        ("CAV_R3_ArchApproach_02", "island_rock_formation", (2310.0, -680.0, 102.0),  24.0, (0.85, 0.80, 0.48)),
        ("CAV_R3_ArchApproach_03", "local_shore_shelf",     (2520.0, -820.0, 104.0), -24.0, (1.45, 1.38, 1.45)),
    ]
    for lbl, k, tgt, yaw, sc in back_bridge:
        mo = mat_local_wet if k.startswith("local_") else None
        spawn_centered(lbl, k, tgt, yaw, sc, z_mode="top", mat_override=mo, solid=True)

    # -------------------------------------------------------------------------
    # 6) Hero Centerpiece: Backlit European Hornbeam Tree + Sanctuary Stone Relic
    # -------------------------------------------------------------------------
    # Exact Magnet VFX tree species (SM_EuropeanHornbeam_Forest_04, 15.56m raw -> scale 0.68 = 10.6m tall!)
    # Rooted solidly at (1540, 45, 198), crown reaches Z = 1255 cm cleanly inside the 1580 cm skylight vault!
    spawn_centered(
        "CAV_R3_HeroHornbeamTree", "local_tree_hornbeam_04",
        (1540.0, 45.0, 198.0), yaw_deg=28.0, scale_xyz=(0.68, 0.68, 0.68),
        z_mode="bottom", embed_cm=14.0, solid=True, cast_shadow=True,
    )
    # Secondary smaller backlit hazel sapling hugging back-right edge of sunlit island
    spawn_centered(
        "CAV_R3_IslandHazelShrub", "local_shrub_hazel_01",
        (1715.0, 215.0, 196.0), yaw_deg=-42.0, scale_xyz=(0.44, 0.44, 0.44),
        z_mode="bottom", embed_cm=12.0, solid=False, cast_shadow=True,
    )

    # Ancient Weathered Quarry Sanctuary Stone Altar & Monolith beside tree roots (Magnet VFX shrine composition!)
    spawn_centered(
        "CAV_R3_SanctuaryAltarBase", "stone_sanctuary_ruin",
        (1345.0, 175.0, 198.0), yaw_deg=-22.0, scale_xyz=(1.45, 1.45, 1.35),
        z_mode="bottom", embed_cm=4.0, solid=True,
    )
    spawn_centered(
        "CAV_R3_SanctuaryMonolith", "local_wc_wedge",
        (1365.0, 210.0, 238.0), yaw_deg=118.0, scale_xyz=(0.56, 0.44, 0.74),
        z_mode="bottom", embed_cm=8.0, mat_override=mat_local_wet, solid=True,
    )
    # Ancient weathered stone offering slab & mossy fallen timber log on sunlit island
    spawn_centered(
        "CAV_R3_IslandMossyLog", "local_mossy_log",
        (1660.0, -145.0, 196.0), yaw_deg=42.0, scale_xyz=(1.15, 1.15, 1.15),
        z_mode="bottom", embed_cm=8.0, solid=True,
    )

    # -------------------------------------------------------------------------
    # 7) Far-Left Deep Cavern Continuation Archway (X=2560, Y=-840, Z=104)
    #    Echoes Magnet VFX sheet_06/sheet_10 glowing deep cave mouth!
    # -------------------------------------------------------------------------
    # Flanking monumental rock arch piers + medieval quarry masonry + overhead rock lintel + deep dark throat
    arch_parts = [
        ("CAV_R3_DeepArch_PierL",   "cliff_nordic_huge_c",  (2520.0, -1240.0,  -40.0),  54.0, (0.58, 0.58, 0.72), None),
        ("CAV_R3_DeepArch_PierR",   "cliff_nordic_huge_c",  (2720.0,  -450.0,  -40.0), 116.0, (0.58, 0.58, 0.72), None),
        ("CAV_R3_DeepArch_Lintel",  "cliff_nordic_huge_c",  (2640.0,  -845.0,  585.0),  68.0, (0.68, 0.62, 0.48), mat_ceil_dark),
        ("CAV_R3_DeepArch_MasonryL","stone_wall_medieval",  (2505.0, -1045.0,  100.0), -28.0, (1.15, 0.75, 2.45), None),
        ("CAV_R3_DeepArch_MasonryR","stone_wall_medieval",  (2655.0,  -635.0,  100.0), -28.0, (1.15, 0.75, 2.45), None),
    ]
    for lbl, k, tgt, yaw, sc, mo in arch_parts:
        pit = 178.0 if "Lintel" in lbl else 0.0
        zm = "center" if "Lintel" in lbl else "bottom"
        spawn_centered(lbl, k, tgt, yaw, sc, pitch_deg=pit, z_mode=zm, mat_override=mo, solid=True)

    # Pitch-black solid abyss throat wall tucked 3.8 m inside archway (zero void visibility from any angle!)
    spawn_mesh(
        "CAV_R3_DeepArch_AbyssSeal", "local_engine_cube",
        (2920.0, -1040.0, 320.0), (0.0, -32.0, 0.0), (0.35, 7.6, 6.4),
        mat_override=mat_abyss or mat_ceil_dark, solid=True, cast_shadow=False, affect_df=False,
    )
    # Hanging medieval iron lantern at deep archway threshold
    spawn_centered(
        "CAV_R3_DeepArch_HangingLamp", "lamp_medieval_iron",
        (2575.0, -830.0, 445.0), yaw_deg=150.0, scale_xyz=(1.45, 1.45, 1.45),
        z_mode="top", solid=False, cast_shadow=False,
    )
    # Cool misty slate-blue RectLight spilling out of deep continuation arch (Magnet VFX sheet_10 depth cue!)
    arch_rect = actors_sub.spawn_actor_from_class(
        u.RectLight, u.Vector(2720.0, -920.0, 290.0), u.Rotator(roll=0.0, pitch=-8.0, yaw=148.0)
    )
    arch_rect.set_actor_label("CAV_R3_DeepArch_CoolBounce")
    rlc = arch_rect.rect_light_component
    rlc.set_mobility(u.ComponentMobility.MOVABLE)
    rlc.set_intensity(420.0)
    rlc.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
    rlc.set_editor_property("light_color", u.Color(r=138, g=186, b=222, a=255))
    rlc.set_editor_property("source_width", 260.0)
    rlc.set_editor_property("source_height", 320.0)
    rlc.set_editor_property("attenuation_radius", 1850.0)
    rlc.set_editor_property("volumetric_scattering_intensity", 2.8)
    rlc.set_cast_shadows(False)

    # -------------------------------------------------------------------------
    # 8) Grounded Quarry Storytelling Props (Right Cove Mine Landing + Entry Ledge)
    #    Echoes Magnet VFX right-shore wooden boat silhouette in FPSGAME White Cliffs Quarry language!
    # -------------------------------------------------------------------------
    # Right shallow rocky shoal (X=560, Y=580, Z=18) — abandoned quarry supply jetty & ore cart
    spawn_centered("CAV_R3_RightShoal_RockA", "island_rock_formation", (560.0, 620.0, 22.0), 138.0, (0.95, 0.85, 0.36), z_mode="top", solid=True)
    spawn_centered("CAV_R3_RightShoal_RockB", "local_shore_shelf",     (820.0, 490.0, 20.0),  16.0, (1.25, 1.15, 1.35), z_mode="top", mat_override=mat_local_wet, solid=True)
    spawn_centered("CAV_R3_RightShoal_Skid",  "local_timber_skidway",  (560.0, 560.0, 14.0),  28.0, (1.05, 1.05, 0.88), z_mode="bottom", embed_cm=6.0, solid=True)
    spawn_centered("CAV_R3_RightShoal_Cart",  "local_mine_cart",       (690.0, 520.0, 18.0), -34.0, (0.98, 0.98, 0.98), pitch_deg=6.0, roll_deg=-8.0, z_mode="bottom", embed_cm=6.0, solid=True)
    spawn_centered("CAV_R3_RightShoal_Crate", "local_crate_a",         (470.0, 610.0, 22.0),  18.0, (1.05, 1.05, 1.05), z_mode="bottom", embed_cm=2.0, solid=True)
    spawn_centered("CAV_R3_RightShoal_Barrel","local_barrel",          (510.0, 665.0, 22.0),  44.0, (1.00, 1.00, 1.00), z_mode="bottom", embed_cm=2.0, solid=True)
    spawn_centered("CAV_R3_RightShoal_Sack",  "local_sack",            (435.0, 575.0, 22.0), -18.0, (1.05, 1.05, 1.05), z_mode="bottom", embed_cm=2.0, solid=True)

    # Entry rocky shelf abandoned quarry explorer camp (left/right flanks, zero path obstruction!)
    entry_props = [
        ("CAV_R3_Entry_Ashlar",  "local_ashlar_a", (-1180.0, -145.0, 108.0),  18.0, (0.85, 0.85, 0.85)),
        ("CAV_R3_Entry_CrateA",  "local_crate_a",  (-1080.0,  420.0, 108.0), -26.0, (1.05, 1.05, 1.05)),
        ("CAV_R3_Entry_CrateB",  "local_crate_b",  (-1155.0,  375.0, 108.0),  14.0, (1.00, 1.00, 1.00)),
        ("CAV_R3_Entry_Barrel",  "local_barrel",   (-1015.0,  455.0, 108.0),  62.0, (1.00, 1.00, 1.00)),
        ("CAV_R3_Entry_Rope",    "local_rope",     (-1080.0,  420.0, 148.0),  34.0, (1.00, 1.00, 1.00)),
        ("CAV_R3_Entry_Bucket",  "local_bucket",   ( -945.0,  390.0, 108.0), -18.0, (1.00, 1.00, 1.00)),
        ("CAV_R3_Entry_Shovel",  "local_shovel",   (-1005.0,  415.0, 108.0),  48.0, (1.15, 1.15, 1.15)),
        ("CAV_R3_Entry_Sack",    "local_sack",     (-1215.0,  345.0, 108.0), -12.0, (1.05, 1.05, 1.05)),
        ("CAV_R3_Entry_Lantern", "lamp_medieval_iron", (-1285.0, 325.0, 315.0), 12.0, (1.35, 1.35, 1.35)),
    ]
    for lbl, k, tgt, yaw, sc in entry_props:
        zm = "top" if "Lantern" in lbl else "bottom"
        spawn_centered(lbl, k, tgt, yaw, sc, z_mode=zm, embed_cm=1.5, solid=("Rope" not in lbl and "Lantern" not in lbl))

    # -------------------------------------------------------------------------
    # 9) Flickering Firelight Trail (Torches, Iron Braziers, Niagara Flames & Budgeted PointLights)
    #    Strictly respects performance budget: 15 warm PointLights, only 3 shadow casters, MaxDrawDistance=4200!
    # -------------------------------------------------------------------------
    torch_sites = [
        # Foreground entry & silhouette shore (reflecting brightly in dark foreground water!)
        ("EntryL",     (-820.0,  -30.0, 104.0),  12.0, True,  760.0, 560.0, (255, 158, 72)),
        ("EntryR",     (-805.0,  340.0, 104.0), -14.0, False, 720.0, 540.0, (255, 162, 76)),
        ("FGShoreR1",  ( -95.0,  465.0,  46.0), -22.0, False, 820.0, 580.0, (255, 148, 62)),
        ("FGShoreR2",  ( 285.0,  615.0,  34.0),  18.0, False, 780.0, 560.0, (255, 152, 66)),
        # Curved walkable causeway guide torches
        ("Causeway1",  (-355.0, -205.0,  34.0),  28.0, False, 740.0, 520.0, (255, 156, 70)),
        ("Causeway2",  ( 145.0, -405.0,  32.0), -16.0, False, 780.0, 540.0, (255, 154, 68)),
        ("Causeway3",  ( 635.0, -255.0,  36.0),  10.0, False, 800.0, 560.0, (255, 156, 70)),
        # Island staircase & sunlit terraced island fire ring (exact Magnet VFX glowing orange dots around tree base!)
        ("StairBaseL", ( 855.0, -215.0,  42.0),  -8.0, False, 840.0, 580.0, (255, 158, 72)),
        ("StairTopR",  (1180.0,   42.0, 188.0),  14.0, True,  960.0, 660.0, (255, 164, 78)),
        ("IslandRimSW",(1245.0,  265.0, 192.0), -18.0, False, 820.0, 580.0, (255, 152, 66)),
        ("IslandRimNW",(1385.0, -295.0, 192.0),  22.0, False, 820.0, 580.0, (255, 154, 68)),
        ("IslandRimSE",(1685.0,  325.0, 194.0), -12.0, False, 840.0, 580.0, (255, 156, 70)),
        ("IslandAltar",(1365.0,  110.0, 202.0),   0.0, True, 1080.0, 720.0, (255, 168, 82)),
        ("IslandBack", (1775.0, -185.0, 194.0),  16.0, False, 780.0, 540.0, (255, 156, 70)),
        # Deep cavern archway threshold torch
        ("DeepArchT",  (2460.0, -955.0, 104.0), -20.0, False, 820.0, 580.0, (255, 158, 74)),
    ]

    # Separate Actor container for torches & Niagara fire systems
    brazier_indices = {"StairTopR", "IslandAltar", "EntryL"}
    for name, pos, yaw, shadow, intensity, radius, rgb in torch_sites:
        is_brazier = name in brazier_indices
        if is_brazier:
            spawn_centered(f"CAV_R3_Brazier_{name}", "local_brazier_stand", pos, yaw, (0.95, 0.95, 0.95), z_mode="bottom", embed_cm=2.0, solid=True)
            flame_z = pos[2] + 108.0
            light_z = pos[2] + 138.0
            fx_asset = brazier_fx_asset
            fx_scale = 0.85
        else:
            # Grounded wooden/bronze standing torch planted in rock/earth (SM_BronzeTorch height=86.6, minZ=-44 -> total stick ~135cm at 1.55x)
            spawn_centered(f"CAV_R3_Torch_{name}", "local_bronze_torch", pos, yaw, (1.45, 1.45, 1.55), z_mode="bottom", embed_cm=12.0, solid=False, cast_shadow=False)
            flame_z = pos[2] + 114.0
            light_z = pos[2] + 136.0
            fx_asset = torch_fx_asset
            fx_scale = 0.72

        # Spawn Niagara fire effect cleanly at flame tip
        if fx_asset:
            na = actors_sub.spawn_actor_from_class(u.NiagaraActor, u.Vector(pos[0], pos[1], flame_z), u.Rotator())
            na.set_actor_label(f"CAV_R3_FireFX_{name}")
            nc = na.niagara_component
            nc.set_asset(fx_asset)
            na.set_actor_scale3d(u.Vector(fx_scale, fx_scale, fx_scale))

        # Spawn warm amber PointLight (Movable set BEFORE world placement per fixture-lighting-standard.md!)
        pl = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(pos[0], pos[1], light_z), u.Rotator())
        pl.set_actor_label(f"CAV_R3_FireLight_{name}")
        plc = pl.point_light_component
        plc.set_mobility(u.ComponentMobility.MOVABLE)
        plc.set_intensity(float(intensity))
        plc.set_editor_property("intensity_units", u.LightUnits.CANDELAS)
        plc.set_editor_property("light_color", u.Color(r=rgb[0], g=rgb[1], b=rgb[2], a=255))
        plc.set_editor_property("attenuation_radius", float(radius))
        plc.set_editor_property("source_radius", 14.0)
        plc.set_editor_property("soft_source_radius", 24.0)
        plc.set_editor_property("use_inverse_squared_falloff", True)
        plc.set_cast_shadows(bool(shadow))
        plc.set_editor_property("cast_volumetric_shadow", False)
        plc.set_editor_property("volumetric_scattering_intensity", 1.25)
        plc.set_editor_property("max_draw_distance", 4600.0)
        plc.set_editor_property("max_distance_fade_range", 800.0)

    # -------------------------------------------------------------------------
    # 10) Dense Organic Dressing via HISM Batching (Zero Floating, Zero Seam Gaps!)
    # -------------------------------------------------------------------------
    rng = random.Random(20261129)

    # 10a) Hanging Skylight Foliage Curtain (English Ivy + Mile-a-Minute Vines draped around jagged skylight rim!)
    #      Skylight ellipse: center (1680, 640), rx ≈ 430 cm, ry ≈ 380 cm, ceiling lip Z ≈ 1460..1580 cm
    ivy_keys = [k for k in mesh_objs if k.startswith("vine_english_ivy_v")]
    trail_keys = [k for k in mesh_objs if k.startswith("vine_trailing_sfqns_v")]
    for i in range(44):
        ang = (2.0 * math.pi * i) / 44.0 + rng.uniform(-0.07, 0.07)
        rx = 390.0 + rng.uniform(-55.0, 120.0)
        ry = 345.0 + rng.uniform(-50.0, 110.0)
        vx = 1680.0 + rx * math.cos(ang)
        vy = 640.0 + ry * math.sin(ang)
        vz = 1525.0 + rng.uniform(-95.0, 65.0)
        # Face inward toward skylight center (local +Y = front face -> Yaw = inward_deg - 90)
        inward_deg = math.degrees(math.atan2(640.0 - vy, 1680.0 - vx))
        sc_u = rng.uniform(3.4, 5.4)
        ik = ivy_keys[i % len(ivy_keys)]
        queue_hism(
            ik, (vx, vy, vz),
            rot_pyr=(rng.uniform(-12.0, 12.0), inward_deg - 90.0 + rng.uniform(-22.0, 22.0), rng.uniform(-10.0, 10.0)),
            scale_xyz=(sc_u * rng.uniform(0.85, 1.25), sc_u, sc_u * rng.uniform(0.95, 1.35)),
            solid=False, cast_shadow=True, centered=True, z_mode="top",
        )
    # Extra long trailing vine strands hanging right into the upper-right frame edge (maxresdefault.jpg signature!)
    for i in range(22):
        ang = rng.uniform(-0.4, 2.2)
        vx = 1680.0 + rng.uniform(310.0, 490.0) * math.cos(ang)
        vy = 640.0 + rng.uniform(270.0, 440.0) * math.sin(ang)
        vz = 1480.0 + rng.uniform(-110.0, 50.0)
        inward_deg = math.degrees(math.atan2(640.0 - vy, 1680.0 - vx))
        tk = trail_keys[i % len(trail_keys)]
        sc_u = rng.uniform(4.2, 6.8)
        queue_hism(
            tk, (vx, vy, vz),
            rot_pyr=(rng.uniform(76.0, 98.0), inward_deg + rng.uniform(-25.0, 25.0), rng.uniform(-18.0, 18.0)),
            scale_xyz=(sc_u, sc_u * 1.15, sc_u),
            solid=False, cast_shadow=True, centered=True, z_mode="top",
        )

    # 10b) Sunlit Central Island Lush 3D Moss Carpet, Ferns, Grass Tufts, Sedges & Cave Mushrooms!
    #      Carpets the plateau (X in [1180..1820], Y in [-320..+360], Z ≈ 196..206 cm)
    for i in range(18):
        ang = (2.0 * math.pi * i) / 18.0 + rng.uniform(-0.18, 0.18)
        r = rng.uniform(110.0, 390.0)
        mx = 1520.0 + r * math.cos(ang) * 1.05
        my = 30.0 + r * math.sin(ang) * 0.88
        sc_xy = rng.uniform(0.55, 1.05)
        queue_hism(
            "moss_icelandic_cluster", (mx, my, 199.0),
            rot_pyr=(rng.uniform(-6.0, 6.0), rng.uniform(0.0, 360.0), rng.uniform(-6.0, 6.0)),
            scale_xyz=(sc_xy, sc_xy * rng.uniform(0.85, 1.15), rng.uniform(0.65, 1.15)),
            solid=False, cast_shadow=False, centered=True, z_mode="bottom", embed_cm=10.0,
        )

    # Ferns & tall sedges/grass clustering naturally around Hornbeam trunk, sanctuary altar & mossy terrace edges
    flora_island_keys = ["local_fern_a", "local_fern_b", "local_fern_c", "local_swamp_grass_a", "local_sedge_a", "local_tall_grass_a"]
    for i in range(76):
        ang = rng.uniform(0.0, 2.0 * math.pi)
        r = rng.uniform(85.0, 420.0)
        fx = 1520.0 + r * math.cos(ang) * 1.02
        fy = 35.0 + r * math.sin(ang) * 0.86
        # Keep the stair landing clear at X in [1150..1310], Y in [-130..+20]
        if 1140.0 < fx < 1315.0 and -140.0 < fy < 35.0:
            continue
        fk = flora_island_keys[i % len(flora_island_keys)]
        sc_u = rng.uniform(1.15, 2.15) if "fern" in fk else rng.uniform(0.85, 1.45)
        queue_hism(
            fk, (fx, fy, 200.0),
            rot_pyr=(rng.uniform(-8.0, 8.0), rng.uniform(0.0, 360.0), rng.uniform(-8.0, 8.0)),
            scale_xyz=(sc_u, sc_u, sc_u * rng.uniform(0.85, 1.22)),
            solid=False, cast_shadow=False, centered=True, z_mode="bottom", embed_cm=4.0,
        )

    # Cave Mushrooms (EXACT Magnet VFX asset rlms3!) clustered near tree roots, sanctuary altar, mossy logs & damp shore
    mushroom_anchors = [
        (1465.0,  -45.0, 200.0), (1605.0,  105.0, 202.0), (1415.0,  145.0, 200.0),
        (1580.0, -110.0, 198.0), (1320.0,  215.0, 198.0), (1655.0, -155.0, 196.0),
        ( 670.0, -235.0,  34.0), ( 245.0, -375.0,  30.0), (-320.0, -185.0,  34.0),
        ( 520.0,  590.0,  22.0), (2355.0, -735.0, 102.0), (-865.0,  -85.0, 102.0),
    ]
    for mx, my, mz in mushroom_anchors:
        for j in range(3):
            ox, oy = rng.uniform(-42.0, 42.0), rng.uniform(-42.0, 42.0)
            sc_u = rng.uniform(1.35, 2.45)
            queue_hism(
                "mushroom_scatter_rlms3", (mx + ox, my + oy, mz),
                rot_pyr=(rng.uniform(-6.0, 6.0), rng.uniform(0.0, 360.0), rng.uniform(-6.0, 6.0)),
                scale_xyz=(sc_u, sc_u, sc_u * rng.uniform(0.9, 1.25)),
                solid=False, cast_shadow=False, centered=True, z_mode="bottom", embed_cm=2.0,
            )

    # 10c) Wet Shoreline Mossy Boulders, Quarry Scree & Water-Edge Rubble (eliminates ALL hard cliff/water seams!)
    boulder_keys = ["boulder_mossy_wet", "local_river_boulder_a", "local_river_boulder_b", "local_river_cobble_b"]
    # Foreground right dark rocky silhouette cluster + pool shoreline boulder rings
    fg_boulders = [
        # Right-foreground dark rock silhouette bank (matches maxresdefault.jpg bottom-right dark rocks!)
        (-160.0,  490.0,  18.0, 1.55, True),  (  45.0,  580.0,  28.0, 1.85, True),
        ( 265.0,  660.0,  34.0, 1.75, True),  ( 420.0,  780.0,  42.0, 2.15, True),
        ( -40.0,  390.0,   4.0, 1.05, True),  ( 175.0,  470.0,   6.0, 1.15, True),
        # Left foreground rocky bank flanking causeway
        (-520.0, -340.0,  20.0, 1.45, True),  (-180.0, -490.0,  16.0, 1.50, True),
        ( 160.0, -610.0,  14.0, 1.65, True),  ( 540.0, -560.0,  18.0, 1.55, True),
        ( 860.0, -490.0,  22.0, 1.40, False), ( 940.0,  420.0,  14.0, 1.35, False),
        # Island shoreline water-edge mossy boulders
        (1060.0,  180.0,  18.0, 1.25, False), (1210.0,  430.0,  22.0, 1.35, False),
        (1580.0,  495.0,  24.0, 1.45, False), (1890.0,  380.0,  28.0, 1.55, False),
        (1990.0,  -95.0,  24.0, 1.40, False), (1680.0, -470.0,  20.0, 1.35, False),
        (1240.0, -460.0,  18.0, 1.25, False),
    ]
    for idx, (bx, by, bz, sc, is_fg) in enumerate(fg_boulders):
        bk = boulder_keys[idx % len(boulder_keys)]
        mo = mat_fg_sil if is_fg else (mat_local_wet if bk.startswith("local_") else None)
        queue_hism(
            bk, (bx, by, bz),
            rot_pyr=(rng.uniform(-10.0, 10.0), rng.uniform(0.0, 360.0), rng.uniform(-10.0, 10.0)),
            scale_xyz=(sc * rng.uniform(0.85, 1.2), sc * rng.uniform(0.85, 1.2), sc * rng.uniform(0.72, 1.12)),
            mat_override=mo, solid=True, cast_shadow=True, centered=True, z_mode="center",
        )

    # Dense perimeter scree, limestone rubble piles & wet shoreline cobbles around ALL cliff bases & island rim
    scree_keys = ["local_quarry_rubble", "local_quarry_rocks", "local_river_cobble_a", "local_wc_shelf"]
    for i in range(64):
        ang = (2.0 * math.pi * i) / 64.0 + rng.uniform(-0.04, 0.04)
        rx = 1880.0 + rng.uniform(-220.0, 180.0)
        ry = 1540.0 + rng.uniform(-180.0, 160.0)
        sx = 980.0 + rx * math.cos(ang)
        sy = 0.0 + ry * math.sin(ang)
        sk = scree_keys[i % len(scree_keys)]
        sc_u = rng.uniform(1.1, 2.2) if "cobble" not in sk else rng.uniform(1.8, 3.4)
        queue_hism(
            sk, (sx, sy, -8.0),
            rot_pyr=(rng.uniform(-12.0, 12.0), rng.uniform(0.0, 360.0), rng.uniform(-12.0, 12.0)),
            scale_xyz=(sc_u, sc_u * rng.uniform(0.8, 1.2), sc_u * rng.uniform(0.7, 1.3)),
            mat_override=mat_local_wet, solid=False, cast_shadow=True, centered=True, z_mode="bottom", embed_cm=12.0,
        )

    # Island-rim & causeway-edge wetland reeds, sedges & driftwood
    shore_flora = ["local_sedge_a", "local_swamp_grass_a", "local_swamp_grass_b", "local_fern_a"]
    shore_spots = [
        (-420.0, -140.0, 12.0), (-140.0, -340.0, 10.0), (260.0, -455.0, 10.0), (620.0, -340.0, 12.0),
        (450.0, 470.0, 10.0), (740.0, 440.0, 12.0), (1080.0, 340.0, 16.0), (1380.0, 420.0, 18.0),
        (1780.0, 360.0, 18.0), (1920.0, -210.0, 16.0), (1320.0, -410.0, 14.0), (2180.0, -610.0, 42.0),
    ]
    for sx, sy, sz in shore_spots:
        for j in range(4):
            fk = shore_flora[(j + int(abs(sx))) % len(shore_flora)]
            sc_u = rng.uniform(0.95, 1.65)
            queue_hism(
                fk, (sx + rng.uniform(-75.0, 75.0), sy + rng.uniform(-75.0, 75.0), sz),
                rot_pyr=(rng.uniform(-6.0, 6.0), rng.uniform(0.0, 360.0), rng.uniform(-6.0, 6.0)),
                scale_xyz=(sc_u, sc_u, sc_u),
                solid=False, cast_shadow=False, centered=True, z_mode="bottom", embed_cm=6.0,
            )

    # 10d) Soft Drifting Cavern Mist Plumes hovering just above water & beneath the god-ray beam (Magnet VFX sheet_42!)
    #      Note: /Engine/BasicShapes/Plane has +Z normal -> Pitch=90, Yaw=0 faces +/-X directly toward player!
    mist_cards = [
        # Warm golden ground haze drifting over the sunlit water & island stairs (facing player along X)
        (( 820.0,  -40.0, 145.0), (90.0,   6.0, 0.0), (4.2, 8.8, 1.0), mat_mist_sun),
        ((1220.0,  160.0, 210.0), (90.0, -12.0, 0.0), (4.8, 9.6, 1.0), mat_mist_sun),
        ((1520.0, -180.0, 195.0), (90.0,  14.0, 0.0), (4.4, 9.0, 1.0), mat_mist_sun),
        (( 420.0,  180.0, 125.0), (90.0,  -5.0, 0.0), (3.8, 9.2, 1.0), mat_mist_sun),
        ((1620.0,  340.0, 720.0), (76.0,  -8.0, 0.0), (8.2, 10.5, 1.0), mat_mist_sun),
        # Cool atmospheric mist drifting out of the far-left deep cavern archway (facing island/player)
        ((2440.0, -780.0, 210.0), (90.0, -36.0, 0.0), (4.6, 7.2, 1.0), mat_mist_arch),
        ((2640.0, -890.0, 235.0), (90.0, -32.0, 0.0), (4.4, 6.6, 1.0), mat_mist_arch),
    ]
    for idx, (pos, rot, sc, m_mat) in enumerate(mist_cards):
        queue_hism("local_engine_plane", pos, rot, sc, mat_override=m_mat, solid=False, cast_shadow=False, centered=False)

    # Flush all HISM batches into hism_host (minimal draw calls!)
    total_hism_instances = 0
    for (key, mkey, solid, cast_shadow), transforms in hism_batches.items():
        hism = add_subobject(hism_host, u.HierarchicalInstancedStaticMeshComponent)
        hism.set_mobility(u.ComponentMobility.STATIC)
        hism.set_static_mesh(mesh_objs[key])
        if mkey:
            mo = u.load_asset(mkey.split(".")[0])
            if mo:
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
        hism.add_instances(transforms, False)
        total_hism_instances += len(transforms)

    # -------------------------------------------------------------------------
    # 11) PlayerStart, NavMeshBoundsVolume & Return Portals (scene-development-standard.md!)
    # -------------------------------------------------------------------------
    # PlayerStart at iconic Magnet VFX framing vantage on entry rocky shelf (Z=108 + 94 half-height = 202)
    ps = actors_sub.spawn_actor_from_class(
        u.PlayerStart, u.Vector(-980.0, 180.0, 202.0), u.Rotator(roll=0.0, pitch=0.0, yaw=-7.0)
    )
    ps.set_actor_label("CAV_R3_PlayerStart")

    nav_vol = actors_sub.spawn_actor_from_class(u.NavMeshBoundsVolume, u.Vector(850.0, -100.0, 180.0), u.Rotator())
    nav_vol.set_actor_label("CAV_R3_NavMeshBounds")
    nav_vol.set_actor_scale3d(u.Vector(24.0, 18.0, 6.0))

    portal_cls = u.load_class(None, "/Script/FPSGAME.SceneTestPortal")
    if portal_cls:
        for plabel, ploc, pyaw, ptxt in [
            ("CAV_R3_ReturnPortal_Entry", (-1295.0, 180.0, 110.0),   0.0, "返回白崖采石场"),
            ("CAV_R3_ReturnPortal_Arch",  ( 2565.0, -830.0, 106.0), 148.0, "返回白崖采石场（深层通道待续）"),
        ]:
            p_act = actors_sub.spawn_actor_from_class(
                portal_cls, u.Vector(*ploc), u.Rotator(roll=0.0, pitch=0.0, yaw=pyaw)
            )
            p_act.set_actor_label(plabel)
            p_act.set_editor_property("tags", ["QuarryCavern.ReturnPortal"])
            if hasattr(p_act, "configure"):
                p_act.configure("/Game/GameMaps/L_ForestPathVillage", ptxt, "HillsContinue?QuarryCavernReturn", u.Color(r=110, g=220, b=255, a=255))

    # -------------------------------------------------------------------------
    # 12) Headless Spatial & Integrity Audit Before Saving Map
    # -------------------------------------------------------------------------
    all_actors = actors_sub.get_all_level_actors()
    null_mesh_count = 0
    default_mat_count = 0
    point_lights = 0
    shadow_point_lights = 0
    for a in all_actors:
        if isinstance(a, u.StaticMeshActor) and a.get_actor_label() != "CAV_R3_HISM_Dressing":
            smc = a.static_mesh_component
            if not smc or not smc.static_mesh:
                null_mesh_count += 1
            else:
                for si in range(max(1, smc.get_num_materials())):
                    m = smc.get_material(si)
                    if not m or "WorldGridMaterial" in m.get_name():
                        default_mat_count += 1
        elif isinstance(a, u.PointLight):
            point_lights += 1
            if a.point_light_component.cast_shadows:
                shadow_point_lights += 1

    if null_mesh_count > 0 or default_mat_count > 0:
        raise RuntimeError(f"Asset audit failed: null_meshes={null_mesh_count}, default_mats={default_mat_count}")

    # Verify skylight aperture ray has zero ceiling-blocker obstruction
    # Sun ray at Z=2260: starts at (1460, -40, 200) -> goes +(-forward)*t up to Z=2260
    # forward = (-0.1414, -0.4379, -0.8878) -> dz = 2060 -> t = 2320 -> x = 1460 + 328 = 1788, y = -40 + 1016 = 976
    # WAIT: Let's verify exact intersection at Z=2260!
    pitch_r = math.radians(-62.6)
    yaw_r = math.radians(-107.9)
    fx = math.cos(pitch_r) * math.cos(yaw_r)
    fy = math.cos(pitch_r) * math.sin(yaw_r)
    fz = math.sin(pitch_r)
    t_roof = (2260.0 - 200.0) / (-fz)
    ray_roof_x = 1460.0 - fx * t_roof
    ray_roof_y = -40.0 - fy * t_roof
    ray_lip_t = (1580.0 - 200.0) / (-fz)
    ray_lip_x = 1460.0 - fx * ray_lip_t
    ray_lip_y = -40.0 - fy * ray_lip_t

    # Verify sunbeam at Z=2260 lands dead-center inside exterior roof aperture [1340..2240] x [520..1430]!
    roof_hole_ok = (1340.0 <= ray_roof_x <= 2240.0) and (520.0 <= ray_roof_y <= 1430.0)
    print(f"[AUDIT] SunRay@Z1580=({ray_lip_x:.1f}, {ray_lip_y:.1f}) | SunRay@Z2260=({ray_roof_x:.1f}, {ray_roof_y:.1f}) | HoleClear={roof_hole_ok}")

    # Save L_QuarryCavern_Subject
    if not save_utils.save_map(world, SUBJECT_MAP):
        raise RuntimeError(f"Failed saving map {SUBJECT_MAP}")

    receipt = {
        "batch": "QuarryCavern-R3-SinkholeGrotto",
        "map": SUBJECT_MAP,
        "reference_video": "https://youtu.be/OHw1u9rOCE0",
        "stats": {
            "total_actors": len(all_actors),
            "hero_static_meshes": len(placed_records),
            "hism_components": len(hism_batches),
            "hism_instances": total_hism_instances,
            "point_lights": point_lights,
            "shadow_casting_point_lights": shadow_point_lights,
            "null_mesh_count": null_mesh_count,
            "default_mat_count": default_mat_count,
            "sun_ray_at_lip_z1580": [round(ray_lip_x, 1), round(ray_lip_y, 1)],
            "sun_ray_at_blocker_z2260": [round(ray_roof_x, 1), round(ray_roof_y, 1)],
            "sun_ray_aperture_clear": roof_hole_ok,
        },
        "player_start": {"loc": [-980.0, 180.0, 202.0], "yaw": -7.0},
        "open_command": f"open {SUBJECT_MAP}",
        "return_command": "open /Game/GameMaps/L_ForestPathVillage",
        "runtime_tested": False,
    }
    rpath = RECEIPT_DIR / "scene1-build-receipt.json"
    rpath.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"CAVERN_R3_SCENE1_OK | actors={len(all_actors)} | hero_meshes={len(placed_records)} | "
        f"hism={len(hism_batches)} ({total_hism_instances} inst) | lights={point_lights} (shadow={shadow_point_lights}) | "
        f"aperture_clear={roof_hole_ok}"
    )


if __name__ == "__main__":
    main()
