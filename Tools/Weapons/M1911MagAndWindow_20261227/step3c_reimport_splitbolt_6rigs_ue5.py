"""Step 3C (M1911MagAndWindow_20261227):
Clean reimport of the 6 polished Split-Bolt SkeletalMeshes (clean flush frontstrap + centered lower Torx screw)
and immediate 6-panel UE 5.8 D3D12 SM6 visual QA render in ONE single UE 5.8 session!
"""
import json
import time
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227")
SB2_FBX_SRC = PROD / "FBX_SplitBolt_Upgraded"
REV = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911MagAndWindow_20261227")
SHOT_DIR = REV / "D3D12_Shots"
SHOT_DIR.mkdir(parents=True, exist_ok=True)

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")


def bone_names(mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names


sb2_mat_root = "/Game/Weapons/M1911/SplitBolt_20261227/Materials"
SB2_OVERRIDES = {
    "M_N9_Crown": u.load_asset(f"{sb2_mat_root}/MI_SB2_MainBody_4K"),
    "M_N9_Chassis": u.load_asset(f"{sb2_mat_root}/MI_SB2_MainBody_4K"),
    "M_N9_Walnut": u.load_asset(f"{sb2_mat_root}/MI_SB2_GripPanels_2K"),
    "M_N9_Magazine": u.load_asset(f"{sb2_mat_root}/MI_SB2_MainBody_4K"),
    "M_SB2_Emissive": u.load_asset(f"{sb2_mat_root}/M_SB2_Emissive"),
    "M_SB2_OLED_Display": u.load_asset(f"{sb2_mat_root}/M_SB2_OLED_Display"),
    "M_SB2_WitnessGlass": u.load_asset(f"{sb2_mat_root}/M_SB2_WitnessGlass"),
    "M_N9_MagCounter": u.load_asset("/Game/Weapons/M1911/PolymerMag_20261227/Materials/M_M1911_PolymerCounter"),
}
assert all(v is not None for v in SB2_OVERRIDES.values())

SB2_SPECS = [
    ("SK_N9_SplitBolt_Manny",       "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_SplitBolt_Left",        "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_SplitBolt_r",      "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_l",      "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_Dual_N9_SplitBolt_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_SplitBolt_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]

dest_dir = "/Game/Weapons/M1911/SplitBolt_20261227"
for dest_name, ref_path in SB2_SPECS:
    fbx_path = SB2_FBX_SRC / f"{dest_name}.fbx"
    ref = u.load_asset(ref_path)
    skel = ref.get_editor_property("skeleton")
    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", True)
    opts.set_editor_property("import_as_skeletal", True)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_animations", False)
    opts.set_editor_property("create_physics_asset", False)
    opts.set_editor_property("skeleton", skel)
    so = opts.skeletal_mesh_import_data
    so.set_editor_property("import_morph_targets", True)
    so.set_editor_property("update_skeleton_reference_pose", False)
    so.set_editor_property("preserve_smoothing_groups", True)
    so.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    task = u.AssetImportTask()
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", dest_dir)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(f"{dest_dir}/{dest_name}")
    sk.set_editor_property("lod_settings", ref.get_editor_property("lod_settings") or DEFAULT_WEAPON_LOD)
    for prop in ("physics_asset", "post_process_anim_blueprint"):
        if ref.get_editor_property(prop) is not None:
            sk.set_editor_property(prop, ref.get_editor_property(prop))
    sk.set_editor_property("positive_bounds_extension", ref.get_editor_property("positive_bounds_extension"))
    sk.set_editor_property("negative_bounds_extension", ref.get_editor_property("negative_bounds_extension"))
    ref_mats = {str(m.material_slot_name): m.material_interface for m in ref.materials}
    mats = list(sk.materials)
    for i, m in enumerate(mats):
        sn = str(m.material_slot_name)
        if sn in SB2_OVERRIDES:
            m.material_interface = SB2_OVERRIDES[sn]
        elif sn in ref_mats:
            m.material_interface = ref_mats[sn]
        mats[i] = m
    sk.set_editor_property("materials", mats)
    if int(SK_SUB.get_lod_count(sk)) < 4:
        SK_SUB.regenerate_lod(sk, 4, True)
    assert E.save_loaded_asset(sk, False)
    gb, rb = bone_names(sk), bone_names(ref)
    mg, mr = len(sk.get_all_morph_target_names()), len(ref.get_all_morph_target_names())
    assert gb == rb and not [b for b in gb if b.endswith("_001")] and mg == mr, (dest_name, len(gb), mg, mr)
    u.log(f"SB2_POLISHED_OK {dest_name} bones={len(gb)} morphs={mg} lods={int(SK_SUB.get_lod_count(sk))}")

# --- IMMEDIATELY RUN FULL 6-PANEL D3D12 SM6 VISUAL QA WITH FULL SHADER COMPILATION WAIT! ---
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
for cmd in ("r.Streaming.PoolSize 4096", "r.Streaming.FullyLoadUsedTextures 1", "r.Streaming.Boost 10"):
    u.SystemLibrary.execute_console_command(world, cmd)

TEX_LIST = [
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyShell_BC",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyShell_ORM",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyShell_N",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyCounter_BC",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyCounter_ORM",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyCounter_N",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_ExtSteel_BC",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_ExtSteel_ORM",
    "/Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_ExtSteel_N",
    "/Game/Weapons/M1911/SplitBolt_20261227/Textures/T_SB2_MainBody_BC_4K",
    "/Game/Weapons/M1911/SplitBolt_20261227/Textures/T_SB2_MainBody_ORM_4K",
    "/Game/Weapons/M1911/SplitBolt_20261227/Textures/T_SB2_MainBody_N_4K",
    "/Game/Weapons/M1911/SplitBolt_20261227/Textures/T_SB2_GripPanels_BC_2K",
    "/Game/Weapons/M1911/SplitBolt_20261227/Textures/T_SB2_GripPanels_ORM_2K",
    "/Game/Weapons/M1911/SplitBolt_20261227/Textures/T_SB2_GripPanels_N_2K",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Textures/T_N9DE_Crown_BC",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Textures/T_N9DE_Chassis_BC",
    "/Game/Weapons/M1911/DeadeyeBounty_20261227/Textures/T_N9DE_Ivory_BC",
]
for tp in TEX_LIST:
    tx = u.load_asset(tp)
    if isinstance(tx, u.Texture2D) and hasattr(tx, "set_force_mip_levels_to_be_resident"):
        tx.set_force_mip_levels_to_be_resident(120.0)

origin = u.Vector(0.0, 0.0, 6800.0)
spawned = []
def spawn_a(cls, loc, rot):
    a = ACT_SUB.spawn_actor_from_class(cls, loc, rot, transient=True)
    spawned.append(a); return a

cube = None
for cpath in ("/Engine/MapTemplates/Sky/SunsetAmbientCubemap", "/Engine/MapTemplates/Sky/DaylightAmbientCubemap"):
    co = u.load_asset(cpath)
    if isinstance(co, u.TextureCube): cube = co; break

sl = spawn_a(u.SkyLight, origin + u.Vector(0, 0, 200), u.Rotator())
sl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
if cube:
    sl.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sl.light_component.set_editor_property("cubemap", cube)
sl.light_component.set_intensity(1.25); sl.light_component.set_cast_shadows(False); sl.light_component.recapture_sky()

for rot, power, col in [
    (u.Rotator(roll=0.0, pitch=-30.0, yaw=-142.0), 2.8, u.LinearColor(1.00, 0.96, 0.90, 1.0)),
    (u.Rotator(roll=0.0, pitch=-18.0, yaw=+148.0), 2.1, u.LinearColor(0.82, 0.92, 1.00, 1.0)),
    (u.Rotator(roll=0.0, pitch=-36.0, yaw=-35.0),  1.8, u.LinearColor(1.00, 0.95, 0.88, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power); dl.light_component.set_light_color(col); dl.light_component.set_cast_shadows(False)

softboxes = []
for lumens, w_cm, h_cm, col in [
    (85.0, 120.0, 120.0, u.LinearColor(1.00, 0.97, 0.92, 1.0)),
    (55.0, 120.0, 110.0, u.LinearColor(0.84, 0.92, 1.00, 1.0)),
    (95.0,  60.0, 110.0, u.LinearColor(1.00, 0.95, 0.86, 1.0)),
]:
    rl = spawn_a(u.RectLight, origin + u.Vector(0, 0, 100), u.Rotator())
    rc = rl.rect_light_component
    rc.set_mobility(u.ComponentMobility.MOVABLE); rc.set_editor_property("intensity_units", u.LightUnits.LUMENS)
    rc.set_intensity(lumens); rc.set_editor_property("source_width", w_cm); rc.set_editor_property("source_height", h_cm)
    rc.set_editor_property("attenuation_radius", 650.0); rc.set_light_color(col); rc.set_cast_shadows(False)
    softboxes.append(rl)

bg_actor = spawn_a(u.StaticMeshActor, origin, u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE); bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 20.0, 14.0)); bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg: mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.052, 0.058, 0.070, 1.0))

RT_W, RT_H = 1280, 768
rt = u.RenderingLibrary.create_render_target2d(world, RT_W, RT_H, u.TextureRenderTargetFormat.RTF_RGBA8, u.LinearColor(0.052, 0.058, 0.070, 1.0))
cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(100, 0, 0), u.Rotator())
cap = cap_a.capture_component2d
cap.texture_target = rt; cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
cap.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
cap.post_process_blend_weight = 1.0
cap.set_editor_property("capture_every_frame", False); cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("override_custom_near_clipping_plane", True); cap.set_editor_property("custom_near_clipping_plane", 0.5)
pps = cap.post_process_settings
pps.set_editor_property("override_auto_exposure_method", True); pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True); pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True); pps.set_editor_property("auto_exposure_bias", 0.05)
if cube:
    for k, v in [("ambient_cubemap", cube), ("override_ambient_cubemap_intensity", True), ("ambient_cubemap_intensity", 0.95)]:
        try: pps.set_editor_property(k, v)
        except Exception: pass
pps.set_editor_property("override_bloom_intensity", True); pps.set_editor_property("bloom_intensity", 0.14)
pps.set_editor_property("override_vignette_intensity", True); pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True); pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True); pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps


def prep_gun_actor(sk_path, loc, hide_factory_mag=True):
    sk = u.load_asset(sk_path)
    a = spawn_a(u.SkeletalMeshActor, loc, u.Rotator())
    c = a.skeletal_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE); c.set_skeletal_mesh_asset(sk); c.set_forced_lod(1)
    for i, m in enumerate(sk.materials):
        sn = str(m.material_slot_name)
        is_arm = ("arm" in sn.lower() or "glove" in sn.lower() or "hand" in sn.lower() or "mannequin" in sn.lower() or "sleeve" in sn.lower() or i < 3)
        if is_arm or sn == "M_N9_ReserveMagazine":
            c.show_material_section(i, i, False, 0)
        if hide_factory_mag and sn in ("M_N9_Magazine", "M_N9_MagCounter"):
            c.show_material_section(i, i, False, 0)
    return a, c


def prep_mag_actor(sm_path, loc, rounds=None):
    sm = u.load_asset(sm_path)
    a = spawn_a(u.StaticMeshActor, loc, u.Rotator())
    c = a.static_mesh_component
    c.set_mobility(u.ComponentMobility.MOVABLE); c.set_static_mesh(sm); c.set_forced_lod_model(1); c.set_cast_shadow(False)
    if rounds is not None:
        c.set_custom_primitive_data_float(15, float(rounds) / 64.0)
    return a, c


SK_SB2 = "/Game/Weapons/M1911/SplitBolt_20261227/SK_N9_SplitBolt_Manny"
SK_DE  = "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Manny"
SK_FAC = "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"
SM_EXT = "/Game/Weapons/PistolFamily/R3/M1911/SM_M1911_Ext"
SM_P7  = "/Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Standard"
SM_P10 = "/Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Long"

fwd = u.Vector(0.0, 1.0, 0.0); left = u.Vector(1.0, 0.0, 0.0); up = u.Vector(0.0, 0.0, 1.0)
grip_ctr = origin + u.Vector(0.0, -3.5, -6.5)

a_sb2, c_sb2 = prep_gun_actor(SK_SB2, origin, hide_factory_mag=True)
a_sb2_n, c_sb2_n = prep_gun_actor(SK_SB2, origin, hide_factory_mag=False)
c_sb2_n.set_custom_primitive_data_float(15, 7.0 / 64.0)
a_de, c_de = prep_gun_actor(SK_DE, origin, hide_factory_mag=True)
a_p10, c_p10 = prep_mag_actor(SM_P10, origin, rounds=10)
a_ext, c_ext = prep_mag_actor(SM_EXT, origin)
loc_l = origin + u.Vector(0.0, 9.0, 0.0); loc_r = origin + u.Vector(0.0, -11.0, 0.0)
a_f1, _ = prep_gun_actor(SK_FAC, loc_l, hide_factory_mag=True)
a_p7, _ = prep_mag_actor(SM_P7, loc_l, rounds=7)
a_f2, _ = prep_gun_actor(SK_FAC, loc_r, hide_factory_mag=True)
a_e2, _ = prep_mag_actor(SM_EXT, loc_r)

# PRE-WARM ALL ACTORS TOGETHER SO EVERY SINGLE SM6 SHADER FINISHES COMPILING BEFORE SHOT 1!
def capture(tag, eye, tgt, actors, fov=32.0, warmup=12, save_shot=True):
    vd = (tgt - eye).normal(); upv = u.Vector(0, 0, 1); side = upv.cross(vd).normal()
    if side.length() < 0.01: side = u.Vector(1, 0, 0)
    for rl, pos in zip(softboxes, [
        tgt - vd * 55.0 + side * 38.0 + upv * 48.0,
        tgt - vd * 52.0 - side * 46.0 + upv * 26.0,
        tgt + vd * 35.0 + side * 18.0 + upv * 52.0,
    ]):
        rl.set_actor_location_and_rotation(pos, u.MathLibrary.find_look_at_rotation(pos, tgt), False, False)
    bp = tgt + vd * 145.0
    bg_actor.set_actor_location_and_rotation(bp, u.MathLibrary.find_look_at_rotation(bp, eye), False, False)
    cap.clear_show_only_components()
    cap.show_only_component(bg_comp)
    for a in actors:
        cap.show_only_actor_components(a)
    cap.set_editor_property("fov_angle", float(fov))
    cap_a.set_actor_location_and_rotation(eye, u.MathLibrary.find_look_at_rotation(eye, tgt), False, False)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(int(warmup)):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, RT_W // 2, RT_H // 2, False)
    if save_shot:
        u.RenderingLibrary.export_render_target(world, rt, str(SHOT_DIR), f"{tag}.png")
        u.log(f"M1911_MAG_QA_CAPTURED {tag}")

# Warmup pass across ALL actors (kick off shader compilation + wait 12s + flush!)
capture("_warmup", grip_ctr + left * 55.0 + up * 2.0, grip_ctr,
        [a_sb2, a_sb2_n, a_de, a_p10, a_ext, a_f1, a_p7, a_f2, a_e2], fov=36.0, warmup=10, save_shot=False)
for _ in range(18):
    time.sleep(0.5)
    cap.capture_scene()
    u.RenderingLibrary.read_render_target_raw_pixel(world, rt, RT_W // 2, RT_H // 2, False)
u.AutomationLibrary.finish_loading_before_screenshot()

# Full grip + entire extended magazine framing (zero floorplate crop!)
c_p10.set_custom_primitive_data_float(15, 10.0 / 64.0)
capture("01_sb2_poly10_full", grip_ctr + left * 43.0 + fwd * 3.5 + up * 1.5, grip_ctr + fwd * 0.5, [a_sb2, a_p10], fov=31.0, warmup=14)

c_p10.set_custom_primitive_data_float(15, 4.0 / 64.0)
capture("02_sb2_poly10_half4", grip_ctr + left * 43.0 + fwd * 3.5 + up * 1.5, grip_ctr + fwd * 0.5, [a_sb2, a_p10], fov=31.0, warmup=10)

capture("03_sb2_native7_right34", grip_ctr - left * 31.0 + fwd * 14.0 + up * 5.0, grip_ctr + up * 1.2, [a_sb2_n], fov=30.0, warmup=10)

capture("04_sb2_ext_steel_19deg", grip_ctr + left * 43.0 + fwd * 3.5 + up * 1.5, grip_ctr + fwd * 0.5, [a_sb2, a_ext], fov=31.0, warmup=10)

c_p10.set_custom_primitive_data_float(15, 10.0 / 64.0)
capture("05_deadeye_poly10_full", grip_ctr + left * 46.0 + fwd * 4.0 + up * 1.5, grip_ctr + fwd * 1.5, [a_de, a_p10], fov=32.0, warmup=12)

mid6 = origin + u.Vector(0.0, -3.0, -5.5)
capture("06_factory_poly7_and_ext", mid6 + left * 58.0 + fwd * 2.0 + up * 2.5, mid6 + up * 0.3, [a_f1, a_p7, a_f2, a_e2], fov=33.0, warmup=10)

for a in spawned:
    try: ACT_SUB.destroy_actor(a)
    except Exception: pass
u.log("STEP3C_POLISH_AND_QA_COMPLETE")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
