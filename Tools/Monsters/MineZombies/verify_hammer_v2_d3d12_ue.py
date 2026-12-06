"""Real-Engine UE 5.8 D3D12 V2 Zero-Twist Verification — focuses on Attack_B full swing (f14/f16/f22/f28) + Attack & Attack_C."""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

OUT = Path(r"F:\FPSGAMEData\ArtReviews\HammerMiner\V2_20261206\ue5_verify")
OUT.mkdir(parents=True, exist_ok=True)
ENV_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass


def dl(p: float, y: float, i: float, rgb: tuple[float, float, float]):
    a = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 350), u.Rotator(0, float(p), float(y)))
    lc = a.get_component_by_class(u.DirectionalLightComponent)
    lc.set_mobility(u.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(i))
    lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
    lc.set_editor_property("cast_shadows", False)


dl(-24, -140, 3.0, (1.0, 0.96, 0.90))
dl(-12,   40, 2.2, (0.88, 0.94, 1.0))
dl( 16, -165, 1.8, (0.96, 0.95, 0.94))
dl(-18,  100, 1.8, (0.94, 0.96, 1.0))

sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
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
    (u.Vector(0.0, 0.0, -2.0),     u.Vector(16.0, 16.0, 0.04), (0.16, 0.17, 0.19)),
    (u.Vector(-600.0, 0.0, 260.0), u.Vector(0.1, 16.0, 10.0),  (0.14, 0.15, 0.17)),
    (u.Vector( 600.0, 0.0, 260.0), u.Vector(0.1, 16.0, 10.0),  (0.14, 0.15, 0.17)),
    (u.Vector(0.0, -600.0, 260.0), u.Vector(16.0, 0.1, 10.0),  (0.14, 0.15, 0.17)),
    (u.Vector(0.0,  600.0, 260.0), u.Vector(16.0, 0.1, 10.0),  (0.14, 0.15, 0.17)),
):
    bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
    bm = bd.static_mesh_component
    bm.set_static_mesh(cube_mesh)
    bm.set_world_scale3d(scl)
    bm.set_cast_shadow(False)
    if base_mat:
        bmid = bm.create_dynamic_material_instance(0, base_mat)
        if bmid:
            bmid.set_vector_parameter_value("Color", u.LinearColor(col[0], col[1], col[2], 1.0))

rt = u.RenderingLibrary.create_render_target2d(world, 768, 768, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
cap_a = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(200, -140, 110), u.Rotator(0, 0, 0))
cap = cap_a.capture_component2d
cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("always_persist_rendering_state", True)
pp = cap.get_editor_property("post_process_settings")
for k, v in {
    "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure": False,
    "auto_exposure_bias": 0.18,
    "bloom_intensity": 0.08,
}.items():
    pp.set_editor_property("override_" + k, True)
    pp.set_editor_property(k, v)
cap.set_editor_property("post_process_settings", pp)

# Pull exact attachment relative transforms from live AHammerMinerZombie
ham_a = actor_sub.spawn_actor_from_class(u.HammerMinerZombie, u.Vector(0, 0, 91.5), u.Rotator(0, 0, 0))
helm_rel = ham_a.get_editor_property("miner_helmet").get_relative_transform()
ham_rel = ham_a.get_editor_property("primary_weapon_mesh").get_relative_transform()
actor_sub.destroy_actor(ham_a)

sk = u.load_asset("/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base")
sm_helm = u.load_asset("/Game/Monsters/MineZombies/Props/SM_MinerHelmet")
sm_short = u.load_asset("/Game/Monsters/MineZombies/Props/SM_MinerShortHammer")
mats = [u.load_asset(f"/Game/Monsters/MineZombies/Materials/M_MinerZombie_{s}") for s in ("Body", "Head", "Hand")]

shots = [
    ("v2_01_attackB_f14_wind.png",    "A_HammerMiner_Attack_B", 0.233, u.Vector(145.0, -95.0, 128.0), u.Vector(0.0, -15.0, 122.0), 40.0),
    ("v2_02_attackB_f16_former.png",  "A_HammerMiner_Attack_B", 0.267, u.Vector(145.0, -95.0, 128.0), u.Vector(0.0, -15.0, 122.0), 40.0),
    ("v2_03_attackB_f22_whip.png",    "A_HammerMiner_Attack_B", 0.367, u.Vector(155.0, -105.0, 124.0), u.Vector(8.0, -8.0, 116.0), 40.0),
    ("v2_04_attackB_f28_impact.png",  "A_HammerMiner_Attack_B", 0.467, u.Vector(165.0, -115.0, 118.0), u.Vector(12.0, 0.0, 108.0), 42.0),
    ("v2_05_attackA_f28_impact.png",  "A_HammerMiner_Attack",   0.467, u.Vector(185.0, -135.0, 114.0), u.Vector(12.0, 0.0, 98.0), 44.0),
    ("v2_06_attackC_f34_slam.png",    "A_HammerMiner_Attack_C", 0.567, u.Vector(185.0, -135.0, 108.0), u.Vector(12.0, 0.0, 88.0), 44.0),
]

for idx, (fname, cname, eval_t, cam_loc, cam_aim, fov) in enumerate(shots):
    clip = u.load_asset(f"/Game/Monsters/MineZombies/Animations/{cname}")
    ska = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, -90.0))
    c = ska.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk)
    for mi_idx, mat in enumerate(mats):
        if mat:
            c.set_material(mi_idx, mat)
    c.set_forced_lod(1)
    c.set_update_animation_in_editor(True)
    c.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    c.override_animation_data(clip, is_looping=False, is_playing=True, position=float(eval_t), play_rate=0.0)
    c.set_position(float(eval_t), False)

    def mount_prop(mesh_asset, socket_name: str, rel_t: u.Transform):
        pa = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
        pm = pa.static_mesh_component
        pm.set_mobility(u.ComponentMobility.MOVABLE)
        pm.set_static_mesh(mesh_asset)
        pm.set_cast_shadow(False)
        pa.attach_to_component(c, u.Name(socket_name), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_WORLD, False)
        pm.set_relative_transform(rel_t, False, True)
        return pa

    p_helm = mount_prop(sm_helm, "Head", helm_rel)
    p_ham = mount_prop(sm_short, "RightHand", ham_rel)

    if idx == 0 and hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
        cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("fov_angle", float(fov))
    cap_a.set_actor_location_and_rotation(cam_loc, u.MathLibrary.find_look_at_rotation(cam_loc, cam_aim), False, True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(8 if idx == 0 else 5):
        cap.capture_scene()
        if hasattr(c, "refresh_bone_transforms"):
            c.refresh_bone_transforms()
        time.sleep(0.015)
    u.RenderingLibrary.export_render_target(world, rt, str(OUT), fname)

    actor_sub.destroy_actor(p_helm)
    actor_sub.destroy_actor(p_ham)
    actor_sub.destroy_actor(ska)

print("V2_UE5_D3D12_OK!")
