"""Read-only headless D3D12 visual QA for Player 3P Bow Idle -> QuickNock -> Ready -> Draw -> Hold -> Release transition
(both Jason and Kaitlin) AND Mounted Perkins standalone bow pose + visible BP_FleshHand verification.

MUST be launched through V4.2 queue:
  powershell -File D:/FPS3D/FPSGAME/Tools/Build/Invoke-UEPython.ps1 \
      -ScriptPath D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/Stablemaster/HandsR8/verify_player_bow_transition_d3d12.py \
      -Options @("-AllowCommandletRendering", "-d3d12")
"""
import math
import sys
from pathlib import Path

TOOLS_BUILD = Path(r"D:\FPS3D\FPSGAME\Tools\Build")
if str(TOOLS_BUILD) not in sys.path:
    sys.path.insert(0, str(TOOLS_BUILD))
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__, writes=False)

import unreal as u

OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\PerkinsAndPlayerBowFix_20270101")
OUT_DIR.mkdir(parents=True, exist_ok=True)
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
SCRATCH_PKG = "/Game/ForestPathStudy/VillageRegion/_TmpPerkinsPlayerBowQA"


def run():
    world = u.EditorLoadingAndSavingUtils.load_map(VILLAGE_MAP)
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    lib = u.EditorAssetLibrary
    region = next((a for a in actors_sub.get_all_level_actors() if isinstance(a, u.ForestVillageRegion)), None)
    if not region:
        raise RuntimeError("AForestVillageRegion not found in L_ForestPathVillage")

    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-42.0, yaw=-148.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.8)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(3.0)
                slc.recapture_sky()

    for old_png in OUT_DIR.glob("*.png"):
        old_png.unlink()

    spawned = []

    def spawn_cls(cls, loc: u.Vector, rot: u.Rotator):
        act = actors_sub.spawn_actor_from_class(cls, loc, rot)
        if act:
            spawned.append(act)
        return act

    cap_actor = None
    try:
        px, py = -5050.0, 78740.0
        pz = float(region.fit_floor_decal(px, py, 0.0, 1.0).translation.z)

        # Setup SceneCapture2D
        cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
        cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        cap = cap_actor.capture_component2d
        rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cap.texture_target = rt
        cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        cap.capture_every_frame = False
        cap.capture_on_movement = False
        cap.set_editor_property("always_persist_rendering_state", True)
        cap.fov_angle = 48.0

        pp = cap.get_editor_property("post_process_settings")
        pp.set_editor_property("override_auto_exposure_method", True)
        pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
        pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
        pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
        pp.set_editor_property("override_auto_exposure_bias", True)
        pp.set_editor_property("auto_exposure_bias", 0.55)
        cap.set_editor_property("post_process_settings", pp)

        def take_shot(fname: str, cam_loc: u.Vector, look_at: u.Vector, fov: float = 48.0):
            cap.fov_angle = fov
            cap_actor.set_actor_location(cam_loc, False, True)
            cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(cam_loc, look_at), False)
            if hasattr(u, "ApartmentExteriorAuthoringTools"):
                u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, cam_loc, 64)
            for _ in range(6):
                cap.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
            print(f"QA_SHOT_SAVED: {OUT_DIR / fname}", flush=True)

        # === PART A: Perkins Mounted Bow + Visible BP_FleshHand + Witch ===
        wx, wy = px + 580.0, py + 290.0
        wz = float(region.fit_floor_decal(wx, wy, 0.0, 1.0).translation.z)
        witch_yaw = math.degrees(math.atan2(py - wy, px - wx))
        spawn_cls(u.WitchRebuiltMonster, u.Vector(wx, wy, wz + 92.0), u.Rotator(0.0, 0.0, witch_yaw))

        hx, hy = px + 470.0, py - 260.0
        hz = float(region.fit_floor_decal(hx, hy, 0.0, 1.0).translation.z)
        hand_yaw = math.degrees(math.atan2(py - hy, px - hx))
        hand_cls = u.load_class(None, "/Game/Monsters/FleshHand/BP_FleshHand.BP_FleshHand_C")
        if not hand_cls:
            raise RuntimeError("Failed to load BP_FleshHand_C!")
        hand = spawn_cls(hand_cls, u.Vector(hx, hy, hz + 102.0), u.Rotator(0.0, 0.0, hand_yaw))
        hand_mesh = hand.get_component_by_class(u.SkeletalMeshComponent)
        print(f"FLESHHAND_QA_CHECK class={hand.get_class().get_name()} sk={hand_mesh.get_skeletal_mesh_asset().get_name() if hand_mesh and hand_mesh.get_skeletal_mesh_asset() else 'NONE'}", flush=True)

        aim_yaw = math.degrees(math.atan2(wy - py, wx - px))
        horse_yaw = aim_yaw - 18.0
        mount_horse = spawn_cls(u.StableRidingHorse, u.Vector(px, py, pz + 94.0), u.Rotator(0.0, 0.0, horse_yaw))
        perkins = spawn_cls(u.VillageStablemasterMounted, u.Vector(px, py, pz + 165.0), u.Rotator(0.0, 0.0, horse_yaw))
        perkins.apply_editor_preview_pose(mount_horse, 1.0, aim_yaw, -3.0, 1.0)

        ploc = perkins.get_actor_location()
        rad = math.radians(aim_yaw)
        afwd = u.Vector(math.cos(rad), math.sin(rad), 0.0)
        aright = u.Vector(-math.sin(rad), math.cos(rad), 0.0)

        # 01: Perkins Front-3/4 Full-Draw Close-up
        take_shot(
            "01_Perkins_Hold_Front34.png",
            u.Vector(ploc.x + afwd.x * 210.0 + aright.x * 135.0, ploc.y + afwd.y * 210.0 + aright.y * 135.0, ploc.z + 45.0),
            u.Vector(ploc.x + afwd.x * 15.0, ploc.y + afwd.y * 15.0, ploc.z + 20.0),
            44.0,
        )
        # 02: Perkins Right-Arm / Right-Hand Profile Close-up
        take_shot(
            "02_Perkins_Hold_RightArmClose.png",
            u.Vector(ploc.x + afwd.x * 45.0 + aright.x * 165.0, ploc.y + afwd.y * 45.0 + aright.y * 165.0, ploc.z + 42.0),
            u.Vector(ploc.x + afwd.x * 8.0, ploc.y + afwd.y * 8.0, ploc.z + 26.0),
            40.0,
        )
        # 03: Perkins Draw 50%
        perkins.apply_editor_preview_pose(mount_horse, 0.5, aim_yaw, -3.0, 1.0)
        take_shot(
            "03_Perkins_Draw50_Front34.png",
            u.Vector(ploc.x + afwd.x * 210.0 + aright.x * 135.0, ploc.y + afwd.y * 210.0 + aright.y * 135.0, ploc.z + 45.0),
            u.Vector(ploc.x + afwd.x * 15.0, ploc.y + afwd.y * 15.0, ploc.z + 20.0),
            44.0,
        )
        # 04: Visible FleshHand + Witch + Mounted Perkins Encounter Shot
        take_shot(
            "04_Encounter_VisibleFleshHand_Witch.png",
            u.Vector(hx - 260.0, hy - 340.0, hz + 210.0),
            u.Vector((hx + wx) * 0.5, (hy + wy) * 0.5, hz + 95.0),
            56.0,
        )
        # 05: Perkins Calm Dialogue Pose
        perkins.apply_editor_preview_pose(mount_horse, 0.0, horse_yaw + 26.0, -5.0, 0.0)
        take_shot(
            "05_Perkins_Calm_Dialogue.png",
            u.Vector(ploc.x + afwd.x * 210.0 + aright.x * 140.0, ploc.y + afwd.y * 210.0 + aright.y * 140.0, ploc.z + 40.0),
            u.Vector(ploc.x, ploc.y, ploc.z + 15.0),
            44.0,
        )

        # === PART B: Player (Jason & Kaitlin) 3P Idle -> QuickNock -> Ready -> Draw -> Hold Transition QA ===
        player_stage_x, player_stage_y = px - 900.0, py - 900.0
        player_stage_z = float(region.fit_floor_decal(player_stage_x, player_stage_y, 0.0, 1.0).translation.z)
        stage_actor = spawn_cls(u.SkeletalMeshActor, u.Vector(player_stage_x, player_stage_y, player_stage_z), u.Rotator(0.0, 0.0, 0.0))
        stage_actor.tags = ["BowTransitionQA"]

        # Mesh forward is +Y (Yaw=0 -> Actor +Y is Forward, +X is Left)
        for body_name in ("Jason", "Kaitlin"):
            for step in ("Carry", "QuickNock30", "QuickNock55", "QuickNock80", "Ready", "Draw35", "Hold"):
                u.SystemLibrary.execute_console_command(
                    world, f"fps.body.AuditBowTransition BowTransitionQA {body_name} {step} 0"
                )
                # Front-Right 3/4 view (shows right arm, chest clearance & wrist clearly!)
                cam = u.Vector(player_stage_x - 125.0, player_stage_y + 165.0, player_stage_z + 138.0)
                look = u.Vector(player_stage_x - 5.0, player_stage_y + 15.0, player_stage_z + 118.0)
                take_shot(f"10_{body_name}_{step}_FrontRight34.png", cam, look, 44.0)

        print("ALL_D3D12_QA_DONE", flush=True)
    finally:
        if cap_actor:
            actors_sub.destroy_actor(cap_actor)
        for act in spawned:
            if act and u.SystemLibrary.is_valid(act):
                actors_sub.destroy_actor(act)
        if lib.does_asset_exist(SCRATCH_PKG):
            lib.delete_asset(SCRATCH_PKG)


if __name__ == "__main__":
    run()
