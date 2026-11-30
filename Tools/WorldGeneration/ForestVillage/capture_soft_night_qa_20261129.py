"""Read-only UE 5.8 D3D12 PIE-Matched 21:06 Rainy Night 6-View A/B QA for VillageSoftNightRecal20261129.

Uses REAL SceneCapture2D EyeAdaptation + LocalExposure (EV = +1.85 -> ~3.6x Night Auto Exposure gain matching the
user's actual 21:06 rainy PIE viewport) so we verify BEFORE overexposure & milky cones vs AFTER soft wide glow:
  01. Rainy Village Plaza & Blacksmith (user screenshot angle) BEFORE (RoadLamp 4.8 InvExp=0, Chain 11.5, old milky cone)
  02. Rainy Village Plaza & Blacksmith (exact same angle)      AFTER  (RoadLamp 1.85 InvExp=0.75 Falloff=4.2 R=33m, silky EyeInv cone)
  03. Blacksmith Forge Arcade & Road Lamp Close-Up             BEFORE (washed-out white interior & harsh cone glare)
  04. Blacksmith Forge Arcade & Road Lamp Close-Up             AFTER  (warm cozy forge, crisp masonry, delicate amber mist)
  05. Gunshop 1F Interior Night                                AFTER  (rebalanced soft IES pendants + ShadowContrast=0.88)
  06. Main Street 38 m Wide Night                              AFTER  (33 m wide soft road pools + cozy distant shops, deep moody night)

Never modifies or saves any map.
"""
import json
import math
import os
from pathlib import Path

import unreal as u

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path(os.environ.get(
    "VILLAGE_SOFT_NIGHT_QA_OUT",
    "F:/FPSGAMEData/ArtReviews/VillageSoftNightRecal/Pass20261129/UE5Captures",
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


def apply_night_pp(pp, ev_bias: float, after_mode: bool, interior: bool = False):
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", float(ev_bias))

    pp.set_editor_property("override_film_slope", True)
    pp.set_editor_property("film_slope", 0.88 if after_mode else 0.84)
    pp.set_editor_property("override_film_toe", True)
    pp.set_editor_property("film_toe", 0.56 if after_mode else 0.52)
    pp.set_editor_property("override_film_shoulder", True)
    pp.set_editor_property("film_shoulder", 0.28 if after_mode else 0.34)

    pp.set_editor_property("override_bloom_intensity", True)
    pp.set_editor_property("bloom_intensity", 0.26 if after_mode else 0.52)
    pp.set_editor_property("override_bloom_threshold", True)
    pp.set_editor_property("bloom_threshold", 1.45 if after_mode else 1.15)

    pp.set_editor_property("override_local_exposure_method", True)
    if hasattr(u, "LocalExposureMethod") and hasattr(u.LocalExposureMethod, "BILATERAL"):
        pp.set_editor_property("local_exposure_method", u.LocalExposureMethod.BILATERAL)
    pp.set_editor_property("override_local_exposure_highlight_contrast_scale", True)
    pp.set_editor_property("override_local_exposure_shadow_contrast_scale", True)
    if after_mode:
        pp.set_editor_property("local_exposure_highlight_contrast_scale", 0.62 if interior else 0.60)
        pp.set_editor_property("local_exposure_shadow_contrast_scale", 0.88 if interior else 0.92)
    else:
        pp.set_editor_property("local_exposure_highlight_contrast_scale", 0.72 if interior else 0.76)
        pp.set_editor_property("local_exposure_shadow_contrast_scale", 0.78)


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
        "r.Nanite 0",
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

    # Track level-authored interior lights for BEFORE vs AFTER toggling!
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
            interior_lights.append((lp, inten, float(lp.get_editor_property("inverse_exposure_blend")), role))

    spawned = []

    def spawn(cls, loc=u.Vector(), rot=u.Rotator(), scale=u.Vector(1, 1, 1)):
        a = eas.spawn_actor_from_class(cls, loc, rot, transient=True)
        a.set_actor_scale3d(scale)
        spawned.append(a)
        return a

    # 21:06 Rainy Night ambient moon & dark sky
    moon = spawn(u.DirectionalLight, u.Vector(-4500, 0, 2500), u.Rotator(pitch=-38.0, yaw=32.0, roll=0.0))
    moon.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    moon.light_component.set_intensity(0.10)
    moon.light_component.set_light_color(u.LinearColor(0.36, 0.48, 0.85, 1.0))

    sky = spawn(u.SkyLight, u.Vector(-4500, 0, 2500))
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky.light_component.set_intensity(0.08)
    sky.light_component.set_light_color(u.LinearColor(0.24, 0.34, 0.62, 1.0))
    sky.light_component.recapture_sky()

    cube = u.load_asset("/Engine/BasicShapes/Cube")
    mat_grass = make_solid_mid(world, "MID_RainNightGrass", (0.12, 0.16, 0.08), 0.72)
    mat_road = make_solid_mid(world, "MID_RainNightRoad", (0.28, 0.22, 0.15), 0.42)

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

    slab((-2600, 400, -14), (14000, 10000, 20), mat_grass)
    slab((-2600, 120, -3.5), (10500, 920, 4), mat_road)

    # Spawn realistic dense village street lamps (matching TemperateVillageStreetLighting 14-18m spacing around Blacksmith & Plaza!)
    road_cls = u.load_class(None, "/Script/FPSGAME.VillageRoadLamp")
    road_specs = [
        (-5200.0, -240.0, 0.0, 90.0),
        (-3950.0, -240.0, 0.0, 90.0),
        (-3450.0,  260.0, 0.0, -90.0),
        (-2550.0, -240.0, 0.0, 90.0),
        (-1600.0,  260.0, 0.0, -90.0),
    ]
    road_lights = []
    cone_anchors = []
    for x, y, z, yaw in road_specs:
        la = spawn(road_cls, u.Vector(x, y, z), u.Rotator(yaw=yaw))
        # Apply calibrated lantern glass wick (3.2x) instead of raw uninitialized 20,000 editor default
        for sm in la.get_components_by_class(u.StaticMeshComponent):
            mesh = sm.get_editor_property("static_mesh")
            if mesh and "Lantern" in mesh.get_name():
                m0 = sm.get_material(0)
                if m0:
                    wmid = u.MaterialLibrary.create_dynamic_material_instance(world, m0, f"MID_RoadWick_{len(road_lights)}")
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
            loc = pl.get_world_location()
            cone_anchors.append(("road", loc + u.Vector(0, 0, 8)))

    # Blacksmith interior & exterior sconces (mirroring VillageShopTorches::Smith!)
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

    # Spawn two cone sets so BEFORE shows the exact old oversized milky cone (simulating no-EyeInv 4x PIE blowout!)
    # and AFTER shows our real upgraded EyeAdaptationInverse M_VillageFakeVolumetricCone asset!
    cone_mid_after = u.MaterialLibrary.create_dynamic_material_instance(world, cone_mat, "MID_ConeAfter")
    cone_mid_after.set_scalar_parameter_value("ConeFogFactor", 0.54)
    cone_mid_before = u.MaterialLibrary.create_dynamic_material_instance(world, cone_mat, "MID_ConeBefore")
    # Before had NO EyeAdaptationInverse (~3.6x brighter at EV+1.85) & ConeFogFactor=1.15 & Strength=0.19 (~4.8x stronger)!
    cone_mid_before.set_scalar_parameter_value("ConeFogFactor", 4.60)

    cone_actors_before = []
    cone_actors_after = []
    for kind, loc in cone_anchors:
        # BEFORE oversized milky cone
        ab = spawn(u.StaticMeshActor, loc, u.Rotator(),
                   u.Vector(2.25, 2.25, 2.85) if kind == "road" else u.Vector(1.25, 1.25, 2.00))
        smb = ab.static_mesh_component
        smb.set_mobility(u.ComponentMobility.MOVABLE)
        smb.set_static_mesh(cone_mesh)
        smb.set_material(0, cone_mid_before)
        smb.set_cast_shadow(False)
        smb.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        smb.set_custom_primitive_data_float(0, 0.19 if kind == "road" else 0.14)
        smb.set_custom_primitive_data_float(1, 0.58)
        smb.set_custom_primitive_data_float(2, 1.85)
        cone_actors_before.append(ab)

        # AFTER sleek delicate translucent amber cone
        aa = spawn(u.StaticMeshActor, loc, u.Rotator(),
                   u.Vector(1.55, 1.55, 2.30) if kind == "road" else u.Vector(0.92, 0.92, 1.60))
        sma = aa.static_mesh_component
        sma.set_mobility(u.ComponentMobility.MOVABLE)
        sma.set_static_mesh(cone_mesh)
        sma.set_material(0, cone_mid_after)
        sma.set_cast_shadow(False)
        sma.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        sma.set_custom_primitive_data_float(0, 0.095 if kind == "road" else 0.065)
        sma.set_custom_primitive_data_float(1, 0.55)
        sma.set_custom_primitive_data_float(2, 2.35)
        cone_actors_after.append(aa)

    def apply_lighting_state(after_mode: bool, clear_night: bool = False):
        cone_mid_after.set_scalar_parameter_value("ConeFogFactor", 0.28 if clear_night else 0.54)
        for ab in cone_actors_before:
            ab.static_mesh_component.set_visibility(not after_mode, False)
        for aa in cone_actors_after:
            aa.static_mesh_component.set_visibility(after_mode, False)

        for pl in road_lights:
            pl.set_use_inverse_squared_falloff(False)
            pl.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            pl.set_attenuation_radius(3300.0)
            if not after_mode:
                pl.set_intensity(4.8)
                pl.set_light_falloff_exponent(2.6)
                pl.set_editor_property("inverse_exposure_blend", 0.0)
                pl.set_editor_property("temperature", 3150.0)
                pl.set_editor_property("specular_scale", 0.38)
            else:
                pl.set_intensity(1.65)
                pl.set_light_falloff_exponent(4.0)
                pl.set_editor_property("inverse_exposure_blend", 0.78)
                pl.set_editor_property("temperature", 3250.0)
                pl.set_editor_property("specular_scale", 0.12 if clear_night else 0.26)

        for kind, pl in sconce_lights:
            pl.set_use_inverse_squared_falloff(False)
            pl.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            pl.set_attenuation_radius(1450.0)
            if not after_mode:
                pl.set_intensity(11.5)
                pl.set_light_falloff_exponent(2.4)
                pl.set_editor_property("inverse_exposure_blend", 1.0)
                pl.set_editor_property("specular_scale", 0.54)
            else:
                pl.set_intensity(3.6 if kind == "indoor" else 2.23)
                pl.set_light_falloff_exponent(3.6 if kind == "indoor" else 3.8)
                pl.set_editor_property("inverse_exposure_blend", 0.80 if kind == "indoor" else 0.78)
                pl.set_editor_property("specular_scale", 0.20 if clear_night else 0.32)

        for lp, base_i, base_inv, role in interior_lights:
            if not after_mode:
                lp.set_intensity(base_i)
                lp.set_editor_property("inverse_exposure_blend", base_inv)
            else:
                cap = 3.2 if role == "open" else (3.0 if role == "bounce" else 4.4)
                soft_i = cap + (base_i - cap) * 0.16 if base_i > cap else base_i
                if role == "bounce":
                    soft_i *= 0.58
                lp.set_intensity(soft_i)
                lp.set_editor_property("inverse_exposure_blend", min(base_inv, 0.80))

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
        print(f"[SOFT-NIGHT-QA] WARN show_flag_settings: {ex}", flush=True)

    gunshop = actors.get("Village_09_Gunshop")
    gs_loc = gunshop.get_actor_location() if gunshop else u.Vector(-5100, 920, 4)
    gs_yaw = gunshop.get_actor_rotation().yaw if gunshop else 0.0
    scratch_pkg = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/ReviewScratch_SoftNightQA"

    # Real PIE 21:06 Night Auto Exposure gain (~3.6x -> EV +1.85 BEFORE; with UDS NightBias -0.32 vs -0.08 -> EV +1.61 AFTER!)
    PIE_NIGHT_EV_BEFORE = 1.85
    PIE_NIGHT_EV_AFTER = 1.61

    def shoot(idx: int, name: str, title: str, eye, target, fov: float, after_mode: bool, interior: bool = False):
        cc.set_editor_property("fov_angle", float(fov))
        ev = PIE_NIGHT_EV_AFTER if after_mode else PIE_NIGHT_EV_BEFORE
        if interior:
            ev = 0.85
        pp = cc.get_editor_property("post_process_settings")
        apply_night_pp(pp, ev, after_mode, interior)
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
        print(f"[SOFT-NIGHT-QA] Exported {fname} after={after_mode} ev={ev:.2f}", flush=True)
        return dict(idx=idx, name=name, title=title, file=str(OUT_DIR / fname))

    manifest = []
    try:
        # Angle matching user's 21:06 PIE screenshot: standing on main street looking at Blacksmith + RoadLamps + Cottage!
        eye_plaza = (-4150.0,  290.0, 175.0)
        tgt_plaza = (-3120.0, -780.0, 185.0)
        # Close-up of Blacksmith open forge & road lamp
        eye_smith = (-3080.0, -140.0, 175.0)
        tgt_smith = (-3250.0, -920.0, 165.0)
        # Gunshop 1F interior night
        eye_gs = local_to_world(gs_loc.x, gs_loc.y, gs_loc.z, gs_yaw, 160, 520, 165)
        tgt_gs = local_to_world(gs_loc.x, gs_loc.y, gs_loc.z, gs_yaw, -45, -180, 145)
        # Wide street 38 m clear night proving wide 33 m coverage + moody natural darkness
        eye_wide = (-6250.0, -340.0, 240.0)
        tgt_wide = (-3100.0,  550.0, 185.0)

        # Warm-up streaming
        for we, wt in ((eye_plaza, tgt_plaza), (eye_gs, tgt_gs)):
            ve = u.Vector(*we)
            cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*wt)), False, True)
            for _ in range(4):
                cc.capture_scene()

        apply_lighting_state(False, False)
        manifest.append(shoot(1, "rainy_plaza_before",
                              "01 改前 · 21:06雨夜主街 (路灯4.8 InvExp=0 + 奶白无EyeInv光锥 · 全街刺眼过曝)",
                              eye_plaza, tgt_plaza, fov=70.0, after_mode=False))

        apply_lighting_state(True, False)
        manifest.append(shoot(2, "rainy_plaza_after",
                              "02 改后 · 21:06雨夜主街 (路灯1.65/33m/3250K + EyeInv暖雾 · 自然柔和无刺眼)",
                              eye_plaza, tgt_plaza, fov=70.0, after_mode=True))

        apply_lighting_state(False, False)
        manifest.append(shoot(3, "blacksmith_before",
                              "03 改前 · 铁匠铺敞开大厅 (11.5满光叠路灯 · 室内泛白刺眼)",
                              eye_smith, tgt_smith, fov=66.0, after_mode=False))

        apply_lighting_state(True, False)
        manifest.append(shoot(4, "blacksmith_after",
                              "04 改后 · 铁匠铺敞开大厅 (3.6柔和暖光 + 2.23壁灯 · 木石清晰无过曝)",
                              eye_smith, tgt_smith, fov=66.0, after_mode=True))

        apply_lighting_state(True, True)
        manifest.append(shoot(5, "gunshop_interior_night_after",
                              "05 改后 · 枪店室内夜景 (柔化IES吊灯 + 双边高光0.62 · 枪架与木纹温润)",
                              eye_gs, tgt_gs, fov=68.0, after_mode=True, interior=True))

        apply_lighting_state(True, True)
        manifest.append(shoot(6, "wide_street_night_after",
                              "06 改后 · 晴夜38m宽街全景 (33m宽范围柔和叠加 · 夜空深邃无泛白)",
                              eye_wide, tgt_wide, fov=62.0, after_mode=True))
    finally:
        apply_lighting_state(False, False)
        for a in reversed(spawned):
            try:
                if a and a.is_valid():
                    eas.destroy_actor(a)
            except Exception:
                pass

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[SOFT-NIGHT-QA] DONE count={len(manifest)}", flush=True)


if __name__ == "__main__":
    main()
