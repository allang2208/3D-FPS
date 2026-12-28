"""Step 6 (Game R3): Cold Asset/Skeleton/JSON Audit + Live UE 5.8 D3D12 SM6 True-ACES 10-Shot Visual QA Capture
for M1911 Split-Bolt Protocol (M1911SplitBolt_20261227) & Separated SB2 Micro-Reflex Optic!
Zero PIL dependency inside UE Python (step6b_compose_d3d12_qa_boards.py stitches the two QA plates).
"""
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Game_R3")
RAW  = PROD / "D3D12_Raw"
RAW.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/M1911/SplitBolt_20261227"
SK_SUB   = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
ACT_SUB  = u.get_editor_subsystem(u.EditorActorSubsystem)
world    = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()

u.SystemLibrary.execute_console_command(None, "r.TextureStreaming 0")
u.SystemLibrary.execute_console_command(None, "r.Streaming.FullyLoadUsedTextures 1")
u.SystemLibrary.execute_console_command(None, "r.Streaming.PoolSize 4096")
u.SystemLibrary.execute_console_command(None, "r.ForceLOD 0")

audit = {"skeletal": {}, "optic": {}, "textures": {}, "json_zero_stats": {}, "captures": [], "errors": []}

# ===========================================================================
# 1. STRICT COLD AUDIT (4 Skeletons, Bones, Morphs, LODs, Non-Nanite, Sockets, Streaming, Zero-Stat JSON)
# ===========================================================================
def bone_names(sk_mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(sk_mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names

SK_CHECKS = [
    ("SK_N9_SplitBolt_Manny",       "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_SplitBolt_Left",        "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_SplitBolt_r",      "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_l",      "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_Dual_N9_SplitBolt_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]

for name, ref_path in SK_CHECKS:
    sk = u.load_asset(f"{PKG_ROOT}/{name}")
    ref = u.load_asset(ref_path)
    if not isinstance(sk, u.SkeletalMesh) or not isinstance(ref, u.SkeletalMesh):
        audit["errors"].append(f"Missing SK {name} or ref {ref_path}")
        continue
    rb, gb = bone_names(ref), bone_names(sk)
    skel_same = (sk.get_editor_property("skeleton") == ref.get_editor_property("skeleton"))
    morphs = [len(ref.get_all_morph_target_names()), len(sk.get_all_morph_target_names())]
    lods = int(SK_SUB.get_lod_count(sk))
    arm_mats = [m.material_interface.get_name() for m in list(sk.materials)[:3]]
    bad_001 = [b for b in gb if b.endswith("_001")]
    rec = {
        "bones": [len(rb), len(gb)], "bone_parity": rb == gb, "bad_001": bad_001,
        "skel": sk.get_editor_property("skeleton").get_path_name(),
        "skel_same_ref": skel_same,
        "morphs": morphs, "lods": lods, "arm_mats_012": arm_mats,
        "slots": [str(m.material_slot_name) for m in sk.materials],
    }
    audit["skeletal"][name] = rec
    if not (rec["bone_parity"] and not bad_001 and skel_same and morphs[0] == morphs[1] and lods >= 4):
        audit["errors"].append(f"SK check failed for {name}: {rec}")

sm_opt = u.load_asset(f"{PKG_ROOT}/Meshes/SM_SB2_MicroReflex_M1911")
if isinstance(sm_opt, u.StaticMesh):
    socks = {}
    for sn in ("SightRear", "SightFront", "SightUp", "AimCenter"):
        s = sm_opt.find_socket(sn)
        if s:
            loc = s.get_editor_property("relative_location")
            socks[sn] = [round(loc.x, 4), round(loc.y, 4), round(loc.z, 4)]
    nanite_on = False
    try:
        nanite_on = bool(sm_opt.get_editor_property("nanite_settings").get_editor_property("enabled"))
    except Exception:
        pass
    cols = int(SM_SUB.get_simple_collision_count(sm_opt)) + int(SM_SUB.get_convex_collision_count(sm_opt))
    audit["optic"] = {
        "lods": int(SM_SUB.get_lod_count(sm_opt)),
        "nanite": nanite_on,
        "collisions": cols,
        "slots": [str(m.material_slot_name) for m in sm_opt.get_editor_property("static_materials")],
        "sockets": socks,
    }
    if not (audit["optic"]["lods"] == 3 and not nanite_on and cols == 0 and len(socks) == 4):
        audit["errors"].append(f"Optic check failed: {audit['optic']}")
else:
    audit["errors"].append("Missing SM_SB2_MicroReflex_M1911")

for tname in ("T_SB2_MainBody_BC_4K", "T_SB2_MainBody_ORM_4K", "T_SB2_MainBody_N_4K",
              "T_SB2_GripPanels_BC_2K", "T_SB2_GripPanels_ORM_2K", "T_SB2_GripPanels_N_2K",
              "T_SB2_OLED_07_Normal", "T_SB2_OLED_02_Overpressure", "T_SB2_OLED_00_Empty"):
    tx = u.load_asset(f"{PKG_ROOT}/Textures/{tname}")
    if isinstance(tx, u.Texture2D):
        ns = bool(tx.get_editor_property("never_stream"))
        audit["textures"][tname] = {"never_stream": ns, "srgb": bool(tx.get_editor_property("srgb"))}
        if ns:
            audit["errors"].append(f"Texture {tname} has never_stream=True!")
    else:
        audit["errors"].append(f"Missing texture {tname}")

gs = json.loads(Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\gunsmith.json").read_text(encoding="utf-8"))
m1911 = next(w for w in gs["weapons"] if w["id"] == "ue_m1911")
sb_body = next(o for o in m1911["options"]["body"] if o["id"] == "m1911_split_bolt")
sb_opt  = next(o for o in m1911["options"]["optic"] if o["id"] == "m1911_sb2_micro_reflex")
audit["json_zero_stats"] = {
    "body_zero": (sb_body["effects"] == [] and sb_body["stats"] == {} and sb_body["special_effects"] == []),
    "optic_zero": (sb_opt["effects"] == [] and sb_opt["stats"] == {} and sb_opt["special_effects"] == []),
}
if not (audit["json_zero_stats"]["body_zero"] and audit["json_zero_stats"]["optic_zero"]):
    audit["errors"].append(f"Zero-stat rule violated: {audit['json_zero_stats']}")

(PROD / "cold_audit_receipt.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
for err in audit["errors"]:
    u.log_warning(f"SB2_AUDIT_ERR: {err}")
u.log(f"SB2_COLD_AUDIT_DONE errors={len(audit['errors'])}")


# ===========================================================================
# 2. UE 5.8 D3D12 SM6 TRUE-ACES STUDIO SETUP (Verified RTF_RGBA8 + RectLight + ShowOnly)
# ===========================================================================
STUDIO_Z = 5600.0
origin = u.Vector(0.0, 0.0, STUDIO_Z)

for existing in ACT_SUB.get_all_level_actors():
    for lc in existing.get_components_by_class(u.LightComponent):
        if lc.is_visible():
            lc.set_visibility(False)
    for ppc in existing.get_components_by_class(u.PostProcessComponent):
        if ppc.get_editor_property("enabled"):
            ppc.set_editor_property("enabled", False)
    if isinstance(existing, u.PostProcessVolume) and existing.get_editor_property("enabled"):
        existing.set_editor_property("enabled", False)
    if isinstance(existing, (u.ExponentialHeightFog, u.SkyAtmosphere)):
        rc = existing.root_component
        if rc and rc.is_visible():
            rc.set_visibility(False)

spawned = []
def spawn_a(cls, loc, rot=u.Rotator()):
    a = ACT_SUB.spawn_actor_from_class(cls, loc, rot, transient=True)
    spawned.append(a)
    return a

sl = spawn_a(u.SkyLight, origin + u.Vector(0, 0, 350))
sl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
sl.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
for pn in ("lower_hemisphere_is_black", "lower_hemisphere_is_solid_color"):
    try:
        sl.light_component.set_editor_property(pn, False)
    except Exception:
        pass
cube = u.load_asset("/Game/UI/GunsmithWorkbench/T_StudioEnvironment") or u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap")
if cube:
    sl.light_component.set_cubemap(cube)
sl.light_component.set_intensity(1.10)
sl.light_component.set_cast_shadows(False)
sl.light_component.recapture_sky()

for rot, power, col in [
    (u.Rotator(pitch=-32.0, yaw=-142.0, roll=0.0), 2.4, u.LinearColor(1.00, 0.98, 0.96, 1.0)),
    (u.Rotator(pitch=-18.0, yaw=+148.0, roll=0.0), 1.9, u.LinearColor(0.80, 0.92, 1.00, 1.0)),
    (u.Rotator(pitch=-38.0, yaw=-35.0,  roll=0.0), 1.5, u.LinearColor(0.92, 0.96, 1.00, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

softboxes = []
for lumens, w_cm, h_cm, col in [
    (68.0, 120.0, 120.0, u.LinearColor(1.00, 0.98, 0.95, 1.0)),
    (44.0, 120.0, 110.0, u.LinearColor(0.82, 0.92, 1.00, 1.0)),
    (78.0,  55.0, 110.0, u.LinearColor(0.80, 0.95, 1.00, 1.0)),
]:
    rl = spawn_a(u.RectLight, origin + u.Vector(0, 0, 100), u.Rotator())
    rc_l = rl.rect_light_component
    rc_l.set_mobility(u.ComponentMobility.MOVABLE)
    rc_l.set_editor_property("intensity_units", u.LightUnits.LUMENS)
    rc_l.set_intensity(lumens)
    rc_l.set_editor_property("source_width", w_cm)
    rc_l.set_editor_property("source_height", h_cm)
    rc_l.set_editor_property("attenuation_radius", 600.0)
    rc_l.set_light_color(col)
    rc_l.set_cast_shadows(False)
    softboxes.append(rl)

bg_actor = spawn_a(u.StaticMeshActor, origin, u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 24.0, 16.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg:
    mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.032, 0.038, 0.050, 1.0))

RT_W, RT_H = 1280, 768
rt = u.RenderingLibrary.create_render_target2d(
    world, RT_W, RT_H, u.TextureRenderTargetFormat.RTF_RGBA8, u.LinearColor(0.032, 0.038, 0.050, 1.0)
)
cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(100, 0, 0), u.Rotator())
cap = cap_a.capture_component2d
cap.texture_target = rt
cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
cap.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
cap.post_process_blend_weight = 1.0
cap.set_editor_property("capture_every_frame", False)
cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("override_custom_near_clipping_plane", True)
cap.set_editor_property("custom_near_clipping_plane", 0.5)

pps = cap.post_process_settings
pps.set_editor_property("override_auto_exposure_method", True)
pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True)
pps.set_editor_property("auto_exposure_bias", -0.15)
if cube:
    for k, v in [("ambient_cubemap", cube), ("override_ambient_cubemap_intensity", True), ("ambient_cubemap_intensity", 0.85)]:
        try:
            pps.set_editor_property(k, v)
        except Exception:
            pass
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.28)
pps.set_editor_property("override_vignette_intensity", True)
pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True)
pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True)
pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps


def place_studio(eye, tgt, bg_dist=180.0):
    view_dir = (tgt - eye).normal()
    up_v = u.Vector(0, 0, 1)
    side_v = up_v.cross(view_dir).normal()
    if side_v.length() < 0.01:
        side_v = u.Vector(1, 0, 0)
    positions = [
        tgt - view_dir * 65.0 + side_v * 45.0 + up_v * 58.0,
        tgt - view_dir * 60.0 - side_v * 55.0 + up_v * 32.0,
        tgt + view_dir * 45.0 + side_v * 20.0 + up_v * 60.0,
    ]
    for rl, pos in zip(softboxes, positions):
        rl.set_actor_location_and_rotation(pos, u.MathLibrary.find_look_at_rotation(pos, tgt), False, False)
    bg_pos = tgt + view_dir * bg_dist
    bg_rot = u.MathLibrary.find_look_at_rotation(bg_pos, eye)
    bg_actor.set_actor_location_and_rotation(bg_pos, bg_rot, False, False)


def capture_shot(fname, eye, tgt, show_actors, fov=32.0, warmup=10, bg_dist=180.0, cam_rot=None):
    place_studio(eye, tgt, bg_dist=bg_dist)
    cap.clear_show_only_components()
    cap.show_only_component(bg_comp)
    for act in show_actors:
        cap.show_only_actor_components(act)
    cap.set_editor_property("fov_angle", float(fov))
    rot = cam_rot if cam_rot is not None else u.MathLibrary.find_look_at_rotation(eye, tgt)
    cap_a.set_actor_location_and_rotation(eye, rot, False, False)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(int(warmup)):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, RT_W // 2, RT_H // 2, False)
    u.RenderingLibrary.export_render_target(world, rt, str(RAW), fname)
    out_p = RAW / fname
    assert out_p.is_file(), f"Missing capture {out_p}"
    audit["captures"].append(str(out_p))
    u.log(f"SB2_QA_CAPTURED {fname}")


# Compute exact bind-pose relative transforms matching M1911AttachmentVisual.cpp verbatim!
def vdot(a, b):
    return a.x * b.x + a.y * b.y + a.z * b.z

def compute_optic_rel(skc):
    t_root  = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
    t_rear  = skc.get_socket_transform("WPN_RearSight", u.RelativeTransformSpace.RTS_COMPONENT)
    t_front = skc.get_socket_transform("WPN_FrontSight", u.RelativeTransformSpace.RTS_COMPONENT)
    t_slide = skc.get_socket_transform("WPN_Slide", u.RelativeTransformSpace.RTS_COMPONENT)
    up = t_root.rotation.rotate_vector(u.Vector(0, 0, 1)).normal()
    sight_axis = t_front.translation - t_rear.translation
    fwd = (sight_axis - up * vdot(sight_axis, up)).normal()
    origin_l = t_rear.translation + fwd * 1.6 + up * 0.45
    rot = u.MathLibrary.make_rot_from_xz(fwd, up)
    mount = u.Transform(location=origin_l, rotation=rot, scale=u.Vector(1, 1, 1))
    return u.MathLibrary.make_relative_transform(mount, t_slide)


def compute_muzzle_rel(skc, is_splitbolt=True, is_suppressor=True):
    t_root   = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
    t_rear   = skc.get_socket_transform("WPN_RearSight", u.RelativeTransformSpace.RTS_COMPONENT)
    t_front  = skc.get_socket_transform("WPN_FrontSight", u.RelativeTransformSpace.RTS_COMPONENT)
    t_muzzle = skc.get_socket_transform("WPN_SOCKET_Muzzle", u.RelativeTransformSpace.RTS_COMPONENT)
    t_barrel = skc.get_socket_transform("WPN_Barrel", u.RelativeTransformSpace.RTS_COMPONENT)
    up = t_root.rotation.rotate_vector(u.Vector(0, 0, 1)).normal()
    sight_axis = t_front.translation - t_rear.translation
    fwd = (sight_axis - up * vdot(sight_axis, up)).normal()
    ext = 1.2 if is_suppressor else 0.6
    sb_off = 2.95 if is_splitbolt else 0.0
    origin_l = t_muzzle.translation + fwd * (ext - 0.012535 + sb_off)
    # SourceFrame = MakeFromXZ(-Right, Up) is pure yaw=-90 deg -> SourceFrame^-1 is yaw=+90 deg!
    # Always pass keyword args (pitch, yaw, roll) in UE Python so positional (roll, pitch, yaw) never mis-rotates!
    dst_rot = u.MathLibrary.make_rot_from_xz(fwd, up)
    rot = u.MathLibrary.compose_rotators(u.Rotator(pitch=0.0, yaw=90.0, roll=0.0), dst_rot)
    mount = u.Transform(location=origin_l, rotation=rot, scale=u.Vector(1, 1, 1))
    return u.MathLibrary.make_relative_transform(mount, t_barrel)


sk_sb_single = u.load_asset(f"{PKG_ROOT}/SK_N9_SplitBolt_Manny")
sk_sb_dual_r = u.load_asset(f"{PKG_ROOT}/SK_Dual_N9_SplitBolt_MW19_r")
sk_sb_dual_l = u.load_asset(f"{PKG_ROOT}/SK_Dual_N9_SplitBolt_MW19_l")
sk_factory   = u.load_asset("/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny")

# Measure bind-pose mount transforms once
tmp = spawn_a(u.SkeletalMeshActor, origin)
tmp.skeletal_mesh_component.set_skeletal_mesh_asset(sk_sb_single)
OPTIC_REL_SINGLE  = compute_optic_rel(tmp.skeletal_mesh_component)
MUZZLE_REL_SUP    = compute_muzzle_rel(tmp.skeletal_mesh_component, True, True)
ROOT_BIND_SINGLE  = tmp.skeletal_mesh_component.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
ACT_SUB.destroy_actor(tmp); spawned.remove(tmp)

tmp_r = spawn_a(u.SkeletalMeshActor, origin)
tmp_r.skeletal_mesh_component.set_skeletal_mesh_asset(sk_sb_dual_r)
OPTIC_REL_DUAL_R = compute_optic_rel(tmp_r.skeletal_mesh_component)
ACT_SUB.destroy_actor(tmp_r); spawned.remove(tmp_r)

tmp_l = spawn_a(u.SkeletalMeshActor, origin)
tmp_l.skeletal_mesh_component.set_skeletal_mesh_asset(sk_sb_dual_l)
OPTIC_REL_DUAL_L = compute_optic_rel(tmp_l.skeletal_mesh_component)
ACT_SUB.destroy_actor(tmp_l); spawned.remove(tmp_l)


def hide_slot(skc, slot_name, hide=True):
    sk = skc.get_skeletal_mesh_asset()
    for i, m in enumerate(sk.materials):
        if str(m.material_slot_name) == slot_name:
            skc.show_material_section(i, i, not hide, 0)


def spawn_pistol(sk_asset, anim_path=None, anim_time=0.0, keep_arms=True, loc=None):
    act = spawn_a(u.SkeletalMeshActor, loc or origin)
    c = act.skeletal_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE)
    c.set_skeletal_mesh_asset(sk_asset)
    c.set_forced_lod(1)
    c.set_bounds_scale(5.0)
    hide_slot(c, "M_N9_ReserveMagazine", True)
    if not keep_arms:
        for i in range(3):
            c.show_material_section(i, i, False, 0)
    if anim_path:
        anim = u.load_asset(anim_path)
        if anim:
            c.set_update_animation_in_editor(True)
            c.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)
            c.override_animation_data(anim, is_looping=True, is_playing=True, position=float(anim_time), play_rate=0.0)
            c.set_position(float(anim_time), False)
            u.AutomationLibrary.finish_loading_before_screenshot()
    return act, c


def attach_sm(skc, sm_asset, bone, rel_xfm):
    sa = spawn_a(u.StaticMeshActor, origin)
    oc = sa.static_mesh_component
    oc.set_mobility(u.ComponentMobility.MOVABLE)
    oc.set_static_mesh(sm_asset)
    oc.set_cast_shadow(False)
    bone_w = skc.get_socket_transform(bone, u.RelativeTransformSpace.RTS_WORLD)
    world_xfm = u.MathLibrary.compose_transforms(rel_xfm, bone_w)
    sa.set_actor_transform(world_xfm, False, True)
    return sa, oc


def gun_frame(skc):
    t_root  = skc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
    t_rear  = skc.get_socket_transform("WPN_RearSight", u.RelativeTransformSpace.RTS_WORLD)
    t_front = skc.get_socket_transform("WPN_FrontSight", u.RelativeTransformSpace.RTS_WORLD)
    up = t_root.rotation.rotate_vector(u.Vector(0, 0, 1)).normal()
    sa = t_front.translation - t_rear.translation
    fwd = (sa - up * vdot(sa, up)).normal()
    right = up.cross(fwd).normal()
    return t_root.translation, fwd, right, up


# ===========================================================================
# PLATE 1: Hands / Anims / 42mm Split Lockback / 1P ADS Center & Parallax / Akimbo Dual
# ===========================================================================
def kill_all(*acts):
    for a in acts:
        if a:
            ACT_SUB.destroy_actor(a)
            if a in spawned:
                spawned.remove(a)

# Pre-warm ALL materials (Split-Bolt, Optic, Reticle, VEX-30M, GripSurface, Backdrop) so ZERO default-grey compiling frames ever appear!
sm_vex = u.load_asset("/Game/Weapons/Suppressors_20261220/Meshes/SM_VEX30M_M1911") or u.load_asset("/Game/Weapons/Suppressors_20261220/Meshes/SM_NT4S_M1911")
sm_gs  = u.load_asset("/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface")
m_gs   = u.load_asset("/Game/Weapons/PistolGripSurface20260927/MaterialsV2/MI_M1911_Grip_Diamond_V2")
w_a, w_c = spawn_pistol(sk_sb_single, None, 0.0, keep_arms=True)
w_oa, _  = attach_sm(w_c, sm_opt, "WPN_Slide", OPTIC_REL_SINGLE)
w_ma, _  = attach_sm(w_c, sm_vex, "WPN_Barrel", MUZZLE_REL_SUP)
w_ga, w_gc = attach_sm(w_c, sm_gs, "WPN_root", u.MathLibrary.make_relative_transform(u.Transform(), ROOT_BIND_SINGLE))
if m_gs:
    w_gc.set_material(0, m_gs)
place_studio(origin + u.Vector(-50, 0, 15), origin)
cap.clear_show_only_components()
cap.show_only_component(bg_comp)
for wa in (w_a, w_oa, w_ma, w_ga):
    cap.show_only_actor_components(wa)
cap.set_editor_property("fov_angle", 45.0)
cap_a.set_actor_location_and_rotation(origin + u.Vector(-50, 0, 15), u.MathLibrary.find_look_at_rotation(origin + u.Vector(-50, 0, 15), origin), False, False)
u.AutomationLibrary.finish_loading_before_screenshot()
for _ in range(20):
    cap.capture_scene()
    u.RenderingLibrary.read_render_target_raw_pixel(world, rt, RT_W // 2, RT_H // 2, False)
u.AutomationLibrary.finish_loading_before_screenshot()
kill_all(w_a, w_oa, w_ma, w_ga)

# 1. 1P Idle WITH HANDS + Separated SB2 Optic (3/4 view showing both Manny hands wrapping V4 grip & trigger!)
a1, c1 = spawn_pistol(sk_sb_single, "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle", 0.0, keep_arms=True)
oa1, oc1 = attach_sm(c1, sm_opt, "WPN_Slide", OPTIC_REL_SINGLE)
p0, fwd, right, up = gun_frame(c1)
s1_rel = u.MathLibrary.make_relative_transform(c1.get_socket_transform("WPN_Slide", u.RelativeTransformSpace.RTS_WORLD), c1.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)).translation
u.log(f"SB2_POSE idle_slide_rel=({s1_rel.x:.2f},{s1_rel.y:.2f},{s1_rel.z:.2f}) hand_r={c1.get_socket_location('hand_r')}")
ctr1 = p0 + fwd * 2.5 - up * 1.0
capture_shot("p1_01_idle_hands.png", ctr1 - right * 42.0 + fwd * 14.0 + up * 12.0, ctr1, [a1, oa1], fov=40.0, warmup=24)
kill_all(a1, oa1)

# 2. 1P 42mm Empty Split Slide Lockback WITH HANDS + OLED 00 Crimson!
a2, c2 = spawn_pistol(sk_sb_single, "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle_empty", 0.0, keep_arms=True)
oa2, oc2 = attach_sm(c2, sm_opt, "WPN_Slide", OPTIC_REL_SINGLE)
s2_rel = u.MathLibrary.make_relative_transform(c2.get_socket_transform("WPN_Slide", u.RelativeTransformSpace.RTS_WORLD), c2.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)).translation
u.log(f"SB2_POSE empty_slide_rel=({s2_rel.x:.2f},{s2_rel.y:.2f},{s2_rel.z:.2f})")
t_oled_00 = u.load_asset(f"{PKG_ROOT}/Textures/T_SB2_OLED_00_Empty")
for idx, ms in enumerate(c2.get_skeletal_mesh_asset().materials):
    if str(ms.material_slot_name) == "M_SB2_OLED_Display":
        mid = c2.create_dynamic_material_instance(idx, ms.material_interface)
        if mid:
            mid.set_texture_parameter_value("OLEDTex", t_oled_00)
p0, fwd, right, up = gun_frame(c2)
ctr2 = p0 + fwd * 4.5 + up * 1.0
capture_shot("p1_02_lockback_42mm.png", ctr2 - right * 32.0 + fwd * 5.0 + up * 7.5, ctr2, [a2, oa2], fov=34.0, warmup=14)
kill_all(a2, oa2)

# 3. 1P Empty Reload Mid-Action WITH HANDS!
a3, c3 = spawn_pistol(sk_sb_single, "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_reload_empty", 1.15, keep_arms=True)
oa3, oc3 = attach_sm(c3, sm_opt, "WPN_Slide", OPTIC_REL_SINGLE)
p0, fwd, right, up = gun_frame(c3)
ctr3 = p0 + fwd * 2.5 - up * 1.5
capture_shot("p1_03_reload_hands.png", ctr3 - right * 36.0 - fwd * 10.0 + up * 12.0, ctr3, [a3, oa3], fov=40.0, warmup=12)
kill_all(a3, oa3)

# 4 & 5. 1P ADS Center Zero-Parallax + Off-Axis Parallax Shift through Separated SB2 Optic!
a4, c4 = spawn_pistol(sk_sb_single, "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle", 0.0, keep_arms=True)
oa4, oc4 = attach_sm(c4, sm_opt, "WPN_Slide", OPTIC_REL_SINGLE)
sr_w = oc4.get_socket_transform("SightRear", u.RelativeTransformSpace.RTS_WORLD).translation
sf_w = oc4.get_socket_transform("SightFront", u.RelativeTransformSpace.RTS_WORLD).translation
su_w = oc4.get_socket_transform("SightUp", u.RelativeTransformSpace.RTS_WORLD).translation
ax = (sf_w - sr_w).normal()
up_o = (su_w - sr_w).normal()
rt_o = up_o.cross(ax).normal()

# Place a glowing amber bullseye sphere 260 cm dead downrange on exact SightRear -> SightFront bore axis!
tgt_a = spawn_a(u.StaticMeshActor, sr_w + ax * 260.0)
tgt_c = tgt_a.static_mesh_component
tgt_c.set_mobility(u.ComponentMobility.MOVABLE)
tgt_c.set_static_mesh(u.load_asset("/Engine/BasicShapes/Sphere"))
tgt_a.set_actor_scale3d(u.Vector(0.055, 0.055, 0.055))
tgt_mi = tgt_c.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if tgt_mi:
    tgt_mi.set_vector_parameter_value("Color", u.LinearColor(1.0, 0.25, 0.08, 1.0))

# Shot 4: Dead-Center 1P ADS (Level camera matching SightUp just like AFPSGAMECharacter::UpdateADSPose!)
eye_ads = sr_w - ax * 13.0
ads_rot = u.MathLibrary.make_rot_from_xz((sr_w + ax * 260.0 - eye_ads).normal(), up_o)
capture_shot("p1_04_ads_center_reticle.png", eye_ads, sr_w + ax * 260.0, [a4, oa4, tgt_a], fov=22.0, warmup=16, bg_dist=360.0, cam_rot=ads_rot)

# Shot 5: Off-Axis Eye Shift (+0.32 cm Right, +0.14 cm Up -> holographic parallax stays locked on distant orange target!)
eye_par = sr_w - ax * 13.0 + rt_o * 0.32 + up_o * 0.14
par_rot = u.MathLibrary.make_rot_from_xz((sr_w + ax * 260.0 - eye_par).normal(), up_o)
capture_shot("p1_05_ads_parallax_shift.png", eye_par, sr_w + ax * 260.0, [a4, oa4, tgt_a], fov=22.0, warmup=14, bg_dist=360.0, cam_rot=par_rot)
kill_all(tgt_a, a4, oa4)

# 6. Akimbo Dual-Wield (SK_Dual_N9_SplitBolt_MW19_r + SK_Dual_N9_SplitBolt_MW19_l + MW19 Akimbo Idle!)
ar, cr = spawn_pistol(sk_sb_dual_r, "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/Animations/A_Dual_N9_r_idle", 0.0, keep_arms=True)
al, cl = spawn_pistol(sk_sb_dual_l, "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/Animations/A_Dual_N9_l_idle", 0.0, keep_arms=True)
oar, ocr = attach_sm(cr, sm_opt, "WPN_Slide", OPTIC_REL_DUAL_R)
oal, ocl = attach_sm(cl, sm_opt, "WPN_Slide", OPTIC_REL_DUAL_L)
pr, fwdr, rtr, upr = gun_frame(cr)
pl, fwdl, rtl, upl = gun_frame(cl)
mid_ak = (pr + pl) * 0.5
u.log(f"SB2_POSE akimbo_r={pr} akimbo_l={pl}")
capture_shot("p1_06_akimbo_dual.png", mid_ak - fwdr * 46.0 + upr * 16.0, mid_ak + fwdr * 12.0, [ar, al, oar, oal], fov=58.0, warmup=14)
kill_all(ar, al, oar, oal)


# ===========================================================================
# PLATE 2: Compat (Factory M1911 + SB2 Optic, Option-B VEX-30M, GripSurface Override, Wetness=0.85)
# ===========================================================================
# 1. Factory M1911 wearing separated SB2 Micro-Reflex Optic!
af, cf = spawn_pistol(sk_factory, "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle", 0.0, keep_arms=False)
oaf, ocf = attach_sm(cf, sm_opt, "WPN_Slide", OPTIC_REL_SINGLE)
p0, fwd, right, up = gun_frame(cf)
ctr = p0 + fwd * 4.5 + up * 1.2
capture_shot("p2_01_factory_with_sb2_optic.png", ctr - right * 28.0 + fwd * 8.0 + up * 7.0, ctr, [af, oaf], fov=32.0, warmup=12)
kill_all(af, oaf)

# 2. Split-Bolt Body Option-B + Universal VEX-30M Heavy Suppressor (+2.63 cm offset, 0 mm clip!)
asup, csup = spawn_pistol(sk_sb_single, "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle", 0.0, keep_arms=False)
oas, oc_s = attach_sm(csup, sm_opt, "WPN_Slide", OPTIC_REL_SINGLE)
sm_vex = u.load_asset("/Game/Weapons/Suppressors_20261220/Meshes/SM_VEX30M_M1911") or u.load_asset("/Game/Weapons/Suppressors_20261220/Meshes/SM_NT4S_M1911")
assert isinstance(sm_vex, u.StaticMesh), "Missing VEX30M M1911"
mas, mc_s = attach_sm(csup, sm_vex, "WPN_Barrel", MUZZLE_REL_SUP)
p0, fwd, right, up = gun_frame(csup)
ctr = p0 + fwd * 12.5 + up * 0.5
capture_shot("p2_02_optionB_vex30m_suppressor.png", ctr - right * 46.0 + fwd * 14.0 + up * 8.0, ctr, [asup, oas, mas], fov=34.0, warmup=24)
kill_all(asup, oas, mas)

# 3. Universal GripSurface Override (hide M_N9_Walnut + mount SM_M1911_GripSurface!)
agrp, cgrp = spawn_pistol(sk_sb_single, "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle", 0.0, keep_arms=False)
hide_slot(cgrp, "M_N9_Walnut", True)
sm_gs = u.load_asset("/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface")
m_gs  = u.load_asset("/Game/Weapons/PistolGripSurface20260927/MaterialsV2/MI_M1911_Grip_Diamond_V2")
assert isinstance(sm_gs, u.StaticMesh), "Missing SM_M1911_GripSurface"
ga, gc = attach_sm(cgrp, sm_gs, "WPN_root", u.MathLibrary.make_relative_transform(u.Transform(), ROOT_BIND_SINGLE))
if m_gs:
    gc.set_material(0, m_gs)
p0, fwd, right, up = gun_frame(cgrp)
ctr = p0 + fwd * 0.5 - up * 3.5
capture_shot("p2_03_grip_surface_override.png", ctr - right * 26.0 - fwd * 5.0 + up * 4.0, ctr, [agrp, ga], fov=32.0, warmup=24)
kill_all(agrp, ga)

# 4. Native WeaponWetness = 0.85 Rain-Bead Macro on Split-Bolt Forged Carbon + Brushed Slide!
awet, cwet = spawn_pistol(sk_sb_single, "/Game/Weapons/NightjarN9/R5/Single/Animations/A_N9_idle", 0.0, keep_arms=False)
oaw, oc_w = attach_sm(cwet, sm_opt, "WPN_Slide", OPTIC_REL_SINGLE)
for idx, ms in enumerate(cwet.get_skeletal_mesh_asset().materials):
    if idx >= 3 and "Glass" not in str(ms.material_slot_name):
        mid = cwet.create_dynamic_material_instance(idx, ms.material_interface)
        if mid:
            mid.set_scalar_parameter_value("WeaponWetness", 0.85)
p0, fwd, right, up = gun_frame(cwet)
ctr = p0 + fwd * 7.0 + up * 2.0
capture_shot("p2_04_wetness_085_macro.png", ctr - right * 20.0 + fwd * 9.0 + up * 6.5, ctr, [awet, oaw], fov=30.0, warmup=12)
kill_all(awet, oaw)

for a in list(spawned):
    if a:
        ACT_SUB.destroy_actor(a)

(PROD / "cold_audit_receipt.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"STEP6_D3D12_RAW_COMPLETE errors={len(audit['errors'])} shots={len(audit['captures'])}")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
