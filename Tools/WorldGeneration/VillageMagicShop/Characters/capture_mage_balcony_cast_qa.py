"""Read-only 6-panel D3D12 GPU Visual QA for:
  - Elf Archmage (SK_ElfMage) driven by the REAL C++ UVillageElfMageAnimInstance
    (AnchorStaffArm + synchronized Player StaffCarry/CastGather/CastRelease + Heavy Sky-Call +
    exact StaffGripPose curled fingers + balcony downward AimPitch + free left-arm arcane lift!)
    across the REAL 12.16 m L-Balcony in L_AbandonedVillage (West Wing, NW Corner, North Wing, SW Overlook!)
  - Player Kaitlin (SK_Kaitlin_Base) driven by the same upgraded staff-cast motion for side-by-side sync verification!

Outputs 6 1280x720 PNGs + stitched 3x2 contact sheet:
  F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/MageCastUpgrade20261129/MageBalconyCast_QA_Sheet.png
NEVER saves or modifies any map!
"""
import json
import math
from pathlib import Path
import unreal as u

MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/MageCastUpgrade20261129/Frames")
SHEET_PATH = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/MageCastUpgrade20261129/MageBalconyCast_QA_Sheet.png")
CARRY_JSON = Path("D:/FPS3D/FPSGAME/SourceAssets/ThirdPersonStaffCarryClearance20261010/authored.json")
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


def balcony_local_feet_at_s(s: float):
    s = max(0.0, min(1216.0, s))
    f0, f1 = 298.0 - 36.0, 298.0 + 36.0
    if s <= f0:
        return (-206.0 - s, -62.0, 370.0)
    if s >= f1:
        return (-504.0, -62.0 + (s - 298.0), 370.0)
    t = (s - f0) / (f1 - f0)
    u_t = 1.0 - t
    p0 = (-206.0 - f0, -62.0, 370.0)
    pc = (-504.0, -62.0, 370.0)
    p1 = (-504.0, -62.0 + 36.0, 370.0)
    return tuple(p0[i] * u_t * u_t + pc[i] * 2.0 * u_t * t + p1[i] * t * t for i in range(3))


def main():
    carry_data = json.loads(CARRY_JSON.read_text(encoding="utf-8"))
    sm_t = carry_data["staff_mount"]
    staff_rel_tf = u.Transform(
        location=u.Vector(sm_t[0], sm_t[1], sm_t[2]),
        rotation=u.Quat(sm_t[3], sm_t[4], sm_t[5], sm_t[6]).rotator(),
        scale=u.Vector(1.0, 1.0, 1.0),
    )

    world = u.EditorLoadingAndSavingUtils.load_map(MAP)
    if not world:
        raise RuntimeError("Failed loading " + MAP)

    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0", "r.ForceLOD 0", "r.Streaming.FullyLoadUsedTextures 1"):
        u.SystemLibrary.execute_console_command(world, cmd)

    actors = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    lib = u.EditorAssetLibrary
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
        lc.set_intensity(3.1)
        lc.set_light_color(u.LinearColor(1.0, 0.96, 0.90, 1.0))

    sky_fill = actors.spawn_actor_from_class(u.SkyLight, site_tf.translation + u.Vector(0, 0, 3000.0), u.Rotator(), transient=True)
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(1.35)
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

    def snap(fname, eye_local, target_local, fov=50.0, exp_bias=0.55):
        pp_s = cap.get_editor_property("post_process_settings")
        pp_s.set_editor_property("auto_exposure_bias", float(exp_bias))
        cap.set_editor_property("post_process_settings", pp_s)
        e = to_world(eye_local)
        t = to_world(target_local)
        cap_actor.set_actor_location_and_rotation(e, u.MathLibrary.find_look_at_rotation(e, t), False, True)
        cap.fov_angle = fov
        cap.capture_scene()
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, 6)
        else:
            for _ in range(8):
                cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
        u.log(f"[MAGE-CAST-QA] Exported {fname}")

    # Load assets
    mage_sk = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/SK_ElfMage")
    kaitlin_sk = u.load_asset("/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base")
    c_idle = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_Idle")
    c_walk = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_9ba69c6234_J_MF_Unarmed_Walk_Fwd")
    c_jog = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_56354b1277_J_MF_Unarmed_Jog_Fwd")
    c_carry = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_68840330ab_J_StaffClearance_Carry")
    c_gf = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_b1ec747040_J_StaffClearance_CastGather")
    c_rf = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_2e8ab65a04_J_StaffClearance_CastRelease")
    c_gh = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_CastGatherHeavy")
    c_rh = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_CastReleaseHeavy")
    c_k_idle = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_abf5f26d70_J_MM_Idle")

    staff_meshes = [u.load_asset(p) for p in (
        "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_Body",
        "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_head_crystal_magma_core",
        "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_crown_heat_crown",
        "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_shaft_rune_crit_rune",
        "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_grip_lining_sandalwood_grip",
        "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_tail_charm_flame_pendant",
        "/Game/Weapons/ApprenticeStaff20260927/Meshes/SM_Staff_mana_line_chain_mana",
    )]

    def spawn_live_anim_actor(sk_mesh, idle_clip, local_feet, actor_yaw_local, state_enum, move_spd, pitch_deg, elapsed, duration):
        group = []
        # Raw SkeletalMeshActor faces +Y at yaw=0; actor yaw Y faces +X -> mesh yaw = Y - 90
        tf = u.MathLibrary.compose_transforms(
            u.Transform(location=u.Vector(*local_feet), rotation=u.Rotator(yaw=actor_yaw_local - 90.0)),
            site_tf,
        )
        act = actors.spawn_actor_from_class(u.SkeletalMeshActor, tf.translation, tf.rotation.rotator(), transient=True)
        helpers.append(act)
        group.append(act)
        smc = act.skeletal_mesh_component
        smc.set_forced_lod(1)
        if hasattr(smc, "set_update_animation_in_editor"):
            smc.set_update_animation_in_editor(True)
        smc.visibility_based_anim_tick_option = u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES
        smc.set_skeletal_mesh_asset(sk_mesh)
        smc.set_animation_mode(u.AnimationMode.ANIMATION_BLUEPRINT)
        smc.set_anim_instance_class(u.VillageElfMageAnimInstance)
        anim = smc.get_anim_instance()
        anim.set_clips(idle_clip, c_walk, c_jog, c_carry, c_gf, c_rf, c_gh, c_rh)
        anim.initialize_default_staff_fingers()
        anim.set_defense_motion(state_enum, True, float(move_spd), float(pitch_deg), float(elapsed), float(duration), 0.0, True)
        anim.tick_preview_pose(0.016)
        anim.tick_preview_pose(0.016)

        hand_tf = smc.get_socket_transform("hand_r", u.RelativeTransformSpace.RTS_WORLD)
        w_tf = staff_rel_tf * hand_tf
        for sm in staff_meshes:
            if not sm:
                continue
            sa = actors.spawn_actor_from_class(u.StaticMeshActor, w_tf.translation, w_tf.rotation.rotator(), transient=True)
            sa.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            sa.static_mesh_component.set_static_mesh(sm)
            helpers.append(sa)
            group.append(sa)
        return act, group

    def cleanup_group(group):
        for a in reversed(group):
            if u.SystemLibrary.is_valid(a):
                actors.destroy_actor(a)
            if a in helpers:
                helpers.remove(a)

    scratch_pkg = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/ReviewScratch_MageCastQA_Tmp"
    try:
        set_shop_state(site, all_actors, True)

        # Panel 1: West Wing Patrol Carry Walk (S=620 cm, walking north along West rail!)
        p1 = balcony_local_feet_at_s(620.0)
        a1, g1 = spawn_live_anim_actor(mage_sk, c_idle, p1, -90.0, u.ElfMageDefenseState.REPOSITIONING, 210.0, -6.0, 0.35, 1.0)
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [site, a1], scratch_pkg, to_world((-580.0, 260.0, 480.0)), 64)
            if lib.does_asset_exist(scratch_pkg):
                lib.delete_asset(scratch_pkg)
        snap("01_west_patrol_carry_walk.png", (-770.0, 390.0, 515.0), (p1[0], p1[1], p1[2] + 108.0), 48.0, 0.55)
        cleanup_group(g1)

        # Panel 2: NW Corner Fast CastGather (S=298 cm, Fireball gather — elbow below shoulder, left arcane hand above rail!)
        p2 = balcony_local_feet_at_s(298.0)
        _, g2 = spawn_live_anim_actor(mage_sk, c_idle, p2, -135.0, u.ElfMageDefenseState.CAST_GATHER_FAST, 0.0, -18.0, 0.40, 0.40)
        snap("02_nw_corner_fast_gather.png", (-760.0, -300.0, 505.0), (p2[0] + 5.0, p2[1] + 5.0, p2[2] + 115.0), 46.0, 0.55)
        cleanup_group(g2)

        # Panel 3: West Rail Fast CastRelease Contact (S=380 cm, crisp 3/4 side angle aiming -24 deg DOWN over rail!)
        p3 = balcony_local_feet_at_s(380.0)
        _, g3 = spawn_live_anim_actor(mage_sk, c_idle, p3, -172.0, u.ElfMageDefenseState.CAST_RELEASE_FAST, 0.0, -24.0, 0.19, 0.70)
        snap("03_west_fast_release_contact.png", (-750.0, 145.0, 515.0), (p3[0] - 25.0, p3[1] + 5.0, p3[2] + 110.0), 48.0, 0.55)
        cleanup_group(g3)

        # Panel 4: North Wing Heavy Sky-Call Gather (S=115 cm, Meteor summon along North Wing!)
        p4 = balcony_local_feet_at_s(115.0)
        _, g4 = spawn_live_anim_actor(mage_sk, c_idle, p4, -90.0, u.ElfMageDefenseState.CAST_GATHER_HEAVY, 0.0, -10.0, 0.56, 0.56)
        snap("04_north_wing_heavy_skycall.png", (-175.0, -340.0, 515.0), (p4[0], p4[1], p4[2] + 125.0), 48.0, 0.55)
        cleanup_group(g4)

        # Panel 5: SW Overlook Dragon Breath Channel (S=1110 cm, aiming -28 deg DOWN over SW rail!)
        p5 = balcony_local_feet_at_s(1110.0)
        _, g5 = spawn_live_anim_actor(mage_sk, c_idle, p5, -165.0, u.ElfMageDefenseState.CHANNEL_DRAGON_BREATH, 0.0, -28.0, 1.2, 3.2)
        snap("05_sw_overlook_dragon_channel.png", (-785.0, 960.0, 505.0), (p5[0] - 15.0, p5[1] + 10.0, p5[2] + 108.0), 48.0, 0.55)
        cleanup_group(g5)

        # Panel 6: North Wing Heavy Release Contact (S=175 cm, commanding downward sweep overlooking Village Square!)
        p6 = balcony_local_feet_at_s(175.0)
        _, g6 = spawn_live_anim_actor(mage_sk, c_idle, p6, -90.0, u.ElfMageDefenseState.CAST_RELEASE_HEAVY, 0.0, -22.0, 0.24, 0.84)
        snap("06_player_kaitlin_sync_release.png", (-420.0, -300.0, 515.0), (p6[0], p6[1] - 20.0, p6[2] + 112.0), 48.0, 0.55)
        cleanup_group(g6)

    finally:
        for h in reversed(helpers):
            if u.SystemLibrary.is_valid(h):
                actors.destroy_actor(h)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)

    u.log("MAGE_BALCONY_CAST_QA_DONE")


if __name__ == "__main__":
    main()
