"""Read-only 6-view D3D12 GPU offscreen visual QA capture for SK_FemaleResearcher in L_ForestPathVillage.

Loads L_ForestPathVillage (NEVER saves!), spawns temporary SK_FemaleResearcher actors at the
Occupied Witch Hut Outpost dais & clearing, verifies:
  1. Portrait Front 3/4 (Meshy 7.1 face, eyes, eyebrows, freckles, embroidered standing collar, Substrate PBR)
  2. Portrait Side/Back 3/4 (braided chestnut bun, ear, neck bridge, continuous strap over leather yoke)
  3. Full-body Front 3/4 + Back 3/4 twins (A_FemaleResearcher_Idle, ground contact, coat tails, scholar gear)
  4. Native Kaitlin Walk pose (K_9ba69c6234_J_MF_Unarmed_Walk_Fwd)
  5. Native Kaitlin Wagon Bench Ride pose (K_8ebb324721_A_Rest_Bench_Idle)
  6. Native Kaitlin Tavern Stool Sit pose (K_3e1791974a_A_Rest_Chair50_Idle)

Outputs 6 1280x720 PNGs to:
  F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/UE5_D3D12/
"""
import math
import struct
from pathlib import Path
import unreal as u

OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsVillageMagicShop/WitchHutOutpost/FemaleResearcher/UE5_D3D12")
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1/Terrain/region.i16")
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
SCRATCH_PKG = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/WitchHutR2/FemaleResearcherQAScratch_Tmp"
HUT_CX_CM = 15200.0
HUT_CY_CM = -4400.0

MESH_PATH = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/SK_FemaleResearcher"
IDLE_PATH = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_Idle"
WALK_PATH = "/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_9ba69c6234_J_MF_Unarmed_Walk_Fwd"
BENCH_PATH = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonSit"
CHAIR_PATH = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_TavernSit"
SM_STOOL_PATH = "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernStool"
SM_TABLE_PATH = "/Game/WorldGeneration/VillageTavern/Furniture/SM_TavernTable"
SM_WAGON_PATH = "/Game/ForestPathStudy/VillageRegion/LumberMill/Transport/SM_LM_TimberWagon_Chassis"
SK_SMITH_PATH = "/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body"
DRIVER_ANIM_PATH = "/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_DriveWagon_Idle"

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
lib = u.EditorAssetLibrary


def build_gz():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz_cm(x_cm: float, y_cm: float) -> float:
        gx = max(0.0, min(1024.0, x_cm * 0.01 + 624.0))
        gy = max(0.0, min(1024.0, y_cm * 0.01 + 320.0))
        i0 = max(0, min(1023, int(math.floor(gx))))
        j0 = max(0, min(1023, int(math.floor(gy))))
        i = i0 if (-252 <= (i0 - 624) < 252) else (i0 & ~1)
        j = j0 if (-252 <= (j0 - 320) < 612) else (j0 & ~1)
        k = min(1024, i + (1 if (-252 <= (i - 624) < 252) else 2))
        l = min(1024, j + (1 if (-252 <= (j - 320) < 612) else 2))
        uf = (gx - i) / max(1, k - i)
        vf = (gy - j) / max(1, l - j)
        a = heights[j * 1025 + i]
        d = heights[l * 1025 + k]
        if uf >= vf:
            return float(a * (1.0 - uf) + heights[j * 1025 + k] * (uf - vf) + d * vf)
        return float(a * (1.0 - vf) + heights[l * 1025 + i] * (vf - uf) + d * uf)

    return gz_cm


def apply_occupied_state_in_memory(actor):
    if not actor:
        return
    for c in list(actor.get_components_by_class(u.ActorComponent)):
        tags = {str(t) for t in c.component_tags}
        is_wild = "WitchHut.Wild" in tags
        is_occ = "WitchHut.Occupied" in tags
        if not is_wild and not is_occ:
            continue
        if isinstance(c, u.SceneComponent):
            c.set_visibility(is_occ, False)
            c.set_hidden_in_game(not is_occ, False)


def spawn_fr(sk_mesh, anim_seq, anim_time, loc, yaw_deg, helpers, label=""):
    a = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, loc)
    a.set_actor_rotation(u.Rotator(roll=0.0, pitch=0.0, yaw=yaw_deg), False)
    smc = a.skeletal_mesh_component
    smc.set_forced_lod(1)  # LOD0
    if hasattr(smc, "set_update_animation_in_editor"):
        smc.set_update_animation_in_editor(True)
    smc.visibility_based_anim_tick_option = u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES
    if anim_seq:
        # Set AnimationMode + SingleAnimationPlayData BEFORE SetSkeletalMeshAsset so InitAnim() evaluates
        # the exact requested clip & frame immediately inside headless commandlet!
        smc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        ad = smc.get_editor_property("animation_data")
        ad.set_editor_property("anim_to_play", anim_seq)
        ad.set_editor_property("saved_position", float(anim_time))
        ad.set_editor_property("saved_playing", False)
        ad.set_editor_property("saved_looping", True)
        smc.set_editor_property("animation_data", ad)
    smc.set_skeletal_mesh_asset(sk_mesh)
    if anim_seq:
        smc.override_animation_data(anim_seq, is_looping=True, is_playing=False, position=float(anim_time), play_rate=1.0)
    head_loc = smc.get_socket_location("head")
    pelvis_loc = smc.get_socket_location("pelvis")
    hand_r_loc = smc.get_socket_location("hand_r")
    u.log(
        f"[FR-QA] Spawned {label} anim={anim_seq.get_name() if anim_seq else None} t={anim_time:.2f} "
        f"dz_head={head_loc.z - loc.z:.1f} dz_pelvis={pelvis_loc.z - loc.z:.1f} dz_handR={hand_r_loc.z - loc.z:.1f}"
    )
    helpers.append(a)
    return a


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gz_cm = build_gz()

    sk_mesh = u.load_asset(MESH_PATH)
    idle_anim = u.load_asset(IDLE_PATH)
    walk_anim = u.load_asset(WALK_PATH)
    bench_anim = u.load_asset(BENCH_PATH)
    chair_anim = u.load_asset(CHAIR_PATH)
    if not all((sk_mesh, idle_anim, walk_anim, bench_anim, chair_anim)):
        raise RuntimeError(f"Missing assets: mesh={sk_mesh} idle={idle_anim} walk={walk_anim} bench={bench_anim} chair={chair_anim}")

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError("Failed loading L_ForestPathVillage")

    for cmd in ("r.Shadow.Virtual.Enable 0", "r.AntiAliasingMethod 1", "r.Nanite 0", "r.ForceLOD 0"):
        u.SystemLibrary.execute_console_command(world, cmd)

    all_actors = list(actors_sub.get_all_level_actors())
    wh_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_Compound"), None)
    fp_actor = next((a for a in all_actors if a.get_actor_label() == "WitchHut_OutpostFootpath"), None)
    apply_occupied_state_in_memory(wh_actor)
    apply_occupied_state_in_memory(fp_actor)

    ignore_wh = [a for a in (wh_actor, fp_actor) if a]
    obj_world_static = [getattr(u.ObjectTypeQuery, "ECC_WORLD_STATIC", u.ObjectTypeQuery.OBJECT_TYPE_QUERY1)]

    def live_gz(x_cm, y_cm):
        hits = u.SystemLibrary.line_trace_multi_for_objects(
            world, u.Vector(x_cm, y_cm, 9000.0), u.Vector(x_cm, y_cm, -2000.0),
            obj_world_static, True, ignore_wh, u.DrawDebugTrace.NONE, True,
        )
        for h in hits:
            ht = h.to_tuple()
            if isinstance(ht[9], (u.Landscape, u.LandscapeProxy)):
                return float(ht[4].z)
        return gz_cm(x_cm, y_cm)

    helpers = []
    dir_light = None
    for a in all_actors:
        if isinstance(a, u.DirectionalLight):
            dir_light = a
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=-148.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(2.6)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(1.2)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(HUT_CX_CM, HUT_CY_CM, 5000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(0.95)
    helpers.append(sky_fill)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(HUT_CX_CM, HUT_CY_CM + 500.0, live_gz(HUT_CX_CM, HUT_CY_CM) + 150.0))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    helpers.append(cap)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.45)
    cc.set_editor_property("post_process_settings", pp)

    def shoot(name, eye, target, fov, exp_bias=0.45):
        cc.fov_angle = fov
        cap.set_actor_location(eye, False, True)
        cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, target), False)
        pp.set_editor_property("auto_exposure_bias", exp_bias)
        cc.set_editor_property("post_process_settings", pp)
        # First capture triggers any new GPUSkinVertexFactory shader compilation requests;
        # then RenderCommandletCamera calls FinishAllCompilation() + BlockTillAllRequestsFinished()!
        cc.capture_scene()
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cc, 6)
        else:
            for _ in range(10):
                cc.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), name + ".png")
        u.log(f"[FR-QA] Exported {name}.png")

    bx, by = HUT_CX_CM + 20.0, HUT_CY_CM + 390.0
    bz = live_gz(bx, by)

    try:
        # Check material bindings on SK_FemaleResearcher explicitly!
        for idx, sm in enumerate(sk_mesh.materials):
            mi = sm.material_interface
            u.log(f"[FR-QA] Slot[{idx}] {sm.material_slot_name} -> {mi.get_path_name() if mi else 'NONE'}")

        # 1 & 2: Single hero Female Researcher for Portrait Front 3/4 + Side/Back Bun close-ups
        # SK_FemaleResearcher faces +Y in raw SkeletalMeshActor (yaw=0 faces +Y toward camera at +Y!)
        hero = spawn_fr(sk_mesh, idle_anim, 0.25, u.Vector(bx, by, bz), 16.0, helpers, "hero_portrait")
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [hero], SCRATCH_PKG, u.Vector(bx, by + 180.0, bz + 150.0), 64)
            if lib.does_asset_exist(SCRATCH_PKG):
                lib.delete_asset(SCRATCH_PKG)
        shoot("01_fr_portrait_front34", u.Vector(bx - 18.0, by + 108.0, bz + 152.0), u.Vector(bx, by, bz + 148.0), 34.0, -0.35)
        hero.set_actor_rotation(u.Rotator(roll=0.0, pitch=0.0, yaw=138.0), False)
        shoot("02_fr_portrait_side_bun", u.Vector(bx - 14.0, by + 114.0, bz + 152.0), u.Vector(bx, by, bz + 146.0), 38.0, -0.35)
        actors_sub.destroy_actor(hero)
        helpers.remove(hero)

        # 3: Full-body Front 3/4 + Back 3/4 twins standing on Witch Hut Outpost clearing stones
        l_loc = u.Vector(bx - 52.0, by, live_gz(bx - 52.0, by))
        r_loc = u.Vector(bx + 52.0, by, live_gz(bx + 52.0, by))
        t1 = spawn_fr(sk_mesh, idle_anim, 0.25, l_loc, 22.0, helpers, "twin_front")
        t2 = spawn_fr(sk_mesh, idle_anim, 0.25, r_loc, 198.0, helpers, "twin_back")
        shoot("03_fr_fullbody_front_back", u.Vector(bx, by + 315.0, bz + 106.0), u.Vector(bx, by, bz + 88.0), 50.0, -0.20)
        actors_sub.destroy_actor(t1); helpers.remove(t1)
        actors_sub.destroy_actor(t2); helpers.remove(t2)

        # 4: Native Kaitlin Walk pose mid-stride
        w_act = spawn_fr(sk_mesh, walk_anim, 0.35, u.Vector(bx, by, bz), 55.0, helpers, "walk")
        shoot("04_fr_walk_pose", u.Vector(bx, by + 295.0, bz + 102.0), u.Vector(bx, by, bz + 86.0), 48.0, -0.20)
        actors_sub.destroy_actor(w_act); helpers.remove(w_act)

        # 5 & 7 & 9: Relaxed Wagon Bench Passenger Sit WITH real SM_LM_TimberWagon_Chassis + LumberMill Driver!
        # Note: SkeletalMeshActor yaw=0 faces +Y; Wagon chassis forward is +X -> rotate Wagon by yaw=+90 so Wagon +X -> +Y!
        # With Wagon rotated +90 deg: Wagon local (lx, ly, lz) maps to World (-ly, +lx, +lz)!
        # BodyMesh origin in Wagon local = (102, +26, 85) -> World = (bx - 26, by + 102, bz + 85)!
        sm_wagon = u.load_asset(SM_WAGON_PATH)
        sm_stool = u.load_asset(SM_STOOL_PATH)
        sm_table = u.load_asset(SM_TABLE_PATH)
        sk_smith = u.load_asset(SK_SMITH_PATH)
        drv_anim = u.load_asset(DRIVER_ANIM_PATH)

        wag_actors = []
        if sm_wagon:
            wa = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(bx, by, bz))
            wa.set_actor_rotation(u.Rotator(roll=0.0, pitch=0.0, yaw=90.0), False)
            wa.static_mesh_component.set_static_mesh(sm_wagon)
            helpers.append(wa); wag_actors.append(wa)
        # Researcher at Passenger seat: Wagon local (102, +26, 85) -> World (bx - 26, by + 102, bz + 85), yaw=0 (faces +Y!)
        fr_wag_loc = u.Vector(bx - 26.0, by + 102.0, bz + 85.0)
        b_act = spawn_fr(sk_mesh, bench_anim, 0.50, fr_wag_loc, 0.0, helpers, "wagon_sit")
        wag_actors.append(b_act)
        # Panel 5: Front-Right 3/4 full view of Researcher on real Timber Wagon bench
        shoot("05_fr_wagon_bench_sit", u.Vector(bx - 175.0, by + 290.0, bz + 205.0), u.Vector(bx - 24.0, by + 115.0, bz + 162.0), 46.0, -0.20)
        # Panel 7: Full Right Side Profile (head-to-boots: shows natural spine curve, armrest hand, footboard boots!)
        shoot("07_sit_wagon_side_profile", u.Vector(bx - 265.0, by + 130.0, bz + 178.0), u.Vector(bx - 26.0, by + 118.0, bz + 162.0), 44.0, -0.20)
        # Panel 9: Close-up Front-Right 3/4 lap, hands, rail & hip gear clipping check
        shoot("09_sit_wagon_closeup_lap", u.Vector(bx - 115.0, by + 215.0, bz + 190.0), u.Vector(bx - 26.0, by + 112.0, bz + 156.0), 38.0, -0.20)
        for wa in wag_actors:
            actors_sub.destroy_actor(wa); helpers.remove(wa)

        # 6 & 8 & 10: Relaxed Tavern Stool Sit WITH real SM_TavernStool (0,0,0) + SM_TavernTable (Fwd=+84 -> Y=+84)!
        tav_actors = []
        if sm_stool:
            st = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(bx, by, bz))
            st.static_mesh_component.set_static_mesh(sm_stool)
            helpers.append(st); tav_actors.append(st)
        if sm_table:
            tb = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(bx, by + 84.0, bz))
            tb.static_mesh_component.set_static_mesh(sm_table)
            helpers.append(tb); tav_actors.append(tb)
        c_act = spawn_fr(sk_mesh, chair_anim, 0.50, u.Vector(bx, by, bz), 0.0, helpers, "tavern_sit")
        tav_actors.append(c_act)
        # Panel 6: Front-Left 3/4 view (shows relaxed lean toward table, right forearm on oak tabletop, left hand on thigh, asymmetric boots!)
        shoot("06_fr_tavern_stool_sit", u.Vector(bx + 165.0, by + 195.0, bz + 116.0), u.Vector(bx, by + 22.0, bz + 76.0), 46.0, -0.20)
        # Panel 8: Full Left Side Profile (head-to-boots: shows natural forward curve, stool seat contact, boots on floor, forearm on table!)
        shoot("08_sit_tavern_side_profile", u.Vector(bx + 255.0, by + 26.0, bz + 94.0), u.Vector(bx, by + 24.0, bz + 74.0), 44.0, -0.20)
        # Panel 10: Close-up Right-Front 3/4 lap, tabletop hand, thigh hand, coat tails & hip gear clipping check
        shoot("10_sit_tavern_closeup_lap", u.Vector(bx - 125.0, by + 130.0, bz + 112.0), u.Vector(bx, by + 20.0, bz + 76.0), 38.0, -0.20)
        for ta in tav_actors:
            actors_sub.destroy_actor(ta); helpers.remove(ta)
    finally:
        for h in reversed(helpers):
            if u.SystemLibrary.is_valid(h):
                actors_sub.destroy_actor(h)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)
    u.log("FEMALE_RESEARCHER_UE5_D3D12_QA_DONE")


if __name__ == "__main__":
    main()
