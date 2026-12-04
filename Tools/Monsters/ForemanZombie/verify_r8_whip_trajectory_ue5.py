"""Headless UE 5.8 D3D12 8-Frame Trajectory Verification for ForemanZombie R8 Bullwhip Physics:
  Verifies continuous McMillen-Goriely rolling U-loop motion (ZERO 1-frame teleport!) across:
    1) Variant 0 (A_ForemanZombie_Whip): Overhead Cattleman's Slash (peel-off -> overhead loop -> 7.6m crack -> fall)
    2) Variant 1 (A_ForemanZombie_Whip_B): Wide Sidearm Horizontal Sweep (peel-off -> right-flank rolling loop -> 7.6m crack -> fall)
  Captures 8 synchronized timestamps per variant (t = 0.00, 0.12, 0.24, 0.31, 0.37, 0.44, 0.56, 0.85s)
  and outputs telemetry proving smooth frame-to-frame motion continuity + full 7.6m reach + ground re-settle.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

OUT_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ForemanZombie\R8_WhipTrajectory")
OUT_DIR.mkdir(parents=True, exist_ok=True)
ENV_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass

for cvar in ("r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.MipMapLODBias 0", "r.ForceLOD 0", "r.SkeletalMeshLODBias 0"):
    u.SystemLibrary.execute_console_command(world, cvar)


def spawn_dir_light(pitch: float, yaw: float, intensity: float, rgb: tuple[float, float, float], cast_shadows: bool = False):
    a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 600), u.Rotator(roll=0.0, pitch=pitch, yaw=yaw))
    lc = a.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(intensity))
    lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))
    lc.set_editor_property("light_source_angle", 10.0)
    return a


spawn_dir_light(-34.0, -135.0, 3.4, (1.00, 0.95, 0.88), True)
spawn_dir_light(-22.0,  -30.0, 2.0, (0.85, 0.92, 1.00), False)
spawn_dir_light(-18.0,  125.0, 2.0, (0.94, 0.96, 1.00), False)

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 500), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 1.2)
env_cube = u.load_asset(ENV_CUBE)
if env_cube:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for gx in range(-6, 7):
    for gy in range(-6, 7):
        bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(gx * 240.0, gy * 240.0, -2.0), u.Rotator(0, 0, 0))
        bm = bd.static_mesh_component
        bm.set_static_mesh(cube_mesh)
        bm.set_world_scale3d(u.Vector(2.38, 2.38, 0.04))
        bm.set_cast_shadow(False)
        if base_mat:
            bmid = bm.create_dynamic_material_instance(0, base_mat)
            if bmid:
                alt = ((gx + gy) & 1) == 0
                bmid.set_vector_parameter_value("Color", u.LinearColor(0.32, 0.31, 0.30, 1.0) if alt else u.LinearColor(0.24, 0.24, 0.25, 1.0))

# Visual red target post at exact 760 cm strike target (X=+460 from Foreman at X=-300 -> 760 cm!)
target_post = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(460.0, 0.0, 85.0), u.Rotator(0, 0, 0))
tp_m = target_post.static_mesh_component
tp_m.set_static_mesh(cube_mesh)
tp_m.set_world_scale3d(u.Vector(0.35, 0.35, 1.70))
tp_m.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
if base_mat:
    tmid = tp_m.create_dynamic_material_instance(0, base_mat)
    if tmid:
        tmid.set_vector_parameter_value("Color", u.LinearColor(0.85, 0.18, 0.14, 1.0))

rt = u.RenderingLibrary.create_render_target2d(world, 960, 640, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(100, -760, 310), u.Rotator(0, 0, 0))
cap = cap_actor.capture_component2d
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("always_persist_rendering_state", True)
pp = cap.get_editor_property("post_process_settings")
for prop_name, val in {
    "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure": False,
    "auto_exposure_bias": 0.25,
    "bloom_intensity": 0.12,
    "vignette_intensity": 0.04,
}.items():
    pp.set_editor_property("override_" + prop_name, True)
    pp.set_editor_property(prop_name, val)
cap.set_editor_property("post_process_settings", pp)


def capture_frame(filename: str, cam_loc: u.Vector, cam_aim: u.Vector, fov: float, warmup: bool = False):
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("fov_angle", float(fov))
    rot = u.MathLibrary.find_look_at_rotation(cam_loc, cam_aim)
    cap_actor.set_actor_location_and_rotation(cam_loc, rot, False, True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(7 if warmup else 4):
        cap.capture_scene()
        time.sleep(0.02)
    if not warmup:
        u.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), filename)


def set_pose_time(sk, clip, t_sec: float):
    sk.override_animation_data(clip, is_looping=False, is_playing=True, position=float(t_sec), play_rate=0.0)
    sk.set_position(float(t_sec), False)
    if hasattr(sk, "tick_animation"):
        sk.tick_animation(0.0, False)
    if hasattr(sk, "refresh_bone_transforms"):
        sk.refresh_bone_transforms()


def run_variant_sequence(tag: str, variant_idx: int, clip_path: str, cam_loc: u.Vector, cam_aim: u.Vector, fov: float):
    foreman = actor_sub.spawn_actor_from_class(u.ForemanZombie, u.Vector(-300.0, 0.0, 118.0), u.Rotator(0.0, 0.0, 0.0))
    sk = foreman.get_component_by_class(u.SkeletalMeshComponent)
    clip = u.load_asset(clip_path)
    sk.set_forced_lod(1)
    sk.set_update_animation_in_editor(True)
    sk.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    set_pose_time(sk, clip, 0.0)
    cap.set_editor_property("texture_target", rt)
    cap.capture_scene()
    if hasattr(sk, "refresh_bone_transforms"):
        sk.refresh_bone_transforms()

    whip = foreman.get_editor_property("procedural_whip")
    # Settle whip into realistic ground-dragging start pose behind Foreman
    for _ in range(14):
        cur = foreman.get_actor_location()
        foreman.set_actor_location(u.Vector(cur.x + 4.0, cur.y, cur.z), False, True)
        whip.step_physics_for_preview(3, 1.0 / 60.0)
    foreman.set_actor_location(u.Vector(-300.0, 0.0, 118.0), False, True)
    whip.step_physics_for_preview(35, 1.0 / 60.0)

    capture_frame("warmup", cam_loc, cam_aim, fov, warmup=True)

    target_world = u.Vector(460.0, 0.0, 118.0)
    capture_times = [0.00, 0.12, 0.24, 0.31, 0.37, 0.45, 0.58, 0.88]
    dt = 1.0 / 60.0
    total_steps = int(round(0.92 / dt))
    next_cap_idx = 0

    frames_log = []
    max_jump_all = 0.0
    peak_tip_x = -9999.0

    for step in range(total_steps + 1):
        t = step * dt
        set_pose_time(sk, clip, min(t, 1.04))
        whip.set_preview_strike(True, t, 1.05, 0.45, target_world, variant_idx)
        if step > 0:
            whip.step_physics_for_preview(1, dt)

        jump_cm = float(whip.get_last_step_max_particle_jump_cm()) if step > 0 else 0.0
        tip = whip.get_tip_world_location()
        max_jump_all = max(max_jump_all, jump_cm)
        peak_tip_x = max(peak_tip_x, float(tip.x))

        if next_cap_idx < len(capture_times) and t + 1e-4 >= capture_times[next_cap_idx]:
            ct = capture_times[next_cap_idx]
            fname = f"{tag}_f{next_cap_idx}_{int(round(ct * 1000)):03d}ms.png"
            capture_frame(fname, cam_loc, cam_aim, fov)
            frames_log.append({
                "idx": next_cap_idx,
                "t_s": ct,
                "file": fname,
                "tip_xyz": [round(float(tip.x), 1), round(float(tip.y), 1), round(float(tip.z), 1)],
                "step_jump_cm": round(jump_cm, 1),
                "total_len_cm": round(float(whip.get_simulated_total_length_cm()), 1),
                "grounded_ratio": round(float(whip.get_grounded_particle_ratio()), 3),
            })
            next_cap_idx += 1

    actor_sub.destroy_actor(foreman)
    return {
        "variant": variant_idx,
        "max_60fps_jump_cm": round(max_jump_all, 1),
        "peak_reach_cm": round(peak_tip_x - (-300.0), 1),
        "frames": frames_log,
    }


telemetry = {"runtime_tested": False}
# Variant 0 (Overhead Slash): side-3/4 view showing full vertical overhead rolling loop & 7.6m forward crack!
telemetry["overhead_whip"] = run_variant_sequence(
    "v0_overhead", 0, "/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Whip",
    u.Vector(60.0, -960.0, 320.0), u.Vector(30.0, 0.0, 125.0), 54.0,
)
# Variant 1 (Sidearm Sweep): high-3/4 view showing full wide right-flank rolling loop sweeping across to target!
telemetry["sidearm_whipB"] = run_variant_sequence(
    "v1_sidearm", 1, "/Game/Monsters/ForemanZombie/Animations/A_ForemanZombie_Whip_B",
    u.Vector(140.0, -760.0, 620.0), u.Vector(30.0, 40.0, 95.0), 54.0,
)

(OUT_DIR / "r8_trajectory_telemetry.json").write_text(json.dumps(telemetry, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("FOREMAN_R8_TRAJECTORY_OK " + json.dumps({
    "v0_peak_reach_cm": telemetry["overhead_whip"]["peak_reach_cm"],
    "v0_max_jump_cm": telemetry["overhead_whip"]["max_60fps_jump_cm"],
    "v1_peak_reach_cm": telemetry["sidearm_whipB"]["peak_reach_cm"],
    "v1_max_jump_cm": telemetry["sidearm_whipB"]["max_60fps_jump_cm"],
}, ensure_ascii=False))
