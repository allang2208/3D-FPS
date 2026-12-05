"""Read-only UE 5.8 D3D12 6-View Visual QA for Sanctuary Domain VFX Upgrade (2026-12-05).

Captures 6 live D3D12 SM6 views on L_AbandonedVillage (never modifies or saves any map):
  01. Base Sanctuary Domain — Night (2K golden cathedral magic circle decal + 3D halo + curtain + 4-layer particles + dual light)
  02. Base Sanctuary Domain — Bright Noon Daylight (daylight legibility & EyeAdaptationInverse stability)
  03. Core A Radiant Citadel — Night (platinum-champagne gold + upper cathedral halo crown)
  04. Core B Blazing Sanctuary + Judgment Pulse — Night (sovereign solar amber-gold + shockwave ring)
  05. Core B Blazing Finale — Night (soaring solar judgment beam + full shockwave + radial burst particles)
  06. Low-Angle Close-Up 3/4 View — Night (2K rune sharpness, 3D floating halo parallax, rising golden embers & 4-pt stars)

Writes:
  F:/FPSGAMEData/ArtReviews/SanctuaryDomain20261205/UE5Captures/01..06.png
  F:/FPSGAMEData/ArtReviews/SanctuaryDomain20261205/sanctuary_domain_vfx_6view_sheet.png
  F:/FPSGAMEData/ArtReviews/SanctuaryDomain20261205/metrics.json
"""
import json
import math
from pathlib import Path
import unreal as u

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_ROOT = Path("F:/FPSGAMEData/ArtReviews/SanctuaryDomain20261205")
CAP_DIR = OUT_ROOT / "UE5Captures"

DEST = "/Game/Skills/SanctuaryDomain"
MAT_DECAL   = f"{DEST}/M_Sanctuary_MagicCircleDecal"
MAT_HALO    = f"{DEST}/M_Sanctuary_FloatingHalo"
MAT_CURTAIN = f"{DEST}/M_Sanctuary_LightCurtain"
MAT_SHOCK   = f"{DEST}/M_Sanctuary_Shockwave"
MAT_FINALE  = f"{DEST}/M_Sanctuary_FinaleBeam"
NS_AMBIENT  = f"{DEST}/NS_Sanctuary_AmbientMotes"
NS_BURST    = f"{DEST}/NS_Sanctuary_PulseBurst"


def make_solid_mid(world, name: str, rgb, rough: float = 0.85):
    base = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    if not base:
        return None
    mid = u.MaterialLibrary.create_dynamic_material_instance(world, base, name)
    mid.set_vector_parameter_value("Color", u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    mid.set_scalar_parameter_value("Roughness", rough)
    return mid


def apply_pp(pp, ev_bias: float, night: bool):
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", float(ev_bias))

    pp.set_editor_property("override_film_slope", True)
    pp.set_editor_property("film_slope", 0.88 if night else 0.86)
    pp.set_editor_property("override_film_toe", True)
    pp.set_editor_property("film_toe", 0.56 if night else 0.54)
    pp.set_editor_property("override_film_shoulder", True)
    pp.set_editor_property("film_shoulder", 0.28 if night else 0.30)

    pp.set_editor_property("override_bloom_intensity", True)
    pp.set_editor_property("bloom_intensity", 0.26 if night else 0.28)
    pp.set_editor_property("override_bloom_threshold", True)
    pp.set_editor_property("bloom_threshold", 1.45 if night else 1.65)


def make_cylinder_actor(eas, world, loc, bot_r, top_r, height_cm, mat_mid):
    """Spawn a transient capless DynamicMeshActor cylinder with UV.y=0 at bottom -> UV.y=1 at top (matches C++ BuildCylinderShell)."""
    act = eas.spawn_actor_from_class(u.DynamicMeshActor, loc, u.Rotator(), transient=True)
    dmc = act.dynamic_mesh_component
    dmc.set_mobility(u.ComponentMobility.MOVABLE)
    dmc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
    dmc.set_cast_shadow(False)
    dm = dmc.get_dynamic_mesh()
    dm.reset()
    opts = u.GeometryScriptPrimitiveOptions()
    opts.set_editor_property("polygroup_mode", u.GeometryScriptPrimitivePolygroupMode.SINGLE_GROUP)
    u.GeometryScript_Primitives.append_cylinder(
        dm,
        opts,
        u.Transform(),
        float(bot_r),
        float(height_cm),
        64,
        1,
        False,  # bCapped = False!
        u.GeometryScriptPrimitiveOriginMode.BASE,
    )
    # GeometryScript append_cylinder has UV.y=0 at top, 1 at bottom; flip V around 0.5 to match C++ BuildCylinderShell!
    if hasattr(u, "GeometryScript_MeshUVs") and hasattr(u.GeometryScript_MeshUVs, "scale_mesh_uvs"):
        u.GeometryScript_MeshUVs.scale_mesh_uvs(dm, 0, u.Vector2D(1.0, -1.0), u.Vector2D(0.0, 0.5))
    if mat_mid:
        dmc.set_material(0, mat_mid)
    if hasattr(dmc, "notify_mesh_modified"):
        dmc.notify_mesh_modified()
    return act, dmc


def save_manifest(manifest):
    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    mpath = OUT_ROOT / "capture-manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SANCTUARY_QA_MANIFEST_SAVED", str(mpath), "count=", len(manifest), flush=True)


def main():
    CAP_DIR.mkdir(parents=True, exist_ok=True)
    for old in CAP_DIR.glob("*.png"):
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

    m_decal = u.load_asset(MAT_DECAL)
    m_halo = u.load_asset(MAT_HALO)
    m_curtain = u.load_asset(MAT_CURTAIN)
    m_shock = u.load_asset(MAT_SHOCK)
    m_finale = u.load_asset(MAT_FINALE)
    ns_ambient = u.load_asset(NS_AMBIENT)
    ns_burst = u.load_asset(NS_BURST)
    for lbl, obj in [
        ("m_decal", m_decal), ("m_halo", m_halo), ("m_curtain", m_curtain),
        ("m_shock", m_shock), ("m_finale", m_finale), ("ns_ambient", ns_ambient), ("ns_burst", ns_burst),
    ]:
        if not obj:
            raise RuntimeError(f"Missing required asset: {lbl}")

    eas = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    all_actors = list(eas.get_all_level_actors())
    actors_by_label = {a.get_actor_label(): a for a in all_actors}
    gunshop = actors_by_label.get("Village_09_Gunshop")
    scratch_pkg = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/ReviewScratch_SanctuaryQA"
    spawned = []

    def spawn(cls, loc=u.Vector(), rot=u.Rotator(), scale=u.Vector(1, 1, 1)):
        a = eas.spawn_actor_from_class(cls, loc, rot, transient=True)
        a.set_actor_scale3d(scale)
        spawned.append(a)
        return a

    # Sun / Moon directional + SkyAtmosphere + SkyLight for authentic Day vs Night A/B
    sun = spawn(u.DirectionalLight, u.Vector(-3500, 120, 2500), u.Rotator(pitch=-42.0, yaw=35.0, roll=0.0))
    sun.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    try:
        sun.light_component.set_editor_property("atmosphere_sun_light", True)
    except Exception:
        pass
    if hasattr(u, "SkyAtmosphere"):
        spawn(u.SkyAtmosphere, u.Vector(0, 0, 0))

    sky = spawn(u.SkyLight, u.Vector(-3500, 120, 2500))
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("real_time_capture", False)
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))

    def set_time_of_day(is_night: bool):
        if is_night:
            sun.light_component.set_intensity(0.08)
            sun.light_component.set_light_color(u.LinearColor(0.32, 0.44, 0.80, 1.0))
            sky.light_component.set_intensity(0.07)
            sky.light_component.set_light_color(u.LinearColor(0.22, 0.30, 0.56, 1.0))
        else:
            sun.light_component.set_intensity(5.6)
            sun.light_component.set_light_color(u.LinearColor(1.0, 0.96, 0.88, 1.0))
            sky.light_component.set_intensity(0.85)
            sky.light_component.set_light_color(u.LinearColor(0.76, 0.86, 1.0, 1.0))
        sky.light_component.recapture_sky()

    # Ground surface (stone street + flanking meadow + low stone steps to verify decal terrain conformity!)
    cube = u.load_asset("/Engine/BasicShapes/Cube")
    plane = u.load_asset("/Engine/BasicShapes/Plane")
    mat_grass = make_solid_mid(world, "MID_SanctuaryQAGrass", (0.13, 0.17, 0.09), 0.84)
    mat_road  = make_solid_mid(world, "MID_SanctuaryQARoad",  (0.28, 0.24, 0.19), 0.78)
    mat_step  = make_solid_mid(world, "MID_SanctuaryQAStep",  (0.36, 0.33, 0.29), 0.72)

    origin = u.Vector(-3400.0, 120.0, 0.0)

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

    # Road + grass + two low stone terrace steps right across the domain edge to verify zero wall-streaking & slope hug!
    slab((-3400, 120, -14), (10000, 8000, 20), mat_grass)
    slab((-3400, 120, -3.5), (8000, 1100, 4), mat_road)
    slab((-3400 + 275, 120, 7.0), (180, 720, 18), mat_step)
    slab((-3400 + 365, 120, 16.0), (140, 720, 36), mat_step)

    # 1) Ground Golden Magic Circle Decal Actor
    radius = 400.0
    decal_actor = spawn(u.DecalActor, origin, u.Rotator(pitch=-90.0, yaw=0.0, roll=0.0))
    dc = decal_actor.decal
    dc.set_editor_property("decal_size", u.Vector(280.0, radius * 1.04, radius * 1.04))
    dc.set_editor_property("sort_order", 2)
    dc.set_fade_screen_size(0.0005)
    decal_mid = u.MaterialLibrary.create_dynamic_material_instance(world, m_decal, "MID_SanctuaryQADecal")
    dc.set_decal_material(decal_mid)

    # 2) Elevated 3D Floating Halo Ring (Z = +20 cm) + Upper Cathedral Halo Crown (Z = +165 cm)
    halo_mid = u.MaterialLibrary.create_dynamic_material_instance(world, m_halo, "MID_SanctuaryQAHalo")
    halo_actor = spawn(u.StaticMeshActor, origin + u.Vector(0, 0, 20.0), u.Rotator(),
                       u.Vector(radius * 2.04 / 100.0, radius * 2.04 / 100.0, 1.0))
    halo_sm = halo_actor.static_mesh_component
    halo_sm.set_mobility(u.ComponentMobility.MOVABLE)
    halo_sm.set_static_mesh(plane)
    halo_sm.set_material(0, halo_mid)
    halo_sm.set_cast_shadow(False)
    halo_sm.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    upper_mid = u.MaterialLibrary.create_dynamic_material_instance(world, m_halo, "MID_SanctuaryQAUpperHalo")
    upper_actor = spawn(u.StaticMeshActor, origin + u.Vector(0, 0, 165.0), u.Rotator(),
                        u.Vector(radius * 1.92 / 100.0, radius * 1.92 / 100.0, 1.0))
    upper_sm = upper_actor.static_mesh_component
    upper_sm.set_mobility(u.ComponentMobility.MOVABLE)
    upper_sm.set_static_mesh(plane)
    upper_sm.set_material(0, upper_mid)
    upper_sm.set_cast_shadow(False)
    upper_sm.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)

    # 3) Ascending Light Curtain + Shockwave + Blazing Finale Beam (capless GeometryScript cylinders)
    curtain_mid = u.MaterialLibrary.create_dynamic_material_instance(world, m_curtain, "MID_SanctuaryQACurtain")
    curtain_act, curtain_dmc = make_cylinder_actor(eas, world, origin, radius * 0.99, radius * 1.02, 225.0, curtain_mid)
    spawned.append(curtain_act)

    shock_mid = u.MaterialLibrary.create_dynamic_material_instance(world, m_shock, "MID_SanctuaryQAShock")
    shock_act, shock_dmc = make_cylinder_actor(eas, world, origin, radius * 0.72, radius * 0.78, 120.0, shock_mid)
    spawned.append(shock_act)

    finale_mid = u.MaterialLibrary.create_dynamic_material_instance(world, m_finale, "MID_SanctuaryQAFinale")
    finale_act, finale_dmc = make_cylinder_actor(eas, world, origin, radius * 0.48, radius * 0.34, 1450.0, finale_mid)
    spawned.append(finale_act)

    # 4) Dual-Zone Unshadowed Sacred Lights (ue5-lighting-workflow compliant!)
    main_lt_act = spawn(u.PointLight, origin + u.Vector(0, 0, 135.0))
    main_pl = main_lt_act.point_light_component
    main_pl.set_mobility(u.ComponentMobility.MOVABLE)
    main_pl.set_use_inverse_squared_falloff(False)
    main_pl.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
    main_pl.set_light_falloff_exponent(6.5)
    main_pl.set_attenuation_radius(620.0)
    main_pl.set_source_radius(48.0)
    main_pl.set_soft_source_radius(85.0)
    main_pl.set_cast_shadows(False)
    main_pl.set_volumetric_scattering_intensity(0.0)
    main_pl.set_editor_property("specular_scale", 0.22)
    main_pl.set_editor_property("inverse_exposure_blend", 0.72)

    bounce_lt_act = spawn(u.PointLight, origin + u.Vector(0, 0, 36.0))
    bounce_pl = bounce_lt_act.point_light_component
    bounce_pl.set_mobility(u.ComponentMobility.MOVABLE)
    bounce_pl.set_use_inverse_squared_falloff(False)
    bounce_pl.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
    bounce_pl.set_light_falloff_exponent(7.5)
    bounce_pl.set_attenuation_radius(440.0)
    bounce_pl.set_source_radius(36.0)
    bounce_pl.set_soft_source_radius(64.0)
    bounce_pl.set_cast_shadows(False)
    bounce_pl.set_volumetric_scattering_intensity(0.0)
    bounce_pl.set_editor_property("specular_scale", 0.18)
    bounce_pl.set_editor_property("inverse_exposure_blend", 0.74)

    # 5) Multi-Layer Floating Golden Particles + One-Shot Burst (ForceSolo enables live tick/render in headless commandlet!)
    amb_act = spawn(u.NiagaraActor, origin)
    amb_nc = amb_act.niagara_component
    amb_nc.set_force_solo(True)
    amb_nc.set_asset(ns_ambient)
    amb_nc.set_cast_shadow(False)
    amb_nc.set_variable_float("User.Radius", radius)
    amb_nc.set_variable_float("User.Fade", 1.0)
    amb_nc.set_variable_float("User.PulseBoost", 0.0)
    amb_nc.set_variable_float("User.Mode", 0.0)
    amb_nc.activate(True)

    burst_act = spawn(u.NiagaraActor, origin)
    burst_nc = burst_act.niagara_component
    burst_nc.set_force_solo(True)
    burst_nc.set_asset(ns_burst)
    burst_nc.set_cast_shadow(False)
    burst_nc.set_variable_float("User.Radius", radius)
    burst_nc.set_variable_float("User.Kind", 3.0)
    burst_nc.deactivate()

    def configure_mode(mode: float, pulse_wave: float, pulse_str: float, pulse_kind: float,
                       show_upper: bool, show_shock: bool, show_finale: bool, trigger_burst: bool):
        decal_mid.set_vector_parameter_value("Center", u.LinearColor(origin.x, origin.y, origin.z, 1.0))
        decal_mid.set_scalar_parameter_value("Radius", radius)
        decal_mid.set_scalar_parameter_value("MaxHeightZ", 260.0)
        decal_mid.set_scalar_parameter_value("Progress", 1.0)
        decal_mid.set_scalar_parameter_value("Fade", 1.0)
        decal_mid.set_scalar_parameter_value("Mode", mode)
        decal_mid.set_scalar_parameter_value("PulseWave", pulse_wave)
        decal_mid.set_scalar_parameter_value("PulseStrength", pulse_str)
        decal_mid.set_scalar_parameter_value("PulseKind", pulse_kind)

        halo_mid.set_scalar_parameter_value("Fade", 1.0)
        halo_mid.set_scalar_parameter_value("Mode", mode)
        halo_mid.set_scalar_parameter_value("PulseStrength", pulse_str)

        upper_actor.set_actor_hidden_in_game(not show_upper)
        upper_sm.set_visibility(show_upper, False)
        upper_actor.set_actor_location(origin + u.Vector(0, 0, 210.0 if mode > 1.5 else 152.0), False, True)
        upper_mid.set_scalar_parameter_value("Fade", 0.56 if show_upper else 0.0)
        upper_mid.set_scalar_parameter_value("Mode", mode)
        upper_mid.set_scalar_parameter_value("PulseStrength", pulse_str * 0.85)

        curtain_mid.set_scalar_parameter_value("Fade", 1.0)
        curtain_mid.set_scalar_parameter_value("Mode", mode)
        curtain_mid.set_scalar_parameter_value("PulseStrength", pulse_str)
        curtain_mid.set_scalar_parameter_value("OpacityScale", 0.34 if mode > 1.5 else (0.30 if mode > 0.5 else 0.26))

        shock_act.set_actor_hidden_in_game(not show_shock)
        shock_dmc.set_visibility(show_shock, False)
        shock_mid.set_scalar_parameter_value("Fade", 0.82 if show_shock else 0.0)
        shock_mid.set_scalar_parameter_value("WaveProgress", pulse_wave)
        shock_mid.set_scalar_parameter_value("PulseKind", pulse_kind)

        finale_act.set_actor_hidden_in_game(not show_finale)
        finale_dmc.set_visibility(show_finale, False)
        finale_mid.set_scalar_parameter_value("Fade", 0.92 if show_finale else 0.0)

        col_main = u.LinearColor(1.0, 0.62, 0.18, 1.0) if mode > 1.5 else (u.LinearColor(1.0, 0.88, 0.52, 1.0) if mode > 0.5 else u.LinearColor(1.0, 0.76, 0.28, 1.0))
        col_bnc  = u.LinearColor(1.0, 0.54, 0.12, 1.0) if mode > 1.5 else (u.LinearColor(1.0, 0.84, 0.44, 1.0) if mode > 0.5 else u.LinearColor(1.0, 0.70, 0.22, 1.0))
        base_i   = 4.35 if mode > 1.5 else (3.85 if mode > 0.5 else 3.45)
        bnc_i    = 2.45 if mode > 1.5 else (2.15 if mode > 0.5 else 1.90)
        main_pl.set_light_color(col_main)
        main_pl.set_intensity(min(6.4, base_i * (1.0 + pulse_str * 0.36)))
        bounce_pl.set_light_color(col_bnc)
        bounce_pl.set_intensity(min(4.2, bnc_i * (1.0 + pulse_str * 0.32)))

        amb_nc.set_force_solo(True)
        amb_nc.set_variable_float("User.Radius", radius)
        amb_nc.set_variable_float("User.Fade", 1.0)
        amb_nc.set_variable_float("User.PulseBoost", pulse_str)
        amb_nc.set_variable_float("User.Mode", mode)
        amb_nc.reset_system()
        amb_nc.activate(True)
        if hasattr(amb_nc, "advance_simulation"):
            amb_nc.advance_simulation(90, 0.033)
        print(f"[SANCTUARY-QA] AmbientMotes active={amb_nc.is_active()} mode={mode}", flush=True)

        if trigger_burst:
            burst_nc.set_force_solo(True)
            burst_nc.set_variable_float("User.Radius", radius)
            burst_nc.set_variable_float("User.Kind", pulse_kind)
            burst_nc.reset_system()
            burst_nc.activate(True)
            if hasattr(burst_nc, "advance_simulation"):
                burst_nc.advance_simulation(14, 0.025)
            print(f"[SANCTUARY-QA] PulseBurst active={burst_nc.is_active()} kind={pulse_kind}", flush=True)
        else:
            burst_nc.deactivate()

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap = spawn(u.SceneCapture2D, origin + u.Vector(-620, -480, 440))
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
    except Exception:
        pass

    def shoot(idx: int, name: str, title: str, eye_off, tgt_off, fov: float, ev: float, night: bool):
        set_time_of_day(night)
        cc.set_editor_property("fov_angle", float(fov))
        pp = cc.get_editor_property("post_process_settings")
        apply_pp(pp, ev, night)
        cc.set_editor_property("post_process_settings", pp)
        w_eye = origin + u.Vector(*eye_off)
        w_tgt = origin + u.Vector(*tgt_off)
        w_rot = u.MathLibrary.find_look_at_rotation(w_eye, w_tgt)
        cap.set_actor_location_and_rotation(w_eye, w_rot, False, True)
        if gunshop and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [gunshop], scratch_pkg, w_eye, 64)
        for _ in range(5):
            cc.capture_scene()
        fname = f"{idx:02d}_{name}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(CAP_DIR), fname)
        print(f"[SANCTUARY-QA] Exported {fname} night={night} ev={ev:.2f}", flush=True)
        return dict(idx=idx, name=name, title=title, file=str(CAP_DIR / fname))

    manifest = []
    try:
        eye_wide = (-620.0, -520.0, 480.0)
        tgt_wide = (0.0, 0.0, 55.0)
        eye_hero = (-560.0, -480.0, 320.0)
        tgt_hero = (0.0, 0.0, 125.0)
        eye_close = (-285.0, -290.0, 155.0)
        tgt_close = (115.0, 90.0, 22.0)

        # Warm-up shaders
        configure_mode(0.0, 0.0, 0.0, 0.0, False, False, False, False)
        set_time_of_day(True)
        cap.set_actor_location_and_rotation(origin + u.Vector(*eye_wide), u.MathLibrary.find_look_at_rotation(origin + u.Vector(*eye_wide), origin + u.Vector(*tgt_wide)), False, True)
        for _ in range(4):
            cc.capture_scene()

        # 01 Base Night
        configure_mode(0.0, 0.0, 0.0, 0.0, False, False, False, False)
        manifest.append(shoot(1, "base_night", "01 Base Night (Golden Circle + 3D Halo + Particles)", eye_wide, tgt_wide, 62.0, 1.45, True))

        # 02 Base Bright Noon Daylight
        configure_mode(0.0, 0.0, 0.0, 0.0, False, False, False, False)
        manifest.append(shoot(2, "base_noon", "02 Base Bright Noon (Daylight Gold Clarity)", eye_wide, tgt_wide, 62.0, 0.0, False))

        # 03 Core A Radiant Citadel Night
        configure_mode(1.0, 0.0, 0.28, 1.0, True, False, False, False)
        manifest.append(shoot(3, "citadel_night", "03 Core A Radiant Citadel (Platinum Gold + Upper Crown)", eye_wide, tgt_wide, 62.0, 1.45, True))

        # 04 Core B Blazing Sanctuary + Judgment Pulse Night
        configure_mode(2.0, 0.52, 1.25, 2.0, True, True, False, True)
        manifest.append(shoot(4, "blazing_pulse_night", "04 Core B Blazing + Judgment Pulse Shockwave", eye_wide, tgt_wide, 62.0, 1.45, True))

        # 05 Core B Blazing Finale Night
        configure_mode(2.0, 0.44, 1.85, 3.0, True, True, True, True)
        manifest.append(shoot(5, "blazing_finale_night", "05 Core B Blazing Finale (Solar Beam + Burst)", eye_hero, tgt_hero, 66.0, 1.35, True))

        # 06 Low-Angle Close-Up 3/4 Detail Night
        configure_mode(0.0, 0.0, 0.25, 1.0, False, False, False, False)
        manifest.append(shoot(6, "closeup_detail_night", "06 Close-Up Detail (2K Runes + Steps Conform + Stars)", eye_close, tgt_close, 58.0, 1.45, True))
    finally:
        for a in reversed(spawned):
            try:
                if a and a.is_valid():
                    eas.destroy_actor(a)
            except Exception:
                pass

    save_manifest(manifest)
    print("SANCTUARY_DOMAIN_QA_ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
