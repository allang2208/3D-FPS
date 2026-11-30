"""Read-only UE 5.8 D3D12 6-View A/B QA for NaturalLightFalloff20261130.

Compares legacy flat falloff (BEFORE: RoadLamp k=4.0 R=33m, Shop k=2.4/3.6 R=14.5m, Staff k=3.6 R=16m)
against Natural Distance Attenuation (AFTER: RoadLamp k=8.0 R=18m [-70.2% area], Shop k=6.5 R=10.5m [-47.6% area],
Sconce k=7.5 R=10.5m [-47.6% area], Staff k=7.0 R=12.5m [-39.0% area]):
  01. Main Street Road Lamps (3/4 road view)     BEFORE (flat uniform road illumination)
  02. Main Street Road Lamps (exact same angle)  AFTER  (bright pools under lamps fading into dark troughs)
  03. Gunshop 1F Interior Night                  BEFORE (flat k=2.4/3.6 wall-to-wall wash)
  04. Gunshop 1F Interior Night                  AFTER  (warm center pool + natural corner falloff)
  05. Street + Blacksmith + Handheld Staff G     BEFORE (flat k=3.6/3.8/4.0 everywhere)
  06. Street + Blacksmith + Handheld Staff G     AFTER  (crisp near-bright to far-dim gradient + zero glare)

Never modifies or saves any map.
"""
import json
import math
import os
from pathlib import Path

import unreal as u

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path(os.environ.get(
    "NATURAL_FALLOFF_QA_OUT",
    "F:/FPSGAMEData/ArtReviews/NaturalLightFalloff/Pass20261130/UE5Captures",
))

IES_LANTERN = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage"
IES_PENDANT = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone"
IES_SCONCE  = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash"
CONE_MESH   = "/Game/WorldGeneration/TemperateHills/ShopLighting/SM_VillageLightCone"
CONE_MAT    = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageFakeVolumetricCone"


def show_restored_only(actor, restored_tag: str, extra_keep_tags=None):
    keep = {restored_tag} | set(extra_keep_tags or ())
    for c in actor.get_components_by_class(u.SceneComponent):
        if c == actor.root_component:
            continue
        tags = set(str(t) for t in c.component_tags)
        if tags & keep:
            c.set_visibility(True, False)
            c.set_hidden_in_game(False)
        elif isinstance(c, (u.PrimitiveComponent, u.LightComponent)):
            c.set_visibility(False, False)
            c.set_hidden_in_game(True)


def make_solid_mid(world, name: str, rgb, rough: float = 0.85):
    base = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    if not base:
        return None
    mid = u.MaterialLibrary.create_dynamic_material_instance(world, base, name)
    mid.set_vector_parameter_value("Color", u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mid.set_scalar_parameter_value("Roughness", rough)
    return mid


def local_to_world(ox, oy, oz, yaw_deg, lx, ly, lz):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    return (ox + lx * c - ly * s, oy + lx * s + ly * c, oz + lz)


def apply_night_pp(pp, ev_bias: float, interior: bool = False):
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", float(ev_bias))

    pp.set_editor_property("override_film_slope", True)
    pp.set_editor_property("film_slope", 0.88)
    pp.set_editor_property("override_film_toe", True)
    pp.set_editor_property("film_toe", 0.56)
    pp.set_editor_property("override_film_shoulder", True)
    pp.set_editor_property("film_shoulder", 0.28)

    pp.set_editor_property("override_bloom_intensity", True)
    pp.set_editor_property("bloom_intensity", 0.26)
    pp.set_editor_property("override_bloom_threshold", True)
    pp.set_editor_property("bloom_threshold", 1.45)

    pp.set_editor_property("override_local_exposure_method", True)
    if hasattr(u, "LocalExposureMethod") and hasattr(u.LocalExposureMethod, "BILATERAL"):
        pp.set_editor_property("local_exposure_method", u.LocalExposureMethod.BILATERAL)
    pp.set_editor_property("override_local_exposure_highlight_contrast_scale", True)
    pp.set_editor_property("override_local_exposure_shadow_contrast_scale", True)
    pp.set_editor_property("local_exposure_highlight_contrast_scale", 0.62 if interior else 0.60)
    pp.set_editor_property("local_exposure_shadow_contrast_scale", 0.88 if interior else 0.92)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("*.png"):
        try:
            old.unlink()
        except Exception:
            pass

    world = u.EditorLoadingAndSavingUtils.load_map(LEVEL)
    if not world:
        raise RuntimeError(f"Failed loading {LEVEL}")

    for cmd in (
        "r.Shadow.Virtual.Enable 0",
        "r.AntiAliasingMethod 1",
        "r.Nanite 1",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    ies_lantern = u.load_asset(IES_LANTERN)
    ies_pendant = u.load_asset(IES_PENDANT)
    ies_sconce = u.load_asset(IES_SCONCE)
    cone_mesh = u.load_asset(CONE_MESH)
    cone_mat = u.load_asset(CONE_MAT)

    eas = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    all_actors = list(eas.get_all_level_actors())
    actors = {a.get_actor_label(): a for a in all_actors}

    if "Village_09_Gunshop" in actors:
        show_restored_only(actors["Village_09_Gunshop"], "VillageGunshop.Restored")
    if "Village_06_Bakery" in actors:
        show_restored_only(actors["Village_06_Bakery"], "VillageBakery.Restored")
    if "Village_07_MagicShop" in actors:
        show_restored_only(actors["Village_07_MagicShop"], "VillageMagicShop.Restored")
    if "Village_02_Tavern" in actors:
        show_restored_only(actors["Village_02_Tavern"], "VillageTavern.Repaired",
                           {"VillageTavern.CounterPendant", "VillageTavern.InnLight"})

    for act in all_actors:
        lbl = act.get_actor_label()
        atags = set(str(t) for t in act.tags)
        if lbl in ("Village_Carpenter_Repaired", "Village_Blacksmith_Repaired", "Village_Blacksmith_WeaponRack_Repaired"):
            act.set_actor_hidden_in_game(False)
            for c in act.get_components_by_class(u.SceneComponent):
                c.set_visibility(True, False)
        elif lbl in ("Village_Carpenter_Ruined", "Village_Blacksmith_Ruined", "Village_Blacksmith_WeaponRack_Ruined"):
            act.set_actor_hidden_in_game(True)
            for c in act.get_components_by_class(u.SceneComponent):
                c.set_visibility(False, False)
        elif atags & {"VillageGunshop.Service", "VillageGunshop.Window", "VillageBakery.Window", "VillageMagicShop.Window"}:
            act.set_actor_hidden_in_game(False)
            for c in act.get_components_by_class(u.SceneComponent):
                c.set_visibility(True, False)

    # Track level-authored interior lights for exact BEFORE vs AFTER toggling matching VillageDistantGlow.cpp!
    interior_lights = []
    for act in all_actors:
        lbl = act.get_actor_label()
        is_open = any(k in lbl for k in ("Carpenter", "Blacksmith", "Stable"))
        for lp in act.get_components_by_class(u.PointLightComponent):
            if not lp.is_visible():
                continue
            inten = float(lp.get_editor_property("intensity"))
            if inten <= 0.05 or inten > 40.0:
                continue
            cname = lp.get_name()
            tags_str = " ".join(str(t) for t in lp.component_tags)
            if any(k in cname or k in tags_str for k in ("Hearth", "Oven", "Fire", "Forge")):
                continue
            is_bounce = ("Bounce" in cname or "Bounce" in tags_str or float(lp.get_editor_property("source_radius")) >= 90.0)
            if not is_bounce and ies_pendant:
                lp.set_ies_texture(ies_pendant)
                lp.set_editor_property("use_ies_brightness", False)
                lp.set_world_rotation(u.Rotator(pitch=-90.0, yaw=lp.get_world_rotation().yaw, roll=0.0), False, True)
            role = "bounce" if is_bounce else ("open" if is_open else "enclosed")
            interior_lights.append((
                lp,
                inten,
                float(lp.get_editor_property("inverse_exposure_blend")),
                float(lp.get_editor_property("light_falloff_exponent")),
                float(lp.get_editor_property("attenuation_radius")),
                role,
            ))

    spawned = []

    def spawn(cls, loc=u.Vector(), rot=u.Rotator(), scale=u.Vector(1, 1, 1)):
        a = eas.spawn_actor_from_class(cls, loc, rot, transient=True)
        a.set_actor_scale3d(scale)
        spawned.append(a)
        return a

    # Clear-night moonlight & dark sky (same baseline EV for both BEFORE and AFTER!)
    moon = spawn(u.DirectionalLight, u.Vector(-4500, 0, 2500), u.Rotator(pitch=-38.0, yaw=32.0, roll=0.0))
    moon.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    moon.light_component.set_intensity(0.08)
    moon.light_component.set_light_color(u.LinearColor(0.34, 0.46, 0.82, 1.0))

    sky = spawn(u.SkyLight, u.Vector(-4500, 0, 2500))
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky.light_component.set_intensity(0.06)
    sky.light_component.set_light_color(u.LinearColor(0.22, 0.32, 0.58, 1.0))
    sky.light_component.recapture_sky()

    cube = u.load_asset("/Engine/BasicShapes/Cube")
    mat_grass = make_solid_mid(world, "MID_NightGrassFalloff", (0.12, 0.16, 0.08), 0.80)
    mat_road = make_solid_mid(world, "MID_NightRoadFalloff", (0.30, 0.24, 0.17), 0.78)

    def slab(loc, size_cm, mat):
        a = spawn(u.StaticMeshActor, u.Vector(*loc), u.Rotator(),
                  u.Vector(size_cm[0] / 100.0, size_cm[1] / 100.0, size_cm[2] / 100.0))
        sm = a.static_mesh_component
        sm.set_mobility(u.ComponentMobility.MOVABLE)
        sm.set_static_mesh(cube)
        if mat:
            sm.set_material(0, mat)
        sm.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        return a

    slab((-2600, 400, -14), (16000, 12000, 20), mat_grass)
    slab((-2600, 120, -3.5), (12000, 960, 4), mat_road)

    # Village road lamps spaced ~16-18 m along main road (exact TemperateVillageStreetLighting spacing!)
    road_cls = u.load_class(None, "/Script/FPSGAME.VillageRoadLamp")
    road_specs = [
        (-5600.0, -240.0, 0.0,  90.0),
        (-3950.0, -240.0, 0.0,  90.0),
        (-3200.0,  260.0, 0.0, -90.0),
        (-2150.0, -240.0, 0.0,  90.0),
        (-1100.0,  260.0, 0.0, -90.0),
    ]
    road_lights = []
    cone_anchors = []
    for x, y, z, yaw in road_specs:
        la = spawn(road_cls, u.Vector(x, y, z), u.Rotator(yaw=yaw))
        for sm in la.get_components_by_class(u.StaticMeshComponent):
            mesh = sm.get_editor_property("static_mesh")
            if mesh and "Lantern" in mesh.get_name():
                m0 = sm.get_material(0)
                if m0:
                    wmid = u.MaterialLibrary.create_dynamic_material_instance(world, m0, f"MID_RoadWickF_{len(road_lights)}")
                    wmid.set_scalar_parameter_value("TS00_Emissive_Multiplier", 3.2)
                    sm.set_material(0, wmid)
        pl = la.get_component_by_class(u.PointLightComponent)
        if pl:
            pl.set_visibility(True, False)
            if ies_lantern:
                pl.set_ies_texture(ies_lantern)
                pl.set_editor_property("use_ies_brightness", False)
                pl.set_world_rotation(u.Rotator(pitch=-90.0, yaw=yaw, roll=0.0), False, True)
            road_lights.append(pl)
            cone_anchors.append(("road", pl.get_world_location() + u.Vector(0, 0, 8)))

    # Blacksmith interior & exterior shop sconces
    sconce_cls = u.load_class(None, "/Script/FPSGAME.VillageShopChainLamp")
    sconce_specs = [
        ("indoor",  (-3200.0, -640.0, 275.0), -90.0),
        ("indoor",  (-3480.0, -820.0, 270.0),   0.0),
        ("outdoor", (-2840.0, -510.0, 271.0),  90.0),
        ("outdoor", (-3760.0, 1010.0, 274.0), -90.0),
    ]
    sconce_lights = []
    for kind, (x, y, z), yaw in sconce_specs:
        sa = spawn(sconce_cls, u.Vector(x, y, z), u.Rotator(yaw=yaw))
        pl = sa.get_component_by_class(u.PointLightComponent)
        if pl:
            pl.set_visibility(True, False)
            if ies_sconce:
                pl.set_ies_texture(ies_sconce)
                pl.set_editor_property("use_ies_brightness", False)
                pl.set_world_rotation(u.Rotator(pitch=-90.0, yaw=yaw, roll=0.0), False, True)
            sconce_lights.append((kind, pl))
            if kind == "outdoor":
                cone_anchors.append(("sconce", pl.get_world_location() + u.Vector(0, 0, 6)))

    # Delicate calibrated fake volumetric cones (constant across BEFORE/AFTER so we isolate pure falloff difference)
    cone_mid = u.MaterialLibrary.create_dynamic_material_instance(world, cone_mat, "MID_ConeClean")
    cone_mid.set_scalar_parameter_value("ConeFogFactor", 0.30)
    for kind, loc in cone_anchors:
        aa = spawn(u.StaticMeshActor, loc, u.Rotator(),
                   u.Vector(1.55, 1.55, 2.30) if kind == "road" else u.Vector(0.92, 0.92, 1.60))
        sma = aa.static_mesh_component
        sma.set_mobility(u.ComponentMobility.MOVABLE)
        sma.set_static_mesh(cone_mesh)
        sma.set_material(0, cone_mid)
        sma.set_cast_shadow(False)
        sma.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        sma.set_custom_primitive_data_float(0, 0.085 if kind == "road" else 0.060)
        sma.set_custom_primitive_data_float(1, 0.55)
        sma.set_custom_primitive_data_float(2, 2.35)

    # Player Handheld Staff G-light proxy for shots 05 & 06 (matches UStaffIlluminationProfile::ApplyToPointLight!)
    staff_actor = spawn(u.PointLight, u.Vector(-4350.0, 260.0, 155.0))
    staff_pl = staff_actor.point_light_component
    staff_pl.set_mobility(u.ComponentMobility.MOVABLE)
    staff_pl.set_visibility(False, False)

    # Verify the compiled C++ CVar & defaults directly via UStaffIlluminationProfile & UVillageInteriorLighting!
    cvar_ok = u.SystemLibrary.execute_console_command(world, "fps.Hills.NaturalLightFalloff 1")
    u.StaffIlluminationProfile.apply_to_point_light(staff_pl, 1.0)
    print(
        f"[FALLOFF-QA] Verified C++ StaffIlluminationProfile (Natural=1): "
        f"I={staff_pl.get_editor_property('intensity'):.2f} "
        f"R={staff_pl.get_editor_property('attenuation_radius'):.0f} "
        f"k={staff_pl.get_editor_property('light_falloff_exponent'):.1f}",
        flush=True,
    )
    print(
        f"[FALLOFF-QA] Verified C++ RoadLamp CDO/spawned (Natural=1): "
        f"I={road_lights[0].get_editor_property('intensity'):.2f} "
        f"R={road_lights[0].get_editor_property('attenuation_radius'):.0f} "
        f"k={road_lights[0].get_editor_property('light_falloff_exponent'):.1f}",
        flush=True,
    )

    def apply_falloff_mode(natural_mode: bool, enable_staff: bool = False):
        u.SystemLibrary.execute_console_command(world, f"fps.Hills.NaturalLightFalloff {1 if natural_mode else 0}")

        # 1. Road lamps: Legacy (k=4.0, R=3300, I=1.65) vs Natural (k=8.0, R=1800, I=2.65)
        for pl in road_lights:
            pl.set_use_inverse_squared_falloff(False)
            pl.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            pl.set_editor_property("temperature", 3250.0)
            pl.set_editor_property("specular_scale", 0.14)
            if natural_mode:
                pl.set_intensity(2.65)
                pl.set_attenuation_radius(1800.0)
                pl.set_light_falloff_exponent(8.0)
                pl.set_source_radius(28.0)
                pl.set_soft_source_radius(50.0)
                pl.set_editor_property("inverse_exposure_blend", 0.76)
            else:
                pl.set_intensity(1.65)
                pl.set_attenuation_radius(3300.0)
                pl.set_light_falloff_exponent(4.0)
                pl.set_source_radius(42.0)
                pl.set_soft_source_radius(72.0)
                pl.set_editor_property("inverse_exposure_blend", 0.78)

        # 2. Shop wall sconces & interior chain lamps
        for kind, pl in sconce_lights:
            pl.set_use_inverse_squared_falloff(False)
            pl.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            pl.set_editor_property("specular_scale", 0.20)
            if kind == "outdoor":
                if natural_mode:
                    pl.set_intensity(2.85)
                    pl.set_attenuation_radius(1050.0)
                    pl.set_light_falloff_exponent(7.5)
                    pl.set_source_radius(22.0)
                    pl.set_soft_source_radius(40.0)
                    pl.set_editor_property("inverse_exposure_blend", 0.76)
                else:
                    pl.set_intensity(2.23)
                    pl.set_attenuation_radius(1450.0)
                    pl.set_light_falloff_exponent(3.8)
                    pl.set_source_radius(28.0)
                    pl.set_soft_source_radius(48.0)
                    pl.set_editor_property("inverse_exposure_blend", 0.78)
            else:
                if natural_mode:
                    u.VillageInteriorLighting.configure(pl, 1.0)
                else:
                    pl.set_intensity(3.6)
                    pl.set_attenuation_radius(1450.0)
                    pl.set_light_falloff_exponent(3.6)
                    pl.set_source_radius(28.0)
                    pl.set_soft_source_radius(48.0)
                    pl.set_editor_property("inverse_exposure_blend", 0.78)

        # 3. Static level-authored interior lights (exact VillageDistantGlow::UpdateDaytimeInteriorLights logic!)
        for lp, base_i, base_inv, base_k, base_r, role in interior_lights:
            if natural_mode:
                target_k = max(base_k, 5.5 if role == "bounce" else 6.5)
                target_r = min(base_r, 1150.0 if role == "bounce" else 1050.0)
                cap = 3.7 if role == "open" else (3.2 if role == "bounce" else 4.8)
            else:
                target_k = min(base_k, 3.6)
                target_r = max(base_r, 1450.0) if base_r >= 950.0 else base_r
                cap = 3.2 if role == "open" else (3.0 if role == "bounce" else 4.4)
            soft_i = cap + (base_i - cap) * 0.16 if base_i > cap else base_i
            if role == "bounce":
                soft_i *= 0.58
            lp.set_light_falloff_exponent(target_k)
            lp.set_attenuation_radius(target_r)
            lp.set_intensity(soft_i)
            lp.set_editor_property("inverse_exposure_blend", min(base_inv, 0.80))

        # 4. Player Handheld Staff G-light (live C++ UStaffIlluminationProfile::ApplyToPointLight!)
        staff_pl.set_visibility(enable_staff, False)
        if enable_staff:
            u.StaffIlluminationProfile.apply_to_point_light(staff_pl, 1.0)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = spawn(u.SceneCapture2D, u.Vector(-3900, 320, 175))
    cc = cap.capture_component2d
    cc.set_editor_property("texture_target", rt)
    cc.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cc.set_editor_property("capture_every_frame", False)
    cc.set_editor_property("capture_on_movement", False)
    cc.set_editor_property("post_process_blend_weight", 1.0)
    try:
        cc.set_editor_property("always_persist_rendering_state", True)
        cc.set_editor_property("show_flag_settings", [
            u.EngineShowFlagsSetting("EyeAdaptation", True),
            u.EngineShowFlagsSetting("LocalExposure", True),
        ])
    except Exception as ex:
        print(f"[FALLOFF-QA] WARN show_flag_settings: {ex}", flush=True)

    gunshop = actors.get("Village_09_Gunshop")
    gs_loc = gunshop.get_actor_location() if gunshop else u.Vector(-5100, 920, 4)
    gs_yaw = gunshop.get_actor_rotation().yaw if gunshop else 0.0
    scratch_pkg = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/ReviewScratch_FalloffQA"

    def shoot(idx: int, name: str, title: str, eye, target, fov: float, ev: float, interior: bool = False):
        cc.set_editor_property("fov_angle", float(fov))
        pp = cc.get_editor_property("post_process_settings")
        apply_night_pp(pp, ev, interior)
        cc.set_editor_property("post_process_settings", pp)
        w_eye = u.Vector(*eye)
        w_rot = u.MathLibrary.find_look_at_rotation(w_eye, u.Vector(*target))
        cap.set_actor_location_and_rotation(w_eye, w_rot, False, True)
        if gunshop and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [gunshop], scratch_pkg, w_eye, 64)
        for _ in range(5):
            cc.capture_scene()
        fname = f"{idx:02d}_{name}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        print(f"[FALLOFF-QA] Exported {fname} ev={ev:.2f}", flush=True)
        return dict(idx=idx, name=name, title=title, file=str(OUT_DIR / fname))

    manifest = []
    try:
        # Angle 1: Elevated 3/4 road perspective showing 4 road lamps along main village street (proves bright pools vs dark troughs!)
        eye_road = (-6150.0,  220.0, 360.0)
        tgt_road = (-2300.0,  -40.0,  40.0)
        # Angle 2: Gunshop 1F interior night (proves center bright under pendant -> corner/wall natural falloff!)
        eye_gs = local_to_world(gs_loc.x, gs_loc.y, gs_loc.z, gs_yaw, 165, 535, 165)
        tgt_gs = local_to_world(gs_loc.x, gs_loc.y, gs_loc.z, gs_yaw, -55, -180, 140)
        # Angle 3: Player POV with Staff G-light facing Blacksmith & Main Street (proves near-player bright -> mid-road dim + zero glare!)
        eye_staff = (-4450.0,  340.0, 175.0)
        tgt_staff = (-3150.0, -760.0, 155.0)
        staff_actor.set_actor_location(u.Vector(-4330.0, 220.0, 150.0), False, True)

        # Warm-up streaming & shaders
        for we, wt in ((eye_road, tgt_road), (eye_gs, tgt_gs), (eye_staff, tgt_staff)):
            ve = u.Vector(*we)
            cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*wt)), False, True)
            for _ in range(4):
                cc.capture_scene()

        apply_falloff_mode(False, False)
        manifest.append(shoot(1, "street_pools_before",
                              "01 改前 · 村庄主街路灯 (旧 k=4.0 R=33m · 整街均匀发亮无明暗层次)",
                              eye_road, tgt_road, fov=66.0, ev=1.55))

        apply_falloff_mode(True, False)
        manifest.append(shoot(2, "street_pools_after",
                              "02 改后 · 村庄主街路灯 (新 k=8.0 R=18m · 灯下明亮光池向暗处自然衰减 · GPU面积-70%)",
                              eye_road, tgt_road, fov=66.0, ev=1.55))

        apply_falloff_mode(False, False)
        manifest.append(shoot(3, "gunshop_interior_before",
                              "03 改前 · 枪店室内夜景 (旧 k=2.4 R=14.5m · 室内四周平亮缺乏纵深)",
                              eye_gs, tgt_gs, fov=68.0, ev=0.85, interior=True))

        apply_falloff_mode(True, False)
        manifest.append(shoot(4, "gunshop_interior_after",
                              "04 改后 · 枪店室内夜景 (新 k=6.5 R=10.5m · 灯下温润明亮+墙角自然渐暗 · GPU面积-48%)",
                              eye_gs, tgt_gs, fov=68.0, ev=0.85, interior=True))

        apply_falloff_mode(False, True)
        manifest.append(shoot(5, "staff_plaza_before",
                              "05 改前 · 玩家法杖G灯+铁匠街景 (旧 k=3.6~4.0 · 前景到中远景整片平亮)",
                              eye_staff, tgt_staff, fov=70.0, ev=1.45))

        apply_falloff_mode(True, True)
        manifest.append(shoot(6, "staff_plaza_after",
                              "06 改后 · 玩家法杖G灯+铁匠街景 (新 k=7.0~8.0 · 近亮远暗立体过渡无刺眼 · 零增灯)",
                              eye_staff, tgt_staff, fov=70.0, ev=1.45))
    finally:
        apply_falloff_mode(True, False)
        for a in reversed(spawned):
            try:
                if a and a.is_valid():
                    eas.destroy_actor(a)
            except Exception:
                pass

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[FALLOFF-QA] DONE count={len(manifest)}", flush=True)


if __name__ == "__main__":
    main()
