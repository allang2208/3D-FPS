"""Step 10b (M1911DeadeyeOpt_20261228 — UE 5.8 Headless D3D12 SM6 via V3 Invoke-UEHeavy):
1. Captures pixel-aligned BEFORE D3D12 studio shots of live SK_N9_DeadeyeBounty_Manny & SM_M1911_DeadeyeGrip.
2. Reimports all 6 optimized Deadeye Bounty SkeletalMeshes (4 LODs, exact skeleton/morph/material parity, 0 *_001)
   and optimized SM_M1911_DeadeyeGrip (Non-Nanite, 4 explicit LODs, 0 collisions, MI_N9DE_Ivory).
3. Captures identical AFTER D3D12 studio shots for 1:1 Before vs After visual comparison.
4. Writes full opt_ue5_import_receipt.json.
"""
import json
import math
from pathlib import Path
import unreal as u

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeOpt_20261228")
OPT_MANIFEST = json.loads((OUT_ROOT / "opt_manifest.json").read_text(encoding="utf-8"))
QA_DIR = OUT_ROOT / "UE58_BeforeAfter"
QA_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/M1911/DeadeyeBounty_20261227"
PKG_MESH = f"{PKG_ROOT}/Meshes"
PKG_MAT = f"{PKG_ROOT}/Materials"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
UE_SUB = u.get_editor_subsystem(u.UnrealEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

world = UE_SUB.get_editor_world()
if world is None:
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    world = UE_SUB.get_editor_world()
assert world is not None, "Missing editor world"
u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")

mi_crown = u.load_asset(f"{PKG_MAT}/MI_N9DE_Crown")
mi_chassis = u.load_asset(f"{PKG_MAT}/MI_N9DE_Chassis")
mi_ivory = u.load_asset(f"{PKG_MAT}/MI_N9DE_Ivory")
mp_pips = u.load_asset(f"{PKG_MAT}/M_N9DE_TallyPips")
assert mi_crown and mi_chassis and mi_ivory and mp_pips, "Missing Deadeye materials"
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")

# =============================================================================
# Setup deterministic D3D12 Studio Rig (used for BOTH Before & After shots!)
# =============================================================================
origin = u.Vector(0.0, 0.0, 2000.0)
studio_actors = []


def spawn_a(cls, loc, rot=None):
    a = ACT_SUB.spawn_actor_from_class(cls, loc, rot or u.Rotator(), transient=True)
    studio_actors.append(a)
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
sl.light_component.set_intensity(1.15)
sl.light_component.set_cast_shadows(False)
sl.light_component.recapture_sky()

for rot, power, col in [
    (u.Rotator(pitch=-28.0, yaw=-140.0, roll=0.0), 2.5, u.LinearColor(1.00, 0.96, 0.90, 1.0)),
    (u.Rotator(pitch=-18.0, yaw=+145.0, roll=0.0), 1.9, u.LinearColor(0.82, 0.91, 1.00, 1.0)),
    (u.Rotator(pitch=-32.0, yaw=-35.0, roll=0.0), 2.1, u.LinearColor(1.00, 0.95, 0.86, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

bg_actor = spawn_a(u.StaticMeshActor, origin, u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 20.0, 14.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg:
    mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.042, 0.048, 0.062, 1.0))

cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(40, 0, 0), u.Rotator())
cap = cap_a.capture_component2d
rt = u.RenderingLibrary.create_render_target2d(
    world, 960, 640, u.TextureRenderTargetFormat.RTF_RGBA8, u.LinearColor(0.042, 0.048, 0.062, 1.0)
)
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
    for k, v in [("ambient_cubemap", cube), ("override_ambient_cubemap_intensity", True), ("ambient_cubemap_intensity", 0.90)]:
        try:
            pps.set_editor_property(k, v)
        except Exception:
            pass
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.18)
pps.set_editor_property("override_vignette_intensity", True)
pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True)
pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True)
pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps


def look_at(eye, tgt):
    dx, dy, dz = tgt.x - eye.x, tgt.y - eye.y, tgt.z - eye.z
    yaw = math.degrees(math.atan2(dy, dx))
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return u.Rotator(0.0, pitch, yaw)


def snap_deadeye_suite(phase_tag):
    sk = u.load_asset(f"{PKG_ROOT}/SK_N9_DeadeyeBounty_Manny")
    assert sk is not None
    gun_a = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, origin, u.Rotator(), transient=True)
    skc = gun_a.skeletal_mesh_component
    skc.set_mobility(u.ComponentMobility.MOVABLE)
    skc.set_skeletal_mesh_asset(sk)
    skc.set_forced_lod(1)
    for idx, smat in enumerate(sk.materials):
        sn = str(smat.material_slot_name)
        if idx < 3 or sn == "M_N9_ReserveMagazine":
            skc.show_material_section(idx, idx, False, 0)
        if sn == "M_N9_DeadeyePips":
            mid = skc.create_dynamic_material_instance(idx, smat.material_interface)
            if mid:
                mid.set_scalar_parameter_value("DeadeyeLit", 7.0)
                mid.set_scalar_parameter_value("DeadeyeArmed", 1.0)
                mid.set_scalar_parameter_value("AdsDim", 0.0)

    # WPN_root frame center in world space
    wpn_tm = skc.get_socket_transform(u.Name("WPN_root"), u.RelativeTransformSpace.RTS_WORLD)
    # In UE WPN_root space (from probe): gun spans Y approx -5..+21.5 cm, Z approx -10..+4.6 cm
    def wpos(x_cm, y_cm, z_cm):
        # Match actual gun geometry bounds via WPN_root location + standard UE axes (Y=fwd, Z=up, X=left/right)
        return origin + u.Vector(x_cm, y_cm, z_cm)

    cap.show_only_actors = [bg_actor, gun_a]
    u.AutomationLibrary.finish_loading_before_screenshot()

    # Probe exact gun bounds by spawning standalone grip too to get exact frame origin
    sm_g = u.load_asset(f"{PKG_MESH}/SM_M1911_DeadeyeGrip")
    g_a = ACT_SUB.spawn_actor_from_class(u.StaticMeshActor, origin, u.Rotator(), transient=True)
    g_a.static_mesh_component.set_static_mesh(sm_g)
    g_org, _ = g_a.get_actor_bounds(False)
    ACT_SUB.destroy_actor(g_a)

    # g_org is exact center of grip (~X=0, Y=-3.2cm, Z=-4.5cm in UE world around origin!)
    # Gun muzzle extends along +Y or -Y relative to g_org; let's compute forward vector from WPN_SOCKET_Muzzle!
    muz = skc.get_socket_location(u.Name("WPN_SOCKET_Muzzle"))
    rear = skc.get_socket_location(u.Name("WPN_RearSight"))
    fwd = (muz - rear).normal()
    up = u.Vector(0.0, 0.0, 1.0)
    right = u.Vector.cross(up, fwd).normal()
    gun_mid = rear + fwd * 8.5 - up * 2.5

    shots = [
        ("side",  gun_mid + right * 36.0 + up * 0.5,                     gun_mid,                           36.0),
        ("crown", rear + fwd * 12.5 + right * 16.5 + up * 4.5,           rear + fwd * 11.5 - up * 0.5,      32.0),
        ("grip",  g_org + right * 20.0 - fwd * 1.0 + up * 1.5,           g_org,                             30.0),
        ("ads",   rear - fwd * 13.5 + up * 0.22,                         rear + fwd * 18.0 + up * 0.18,     28.0),
    ]
    for sname, eye, tgt, fov in shots:
        rot = look_at(eye, tgt)
        cap_a.set_actor_location_and_rotation(eye, rot, False, True)
        vdir = (tgt - eye).normal()
        bg_actor.set_actor_location_and_rotation(tgt + vdir * 65.0, u.Rotator(0.0, 0.0, rot.yaw), False, True)
        cap.set_editor_property("fov_angle", float(fov))
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(QA_DIR), f"{phase_tag}_{sname}.png")
        u.log(f"[DeadeyeOpt] Exported {phase_tag}_{sname}.png")

    ACT_SUB.destroy_actor(gun_a)


# 1. Capture BEFORE optimization shots (preserve original 113.9k baseline if already captured!)
if not (QA_DIR / "before_side.png").is_file():
    snap_deadeye_suite("before")

# =============================================================================
# 2. Reimport ALL 6 optimized Deadeye Bounty SkeletalMeshes + SM_M1911_DeadeyeGrip
# =============================================================================
SPECS = [
    ("SK_N9_DeadeyeBounty_Manny",       "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny"),
    ("SK_N9_DeadeyeBounty_Left",        "/Game/Weapons/PistolFamily/R3/M1911/Left/SK_N9_Manny"),
    ("SK_Dual_N9_DeadeyeBounty_r",      "/Game/Weapons/PistolFamily/R3/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_DeadeyeBounty_l",      "/Game/Weapons/PistolFamily/R3/M1911/l/SK_Dual_N9_l"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_r", "/Game/Weapons/DualAkimboMW19_20261220/M1911/r/SK_Dual_N9_r"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_l", "/Game/Weapons/DualAkimboMW19_20261220/M1911/l/SK_Dual_N9_l"),
]
OVERRIDE = {"M_N9_Crown": mi_crown, "M_N9_Chassis": mi_chassis, "M_N9_Walnut": mi_ivory, "M_N9_DeadeyePips": mp_pips}


def bone_names(mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names


receipt = {"skeletal": {}, "grip": {}, "errors": []}

for dest, ref_path in SPECS:
    fbx = Path(OPT_MANIFEST["rigs"][dest]["fbx"])
    assert fbx.is_file(), fbx
    ref = u.load_asset(ref_path)
    skel = ref.get_editor_property("skeleton")
    dest_pkg = f"{PKG_ROOT}/{dest}"
    if E.does_asset_exist(dest_pkg):
        E.delete_asset(dest_pkg)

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
    task.set_editor_property("filename", str(fbx))
    task.set_editor_property("destination_path", PKG_ROOT)
    task.set_editor_property("destination_name", dest)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(dest_pkg)
    assert isinstance(sk, u.SkeletalMesh), dest_pkg
    sk.set_editor_property("lod_settings", ref.get_editor_property("lod_settings") or DEFAULT_WEAPON_LOD)
    for prop in ("physics_asset", "post_process_anim_blueprint"):
        if ref.get_editor_property(prop) is not None:
            sk.set_editor_property(prop, ref.get_editor_property(prop))
    sk.set_editor_property("positive_bounds_extension", ref.get_editor_property("positive_bounds_extension"))
    sk.set_editor_property("negative_bounds_extension", ref.get_editor_property("negative_bounds_extension"))

    ref_mats = {str(m.material_slot_name): m.material_interface for m in ref.materials}
    live_order = [str(m.material_slot_name) for m in ref.materials]
    mats = list(sk.materials)
    expect = live_order + ["M_N9_DeadeyePips"]
    assert len(mats) == len(expect), f"{dest} slot count {len(mats)} != {len(expect)}"
    got_names = [str(m.material_slot_name) for m in mats]
    if set(got_names) == set(expect):
        for i, sn in enumerate(got_names):
            mats[i].material_slot_name = u.Name(sn)
            mats[i].material_interface = OVERRIDE.get(sn, ref_mats.get(sn))
    else:
        for i, sn in enumerate(expect):
            mats[i].material_slot_name = u.Name(sn)
            mats[i].material_interface = OVERRIDE.get(sn, ref_mats.get(sn))
    sk.materials = mats
    if int(SK_SUB.get_lod_count(sk)) < 4:
        SK_SUB.regenerate_lod(sk, 4, True)
    assert E.save_loaded_asset(sk, False), f"Save failed {dest_pkg}"

    rb, gb = bone_names(ref), bone_names(sk)
    morphs = (len(ref.get_all_morph_target_names()), len(sk.get_all_morph_target_names()))
    bad001 = [b for b in gb if b.endswith("_001")]
    assert rb == gb and not bad001 and morphs[0] == morphs[1], (dest, len(rb), len(gb), bad001, morphs)
    receipt["skeletal"][dest] = {
        "pkg": dest_pkg,
        "bones": len(gb),
        "bad_001": bad001,
        "morphs": morphs[1],
        "lods": int(SK_SUB.get_lod_count(sk)),
        "tris_lod0": OPT_MANIFEST["rigs"][dest]["tris"],
        "slots": [str(m.material_slot_name) for m in sk.materials],
    }
    u.log(f"[DeadeyeOpt] SK OK {dest} tris={OPT_MANIFEST['rigs'][dest]['tris']} lods={receipt['skeletal'][dest]['lods']} bones={len(gb)} morphs={morphs[1]}")

# Reimport optimized SM_M1911_DeadeyeGrip (4 explicit LODs, Non-Nanite, 0 collisions, MI_N9DE_Ivory)
GRIP_PKG = f"{PKG_MESH}/SM_M1911_DeadeyeGrip"
if E.does_asset_exist(GRIP_PKG):
    E.delete_asset(GRIP_PKG)

opt_sm = u.FbxImportUI()
opt_sm.automated_import_should_detect_type = False
opt_sm.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
opt_sm.import_mesh = True
opt_sm.import_as_skeletal = False
opt_sm.import_materials = False
opt_sm.import_textures = False
opt_sm.import_animations = False
opt_sm.override_full_name = True
sd = opt_sm.static_mesh_import_data
sd.combine_meshes = True
sd.auto_generate_collision = False
sd.remove_degenerates = False
sd.generate_lightmap_u_vs = False
sd.build_nanite = False
sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

grip_lods = OPT_MANIFEST["grip_lods"]
t_g = u.AssetImportTask()
t_g.filename = grip_lods[0]["file"]
t_g.destination_path = PKG_MESH
t_g.destination_name = "SM_M1911_DeadeyeGrip"
t_g.automated = True
t_g.replace_existing = True
t_g.replace_existing_settings = True
t_g.save = False
t_g.options = opt_sm
t_g.factory = u.FbxFactory()
AT.import_asset_tasks([t_g])

sm = u.load_asset(GRIP_PKG)
assert isinstance(sm, u.StaticMesh), GRIP_PKG
for j, lf in enumerate(grip_lods[1:], 1):
    assert SM_SUB.import_lod(sm, j, lf["file"]) == j, f"Grip LOD {j} failed"
assert SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.25, 0.10, 0.03]), "LOD screen sizes failed"
for li in range(SM_SUB.get_lod_count(sm)):
    bs = SM_SUB.get_lod_build_settings(sm, li)
    bs.set_editor_property("recompute_normals", False)
    bs.set_editor_property("recompute_tangents", True)
    bs.set_editor_property("use_mikk_t_space", True)
    bs.set_editor_property("use_high_precision_tangent_basis", True)
    bs.set_editor_property("use_full_precision_u_vs", True)
    bs.set_editor_property("generate_lightmap_u_vs", False)
    SM_SUB.set_lod_build_settings(sm, li, bs)

s_mats = list(sm.get_editor_property("static_materials"))
assert len(s_mats) == 1
s_mats[0].set_editor_property("material_slot_name", "M_N9DE_Ivory")
s_mats[0].set_editor_property("material_interface", mi_ivory)
sm.set_editor_property("static_materials", s_mats)
if SM_SUB.get_simple_collision_count(sm) or SM_SUB.get_convex_collision_count(sm):
    SM_SUB.remove_collisions(sm)
sm.modify()
assert E.save_loaded_asset(sm, False), f"Save failed {GRIP_PKG}"

ref_sm = u.load_asset("/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface")
bb_new = sm.get_bounding_box()
bb_ref = ref_sm.get_bounding_box()
center_delta_cm = ((bb_new.min + bb_new.max) * 0.5 - (bb_ref.min + bb_ref.max) * 0.5).length()
assert center_delta_cm < 1.2, f"Grip center mismatch: {center_delta_cm:.3f} cm"

receipt["grip"] = {
    "pkg": GRIP_PKG,
    "nanite": bool(sm.get_editor_property("nanite_settings").enabled),
    "lods": int(SM_SUB.get_lod_count(sm)),
    "lod_tris": [int(sm.get_num_triangles(i)) for i in range(int(SM_SUB.get_lod_count(sm)))],
    "lod_screens": [round(float(x), 4) for x in SM_SUB.get_lod_screen_sizes(sm)],
    "collisions": int(SM_SUB.get_simple_collision_count(sm)) + int(SM_SUB.get_convex_collision_count(sm)),
    "center_delta_cm": round(float(center_delta_cm), 4),
}

# 3. Capture AFTER optimization shots (exact same camera & lighting!)
snap_deadeye_suite("after")

for a in studio_actors:
    try:
        ACT_SUB.destroy_actor(a)
    except Exception:
        pass

(OUT_ROOT / "opt_ue5_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"STEP10B_DEADEYE_OPT_UE5_COMPLETE grip_lods={receipt['grip']['lod_tris']} delta_cm={receipt['grip']['center_delta_cm']}")
print(f"STEP10B_DEADEYE_OPT_UE5_COMPLETE grip_lods={receipt['grip']['lod_tris']} delta_cm={receipt['grip']['center_delta_cm']}", flush=True)
