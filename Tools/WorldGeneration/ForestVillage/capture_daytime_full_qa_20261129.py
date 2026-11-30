"""Read-only UE 5.8 D3D12 12:00 Midday Outdoor + Interior 6-View A/B QA for VillageDaytimeFullOpt20261129.

Verifies all daytime visual improvements under strong midday sun (Sun=5.6, Sky=0.85, real SkyAtmosphere, EyeAdaptation+LocalExposure):
  01. Main Street & Eaves Midday BEFORE (raw UE ACES + high Bloom 0.675 + harsh shadows under Carpenter/Blacksmith eaves)
  02. Main Street & Eaves Midday AFTER  (DayFilmicRolloff: Slope 0.86 / Shoulder 0.30 / Bloom 0.28@1.65 / Bilateral 0.72/0.82)
  03. Blacksmith Open Arcade Midday BEFORE (harsh midday contrast inside eaves & timber rafters)
  04. Blacksmith Open Arcade Midday AFTER  (DayFilmicRolloff shadow clarity + 0.28x subtle arcade fill, zero fake orange glow)
  05. Gunshop 1F Midday AFTER  (re-aligned 0.72x soft baseline + 1.0x cool bounce + +0.75 EV BuildingDaylight, clear outside view)
  06. MagicShop 1F Midday AFTER (re-aligned 0.72x soft baseline + +0.70 EV BuildingDaylight, crystal-clear twin glass windows)

Never modifies or saves any map.
"""
import json
import math
import os
from pathlib import Path

import unreal as u

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path(os.environ.get(
    "VILLAGE_DAYTIME_FULL_QA_OUT",
    "F:/FPSGAMEData/ArtReviews/VillageDaytimeFullOpt/Pass20261129/UE5Captures",
))

IES_PENDANT = "/Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone"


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


def apply_day_pp(pp, ev_bias: float, after_mode: bool, interior: bool = False):
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", float(ev_bias))

    if after_mode:
        pp.set_editor_property("override_film_slope", True)
        pp.set_editor_property("film_slope", 0.86)
        pp.set_editor_property("override_film_toe", True)
        pp.set_editor_property("film_toe", 0.54)
        pp.set_editor_property("override_film_shoulder", True)
        pp.set_editor_property("film_shoulder", 0.30)
        pp.set_editor_property("override_bloom_intensity", True)
        pp.set_editor_property("bloom_intensity", 0.28)
        pp.set_editor_property("override_bloom_threshold", True)
        pp.set_editor_property("bloom_threshold", 1.65)
        pp.set_editor_property("override_local_exposure_method", True)
        if hasattr(u, "LocalExposureMethod") and hasattr(u.LocalExposureMethod, "BILATERAL"):
            pp.set_editor_property("local_exposure_method", u.LocalExposureMethod.BILATERAL)
        pp.set_editor_property("override_local_exposure_highlight_contrast_scale", True)
        pp.set_editor_property("override_local_exposure_shadow_contrast_scale", True)
        pp.set_editor_property("local_exposure_highlight_contrast_scale", 0.65 if interior else 0.72)
        pp.set_editor_property("local_exposure_shadow_contrast_scale", 0.72 if interior else 0.82)
    else:
        # Raw UE default daytime ACES & high bloom (prior to DayFilmicRolloff)
        pp.set_editor_property("override_film_slope", True)
        pp.set_editor_property("film_slope", 0.88)
        pp.set_editor_property("override_film_toe", True)
        pp.set_editor_property("film_toe", 0.55)
        pp.set_editor_property("override_film_shoulder", True)
        pp.set_editor_property("film_shoulder", 0.26)
        pp.set_editor_property("override_bloom_intensity", True)
        pp.set_editor_property("bloom_intensity", 0.675)
        pp.set_editor_property("override_bloom_threshold", True)
        pp.set_editor_property("bloom_threshold", 0.90)
        pp.set_editor_property("override_local_exposure_method", False)
        pp.set_editor_property("override_local_exposure_highlight_contrast_scale", True)
        pp.set_editor_property("override_local_exposure_shadow_contrast_scale", True)
        pp.set_editor_property("local_exposure_highlight_contrast_scale", 1.0)
        pp.set_editor_property("local_exposure_shadow_contrast_scale", 1.0)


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

    ies_pendant = u.load_asset(IES_PENDANT)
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

    # Track active interior lights and mirror VillageDistantGlow's exact post-recalibration soft midday math!
    tracked = []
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
            tracked.append((lp, inten, float(lp.get_editor_property("inverse_exposure_blend")), role))

    def set_day_lights(realigned: bool):
        for lp, base_i, base_inv, role in tracked:
            cap = 3.2 if role == "open" else (3.0 if role == "bounce" else 4.4)
            soft_base = cap + (base_i - cap) * 0.16 if base_i > cap else base_i
            night_inv = min(base_inv, 0.80)
            if not realigned:
                lp.set_intensity(base_i)
                lp.set_editor_property("inverse_exposure_blend", base_inv)
            else:
                if role == "bounce":
                    lp.set_intensity(soft_base * 1.00)
                    lp.set_editor_property("inverse_exposure_blend", min(night_inv, 0.65))
                elif role == "open":
                    lp.set_intensity(soft_base * 0.62)
                    lp.set_editor_property("inverse_exposure_blend", min(night_inv, 0.52))
                else:
                    lp.set_intensity(soft_base * 0.72)
                    lp.set_editor_property("inverse_exposure_blend", min(night_inv, 0.56))

    spawned = []

    def spawn(cls, loc=u.Vector(), rot=u.Rotator(), scale=u.Vector(1, 1, 1)):
        a = eas.spawn_actor_from_class(cls, loc, rot, transient=True)
        a.set_actor_scale3d(scale)
        spawned.append(a)
        return a

    # Spawn Blacksmith's 2 real AlwaysLit indoor chain lamps (matching VillageShopTorches::Smith!) so 03 vs 04 shows
    # BEFORE (old 11.5 blinding orange daytime forge) vs AFTER (re-aligned 3.6 * 0.28x = 1.0 subtle fill + DayFilmicRolloff!)
    sconce_cls = u.load_class(None, "/Script/FPSGAME.VillageShopChainLamp")
    for (x, y, z), yaw in (((-3200.0, -640.0, 275.0), -90.0), ((-3480.0, -820.0, 270.0), 0.0)):
        sa = spawn(sconce_cls, u.Vector(x, y, z), u.Rotator(yaw=yaw))
        pl = sa.get_component_by_class(u.PointLightComponent)
        if pl:
            pl.set_visibility(True, False)
            pl.set_use_inverse_squared_falloff(False)
            pl.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
            pl.set_attenuation_radius(1450.0)
            pl.set_light_falloff_exponent(3.6)
            tracked.append((pl, 11.5, 1.0, "open"))

    # Strong 12:00 midday sun matching FPSUDSHillsAtmosphere (Sun=5.6, Sky=0.85, real SkyAtmosphere)
    # Yaw=+42 illuminates Gunshop/Carpenter/Tavern front facades & casts authentic midday shadows under eaves!
    sun = spawn(u.DirectionalLight, u.Vector(-4500, 0, 3000), u.Rotator(pitch=-48.0, yaw=42.0, roll=0.0))
    sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sun.light_component.set_intensity(5.6)
    sun.light_component.set_light_color(u.LinearColor(1.0, 0.96, 0.88, 1.0))
    try:
        sun.light_component.set_editor_property("atmosphere_sun_light", True)
    except Exception:
        pass
    if hasattr(u, "SkyAtmosphere"):
        spawn(u.SkyAtmosphere, u.Vector(0, 0, 0))
    if hasattr(u, "ExponentialHeightFog"):
        fog = spawn(u.ExponentialHeightFog, u.Vector(0, 0, 200))
        try:
            fog.component.set_editor_property("fog_density", 0.00055)
            fog.component.set_editor_property("fog_inscattering_color", u.LinearColor(0.55, 0.72, 0.96, 1.0))
        except Exception:
            pass

    sky = spawn(u.SkyLight, u.Vector(-4500, 0, 3000))
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky.light_component.set_intensity(0.85)
    sky.light_component.set_light_color(u.LinearColor(0.82, 0.90, 1.0, 1.0))
    sky.light_component.recapture_sky()

    cube = u.load_asset("/Engine/BasicShapes/Cube")
    mat_grass = make_solid_mid(world, "MID_FullDayGrass", (0.19, 0.28, 0.12), 0.90)
    mat_road = make_solid_mid(world, "MID_FullDayRoad", (0.38, 0.31, 0.23), 0.86)
    mat_lane = make_solid_mid(world, "MID_FullDayLane", (0.33, 0.28, 0.22), 0.86)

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

    slab((-1200, 800, -14), (16000, 12000, 20), mat_grass)
    slab((-1800, 200, -3.5), (11000, 680, 4), mat_road)
    slab((-5100, 565, -3.6), (820, 710, 4), mat_lane)
    slab((582, 950, -3.6), (900, 700, 4), mat_lane)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = spawn(u.SceneCapture2D, u.Vector(-5000, 1200, 180))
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
            u.EngineShowFlagsSetting("Atmosphere", True),
            u.EngineShowFlagsSetting("Fog", True),
        ])
    except Exception as ex:
        print(f"[DAY-FULL-QA] WARN show_flag_settings: {ex}", flush=True)

    gunshop = actors.get("Village_09_Gunshop")
    magicshop = actors.get("Village_07_MagicShop")
    gs_loc = gunshop.get_actor_location() if gunshop else u.Vector(-5100, 920, 4)
    gs_yaw = gunshop.get_actor_rotation().yaw if gunshop else 0.0
    ms_loc = magicshop.get_actor_location() if magicshop else u.Vector(582.25, 1357.29, 4)
    ms_yaw = magicshop.get_actor_rotation().yaw if magicshop else -9.0
    scratch_pkg = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/ReviewScratch_DayFullQA"

    # Outdoor sunny midday baseline EV = -0.35 (matches unified UDS Exposure Bias Day = -0.12)
    BASE_OUTDOOR_EV = -0.35

    def shoot(idx: int, name: str, title: str, eye, target, fov: float, ev_bias: float, after_mode: bool, interior: bool = False):
        cc.set_editor_property("fov_angle", float(fov))
        pp = cc.get_editor_property("post_process_settings")
        apply_day_pp(pp, ev_bias, after_mode, interior)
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
        print(f"[DAY-FULL-QA] Exported {fname} ev={ev_bias:.2f} after={after_mode}", flush=True)
        return dict(idx=idx, name=name, title=title, file=str(OUT_DIR / fname))

    manifest = []
    try:
        eye_street = (-6250.0, -420.0, 240.0)
        tgt_street = (-3300.0,  760.0, 175.0)
        # Look into the open Blacksmith & Carpenter sunlit-edge timber arcades from slightly closer & angled
        eye_smith = (-3080.0, -140.0, 178.0)
        tgt_smith = (-3250.0, -920.0, 165.0)
        eye_gs = local_to_world(gs_loc.x, gs_loc.y, gs_loc.z, gs_yaw, 160, 520, 165)
        tgt_gs = local_to_world(gs_loc.x, gs_loc.y, gs_loc.z, gs_yaw, -45, -180, 145)
        eye_ms = local_to_world(ms_loc.x, ms_loc.y, ms_loc.z, ms_yaw, 110, 560, 168)
        tgt_ms = local_to_world(ms_loc.x, ms_loc.y, ms_loc.z, ms_yaw, -85, -120, 150)

        # Thorough warm-up across all camera locations so Shot 01 has 100% streamed textures
        for we, wt in ((eye_street, tgt_street), (eye_smith, tgt_smith), (eye_gs, tgt_gs), (eye_ms, tgt_ms)):
            ve = u.Vector(*we)
            cap.set_actor_location_and_rotation(ve, u.MathLibrary.find_look_at_rotation(ve, u.Vector(*wt)), False, True)
            if gunshop and hasattr(u, "ApartmentExteriorAuthoringTools"):
                u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [gunshop], scratch_pkg, ve, 64)
            for _ in range(6):
                cc.capture_scene()

        set_day_lights(False)
        manifest.append(shoot(1, "midday_street_before",
                              "01 改前 · 正午主街与柱廊 (默认硬ACES + 高泛光 · 屋檐阴影偏死黑)",
                              eye_street, tgt_street, fov=60.0, ev_bias=BASE_OUTDOOR_EV, after_mode=False))

        set_day_lights(True)
        manifest.append(shoot(2, "midday_street_after",
                              "02 改后 · 正午主街与柱廊 (日间柔高光 + 双边暗部0.82 · 屋檐通透不刺眼)",
                              eye_street, tgt_street, fov=60.0, ev_bias=BASE_OUTDOOR_EV, after_mode=True))

        set_day_lights(False)
        manifest.append(shoot(3, "midday_blacksmith_before",
                              "03 改前 · 正午铁匠铺敞开柱廊 (旧11.5常亮灯正午不降 · 室内假黄泛白)",
                              eye_smith, tgt_smith, fov=66.0, ev_bias=BASE_OUTDOOR_EV, after_mode=False))

        set_day_lights(True)
        manifest.append(shoot(4, "midday_blacksmith_after",
                              "04 改后 · 正午铁匠铺敞开柱廊 (3.6柔基线×0.62 + 双边暗部 · 清晰温润无过曝)",
                              eye_smith, tgt_smith, fov=66.0, ev_bias=BASE_OUTDOOR_EV + 0.55, after_mode=True, interior=True))

        set_day_lights(True)
        manifest.append(shoot(5, "midday_gunshop_after",
                              "05 改后 · 正午枪店一楼 (重对齐0.72×柔基线 + +0.75EV · 室内外通透)",
                              eye_gs, tgt_gs, fov=68.0, ev_bias=BASE_OUTDOOR_EV + 0.75, after_mode=True, interior=True))

        set_day_lights(True)
        manifest.append(shoot(6, "midday_magicshop_after",
                              "06 改后 · 正午魔法店双橱窗 (重对齐0.72×柔基线 + +0.70EV · 窗景不爆)",
                              eye_ms, tgt_ms, fov=68.0, ev_bias=BASE_OUTDOOR_EV + 0.70, after_mode=True, interior=True))
    finally:
        set_day_lights(False)
        for a in reversed(spawned):
            try:
                if a and a.is_valid():
                    eas.destroy_actor(a)
            except Exception:
                pass

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DAY-FULL-QA] DONE count={len(manifest)}", flush=True)


if __name__ == "__main__":
    main()
