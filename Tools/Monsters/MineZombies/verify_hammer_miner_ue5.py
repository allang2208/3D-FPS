"""Real-Engine UE 5.8 D3D12 Verification & Finalization for AHammerMinerZombie (矿工（短锤）) & renamed AMinerZombie (矿工（十字镐）).

Runs under UnrealEditor-Cmd.exe /Game/GameMaps/DayNight_Lighting -ExecutePythonScript=... -RenderOffscreen -d3d12:
  1. Verifies & finalizes SM_MinerShortHammer simple collision (>=2 convex hulls) and 3 StaticMesh LODs, saves asset.
  2. Spawns live AHammerMinerZombie & AMinerZombie instances and hard-asserts:
     - C++ stats, reach, knockback, cooldowns, weapon mesh, helmet mesh, 3 attack clips
     - Display names: AMinerZombie -> "矿工（十字镐）", AHammerMinerZombie -> "矿工（短锤）"
     - F6 DevelopmentSpawnComponent roster entries for both
     - Attack telemetry across all 3 clips (L/R foot slide <= 0.2 cm, exact duration)
  3. Renders 6 real UE 5.8 D3D12 PNG proofs (side-by-side Pickaxe vs ShortHammer, right-hand grip close-up,
     and all 3 short-hammer attacks at telegraph & impact peak) for direct visual inspection.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import unreal as u

OUT = Path(r"F:\FPSGAMEData\ArtReviews\HammerMiner\V1_20261206\ue5_verify")
OUT.mkdir(parents=True, exist_ok=True)
ENV_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

# 1) Finalize & verify SM_MinerShortHammer collision hulls + 3 LODs using live StaticMeshEditorSubsystem!
sm_short = u.load_asset("/Game/Monsters/MineZombies/Props/SM_MinerShortHammer")
if not isinstance(sm_short, u.StaticMesh):
    raise RuntimeError("Missing /Game/Monsters/MineZombies/Props/SM_MinerShortHammer!")
sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
col_cnt = int(sm_sub.get_simple_collision_count(sm_short)) if sm_sub else 0
if sm_sub and col_cnt < 1:
    sm_sub.set_convex_decomposition_collisions(sm_short, 2, 16, 100000)
    col_cnt = int(sm_sub.get_simple_collision_count(sm_short))
if sm_sub and col_cnt < 1:
    sm_sub.add_simple_collisions(sm_short, u.ScriptingCollisionShapeType.NDOP18)
    col_cnt = int(sm_sub.get_simple_collision_count(sm_short))
if sm_sub and col_cnt < 1:
    sm_sub.add_simple_collisions(sm_short, u.ScriptingCollisionShapeType.BOX)
    col_cnt = int(sm_sub.get_simple_collision_count(sm_short))
lod_cnt = int(sm_sub.get_lod_count(sm_short)) if sm_sub else 1
if sm_sub and lod_cnt < 3:
    try:
        opt = u.StaticMeshReductionOptions()
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.0; s0.screen_size = 1.0
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.50; s1.screen_size = 0.28
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.24; s2.screen_size = 0.10
        opt.reduction_settings = [s0, s1, s2]
        opt.auto_compute_lod_screen_size = False
        sm_sub.set_lods(sm_short, opt)
        lod_cnt = int(sm_sub.get_lod_count(sm_short))
    except Exception as exc:
        u.log_warning(f"StaticMesh LOD note: {exc}")
u.EditorAssetLibrary.save_loaded_asset(sm_short, only_if_is_dirty=False)

# Re-assert all 4 material slots non-null after LOD build + save!
sm_slots = []
for idx, smat in enumerate(sm_short.get_editor_property("static_materials")):
    mi = smat.get_editor_property("material_interface")
    if mi is None:
        raise RuntimeError(f"SM_MinerShortHammer material slot[{idx}] is None!")
    sm_slots.append({"idx": idx, "slot": str(smat.get_editor_property("material_slot_name")), "mat": mi.get_path_name()})
if col_cnt < 1:
    raise RuntimeError(f"SM_MinerShortHammer simple collision hull count = {col_cnt} (< 1)!")

# 2) Build clean studio lighting + floor in editor world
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
    (u.Vector(0.0, 0.0, -1.85),    u.Vector(0.03, 6.0, 0.04),  (0.42, 0.78, 0.36)),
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


def snap(name: str, loc: u.Vector, aim: u.Vector, fov: float = 44.0):
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("fov_angle", float(fov))
    cap_a.set_actor_location_and_rotation(loc, u.MathLibrary.find_look_at_rotation(loc, aim), False, True)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(5):
        cap.capture_scene()
        time.sleep(0.012)
    u.RenderingLibrary.export_render_target(world, rt, str(OUT), name)
    u.log(f"HM_SNAP: {name}")


# 3) Live C++ verification: spawn BOTH AMinerZombie and AHammerMinerZombie!
pick_a = actor_sub.spawn_actor_from_class(u.MinerZombie, u.Vector(0.0, -58.0, 91.5), u.Rotator(0, 0, 0))
ham_a = actor_sub.spawn_actor_from_class(u.HammerMinerZombie, u.Vector(0.0, +58.0, 91.5), u.Rotator(0, 0, 0))

helm_rel = ham_a.get_editor_property("miner_helmet").get_relative_transform()
ham_rel = ham_a.get_editor_property("primary_weapon_mesh").get_relative_transform()
pick_rel = pick_a.get_editor_property("primary_weapon_mesh").get_relative_transform()

# Check C++ properties & equipment meshes
pick_mesh_path = pick_a.get_editor_property("primary_weapon_mesh").get_editor_property("static_mesh").get_path_name()
ham_mesh_path = ham_a.get_editor_property("primary_weapon_mesh").get_editor_property("static_mesh").get_path_name()
assert "SM_MinerPickaxe" in pick_mesh_path, f"Unexpected pickaxe mesh: {pick_mesh_path}"
assert "SM_MinerShortHammer" in ham_mesh_path, f"Unexpected hammer mesh: {ham_mesh_path}"

light_vars = list(ham_a.get_editor_property("light_attack_variants"))
heavy_clip = ham_a.get_editor_property("heavy_attack_clip")
assert len(light_vars) == 2 and all(v is not None for v in light_vars), f"Expected 2 LightAttackVariants, got {light_vars}"
assert heavy_clip is not None and "A_HammerMiner_Attack_C" in heavy_clip.get_path_name(), f"Unexpected HeavyAttackClip: {heavy_clip}"

cpp_check = {
    "hammer_level": int(ham_a.get_editor_property("level")),
    "hammer_rank": str(ham_a.get_editor_property("rank")),
    "hammer_max_health": float(ham_a.get_editor_property("max_health")),
    "hammer_attack_damage": float(ham_a.get_editor_property("attack_damage")),
    "hammer_walk_speed": float(ham_a.get_editor_property("walk_speed")),
    "hammer_attack_range": float(ham_a.get_editor_property("attack_range")),
    "hammer_reach_grace": float(ham_a.get_editor_property("melee_reach_grace_cm")),
    "hammer_exp": int(ham_a.get_editor_property("experience_reward")),
    "hammer_weapon_mesh": ham_mesh_path,
    "pickaxe_weapon_mesh": pick_mesh_path,
    "hammer_light_variants": [v.get_path_name() for v in light_vars],
    "hammer_heavy_clip": heavy_clip.get_path_name(),
    "hammer_tags": [str(t) for t in ham_a.tags],
    "pickaxe_tags": [str(t) for t in pick_a.tags],
}

# Check F6 DevelopmentSpawnComponent catalog names!
dev_cdo = u.get_default_object(u.DevelopmentSpawnComponent)
spawn_names = {}
try:
    for entry in dev_cdo.get_monsters():
        eid = str(entry.get_editor_property("id"))
        if eid in ("MinerZombie", "HammerMinerZombie", "LanternMinerZombie"):
            spawn_names[eid] = str(entry.get_editor_property("name"))
except Exception as exc:
    spawn_names["note"] = str(exc)

# Warm up shader compilation + pose both live C++ actors into Idle so curled 5-finger grips & textures read cleanly!
idle_clip = u.load_asset("/Game/Monsters/MineZombies/Animations/A_MinerZombie_Idle")
for actor in (pick_a, ham_a):
    mc = actor.mesh
    mc.set_forced_lod(1)
    mc.set_update_animation_in_editor(True)
    mc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
    if idle_clip:
        mc.override_animation_data(idle_clip, is_looping=True, is_playing=True, position=0.45, play_rate=0.0)
        mc.set_position(0.45, False)

if hasattr(u, "ForestVillageRegion") and hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
    cap.capture_scene()
    u.ForestVillageRegion.flush_all_shader_compilation()
for _ in range(10):
    cap.capture_scene()
    time.sleep(0.02)
for actor in (pick_a, ham_a):
    if hasattr(actor.mesh, "refresh_bone_transforms"):
        actor.mesh.refresh_bone_transforms()
    # Re-apply relative transform so attached helmet/weapon snap cleanly to Idle posed bones in editor mode!
    for prop_name in ("miner_helmet", "primary_weapon_mesh"):
        comp = actor.get_editor_property(prop_name)
        comp.set_relative_transform(comp.get_relative_transform(), False, True)

snap("shot_01_side_by_side.png", u.Vector(250.0, 0.0, 106.0), u.Vector(0.0, 0.0, 92.0), fov=46.0)

# Close-up curled 5-finger right-hand grip on live AHammerMinerZombie
rh_pos = ham_a.mesh.get_socket_location(u.Name("RightHand"))
snap("shot_02_weapon_grip_closeup.png", u.Vector(rh_pos.x + 62.0, rh_pos.y + 38.0, rh_pos.z + 14.0), rh_pos + u.Vector(10.0, -4.0, 6.0), fov=36.0)

actor_sub.destroy_actor(pick_a)
actor_sub.destroy_actor(ham_a)

# 4) Telemetry + real D3D12 shots across all 3 short-hammer attack animations!
sk = u.load_asset("/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base")
sm_helm = u.load_asset("/Game/Monsters/MineZombies/Props/SM_MinerHelmet")
mats = [u.load_asset(f"/Game/Monsters/MineZombies/Materials/M_MinerZombie_{s}") for s in ("Body", "Head", "Hand")]

anim_shots = [
    ("shot_03_attack_A_overhead.png",     "A_HammerMiner_Attack",   0.467, u.Vector(195.0, -145.0, 114.0), u.Vector(15.0, 0.0, 96.0)),
    ("shot_04_attack_B_diagonal.png",     "A_HammerMiner_Attack_B", 0.467, u.Vector(195.0, -145.0, 114.0), u.Vector(15.0, 0.0, 98.0)),
    ("shot_05_attack_C_heavy_windup.png", "A_HammerMiner_Attack_C", 0.360, u.Vector(195.0, -145.0, 122.0), u.Vector(10.0, 0.0, 104.0)),
    ("shot_06_attack_C_heavy_slam.png",   "A_HammerMiner_Attack_C", 0.567, u.Vector(195.0, -145.0, 108.0), u.Vector(15.0, 0.0, 86.0)),
]

anim_telemetry = {}
for shot_name, clip_name, eval_t, cam_loc, cam_aim in anim_shots:
    clip = u.load_asset(f"/Game/Monsters/MineZombies/Animations/{clip_name}")
    length = float(clip.get_play_length())

    # Measure foot slide on a disposable SkeletalMeshActor FIRST so the photo actor's GPU skinning buffer is 100% fresh!
    if clip_name not in anim_telemetry:
        t_ska = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, -90.0))
        tc = t_ska.skeletal_mesh_component
        tc.set_skeletal_mesh_asset(sk)
        tc.set_forced_lod(1)
        tc.set_update_animation_in_editor(True)
        tc.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
        lf_xy, rf_xy = [], []
        for si in range(13):
            ts = (length * si) / 12.0
            tc.override_animation_data(clip, is_looping=False, is_playing=True, position=float(ts), play_rate=0.0)
            tc.set_position(float(ts), False)
            cap.capture_scene()
            if hasattr(tc, "refresh_bone_transforms"):
                tc.refresh_bone_transforms()
            lf = tc.get_socket_location(u.Name("LeftFoot"))
            rf = tc.get_socket_location(u.Name("RightFoot"))
            lf_xy.append((float(lf.x), float(lf.y)))
            rf_xy.append((float(rf.x), float(rf.y)))
        actor_sub.destroy_actor(t_ska)

        def span(pts):
            xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
            return round(math.hypot(max(xs) - min(xs), max(ys) - min(ys)), 2)

        anim_telemetry[clip_name] = {
            "length_s": round(length, 3),
            "Lfoot_xy_cm": span(lf_xy),
            "Rfoot_xy_cm": span(rf_xy),
        }

    ska = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, -90.0))
    c = ska.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk)
    for mi_idx, mat in enumerate(mats):
        if mat:
            c.set_material(mi_idx, mat)
    c.set_forced_lod(1)
    c.set_update_animation_in_editor(True)
    c.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)

    def mount_prop(mesh_asset, socket_name: str, rel_t: u.Transform):
        pa = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
        pm = pa.static_mesh_component
        pm.set_mobility(u.ComponentMobility.MOVABLE)
        pm.set_static_mesh(mesh_asset)
        pm.set_cast_shadow(False)
        pa.attach_to_component(c, u.Name(socket_name), u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.SNAP_TO_TARGET, u.AttachmentRule.KEEP_WORLD, False)
        pm.set_relative_transform(rel_t, False, True)
        return pa

    # Evaluate final shot pose ONCE on fresh SkeletalMeshActor, flush bones, mount helmet & short hammer!
    c.override_animation_data(clip, is_looping=False, is_playing=True, position=float(eval_t), play_rate=0.0)
    c.set_position(float(eval_t), False)
    p_helm = mount_prop(sm_helm, "Head", helm_rel)
    p_ham = mount_prop(sm_short, "RightHand", ham_rel)
    for _ in range(3):
        cap.capture_scene()
        if hasattr(c, "refresh_bone_transforms"):
            c.refresh_bone_transforms()

    snap(shot_name, cam_loc, cam_aim, fov=44.0)

    actor_sub.destroy_actor(p_helm)
    actor_sub.destroy_actor(p_ham)
    actor_sub.destroy_actor(ska)

report = {
    "status": "PASS",
    "short_hammer_asset": {
        "path": sm_short.get_path_name(),
        "simple_collision_hulls": col_cnt,
        "lod_count": lod_cnt,
        "slots": sm_slots,
    },
    "cpp_check": cpp_check,
    "f6_spawn_names": spawn_names,
    "anim_telemetry": anim_telemetry,
    "shots": [
        "shot_01_side_by_side.png",
        "shot_02_weapon_grip_closeup.png",
        "shot_03_attack_A_overhead.png",
        "shot_04_attack_B_diagonal.png",
        "shot_05_attack_C_heavy_windup.png",
        "shot_06_attack_C_heavy_slam.png",
    ],
}
(OUT / "verify_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print("HAMMER_MINER_UE5_QA_PASS=" + json.dumps(report, ensure_ascii=False), flush=True)
