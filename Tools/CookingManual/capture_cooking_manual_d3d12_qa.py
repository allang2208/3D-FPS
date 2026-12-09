"""Headless UE 5.8 D3D12 Multi-View Visual QA for the 3D Cooking Manual («主厨手记»).

Captures 5 real D3D12 renders + 1 stitched 4-view contact sheet to:
  F:/FPSGAMEData/ArtReviews/CookingManual20261208/D3D12_QA/
    1. 01_closed_cover_hero.png            — Front cover 2K leather, 24K gold-leaf crest & title, bronze corners & clasp
    2. 02_closed_spine_clasp_macro.png     — Low 3/4 macro of raised leather spine ribs, deckled edges & silk tails
    3. 03_open_book_and_bookmarks_hero.png — Open binding, bronze corner caps, Bordeaux/Olive silk ribbons & open pages
    4. 04_bookmarks_clasp_macro.png        — Extreme close-up of woven herringbone silk embroidery + hammered bronze clasp
    5. 05_tabletop_chef_pov_with_manual.png — Exact Chef POV on SM_CookingWorkbench_V2_CleanStage verifying tabletop fit!

NEVER modifies or saves any map or asset.
"""
from __future__ import annotations

import math
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/CookingManual20261208/D3D12_QA")
OUT_DIR.mkdir(parents=True, exist_ok=True)
MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
CM  = "/Game/Building/CookingManual20261208"
CW  = "/Game/Building/CookingWorkbench20261207"
PREVIEW_SPREAD_PNG = Path(r"F:/FPSGAMEData/ArtReviews/CookingManual20261208/preview_tomato_eggs_spread_flat.png")


def set_tavern_state(site, repaired: bool):
    for comp in site.get_components_by_class(u.StaticMeshComponent):
        tags = set(map(str, comp.component_tags))
        is_ruin = "VillageTavern.Ruined" in tags
        is_rep = "VillageTavern.Repaired" in tags
        if not is_ruin and not is_rep:
            continue
        show = (is_ruin != repaired)
        comp.set_visibility(show)
        comp.set_hidden_in_game(not show)


def main():
    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    for cmd in (
        "r.Nanite 1", "r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1",
        "r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.ForceLOD 0",
    ):
        u.SystemLibrary.execute_console_command(world, cmd)

    actors = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    all_actors = list(actors.get_all_level_actors())
    site = next(a for a in all_actors if "VillageTavern.Site" in map(str, a.tags))
    set_tavern_state(site, True)
    site_tf = site.get_actor_transform()

    bench_tf = u.MathLibrary.compose_transforms(
        u.Transform(u.Vector(561.0, 455.0, -2.0), u.Rotator(pitch=0.0, yaw=-90.0, roll=0.0), u.Vector(1, 1, 1)),
        site_tf,
    )

    def b_world(xyz):
        return u.MathLibrary.transform_location(bench_tf, u.Vector(*xyz))

    def b_tf(xyz, pyr=(0.0, 0.0, 0.0), scl=1.0):
        return u.MathLibrary.compose_transforms(
            u.Transform(
                u.Vector(*xyz),
                u.Rotator(pitch=float(pyr[0]), yaw=float(pyr[1]), roll=float(pyr[2])),
                u.Vector(scl, scl, scl) if isinstance(scl, (int, float)) else u.Vector(*scl),
            ),
            bench_tf,
        )

    helpers = []
    # Studio stage cleanly high above the map so zero world geometry interferes with macro book shots!
    STUDIO = u.Vector(0.0, 0.0, 12000.0)

    sky = actors.spawn_actor_from_class(u.SkyLight, STUDIO + u.Vector(0, 0, 500), u.Rotator(), transient=True)
    sky.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky.light_component.set_editor_property("cubemap", u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment"))
    sky.light_component.set_intensity(0.95)
    helpers.append(sky)

    def add_studio_pt(rel_xyz, intensity, radius, col=(1.0, 0.93, 0.82)):
        pl = actors.spawn_actor_from_class(u.PointLight, STUDIO + u.Vector(*rel_xyz), u.Rotator(), transient=True)
        plc = pl.point_light_component
        plc.set_mobility(u.ComponentMobility.MOVABLE)
        plc.set_editor_property("use_inverse_squared_falloff", False)
        plc.set_intensity_units(u.LightUnits.UNITLESS)
        plc.set_light_falloff_exponent(4.5)
        plc.set_attenuation_radius(radius)
        plc.set_intensity(intensity)
        plc.set_light_color(u.LinearColor(*col, 1.0))
        plc.set_cast_shadows(False)
        helpers.append(pl)
        return pl

    # Warm museum key + opposite cool-warm rim light to showcase 24K gold leaf, bronze dimples & silk weave!
    add_studio_pt((-24.0, -34.0, 58.0), 4.6, 260.0, (1.0, 0.94, 0.83))
    add_studio_pt((32.0,  26.0,  42.0), 2.4, 240.0, (0.86, 0.92, 1.0))
    add_studio_pt((0.0,  -45.0,  20.0), 1.4, 180.0, (1.0, 0.88, 0.72))

    # Dark display plinth beneath studio books
    plinth = actors.spawn_actor_from_class(u.StaticMeshActor, STUDIO + u.Vector(0, 0, -2.5), u.Rotator(), transient=True)
    plinth.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    plinth.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
    plinth.set_actor_scale3d(u.Vector(1.4, 1.2, 0.05))
    oak_mat = u.load_asset(f"{CM}/Materials/M_CookingManual_LeatherBinding")
    if oak_mat:
        plinth.static_mesh_component.set_material(0, oak_mat)
    helpers.append(plinth)

    # Spawn Studio Closed Book + Open Binding + Bookmarks + Mock Open Parchment Sheet
    closed_a = actors.spawn_actor_from_class(u.StaticMeshActor, STUDIO, u.Rotator(pitch=0, yaw=180, roll=0), transient=True)
    closed_a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    closed_a.static_mesh_component.set_static_mesh(u.load_asset(f"{CM}/Meshes/SM_CookingManual_Closed"))
    helpers.append(closed_a)

    open_a = actors.spawn_actor_from_class(u.StaticMeshActor, STUDIO, u.Rotator(), transient=True)
    open_a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    open_a.static_mesh_component.set_static_mesh(u.load_asset(f"{CM}/Meshes/SM_CookingManual_Binding"))
    helpers.append(open_a)

    bm_a = actors.spawn_actor_from_class(u.StaticMeshActor, STUDIO, u.Rotator(), transient=True)
    bm_a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    bm_a.static_mesh_component.set_static_mesh(u.load_asset(f"{CM}/Meshes/SM_CookingManual_Bookmarks"))
    helpers.append(bm_a)

    # Load full rendered Tomato & Eggs preview spread so Shot 3 showcases real handwritten calligraphy inside 3D binding!
    spread_tex = None
    if PREVIEW_SPREAD_PNG.exists():
        spread_tex = u.RenderingLibrary.import_file_as_texture2d(world, str(PREVIEW_SPREAD_PNG))

    # Open spread display half-planes sitting right at LeafHeight = 3.06 cm inside open binding (exact 22.9 cm page height!)
    paper_mat = u.load_asset(f"{CM}/Materials/M_CookingManual_Paper")
    spread_a = actors.spawn_actor_from_class(u.StaticMeshActor, STUDIO + u.Vector(-7.42, 0, 3.06), u.Rotator(pitch=0, yaw=0, roll=0), transient=True)
    spread_a.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    spread_a.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Plane"))
    spread_a.set_actor_scale3d(u.Vector(0.146, 0.220, 1.0))
    if paper_mat:
        mid = u.MaterialLibrary.create_dynamic_material_instance(world, paper_mat)
        mid.set_vector_parameter_value("PageOffset", u.LinearColor(0.0, 0.0, 0.0, 1.0))
        if spread_tex:
            mid.set_texture_parameter_value("PageTexture", spread_tex)
        spread_a.static_mesh_component.set_material(0, mid)
    helpers.append(spread_a)

    spread_r = actors.spawn_actor_from_class(u.StaticMeshActor, STUDIO + u.Vector(7.42, 0, 3.06), u.Rotator(), transient=True)
    spread_r.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    spread_r.static_mesh_component.set_static_mesh(u.load_asset("/Engine/BasicShapes/Plane"))
    spread_r.set_actor_scale3d(u.Vector(0.146, 0.220, 1.0))
    if paper_mat:
        mid_r = u.MaterialLibrary.create_dynamic_material_instance(world, paper_mat)
        mid_r.set_vector_parameter_value("PageOffset", u.LinearColor(0.5, 0.0, 0.0, 1.0))
        if spread_tex:
            mid_r.set_texture_parameter_value("PageTexture", spread_tex)
        spread_r.static_mesh_component.set_material(0, mid_r)
    helpers.append(spread_r)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 960, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_a = actors.spawn_actor_from_class(u.SceneCapture2D, STUDIO, u.Rotator(), transient=True)
    helpers.append(cap_a)
    cap_a.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap_a.capture_component2d
    cc.texture_target = rt
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.set_editor_property("always_persist_rendering_state", True)
    cc.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_RENDER_SCENE_PRIMITIVES)
    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.45)
    pp.set_editor_property("override_bloom_intensity", True)
    pp.set_editor_property("bloom_intensity", 0.08)
    cc.set_editor_property("post_process_settings", pp)

    def shoot(eye: u.Vector, aim: u.Vector, fov: float, filename: str, exposure_bias: float = 0.45, target_rt=None, use_histogram: bool = False):
        active_rt = target_rt or rt
        cc.texture_target = active_rt
        cc.fov_angle = float(fov)
        pp2 = cc.get_editor_property("post_process_settings")
        if use_histogram:
            pp2.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_HISTOGRAM)
            pp2.set_editor_property("override_auto_exposure_min_brightness", True)
            pp2.set_editor_property("auto_exposure_min_brightness", 0.06)
            pp2.set_editor_property("override_auto_exposure_max_brightness", True)
            pp2.set_editor_property("auto_exposure_max_brightness", 1.80)
            pp2.set_editor_property("override_auto_exposure_speed_up", True)
            pp2.set_editor_property("auto_exposure_speed_up", 20.0)
            pp2.set_editor_property("override_auto_exposure_speed_down", True)
            pp2.set_editor_property("auto_exposure_speed_down", 20.0)
        else:
            pp2.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
            pp2.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
            pp2.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
        pp2.set_editor_property("auto_exposure_bias", float(exposure_bias))
        cc.set_editor_property("post_process_settings", pp2)
        rot = u.MathLibrary.find_look_at_rotation(eye, aim)
        cap_a.set_actor_location_and_rotation(eye, rot, False, True)
        u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 24)
        u.RenderingLibrary.export_render_target(world, active_rt, str(OUT_DIR), filename)
        u.log(f"COOKING_MANUAL_SHOT: {filename}")

    # Shot 1 & 2: Closed Book Hero & Low Spine/Clasp/Ribbon Macro
    closed_a.set_actor_hidden_in_game(False)
    closed_a.static_mesh_component.set_visibility(True)
    for a in (open_a, bm_a, spread_a, spread_r):
        a.static_mesh_component.set_visibility(False)

    # Note: closed_a rotated Yaw=180 -> Front cover text upright looking from -Y toward +Y!
    shoot(STUDIO + u.Vector(-3.0, -24.0, 38.0), STUDIO + u.Vector(0.0, -0.8, 2.5), 42.0, "01_closed_cover_hero.png", 0.35)
    shoot(STUDIO + u.Vector(22.0, -23.0, 15.0), STUDIO + u.Vector(0.5, -1.5, 2.2), 38.0, "02_closed_spine_clasp_macro.png", 0.40)

    # Shot 3 & 4: Open Book Hero & Extreme Macro of Silk Bookmarks + Hammered Bronze Clasps + Corner Caps!
    closed_a.static_mesh_component.set_visibility(False)
    for a in (open_a, bm_a, spread_a, spread_r):
        a.static_mesh_component.set_visibility(True)

    # Exact reader-aligned camera (looking from +Y slightly angled toward book so bookmarks at UE -Y sit at TOP!)
    shoot(STUDIO + u.Vector(0.0, 14.0, 48.0), STUDIO + u.Vector(0.0, -0.5, 1.5), 42.0, "03_open_book_and_bookmarks_hero.png", 0.35)
    # Extreme close-up of Left Bordeaux「目录」silk ribbon + forged bronze clasp + corner guard!
    shoot(STUDIO + u.Vector(-11.5, -6.0, 11.5), STUDIO + u.Vector(-13.2, -12.6, 0.55), 34.0, "04_bookmarks_clasp_macro.png", 0.45)

    # Shot 5: Real In-Tavern Chef POV with SM_CookingManual_Closed on the Cooking Workbench!
    for a in all_actors:
        if "CookingStation" in a.get_class().get_name():
            a.set_actor_hidden_in_game(True)
            for sc in a.get_components_by_class(u.StaticMeshComponent):
                sc.set_visibility(False)

    def add_tav_pt(xyz, inten, rad, col=(1.0, 0.88, 0.72)):
        pl = actors.spawn_actor_from_class(u.PointLight, b_world(xyz), u.Rotator(), transient=True)
        plc = pl.point_light_component
        plc.set_mobility(u.ComponentMobility.MOVABLE)
        plc.set_editor_property("use_inverse_squared_falloff", False)
        plc.set_intensity_units(u.LightUnits.UNITLESS)
        plc.set_light_falloff_exponent(7.0)
        plc.set_attenuation_radius(rad)
        plc.set_intensity(inten)
        plc.set_light_color(u.LinearColor(*col, 1.0))
        plc.set_cast_shadows(False)
        helpers.append(pl)

    add_tav_pt((0, -90, 210), 4.4, 580.0, (1.0, 0.89, 0.74))
    add_tav_pt((-50, -35, 138), 1.8, 220.0, (1.0, 0.92, 0.78))

    def spawn_b(path, loc, pyr=(0.0, 0.0, 0.0), scl=1.0, seat=False):
        sm = u.load_asset(path)
        a = actors.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(), transient=True)
        helpers.append(a)
        smc = a.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(sm)
        adj = list(loc)
        if seat:
            bb = sm.get_bounding_box()
            sv = scl if isinstance(scl, (int, float)) else scl[2]
            adj[0] -= (bb.min.x + bb.max.x) * 0.5 * sv
            adj[1] -= (bb.min.y + bb.max.y) * 0.5 * sv
            adj[2] -= bb.min.z * sv
        a.set_actor_transform(b_tf(tuple(adj), pyr, scl), False, True)
        return a

    P = f"{CW}/Props/"
    spawn_b(f"{CW}/Meshes/SM_CookingWorkbench_V2_CleanStage", (0, 0, 0))
    spawn_b(P + "SM_CookingWok", (58.0, -18.5, 91.35), (0, 34.0, 0))
    spawn_b(P + "SM_CookingSpatula", (56.5, -16.3, 92.9), (0, -38.0, 0))
    spawn_b(P + "SM_CookingHeatDialBase", (56.0, -40.7, 91.05))
    spawn_b(P + "SM_CookingHeatLever", (56.0, -40.7, 91.05), (0, -120.0, 0))
    spawn_b(P + "SM_CookingPlate", (-6.0, -25.0, 90.08))
    spawn_b(P + "SM_CookingKnife", (-58.0, 10.5, 94.65), (0, 5.0, 90.0))
    spawn_b(P + "SM_Seasoning_Salt", (7.0, 10.5, 90.08), (0, -18.0, 0), 0.92, seat=True)
    spawn_b(P + "SM_Seasoning_Oil", (-17.0, 11.5, 90.08), (0, 14.0, 0), 0.92, seat=True)
    spawn_b("/Game/Items/CropHarvest20261111/Meshes/SM_Harvest_Tomato", (-72.0, -8.5, 94.30), (0, 10.0, 0), 1.05, seat=True)
    spawn_b("/Game/Items/WildlifeLoot20261207/Meshes/SM_RawMeatChunk", (-47.0, -8.5, 94.30), (0, -12.0, 0), 0.85, seat=True)
    # EXACT CookingTabletop::ManualPos / ManualRot / ManualScale!
    spawn_b(f"{CM}/Meshes/SM_CookingManual_Closed", (-53.5, -34.2, 90.06), (0.0, 156.0, 0.0), 0.73)

    # Exact CookingTabletop::Eye(16, -162, 174), Aim(13, -14, 95), FOV 63!
    rt_wide = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    shoot(b_world((16.0, -162.0, 174.0)), b_world((13.0, -14.0, 95.0)), 63.0, "05_tabletop_chef_pov_with_manual.png", 0.72, target_rt=rt_wide, use_histogram=True)

    # Clean up transient actors
    for h in helpers:
        if h and u.SystemLibrary.is_valid(h):
            h.destroy_actor()

    u.log("COOKING_MANUAL_D3D12_QA_DONE " + str(OUT_DIR))


if __name__ == "__main__":
    main()
