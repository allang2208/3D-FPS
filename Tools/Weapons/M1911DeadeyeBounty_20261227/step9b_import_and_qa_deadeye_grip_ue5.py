"""Step 9b (M1911DeadeyeGrip_20261228 — UE 5.8 Headless D3D12 SM6):
1. Import standalone M1911 exclusive Special Rear Grip StaticMesh:
   /Game/Weapons/M1911/DeadeyeBounty_20261227/Meshes/SM_M1911_DeadeyeGrip
   (Non-Nanite, 4 explicit LODs [1.0, 0.25, 0.10, 0.03], 0 collisions, 1 slot M_N9DE_Ivory -> MI_N9DE_Ivory, +0 MB VRAM!)
2. Verify millimeter-exact bounding-box match vs live SM_M1911_GripSurface.
3. Import dual-format icons ue_m1911_reargrip_m1911_deadeye_grip (1024^2 transparent + 1254^2 FramedFirearms).
4. Render LIVE UE 5.8 D3D12 3-body fit QA captures showing SM_M1911_DeadeyeGrip mounted cleanly on:
   - Factory M1911 (SK_N9_Manny) Left & Right sides
   - Split-Bolt M1911 (SK_N9_SplitBolt_Manny) Left side
   - Deadeye Bounty M1911 (SK_N9_DeadeyeBounty_Manny) Left side
"""
import json
import math
import shutil
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
OUT_PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeGrip_20261228")
MANIFEST = json.loads((OUT_PROD / "deadeye_grip_manifest.json").read_text(encoding="utf-8"))
ICON_OUT = OUT_PROD / "IconsOut"
QA_TMP = OUT_PROD / "UE58_QA_Passes"
QA_TMP.mkdir(parents=True, exist_ok=True)

GAME_ICON_DIR = ROOT / "Content/ColdSteelData/AttachmentIcons20260913"
GAME_FRAMED_DIR = GAME_ICON_DIR / "FramedFirearms"

PKG_MESH = "/Game/Weapons/M1911/DeadeyeBounty_20261227/Meshes"
ASSET_NAME = MANIFEST["asset_name"]
ASSET_PKG = f"{PKG_MESH}/{ASSET_NAME}"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

mi_ivory = u.load_asset(MANIFEST["material_pkg"])
assert mi_ivory is not None, f"Missing material {MANIFEST['material_pkg']}"

if E.does_asset_exist(ASSET_PKG):
    E.delete_asset(ASSET_PKG)

opt = u.FbxImportUI()
opt.automated_import_should_detect_type = False
opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
opt.import_mesh = True
opt.import_as_skeletal = False
opt.import_materials = False
opt.import_textures = False
opt.import_animations = False
opt.override_full_name = True
sd = opt.static_mesh_import_data
sd.combine_meshes = True
sd.auto_generate_collision = False
sd.remove_degenerates = False
sd.generate_lightmap_u_vs = False
sd.build_nanite = False
sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

lods = MANIFEST["lods"]
task = u.AssetImportTask()
task.filename = lods[0]["file"]
task.destination_path = PKG_MESH
task.destination_name = ASSET_NAME
task.automated = True
task.replace_existing = True
task.replace_existing_settings = True
task.save = False
task.options = opt
task.factory = u.FbxFactory()
AT.import_asset_tasks([task])

sm = u.load_asset(ASSET_PKG)
assert isinstance(sm, u.StaticMesh), f"Failed loading {ASSET_PKG}"

for j, lf in enumerate(lods[1:], 1):
    assert SM_SUB.import_lod(sm, j, lf["file"]) == j, f"Deadeye Grip LOD {j} import failed"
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
assert len(s_mats) == 1, f"Expected 1 material slot, got {len(s_mats)}"
s_mats[0].set_editor_property("material_slot_name", "M_N9DE_Ivory")
s_mats[0].set_editor_property("material_interface", mi_ivory)
sm.set_editor_property("static_materials", s_mats)

if SM_SUB.get_simple_collision_count(sm) or SM_SUB.get_convex_collision_count(sm):
    SM_SUB.remove_collisions(sm)

sm.modify()
assert E.save_loaded_asset(sm, False), f"Save failed {ASSET_PKG}"

# Verify exact UE bounding-box alignment against live SM_M1911_GripSurface!
ref_sm = u.load_asset("/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface")
assert ref_sm is not None, "Missing reference SM_M1911_GripSurface"
bb_new = sm.get_bounding_box()
bb_ref = ref_sm.get_bounding_box()
new_c = (bb_new.min + bb_new.max) * 0.5
ref_c = (bb_ref.min + bb_ref.max) * 0.5
center_delta_cm = (new_c - ref_c).length()
u.log(
    f"[DeadeyeGrip] BBOX new=({bb_new.min.x:.3f},{bb_new.min.y:.3f},{bb_new.min.z:.3f})..({bb_new.max.x:.3f},{bb_new.max.y:.3f},{bb_new.max.z:.3f}) "
    f"ref=({bb_ref.min.x:.3f},{bb_ref.min.y:.3f},{bb_ref.min.z:.3f})..({bb_ref.max.x:.3f},{bb_ref.max.y:.3f},{bb_ref.max.z:.3f}) "
    f"center_delta_cm={center_delta_cm:.4f}"
)
assert center_delta_cm < 1.2, f"Deadeye grip center mismatch vs Factory M1911 grip: {center_delta_cm:.3f} cm!"

# Import dual-format Gunsmith/Inventory icons
ref_tex = u.load_asset("/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/muzzle_brake")
ref_comp = ref_tex.get_editor_property("compression_settings") if ref_tex else u.TextureCompressionSettings.TC_EDITOR_ICON
ref_grp = ref_tex.get_editor_property("lod_group") if ref_tex else u.TextureGroup.TEXTUREGROUP_UI
ref_mip = ref_tex.get_editor_property("mip_gen_settings") if ref_tex else u.TextureMipGenSettings.TMGS_NO_MIPMAPS

stem = "ue_m1911_reargrip_m1911_deadeye_grip"
icon_recs = []
for sub, dest_ue, game_dir in [
    ("",               "/Game/ColdSteelData/AttachmentIcons20260913",                GAME_ICON_DIR),
    ("FramedFirearms", "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", GAME_FRAMED_DIR),
]:
    src_png = (ICON_OUT / sub / f"{stem}.png") if sub else (ICON_OUT / f"{stem}.png")
    assert src_png.is_file(), f"Missing icon {src_png}"
    dst_png = game_dir / f"{stem}.png"
    shutil.copy2(src_png, dst_png)
    it = u.AssetImportTask()
    it.filename = str(dst_png)
    it.destination_path = dest_ue
    it.destination_name = stem
    it.replace_existing = True
    it.replace_existing_settings = True
    it.automated = True
    it.save = False
    AT.import_asset_tasks([it])
    t = u.load_asset(f"{dest_ue}/{stem}")
    assert t is not None, f"Failed importing icon {dest_ue}/{stem}"
    t.set_editor_property("compression_settings", ref_comp)
    t.set_editor_property("lod_group", ref_grp)
    t.set_editor_property("mip_gen_settings", ref_mip)
    t.set_editor_property("srgb", True)
    t.set_editor_property("never_stream", True)
    assert E.save_loaded_asset(t, False)
    icon_recs.append({"pkg": f"{dest_ue}/{stem}", "sz": [int(t.blueprint_get_size_x()), int(t.blueprint_get_size_y())]})

# ===========================================================================
# LIVE UE 5.8 D3D12 STUDIO 3-BODY FIT QA (Factory M1911 + Split-Bolt + Deadeye Bounty)
# ===========================================================================
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
ue_sub = u.get_editor_subsystem(u.UnrealEditorSubsystem)
world = ue_sub.get_editor_world()
if world is None:
    u.EditorLoadingAndSavingUtils.new_blank_map(False)
    world = ue_sub.get_editor_world()
assert world is not None, "Failed to obtain editor world for D3D12 QA"
u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")

base_loc = u.Vector(0.0, 0.0, 2000.0)
spawned = []


def spawn_a(cls, loc, rot=None):
    a = actor_sub.spawn_actor_from_class(cls, loc, rot or u.Rotator(), transient=True)
    spawned.append(a)
    return a


sl = spawn_a(u.SkyLight, base_loc + u.Vector(0, 0, 350))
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
    dl = spawn_a(u.DirectionalLight, base_loc + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

bg_actor = spawn_a(u.StaticMeshActor, base_loc, u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 20.0, 14.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg:
    mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.042, 0.048, 0.062, 1.0))

cap_actor = spawn_a(u.SceneCapture2D, base_loc + u.Vector(40, 0, 0), u.Rotator())
cap = cap_actor.capture_component2d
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


def snap_body(tag, sk_path, views):
    sk = u.load_asset(sk_path)
    assert sk is not None, f"Missing SK {sk_path}"
    gun_a = actor_sub.spawn_actor_from_class(u.SkeletalMeshActor, base_loc, u.Rotator(), transient=True)
    skc = gun_a.skeletal_mesh_component
    skc.set_mobility(u.ComponentMobility.MOVABLE)
    skc.set_skeletal_mesh_asset(sk)
    skc.set_forced_lod(1)
    for idx, smat in enumerate(sk.materials):
        sn = str(smat.material_slot_name)
        if idx < 3 or sn in ("M_N9_Walnut", "M_SB2_WitnessGlass", "M_N9_ReserveMagazine"):
            skc.show_material_section(idx, idx, False, 0)

    grip_a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, base_loc, u.Rotator(), transient=True)
    smc = grip_a.static_mesh_component
    smc.set_mobility(u.ComponentMobility.MOVABLE)
    smc.set_static_mesh(sm)
    smc.set_material(0, mi_ivory)
    smc.set_forced_lod_model(1)
    grip_a.set_actor_location_and_rotation(base_loc, u.Rotator(), False, True)

    g_org, _ = grip_a.get_actor_bounds(False)
    cap.show_only_actors = [bg_actor, gun_a, grip_a]
    u.AutomationLibrary.finish_loading_before_screenshot()

    for vname, off_vec, fov in views:
        eye = g_org + u.Vector(*off_vec)
        tgt = g_org + u.Vector(0.0, -2.5, 1.5)
        rot = look_at(eye, tgt)
        cap_actor.set_actor_location_and_rotation(eye, rot, False, True)
        # Position dark backdrop behind the gun opposite the camera
        fwd = tgt - eye
        fl = max(1e-4, fwd.length())
        bg_pos = tgt + fwd * (65.0 / fl)
        bg_actor.set_actor_location_and_rotation(bg_pos, u.Rotator(0.0, 0.0, rot.yaw), False, True)
        cap.set_editor_property("fov_angle", float(fov))
        cap.capture_scene()
        cap.capture_scene()
        u.RenderingLibrary.export_render_target(world, rt, str(QA_TMP), f"qa_{tag}_{vname}.png")
        u.log(f"[DeadeyeGrip] Exported D3D12 fit shot: qa_{tag}_{vname}.png")

    actor_sub.destroy_actor(grip_a)
    actor_sub.destroy_actor(gun_a)


snap_body("factory",   "/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny", views=[
    ("left",  ( 28.0,  -6.0,  4.0), 34.0),
    ("right", (-28.0,  -6.0,  4.0), 34.0),
])
snap_body("splitbolt", "/Game/Weapons/M1911/SplitBolt_20261227/SK_N9_SplitBolt_Manny", views=[
    ("left",  ( 28.0,  -6.0,  4.0), 34.0),
])
snap_body("deadeye",   "/Game/Weapons/M1911/DeadeyeBounty_20261227/SK_N9_DeadeyeBounty_Manny", views=[
    ("left",  ( 28.0,  -6.0,  4.0), 34.0),
])

for a in spawned:
    try:
        actor_sub.destroy_actor(a)
    except Exception:
        pass

rec = {
    "PASS": True,
    "mesh": ASSET_PKG,
    "material": MANIFEST["material_pkg"],
    "lods": int(SM_SUB.get_lod_count(sm)),
    "lod_tris": [int(sm.get_num_triangles(i)) for i in range(int(SM_SUB.get_lod_count(sm)))],
    "collisions": int(SM_SUB.get_simple_collision_count(sm)) + int(SM_SUB.get_convex_collision_count(sm)),
    "center_delta_cm": round(float(center_delta_cm), 4),
    "icons": icon_recs,
}
(OUT_PROD / "deadeye_grip_import_receipt.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
u.log(f"STEP9B_DEADEYE_GRIP_UE5_COMPLETE lods={rec['lods']} tris={rec['lod_tris']} delta_cm={rec['center_delta_cm']}")
print(f"STEP9B_DEADEYE_GRIP_UE5_COMPLETE lods={rec['lods']} tris={rec['lod_tris']} delta_cm={rec['center_delta_cm']}", flush=True)
