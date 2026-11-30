"""Read-only D3D12 offscreen SceneCapture2D QA capture for HillsVillageMagicShop R7 & SK_ElfMage collar fix.

NEVER saves or modifies L_AbandonedVillage.umap. Spawns transient SK_ElfMage at exact
AVillageElfMage::GetStandingTransform() (82, 106, 370, actor yaw +100 -> mesh yaw +10)
and captures 6 targeted proof shots:
  01_2f_from_stairs_to_desk.png   — View from top of stairs looking straight at reception salon & North-wall desk/Archmage
  02_2f_wide_se_overview.png      — Elevated 3/4 wide view proving Astrolabe deleted, open space, centered carpet & chandeliers
  03_2f_archmage_desk_34.png      — Front-left 3/4 view of Archmage behind Executive Desk, Throne Chair, blotter & books
  04_elfmage_collar_fps_angle.png — Exact user-screenshot elevated 1P angle close-up on SK_ElfMage neck/collar/clasp/shoulders
  05_elfmage_collar_left_angle.png— Mirrored elevated close-up on opposite side of collar & shoulder brooch
  06_elfmage_collar_back_angle.png— Rear elevated close-up verifying nape, standing collar & smooth double mantle back
"""
import json
from pathlib import Path
import unreal as u

MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R7_2FLayout")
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

    helpers = []
    sun = next((a for a in all_actors if isinstance(a, u.DirectionalLight)), None)
    if sun is None:
        sun = actors.spawn_actor_from_class(
            u.DirectionalLight,
            site_tf.translation + u.Vector(0, 0, 2800.0),
            u.Rotator(pitch=-38.0, yaw=128.0, roll=0.0),
            transient=True,
        )
        helpers.append(sun)
    else:
        sun.set_actor_rotation(u.Rotator(pitch=-38.0, yaw=128.0, roll=0.0), False)
    lc = sun.get_component_by_class(u.DirectionalLightComponent)
    if lc:
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_intensity(1.2)
        lc.set_light_color(u.LinearColor(1.0, 0.96, 0.88, 1.0))

    sky_fill = actors.spawn_actor_from_class(u.SkyLight, site_tf.translation + u.Vector(0, 0, 3000.0), u.Rotator(), transient=True)
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(0.65)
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
    pp.set_editor_property("auto_exposure_bias", 1.15)
    cap.set_editor_property("post_process_settings", pp)

    def to_world(local_xyz):
        return u.MathLibrary.transform_location(site_tf, u.Vector(*local_xyz))

    def snap(fname, eye_local, target_local, fov=68.0, exp_bias=1.15):
        pp_s = cap.get_editor_property("post_process_settings")
        pp_s.set_editor_property("auto_exposure_bias", float(exp_bias))
        cap.set_editor_property("post_process_settings", pp_s)
        e = to_world(eye_local)
        t = to_world(target_local)
        rot = u.MathLibrary.find_look_at_rotation(e, t)
        cap_actor.set_actor_location_and_rotation(e, rot, False, True)
        cap.fov_angle = fov
        for _ in range(8):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        raw = OUT_DIR / fname
        if not raw.exists():
            alt = OUT_DIR / (Path(fname).stem + ".hdr")
            if alt.exists():
                raw = alt
        print(f"CAPTURED {fname} exists={raw.exists()}")

    scratch_pkg = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/ReviewScratch_R7Tmp"
    try:
        set_shop_state(site, all_actors, True)

        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [site], scratch_pkg, to_world((0, 320, 520)), 64)

        # Spawn transient SK_ElfMage at exact R7 GetStandingTransform(): (82, 106, 370), Actor Yaw +100 => Mesh Yaw +10!
        mage_sk = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/SK_ElfMage")
        mage_anim = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_Idle")
        if not mage_sk:
            raise RuntimeError("Missing SK_ElfMage!")
        mage_tf = u.MathLibrary.compose_transforms(
            u.Transform(location=u.Vector(82.0, 106.0, 370.0), rotation=u.Rotator(roll=0.0, pitch=0.0, yaw=10.0)),
            site_tf,
        )
        mage_actor = actors.spawn_actor_from_class(u.SkeletalMeshActor, mage_tf.translation, mage_tf.rotation.rotator(), transient=True)
        helpers.append(mage_actor)
        skc = mage_actor.skeletal_mesh_component
        skc.set_skeletal_mesh_asset(mage_sk)
        if mage_anim:
            skc.override_animation_data(mage_anim, is_looping=True, is_playing=False, position=0.25, play_rate=1.0)

        # Force synchronous shader compilation & texture streaming so SK_ElfMage renders with 100% real PBR materials (ZERO checkerboard!)
        u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
        for mat_slot in mage_sk.materials:
            mi = mat_slot.material_interface
            if isinstance(mi, u.Material):
                u.MaterialEditingLibrary.recompile_material(mi)
        # Pump SceneCapture warmup with short yields while D3D12 shader compiler threads finish!
        import time
        for _ in range(24):
            cap.capture_scene()
            time.sleep(0.5)

        # Soft local key light near North window + rear rim fill for crystal-clear front & back collar inspection (transient only!)
        face_fill = actors.spawn_actor_from_class(u.PointLight, to_world((82.0, 260.0, 560.0)), u.Rotator(), transient=True)
        helpers.append(face_fill)
        flc = face_fill.point_light_component
        flc.set_mobility(u.ComponentMobility.MOVABLE)
        flc.set_intensity(8.0)
        flc.set_light_color(u.LinearColor(1.0, 0.94, 0.84, 1.0))
        flc.set_attenuation_radius(600.0)
        flc.set_cast_shadows(False)

        back_fill = actors.spawn_actor_from_class(u.PointLight, to_world((86.0, 42.0, 555.0)), u.Rotator(), transient=True)
        helpers.append(back_fill)
        blc = back_fill.point_light_component
        blc.set_mobility(u.ComponentMobility.MOVABLE)
        blc.set_intensity(6.5)
        blc.set_light_color(u.LinearColor(1.0, 0.95, 0.88, 1.0))
        blc.set_attenuation_radius(420.0)
        blc.set_cast_shadows(False)

        # 1. View from top of stairs looking straight North across reception salon -> Executive Desk & Archmage!
        snap("01_2f_from_stairs_to_desk.png", (-35.0, 795.0, 528.0), (0.0, 230.0, 465.0), 72.0, 1.15)

        # 2. Wide elevated SE overview (Astrolabe gone, wide open East floor, centered carpet & chandeliers!)
        snap("02_2f_wide_se_overview.png", (235.0, 685.0, 588.0), (-35.0, 285.0, 455.0), 76.0, 1.15)

        # 3. Medium 3/4 view in front of Executive Desk showing Archmage, Throne Chair & Desk blotter/props
        snap("03_2f_archmage_desk_34.png", (-155.0, 365.0, 535.0), (42.0, 145.0, 480.0), 62.0, 1.15)

        # 4. Exact user-screenshot elevated 1P angle close-up on SK_ElfMage neck/collar/clasp/shoulders!
        snap("04_elfmage_collar_fps_angle.png", (132.0, 198.0, 542.0), (80.0, 108.0, 505.0), 38.0, 1.10)

        # 5. Opposite-side elevated 1P angle close-up on left collar & shoulder brooch!
        snap("05_elfmage_collar_left_angle.png", (26.0, 196.0, 542.0), (84.0, 108.0, 505.0), 38.0, 1.10)

        # 6. Rear elevated close-up proving smooth standing collar nape & double velvet mantle back!
        snap("06_elfmage_collar_back_angle.png", (96.0, 36.0, 546.0), (82.0, 106.0, 508.0), 42.0, 1.10)
    finally:
        for h in reversed(helpers):
            if h:
                actors.destroy_actor(h)
        if u.EditorAssetLibrary.does_asset_exist(scratch_pkg):
            u.EditorAssetLibrary.delete_asset(scratch_pkg)

    shots = [
        "01_2f_from_stairs_to_desk.png",
        "02_2f_wide_se_overview.png",
        "03_2f_archmage_desk_34.png",
        "04_elfmage_collar_fps_angle.png",
        "05_elfmage_collar_left_angle.png",
        "06_elfmage_collar_back_angle.png",
    ]
    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(shots, indent=2), encoding="utf-8")
    print(f"CAPTURE_R7_DONE count={len(shots)} dir={OUT_DIR}")


if __name__ == "__main__":
    main()
