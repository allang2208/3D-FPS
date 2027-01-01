"""Read-only headless D3D12 visual QA for Main Quest Ch1Q4 (Mounted Perkins + Highland Longbow + Hilltop Encounter).

Run via:
  UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject -AllowCommandletRendering -d3d12 -unattended -nop4 -nosplash -run=pythonscript -script=D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage/verify_ch1q4_perkins_d3d12.py

NEVER saves any map or package! Outputs 4 shaded D3D12 PNGs to:
  F:/FPSGAMEData/ArtReviews/Ch1Q4_StablePerkins_20261213/
"""
import math
from pathlib import Path
import unreal as u

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/Ch1Q4_StablePerkins_20261213")
SCRATCH_PKG = "/Game/ForestPathStudy/VillageRegion/_TmpCh1Q4PerkinsQA"

# Exact triangulated hilltop coordinates matching VillageRebuildQuestTypes.h & VillageRebuildStableEncounter.cpp
PERKINS_XY = (-5050.0, 78740.0)
LOOSE_OFFSETS = [
    (-280.0, -340.0, 145.0),
    (-430.0,  210.0, -120.0),
    ( 190.0, -420.0,  62.0),
]
WITCH_OFFSET = (580.0, 290.0)
HAND_OFFSET  = (470.0, -260.0)


def ground_z(region, x: float, y: float) -> float:
    return float(region.fit_floor_decal(x, y, 0.0, 1.0).translation.z)


def run():
    world = u.EditorLoadingAndSavingUtils.load_map(VILLAGE_MAP)
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    lib = u.EditorAssetLibrary
    region = next((a for a in actors_sub.get_all_level_actors() if isinstance(a, u.ForestVillageRegion)), None)
    if not region:
        raise RuntimeError("AForestVillageRegion not found in L_ForestPathVillage")

    u.SystemLibrary.execute_console_command(world, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(world, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(world, "foliage.LODDistanceScale 2.5")

    # Crisp front-3/4 daylight setup so Perkins's LikenessR6 face, R5 tunic & Highland Longbow are cleanly lit (never saved)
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

    OUT_DIR.mkdir(parents=True, exist_ok=True)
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
        px, py = PERKINS_XY
        pz = ground_z(region, px, py)

        # Spawn monsters at exact encounter offsets
        wx, wy = px + WITCH_OFFSET[0], py + WITCH_OFFSET[1]
        wz = ground_z(region, wx, wy)
        witch_yaw = math.degrees(math.atan2(py - wy, px - wx))
        witch = spawn_cls(u.WitchRebuiltMonster, u.Vector(wx, wy, wz + 92.0), u.Rotator(0.0, 0.0, witch_yaw))

        hx, hy = px + HAND_OFFSET[0], py + HAND_OFFSET[1]
        hz = ground_z(region, hx, hy)
        hand_yaw = math.degrees(math.atan2(py - hy, px - hx))
        hand_cls = u.load_class(None, "/Game/Monsters/FleshHand/BP_FleshHand.BP_FleshHand_C") or u.FleshHandMonster
        hand = spawn_cls(hand_cls, u.Vector(hx, hy, hz + 88.0), u.Rotator(0.0, 0.0, hand_yaw))

        # Spawn Perkins's mount facing toward Witch/FleshHand midpoint
        aim_yaw = math.degrees(math.atan2(wy - py, wx - px))
        horse_yaw = aim_yaw - 18.0
        mount_horse = spawn_cls(
            u.StableRidingHorse,
            u.Vector(px, py, pz + 94.0),
            u.Rotator(0.0, 0.0, horse_yaw),
        )

        # Spawn 3 loose horses around Perkins
        for dx, dy, lyaw in LOOSE_OFFSETS:
            lx, ly = px + dx, py + dy
            lz = ground_z(region, lx, ly)
            spawn_cls(u.StableRidingHorse, u.Vector(lx, ly, lz + 94.0), u.Rotator(0.0, 0.0, lyaw))

        # Spawn Mounted Perkins and pose full-draw Highland Longbow archery
        perkins = spawn_cls(
            u.VillageStablemasterMounted,
            u.Vector(px, py, pz + 165.0),
            u.Rotator(0.0, 0.0, horse_yaw),
        )
        perkins.apply_editor_preview_pose(mount_horse, 1.0, aim_yaw, -3.0, 1.0)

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
        cap.fov_angle = 52.0

        pp = cap.get_editor_property("post_process_settings")
        pp.set_editor_property("override_auto_exposure_method", True)
        pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
        pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
        pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
        pp.set_editor_property("override_auto_exposure_bias", True)
        pp.set_editor_property("auto_exposure_bias", 0.55)
        cap.set_editor_property("post_process_settings", pp)

        def take_shot(fname: str, cam_loc: u.Vector, look_at: u.Vector, fov: float = 52.0):
            cap.fov_angle = fov
            cap_actor.set_actor_location(cam_loc, False, True)
            cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(cam_loc, look_at), False)
            if hasattr(u, "ApartmentExteriorAuthoringTools"):
                u.ApartmentExteriorAuthoringTools.bake_city_reflection(world, [region], SCRATCH_PKG, cam_loc, 64)
            for _ in range(6):
                cap.capture_scene()
            u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), fname)
            print(f"QA_SHOT_SAVED: {OUT_DIR / fname}")

        # Warm shader cache once at hilltop
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(
                world, [region], SCRATCH_PKG, u.Vector(px, py, pz + 600.0), 128
            )

        ploc = perkins.get_actor_location()
        rad = math.radians(horse_yaw)
        fwd = u.Vector(math.cos(rad), math.sin(rad), 0.0)
        right = u.Vector(-math.sin(rad), math.cos(rad), 0.0)

        # Shot 1: Hero 3/4 Front-Left Close-Up of Perkins Full-Draw Highland Longbow on Horseback
        cam1 = u.Vector(ploc.x + fwd.x * 235.0 - right.x * 175.0, ploc.y + fwd.y * 235.0 - right.y * 175.0, ploc.z + 55.0)
        look1 = u.Vector(ploc.x + fwd.x * 15.0, ploc.y + fwd.y * 15.0, ploc.z + 18.0)
        take_shot("01_Perkins_Mounted_BowCombat_Closeup.png", cam1, look1, 46.0)

        # Shot 2: Side-Profile Full Horse + Rider + Saddle/Stirrup + Flexed Longbow Geometry Check
        cam2 = u.Vector(ploc.x + fwd.x * 40.0 - right.x * 320.0, ploc.y + fwd.y * 40.0 - right.y * 320.0, ploc.z + 10.0)
        look2 = u.Vector(ploc.x + fwd.x * 10.0, ploc.y + fwd.y * 10.0, ploc.z - 15.0)
        take_shot("02_Perkins_Mounted_SideProfile_SaddleStirrup.png", cam2, look2, 48.0)

        # Shot 5: Macro Close-Up of Left Hand (Grafted AAA Fingers Wrapping Highland Longbow Leather Grip!)
        body_comp = perkins.mesh
        hl = body_comp.get_socket_location("middle_01_l") if body_comp.does_socket_exist("middle_01_l") else body_comp.get_socket_location("LeftHand")
        hr = body_comp.get_socket_location("middle_02_r") if body_comp.does_socket_exist("middle_02_r") else body_comp.get_socket_location("RightHand")
        aim_rad = math.radians(aim_yaw)
        afwd = u.Vector(math.cos(aim_rad), math.sin(aim_rad), 0.0)
        aright = u.Vector(-math.sin(aim_rad), math.cos(aim_rad), 0.0)
        cam5 = u.Vector(hl.x + afwd.x * 42.0 + aright.x * 34.0, hl.y + afwd.y * 42.0 + aright.y * 34.0, hl.z + 12.0)
        take_shot("05_Macro_LeftHand_BowGrip.png", cam5, hl, 36.0)

        # Shot 6: Macro Close-Up of Right Hand (Mediterranean 3-Finger String Hook + Arrow Nock!)
        if body_comp.does_socket_exist("index_03_r") and body_comp.does_socket_exist("middle_03_r"):
            ip = body_comp.get_socket_location("index_03_r")
            mp = body_comp.get_socket_location("middle_03_r")
            hr_tip = u.Vector((ip.x + mp.x) * 0.5, (ip.y + mp.y) * 0.5, (ip.z + mp.z) * 0.5)
        else:
            hr_tip = hr
        for comp in perkins.get_components_by_class(u.StaticMeshComponent):
            if "BowStringUpper" in comp.get_name():
                c_loc = comp.get_world_location()
                c_up = comp.get_up_vector()
                half_len = comp.relative_scale3d.z * 50.0
                # BowStringUpper runs from UpperTip (A) to Nock (B), so B = mid + up * half_len
                nock_w = u.Vector(c_loc.x + c_up.x * half_len, c_loc.y + c_up.y * half_len, c_loc.z + c_up.z * half_len)
                d3d = math.dist((hr_tip.x, hr_tip.y, hr_tip.z), (nock_w.x, nock_w.y, nock_w.z))
                print(f"QA_FINGER_HOOK: tip=({hr_tip.x:.2f},{hr_tip.y:.2f},{hr_tip.z:.2f}) nock=({nock_w.x:.2f},{nock_w.y:.2f},{nock_w.z:.2f}) dist_cm={d3d:.2f}")
        cam6 = u.Vector(hr_tip.x + afwd.x * 40.0 + aright.x * 32.0, hr_tip.y + afwd.y * 40.0 + aright.y * 32.0, hr_tip.z + 8.0)
        take_shot("06_Macro_RightHand_StringHook.png", cam6, hr_tip, 36.0)

        # Shot 3: Hilltop Encounter Overview (Perkins + 3 Loose Horses + Witch + FleshHand all in frame)
        cam3 = u.Vector(px - 880.0, py - 920.0, pz + 740.0)
        look3 = u.Vector(px + 220.0, py - 40.0, pz + 85.0)
        take_shot("03_Perkins_Wilderness_Encounter_Overview.png", cam3, look3, 62.0)

        # Shot 4: Calm Post-Combat Dialogue Pose (Bow lowered beside left thigh, looking toward player)
        dialogue_yaw = horse_yaw + 26.0
        perkins.apply_editor_preview_pose(mount_horse, 0.0, dialogue_yaw, -6.0, 0.0)
        cam4 = u.Vector(ploc.x + fwd.x * 225.0 + right.x * 155.0, ploc.y + fwd.y * 225.0 + right.y * 155.0, ploc.z + 42.0)
        look4 = u.Vector(ploc.x, ploc.y, ploc.z + 10.0)
        take_shot("04_Perkins_Mounted_Calm_Dialogue.png", cam4, look4, 46.0)

        # Shot 7: Macro Close-Up of Calm Dialogue Hands (Right relaxed near waist + Left gripping lowered bow)
        hl_c = body_comp.get_socket_location("middle_01_l") if body_comp.does_socket_exist("middle_01_l") else body_comp.get_socket_location("LeftHand")
        hr_c = body_comp.get_socket_location("middle_01_r") if body_comp.does_socket_exist("middle_01_r") else body_comp.get_socket_location("RightHand")
        mid_c = u.Vector((hl_c.x + hr_c.x) * 0.5, (hl_c.y + hr_c.y) * 0.5, (hl_c.z + hr_c.z) * 0.5)
        cam7 = u.Vector(mid_c.x + fwd.x * 68.0 + right.x * 46.0, mid_c.y + fwd.y * 68.0 + right.y * 46.0, mid_c.z + 12.0)
        take_shot("07_Macro_CalmHands_Dialogue.png", cam7, mid_c, 42.0)

        print(f"CH1Q4_QA_DONE: pz={pz:.1f} perkins_z={ploc.z:.1f} witch_z={wz:.1f} hand_z={hz:.1f}")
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
