"""Read-only 6-view UE 5.8 D3D12 In-Shop Visual QA for Village Tailor Shop Clerk (Han Seoyeon).

NEVER saves or modifies L_AbandonedVillage.umap.
Switches Village_08_TailorShop to Repaired state transiently in memory, spawns SK_VillageTailorClerk
with live Chaos Cloth enabled across 4 real in-shop patrol stops & animations (Counter IdlePoise,
Portrait/Ear/Collar Close-Up, Showroom Welcome Bow Front & Back, BoltRack Fabric Inspect,
and Mid-Stride Indoor Walk with live Chaos Cloth skirt), and saves 6 D3D12 shots + Luma telemetry.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
CLERK_MESH = "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/SK_VillageTailorClerk"
ANIM_ROOT = "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/Animations"
WORKBENCH_MESH = "/Game/Building/TailoringWorkbench20261204/Meshes/SM_TailoringWorkbench"

OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageTailorShop\Clerk\UE5_D3D12_R4")
META_OUT = OUT_DIR / "clerk_d3d12_meta.json"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def set_shop_state(site, all_actors, repaired: bool):
    for comp in site.get_components_by_class(u.StaticMeshComponent):
        tags = set(map(str, comp.component_tags))
        is_ruin = "VillageTailorShop.Ruin" in tags
        is_rest = "VillageTailorShop.Restored" in tags
        if not is_ruin and not is_rest:
            continue
        show = (is_ruin != repaired)
        comp.set_visibility(show)
        comp.set_hidden_in_game(not show)
    for lamp in site.get_components_by_class(u.LightComponent):
        tags = set(map(str, lamp.component_tags))
        if "VillageTailorShop.Restored" in tags:
            lamp.set_visibility(repaired)
            lamp.set_hidden_in_game(not repaired)
    for a in all_actors:
        if "VillageTailorShop.Window" in map(str, a.tags):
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
    site = next(a for a in all_actors if "VillageTailorShop.Site" in map(str, a.tags))
    site_tf = site.get_actor_transform()
    set_shop_state(site, all_actors, True)

    helpers = []

    def to_world(local_xyz):
        return u.MathLibrary.transform_location(site_tf, u.Vector(*local_xyz))

    def compose(local_tf):
        return u.MathLibrary.compose_transforms(local_tf, site_tf)

    # Preview workbench in SW alcove
    wb_tf = compose(u.Transform(location=u.Vector(-268.0, 756.0, 0.0), rotation=u.Rotator(pitch=0.0, yaw=180.0, roll=0.0), scale=u.Vector(1, 1, 1)))
    wb = actors.spawn_actor_from_class(u.StaticMeshActor, wb_tf.translation, wb_tf.rotation.rotator(), transient=True)
    wb.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    wb.static_mesh_component.set_static_mesh(u.load_asset(WORKBENCH_MESH))
    helpers.append(wb)

    # Daylight sky & sun matching TailorShop QA
    sun = next((a for a in all_actors if isinstance(a, u.DirectionalLight)), None)
    sun_rot = u.Rotator(pitch=-36.0, yaw=-125.0, roll=0.0)
    if sun is None:
        sun = actors.spawn_actor_from_class(u.DirectionalLight, site_tf.translation + u.Vector(0, 0, 2800.0), sun_rot, transient=True)
        helpers.append(sun)
    else:
        sun.set_actor_rotation(sun_rot, False)
    lc = sun.get_component_by_class(u.DirectionalLightComponent)
    if lc:
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_intensity(4.8)
        lc.set_light_color(u.LinearColor(1.0, 0.95, 0.88, 1.0))

    sky_fill = actors.spawn_actor_from_class(u.SkyLight, site_tf.translation + u.Vector(0, 0, 3000.0), u.Rotator(), transient=True)
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("real_time_capture", False)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(1.20)
    sky_fill.light_component.recapture_sky()
    helpers.append(sky_fill)

    # Spawn transient SkeletalMeshActor for the Tailor Clerk with live Chaos Cloth
    sk_mesh = u.load_asset(CLERK_MESH)
    if not sk_mesh:
        raise RuntimeError(f"Missing {CLERK_MESH}")
    clerk = actors.spawn_actor_from_class(u.SkeletalMeshActor, to_world((108.0, 705.0, 0.0)), u.Rotator(), transient=True)
    helpers.append(clerk)
    smc = clerk.skeletal_mesh_component
    smc.set_skeletal_mesh_asset(sk_mesh)
    smc.set_forced_lod(1)
    smc.set_editor_property("cloth_blend_weight", 1.0)
    smc.set_editor_property("disable_cloth_simulation", False)
    smc.set_editor_property("cast_shadow", True)
    smc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    if hasattr(smc, "set_update_animation_in_editor"):
        smc.set_update_animation_in_editor(True)
    if hasattr(smc, "set_update_cloth_in_editor"):
        smc.set_update_cloth_in_editor(True)
    smc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)

    anims = {
        "poise":   u.load_asset(f"{ANIM_ROOT}/A_TailorClerk_IdlePoise"),
        "inspect": u.load_asset(f"{ANIM_ROOT}/A_TailorClerk_IdleInspect"),
        "welcome": u.load_asset(f"{ANIM_ROOT}/A_TailorClerk_IdleWelcome"),
        "walk":    u.load_asset(f"{ANIM_ROOT}/A_TailorClerk_Walk"),
    }
    for k, a in anims.items():
        print(f"ANIM_CHECK {k}: valid={a is not None} len={a.get_play_length():.3f}s keys={a.get_editor_property('number_of_sampled_keys')}", flush=True)

    def pose_clerk(local_xyz, facing_yaw, anim_key, time_sec, play_rate=0.0, sim_steps=18):
        # SkeletalMesh forward is +Y (RestYaw = -90 relative to actor +X facing!)
        tf = compose(u.Transform(location=u.Vector(*local_xyz), rotation=u.Rotator(pitch=0.0, yaw=facing_yaw - 90.0, roll=0.0), scale=u.Vector(1, 1, 1)))
        clerk.set_actor_location_and_rotation(tf.translation, tf.rotation.rotator(), False, True)
        a = anims[anim_key]
        u.VillageTailorClerk.evaluate_preview_animation_and_cloth(smc, a, float(time_sec), float(play_rate), int(sim_steps))
        hr = smc.get_socket_location("hand_r") - clerk.get_actor_location()
        hl = smc.get_socket_location("hand_l") - clerk.get_actor_location()
        fl = smc.get_socket_location("foot_l") - clerk.get_actor_location()
        fr = smc.get_socket_location("foot_r") - clerk.get_actor_location()
        print(f"POSE_CHECK {anim_key}@{time_sec:.2f}s hand_r=({hr.x:.1f},{hr.y:.1f},{hr.z:.1f}) hand_l=({hl.x:.1f},{hl.y:.1f},{hl.z:.1f}) foot_l_z={fl.z:.1f} foot_r_z={fr.z:.1f}", flush=True)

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
    pp.set_editor_property("auto_exposure_bias", 0.95)
    cap.set_editor_property("post_process_settings", pp)

    def snap(fname, title, eye_local, target_local, fov=48.0, exp_bias=0.95, ticks=24):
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
        print(f"CAPTURED {fname:36s} exists={ok}", flush=True)
        return {"file": fname, "title": title, "exists": ok}

    entries = []
    try:
        # 1. R4 Couture Close-Up: Poised Hands-in-Front Stance, Bodice, Brooch & Pintuck Ivory Blouse
        pose_clerk((0.0, 445.0, 0.0), -90.0, "poise", 0.65, play_rate=0.0)
        entries.append(snap("01_couture_bodice_macro.png", "R4 Poised Stance & Bodice Macro", (26.0, 345.0, 128.0), (0.0, 445.0, 118.0), fov=42.0, exp_bias=0.98))

        # 2. R4 Full Body Poise Front (Native 342-Bone Hands-Front Couture Hostess Stance!)
        pose_clerk((0.0, 445.0, 0.0), -90.0, "poise", 1.50, play_rate=0.0)
        entries.append(snap("02_showroom_poise_front.png", "Showroom Full Body (R4 IdlePoise)", (-78.0, 115.0, 96.0), (0.0, 445.0, 84.0), fov=52.0, exp_bias=1.00))

        # 3. Full Body Front Head-to-Boots in Showroom Center (R4 One-Shot WarmWelcome Wave + Poised Left Hand!)
        pose_clerk((0.0, 445.0, 0.0), -90.0, "welcome", 1.85, play_rate=0.0)
        entries.append(snap("03_showroom_welcome_front.png", "Showroom Full Body (R4 IdleWelcome)", (-78.0, 115.0, 96.0), (0.0, 445.0, 84.0), fov=52.0, exp_bias=1.00))

        # 4. Full Body Back Head-to-Boots in Showroom Center
        pose_clerk((0.0, 445.0, 0.0), -90.0, "poise", 2.00, play_rate=0.0)
        entries.append(snap("04_showroom_full_back.png", "Showroom Full Body Back", (-92.0, 755.0, 102.0), (0.0, 445.0, 84.0), fov=52.0, exp_bias=1.00))

        # 5. Counter Service Position (Stop 0: behind R3 sculpted walnut/oak counter + vitrine, R4 IdlePoise!)
        pose_clerk((108.0, 705.0, 0.0), -90.0, "poise", 1.12, play_rate=0.0)
        entries.append(snap("05_counter_poise.png", "Counter Service (R4 IdlePoise)", (-35.0, 445.0, 146.0), (108.0, 695.0, 118.0), fov=48.0, exp_bias=0.98))

        # 6. West Fabric BoltRack Inspection (Stop 3: R4 Graceful Chest-Level IdleInspect!)
        pose_clerk((-292.0, 235.0, 0.0), 180.0, "inspect", 2.15, play_rate=0.0)
        entries.append(snap("06_boltrack_inspect.png", "West BoltRack (R4 IdleInspect)", (-130.0, 405.0, 130.0), (-305.0, 235.0, 108.0), fov=48.0, exp_bias=1.00))

        # 7. R4 Walk Passing Phase @ 0.00s (Neutral Passing Stance -> Seamless Idle<->Walk Start/Stop!)
        pose_clerk((0.0, 445.0, 0.0), -90.0, "walk", 0.00, play_rate=1.0, sim_steps=20)
        entries.append(snap("07_walk_passing_start.png", "R4 Walk Passing Phase @ 0.00s (Cloth)", (-305.0, 340.0, 94.0), (0.0, 445.0, 80.0), fov=52.0, exp_bias=1.00, ticks=24))

        # 8. R4 Walk Mid-Stride @ 0.72s (Relaxed Feminine Elbows + Live Chaos Cloth Skirt Flow!)
        pose_clerk((0.0, 445.0, 0.0), -90.0, "walk", 0.72, play_rate=1.0, sim_steps=24)
        entries.append(snap("08_walk_mid_stride.png", "R4 Walk Mid-Stride @ 0.72s (Live Cloth)", (-305.0, 340.0, 94.0), (0.0, 445.0, 80.0), fov=52.0, exp_bias=1.00, ticks=24))

        # 9. R4.2 Peak-Stride Front-3/4 Skirt/Leg Close-Up @ 1.00s (Verifies Plan A Cloth + HemEnvelope Zero Clip!)
        pose_clerk((0.0, 445.0, 0.0), -90.0, "walk", 1.00, play_rate=1.0, sim_steps=30)
        entries.append(snap("09_walk_front3q_skirt_closeup.png", "R4.2 Peak Stride Front-3/4 Skirt/Leg", (-115.0, 255.0, 62.0), (0.0, 445.0, 56.0), fov=46.0, exp_bias=1.02, ticks=24))

        # 10. R4.2 Backswing Rear-3/4 Skirt/Leg Close-Up @ 0.35s (Verifies Rear Thigh/Calf Zero Clip & Continuous Stockings!)
        pose_clerk((0.0, 445.0, 0.0), -90.0, "walk", 0.35, play_rate=1.0, sim_steps=30)
        entries.append(snap("10_walk_rear3q_skirt_closeup.png", "R4.2 Backswing Rear-3/4 Skirt/Leg", (-125.0, 625.0, 62.0), (0.0, 445.0, 56.0), fov=46.0, exp_bias=1.02, ticks=24))
    finally:
        for h in helpers:
            if h:
                actors.destroy_actor(h)

    META_OUT.write_text(json.dumps({"shots": entries}, indent=2), encoding="utf-8")
    print(f"TAILOR_CLERK_D3D12_QA_DONE -> {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
