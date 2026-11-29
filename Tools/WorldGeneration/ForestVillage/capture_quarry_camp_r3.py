"""Read-only 12-view Dual-State (Ruined + Restored) D3D12 GPU offscreen visual QA capture for QuarryCamp-R3.

Mounts published /Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry into /Game/GameMaps/L_ForestPathVillage
at exact AForestVillageRegion::QuarryOrigin (-48400, 29000, 1358.3344, Yaw=+90 deg) in memory (NEVER saves!).
  - Captures 5 Ruined views (default baked state)
  - Toggles QuarryCamp_Compound in memory to Restored (hides Ruin, shows Restored + activates VFX + spawns preview
    double door leaves at exact Workshop & Shelter hinge sockets!) and captures 7 Restored exterior + interior views!

Outputs 12 PNGs + capture-manifest.json into: F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryCamp-R3/
"""
import json
import math
import os
import struct
from pathlib import Path

import unreal as u

OUT_DIR = Path(os.environ.get(
    "FPS_QUARRY_CAMP_R3_REVIEW_DIR",
    "F:/FPSGAMEData/ArtReviews/HillsForestPath/QuarryCamp-R3",
))
TER_I16 = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/QuarryPerimeter-R3/Terrain/region.i16")
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
QUARRY_MAP = "/Game/ForestPathStudy/VillageRegion/Quarry/L_ForestQuarry"
SCRATCH_PKG = "/Game/ForestPathStudy/VillageRegion/Quarry/ReviewScratch_CampR3Tmp"

QUARRY_CX_CM = -48400.0
QUARRY_CY_CM = 29000.0
QUARRY_CZ_CM = 1358.3344383239746

MW_XY = (-1240.0, -1440.0)
MW_YAW = -102.0
WS_XY = (860.0, -1220.0)
WS_YAW = 96.0

save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
lib = u.EditorAssetLibrary


def build_gz_cm():
    heights = struct.unpack("<" + str(1025 * 1025) + "h", TER_I16.read_bytes())

    def gz_world(x_cm: float, y_cm: float) -> float:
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

    def gz_local(lx_cm: float, ly_cm: float) -> float:
        return gz_world(QUARRY_CX_CM - ly_cm, QUARRY_CY_CM + lx_cm) - QUARRY_CZ_CM

    return gz_world, gz_local


def q_to_world(lx: float, ly: float, lz: float) -> u.Vector:
    # QuarryOrigin Yaw = +90 deg: WorldX = CX - ly, WorldY = CY + lx, WorldZ = CZ + lz
    return u.Vector(QUARRY_CX_CM - ly, QUARRY_CY_CM + lx, QUARRY_CZ_CM + lz)


def bldg_to_world(origin_xy, origin_z, yaw_deg, bx, by, bz) -> u.Vector:
    r = math.radians(yaw_deg)
    ca, sa = math.cos(r), math.sin(r)
    lx = origin_xy[0] + bx * ca - by * sa
    ly = origin_xy[1] + bx * sa + by * ca
    lz = origin_z + bz
    return q_to_world(lx, ly, lz)


def toggle_compound_state(compound, repaired: bool):
    TAG_RUIN = "QuarryCamp.Ruin"
    TAG_RESTORED = "QuarryCamp.Restored"
    for comp in compound.get_components_by_class(u.SceneComponent):
        ctags = set(map(str, comp.get_editor_property("component_tags")))
        is_ruin = TAG_RUIN in ctags
        is_rest = TAG_RESTORED in ctags
        if not (is_ruin or is_rest):
            continue
        show = (is_rest if repaired else is_ruin)
        comp.set_visibility(show)
        comp.set_hidden_in_game(not show)
        if isinstance(comp, u.NiagaraComponent):
            if show:
                if hasattr(comp, "activate"):
                    comp.activate(True)
            else:
                if hasattr(comp, "deactivate"):
                    comp.deactivate()


def spawn_preview_doors(compound):
    """Spawn temporary static door-leaf actors matching UQuarryQuestSubsystem::SyncCampDoors (opened 82 deg inward)."""
    spawned = []
    specs = [
        ("SM_QRY_MasonWorkshop", u.Vector(0.0, 316.0, 16.5), 120.0,
         "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_WorkshopDoor_L",
         "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_WorkshopDoor_R"),
        ("SM_QRY_WorkerShelter", u.Vector(0.0, 376.0, 16.5), 72.0,
         "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_ShelterDoor_L",
         "/Game/ForestPathStudy/VillageRegion/Quarry/Arch/SM_QRY_ShelterDoor_R"),
    ]
    inward_q = u.Rotator(roll=0.0, pitch=0.0, yaw=-90.0).quaternion()
    for bname, local_pos, half_y, lpath, rpath in specs:
        bcomp = None
        for smc in compound.get_components_by_class(u.StaticMeshComponent):
            if smc.static_mesh and smc.static_mesh.get_name() == bname:
                bcomp = smc
                break
        if not bcomp:
            continue
        wloc = bcomp.get_world_location()
        wrot = bcomp.get_world_rotation()
        ctf = u.Transform(location=wloc, rotation=wrot, scale=u.Vector(1.0, 1.0, 1.0))
        door_loc = ctf.transform_location(local_pos)
        door_q = wrot.quaternion() * inward_q
        door_tf = u.Transform(location=door_loc, rotation=door_q.rotator(), scale=u.Vector(1.0, 1.0, 1.0))
        for side_y, open_yaw, mpath in ((-half_y, -82.0, lpath), (half_y, 82.0, rpath)):
            sm = u.load_asset(mpath)
            if not sm:
                continue
            hinge_loc = door_tf.transform_location(u.Vector(0.0, side_y, 0.0))
            leaf_rot = (door_q * u.Rotator(roll=0.0, pitch=0.0, yaw=open_yaw).quaternion()).rotator()
            act = actors_sub.spawn_actor_from_class(u.StaticMeshActor, hinge_loc, leaf_rot)
            act.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
            act.static_mesh_component.set_static_mesh(sm)
            spawned.append(act)
    return spawned


def spawn_preview_chisel_worker(gz_local):
    """Spawn temporary Role 1 Stonemason (body + head + workwear + hammer + chisel) at exact R6 stand spot (-343.7, -1096.2)
    frozen at exact impact frame fi=18 (0.600 s) of A_QRY_ChiselStone_Loop with runtime-exact HammerInHandR & ChiselInHandL!"""
    spawned = []
    ops_json = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryCamp-R1/authored-quarry-ops-r1.json")
    if not ops_json.exists():
        return spawned
    ops = json.loads(ops_json.read_text(encoding="utf-8"))
    body_sk = u.load_asset("/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body")
    head_sk = u.load_asset("/Game/Characters/VillageMasterArtisan/SK_MasterArtisan_Head")
    wear_sk = u.load_asset("/Game/Characters/VillageMasterArtisan/SK_MasterArtisan_Workwear")
    cov_mat = u.load_asset("/Game/Characters/VillageBlacksmithNPC20261118/BodyOutfit/Materials/M_Smith_Covered")
    chisel_anim = u.load_asset("/Game/ForestPathStudy/VillageRegion/Quarry/Animations/A_QRY_ChiselStone_Loop")
    hammer_sm = u.load_asset("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_MasonHammer")
    chisel_sm = u.load_asset("/Game/ForestPathStudy/VillageRegion/Quarry/Transport/SM_QRY_MasonChisel")
    if not (body_sk and chisel_anim and hammer_sm and chisel_sm):
        return spawned

    # Exact R6 Role 1 stand position (-343.7, -1096.2) & +2.8 cm boot-sole lift synced to QuarryWorkerActor.cpp (-85.2 cm)!
    station_z = gz_local(-420.0, -1080.0)
    worker_z = gz_local(-343.7, -1096.2) + 2.8
    worker_loc = q_to_world(-343.7, -1096.2, worker_z)
    body_rot = u.Rotator(roll=0.0, pitch=0.0, yaw=168.0)

    # Spawn live SkeletalMeshActors for Body + Head + Workwear frozen at fi=18 (0.600 s) to visually inspect leg/apron clearance!
    for idx_m, sk in enumerate((body_sk, head_sk, wear_sk)):
        if not sk:
            continue
        sa = actors_sub.spawn_actor_from_class(u.SkeletalMeshActor, worker_loc, body_rot)
        smc = sa.skeletal_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_skeletal_mesh_asset(sk)
        if idx_m == 0 and cov_mat:
            for mi in range(smc.get_num_materials()):
                smc.set_material(mi, cov_mat)
        smc.set_animation_mode(u.AnimationMode.ANIMATION_SINGLE_NODE)
        smc.set_animation(chisel_anim)
        smc.set_position(18.0 / 30.0, False)
        smc.set_play_rate(0.0)
        smc.set_cast_shadow(True)
        spawned.append(sa)

    # Evaluate exact fi=18 (0.600s) component-space bone transforms via AnimPoseExtensions + compose with BodyWorldTf!
    pose_opts = u.AnimPoseEvaluationOptions()
    pose_opts.optional_skeletal_mesh = body_sk
    pose_opts.evaluation_type = u.AnimDataEvalType.RAW
    pose_opts.should_retarget = False
    pose = u.AnimPoseExtensions.get_anim_pose_at_time(chisel_anim, 18.0 / 30.0, pose_opts)
    body_world_tf = u.Transform(location=worker_loc, rotation=body_rot, scale=u.Vector(1.0, 1.0, 1.0))

    # Compose exact C++ UpdateDynamicToolTransform(): ToolWorld = ToolInHand * (BoneCS * BodyWorld)
    def attach_tool(sock_name, cfg, mesh):
        bone_cs_tf = u.AnimPoseExtensions.get_bone_pose(pose, sock_name, u.AnimPoseSpaces.WORLD)
        hand_tf = u.MathLibrary.compose_transforms(bone_cs_tf, body_world_tf)
        p = cfg["pos_cm"]
        q = cfg["quat_xyzw"]
        loc_tf = u.Transform(
            location=u.Vector(float(p[0]), float(p[1]), float(p[2])),
            rotation=u.Quat(float(q[0]), float(q[1]), float(q[2]), float(q[3])).rotator(),
            scale=u.Vector(1.0, 1.0, 1.0),
        )
        world_tf = u.MathLibrary.compose_transforms(loc_tf, hand_tf)
        u.log(
            f"[CAMP-R3-QA-TOOL] {sock_name} bone_cs={bone_cs_tf.translation} "
            f"hand_w={hand_tf.translation} tool_w={world_tf.translation} "
            f"block_top={q_to_world(-398.5, -1084.6, station_z + 106.0)}"
        )
        t_act = actors_sub.spawn_actor_from_class(u.StaticMeshActor, world_tf.translation, world_tf.rotation.rotator())
        t_act.set_actor_hidden_in_game(False)
        smc = t_act.static_mesh_component
        smc.set_mobility(u.ComponentMobility.MOVABLE)
        smc.set_static_mesh(mesh)
        smc.set_visibility(True, True)
        smc.set_hidden_in_game(False, True)
        smc.set_cast_shadow(True)
        spawned.append(t_act)
        return world_tf

    ham_w = attach_tool("hand_r", ops["hammer_in_hand_r"], hammer_sm)
    chis_w = attach_tool("hand_l", ops["chisel_in_hand_l"], chisel_sm)
    ham_face_w = ham_w.transform_location(u.Vector(6.3, 0.0, 21.5))
    chis_butt_w = chis_w.transform_location(u.Vector(0.0, 0.0, 12.5))
    chis_tip_w = chis_w.transform_location(u.Vector(0.0, 0.0, -12.1))
    u.log(
        f"[CAMP-R3-QA-IMPACT] ham_face_to_butt_cm={(ham_face_w - chis_butt_w).length():.4f} | "
        f"chis_tip_z_above_station={chis_tip_w.z - (QUARRY_CZ_CM + station_z):.2f} cm (block_top=106.00 cm)"
    )
    return spawned


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    gz_world, gz_local = build_gz_cm()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError("Failed loading L_ForestPathVillage")

    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "foliage.LODDistanceScale 2.0")

    all_actors = actors_sub.get_all_level_actors()
    region = next((a for a in all_actors if isinstance(a, u.ForestVillageRegion)), None)

    q_origin = region.get_editor_property("quarry_origin") if region else u.Vector(QUARRY_CX_CM, QUARRY_CY_CM, QUARRY_CZ_CM)
    u.log(f"[CAMP-R3-QA-ORIGIN] q_origin={q_origin} const=({QUARRY_CX_CM}, {QUARRY_CY_CM}, {QUARRY_CZ_CM})")
    q_tf = u.Transform(
        location=u.Vector(float(q_origin.x), float(q_origin.y), float(q_origin.z)),
        rotation=u.Rotator(roll=0.0, pitch=0.0, yaw=90.0),
        scale=u.Vector(1.0, 1.0, 1.0),
    )
    q_stream = u.EditorLevelUtils.add_level_to_world_with_transform(
        world, QUARRY_MAP, u.LevelStreamingAlwaysLoaded, q_tf,
    )
    if not q_stream:
        raise RuntimeError("Could not attach L_ForestQuarry sublevel for capture!")

    compound = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "QuarryCamp_Compound"), None)
    if not compound:
        raise RuntimeError("QuarryCamp_Compound not found after mounting L_ForestQuarry!")

    # Read exact runtime building Z origins from the compound itself!
    mw_z, ws_z = 0.0, 0.0
    for smc in compound.get_components_by_class(u.StaticMeshComponent):
        if smc.static_mesh:
            nm = smc.static_mesh.get_name()
            if nm == "SM_QRY_MasonWorkshop":
                mw_z = float(smc.get_editor_property("relative_location").z)
            elif nm == "SM_QRY_WorkerShelter":
                ws_z = float(smc.get_editor_property("relative_location").z)

    # Crisp mid-morning daylight angled cleanly onto BOTH Workshop and Shelter facades (never saved!)
    helpers = []
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-48.0, yaw=-38.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(5.8)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_intensity(2.6)

    sky_fill = actors_sub.spawn_actor_from_class(u.SkyLight, u.Vector(QUARRY_CX_CM, QUARRY_CY_CM, 5000.0))
    sky_fill.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    sky_fill.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sky_fill.light_component.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
    sky_fill.light_component.set_intensity(2.4)
    helpers.append(sky_fill)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, q_to_world(0, -3400, 600))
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
    pp.set_editor_property("auto_exposure_bias", 0.55)
    cc.set_editor_property("post_process_settings", pp)

    def qloc(lx, ly, dz=185.0):
        return q_to_world(lx, ly, gz_local(lx, ly) + dz)

    ruined_views = [
        ("01_ruined_overview",           qloc(-220.0, -3700.0, 1550.0), qloc(-120.0, -1100.0, 180.0), 78.0),
        ("02_ruined_workshop_closeup",   qloc(-120.0, -1820.0,  260.0), bldg_to_world(MW_XY, mw_z, MW_YAW, 0.0, 140.0, 220.0), 74.0),
        ("03_ruined_shelter_closeup",    qloc(-260.0, -1620.0,  280.0), bldg_to_world(WS_XY, ws_z, WS_YAW, 0.0, 160.0, 290.0), 76.0),
        ("04_ruined_derrick_shattered",  qloc( 120.0, -2240.0,  210.0), qloc(760.0, -1960.0, 120.0), 74.0),
        ("05_ruined_gate_approach",      qloc(  60.0, -3380.0,  240.0), qloc(  0.0, -2100.0, 160.0), 78.0),
    ]

    restored_views = [
        ("06_restored_overview",               qloc(-220.0, -3700.0, 1550.0), qloc(-120.0, -1100.0, 180.0), 78.0),
        ("07_restored_workshop_front",         qloc(-280.0, -1620.0,  195.0), bldg_to_world(MW_XY, mw_z, MW_YAW, 0.0, 260.0, 175.0), 76.0),
        ("08_restored_workshop_interior_forge", bldg_to_world(MW_XY, mw_z, MW_YAW, 120.0, 180.0, 180.0),
                                               bldg_to_world(MW_XY, mw_z, MW_YAW, -420.0, -10.0, 165.0), 82.0),
        ("09_restored_shelter_exterior",       qloc(-260.0, -1620.0,  280.0), bldg_to_world(WS_XY, ws_z, WS_YAW, 0.0, 160.0, 290.0), 76.0),
        ("10_restored_shelter_hearth_closeup", bldg_to_world(WS_XY, ws_z, WS_YAW, -105.0, -55.0, 125.0),
                                               bldg_to_world(WS_XY, ws_z, WS_YAW, -310.0,  38.0,  62.0), 68.0),
        ("11_restored_chisel_station_apron",   qloc(-120.0, -1240.0,  190.0), qloc(-440.0, -1060.0, 95.0), 72.0),
        ("12_restored_workshop_interior_bench", bldg_to_world(MW_XY, mw_z, MW_YAW, -90.0, 210.0, 180.0),
                                               bldg_to_world(MW_XY, mw_z, MW_YAW,  140.0, -240.0, 125.0), 82.0),
        ("13_restored_gate_trough_booth",      qloc(  20.0, -3050.0,  220.0), qloc(  0.0, -2220.0, 130.0), 82.0),
        ("14_restored_western_pit_derrick",    qloc(-260.0,  -460.0,  340.0), qloc(-1120.0, 40.0, 120.0), 80.0),
        ("15_chisel_impact_side_closeup",      q_to_world(-410.0, -830.0, gz_local(-420.0, -1080.0) + 128.0),
                                               q_to_world(-382.0, -1088.0, gz_local(-420.0, -1080.0) + 88.0), 62.0),
        ("16_restored_workshop_east_wall",     bldg_to_world(MW_XY, mw_z, MW_YAW, 120.0,  90.0, 175.0),
                                               bldg_to_world(MW_XY, mw_z, MW_YAW, 445.0, -170.0, 145.0), 78.0),
        ("17_r6_shelter_porch_steps_barrel_ramp",
                                               qloc( 110.0, -1620.0, 215.0),
                                               bldg_to_world(WS_XY, ws_z, WS_YAW, -165.0, 485.0, 25.0), 72.0),
        ("18_r6_workshop_steps_weathering",    qloc(-640.0, -1580.0, 155.0),
                                               bldg_to_world(MW_XY, mw_z, MW_YAW,   0.0, 415.0, 40.0), 68.0),
    ]

    exported = []
    preview_doors = []
    preview_worker = []
    try:
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, qloc(0.0, -1600.0, 700.0), 128)

        # Phase A: Capture 5 Ruined Views
        toggle_compound_state(compound, repaired=False)
        for name, eye, target, fov in ruined_views:
            cc.fov_angle = fov
            cap.set_actor_location(eye, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, target), False)
            pp.set_editor_property("auto_exposure_bias", 1.15 if "shelter" in name else 0.55)
            cc.set_editor_property("post_process_settings", pp)
            for _ in range(6):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), name + ".png")
            exported.append({"state": "Ruined", "name": name, "file": str(OUT_DIR / (name + ".png"))})
            u.log(f"[CAMP-R3-QA] Exported {name}.png")

        # Phase B: Toggle to Restored + Preview Interactive Doors & Impact-Frame Chisel Tools!
        toggle_compound_state(compound, repaired=True)
        preview_doors = spawn_preview_doors(compound)
        for name, eye, target, fov in restored_views:
            if name == "15_chisel_impact_side_closeup" and not preview_worker:
                preview_worker = spawn_preview_chisel_worker(gz_local)
            elif name != "15_chisel_impact_side_closeup" and preview_worker:
                for w in preview_worker:
                    actors_sub.destroy_actor(w)
                preview_worker = []
            cc.fov_angle = fov
            cap.set_actor_location(eye, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, target), False)
            # Slightly brighten interior exposure so indoor forge/hearth/table details read clearly
            is_int = ("interior" in name) or ("hearth" in name) or ("east_wall" in name)
            pp.set_editor_property("auto_exposure_bias", 1.25 if is_int else 0.55)
            cc.set_editor_property("post_process_settings", pp)
            for _ in range(8):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), name + ".png")
            exported.append({"state": "Restored", "name": name, "file": str(OUT_DIR / (name + ".png"))})
            u.log(f"[CAMP-R3-QA] Exported {name}.png")
    finally:
        for w in preview_worker:
            actors_sub.destroy_actor(w)
        for d in preview_doors:
            actors_sub.destroy_actor(d)
        for h in reversed(helpers):
            actors_sub.destroy_actor(h)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)

    (OUT_DIR / "capture-manifest.json").write_text(json.dumps(exported, indent=2), encoding="utf-8")
    print("QUARRY_CAMP_R3_QA_CAPTURE_OK", len(exported), flush=True)


if __name__ == "__main__":
    main()
