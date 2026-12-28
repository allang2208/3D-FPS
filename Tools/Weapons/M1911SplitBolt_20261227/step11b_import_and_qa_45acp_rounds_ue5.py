"""Step 11b (M1911SplitBolt_20261227 — UE 5.8 V3.1 Queued Import + D3D12 SM6 Macro QA for Upgraded .45 ACP Rounds):
Single V3.1-queued UE 5.8 D3D12 session:
  1. Verifies V3.1 admission ticket via ue_python_queue.require_ue_ticket(__file__, writes=True).
  2. Re-imports upgraded 2048x2048 photoreal .45 ACP brass+copper PBR texture set:
       /Game/Weapons/M1911/PolymerMag_20261227/Textures/T_M1911_PolyCounter_{BC,ORM,N}
  3. Re-imports upgraded Non-Nanite 4-LOD Transparent Polymer Magazines (zero-gap .45 ACP rounds + follower):
       /Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Standard (7-rd)
       /Game/Weapons/M1911/PolymerMag_20261227/Meshes/SM_M1911_Polymer_Long     (10-rd)
  4. Re-imports all 6 upgraded Split-Bolt SkeletalMeshes (preserving 114/114 bones, 0 *_001,
     40/8 MorphTargets, 12/11 material slots, FBX custom normals, and regenerating 4 LODs).
  5. Captures 6 UE 5.8 D3D12 SM6 True-ACES QA shots (Split-Bolt 7/7 macro at exact same camera as
     before, Split-Bolt 4/7 live ammo drain proof, Split-Bolt full left, Polymer 7-rd on Factory M1911,
     Polymer 10-rd on Factory M1911, and Polymer 10-rd macro close-up).
"""
import json
import sys
from pathlib import Path
import unreal as u

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Build")
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=True)

PROD_UPG = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\MagRoundsUpgrade_20261228")
PROD_RET = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\BodyRetopo_20261228")
TEX_SRC  = PROD_UPG / "Textures_2K"
MAG_FBX  = PROD_UPG / "FBX_Mags"
SK_FBX   = PROD_RET / "FBX_6Rigs"
SHOT_DIR = PROD_UPG / "D3D12_Raw"
SHOT_DIR.mkdir(parents=True, exist_ok=True)

PKG_POLY  = "/Game/Weapons/M1911/PolymerMag_20261227"
PKG_PTEX  = f"{PKG_POLY}/Textures"
PKG_PMAT  = f"{PKG_POLY}/Materials"
PKG_PMESH = f"{PKG_POLY}/Meshes"
PKG_SB2   = "/Game/Weapons/M1911/SplitBolt_20261227"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
DEFAULT_WEAPON_LOD = u.load_asset("/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD")

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

FBX_REC = json.loads((PROD_RET / "fbx_6rigs_receipt.json").read_text(encoding="utf-8"))
receipt = {"PASS": True, "textures": [], "static_meshes": {}, "skeletal": {}, "shots": {}}

# ===========================================================================
# 1. RE-IMPORT 2K PHOTOREAL .45 ACP COUNTER PBR TEXTURES
# ===========================================================================
for name, kind in (
    ("T_M1911_PolyCounter_BC",  "BC"),
    ("T_M1911_PolyCounter_ORM", "ORM"),
    ("T_M1911_PolyCounter_N",   "N"),
):
    src = TEX_SRC / f"{name}.png"
    assert src.is_file(), src
    t = u.AssetImportTask()
    t.set_editor_property("filename", str(src))
    t.set_editor_property("destination_path", PKG_PTEX)
    t.set_editor_property("destination_name", name)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    AT.import_asset_tasks([t])
    tex = u.load_asset(f"{PKG_PTEX}/{name}")
    assert isinstance(tex, u.Texture2D), name
    tex.set_editor_property("never_stream", False)
    if kind == "BC":
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("srgb", True)
    elif kind == "ORM":
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    else:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("flip_green_channel", False)
    assert E.save_loaded_asset(tex, False)
    receipt["textures"].append({"pkg": tex.get_path_name(), "sz": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())]})
    u.log(f"TEX_45ACP_OK {name} {tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()}")

M_poly_shell = u.load_asset(f"{PKG_PMAT}/M_M1911_PolymerShell")
M_poly_win   = u.load_asset(f"{PKG_PMAT}/M_M1911_PolymerWindow")
M_poly_cnt   = u.load_asset(f"{PKG_PMAT}/M_M1911_PolymerCounter")
assert M_poly_shell and M_poly_win and M_poly_cnt, "Missing PolymerMag materials!"
L.recompile_material(M_poly_cnt)
assert E.save_loaded_asset(M_poly_cnt, False)

# ===========================================================================
# 2. RE-IMPORT BOTH UPGRADED TRANSPARENT POLYMER MAGAZINES (4 LODs, Non-Nanite, 0 Collisions)
# ===========================================================================
POLY_SLOTS = {
    "M_M1911_PolymerShell":   M_poly_shell,
    "M_M1911_PolymerWindow":  M_poly_win,
    "M_M1911_PolymerCounter": M_poly_cnt,
}
for asset_name in ("SM_M1911_Polymer_Standard", "SM_M1911_Polymer_Long"):
    fbx_path = MAG_FBX / f"{asset_name}.fbx"
    assert fbx_path.is_file(), fbx_path
    opt = u.FbxImportUI()
    opt.set_editor_property("automated_import_should_detect_type", False)
    opt.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_STATIC_MESH)
    opt.set_editor_property("import_as_skeletal", False)
    opt.set_editor_property("import_mesh", True)
    opt.set_editor_property("import_materials", False)
    opt.set_editor_property("import_animations", False)
    opt.set_editor_property("import_textures", False)
    im = opt.static_mesh_import_data
    im.set_editor_property("combine_meshes", True)
    im.set_editor_property("auto_generate_collision", False)
    im.set_editor_property("generate_lightmap_u_vs", False)
    im.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)

    task = u.AssetImportTask()
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("filename", str(fbx_path))
    task.set_editor_property("destination_path", PKG_PMESH)
    task.set_editor_property("destination_name", asset_name)
    task.set_editor_property("options", opt)
    task.set_editor_property("save", False)
    AT.import_asset_tasks([task])

    sm = u.load_asset(f"{PKG_PMESH}/{asset_name}")
    assert isinstance(sm, u.StaticMesh), asset_name
    slots = list(sm.static_materials)
    for i, sl in enumerate(slots):
        sn = str(sl.material_slot_name)
        sl.material_interface = POLY_SLOTS.get(sn) or list(POLY_SLOTS.values())[min(i, 2)]
        slots[i] = sl
    sm.set_editor_property("static_materials", slots)
    ns = sm.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", False)
    sm.set_editor_property("nanite_settings", ns)
    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=p, screen_size=s)
        for p, s in ((1.0, 1.0), (0.55, 0.22), (0.24, 0.09), (0.11, 0.035))
    ]
    SM_SUB.set_lods(sm, red)
    for li in range(SM_SUB.get_lod_count(sm)):
        bs = SM_SUB.get_lod_build_settings(sm, li)
        bs.set_editor_property("use_full_precision_u_vs", True)
        bs.set_editor_property("use_high_precision_tangent_basis", True)
        bs.set_editor_property("generate_lightmap_u_vs", False)
        bs.set_editor_property("recompute_normals", False)
        bs.set_editor_property("recompute_tangents", True)
        SM_SUB.set_lod_build_settings(sm, li, bs)
    SM_SUB.remove_collisions(sm)
    assert E.save_loaded_asset(sm, False)
    lod_tris = [int(sm.get_num_triangles(i)) for i in range(int(SM_SUB.get_lod_count(sm)))]
    cols = int(SM_SUB.get_simple_collision_count(sm)) + int(SM_SUB.get_convex_collision_count(sm))
    assert cols == 0 and len(lod_tris) == 4
    receipt["static_meshes"][asset_name] = {"pkg": sm.get_path_name(), "lod_tris": lod_tris, "collisions": cols, "nanite": False}
    u.log(f"POLY_SM_OK {asset_name} lod_tris={lod_tris} cols={cols}")

# ===========================================================================
# 3. RE-IMPORT ALL 6 SPLIT-BOLT SKELETAL MESHES WITH ZERO-GAP .45 ACP ROUNDS
# ===========================================================================
SB2_MAT_ROOT = f"{PKG_SB2}/Materials"
SB2_OVERRIDES = {
    "M_N9_Crown":         u.load_asset(f"{SB2_MAT_ROOT}/MI_SB2_MainBody_4K"),
    "M_N9_Chassis":       u.load_asset(f"{SB2_MAT_ROOT}/MI_SB2_MainBody_4K"),
    "M_N9_Walnut":        u.load_asset(f"{SB2_MAT_ROOT}/MI_SB2_GripPanels_2K"),
    "M_N9_Magazine":      u.load_asset(f"{SB2_MAT_ROOT}/MI_SB2_MainBody_4K"),
    "M_SB2_Emissive":     u.load_asset(f"{SB2_MAT_ROOT}/M_SB2_Emissive"),
    "M_SB2_OLED_Display": u.load_asset(f"{SB2_MAT_ROOT}/M_SB2_OLED_Display"),
    "M_SB2_WitnessGlass": u.load_asset(f"{SB2_MAT_ROOT}/M_SB2_WitnessGlass"),
    "M_N9_MagCounter":    M_poly_cnt,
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


def bone_names(mesh):
    act = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0), transient=True)
    c = act.skeletal_mesh_component
    c.set_skeletal_mesh_asset(mesh)
    names = [str(c.get_bone_name(i)) for i in range(int(c.get_num_bones()))]
    ACT_SUB.destroy_actor(act)
    return names


for dest_name, ref_path in SB2_SPECS:
    fbx_path = SK_FBX / f"{dest_name}.fbx"
    assert fbx_path.is_file(), fbx_path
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
    task.set_editor_property("destination_path", PKG_SB2)
    task.set_editor_property("destination_name", dest_name)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("replace_existing_settings", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", False)
    task.set_editor_property("options", opts)
    AT.import_asset_tasks([task])

    sk = u.load_asset(f"{PKG_SB2}/{dest_name}")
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
    assert SK_SUB.regenerate_lod(sk, 4, True, False), f"LOD rebuild failed {dest_name}"
    assert E.save_loaded_asset(sk, False), f"Save failed {dest_name}"

    gb, rb = bone_names(sk), bone_names(ref)
    bad_001 = [b for b in gb if b.endswith("_001")]
    mg, mr = len(sk.get_all_morph_target_names()), len(ref.get_all_morph_target_names())
    assert gb == rb and not bad_001 and mg == mr, (dest_name, len(gb), mg, mr, bad_001)
    verts = [int(SK_SUB.get_num_verts(sk, lv)) for lv in range(int(SK_SUB.get_lod_count(sk)))]
    receipt["skeletal"][dest_name] = {
        "bones": len(gb), "morphs": mg, "lods": len(verts),
        "lod0_tris": int(FBX_REC[dest_name]["total_tris"]), "lod_verts": verts,
    }
    u.log(f"SK_45ACP_OK {dest_name} bones={len(gb)} morphs={mg} lod0_tris={FBX_REC[dest_name]['total_tris']} verts={verts}")

# ===========================================================================
# 4. UE 5.8 D3D12 SM6 TRUE-ACES 6-SHOT MACRO & LIVE AMMO-COUNTER QA!
# ===========================================================================
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
for cmd in ("r.TextureStreaming 0", "r.Streaming.FullyLoadUsedTextures 1", "r.ForceLOD 0", "r.Streaming.Boost 10"):
    u.SystemLibrary.execute_console_command(world, cmd)

for tp in (
    f"{PKG_PTEX}/T_M1911_PolyCounter_BC", f"{PKG_PTEX}/T_M1911_PolyCounter_ORM", f"{PKG_PTEX}/T_M1911_PolyCounter_N",
    f"{PKG_PTEX}/T_M1911_PolyShell_BC", f"{PKG_PTEX}/T_M1911_PolyShell_ORM", f"{PKG_PTEX}/T_M1911_PolyShell_N",
    f"{PKG_SB2}/Textures/T_SB2_MainBody_BC_4K", f"{PKG_SB2}/Textures/T_SB2_GripPanels_BC_2K",
):
    tx = u.load_asset(tp)
    if isinstance(tx, u.Texture2D) and hasattr(tx, "set_force_mip_levels_to_be_resident"):
        tx.set_force_mip_levels_to_be_resident(180.0)

origin = u.Vector(0.0, 0.0, 58000.0)
studio_actors = []
def spawn_a(cls, loc, rot=None):
    a = ACT_SUB.spawn_actor_from_class(cls, loc, rot or u.Rotator(), transient=True)
    studio_actors.append(a); return a

cube = u.load_asset("/Engine/MapTemplates/Sky/SunsetAmbientCubemap")
for rot, power, col in [
    (u.Rotator(-28, -35, 0), 4.6, u.LinearColor(1.00, 0.98, 0.95, 1.0)),
    (u.Rotator(-20, 145, 0), 3.6, u.LinearColor(0.88, 0.95, 1.00, 1.0)),
    (u.Rotator(-60,  55, 0), 2.4, u.LinearColor(0.96, 0.98, 1.00, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 300), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power); dl.light_component.set_light_color(col); dl.light_component.set_cast_shadows(False)

pt_lights = []
for pt_off, pt_int in [((-50, 18, 30), 340.0), ((50, 18, 30), 340.0), ((-42, -26, -6), 240.0), ((42, -26, -6), 240.0), ((0, 6, 56), 260.0)]:
    pl = spawn_a(u.PointLight, origin + u.Vector(*pt_off))
    pl.point_light_component.set_mobility(u.ComponentMobility.MOVABLE)
    pl.point_light_component.set_intensity_units(u.LightUnits.LUMENS)
    pl.point_light_component.set_intensity(pt_int); pl.point_light_component.set_attenuation_radius(450.0)
    pl.point_light_component.set_light_color(u.LinearColor(0.96, 0.98, 1.00, 1.0)); pl.point_light_component.set_cast_shadows(False)
    pt_lights.append((pl, pt_off))

RT_W, RT_H = 1280, 800
rt = u.RenderingLibrary.create_render_target2d(world, RT_W, RT_H, u.TextureRenderTargetFormat.RTF_RGBA8, u.LinearColor(0.08, 0.10, 0.13, 1.0))
cap_a = spawn_a(u.SceneCapture2D, origin + u.Vector(60, 0, 0))
cap = cap_a.capture_component2d
cap.texture_target = rt; cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
cap.primitive_render_mode = u.SceneCapturePrimitiveRenderMode.PRM_USE_SHOW_ONLY_LIST
cap.post_process_blend_weight = 1.0
cap.set_editor_property("capture_every_frame", False); cap.set_editor_property("capture_on_movement", False)
cap.set_editor_property("override_custom_near_clipping_plane", True); cap.set_editor_property("custom_near_clipping_plane", 0.5)
pps = cap.post_process_settings
pps.set_editor_property("override_auto_exposure_method", True); pps.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
pps.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True); pps.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
pps.set_editor_property("override_auto_exposure_bias", True); pps.set_editor_property("auto_exposure_bias", 0.95)
if cube:
    for k, v in [("ambient_cubemap", cube), ("override_ambient_cubemap_intensity", True), ("ambient_cubemap_intensity", 1.05)]:
        try: pps.set_editor_property(k, v)
        except Exception: pass
pps.set_editor_property("override_bloom_intensity", True); pps.set_editor_property("bloom_intensity", 0.12)
pps.set_editor_property("override_vignette_intensity", True); pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True); pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True); pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps

bg_actor = spawn_a(u.StaticMeshActor, origin)
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE); bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 40.0, 40.0)); bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg: mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.075, 0.092, 0.120, 1.0))


def gun_frame_rel(sk_asset):
    tmp = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, origin, u.Rotator(), transient=True)
    c = tmp.skeletal_mesh_component; c.set_skeletal_mesh_asset(sk_asset)
    bind_root = c.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_COMPONENT)
    rel = u.MathLibrary.make_relative_transform(u.Transform(), bind_root)
    ACT_SUB.destroy_actor(tmp)
    return rel


def shoot_scene(fname, sk_asset, sm_mag, rounds, cam_off, tgt_off, fov=28.0, warmup=20, hide_gun_mag=False, gun_visible=True):
    rel_f = gun_frame_rel(sk_asset)
    pa = ACT_SUB.spawn_actor_from_class(u.SkeletalMeshActor, origin, u.Rotator(), transient=True)
    pc = pa.skeletal_mesh_component
    pc.set_mobility(u.ComponentMobility.MOVABLE); pc.set_skeletal_mesh_asset(sk_asset); pc.set_forced_lod(1); pc.set_bounds_scale(5.0)
    pc.set_custom_primitive_data_float(15, float(rounds) / 64.0)
    for i, m in enumerate(sk_asset.materials):
        sn = str(m.material_slot_name)
        mat_name = m.material_interface.get_name() if m.material_interface else ""
        hide = (
            sn == "M_N9_ReserveMagazine"
            or i < 3 or "BareSkin" in mat_name or "Mannequin" in mat_name or "Arm" in sn
            or (hide_gun_mag and sn in ("M_N9_Magazine", "M_N9_MagCounter"))
        )
        if hide:
            pc.show_material_section(i, i, False, 0)

    bone_w = pc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
    gun_w = u.MathLibrary.compose_transforms(rel_f, bone_w)

    ma = None
    if sm_mag is not None:
        ma = ACT_SUB.spawn_actor_from_class(u.StaticMeshActor, origin, u.Rotator(), transient=True)
        mc = ma.static_mesh_component
        mc.set_mobility(u.ComponentMobility.MOVABLE); mc.set_static_mesh(sm_mag)
        mc.set_editor_property("forced_lod_model", 1); mc.set_cast_shadow(False)
        mc.set_custom_primitive_data_float(15, float(rounds) / 64.0)
        ma.set_actor_transform(gun_w, False, True)

    tgt_w = u.MathLibrary.transform_location(gun_w, u.Vector(*tgt_off))
    eye_w = u.MathLibrary.transform_location(gun_w, u.Vector(*cam_off))
    up_w  = u.MathLibrary.transform_direction(gun_w, u.Vector(0.0, 0.0, 1.0)).normal()
    cam_rot = u.MathLibrary.make_rot_from_xz((tgt_w - eye_w).normal(), up_w)
    for pl, pt_off in pt_lights:
        pl.set_actor_location(u.MathLibrary.transform_location(gun_w, u.Vector(*pt_off)), False, False)

    view_dir = (tgt_w - eye_w).normal()
    bg_pos = tgt_w + view_dir * 120.0
    bg_actor.set_actor_location_and_rotation(bg_pos, u.MathLibrary.find_look_at_rotation(bg_pos, eye_w), False, False)

    cap.clear_show_only_components()
    cap.show_only_component(bg_comp)
    if gun_visible:
        cap.show_only_actor_components(pa)
    if ma is not None:
        cap.show_only_actor_components(ma)
    cap.set_editor_property("fov_angle", float(fov))
    cap_a.set_actor_location_and_rotation(eye_w, cam_rot, False, False)
    u.AutomationLibrary.finish_loading_before_screenshot()
    for _ in range(int(warmup)):
        cap.capture_scene()
        u.RenderingLibrary.read_render_target_raw_pixel(world, rt, RT_W // 2, RT_H // 2, False)
    u.RenderingLibrary.export_render_target(world, rt, str(SHOT_DIR), fname)
    out_p = SHOT_DIR / fname
    assert out_p.is_file(), out_p
    u.log(f"QA_45ACP_CAPTURED {fname}")
    ACT_SUB.destroy_actor(pa)
    if ma is not None:
        ACT_SUB.destroy_actor(ma)
    return str(out_p)


sk_sb2 = u.load_asset(f"{PKG_SB2}/SK_N9_SplitBolt_Manny")
sk_fac = u.load_asset("/Game/Weapons/PistolFamily/R3/M1911/Single/SK_N9_Manny")
sm_p7  = u.load_asset(f"{PKG_PMESH}/SM_M1911_Polymer_Standard")
sm_p10 = u.load_asset(f"{PKG_PMESH}/SM_M1911_Polymer_Long")

# Exact same grip macro camera (-21.0, -2.8, -3.8) -> (0.0, -2.8, -4.4) as step10c for 1:1 Before vs After!
receipt["shots"]["01_sb2_grip_macro_7rd"] = shoot_scene("01_sb2_grip_macro_7rd.png", sk_sb2, None, 7, (-21.0, -2.8, -3.8), (0.0, -2.8, -4.4), fov=28.0, warmup=80)
receipt["shots"]["02_sb2_grip_macro_4rd"] = shoot_scene("02_sb2_grip_macro_4rd.png", sk_sb2, None, 4, (-21.0, -2.8, -3.8), (0.0, -2.8, -4.4), fov=28.0, warmup=18)
receipt["shots"]["03_sb2_full_left"]      = shoot_scene("03_sb2_full_left.png",      sk_sb2, None, 7, (-50.0,  6.5, -1.5), (0.0,  6.5, -2.2), fov=34.0, warmup=18)
receipt["shots"]["04_poly_std_7rd"]       = shoot_scene("04_poly_std_7rd.png",       sk_fac, sm_p7,  7, (-26.0, -3.4, -4.5), (0.0, -3.4, -4.5), fov=32.0, warmup=18, hide_gun_mag=True, gun_visible=False)
receipt["shots"]["05_poly_long_10rd"]     = shoot_scene("05_poly_long_10rd.png",     sk_fac, sm_p10, 10, (-34.0, -3.8, -5.6), (0.0, -3.8, -5.6), fov=32.0, warmup=18, hide_gun_mag=True, gun_visible=False)
receipt["shots"]["06_poly_long_on_sb2"]   = shoot_scene("06_poly_long_on_sb2.png",   sk_sb2, sm_p10, 10, (-52.0,  5.5, -2.6), (0.0,  5.5, -3.2), fov=34.0, warmup=18, hide_gun_mag=True, gun_visible=True)

for a in list(studio_actors):
    ACT_SUB.destroy_actor(a)

(PROD_UPG / "ue5_45acp_upgrade_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP11B_45ACP_ROUNDS_UE5_ALL_PASS")
