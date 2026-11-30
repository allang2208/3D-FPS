"""Read-only 10-view D3D12 Offscreen Visual QA for HillsVillageMagicShop R10 Polish.

Uses UApartmentExteriorAuthoringTools::RenderCommandletCamera(cc, 28) + AEM_HISTOGRAM for full
Nanite & texture streaming, exporting 10 crisp 1280x720 views to:
  F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R10_Polish/Shots/

NEVER saves or modifies L_AbandonedVillage.umap.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R10_Polish/Shots")
META_OUT = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R10_Polish/shots_meta.json")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def set_shop_state(site, all_actors, repaired: bool):
    for comp in site.get_components_by_class(u.StaticMeshComponent):
        tags = set(map(str, comp.component_tags))
        is_ruin = "VillageMagicShop.Ruin" in tags
        is_rest = "VillageMagicShop.Restored" in tags
        if not is_ruin and not is_rest:
            continue
        show = (is_ruin != repaired)
        comp.set_visibility(show)
        comp.set_hidden_in_game(not show)
    for lamp in site.get_components_by_class(u.LightComponent):
        tags = set(map(str, lamp.component_tags))
        if "VillageMagicShop.Restored" in tags:
            lamp.set_visibility(repaired)
            lamp.set_hidden_in_game(not repaired)
    for a in all_actors:
        if "VillageMagicShop.Window" in map(str, a.tags):
            a.set_actor_hidden_in_game(not repaired)
            a.set_is_temporarily_hidden_in_editor(not repaired)


def main():
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not world:
        raise RuntimeError("Failed loading " + MAP)

    for cmd in (
        "r.Nanite 1",
        "r.Shadow.Virtual.Enable 0",
        "r.AntiAliasingMethod 1",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ForceLOD 0",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    actors = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    all_actors = list(actors.get_all_level_actors())
    site = next(a for a in all_actors if "VillageMagicShop.Site" in map(str, a.tags))
    site_tf = site.get_actor_transform()

    helpers = []
    sun = next((a for a in all_actors if isinstance(a, u.DirectionalLight)), None)
    sun_rot = u.Rotator(pitch=-34.0, yaw=32.0, roll=0.0)
    if sun is None:
        sun = actors.spawn_actor_from_class(u.DirectionalLight, site_tf.translation + u.Vector(0, 0, 2800.0), sun_rot, transient=True)
        helpers.append(sun)
    else:
        sun.set_actor_rotation(sun_rot, False)
    lc = sun.get_component_by_class(u.DirectionalLightComponent)
    if lc:
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_intensity(3.0)
        lc.set_light_color(u.LinearColor(1.0, 0.95, 0.88, 1.0))

    sky_fill = actors.spawn_actor_from_class(u.SkyLight, site_tf.translation + u.Vector(0, 0, 3000.0), u.Rotator(), transient=True)
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(0.95)
    helpers.append(sky_fill)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_actor = actors.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(), transient=True)
    helpers.append(cap_actor)
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.texture_target = rt
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.set_editor_property("always_persist_rendering_state", True)
    cap.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_RENDER_SCENE_PRIMITIVES)

    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
    pp.set_editor_property("override_auto_exposure_min_brightness", True)
    pp.set_editor_property("auto_exposure_min_brightness", 0.08)
    pp.set_editor_property("override_auto_exposure_max_brightness", True)
    pp.set_editor_property("auto_exposure_max_brightness", 1.60)
    pp.set_editor_property("override_auto_exposure_speed_up", True)
    pp.set_editor_property("auto_exposure_speed_up", 20.0)
    pp.set_editor_property("override_auto_exposure_speed_down", True)
    pp.set_editor_property("auto_exposure_speed_down", 20.0)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.70)
    cap.set_editor_property("post_process_settings", pp)

    def to_world(local_xyz):
        return u.MathLibrary.transform_location(site_tf, u.Vector(*local_xyz))

    def snap(fname, title, eye_local, target_local, fov=58.0, exp_bias=0.70, ticks=28):
        pp_s = cap.get_editor_property("post_process_settings")
        pp_s.set_editor_property("auto_exposure_bias", float(exp_bias))
        cap.set_editor_property("post_process_settings", pp_s)
        e = to_world(eye_local)
        t = to_world(target_local)
        rot = u.MathLibrary.find_look_at_rotation(e, t)
        cap_actor.set_actor_location_and_rotation(e, rot, False, True)
        cap.fov_angle = fov
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, ticks)
        else:
            for _ in range(12):
                cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        ok = (OUT_DIR / fname).exists()
        print(f"CAPTURED {fname:42s} exists={ok}")
        return {"file": fname, "title": title}

    entries = []
    try:
        # ==================== REPAIRED STATE (9 VIEWS) ====================
        set_shop_state(site, all_actors, True)

        entries.append(snap(
            "01_1f_bookcase_spines_macro.png",
            "1F Bookcase Runic Spines Macro",
            (-235.0, 185.0, 142.0), (-362.0, 185.0, 134.0), fov=42.0, exp_bias=0.88, ticks=32,
        ))
        entries.append(snap(
            "02_2f_bookcase_spines_macro.png",
            "2F Archive Runic Spines Macro",
            (-235.0, 665.0, 508.0), (-362.0, 665.0, 502.0), fov=44.0, exp_bias=0.85,
        ))
        entries.append(snap(
            "03_1f_entry_runner_counter.png",
            "1F Entry, Woven Runner & Counter",
            (0.0, 82.0, 166.0), (-28.0, 570.0, 114.0), fov=64.0, exp_bias=0.80,
        ))
        entries.append(snap(
            "04_1f_staffrack_octagon_counter.png",
            "1F Staff Rack, Octagon & Vitrine",
            (-150.0, 445.0, 152.0), (165.0, 255.0, 134.0), fov=62.0, exp_bias=0.80,
        ))
        entries.append(snap(
            "05_2f_archmage_desk_closeup.png",
            "2F Desk, Blotter, Lamp & Scrolls",
            (-78.0, 340.0, 514.0), (12.0, 196.0, 456.0), fov=50.0, exp_bias=0.68,
        ))
        entries.append(snap(
            "06_2f_salon_carpet_chairs.png",
            "2F Salon, Woven Rug & Chairs",
            (225.0, 620.0, 520.0), (-60.0, 330.0, 452.0), fov=64.0, exp_bias=0.72,
        ))
        entries.append(snap(
            "07_2f_starchart_telescope_credenza.png",
            "2F 24-Rune Chart, Telescope & Credenza",
            (130.0, 445.0, 526.0), (382.0, 275.0, 508.0), fov=56.0, exp_bias=0.75,
        ))
        entries.append(snap(
            "08_exterior_west_balcony_corbels.png",
            "West Exterior Balcony Corbels (R8 Fix)",
            (-1320.0, 420.0, 275.0), (-440.0, 440.0, 375.0), fov=56.0, exp_bias=0.35,
        ))
        entries.append(snap(
            "09_exterior_front_sign_facade.png",
            "North Exterior & Calmed Trade Sign",
            (250.0, -355.0, 278.0), (118.0, -18.0, 286.0), fov=48.0, exp_bias=0.45,
        ))

        # ==================== RUINED STATE SPOT-CHECK (1 VIEW) ====================
        set_shop_state(site, all_actors, False)
        entries.append(snap(
            "10_ruined_1f_spotcheck.png",
            "Ruined State 1F Runic Tomes Check",
            (8.0, 92.0, 162.0), (-155.0, 415.0, 118.0), fov=66.0, exp_bias=1.35,
        ))
    finally:
        for h in helpers:
            if h:
                actors.destroy_actor(h)

    META_OUT.write_text(json.dumps(entries, indent=2), encoding="utf-8")
    print(f"QA_R10_COMPLETE shots={len(entries)}")


if __name__ == "__main__":
    main()
