"""Headless real-engine UE5 D3D12 visual QA renderer for Sovereign Arcane-Templar Heavy Plate-Robe
(ArcaneTemplarSet20261202).

Renders real UE5 PBR-shaded 3P (Jason & Kaitlin full 5-piece set + helmet/collar/stole/clasp/tasset/robe-skirt macros
+ unhelmeted neck check + optional refitted backpack) AND 1P (Body, RuneSword, M4, Super90 + live posed A_RuneSword_Idle!)
into F:/FPSGAMEData/ArtReviews/ArcaneTemplarSet20261202/d3d12_frames_{TAG}/.

Run via:
  UnrealEditor-Cmd.exe FPSGAME.uproject /Engine/Maps/Entry -run=pythonscript -script=... -RenderOffscreen -AllowCommandletRendering -d3d12
"""
import json
import os
from pathlib import Path
import time
import unreal

P = Path("D:/FPS3D/FPSGAME")
TAG = os.environ.get("AT_QA_TAG", "v1")
OUT_DIR = Path(f"F:/FPSGAMEData/ArtReviews/ArcaneTemplarSet20261202/d3d12_frames_{TAG}")
OUT_DIR.mkdir(parents=True, exist_ok=True)

BASE = "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202"
ENV_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

JASON_HEAD = "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/SKM_Jason_head_Customizable"
KAITLIN_HEAD = "/Game/Characters/ModularOutfit20260924/FemaleFaceCustomizer20261130/SKM_Kaitlin_head_Customizable"

actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

for a in list(actor_sub.get_all_level_actors()):
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass


def spawn_dir_light(pitch, yaw, intensity, rgb, cast_shadows=False, source_angle=10.0):
    a = actor_sub.spawn_actor_from_class(
        unreal.DirectionalLight,
        unreal.Vector(0.0, 0.0, 350.0),
        unreal.Rotator(roll=0.0, pitch=float(pitch), yaw=float(yaw)),
    )
    lc = a.get_component_by_class(unreal.DirectionalLightComponent)
    lc.set_mobility(unreal.ComponentMobility.MOVABLE)
    lc.set_editor_property("intensity", float(intensity))
    lc.set_editor_property("light_color", unreal.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
    lc.set_editor_property("cast_shadows", bool(cast_shadows))
    lc.set_editor_property("light_source_angle", float(source_angle))
    return a


# Calibrated aristocratic metallic + velvet studio 3-point lighting + cubemap IBL
spawn_dir_light(-22.0, -130.0, 3.0, (1.00, 0.97, 0.94), True, 11.0)
spawn_dir_light(-10.0, -45.0,  1.6, (0.88, 0.94, 1.00), False, 18.0)
spawn_dir_light(-18.0,  55.0,  2.3, (0.92, 0.96, 1.00), False, 12.0)
spawn_dir_light(-15.0, 145.0,  1.7, (0.96, 0.95, 0.94), False, 18.0)
spawn_dir_light( 32.0, -90.0,  1.5, (0.95, 0.96, 1.00), False, 24.0)

sky = actor_sub.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300), unreal.Rotator(0, 0, 0))
sc = sky.get_component_by_class(unreal.SkyLightComponent)
sc.set_mobility(unreal.ComponentMobility.MOVABLE)
sc.set_editor_property("intensity", 1.50)
env_cube = unreal.load_asset(ENV_CUBE)
if env_cube:
    sc.set_editor_property("source_type", unreal.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sc.set_editor_property("cubemap", env_cube)
sc.recapture_sky()

# Neutral medium-slate studio cyclorama so dark Raven-Obsidian velvet AND bright platinum-silver both read cleanly!
cube_mesh = unreal.load_asset("/Engine/BasicShapes/Cube")
base_mat = unreal.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
for loc, scl in (
    (unreal.Vector(0.0, 0.0, -2.0),   unreal.Vector(14.0, 14.0, 0.04)),
    (unreal.Vector(0.0, -550.0, 260.0), unreal.Vector(14.0, 0.1, 10.0)),
    (unreal.Vector(0.0,  550.0, 260.0), unreal.Vector(14.0, 0.1, 10.0)),
    (unreal.Vector(-550.0, 0.0, 260.0), unreal.Vector(0.1, 14.0, 10.0)),
    (unreal.Vector( 550.0, 0.0, 260.0), unreal.Vector(0.1, 14.0, 10.0)),
):
    bd = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, loc, unreal.Rotator(0, 0, 0))
    bm = bd.static_mesh_component
    bm.set_static_mesh(cube_mesh)
    bm.set_world_scale3d(scl)
    bm.set_cast_shadow(False)
    if base_mat:
        bmid = bm.create_dynamic_material_instance(0, base_mat)
        if bmid:
            bmid.set_vector_parameter_value("Color", unreal.LinearColor(0.16, 0.165, 0.18, 1.0))

rt_tall = unreal.RenderingLibrary.create_render_target2d(world, 768, 1024, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
rt_wide = unreal.RenderingLibrary.create_render_target2d(world, 1024, 768, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)

cap_actor = actor_sub.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0, 260, 100), unreal.Rotator(0, 0, 0))
cap = cap_actor.capture_component2d
cap.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("always_persist_rendering_state", True)
pp = cap.get_editor_property("post_process_settings")
for prop, val in {
    "auto_exposure_method": unreal.AutoExposureMethod.AEM_MANUAL,
    "auto_exposure_apply_physical_camera_exposure": False,
    "auto_exposure_bias": 0.12,
    "bloom_intensity": 0.04,
    "vignette_intensity": 0.06,
}.items():
    pp.set_editor_property("override_" + prop, True)
    pp.set_editor_property(prop, val)
cap.set_editor_property("post_process_settings", pp)


def spawn_sk(asset_path):
    mesh = unreal.load_asset(asset_path)
    if not mesh:
        raise RuntimeError(f"Failed loading SkeletalMesh: {asset_path}")
    a = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    c = a.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    c.set_forced_lod(1)  # LOD0
    c.set_update_animation_in_editor(True)
    c.set_editor_property("disable_post_process_blueprint", True)
    c.set_editor_property(
        "visibility_based_anim_tick_option",
        unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
    )
    c.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
    c.override_animation_data(None, False, False, 0.0, 1.0)
    return a, c


def spawn_sm(asset_path, parent_comp=None, socket_name=""):
    mesh = unreal.load_asset(asset_path)
    if not mesh:
        raise RuntimeError(f"Failed loading StaticMesh: {asset_path}")
    a = actor_sub.spawn_actor_from_class(unreal.StaticMeshActor, unreal.Vector(0, 0, 0), unreal.Rotator(0, 0, 0))
    c = a.static_mesh_component
    c.set_mobility(unreal.ComponentMobility.MOVABLE)
    c.set_static_mesh(mesh)
    c.set_forced_lod_model(1)  # LOD0
    if parent_comp is not None:
        a.attach_to_component(
            parent_comp,
            unreal.Name(socket_name),
            unreal.AttachmentRule.SNAP_TO_TARGET,
            unreal.AttachmentRule.SNAP_TO_TARGET,
            unreal.AttachmentRule.KEEP_RELATIVE,
            False,
        )
    return a, c


def destroy_all(actors):
    for a in actors:
        try:
            actor_sub.destroy_actor(a)
        except Exception:
            pass


def capture(filename, cam_loc, cam_aim, fov, rt, warmup=False):
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("fov_angle", float(fov))
    rot = unreal.MathLibrary.find_look_at_rotation(cam_loc, cam_aim)
    cap_actor.set_actor_location_and_rotation(cam_loc, rot, False, True)
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(12 if warmup else 8):
        cap.capture_scene()
        time.sleep(0.03)
    if not warmup:
        unreal.RenderingLibrary.export_render_target(world, rt, str(OUT_DIR), filename)
        unreal.log(f"AT_D3D12_RENDERED: {filename}")


def find_refitted_backpack(rig_name):
    pb = json.loads((P / "Content/ColdSteelData/player_body.json").read_text(encoding="utf-8-sig"))
    cfg = pb if rig_name == "Jason" else pb["body_variants"]["kaitlin"]
    candidates = []
    for pack_id, outfit in cfg.get("outfits", {}).items():
        wm = outfit.get("world_mesh_by_shirt", {}).get("ue_arcane_templar_cuirass")
        if wm:
            candidates.append((pack_id, outfit, wm))
    candidates.sort(key=lambda x: (0 if ("tactical" in x[0] or "large" in x[0] or "military" in x[0] or "assault" in x[0]) else 1, x[0]))
    if not candidates:
        return None, None, None, None, None
    pack_id, outfit, wm = candidates[0]
    rp = outfit.get("rigid_pack")
    rm = rp.get("mesh_by_shirt", {}).get("ue_arcane_templar_cuirass") if rp else None
    rloc = rp.get("location_by_shirt", {}).get("ue_arcane_templar_cuirass", rp.get("location")) if rp else None
    rquat = rp.get("rotation_quat") if rp else None
    return pack_id, wm, rm, rloc, rquat


if os.environ.get("AT_QA_SKIP_3P", "0") != "1":
    # ==============================================================================
    # PART A: 3P JASON FULL 5-PIECE ARCANE-TEMPLAR HEAVY PLATE-ROBE
    # ==============================================================================
    jason_actors = []
    jason_sk_comps = []
    head_a, head_c = spawn_sk(JASON_HEAD)
    jason_actors.append(head_a)
    jason_sk_comps.append(head_c)
    for p_ref in (
        f"{BASE}/Cuirass/Wear/Jason/SK_AT_Cuirass_Jason_world",
        f"{BASE}/Gauntlets/Wear/Jason/SK_AT_Gauntlets_Jason",
        f"{BASE}/LegArmor/Wear/Jason/SK_AT_Legs_boot_Jason",
        f"{BASE}/Boots/Wear/Jason/SK_AT_Boots_Jason",
    ):
        a, c_sk = spawn_sk(p_ref)
        jason_actors.append(a)
        jason_sk_comps.append(c_sk)
    helm_a, _ = spawn_sm(f"{BASE}/Helmet/Wear/SM_AT_Helmet_Jason", head_c, "head")
    head_c.set_visibility(False, False)
    jason_actors.append(helm_a)

    capture("_warmup.png", unreal.Vector(140, 240, 108), unreal.Vector(0, 0, 94), 38.0, rt_tall, warmup=True)

    # Full Turnaround (matches V3 Turnaround Sheet!)
    capture("d3d12_3p_01_jason_front.png",       unreal.Vector(  0.0,  285.0, 102.0), unreal.Vector(0.0, 0.0,  94.0), 38.0, rt_tall)
    capture("d3d12_3p_02_jason_3q.png",          unreal.Vector(148.0,  240.0, 106.0), unreal.Vector(0.0, 0.0,  94.0), 38.0, rt_tall)
    capture("d3d12_3p_03_jason_side.png",        unreal.Vector(280.0,    5.0, 102.0), unreal.Vector(0.0, 0.0,  94.0), 38.0, rt_tall)
    capture("d3d12_3p_04_jason_rear.png",        unreal.Vector(  0.0, -285.0, 104.0), unreal.Vector(0.0, 0.0,  94.0), 38.0, rt_tall)
    # Hero Macros (matches V3 Details Sheet 1:1!)
    capture("d3d12_3p_05_jason_helm_collar.png", unreal.Vector( 38.0,   90.0, 152.0), unreal.Vector(0.0, 2.0, 144.0), 34.0, rt_tall)
    capture("d3d12_3p_20_jason_helm_macro.png",  unreal.Vector( 24.0,   58.0, 165.0), unreal.Vector(0.0, 2.0, 160.0), 28.0, rt_tall)
    capture("d3d12_3p_06_jason_stole_clasp.png", unreal.Vector(-32.0,   92.0, 138.0), unreal.Vector(-2.0, 3.0, 132.0), 34.0, rt_tall)
    capture("d3d12_3p_07_jason_waist_robe.png",  unreal.Vector( 24.0,  148.0,  72.0), unreal.Vector(0.0, 2.0,  66.0), 38.0, rt_tall)
    capture("d3d12_3p_08_jason_rear_robe.png",   unreal.Vector( 36.0, -155.0,  72.0), unreal.Vector(0.0, -2.0, 68.0), 38.0, rt_tall)
    capture("d3d12_3p_16_jason_left_sh_cu.png",  unreal.Vector( 68.0,   76.0, 146.0), unreal.Vector(12.0, 2.0, 138.0), 32.0, rt_tall)

    # Unhelmeted neck continuity check
    helm_a.set_actor_hidden_in_game(True)
    helm_a.static_mesh_component.set_visibility(False, False)
    head_c.set_visibility(True, False)
    capture("d3d12_3p_09_jason_nohelm_neck.png", unreal.Vector( 36.0,   92.0, 154.0), unreal.Vector(0.0, 2.0, 146.0), 34.0, rt_tall)
    helm_a.set_actor_hidden_in_game(False)
    helm_a.static_mesh_component.set_visibility(True, False)
    head_c.set_visibility(False, False)

    # Backpack clearance check (if published & fitted)
    pack_id, pack_wm, pack_rm, pack_rloc, pack_rquat = find_refitted_backpack("Jason")
    if pack_wm:
        unreal.log(f"AT_D3D12_BACKPACK_CHECK: {pack_id} -> {pack_wm}")
        bp_a, bp_c = spawn_sk(pack_wm)
        jason_actors.append(bp_a)
        jason_sk_comps.append(bp_c)
        if pack_rm:
            rpa, _ = spawn_sm(pack_rm)
            if pack_rloc:
                rpa.set_actor_location(unreal.Vector(*pack_rloc), False, True)
            if pack_rquat:
                q = unreal.Quat(*pack_rquat)
                rpa.set_actor_rotation(q.rotator(), True)
            jason_actors.append(rpa)
        capture("d3d12_3p_10_jason_backpack_rear3q.png", unreal.Vector(135.0, -165.0, 128.0), unreal.Vector(0.0, -8.0, 118.0), 36.0, rt_tall)

    # REAL POSED COMBAT/STRIDE VERIFICATION (matches live PIE gameplay poses!)
    for tag_p, anim_path, t_pos, cam_p, aim_p, fov_p in (
        ("d3d12_3p_18_jason_rifle_aim_side.png",  "/Game/Characters/JasonPlayer20261003/Animations/J_MF_Rifle_Idle_ADS",   0.15, unreal.Vector(165.0,  65.0, 118.0), unreal.Vector(0.0, 0.0, 100.0), 36.0),
        ("d3d12_3p_19_jason_jog_stride_legs.png", "/Game/Characters/JasonPlayer20261003/Animations/J_MF_Unarmed_Jog_Fwd",  0.22, unreal.Vector(110.0, 130.0,  78.0), unreal.Vector(0.0, 0.0,  68.0), 38.0),
    ):
        anim_seq = unreal.load_asset(anim_path)
        if anim_seq:
            for skc in jason_sk_comps:
                try:
                    skc.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
                    skc.override_animation_data(anim_seq, True, False, float(t_pos), 1.0)
                    skc.set_position(float(t_pos), False)
                except Exception:
                    pass
            capture(tag_p, cam_p, aim_p, fov_p, rt_tall)

    destroy_all(jason_actors)

    # ==============================================================================
    # PART B: 3P KAITLIN FULL 5-PIECE ARCANE-TEMPLAR HEAVY PLATE-ROBE
    # ==============================================================================
    kaitlin_actors = []
    khead_a, khead_c = spawn_sk(KAITLIN_HEAD)
    kaitlin_actors.append(khead_a)
    for p_ref in (
        f"{BASE}/Cuirass/Wear/Kaitlin/SK_AT_Cuirass_Kaitlin_world",
        f"{BASE}/Gauntlets/Wear/Kaitlin/SK_AT_Gauntlets_Kaitlin",
        f"{BASE}/LegArmor/Wear/Kaitlin/SK_AT_Legs_boot_Kaitlin",
        f"{BASE}/Boots/Wear/Kaitlin/SK_AT_Boots_Kaitlin",
    ):
        a, _ = spawn_sk(p_ref)
        kaitlin_actors.append(a)
    khelm_a, _ = spawn_sm(f"{BASE}/Helmet/Wear/SM_AT_Helmet_Kaitlin", khead_c, "head")
    khead_c.set_visibility(False, False)
    kaitlin_actors.append(khelm_a)

    capture("d3d12_3p_11_kaitlin_front.png",      unreal.Vector(  0.0,  272.0,  98.0), unreal.Vector(0.0, 0.0,  90.0), 38.0, rt_tall)
    capture("d3d12_3p_12_kaitlin_3q.png",         unreal.Vector(140.0,  228.0, 102.0), unreal.Vector(0.0, 0.0,  90.0), 38.0, rt_tall)
    capture("d3d12_3p_13_kaitlin_rear.png",       unreal.Vector(  0.0, -272.0, 100.0), unreal.Vector(0.0, 0.0,  90.0), 38.0, rt_tall)
    capture("d3d12_3p_14_kaitlin_upper_cu.png",   unreal.Vector( 34.0,   88.0, 144.0), unreal.Vector(0.0, 2.0, 136.0), 34.0, rt_tall)
    capture("d3d12_3p_15_kaitlin_waist_robe.png", unreal.Vector( 24.0,  140.0,  68.0), unreal.Vector(0.0, 2.0,  62.0), 38.0, rt_tall)
    capture("d3d12_3p_17_kaitlin_rear_robe.png",  unreal.Vector( 34.0, -148.0,  68.0), unreal.Vector(0.0, -2.0, 64.0), 38.0, rt_tall)
    destroy_all(kaitlin_actors)


# ==============================================================================
# PART C: 1P HERO ARMS + GAUNTLETS REAL UE5 D3D12 CLOSE-UPS + LIVE RUNESWORD POSE
# ==============================================================================
def vec_norm(v):
    l = v.length()
    return v * (1.0 / l) if l > 1e-6 else unreal.Vector(0, 0, 1)


def vec_cross(a, b):
    return unreal.Vector(
        a.y * b.z - a.z * b.y,
        a.z * b.x - a.x * b.z,
        a.x * b.y - a.y * b.x,
    )


def capture_1p_rig(rig_name, views):
    sl_a, sl_c = spawn_sk(f"{BASE}/Cuirass/Sleeves/{rig_name}/SK_AT_Sleeves_{rig_name}")
    gl_a, gl_c = spawn_sk(f"{BASE}/Gauntlets/Wear/{rig_name}/SK_AT_Gauntlets_{rig_name}")
    unreal.AutomationLibrary.finish_loading_before_screenshot()

    el = gl_c.get_socket_location("lowerarm_l")
    wr = gl_c.get_socket_location("hand_l")
    mid = gl_c.get_socket_location("middle_01_l")
    idx = gl_c.get_socket_location("index_01_l")
    pnk = gl_c.get_socket_location("pinky_01_l")

    fwd = vec_norm(mid - wr)
    uln = vec_norm(pnk - idx)
    dors = vec_norm(vec_cross(uln, fwd))
    arm_mid = (el + wr) * 0.5
    hand_c = (wr + mid) * 0.5

    if os.environ.get("AT_QA_SKIP_3P", "0") == "1" and rig_name == "Body":
        capture("_warmup1p.png", arm_mid + dors * 42.0 - fwd * 8.0, arm_mid, 38.0, rt_wide, warmup=True)

    for fname, mode in views:
        if mode == "arm_dorsal":
            loc = arm_mid + dors * 42.0 - fwd * 8.0 + uln * 4.0
            aim = el * 0.30 + hand_c * 0.70
            fov = 38.0
        elif mode == "gauntlet_dorsal":
            loc = hand_c + dors * 26.0 - fwd * 4.0
            aim = hand_c
            fov = 34.0
        elif mode == "gauntlet_palmar":
            loc = hand_c - dors * 26.0 + fwd * 2.0
            aim = hand_c - fwd * 1.0
            fov = 34.0
        capture(fname, loc, aim, fov, rt_wide)

    destroy_all([sl_a, gl_a])


if os.environ.get("AT_QA_SKIP_1P", "0") != "1":
    capture_1p_rig("Body", [
        ("d3d12_1p_01_body_arm_dorsal.png",      "arm_dorsal"),
        ("d3d12_1p_02_body_gauntlet_dorsal.png", "gauntlet_dorsal"),
        ("d3d12_1p_03_body_gauntlet_palmar.png", "gauntlet_palmar"),
    ])
    capture_1p_rig("M4", [("d3d12_1p_04_m4_arm_dorsal.png", "arm_dorsal")])
    capture_1p_rig("Super90", [("d3d12_1p_05_super90_arm_dorsal.png", "arm_dorsal")])

    # LIVE POSED 1P RUNESWORD GRIP QA (mirrors V3 Details Bottom-Right + user PIE wrist check!)
    anim = unreal.EditorAssetLibrary.load_asset("/Game/Weapons/AzureRunesword20260913/A_RuneSword_Idle")
    if anim:
        sl_a, sl_c = spawn_sk(f"{BASE}/Cuirass/Sleeves/RuneSword/SK_AT_Sleeves_RuneSword")
        gl_a, gl_c = spawn_sk(f"{BASE}/Gauntlets/Wear/RuneSword/SK_AT_Gauntlets_RuneSword")
        for c in (sl_c, gl_c):
            c.set_editor_property("update_animation_in_editor", True)
            c.override_animation_data(anim, is_looping=True, is_playing=True, position=0.25, play_rate=0.0)
            c.set_position(0.25, False)
            c.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
            if hasattr(c, "refresh_bone_transforms"):
                c.refresh_bone_transforms()
        unreal.AutomationLibrary.finish_loading_before_screenshot()

        el_r = gl_c.get_socket_location("lowerarm_r")
        wr_r = gl_c.get_socket_location("hand_r")
        mid_r = gl_c.get_socket_location("middle_01_r")
        idx_r = gl_c.get_socket_location("index_01_r")
        pnk_r = gl_c.get_socket_location("pinky_01_r")
        fwd_r = vec_norm(mid_r - wr_r)
        uln_r = vec_norm(pnk_r - idx_r)
        dors_r = vec_norm(vec_cross(fwd_r, uln_r))
        cuff_c = wr_r + (el_r - wr_r) * 0.16

        loc_cu = cuff_c - dors_r * 21.0 + uln_r * 4.0 + fwd_r * 3.0
        capture("d3d12_1p_06_runesword_posed_palmar.png", loc_cu, cuff_c + fwd_r * 0.8, 30.0, rt_wide)
        aim_1p = unreal.Vector(wr_r.x - 2.0, wr_r.y + 4.0, wr_r.z + 2.0)
        loc_1p = unreal.Vector(wr_r.x - 36.0, wr_r.y - 6.0, wr_r.z + 16.0)
        capture("d3d12_1p_07_runesword_posed_both.png", loc_1p, aim_1p, 48.0, rt_wide)
        loc_dors = cuff_c + dors_r * 24.0 + (el_r - wr_r) * 0.15
        capture("d3d12_1p_08_runesword_posed_dorsal.png", loc_dors, wr_r + fwd_r * 2.0, 36.0, rt_wide)
        destroy_all([sl_a, gl_a])

    # LIVE POSED 1P AKM RIFLE-AIM REAR-INTO-CUFF ANTI-LEAK QA (exact match to user Image 2!)
    akm_anim = unreal.EditorAssetLibrary.load_asset("/Game/Weapons/AKM/A_AKM_idle")
    if akm_anim:
        sl_a, sl_c = spawn_sk(f"{BASE}/Cuirass/Sleeves/AKM/SK_AT_Sleeves_AKM")
        gl_a, gl_c = spawn_sk(f"{BASE}/Gauntlets/Wear/AKM/SK_AT_Gauntlets_AKM")
        for c in (sl_c, gl_c):
            c.set_editor_property("update_animation_in_editor", True)
            c.override_animation_data(akm_anim, is_looping=True, is_playing=True, position=0.15, play_rate=0.0)
            c.set_position(0.15, False)
            c.set_editor_property("visibility_based_anim_tick_option", unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
            if hasattr(c, "refresh_bone_transforms"):
                c.refresh_bone_transforms()
        unreal.AutomationLibrary.finish_loading_before_screenshot()

        el_l = gl_c.get_socket_location("lowerarm_l")
        wr_l = gl_c.get_socket_location("hand_l")
        mid_l = gl_c.get_socket_location("middle_01_l")
        idx_l = gl_c.get_socket_location("index_01_l")
        pnk_l = gl_c.get_socket_location("pinky_01_l")
        fb_l = vec_norm(el_l - wr_l)
        fwd_l = vec_norm(mid_l - wr_l)
        uln_l = vec_norm(pnk_l - idx_l)
        dors_l = vec_norm(vec_cross(uln_l, fwd_l))
        # Exact upward-aim rear-cuff inspection angle (staring straight forward from behind left elbow into wrist cuff!)
        loc_rear = wr_l + fb_l * 24.0 - dors_l * 7.5 - uln_l * 4.0
        capture("d3d12_1p_09_akm_posed_rear_cuff.png", loc_rear, wr_l + fwd_l * 1.5, 42.0, rt_wide)
        # Side/palmar close-up of AKM support hand wrist cuff, 3D buckles, vambrace seam & thumb-root guard
        loc_side = wr_l + fb_l * 4.0 - dors_l * 20.0 - uln_l * 10.0
        capture("d3d12_1p_10_akm_posed_wrist.png", loc_side, wr_l + fb_l * 2.5 + fwd_l * 1.5, 34.0, rt_wide)
        destroy_all([sl_a, gl_a])

if os.environ.get("AT_QA_3P_WRIST", "0") == "1":
    c_a, c_c = spawn_sk(f"{BASE}/Cuirass/Wear/Jason/SK_AT_Cuirass_Jason_world")
    g_a, g_c = spawn_sk(f"{BASE}/Gauntlets/Wear/Jason/SK_AT_Gauntlets_Jason")
    unreal.AutomationLibrary.finish_loading_before_screenshot()
    el_l = g_c.get_socket_location("lowerarm_l")
    wr_l = g_c.get_socket_location("hand_l")
    mid_l = g_c.get_socket_location("middle_01_l")
    idx_l = g_c.get_socket_location("index_01_l")
    pnk_l = g_c.get_socket_location("pinky_01_l")
    fb_l = vec_norm(el_l - wr_l)
    fwd_l = vec_norm(mid_l - wr_l)
    uln_l = vec_norm(pnk_l - idx_l)
    dors_l = vec_norm(vec_cross(uln_l, fwd_l))
    capture("d3d12_3p_wrist_jason_dorsal.png", wr_l + dors_l * 26.0 + fb_l * 6.0 + uln_l * 8.0, wr_l + fb_l * 1.5 + fwd_l * 2.0, 36.0, rt_wide)
    capture("d3d12_3p_wrist_jason_palmar.png", wr_l - dors_l * 26.0 + fb_l * 4.0 - uln_l * 6.0, wr_l + fb_l * 2.0 + fwd_l * 1.5, 36.0, rt_wide)
    destroy_all([c_a, g_a])

unreal.log("AT_UE_D3D12_QA_ALL_DONE")
