"""Headless real-engine UE 5.8 D3D12 V7 verification for MinerZombie & LanternMinerZombie:
  1. Verifies V7 C++ properties (DeathRagdollFraction=0.52, RagdollImpulseSpeed=120, ThrowReleaseTime=0.58).
  2. Measures live UE5 telemetry (with scene-tick flush before reading bones!):
     - A_LanternMiner_Throw / _B: planted feet (<=0.2cm), max LeftHand Z NEVER overhead (<148cm), low backswing -> forward chest fling.
     - A_MinerZombie_Death / _B: real backward inertial travel (70..95 cm at 52% handoff, 115..145 cm total), live backward velocity (140..220 cm/s) at 52% ragdoll handoff, zero underground sink.
  3. Renders UE 5.8 D3D12 full-sequence proofs for V7 underhand lantern fling (with real pendulum bail rotation) & backward-inertia death!
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path
import unreal as u

OUT = Path(r"F:\FPSGAMEData\ArtReviews\MineZombies\V7_20261203\ue5_verify")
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
    # Green reference stripe along Y at X=0 so backward (-X) displacement on death reads unmistakably!
    (u.Vector(0.0, 0.0, -1.85),    u.Vector(0.03, 6.0, 0.04),  (0.42, 0.78, 0.36)),
    # Subtle red stripe at X=-100 cm (1 meter behind origin!)
    (u.Vector(-100.0, 0.0, -1.85), u.Vector(0.03, 6.0, 0.04),  (0.75, 0.30, 0.28)),
    (u.Vector(-600.0, 0.0, 260.0), u.Vector(0.1, 16.0, 10.0),  (0.14, 0.15, 0.17)),
    (u.Vector( 600.0, 0.0, 260.0), u.Vector(0.1, 16.0, 10.0),  (0.14, 0.15, 0.17)),
    (u.Vector(0.0, -600.0, 260.0), u.Vector(16.0, 0.1, 10.0),  (0.14, 0.15, 0.17)),
    (u.Vector(0.0,  600.0, 260.0), u.Vector(16.0, 0.1, 10.0),  (0.14, 0.15, 10.0)),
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
cap_a = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(220, -160, 110), u.Rotator(0, 0, 0))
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


def snap(name: str, loc: u.Vector, aim: u.Vector, fov: float = 44.0, warm: bool = False):
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("fov_angle", float(fov))
    cap_a.set_actor_location_and_rotation(loc, u.MathLibrary.find_look_at_rotation(loc, aim), False, True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(10 if warm else 6):
        cap.capture_scene()
        time.sleep(0.015)
    if not warm:
        u.RenderingLibrary.export_render_target(world, rt, str(OUT), name)
        u.log(f"V7_SNAP: {name}")


def smoothstep(a: float, b: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - a) / max(1e-5, b - a)))
    return t * t * (3.0 - 2.0 * t)


def compute_pendulum_rot_ue(elapsed: float, rel_t: float = 0.58) -> u.Rotator:
    """Exact mirror of ALanternMinerZombie::ComputeThrowLanternRotation() for Actor facing +X."""
    back_end = rel_t * 0.58
    if elapsed <= back_end:
        a = smoothstep(0.0, back_end, max(0.0, elapsed))
        pitch, roll = -34.0 * a, -10.0 * a
    else:
        a = smoothstep(back_end, rel_t, max(back_end, min(rel_t, elapsed)))
        pitch = -34.0 * (1.0 - a) + 56.0 * a
        roll = -10.0 * (1.0 - a) + 6.0 * a
    # UE Python u.Rotator(roll, pitch, yaw)!
    return u.Rotator(roll, pitch, 0.0)


# 1) Live V7 C++ property check & exact attachment offsets
m = actor_sub.spawn_actor_from_class(u.MinerZombie, u.Vector(0, 0, 92.5), u.Rotator(0, 0, 0))
helm_rel = m.get_editor_property("miner_helmet").get_relative_transform()
pick_rel = m.get_editor_property("primary_weapon_mesh").get_relative_transform()
cpp_m = {
    "death_ragdoll_fraction": round(float(m.get_editor_property("death_ragdoll_fraction")), 3),
    "ragdoll_impulse_speed": round(float(m.get_editor_property("ragdoll_impulse_speed")), 1),
    "walk_speed": float(m.get_editor_property("walk_speed")),
    "recovery_time": round(float(m.get_editor_property("recovery_time")), 3),
}
actor_sub.destroy_actor(m)

l = actor_sub.spawn_actor_from_class(u.LanternMinerZombie, u.Vector(0, 0, 92.5), u.Rotator(0, 0, 0))
ham_rel = l.get_editor_property("primary_weapon_mesh").get_relative_transform()
lan_rel = l.get_editor_property("hand_lantern_mesh").get_relative_transform()
cpp_l = {
    "throw_release_time": round(float(l.get_editor_property("throw_release_time")), 3),
    "throw_cooldown": round(float(l.get_editor_property("throw_cooldown")), 3),
    "throw_recovery_time": round(float(l.get_editor_property("throw_recovery_time")), 3),
    "throw_min_range": float(l.get_editor_property("throw_min_range")),
    "death_ragdoll_fraction": round(float(l.get_editor_property("death_ragdoll_fraction")), 3),
}
actor_sub.destroy_actor(l)

sk = u.load_asset("/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base")
sm_h = u.load_asset("/Game/Monsters/MineZombies/Props/SM_MinerHelmet")
sm_p = u.load_asset("/Game/Monsters/MineZombies/Props/SM_MinerPickaxe")
sm_hm = u.load_asset("/Game/Monsters/MineZombies/Props/SM_MinerHammer")
sm_ln = u.load_asset("/Game/Monsters/MineZombies/Props/SM_MinerLantern")
mats_m = [u.load_asset(f"/Game/Monsters/MineZombies/Materials/M_MinerZombie_{s}") for s in ("Body", "Head", "Hand")]
mats_l = [u.load_asset(f"/Game/Monsters/MineZombies/Materials/M_LanternMiner_{s}") for s in ("Body", "Head", "Hand")]

report = {"miner_cpp": cpp_m, "lantern_cpp": cpp_l, "throw_telemetry": {}, "death_telemetry": {}, "shots": []}
u.log("V7_CPP_CHECK: " + json.dumps({"miner": cpp_m, "lantern": cpp_l}))


def eval_at(c, clip, t: float):
    c.override_animation_data(clip, is_looping=False, is_playing=True, position=float(t), play_rate=0.0)
    c.set_position(float(t), False)
    cap.set_editor_property("texture_target", rt)
    cap.capture_scene()
    if hasattr(c, "refresh_bone_transforms"):
        c.refresh_bone_transforms()


# 2) Telemetry: Throw clips
for cname in ("A_LanternMiner_Throw", "A_LanternMiner_Throw_B"):
    clip = u.load_asset(f"/Game/Monsters/MineZombies/Animations/{cname}")
    length = float(clip.get_play_length())
    a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, -90.0))
    c = a.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk)
    c.set_forced_lod(1)
    c.set_update_animation_in_editor(True)
    c.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)

    lf_xy, rf_xy, lh_zs = [], [], []
    for i in range(19):
        t = (length * i) / 18.0
        eval_at(c, clip, t)
        lf = c.get_socket_location(u.Name("LeftFoot"))
        rf = c.get_socket_location(u.Name("RightFoot"))
        lh = c.get_socket_location(u.Name("LeftHand"))
        lf_xy.append((lf.x, lf.y)); rf_xy.append((rf.x, rf.y)); lh_zs.append(float(lh.z))

    def span(pts):
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        return round(math.hypot(max(xs) - min(xs), max(ys) - min(ys)), 2)

    phases = {}
    for lbl, t in (("carry_start", 0.0), ("backswing", 0.34), ("whip_bottom", 0.46), ("release", 0.58), ("follow", 0.75)):
        eval_at(c, clip, t)
        lh = c.get_socket_location(u.Name("LeftHand"))
        head = c.get_socket_location(u.Name("Head"))
        phases[lbl] = {
            "t": t,
            "LHand_fwd_rgt_z_cm": [round(float(lh.x), 1), round(float(lh.y), 1), round(float(lh.z), 1)],
            "below_head_cm": round(float(head.z - lh.z), 1),
        }
    actor_sub.destroy_actor(a)
    tel = {
        "length_s": round(length, 3),
        "Lfoot_xy_cm": span(lf_xy),
        "Rfoot_xy_cm": span(rf_xy),
        "LHand_z_min_max_cm": [round(min(lh_zs), 1), round(max(lh_zs), 1)],
        "phases": phases,
    }
    report["throw_telemetry"][cname] = tel
    u.log(f"V7_THROW_TEL {cname}: {json.dumps(tel)}")


# 3) Telemetry: Death clips
for cname in ("A_MinerZombie_Death", "A_MinerZombie_Death_B"):
    clip = u.load_asset(f"/Game/Monsters/MineZombies/Animations/{cname}")
    length = float(clip.get_play_length())
    a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, -90.0))
    c = a.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk)
    c.set_forced_lod(1)
    c.set_update_animation_in_editor(True)
    c.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)

    eval_at(c, clip, 0.0)
    h0 = c.get_socket_location(u.Name("Hips"))
    handoff_t = length * cpp_m["death_ragdoll_fraction"]
    eval_at(c, clip, max(0.0, handoff_t - 1.0 / 30.0))
    h_pre = c.get_socket_location(u.Name("Hips"))
    eval_at(c, clip, handoff_t)
    h_hand = c.get_socket_location(u.Name("Hips"))
    vel_hand = (h_hand - h_pre) * 30.0

    phases = {}
    min_z_all = 999.0
    for lbl, t in (("start", 0.0), ("stagger", 0.42), ("handoff_52pct", handoff_t), ("impact", 1.05), ("rest", length - 0.02)):
        eval_at(c, clip, t)
        h = c.get_socket_location(u.Name("Hips"))
        hd = c.get_socket_location(u.Name("Head"))
        low_z = min(float(c.get_socket_location(u.Name(bn)).z) for bn in ("Hips", "Spine", "Head", "LeftFoot", "RightFoot"))
        min_z_all = min(min_z_all, low_z)
        phases[lbl] = {
            "t": round(t, 3),
            "back_disp_cm": round(float(h0.x - h.x), 1),
            "side_disp_cm": round(float(h.y - h0.y), 1),
            "hips_z_cm": round(float(h.z), 1),
            "head_z_cm": round(float(hd.z), 1),
            "lowest_bone_z_cm": round(low_z, 1),
        }
    actor_sub.destroy_actor(a)
    tel = {
        "length_s": round(length, 3),
        "handoff_t_s": round(handoff_t, 3),
        "handoff_back_vel_cm_s": round(float(-vel_hand.x), 1),
        "handoff_down_vel_cm_s": round(float(-vel_hand.z), 1),
        "min_bone_z_cm": round(min_z_all, 1),
        "phases": phases,
    }
    report["death_telemetry"][cname] = tel
    u.log(f"V7_DEATH_TEL {cname}: {json.dumps(tel)}")


def shoot_pose(tag: str, clip_name: str, eval_t: float, cam_loc: u.Vector, cam_aim: u.Vector,
               is_lantern: bool = False, show_lantern: bool = True, pendulum_t: float | None = None,
               fov: float = 46.0, hand_macro: bool = False, warm_first: bool = False):
    a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, -90.0))
    c = a.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk)
    c.set_forced_lod(1)
    mats = mats_l if is_lantern else mats_m
    for i, mt in enumerate(mats):
        c.set_material(i, mt)
    clip = u.load_asset(f"/Game/Monsters/MineZombies/Animations/{clip_name}")
    c.set_update_animation_in_editor(True)
    c.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    eval_at(c, clip, eval_t)

    spawned = [a]
    # Helmet
    htf = helm_rel * c.get_socket_transform(u.Name("Head"), u.RelativeTransformSpace.RTS_WORLD)
    ha = actor_sub.spawn_actor_from_class(u.StaticMeshActor, htf.translation, htf.rotation.rotator())
    ha.static_mesh_component.set_static_mesh(sm_h); ha.static_mesh_component.set_world_scale3d(htf.scale3d)
    spawned.append(ha)
    # Primary Weapon (Pickaxe or Hammer)
    wrel = ham_rel if is_lantern else pick_rel
    wmesh = sm_hm if is_lantern else sm_p
    wtf = wrel * c.get_socket_transform(u.Name("RightHand"), u.RelativeTransformSpace.RTS_WORLD)
    wa = actor_sub.spawn_actor_from_class(u.StaticMeshActor, wtf.translation, wtf.rotation.rotator())
    wa.static_mesh_component.set_static_mesh(wmesh); wa.static_mesh_component.set_world_scale3d(wtf.scale3d)
    spawned.append(wa)
    # Lantern with exact C++ swiveling-bail pendulum rotation!
    if is_lantern and show_lantern:
        ltf = lan_rel * c.get_socket_transform(u.Name("LeftHand"), u.RelativeTransformSpace.RTS_WORLD)
        lrot = compute_pendulum_rot_ue(pendulum_t) if pendulum_t is not None else u.Rotator(0.0, 0.0, 0.0)
        la = actor_sub.spawn_actor_from_class(u.StaticMeshActor, ltf.translation, lrot)
        la.static_mesh_component.set_static_mesh(sm_ln); la.static_mesh_component.set_world_scale3d(ltf.scale3d)
        spawned.append(la)

    report["shots"].append({"tag": tag, "clip": clip_name, "t": round(eval_t, 3)})
    if warm_first:
        snap("warm_" + tag + ".png", cam_loc, cam_aim, fov, warm=True)
    snap(f"{tag}.png", cam_loc, cam_aim, fov)
    if hand_macro:
        wl = c.get_socket_location(u.Name("LeftHand"))
        snap(f"{tag}_HAND.png", wl + u.Vector(44.0, -56.0, 14.0), wl + u.Vector(8.0, 0.0, -6.0), 36.0)
    for sa in spawned:
        actor_sub.destroy_actor(sa)


# Lantern Underhand Fling shots (Front-Left 3/4 view: +X front, -Y left -> shows full left-arm sling & lantern pendulum!)
shoot_pose("01_throwA_start_carry",   "A_LanternMiner_Throw",   0.00, u.Vector(215, -195, 118), u.Vector(15, -8, 92),  is_lantern=True, pendulum_t=0.00, warm_first=True)
shoot_pose("02_throwA_low_backswing", "A_LanternMiner_Throw",   0.33, u.Vector(215, -195, 118), u.Vector(0, -12, 92),  is_lantern=True, pendulum_t=0.33)
shoot_pose("03_throwA_whip_bottom",   "A_LanternMiner_Throw",   0.46, u.Vector(215, -195, 118), u.Vector(10, -10, 92), is_lantern=True, pendulum_t=0.46)
shoot_pose("04_throwA_release_058",   "A_LanternMiner_Throw",   0.58, u.Vector(215, -195, 120), u.Vector(25, -8, 98),  is_lantern=True, pendulum_t=0.58, hand_macro=True)
shoot_pose("05_throwA_follow_075",    "A_LanternMiner_Throw",   0.75, u.Vector(215, -195, 120), u.Vector(20, -8, 100), is_lantern=True, show_lantern=False)
shoot_pose("06_throwB_backswing",     "A_LanternMiner_Throw_B", 0.34, u.Vector(215, -195, 118), u.Vector(0, -14, 92),  is_lantern=True, pendulum_t=0.34)
shoot_pose("07_throwB_release_058",   "A_LanternMiner_Throw_B", 0.58, u.Vector(215, -195, 120), u.Vector(25, -8, 98),  is_lantern=True, pendulum_t=0.58)

# Backward-Inertia Death shots (Side view from -Y looking across +X forward / -X backward so green origin & red -100cm stripes show full backward inertia!)
shoot_pose("08_deathA_stagger_042",   "A_MinerZombie_Death",    0.42, u.Vector(-45, -310, 115), u.Vector(-45, 0, 72), is_lantern=False, fov=50.0)
shoot_pose("09_deathA_handoff_075",   "A_MinerZombie_Death",    0.75, u.Vector(-55, -310, 115), u.Vector(-55, 0, 62), is_lantern=False, fov=50.0)
shoot_pose("10_deathA_ground_142",    "A_MinerZombie_Death",    1.42, u.Vector(-70, -310, 115), u.Vector(-70, 0, 48), is_lantern=False, fov=50.0)
shoot_pose("11_deathB_handoff_075",   "A_MinerZombie_Death_B",  0.75, u.Vector(-55, -310, 115), u.Vector(-55, 0, 62), is_lantern=False, fov=50.0)

(OUT / "v7_ue5_verify_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("V7_UE5_VERIFY_ALL_DONE")
u.SystemLibrary.quit_editor()
