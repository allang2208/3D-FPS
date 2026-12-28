"""Step 8C: Import SM_M1911_DeadeyeBounty_GripSurface (4 LODs, 1 slot) + 3x 4K PBR Materials (Granular/Diamond/QuickDot,
native WeaponWetness via M_UGR2_Guard_Master) into /Game/Weapons/M1911/DeadeyeBounty_20261227/, then capture a 6-panel
UE 5.8 D3D12 SM6 close-up QA board proving exact original-contour fit, 3D gold Torx screws & rain wetness!
"""
import json
import os
import struct
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\Model_R3\GripSurface")
REV = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\M1911DeadeyeBounty_20261227\GripSurface")
SHOT_DIR = REV / "D3D12Shots"
SHOT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/M1911/DeadeyeBounty_20261227"
PKG_MESH = f"{PKG_ROOT}/Meshes"
PKG_MAT = f"{PKG_ROOT}/Materials"
PKG_TEX = f"{PKG_ROOT}/Textures"
MASTER_MAT = "/Game/Weapons/RearGripUGR2/Materials/M_UGR2_Guard_Master"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
ACT_SUB = u.get_editor_subsystem(u.EditorActorSubsystem)
AU = u.GeometryScript_AssetUtils
ED = u.GeometryScript_MeshEdits
NRM = u.GeometryScript_Normals
UVS = u.GeometryScript_UVs
MATS = u.GeometryScript_Materials
LU = u.GeometryScript_List


def pick(r, cls):
    if isinstance(r, tuple):
        for x in r:
            if isinstance(x, cls):
                return x
    return r


def ids(fn, *args):
    return list(LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList)))


def import_pbr_tex(png_path: Path, asset_name: str, kind: str):
    assert png_path.is_file(), png_path
    t = u.AssetImportTask()
    t.set_editor_property("filename", str(png_path))
    t.set_editor_property("destination_path", PKG_TEX)
    t.set_editor_property("destination_name", asset_name)
    t.set_editor_property("replace_existing", True)
    t.set_editor_property("replace_existing_settings", True)
    t.set_editor_property("automated", True)
    t.set_editor_property("save", False)
    AT.import_asset_tasks([t])
    tex = u.load_asset(f"{PKG_TEX}/{asset_name}")
    assert isinstance(tex, u.Texture2D), asset_name
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", 4096)
    tex.set_editor_property("lod_bias", 0)
    if kind == "BC":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    elif kind == "ORM":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    else:
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tex.set_editor_property("flip_green_channel", False)
    assert E.save_loaded_asset(tex, False)
    u.log(f"N9DE_GRIP_TEX_OK {asset_name} kind={kind} sz={tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()}")
    return tex


# 1. Load or import 3x 4K PBR MaterialInstances inheriting M_UGR2_Guard_Master (native WeaponWetness!)
master = u.load_asset(MASTER_MAT)
assert isinstance(master, u.MaterialInterface), f"Missing master: {MASTER_MAT}"
receipt = {"materials": {}, "mesh": {}, "PASS": True}
MIs = {}
skip_mats = os.environ.get("N9DE_GRIP_SKIP_MATS", "") == "1"
for suf in ("Granular", "Diamond", "QuickDot"):
    pref = f"N9DE_Grip_{suf}"
    mi_name = f"MI_{pref}"
    mi_pkg = f"{PKG_MAT}/{mi_name}"
    if skip_mats and E.does_asset_exist(mi_pkg):
        mi = u.load_asset(mi_pkg)
    else:
        src_dir = PROD / "Textures" / suf
        t_bc = import_pbr_tex(src_dir / f"T_{pref}_BaseColor_4K.png", f"T_{pref}_BC", "BC")
        t_orm = import_pbr_tex(src_dir / f"T_{pref}_ORM_4K.png", f"T_{pref}_ORM", "ORM")
        t_n = import_pbr_tex(src_dir / f"T_{pref}_NormalDX_4K.png", f"T_{pref}_N", "N")
        mi = u.load_asset(mi_pkg) if E.does_asset_exist(mi_pkg) else AT.create_asset(
            mi_name, PKG_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        MEL.set_material_instance_parent(mi, master)
        MEL.set_material_instance_texture_parameter_value(mi, u.Name("BaseColorMap"), t_bc)
        MEL.set_material_instance_texture_parameter_value(mi, u.Name("ORMMap"), t_orm)
        MEL.set_material_instance_texture_parameter_value(mi, u.Name("NormalMap"), t_n)
        MEL.update_material_instance(mi)
        assert E.save_loaded_asset(mi, False)
    sp = [str(n) for n in MEL.get_scalar_parameter_names(mi)]
    assert "WeaponWetness" in sp, f"Missing WeaponWetness on {mi_pkg}"
    MIs[suf] = mi
    receipt["materials"][mi_name] = {"pkg": mi_pkg, "wetness": True}
    u.log(f"N9DE_GRIP_MI_OK {mi_pkg} WeaponWetness=True")

# 2. Import unified 1-slot LowPoly mesh -> SM_M1911_DeadeyeBounty_GripSurface (4 explicit LODs, Non-Nanite, NoCollision)
bin_path = PROD / "deadeye_grip_combined_lp.bin"
assert bin_path.is_file(), bin_path
data = bin_path.read_bytes()
nv, nt = struct.unpack_from("<II", data, 0)
off = 8
pos = struct.unpack_from(f"<{nv * 3}f", data, off); off += nv * 12
nrm = struct.unpack_from(f"<{nv * 3}f", data, off); off += nv * 12
uv0 = struct.unpack_from(f"<{nv * 2}f", data, off); off += nv * 8
tri = struct.unpack_from(f"<{nt * 3}I", data, off)

dm = u.DynamicMesh()
MATS.enable_material_i_ds(dm)
UVS.set_num_uv_sets(dm, 1)

pos_list = [(pos[i * 3], pos[i * 3 + 1], pos[i * 3 + 2]) for i in range(nv)]
used_dir = set()
tri_list = []
for ti in range(nt):
    a, b, c = int(tri[ti * 3]), int(tri[ti * 3 + 1]), int(tri[ti * 3 + 2])
    if a == b or b == c or c == a:
        continue
    if (a, b) in used_dir or (b, c) in used_dir or (c, a) in used_dir:
        na = len(pos_list); pos_list.append(pos_list[a])
        nb = len(pos_list); pos_list.append(pos_list[b])
        nc = len(pos_list); pos_list.append(pos_list[c])
        a2, b2, c2 = na, nb, nc
    else:
        a2, b2, c2 = a, b, c
    used_dir.add((a2, b2)); used_dir.add((b2, c2)); used_dir.add((c2, a2))
    tri_list.append((a2, b2, c2, a, b, c))

v_ids = ids(ED.add_vertices_to_mesh, dm, LU.convert_array_to_vector_list([u.Vector(*p) for p in pos_list]), True)
t_ids = ids(ED.add_triangles_to_mesh, dm, LU.convert_array_to_triangle_list(
    [u.IntVector(v_ids[a2], v_ids[b2], v_ids[c2]) for a2, b2, c2, _, _, _ in tri_list]
), 0, True)
for tid, (_, _, _, oa, ob, oc) in zip(t_ids, tri_list):
    MATS.set_triangle_material_id(dm, tid, 0, True)
    gn = u.GeometryScriptTriangle()
    gn.vector0 = u.Vector(nrm[oa * 3], nrm[oa * 3 + 1], nrm[oa * 3 + 2])
    gn.vector1 = u.Vector(nrm[ob * 3], nrm[ob * 3 + 1], nrm[ob * 3 + 2])
    gn.vector2 = u.Vector(nrm[oc * 3], nrm[oc * 3 + 1], nrm[oc * 3 + 2])
    NRM.set_mesh_triangle_normals(dm, tid, gn, True)
    guv = u.GeometryScriptUVTriangle()
    guv.uv0 = u.Vector2D(uv0[oa * 2], uv0[oa * 2 + 1])
    guv.uv1 = u.Vector2D(uv0[ob * 2], uv0[ob * 2 + 1])
    guv.uv2 = u.Vector2D(uv0[oc * 2], uv0[oc * 2 + 1])
    UVS.set_mesh_triangle_u_vs(dm, 0, tid, guv, True)

sm_name = "SM_M1911_DeadeyeBounty_GripSurface"
sm_pkg = f"{PKG_MESH}/{sm_name}"
if not E.does_asset_exist(sm_pkg):
    assert E.duplicate_asset("/Game/Weapons/PistolGripSurface20260927/M1911/SM_M1911_GripSurface", sm_pkg), f"Duplicate failed: {sm_pkg}"
sm = u.load_asset(sm_pkg)
assert isinstance(sm, u.StaticMesh), sm_pkg

copy_opts = u.GeometryScriptCopyMeshToAssetOptions()
copy_opts.set_editor_property("enable_recompute_normals", False)
copy_opts.set_editor_property("enable_recompute_tangents", True)
copy_opts.set_editor_property("replace_materials", True)
copy_opts.set_editor_property("new_materials", [MIs["Diamond"]])
copy_opts.set_editor_property("new_material_slot_names", [u.Name("M_N9DE_GripSurface")])
copy_opts.set_editor_property("use_build_scale", False)
copy_opts.set_editor_property("emit_transaction", False)
copy_opts.set_editor_property("defer_mesh_post_edit_change", False)
lod_tgt = u.GeometryScriptMeshWriteLOD()
lod_tgt.set_editor_property("write_hi_res_source", False)
lod_tgt.set_editor_property("lod_index", 0)
AU.copy_mesh_to_static_mesh(dm, sm, copy_opts, lod_tgt)

# Non-Nanite, NoCollision, HighPrecisionUVs & Tangents, 4 explicit LODs!
nanite = sm.get_editor_property("nanite_settings")
nanite.set_editor_property("enabled", False)
sm.set_editor_property("nanite_settings", nanite)
sm.set_editor_property("allow_cpu_access", False)
SM_SUB.remove_collisions(sm)
SM_SUB.set_allow_cpu_access(sm, False)
bs0 = SM_SUB.get_lod_build_settings(sm, 0)
bs0.set_editor_property("use_full_precision_u_vs", True)
bs0.set_editor_property("use_high_precision_tangent_basis", True)
bs0.set_editor_property("recompute_normals", False)
bs0.set_editor_property("recompute_tangents", True)
SM_SUB.set_lod_build_settings(sm, 0, bs0)

red_opts = u.StaticMeshReductionOptions()
red_opts.set_editor_property("auto_compute_lod_screen_size", False)
lod_cfgs = []
for pct, scr in [(1.00, 1.00), (0.52, 0.22), (0.26, 0.08), (0.12, 0.03)]:
    s = u.StaticMeshReductionSettings()
    s.set_editor_property("percent_triangles", pct)
    s.set_editor_property("screen_size", scr)
    lod_cfgs.append(s)
red_opts.set_editor_property("reduction_settings", lod_cfgs)
SM_SUB.set_lods(sm, red_opts)
sm.set_material(0, MIs["Diamond"])
assert E.save_loaded_asset(sm, False)

lods = [int(SM_SUB.get_number_verts(sm, i)) for i in range(int(SM_SUB.get_lod_count(sm)))]
receipt["mesh"] = {"pkg": sm_pkg, "lods": len(lods), "lod_verts": lods, "slots": len(sm.get_editor_property("static_materials"))}
u.log(f"N9DE_GRIP_SM_OK {sm_pkg} lods={len(lods)} verts={lods}")

# 3. Live UE 5.8 D3D12 SM6 6-Panel Close-Up QA Board (force full 4K Mip-0 resident for crisp verification!)
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
for cmd in ("r.Streaming.PoolSize 4096", "r.Streaming.FullyLoadUsedTextures 1", "r.Streaming.Boost 10"):
    u.SystemLibrary.execute_console_command(world, cmd)
for suf in ("Granular", "Diamond", "QuickDot"):
    for k in ("BC", "ORM", "N"):
        tx = u.load_asset(f"{PKG_TEX}/T_N9DE_Grip_{suf}_{k}")
        if isinstance(tx, u.Texture2D) and hasattr(tx, "set_force_mip_levels_to_be_resident"):
            tx.set_force_mip_levels_to_be_resident(60.0)
for s in ("Crown", "Chassis", "Ivory"):
    for k in ("BC", "ORM", "N"):
        tx = u.load_asset(f"{PKG_TEX}/T_N9DE_{s}_{k}")
        if isinstance(tx, u.Texture2D) and hasattr(tx, "set_force_mip_levels_to_be_resident"):
            tx.set_force_mip_levels_to_be_resident(60.0)
origin = u.Vector(0.0, 0.0, 6800.0)
spawned = []


def spawn_a(cls, loc, rot):
    a = ACT_SUB.spawn_actor_from_class(cls, loc, rot, transient=True)
    spawned.append(a)
    return a


cube = None
for cpath in ("/Engine/MapTemplates/Sky/SunsetAmbientCubemap", "/Engine/MapTemplates/Sky/DaylightAmbientCubemap"):
    co = u.load_asset(cpath)
    if isinstance(co, u.TextureCube):
        cube = co; break

sl = spawn_a(u.SkyLight, origin + u.Vector(0, 0, 200), u.Rotator())
sl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
if cube:
    sl.light_component.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
    sl.light_component.set_editor_property("cubemap", cube)
sl.light_component.set_intensity(1.15)
sl.light_component.set_cast_shadows(False)
sl.light_component.recapture_sky()

for rot, power, col in [
    (u.Rotator(roll=0.0, pitch=-32.0, yaw=-142.0), 2.5, u.LinearColor(1.00, 0.96, 0.90, 1.0)),
    (u.Rotator(roll=0.0, pitch=-18.0, yaw=+148.0), 1.9, u.LinearColor(0.80, 0.90, 1.00, 1.0)),
    (u.Rotator(roll=0.0, pitch=-38.0, yaw=-35.0),  1.6, u.LinearColor(1.00, 0.94, 0.85, 1.0)),
]:
    dl = spawn_a(u.DirectionalLight, origin + u.Vector(0, 0, 250), rot)
    dl.light_component.set_mobility(u.ComponentMobility.MOVABLE)
    dl.light_component.set_intensity(power)
    dl.light_component.set_light_color(col)
    dl.light_component.set_cast_shadows(False)

softboxes = []
for lumens, w_cm, h_cm, col in [
    (75.0, 120.0, 120.0, u.LinearColor(1.00, 0.97, 0.92, 1.0)),
    (48.0, 120.0, 110.0, u.LinearColor(0.82, 0.91, 1.00, 1.0)),
    (85.0,  55.0, 110.0, u.LinearColor(1.00, 0.95, 0.86, 1.0)),
]:
    rl = spawn_a(u.RectLight, origin + u.Vector(0, 0, 100), u.Rotator())
    rc_l = rl.rect_light_component
    rc_l.set_mobility(u.ComponentMobility.MOVABLE)
    rc_l.set_editor_property("intensity_units", u.LightUnits.LUMENS)
    rc_l.set_intensity(lumens)
    rc_l.set_editor_property("source_width", w_cm)
    rc_l.set_editor_property("source_height", h_cm)
    rc_l.set_editor_property("attenuation_radius", 650.0)
    rc_l.set_light_color(col)
    rc_l.set_cast_shadows(False)
    softboxes.append(rl)

bg_actor = spawn_a(u.StaticMeshActor, origin, u.Rotator())
bg_comp = bg_actor.static_mesh_component
bg_comp.set_mobility(u.ComponentMobility.MOVABLE)
bg_comp.set_static_mesh(u.load_asset("/Engine/BasicShapes/Cube"))
bg_comp.set_world_scale3d(u.Vector(0.1, 20.0, 14.0))
bg_comp.set_cast_shadow(False)
mi_bg = bg_comp.create_dynamic_material_instance(0, u.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
if mi_bg:
    mi_bg.set_vector_parameter_value("Color", u.LinearColor(0.055, 0.062, 0.075, 1.0))

RT_W, RT_H = 1280, 768
rt = u.RenderingLibrary.create_render_target2d(
    world, RT_W, RT_H, u.TextureRenderTargetFormat.RTF_RGBA8, u.LinearColor(0.055, 0.062, 0.075, 1.0)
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
pps.set_editor_property("auto_exposure_bias", -0.10)
if cube:
    for k, v in [("ambient_cubemap", cube), ("override_ambient_cubemap_intensity", True), ("ambient_cubemap_intensity", 0.90)]:
        try:
            pps.set_editor_property(k, v)
        except Exception:
            pass
pps.set_editor_property("override_bloom_intensity", True)
pps.set_editor_property("bloom_intensity", 0.16)
pps.set_editor_property("override_vignette_intensity", True)
pps.set_editor_property("vignette_intensity", 0.0)
pps.set_editor_property("override_motion_blur_amount", True)
pps.set_editor_property("motion_blur_amount", 0.0)
pps.set_editor_property("override_dynamic_global_illumination_method", True)
pps.set_editor_property("dynamic_global_illumination_method", u.DynamicGlobalIlluminationMethod.NONE)
cap.post_process_settings = pps


def capture(tag, eye, tgt, actors, fov=26.0, warmup=12):
    vd = (tgt - eye).normal()
    upv = u.Vector(0, 0, 1)
    side = upv.cross(vd).normal()
    if side.length() < 0.01:
        side = u.Vector(1, 0, 0)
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
    u.RenderingLibrary.export_render_target(world, rt, str(SHOT_DIR), f"{tag}.png")
    u.log(f"N9DE_GRIP_CAPTURED {tag}")


sk_de = u.load_asset(f"{PKG_ROOT}/SK_N9_DeadeyeBounty_Manny")
gun_a = spawn_a(u.SkeletalMeshActor, origin, u.Rotator())
gun_c = gun_a.skeletal_mesh_component
gun_c.set_mobility(u.ComponentMobility.MOVABLE)
gun_c.set_skeletal_mesh_asset(sk_de)
gun_c.set_forced_lod(1)
walnut_idx = -1
for i, m in enumerate(sk_de.materials):
    sn = str(m.material_slot_name)
    if i < 3 or sn == "M_N9_ReserveMagazine":
        gun_c.show_material_section(i, i, False, 0)
    if sn == "M_N9_Walnut":
        walnut_idx = i

grip_a = spawn_a(u.StaticMeshActor, origin, u.Rotator())
grip_c = grip_a.static_mesh_component
grip_c.set_mobility(u.ComponentMobility.MOVABLE)
grip_c.set_static_mesh(sm)
grip_c.set_cast_shadow(False)

# Grip frame center in UE world (note Blender Y=+32.75 mm -> UE Y=-3.275 cm, Z=-4.33 cm; Left = +X in UE!)
grip_ctr = origin + u.Vector(0.0, -3.275, -4.33)
top_screw = origin + u.Vector(1.56, -1.83, -0.31)
fwd = u.Vector(0.0, 1.0, 0.0)
left = u.Vector(1.0, 0.0, 0.0)
up = u.Vector(0.0, 0.0, 1.0)

# 1. Original Deadeye Ivory Grip Contour (Baseline Reference — warmup=24 for crisp cubemap & Mip-0!)
grip_a.set_actor_hidden_in_game(True)
capture("01_ref_ivory_contour", grip_ctr + left * 34.0 + fwd * 4.0 + up * 4.5, grip_ctr + up * 1.2, [gun_a], fov=28.0, warmup=24)

# Hide M_N9_Walnut (exact live runtime ShowFactoryGrip(false) behavior!) & show bespoke Deadeye GripSurface
gun_c.show_material_section(walnut_idx, walnut_idx, False, 0)
grip_a.set_actor_hidden_in_game(False)

# 2. Granular (4K silicon-carbide stipple + 3D gold Torx screws)
grip_c.set_material(0, MIs["Granular"])
capture("02_granular_left", grip_ctr + left * 34.0 + fwd * 4.0 + up * 4.5, grip_ctr + up * 1.2, [gun_a, grip_a], fov=28.0, warmup=12)

# 3. Diamond (4K 45-deg tactical checkering + 3D gold Torx screws)
grip_c.set_material(0, MIs["Diamond"])
capture("03_diamond_left", grip_ctr + left * 34.0 + fwd * 4.0 + up * 4.5, grip_ctr + up * 1.2, [gun_a, grip_a], fov=28.0, warmup=12)

# 4. QuickDot (4K hexagonal speed dots + 3D gold Torx screws)
grip_c.set_material(0, MIs["QuickDot"])
capture("04_quickdot_left", grip_ctr + left * 34.0 + fwd * 4.0 + up * 4.5, grip_ctr + up * 1.2, [gun_a, grip_a], fov=28.0, warmup=12)

# 5. 5x MACRO Close-Up: Top 3D Gold Countersunk Torx Screw + Gold Mag Release + CNC Thumb Scoop Bevel (Diamond)
grip_c.set_material(0, MIs["Diamond"])
capture("05_macro_screw_scoop", top_screw + left * 10.5 + fwd * 4.2 + up * 2.2, top_screw + fwd * 0.4 - up * 0.6, [gun_a, grip_a], fov=25.0, warmup=10)

# 6. Right-Side Oblique 3/4 + Rain Wetness (WeaponWetness=0.85 on QuickDot + chassis!)
mid_g = grip_c.create_dynamic_material_instance(0, MIs["QuickDot"])
if mid_g:
    mid_g.set_scalar_parameter_value("WeaponWetness", 0.85)
for i, m in enumerate(sk_de.materials):
    if i >= 3 and "Magazine" not in str(m.material_slot_name) and i != walnut_idx:
        md = gun_c.create_dynamic_material_instance(i, m.material_interface)
        if md:
            md.set_scalar_parameter_value("WeaponWetness", 0.85)
capture("06_right_wet_085", grip_ctr - left * 28.0 + fwd * 14.0 + up * 7.0, grip_ctr + up * 0.5, [gun_a, grip_a], fov=28.0, warmup=10)

(PROD / "deadeye_grip_ue5_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
u.log("STEP8C_DEADEYE_GRIP_UE5_DONE")

for a in spawned:
    try:
        ACT_SUB.destroy_actor(a)
    except Exception:
        pass
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
