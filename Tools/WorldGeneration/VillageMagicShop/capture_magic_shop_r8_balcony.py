"""Read-only D3D12 offscreen SceneCapture2D QA capture for HillsVillageMagicShop R8:
  - 2F Wrap-Around NW+W Normandy Oak & Antique-Bronze L-Balcony (matching user's red mark)
  - 2F West Walk-Out French Balcony Double Doorway (W2M)
  - Elf Archmage (SK_ElfMage) standing on the 2F balcony holding her Masterwork Fire Staff
    in Kaitlin's real player staff-casting animations overlooking the West village defensive wall!

NEVER saves or modifies L_AbandonedVillage.umap.
"""
import time
from pathlib import Path
import unreal as u

MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/R8_Balcony")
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

    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0", "r.ForceLOD 0", "r.Streaming.FullyLoadUsedTextures 1"):
        u.SystemLibrary.execute_console_command(world, cmd)

    actors = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    all_actors = list(actors.get_all_level_actors())
    site = next(a for a in all_actors if "VillageMagicShop.Site" in map(str, a.tags))
    site_tf = site.get_actor_transform()

    helpers = []
    sun = next((a for a in all_actors if isinstance(a, u.DirectionalLight)), None)
    # Aim directional daylight from WNW (yaw=-42 in world space -> light travels +X/+Y toward the NW & West facades!)
    sun_rot = u.Rotator(pitch=-34.0, yaw=32.0, roll=0.0)
    if sun is None:
        sun = actors.spawn_actor_from_class(
            u.DirectionalLight,
            site_tf.translation + u.Vector(0, 0, 2800.0),
            sun_rot,
            transient=True,
        )
        helpers.append(sun)
    else:
        sun.set_actor_rotation(sun_rot, False)
    lc = sun.get_component_by_class(u.DirectionalLightComponent)
    if lc:
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_intensity(3.0)
        lc.set_light_color(u.LinearColor(1.0, 0.96, 0.90, 1.0))

    sky_fill = actors.spawn_actor_from_class(u.SkyLight, site_tf.translation + u.Vector(0, 0, 3000.0), u.Rotator(), transient=True)
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(1.25)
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
    pp.set_editor_property("auto_exposure_bias", 0.75)
    cap.set_editor_property("post_process_settings", pp)

    def to_world(local_xyz):
        return u.MathLibrary.transform_location(site_tf, u.Vector(*local_xyz))

    def snap(fname, eye_local, target_local, fov=62.0, exp_bias=0.75):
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
        print(f"CAPTURED {fname} exists={(OUT_DIR / fname).exists()}")

    scratch_pkg = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/ReviewScratch_R8Tmp"
    try:
        set_shop_state(site, all_actors, True)

        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [site], scratch_pkg, to_world((-420.0, 220.0, 480.0)), 64)

        # Spawn transient French Balcony Double Doors at exact runtime pose (-428, 404, 370), swung 75 deg INWARD (+X) into 2F salon!
        # Leaf_L extends +Y [0..71.5]: closed yaw=180 (-Y), inward (+X) -> yaw=180+75=255 (-sin 255 = +0.97)
        # Leaf_R extends -Y [-71.5..0]: closed yaw=180 (+Y), inward (+X) -> yaw=180-75=105 (+sin 105 = +0.97)
        leaf_l_mesh = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Architecture/SM_MagicShop_BalconyDoorLeaf_L")
        leaf_r_mesh = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Architecture/SM_MagicShop_BalconyDoorLeaf_R")
        for mesh_obj, loc_l, yaw_l in (
            (leaf_l_mesh, (-428.0, 476.0, 370.0), 180.0 + 75.0),
            (leaf_r_mesh, (-428.0, 332.0, 370.0), 180.0 - 75.0),
        ):
            if mesh_obj:
                tf = u.MathLibrary.compose_transforms(
                    u.Transform(location=u.Vector(*loc_l), rotation=u.Rotator(yaw=yaw_l)),
                    site_tf,
                )
                da = actors.spawn_actor_from_class(u.StaticMeshActor, tf.translation, tf.rotation.rotator(), transient=True)
                helpers.append(da)
                da.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
                da.static_mesh_component.set_static_mesh(mesh_obj)

        # Spawn transient SK_ElfMage standing at the NW balcony rail overlooking the West wall in Kaitlin's player staff-cast pose + Masterwork Fire Staff!
        mage_sk = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/SK_ElfMage")
        cast_gather = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_a7b9ba55a7_J_KayKit_Staff_FullBody_CastGather")
        cast_release = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_2e8ab65a04_J_StaffClearance_CastRelease")

        # Actor facing West-North-West (shop local yaw = -165 deg -> mesh yaw = -165 - 90 = -255 = +105 deg)
        mage_tf = u.MathLibrary.compose_transforms(
            u.Transform(location=u.Vector(-504.0, 340.0, 370.0), rotation=u.Rotator(yaw=105.0)),
            site_tf,
        )
        mage_actor = actors.spawn_actor_from_class(u.SkeletalMeshActor, mage_tf.translation, mage_tf.rotation.rotator(), transient=True)
        helpers.append(mage_actor)
        skc = mage_actor.skeletal_mesh_component
        skc.set_skeletal_mesh_asset(mage_sk)
        if cast_gather:
            skc.override_animation_data(cast_gather, is_looping=False, is_playing=False, position=0.38, play_rate=1.0)

        # Attach modular Masterwork Fire Staff to hand_r socket so visual QA verifies hand-staff alignment!
        staff_parts = [
            "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_Body",
            "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_head_crystal_magma_core",
            "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_crown_heat_crown",
            "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_shaft_rune_crit_rune",
            "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_grip_lining_sandalwood_grip",
            "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_tail_charm_flame_pendant",
            "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_mana_line_chain_mana",
        ]
        for idx_p, spath in enumerate(staff_parts):
            sm = u.load_asset(spath)
            if not sm:
                continue
            sa = actors.spawn_actor_from_class(u.StaticMeshActor, mage_tf.translation, u.Rotator(), transient=True)
            helpers.append(sa)
            sa.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            sa.static_mesh_component.set_static_mesh(sm)
            sa.attach_to_component(skc, "hand_r", u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_WORLD, False)
            sa.set_actor_relative_location(u.Vector(0.0, 0.0, -32.0), False, False)

        # Warm shader/texture streaming (recompile SK_ElfMage mats & give D3D12 shader compiler threads time to settle!)
        for mat_slot in mage_sk.materials:
            mi = mat_slot.material_interface
            if isinstance(mi, u.Material):
                u.MaterialEditingLibrary.recompile_material(mi)
        for _ in range(28):
            cap.capture_scene()
            time.sleep(0.5)

        # 1. Exact User-Screenshot Angle (NW exterior 3/4 proving L-balcony matches user's red line!)
        snap("01_exterior_nw_user_angle.png", (-1280.0, -1080.0, 440.0), (-260.0, 260.0, 390.0), fov=52.0, exp_bias=0.65)
        # 2. West Facade Elevation & Underside Corbel Brackets (proving zero clip with W1S, BayW & wall lantern!)
        snap("02_exterior_west_corbels.png", (-1320.0, 420.0, 275.0), (-440.0, 440.0, 375.0), fov=56.0, exp_bias=0.70)
        # 3. 2F Interior looking straight out W2M French Balcony Double Doorway onto the balcony!
        snap("03_2f_interior_to_balcony_door.png", (-110.0, 404.0, 500.0), (-540.0, 404.0, 465.0), fov=66.0, exp_bias=1.10)
        # 4. Balcony Close-up: Archmage in Kaitlin FullBody_CastGather pose wielding Masterwork Fire Staff overlooking West wall!
        snap("04_balcony_archmage_cast_gather.png", (-780.0, 95.0, 505.0), (-490.0, 345.0, 470.0), fov=52.0, exp_bias=0.72)

        # 5. Switch to Kaitlin StaffClearance_CastRelease pose at NW Corner overlook!
        mage_nw_tf = u.MathLibrary.compose_transforms(
            u.Transform(location=u.Vector(-504.0, -58.0, 370.0), rotation=u.Rotator(yaw=75.0)),
            site_tf,
        )
        mage_actor.set_actor_transform(mage_nw_tf, False, True)
        if cast_release:
            skc.override_animation_data(cast_release, is_looping=False, is_playing=False, position=0.35, play_rate=1.0)
        for _ in range(4):
            cap.capture_scene()
        snap("05_balcony_nw_corner_cast_release.png", (-790.0, -320.0, 505.0), (-485.0, -50.0, 470.0), fov=52.0, exp_bias=0.72)

        # 6. Overhead 3/4 view showing entire L-balcony deck continuity & portico clearance!
        snap("06_balcony_overhead_clearance.png", (-980.0, -640.0, 860.0), (-430.0, 180.0, 410.0), fov=56.0, exp_bias=0.65)

        print("R8_QA_CAPTURE_COMPLETE")
    finally:
        for h in helpers:
            if h:
                actors.destroy_actor(h)
        if u.EditorAssetLibrary.does_asset_exist(scratch_pkg):
            u.EditorAssetLibrary.delete_asset(scratch_pkg)


if __name__ == "__main__":
    main()
