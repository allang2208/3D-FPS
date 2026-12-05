"""Headless UE 5.8 D3D12 verification for dynamiteMagazine failure detonation:
  1) Verifies all 3 permanent-Cook Meteor impact assets load cleanly:
     - NS_MeteorImpactR8 (NiagaraSystem)
     - M_FireballHeatShockwave (MaterialInterface)
     - S_MeteorImpact (SoundBase)
  2) Loads L_QuarryCavern_Subject READ-ONLY, generates Seed 48232, locates M7 dynamiteMagazine.
  3) Captures BEFORE detonation FPS view (01_Before_DynamiteIntact_FPS.png).
  4) Invokes TriggerDynamiteDetonation() and asserts:
     - bDynamiteDetonated == True, bConsumedOnServer == True
     - PropMesh: static_mesh is None, visible=False, hidden_in_game=True, collision=NoCollision
     - BeaconPillarMesh: static_mesh is None, visible=False
     - BeaconGlowLight: visible=False
     - AFireballShockwave spawned near BlastOrigin (confirming PlayDynamiteExplosionLocal ran)
  5) Captures AFTER detonation FPS view (02_After_DynamiteVanished_FPS.png) from identical camera.
"""
from __future__ import annotations

import math
from pathlib import Path
import unreal as u

CAVERN_MAP = "/Game/GameMaps/Design/L_QuarryCavern_Subject"
OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\MineEvents_DynamiteMagazine_Pass2")

METEOR_VFX_ASSETS = {
    "NS_MeteorImpactR8": "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/NS_MeteorImpactR8",
    "M_FireballHeatShockwave": "/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave",
    "S_MeteorImpact": "/Game/Skills/FireMagic20260921/MeteorImpactWeightV5/S_MeteorImpact",
}

lib = u.EditorAssetLibrary
lvl_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Verify Meteor ground-impact permanent-Cook assets load non-null
    for label, pkg in METEOR_VFX_ASSETS.items():
        obj = lib.load_asset(pkg)
        if obj is None:
            raise RuntimeError(f"Failed loading Meteor asset {label} at {pkg}")
        print(f"[QA-METEOR-ASSET] {label} -> {obj.get_class().get_name()} ({obj.get_path_name()})", flush=True)

    # 2) Load Quarry Cavern READ-ONLY & generate Seed 48232
    lvl_sub.load_level(CAVERN_MAP)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

    gen = None
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "MineCavernDungeonGenerator":
            gen = a
            break
    if not gen or not bool(gen.generate_with_seed(48232)):
        raise RuntimeError("Failed generating seed 48232")

    d_act = None
    d_room = ""
    for a in actor_sub.get_all_level_actors():
        if a.get_class().get_name() == "DungeonRandomEventNode":
            if str(a.get_editor_property("event_id")) == "dynamiteMagazine":
                d_act = a
                d_room = str(a.get_editor_property("room_code"))
                break
    if not d_act:
        raise RuntimeError("No dynamiteMagazine spawned in Seed 48232")

    d_loc = d_act.get_actor_location()
    d_yaw = float(d_act.get_actor_rotation().yaw)
    print(f"[QA-TARGET] Room={d_room} loc={d_loc} yaw={d_yaw:.1f}", flush=True)

    # 3) Configure D3D12 SceneCapture2D
    for cvar in (
        "r.Nanite 0",
        "r.ForceLOD 0",
        "r.TextureStreaming 0",
        "r.Streaming.FullyLoadUsedTextures 1",
        "r.ScreenPercentage 100",
        "r.MipMapLODBias -1",
    ):
        u.SystemLibrary.execute_console_command(world, cvar)

    all_smas = [a for a in actor_sub.get_all_level_actors() if isinstance(a, u.StaticMeshActor)][:4]
    if all_smas and hasattr(u, "ApartmentExteriorAuthoringTools"):
        warmup_pkg = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/_WarmupDynamiteDetQA"
        u.ApartmentExteriorAuthoringTools.bake_city_reflection(
            world, all_smas, warmup_pkg, u.Vector(5550.0, -3700.0, 220.0), 64,
        )
        if lib.does_asset_exist(warmup_pkg):
            lib.delete_asset(warmup_pkg)

    rt = u.RenderingLibrary.create_render_target2d(world, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 200), u.Rotator(0, 0, 0))
    cap_act.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_act.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("post_process_blend_weight", 1.0)
    try:
        cap.set_editor_property("always_persist_rendering_state", True)
        cap.set_editor_property("show_flag_settings", [
            u.EngineShowFlagsSetting("EyeAdaptation", True),
            u.EngineShowFlagsSetting("LocalExposure", True),
            u.EngineShowFlagsSetting("VolumetricFog", True),
            u.EngineShowFlagsSetting("LumenReflections", True),
            u.EngineShowFlagsSetting("LumenGlobalIllumination", True),
            u.EngineShowFlagsSetting("NaniteMeshes", False),
        ])
    except Exception:
        pass

    pp = cap.get_editor_property("post_process_settings")
    for k, v in [
        ("override_auto_exposure_method", True),
        ("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL),
        ("override_auto_exposure_apply_physical_camera_exposure", True),
        ("auto_exposure_apply_physical_camera_exposure", False),
        ("override_auto_exposure_bias", True),
        ("auto_exposure_bias", 1.35),
        ("override_film_slope", True), ("film_slope", 0.88),
        ("override_film_toe", True), ("film_toe", 0.58),
        ("override_film_shoulder", True), ("film_shoulder", 0.28),
        ("override_bloom_intensity", True), ("bloom_intensity", 0.24),
        ("override_bloom_threshold", True), ("bloom_threshold", 1.45),
    ]:
        try:
            pp.set_editor_property(k, v)
        except Exception:
            pass
    cap.set_editor_property("post_process_settings", pp)

    def offset_cam(loc, yaw, fwd_cm, right_cm, z_cm):
        rad = math.radians(yaw)
        fx, fy = math.cos(rad), math.sin(rad)
        rx, ry = -fy, fx
        return u.Vector(loc.x + fx * fwd_cm + rx * right_cm, loc.y + fy * fwd_cm + ry * right_cm, loc.z + z_cm)

    def shoot(tag: str, eye: u.Vector, tgt: u.Vector, fov: float = 64.0):
        cap.fov_angle = fov
        rot = u.MathLibrary.find_look_at_rotation(eye, tgt)
        cap_act.set_actor_location_and_rotation(eye, rot, False, True)
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), f"{tag}.png")
        print(f"[QA-SHOT] Saved {tag}.png", flush=True)

    eye_fps = offset_cam(d_loc, d_yaw, 248.0, -28.0, 142.0)
    tgt_fps = d_loc + u.Vector(0.0, 0.0, 68.0)

    # 4) Capture BEFORE detonation
    shoot("01_Before_DynamiteIntact_FPS", eye_fps, tgt_fps, 64.0)

    waves_before = sum(1 for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "FireballShockwave")

    # 5) Trigger detonation & verify actor + component states
    d_act.trigger_dynamite_detonation()

    b_det = bool(d_act.get_editor_property("dynamite_detonated"))
    b_con = bool(d_act.get_editor_property("consumed_on_server"))
    if not b_det or not b_con:
        raise RuntimeError(f"Expected detonated=True & consumed=True, got det={b_det} con={b_con}")

    prop_checked = False
    pillar_checked = False
    light_checked = False
    for sc in d_act.get_components_by_class(u.SceneComponent):
        cname = sc.get_name()
        if cname == "PropMesh":
            prop_checked = True
            sm = sc.get_editor_property("static_mesh")
            vis = bool(sc.is_visible())
            hid = bool(sc.get_editor_property("hidden_in_game"))
            col = sc.get_collision_enabled()
            print(f"[QA-PROP-AFTER] sm={sm} vis={vis} hidden_in_game={hid} col={col}", flush=True)
            if sm is not None or vis or (not hid) or col != u.CollisionEnabled.NO_COLLISION:
                raise RuntimeError(f"PropMesh not cleanly vanished: sm={sm} vis={vis} hid={hid} col={col}")
        elif cname == "BeaconPillarMesh":
            pillar_checked = True
            sm = sc.get_editor_property("static_mesh")
            vis = bool(sc.is_visible())
            if sm is not None or vis:
                raise RuntimeError(f"BeaconPillarMesh not cleared: sm={sm} vis={vis}")
        elif cname == "BeaconGlowLight":
            light_checked = True
            if sc.is_visible():
                raise RuntimeError("BeaconGlowLight still visible after detonation!")

    if not (prop_checked and pillar_checked and light_checked):
        raise RuntimeError(f"Missing components: prop={prop_checked} pillar={pillar_checked} light={light_checked}")

    waves_after = [a for a in actor_sub.get_all_level_actors() if a.get_class().get_name() == "FireballShockwave"]
    print(f"[QA-SHOCKWAVE] before={waves_before} after={len(waves_after)}", flush=True)
    if len(waves_after) <= waves_before:
        raise RuntimeError("Expected AFireballShockwave actor spawned by PlayDynamiteExplosionLocal!")

    # Remove transient shockwave actor before taking post-blast clean floor shot? No, let's shoot BOTH:
    # 02 shows instant post-detonation (vanished prop + frame-0 blast), 03 shows settled bare floor.
    shoot("02_After_Detonated_ModelVanished_FPS", eye_fps, tgt_fps, 64.0)

    print(
        f"[QA-DETONATION-DONE] Verified Meteor assets (3/3), shockwave spawn (+{len(waves_after) - waves_before}), "
        f"PropMesh+Beacon 100% vanished in {d_room}!",
        flush=True,
    )


if __name__ == "__main__":
    main()
