"""UE 5.8 Headless Importer & D3D12 SM6 Verifier for 「圣泉白鸢尾 (sunken_spring_iris)」 V2.

Upgrades all formal UE5 assets for sunken_spring_iris:
  1) Imports 2048x2048 Botanical PBR Texture Atlas into /Game/Dungeons/HedgeMaze/SunkenSpringIris/Textures/:
       - T_HM_SpringIris_BC  (sRGB, TC_DEFAULT)
       - T_HM_SpringIris_N   (Linear, TC_NORMALMAP, flip_green_channel=True OpenGL->DX)
       - T_HM_SpringIris_ORS (Linear, TC_MASKS: R=AO, G=Roughness, B=SubsurfaceTranslucency)
  2) Builds /Game/Dungeons/HedgeMaze/SunkenSpringIris/Materials/M_HM_SpringIris
       (Opaque + TwoSided + MSM_TWO_SIDED_FOLIAGE subsurface translucency, SM6 zero-error)
     and removes the 5 legacy V1 flat Constant3Vector pickup materials.
  3) Re-imports SM_HM_T3_SpringIris_01..08 and SM_HM_T3_SpringIris_Pickup with handcrafted 3 LODs
     (Non-Nanite for crisp green CustomDepth highlight outline, screen sizes [1.0, 0.35, 0.14]).
  4) Re-imports official 512x1024 RGBA icon /Game/ColdSteelData/Icons/Forageables/sunken_spring_iris.
  5) Captures 3 real UE 5.8 D3D12 SM6 verification renders (Macro Close-Up, T3 SW Clump, Full Pool).

Run via (with UnrealEditor closed):
  UnrealEditor-Cmd.exe D:/FPS3D/FPSGAME/FPSGAME.uproject
    "-ExecutePythonScript=D:/FPS3D/FPSGAME/Tools/WorldGeneration/HedgeMaze/SunkenSpringIris/import_spring_iris_v2_ue5.py"
    -RenderOffscreen -D3D12 -unattended -nop4 -nosplash -NoSound -stdout -FullStdOutLogOutput
"""
import json
import os
import time
from pathlib import Path
import unreal as u

IRIS_SRC     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/SunkenSpringIris")
IRIS_REV     = Path(r"F:/FPSGAMEData/ArtReviews/HedgeMaze/20261221-SunkenSpringIris")
CONTENT_ROOT = Path(r"D:/FPS3D/FPSGAME/Content")
MANIFEST_V2  = IRIS_SRC / "spring_iris_v2_manifest.json"
IRIS_REV.mkdir(parents=True, exist_ok=True)

TOOLS  = u.AssetToolsHelpers.get_asset_tools()
LIB    = u.MaterialEditingLibrary
EAL    = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

DEST_ROOT = "/Game/Dungeons/HedgeMaze/SunkenSpringIris"
DEST_MESH = f"{DEST_ROOT}/Meshes"
DEST_MAT  = f"{DEST_ROOT}/Materials"
DEST_TEX  = f"{DEST_ROOT}/Textures"


def save_asset(asset):
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")


def import_tex(src_file: str, dest_folder: str, name: str, kind: str, max_size: int = 2048):
    EAL.make_directory(dest_folder)
    path = f"{dest_folder}/{name}"
    task = u.AssetImportTask()
    task.filename = src_file
    task.destination_path = dest_folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])
    tex = u.load_asset(path)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {path}")

    if kind == "UI":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    elif kind == "BC":
        tex.set_editor_property("srgb", True)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("max_texture_size", max_size)
    elif kind == "ORS":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("max_texture_size", max_size)
    elif kind == "N":
        tex.set_editor_property("srgb", False)
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        # Source normal map is OpenGL (+Y up); flip green channel to UE5 DirectX (-Y up) convention!
        tex.set_editor_property("flip_green_channel", True)
        tex.set_editor_property("max_texture_size", max_size)
    save_asset(tex)
    return tex


def build_master_foliage_material(t_bc, t_n, t_ors):
    EAL.make_directory(DEST_MAT)
    mpath = f"{DEST_MAT}/M_HM_SpringIris"
    mat = u.load_asset(mpath)
    if not mat:
        mat = TOOLS.create_asset("M_HM_SpringIris", DEST_MAT, u.Material, u.MaterialFactoryNew())

    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    # BaseColor sample
    s_bc = LIB.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -260)
    s_bc.set_editor_property("texture", t_bc)
    s_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    LIB.connect_material_property(s_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)

    # Normal sample (OpenGL->DX already handled on texture asset)
    s_n = LIB.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 20)
    s_n.set_editor_property("texture", t_n)
    s_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    LIB.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)

    # ORS Masks sample (R=AO, G=Roughness, B=Subsurface Translucency Mask)
    s_ors = LIB.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 320)
    s_ors.set_editor_property("texture", t_ors)
    s_ors.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    LIB.connect_material_property(s_ors, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    LIB.connect_material_property(s_ors, "G", u.MaterialProperty.MP_ROUGHNESS)

    c_met = LIB.create_material_expression(mat, u.MaterialExpressionConstant, -320, -40)
    c_met.r = 0.0
    LIB.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)

    c_spec = LIB.create_material_expression(mat, u.MaterialExpressionConstant, -320, 40)
    c_spec.r = 0.44
    LIB.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    # Backlit Botanical Subsurface Color = BC.RGB * (ORS.B * 0.92)
    c_sss_gain = LIB.create_material_expression(mat, u.MaterialExpressionConstant, -420, 560)
    c_sss_gain.r = 0.92
    mul_mask = LIB.create_material_expression(mat, u.MaterialExpressionMultiply, -260, 480)
    LIB.connect_material_expressions(s_ors, "B", mul_mask, "A")
    LIB.connect_material_expressions(c_sss_gain, "", mul_mask, "B")

    mul_sss = LIB.create_material_expression(mat, u.MaterialExpressionMultiply, -110, 400)
    LIB.connect_material_expressions(s_bc, "RGB", mul_sss, "A")
    LIB.connect_material_expressions(mul_mask, "", mul_sss, "B")
    LIB.connect_material_property(mul_sss, "", u.MaterialProperty.MP_SUBSURFACE_COLOR)

    errs = LIB.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_HM_SpringIris compile errors: {errs}")
    save_asset(mat)
    u.log("[SpringIrisV2] Built M_HM_SpringIris (MSM_TWO_SIDED_FOLIAGE, TwoSided=True, 0 errors)")
    return mat


def import_lodgroup_mesh(fbx_path: str, name: str, mat):
    EAL.make_directory(DEST_MESH)
    mpath = f"{DEST_MESH}/{name}"

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    imp = opts.static_mesh_import_data
    imp.combine_meshes = False
    imp.import_mesh_lo_ds = True
    imp.auto_generate_collision = False
    imp.generate_lightmap_u_vs = False
    imp.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DEST_MESH
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sm = u.load_asset(mpath)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {mpath}")

    sm.modify()
    SM_SUB.remove_collisions(sm)
    for idx in range(len(sm.static_materials)):
        sm.set_material(idx, mat)

    # Non-Nanite so CustomDepth green focus outline renders cleanly on individual stalks & pickup!
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    n_lods = int(sm.get_num_lods())
    if SM_SUB and n_lods >= 3:
        SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.35, 0.14])

    save_asset(sm)
    b = sm.get_bounding_box()
    tris_per_lod = [int(sm.get_num_triangles(i)) for i in range(n_lods)]
    u.log(
        f"[SpringIrisV2] IMPORTED {name} lods={n_lods} tris={tris_per_lod} "
        f"lo=({b.min.x:.1f},{b.min.y:.1f},{b.min.z:.1f}) hi=({b.max.x:.1f},{b.max.y:.1f},{b.max.z:.1f})"
    )
    return {"name": name, "lods": n_lods, "tris": tris_per_lod}


def cleanup_legacy_flat_materials():
    legacy = [
        "M_HM_SpringIris_PetalIvory",
        "M_HM_SpringIris_PetalBlueWhite",
        "M_HM_SpringIris_BeardHoney",
        "M_HM_SpringIris_StemReed",
        "M_HM_SpringIris_LeafBlueGreen",
    ]
    removed = []
    for nm in legacy:
        p = f"{DEST_MAT}/{nm}"
        if EAL.does_asset_exist(p):
            if EAL.delete_asset(p):
                removed.append(nm)
    u.log(f"[SpringIrisV2] Cleaned legacy V1 flat materials: {removed}")


def snap_d3d12_verification(manifest, mat_iris):
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    ed_sub    = u.get_editor_subsystem(u.UnrealEditorSubsystem)
    world     = ed_sub.get_editor_world()
    u.SystemLibrary.execute_console_command(world, "r.Streaming.PoolSize 2048")
    u.SystemLibrary.execute_console_command(world, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(world, "r.TextureStreaming 0")

    def clear_world():
        for a in list(actor_sub.get_all_level_actors()):
            try:
                actor_sub.destroy_actor(a)
            except Exception:
                pass

    def make_capture(res_x, res_y, bias=0.25):
        rt = u.RenderingLibrary.create_render_target2d(world, res_x, res_y, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cap_actor = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 0, 100), u.Rotator(0, 0, 0))
        cap = cap_actor.capture_component2d
        cap.texture_target = rt
        cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
        cap.set_editor_property("capture_every_frame", False)
        cap.set_editor_property("capture_on_movement", False)
        cap.set_editor_property("always_persist_rendering_state", True)
        pp = cap.get_editor_property("post_process_settings")
        for prop, val in {
            "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
            "auto_exposure_apply_physical_camera_exposure": False,
            "auto_exposure_bias": bias,
            "bloom_intensity": 0.10,
            "vignette_intensity": 0.12,
        }.items():
            pp.set_editor_property("override_" + prop, True)
            pp.set_editor_property(prop, val)
        cap.set_editor_property("post_process_settings", pp)
        return cap_actor, cap, rt

    def warmup_and_snap(cap_actor, cap, rt, cam_loc, target, fov, out_path: Path):
        if out_path.exists():
            out_path.unlink()
        rot = u.MathLibrary.find_look_at_rotation(cam_loc, target)
        cap_actor.set_actor_location_and_rotation(cam_loc, rot, False, True)
        cap.fov_angle = float(fov)
        u.AutomationLibrary.finish_loading_before_screenshot()
        cap.capture_scene()
        if hasattr(u.ForestVillageRegion, "flush_all_shader_compilation"):
            u.ForestVillageRegion.flush_all_shader_compilation()
        u.AutomationLibrary.finish_loading_before_screenshot()
        for _ in range(6):
            cap.capture_scene()
            time.sleep(0.04)
        u.RenderingLibrary.export_render_target(world, rt, str(out_path.parent), out_path.name)
        sz = out_path.stat().st_size if out_path.exists() else 0
        u.log(f"[D3D12-V2] Snapped {out_path.name} size={sz}")

    # --- SHOT 1: UE 5.8 D3D12 Macro Studio Close-Up (Pool Stalk 05 + Ground Pickup Side-by-Side!) ---
    clear_world()
    cube = u.load_asset("/Engine/BasicShapes/Cube")
    bmat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl, col in (
        (u.Vector(0, 0, -2.0),     u.Vector(6.0, 6.0, 0.04), (0.09, 0.11, 0.12)),
        (u.Vector(0, 140.0, 60.0), u.Vector(6.0, 0.1, 3.0),  (0.11, 0.14, 0.16)),
    ):
        a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        a.static_mesh_component.set_static_mesh(cube)
        a.static_mesh_component.set_world_scale3d(scl)
        a.static_mesh_component.set_cast_shadow(False)
        if bmat:
            mid = a.static_mesh_component.create_dynamic_material_instance(0, bmat)
            if mid:
                mid.set_vector_parameter_value("Color", u.LinearColor(col[0], col[1], col[2], 1.0))

    # Key light from front-left + strong warm-cool rim/backlight from behind to verify TwoSidedFoliage SSS!
    for pitch, yaw, inten, rgb, sh in (
        (-30.0,   55.0, 3.8, (1.00, 0.97, 0.92), True),
        (-22.0, -135.0, 3.4, (0.92, 0.98, 1.00), False),  # Backlight -> illuminates petal translucency!
        (-18.0,  140.0, 1.6, (0.86, 0.93, 1.00), False),
    ):
        dl = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 220), u.Rotator(0, pitch, yaw))
        lc = dl.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(inten))
        lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
        lc.set_editor_property("cast_shadows", bool(sh))
    sl = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 200), u.Rotator(0, 0, 0))
    sl.light_component.set_editor_property("intensity", 1.1)
    sl.light_component.set_editor_property("real_time_capture", False)
    sl.light_component.recapture_sky()

    # Spawn Pool Stalk 05 upright (shifted up so blossom at Z~22cm) + Ground Pickup laying in front-right!
    a_st = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(-14.0, 0.0, -18.0), u.Rotator(0, 0, 180.0))
    a_st.static_mesh_component.set_static_mesh(u.load_asset(f"{DEST_MESH}/SM_HM_T3_SpringIris_05"))
    a_st.static_mesh_component.set_material(0, mat_iris)

    a_pk = actor_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(18.0, -8.0, 0.2), u.Rotator(0, 0, -25.0))
    a_pk.static_mesh_component.set_static_mesh(u.load_asset(f"{DEST_MESH}/SM_HM_T3_SpringIris_Pickup"))
    a_pk.static_mesh_component.set_material(0, mat_iris)

    cap_a, cap_c, rt = make_capture(1600, 900, bias=0.20)
    warmup_and_snap(cap_a, cap_c, rt, u.Vector(2.0, -68.0, 28.0), u.Vector(2.0, -2.0, 14.0), 40.0,
                    IRIS_REV / "03_V2_SpringIris_Macro_Studio_D3D12.png")

    # --- SHOT 2 & 3: Exact T3 Sunken Pool Assembly (SW Clump Close-Up + Full Pool Overview!) ---
    clear_world()
    sl2 = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 500), u.Rotator(0, 0, 0))
    sl2.light_component.set_editor_property("intensity", 2.0)
    sl2.light_component.set_editor_property("real_time_capture", False)
    sl2.light_component.recapture_sky()
    for pitch, yaw, inten, rgb, sh in (
        (-38.0,   42.0, 4.8, (0.94, 0.97, 1.00), True),
        (-28.0, -140.0, 2.4, (1.00, 0.90, 0.78), False),
    ):
        dl2 = actor_sub.spawn_actor_from_class(u.DirectionalLight, u.Vector(0, 0, 600), u.Rotator(0, pitch, yaw))
        lc2 = dl2.get_component_by_class(u.DirectionalLightComponent)
        lc2.set_mobility(u.ComponentMobility.MOVABLE)
        lc2.set_editor_property("intensity", float(inten))
        lc2.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
        lc2.set_editor_property("cast_shadows", bool(sh))

    mat_tide  = u.load_asset("/Game/Fluids/ClearwaterV2/M_CW2_Stone") or u.load_asset("/Game/Dungeons/HedgeMaze/PlanA41/Materials/M_HM_A41_Tideline")
    mat_water = u.load_asset("/Game/Fluids/ClearwaterV2/MI_CW2_Spring") or u.load_asset("/Game/Dungeons/HedgeMaze/PlanA41/Materials/MI_HM_A41_Spring")

    def spawn_part(mesh_path, loc, mat_override=None):
        a = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        sm = u.load_asset(mesh_path)
        if sm:
            a.static_mesh_component.set_static_mesh(sm)
            if mat_override:
                a.static_mesh_component.set_material(0, mat_override)
        return a

    spawn_part("/Game/Dungeons/HedgeMaze/PlanA41/Meshes/SM_HM_A41_Steps", u.Vector(0, 0, 0), mat_tide)
    spawn_part("/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Font",  u.Vector(0, 0, 0), mat_tide)
    spawn_part("/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Rose",  u.Vector(0, 0, 0), mat_tide)
    spawn_part("/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Bank",  u.Vector(0, 0, 0), mat_tide)
    spawn_part("/Game/Dungeons/HedgeMaze/PlanA40/Meshes/SM_HM_A40_Pool",  u.Vector(0, 0, -32.1), mat_water)

    # Spawn all 8 upgraded sculpted stalks at exact ue_root_cm positions with M_HM_SpringIris!
    for st in manifest["stalks"]:
        rx, ry, rz = st["ue_root_cm"]
        spawn_part(f"{DEST_MESH}/{st['name']}", u.Vector(rx, ry, rz), mat_iris)

    # Spawn upgraded ground pickup sprig on stone apron beside SW clump!
    spawn_part(f"{DEST_MESH}/SM_HM_T3_SpringIris_Pickup", u.Vector(-475.0, 215.0, 0.5), mat_iris)

    cap_a2, cap_c2, rt2 = make_capture(1600, 900, bias=0.42)
    warmup_and_snap(cap_a2, cap_c2, rt2, u.Vector(-540.0, 345.0, 108.0), u.Vector(-385.0, 214.0, 18.0), 42.0,
                    IRIS_REV / "04_V2_SunkenPool_SW_Clump_D3D12.png")
    warmup_and_snap(cap_a2, cap_c2, rt2, u.Vector(-620.0, 560.0, 310.0), u.Vector(0.0, 0.0, -15.0), 56.0,
                    IRIS_REV / "05_V2_SunkenPool_Overview_D3D12.png")


def main():
    manifest = json.loads(MANIFEST_V2.read_text(encoding="utf-8"))
    tex_info = manifest["textures"]

    # 1. Import 2K Botanical PBR Texture Atlas
    t_bc  = import_tex(tex_info["bc"],  DEST_TEX, "T_HM_SpringIris_BC",  "BC",  2048)
    t_n   = import_tex(tex_info["n"],   DEST_TEX, "T_HM_SpringIris_N",   "N",   2048)
    t_ors = import_tex(tex_info["ors"], DEST_TEX, "T_HM_SpringIris_ORS", "ORS", 2048)

    # 2. Build TwoSidedFoliage Master Material & remove legacy V1 flat materials
    mat_iris = build_master_foliage_material(t_bc, t_n, t_ors)

    # 3. Re-import all 8 sculpted 3-LOD pool stalks + 3-LOD ground pickup
    rep_meshes = []
    for st in manifest["stalks"]:
        rep_meshes.append(import_lodgroup_mesh(st["fbx"], st["name"], mat_iris))
    rep_meshes.append(import_lodgroup_mesh(manifest["pickup"]["fbx"], manifest["pickup"]["name"], mat_iris))

    # 4. Delete unused legacy flat V1 pickup materials (now that SM_HM_T3_SpringIris_Pickup uses M_HM_SpringIris)
    cleanup_legacy_flat_materials()

    # 5. Re-import upgraded 512x1024 RGBA backpack icon
    import_tex(
        str(CONTENT_ROOT / "ColdSteelData/Icons/Forageables/sunken_spring_iris.png"),
        "/Game/ColdSteelData/Icons/Forageables",
        "sunken_spring_iris",
        "UI",
    )

    # 6. Capture real UE 5.8 D3D12 SM6 verification renders
    if os.getenv("SKIP_D3D12_SHOTS") != "1":
        snap_d3d12_verification(manifest, mat_iris)

    u.log(f"SPRING_IRIS_V2_UE5_IMPORT_OK=1 meshes={len(rep_meshes)} textures=3 mat=M_HM_SpringIris")


main()
