"""Read-only D3D12 offscreen SceneCapture2D QA capture for HillsVillageMagicShop R5.

Captures 8 exact verification views (WITHOUT saving or modifying L_AbandonedVillage.umap!):
  01_ruined_exterior_entry.png   — Ruined state exterior: logpile/stump gone, front ruined wall still standing
  02_repaired_exterior_entry.png — Repaired state exterior: front ruined wall DEMOLISHED, clear open doorway!
  03_1f_entry_and_counter.png    — 1F interior from doorway: realistic muted palette, aged walnut & burgundy, clear walkway
  04_1f_stairway_unblocked.png   — 1F East gallery & Stair Flight 1: 2nd rack removed, completely open approach up stairs
  05_1f_staff_rack_closeup.png   — 1F Staff Rack straight-on: 6/6 complete modular staves, zero missing middle, zero wall clip
  06_1f_bookcase_aged_books.png  — 1F Bookcase close-up: aged weathered antique leather books, low-contrast realism
  07_2f_archmage_office.png      — 2F Archmage office: muted slate carpet, aged green-slate blotter, antique bronze
  08_2f_astrolabe_observatory.png— 2F Astrolabe & observatory view
"""
import json
import math
from pathlib import Path
import unreal as u

MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R5")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def set_shop_state(site, all_actors, repaired: bool):
    """Mirror HillsVillageShopSite::Apply in editor memory ONLY (never saved!)."""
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
            if repaired and isinstance(lamp, u.PointLightComponent):
                u.VillageInteriorLighting.configure(lamp, 1.0)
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

    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0", "r.ForceLOD 0"):
        u.SystemLibrary.execute_console_command(world, cmd)
    actors = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    all_actors = list(actors.get_all_level_actors())
    site = next(a for a in all_actors if "VillageMagicShop.Site" in map(str, a.tags))
    site_tf = site.get_actor_transform()

    # Balanced afternoon Normandy daylight + DaylightAmbientCubemap SkyLight (exterior shots 01-02 ONLY, off inside!)
    helpers = []
    sun = next((a for a in all_actors if isinstance(a, u.DirectionalLight)), None)
    if sun is None:
        sun = actors.spawn_actor_from_class(u.DirectionalLight, site_tf.translation + u.Vector(0, 0, 2800.0), u.Rotator(pitch=-38.0, yaw=128.0, roll=0.0), transient=True)
        helpers.append(sun)
    else:
        sun.set_actor_rotation(u.Rotator(pitch=-38.0, yaw=128.0, roll=0.0), False)
    lc = sun.get_component_by_class(u.DirectionalLightComponent)
    if lc:
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_intensity(4.2)
        lc.set_light_color(u.LinearColor(1.0, 0.96, 0.88, 1.0))

    sky_fill = actors.spawn_actor_from_class(u.SkyLight, site_tf.translation + u.Vector(0, 0, 3000.0), u.Rotator(), transient=True)
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(1.4)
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
    cap.set_editor_property("primitive_render_mode", u.SceneCapturePrimitiveRenderMode.PRM_RENDER_SCENE_PRIMITIVES)

    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cap.set_editor_property("post_process_settings", pp)

    def to_world(local_xyz):
        return u.MathLibrary.transform_location(site_tf, u.Vector(*local_xyz))

    scratch_pkg = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/ReviewScratch_R5Tmp"

    def snap(fname, eye_local, target_local, fov=68.0, exp_bias=0.55):
        pp_s = cap.get_editor_property("post_process_settings")
        pp_s.set_editor_property("auto_exposure_bias", float(exp_bias))
        cap.set_editor_property("post_process_settings", pp_s)
        e = to_world(eye_local)
        t = to_world(target_local)
        rot = u.MathLibrary.find_look_at_rotation(e, t)
        cap_actor.set_actor_location_and_rotation(e, rot, False, True)
        cap.fov_angle = fov
        for _ in range(6):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        raw = OUT_DIR / fname
        if not raw.exists():
            alt = OUT_DIR / (Path(fname).stem + ".hdr")
            if alt.exists():
                raw = alt
        print(f"CAPTURED {fname} exists={raw.exists()}")

    try:
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [site], scratch_pkg, to_world((0, 260, 220)), 64)

        # 1. Ruined Exterior Entry (logpile gone, front ruined stone wall still present!)
        set_shop_state(site, all_actors, False)
        snap("01_ruined_exterior_entry.png", (-220, -460, 210), (40, -140, 80), 66.0, 0.75)

        # Switch to Repaired State in memory
        set_shop_state(site, all_actors, True)

        # 2. Repaired Exterior Entry (front ruined stone wall DEMOLISHED, clean doorway!)
        snap("02_repaired_exterior_entry.png", (-220, -460, 210), (40, -140, 80), 66.0, 0.75)

        # True interior exposure (use_inverse_squared_falloff=True Lumens, subtle ambient bounce matching Gunshop R4!)
        if lc:
            lc.set_intensity(0.6)
        sky_fill.light_component.set_intensity(0.45)

        # 3. 1F Entry & Counter (check low-contrast muted palette, floor, runner, counter)
        snap("03_1f_entry_and_counter.png", (0, 65, 168), (-40, 560, 120), 74.0, 1.15)

        # 4. 1F Stairway Unblocked (exact angle matching user Screenshot 2!)
        snap("04_1f_stairway_unblocked.png", (85, 345, 158), (335, 565, 130), 70.0, 1.15)

        # 5. 1F Staff Rack Closeup (exact angle matching user Screenshot 3!)
        snap("05_1f_staff_rack_closeup.png", (195, 210, 162), (383, 210, 150), 58.0, 1.15)

        # 6. 1F Bookcase Aged Books Closeup (verify weathered low-contrast antique books!)
        snap("06_1f_bookcase_aged_books.png", (-225, 220, 152), (-383, 200, 135), 55.0, 1.15)

        # 7. 2F Archmage Executive Office (muted slate carpet, desk blotter, antique bronze)
        snap("07_2f_archmage_office.png", (45, 225, 535), (-185, 495, 460), 72.0, 1.15)

        # 8. 2F Astrolabe & Observatory
        snap("08_2f_astrolabe_observatory.png", (-40, 580, 535), (235, 265, 485), 68.0, 1.15)

        # 9. R6 Threshold, Steps & Double-Door Jamb Closeup (spawn temporary in-memory doors at exact VillageHouseDoors Pose!)
        for sm_p, lx, lyaw in (
            ("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Architecture/SM_MagicShop_DoorLeaf_L", -84.5, 55.0),
            ("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Architecture/SM_MagicShop_DoorLeaf_R",  84.5, 90.0),
        ):
            sm_d = u.load_asset(sm_p)
            if sm_d:
                dtf = u.MathLibrary.compose_transforms(
                    u.Transform(location=u.Vector(lx, 12.0, 0.0), rotation=u.Rotator(roll=0.0, pitch=0.0, yaw=lyaw)),
                    site_tf,
                )
                da = actors.spawn_actor_from_class(u.StaticMeshActor, dtf.translation, dtf.rotation.rotator(), transient=True)
                da.static_mesh_component.set_static_mesh(sm_d)
                helpers.append(da)
        if lc:
            lc.set_intensity(2.8)
        sky_fill.light_component.set_intensity(0.9)
        snap("09_threshold_door_closeup.png", (-68, -115, 74), (15, 36, 10), 58.0, 0.85)

        # 10. R6 Window Frame & Casement Closeup (1F BayW exterior + 1F W1S interior)
        snap("10_window_bay_ext_closeup.png", (-245, -185, 180), (-265, 10, 155), 54.0, 0.85)

        if lc:
            lc.set_intensity(0.6)
        sky_fill.light_component.set_intensity(0.45)
        snap("11_window_w1s_int_closeup.png", (-225, 650, 180), (-418, 674, 168), 54.0, 1.15)

        # 12. R6 2K Aged Herringbone Parquet Floor Grazing-Light Detail Closeup
        snap("12_floor_parquet_closeup.png", (-140, 160, 62), (25, 320, 0), 50.0, 1.25)
    finally:
        for h in reversed(helpers):
            if h:
                actors.destroy_actor(h)
        if u.EditorAssetLibrary.does_asset_exist(scratch_pkg):
            u.EditorAssetLibrary.delete_asset(scratch_pkg)

    shots = [
        "01_ruined_exterior_entry.png", "02_repaired_exterior_entry.png",
        "03_1f_entry_and_counter.png",  "04_1f_stairway_unblocked.png",
        "05_1f_staff_rack_closeup.png", "06_1f_bookcase_aged_books.png",
        "07_2f_archmage_office.png",    "08_2f_astrolabe_observatory.png",
    ]
    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(shots, indent=2), encoding="utf-8")
    print(f"CAPTURE_R5_DONE count={len(shots)} dir={OUT_DIR}")


if __name__ == "__main__":
    main()
