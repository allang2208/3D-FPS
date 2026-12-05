"""Read-only 12-view UE 5.8 D3D12 Offscreen Visual, v3.1 Material Macro & LOD1 QA for Village Tailor Shop R2.

NEVER saves or modifies L_AbandonedVillage.umap.
Includes a transient visual preview of:
  - Functional SW Tailoring Workbench (SM_TailoringWorkbench at (-268, 756, 0), yaw 180)
  - Double Glass Entry Doors (SM_TailorShop_DoorLeaf_L/R)
  - Live Tailor Shop Clerk NPC (SK_VillageTailorClerk in IdlePoise at Stop 0 (108, 705, 0), facing -90 deg!)
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageTailorShop/R3_CoutureAtelier/D3D12_Shots")
META_OUT = Path("F:/FPSGAMEData/ArtReviews/HillsVillageTailorShop/R3_CoutureAtelier/d3d12_qa_meta.json")
OUT_DIR.mkdir(parents=True, exist_ok=True)

WORKBENCH_MESH = "/Game/Building/TailoringWorkbench20261204/Meshes/SM_TailoringWorkbench"
DOOR_L_MESH = "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Architecture/SM_TailorShop_DoorLeaf_L"
DOOR_R_MESH = "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Architecture/SM_TailorShop_DoorLeaf_R"
CLERK_SK = "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/SK_VillageTailorClerk"
CLERK_IDLE = "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Clerk/Animations/A_TailorClerk_IdlePoise"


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

    helpers = []

    def to_world(local_xyz):
        return u.MathLibrary.transform_location(site_tf, u.Vector(*local_xyz))

    def compose(local_tf):
        return u.MathLibrary.compose_transforms(local_tf, site_tf)

    def spawn_preview_sm(mesh_path, local_loc, local_yaw):
        tf = compose(u.Transform(location=u.Vector(*local_loc), rotation=u.Rotator(pitch=0.0, yaw=local_yaw, roll=0.0), scale=u.Vector(1, 1, 1)))
        a = actors.spawn_actor_from_class(u.StaticMeshActor, tf.translation, tf.rotation.rotator(), transient=True)
        a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
        a.static_mesh_component.set_static_mesh(u.load_asset(mesh_path))
        helpers.append(a)
        return a

    wb_prev = spawn_preview_sm(WORKBENCH_MESH, (-268.0, 756.0, 0.0), 180.0)
    dl_prev = spawn_preview_sm(DOOR_L_MESH, ( 84.5, 12.0, 0.0),  30.0)
    dr_prev = spawn_preview_sm(DOOR_R_MESH, (-84.5, 12.0, 0.0), 150.0)

    # Spawn transient preview of AVillageTailorClerk (SK_VillageTailorClerk) at Stop 0 (108, 705, 0) facing customers (-Y)!
    clerk_prev = None
    sk_asset = u.load_asset(CLERK_SK)
    if sk_asset:
        # Stop 0 facing -90 deg in shop space; skeletal mesh RestYaw = -90 deg -> total local yaw = 180 deg facing -Y!
        ctf = compose(u.Transform(location=u.Vector(108.0, 705.0, 0.0), rotation=u.Rotator(pitch=0.0, yaw=180.0, roll=0.0), scale=u.Vector(1, 1, 1)))
        clerk_prev = actors.spawn_actor_from_class(u.SkeletalMeshActor, ctf.translation, ctf.rotation.rotator(), transient=True)
        smc = clerk_prev.skeletal_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_skinned_asset_and_update(sk_asset, True)
        anim = u.load_asset(CLERK_IDLE)
        if anim:
            smc.override_animation_data(anim, True, True, 0.25, 0.0)
        helpers.append(clerk_prev)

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

    bounce_sun = actors.spawn_actor_from_class(
        u.DirectionalLight, site_tf.translation + u.Vector(0, 0, 2600.0), u.Rotator(pitch=-42.0, yaw=65.0, roll=0.0), transient=True
    )
    helpers.append(bounce_sun)
    blc = bounce_sun.get_component_by_class(u.DirectionalLightComponent)
    if blc:
        blc.set_mobility(u.ComponentMobility.MOVABLE)
        blc.set_intensity(0.85)
        blc.set_light_color(u.LinearColor(0.76, 0.86, 1.0, 1.0))
        blc.set_cast_shadows(False)

    sky_fill = actors.spawn_actor_from_class(u.SkyLight, site_tf.translation + u.Vector(0, 0, 3000.0), u.Rotator(), transient=True)
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("real_time_capture", False)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(1.25)
    sky_fill.light_component.recapture_sky()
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
    pp.set_editor_property("auto_exposure_bias", 0.72)
    cap.set_editor_property("post_process_settings", pp)

    def snap(fname, title, eye_local, target_local, fov=58.0, exp_bias=0.72, ticks=24):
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
        print(f"CAPTURED {fname:42s} exists={ok}", flush=True)
        return {"file": fname, "title": title}

    entries = []
    try:
        # ==================== 1. REPAIRED EXTERIOR DAY & STOREFRONT WINDOWS (1:1 BARD & CLARET GOWN!) ====================
        set_shop_state(site, all_actors, True)
        entries.append(snap("01_ext_day_front_herbalist.png", "01 Exterior Day 3/4 (Herbalist Scale)", (-780.0, -980.0, 390.0), (0.0, 260.0, 360.0), fov=52.0, exp_bias=0.65))
        entries.append(snap("03_storefront_windows_pair.png", "03 Storefront Windows: 1:1 Bard & Claret Couture", (-25.0, -490.0, 165.0), (0.0, 55.0, 148.0), fov=66.0, exp_bias=0.74))
        entries.append(snap("11_storefront_window_east_macro.png", "11 East Window Macro: 1:1 Claret Couture Gown", (255.0, -210.0, 152.0), (265.0, 62.0, 148.0), fov=48.0, exp_bias=0.76))

        # ==================== 2. 1F SHOWROOM, SCULPTED FIXTURES & 1:1 NPC RACK ====================
        dl_prev.set_actor_hidden_in_game(True)
        dr_prev.set_actor_hidden_in_game(True)
        entries.append(snap("04_1f_entry_v31_floor_salon.png", "04 1F Entry: Walnut Cabinetry, Floor & Clerk", (0.0, 12.0, 168.0), (15.0, 520.0, 114.0), fov=68.0, exp_bias=0.86))
        entries.append(snap("05_macro_boltrack_drapery.png", "05 Macro: Sculpted BoltRack Swags & Wainscot", (-145.0, 355.0, 142.0), (-380.0, 225.0, 128.0), fov=58.0, exp_bias=0.88))
        entries.append(snap("06_macro_counter_vitrine_brass.png", "06 Macro: Oak Counter, Sculpted Vitrine & Clerk", (-18.0, 425.0, 146.0), (96.0, 622.0, 116.0), fov=54.0, exp_bias=0.86))
        entries.append(snap("07_macro_garment_rack_1to1_npc.png", "07 Macro: Widened Rack & 4x 1:1 NPC Outfits", (105.0, 255.0, 150.0), (380.0, 240.0, 128.0), fov=60.0, exp_bias=0.88))
        entries.append(snap("08_1f_workbench_stone_alcove.png", "08 1F Workbench Stone Alcove & Tariff Board", (85.0, 340.0, 176.0), (-280.0, 690.0, 125.0), fov=66.0, exp_bias=0.86))

        # ==================== 3. 2F VELVET FITTING ALCOVE, SAPPHIRE GOWN & ATELIER ====================
        entries.append(snap("09_2f_fitting_alcove_salon.png", "09 2F Pleated Velvet Alcove, Stool & Mirror", (215.0, 420.0, 538.0), (-260.0, 540.0, 476.0), fov=66.0, exp_bias=0.84))
        entries.append(snap("10_2f_salon_gown_drafting.png", "10 2F 1:1 Sapphire Gown, Drafting Desk & Form", (-175.0, 490.0, 538.0), (225.0, 175.0, 468.0), fov=66.0, exp_bias=0.84))

        # ==================== 4. LOD1 STRESS CHECK ====================
        u.SystemLibrary.execute_console_command(world, "r.ForceLOD 1")
        entries.append(snap("12_1f_forcelod1_stress.png", "12 ForceLOD 1 Seam/Z-Fight Stress Check", (0.0, 65.0, 168.0), (20.0, 560.0, 124.0), fov=68.0, exp_bias=0.84))
        u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")

        # ==================== 5. NIGHTTIME EXTERIOR WARM SPILL ====================
        dl_prev.set_actor_hidden_in_game(False)
        dr_prev.set_actor_hidden_in_game(False)
        if lc:
            lc.set_intensity(0.14)
            lc.set_light_color(u.LinearColor(0.38, 0.50, 0.78, 1.0))
        if blc:
            blc.set_intensity(0.06)
        sky_fill.light_component.set_intensity(0.18)
        entries.append(snap("02_ext_night_front.png", "02 Exterior Night Warm Windows & Lantern Spill", (-680.0, -880.0, 310.0), (0.0, 180.0, 250.0), fov=52.0, exp_bias=0.62))
    finally:
        for h in helpers:
            if h and u.SystemLibrary.is_valid(h):
                actors.destroy_actor(h)

    META_OUT.write_text(json.dumps({"shots": entries}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"TAILORSHOP_R2_QA_DONE count={len(entries)} out={OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
