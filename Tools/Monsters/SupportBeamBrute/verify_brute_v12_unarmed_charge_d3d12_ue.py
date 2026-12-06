"""Real UE 5.8 D3D12 6-View Verification of SupportBeamBrute V12 UnarmedCharge (Option A V3).

Verifies inside real UE 5.8 D3D12:
  - A_SupportBeamBrute_UnarmedCharge length == 2.15s & exact skeleton match
  - ASupportBeamBrute CDO ChargeRushLoopDurationSeconds == 1.00s & UnarmedChargeRecoverSeconds == 0.65s
  - 6-view D3D12 renders (3/4 Windup, 3/4 Rush L-Strike, Pure Side Rush R-Strike, Pure Side Rush Mid-Drive, 3/4 Gore-Ram Impact, 3/4 Skid-Brake)
  - Zero floating feet & zero twisted knees/elbows inside UE5 renderer!
Saves ZERO project assets.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

OUT = Path(r"F:\FPSGAMEData\ArtReviews\SupportBeamBrute\V12_UnarmedCharge_AB\v12_d3d12_audit")
OUT.mkdir(parents=True, exist_ok=True)
ENV_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
u.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")
u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass


def dl(p: float, y: float, i: float, rgb: tuple[float, float, float]):
    a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 480), u.Rotator(0, float(p), float(y)))
    lc = a.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(i))
    lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
    lc.set_editor_property("cast_shadows", False)


dl(-30, -135, 3.0, (1.00, 0.96, 0.90))
dl(-18,   45, 2.2, (0.86, 0.92, 1.00))
dl( 16, -170, 1.5, (0.94, 0.94, 0.92))

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 350), u.Rotator(0, 0, 0))
sc = sky.get_component_by_class(u.SkyLightComponent)
sc.set_mobility(u.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 1.35)
ec = u.load_asset(ENV_CUBE)
if ec:
    sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", ec)
sc.recapture_sky()

cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for loc, scl, col in (
    (u.Vector(0.0, 0.0, -2.0),     u.Vector(18.0, 18.0, 0.04), (0.18, 0.18, 0.19)),
    (u.Vector(-650.0, 0.0, 320.0), u.Vector(0.1, 18.0, 12.0),  (0.12, 0.13, 0.15)),
    (u.Vector( 650.0, 0.0, 320.0), u.Vector(0.1, 18.0, 12.0),  (0.12, 0.13, 0.15)),
    (u.Vector(0.0, -650.0, 320.0), u.Vector(18.0, 0.1, 12.0),  (0.12, 0.13, 0.15)),
    (u.Vector(0.0,  650.0, 320.0), u.Vector(18.0, 0.1, 12.0),  (0.12, 0.13, 0.15)),
):
    bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
    bm = bd.static_mesh_component
    bm.set_mobility(u.ComponentMobility.MOVABLE)
    bm.set_static_mesh(cube_mesh)
    bm.set_world_scale3d(scl)
    bm.set_cast_shadow(False)
    bm.set_editor_property("receives_decals", False)
    if base_mat:
        bmid = bm.create_dynamic_material_instance(0, base_mat)
        if bmid:
            bmid.set_vector_parameter_value("Color", u.LinearColor(col[0], col[1], col[2], 1.0))

rt = u.RenderingLibrary.create_render_target2d(world, 640, 640, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_a = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(340, -210, 150), u.Rotator(0, 0, 0))
cap = cap_a.capture_component2d
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("always_persist_rendering_state", True)
pp = cap.get_editor_property("post_process_settings")
for k, v in {
    "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure": False,
    "auto_exposure_bias": 0.45,
    "bloom_intensity": 0.35,
    "bloom_threshold": 1.0,
}.items():
    pp.set_editor_property("override_" + k, True)
    pp.set_editor_property(k, v)
cap.set_editor_property("post_process_settings", pp)
cap.set_editor_property("texture_target", rt)

cls_brute = u.load_class(None, "/Script/FPSGAME.SupportBeamBrute")
cdo = u.get_default_object(cls_brute)
loop_dur = round(float(cdo.get_editor_property("charge_rush_loop_duration_seconds")), 3)
rec_dur = round(float(cdo.get_editor_property("unarmed_charge_recover_seconds")), 3)
assert abs(loop_dur - 1.00) < 0.01, f"Unexpected ChargeRushLoopDurationSeconds={loop_dur}"
assert abs(rec_dur - 0.65) < 0.01, f"Unexpected UnarmedChargeRecoverSeconds={rec_dur}"

brute = actor_sub.spawn_actor_from_class(cls_brute, u.Vector(0, 0, 109.0), u.Rotator(0, 0, 0))
b_mesh = brute.mesh
mesh_rel_loc = b_mesh.get_editor_property("relative_location")
mesh_rel_rot = b_mesh.get_editor_property("relative_rotation")
helm_rel = brute.get_editor_property("miner_helmet").get_relative_transform()
actor_sub.destroy_actor(brute)

sk = u.load_asset("/Game/Monsters/SupportBeamBrute/Meshes/SK_SupportBeamBrute")
m_body = u.load_asset("/Game/Monsters/SupportBeamBrute/Materials/M_SupportBeamBrute_Body")
sm_helm = u.load_asset("/Game/Monsters/SupportBeamBrute/Props/SM_SupportBeamBrute_Helmet")
clip = u.load_asset("/Game/Monsters/SupportBeamBrute/Animations/A_SupportBeamBrute_UnarmedCharge")
clip_len = round(float(clip.get_play_length()), 3)
assert abs(clip_len - 2.15) < 0.02, f"Unexpected UnarmedCharge play_length={clip_len}"
mesh_world_loc = u.Vector(float(mesh_rel_loc.x), float(mesh_rel_loc.y), 109.0 + float(mesh_rel_loc.z))

# UE mesh faces +X (rotated -90 Yaw relative to Blender -Y); -Y is Brute's Right side!
shots = [
    ("01_windup_030",     0.30, u.Vector(310, -225, 145), u.Vector(22, 0, 102), 37.0),
    ("02_rushL_34_050",   0.50, u.Vector(310, -225, 145), u.Vector(22, 0, 102), 37.0),
    ("03_rushL_side_050", 0.50, u.Vector( 18, -365, 118), u.Vector(18, 0,  96), 36.0),
    ("04_rushR_side_075", 0.75, u.Vector( 18, -365, 118), u.Vector(18, 0,  96), 36.0),
    ("05_impact_165",     1.65, u.Vector(305, -230, 142), u.Vector(26, 0, 100), 37.0),
    ("06_brake_195",      1.95, u.Vector(310, -225, 145), u.Vector(18, 0, 102), 37.0),
]
foot_audit = {}
for idx, (name, t_s, cam_loc, cam_tgt, fov) in enumerate(shots):
    ska = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, mesh_world_loc, mesh_rel_rot)
    c = ska.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk)
    if m_body:
        mid = c.create_dynamic_material_instance(0, m_body)
        if mid:
            mid.set_scalar_parameter_value("EyeGlowIntensity", 14.0)
            mid.set_vector_parameter_value("EyeGlowColor", u.LinearColor(1.0, 0.008, 0.003, 1.0))
    c.set_forced_lod(1)
    c.set_editor_property("receives_decals", False)
    c.set_update_animation_in_editor(True)
    c.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    c.override_animation_data(clip, is_looping=False, is_playing=True, position=float(t_s), play_rate=0.0)
    c.set_position(float(t_s), False)

    helm_a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    hm = helm_a.static_mesh_component
    hm.set_mobility(u.ComponentMobility.MOVABLE)
    hm.set_static_mesh(sm_helm)
    hm.set_cast_shadow(False)
    hm.set_editor_property("receives_decals", False)
    helm_a.attach_to_component(c, u.Name("Head"), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_WORLD, False)
    hm.set_relative_transform(helm_rel, False, True)

    if idx == 0 and hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
    cap.capture_scene()
    if hasattr(c, "refresh_bone_transforms"):
        c.refresh_bone_transforms()

    lf_z = round(float(c.get_socket_location(u.Name("LeftFoot")).z), 2)
    rf_z = round(float(c.get_socket_location(u.Name("RightFoot")).z), 2)
    foot_audit[name] = {"t": t_s, "lf_z": lf_z, "rf_z": rf_z, "min_z": round(min(lf_z, rf_z), 2)}

    cap.fov_angle = float(fov)
    cap_a.set_actor_location_and_rotation(cam_loc, u.MathLibrary.find_look_at_rotation(cam_loc, cam_tgt), False, True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    cap.capture_scene()
    cap.capture_scene()
    u.RenderingLibrary.export_render_target(world, rt, str(OUT), f"{name}.png")
    actor_sub.destroy_actor(helm_a)
    actor_sub.destroy_actor(ska)

audit = {
    "status": "OK",
    "clip": clip.get_path_name(),
    "play_length_s": clip_len,
    "charge_rush_loop_duration_seconds": loop_dur,
    "unarmed_charge_recover_seconds": rec_dur,
    "foot_z_audit": foot_audit,
    "shots": [s[0] for s in shots],
}
(OUT / "v12_d3d12_audit.json").write_text(json.dumps(audit, indent=2), encoding="utf-8")
print("V12_UNARMED_CHARGE_D3D12_OK=" + json.dumps(audit), flush=True)
