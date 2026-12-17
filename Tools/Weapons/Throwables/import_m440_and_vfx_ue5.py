"""Headless UE 5.8 Importer for M-440 INCENDIARY / THERMITE GRENADE + AAA Thermite VFX + 48kHz Audio.

Packages created / updated:
  1) /Game/Weapons/Throwables/M440Incendiary/
       - T_M440_Incendiary_{BaseColor,ORM,Normal} (4K streaming PBR)
       - M_M440_Incendiary + MI_M440_Incendiary (SM6 Opaque DefaultLit)
       - SM_M440_Incendiary_Full (3-LOD Non-Nanite + capsule simple collision)
       - SM_M440_Incendiary_Body (3-LOD Non-Nanite + sphere simple collision)
       - SM_M440_Incendiary_Spoon (1-LOD Non-Nanite + box simple collision)
       - SM_M440_Incendiary_PinRing (1-LOD Non-Nanite + box simple collision)
       - SM_M440_Incendiary_PinRing_FingerPivot (1-LOD Non-Nanite, NoCollision)
  2) /Game/Weapons/Throwables/VFX/
       - T_M440_{MoltenPool,ThermiteFlame} (1024 streaming)
       - M_M440_{MoltenPool,ThermiteSpark} (SM6)
       - SM_M440_{MoltenDisc,SparkShard} (1-LOD Non-Nanite, NoCollision)
  3) /Game/Weapons/Throwables/Audio/
       - S_M440_ThermiteIgnite (48kHz/24-bit WAV, one-shot)
       - S_M440_FireZoneLoop (48kHz/24-bit WAV, looping=True)

Run via UnrealEditor-Cmd:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript ^
    -script=D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/import_m440_and_vfx_ue5.py ^
    -unattended -nosplash -NullRHI
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M440Incendiary")
TEX_DIR = PROD_DIR / "Textures"
FBX_DIR = PROD_DIR / "FBX"
VFX_DIR = PROD_DIR / "VFX"
AUD_DIR = PROD_DIR / "Audio"

BATCH_DIR = Path(r"F:/FPSGAMEData/ArtProduction/Throwables/M440Incendiary_UE5_20261216")
BATCH_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = BATCH_DIR / "m440_ue5_import_receipt.json"

DST_GRENADE = "/Game/Weapons/Throwables/M440Incendiary"
DST_VFX = "/Game/Weapons/Throwables/VFX"
DST_AUDIO = "/Game/Weapons/Throwables/Audio"

# Disable Interchange FBX override so classic FbxImportUI + StaticMeshEditorSubsystem.import_lod work deterministically
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
MEL = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Failed to load asset: {path}")
    return obj


def make_ci(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def get_or_create_material(pkg_dir: str, name: str) -> u.Material:
    EAL.make_directory(pkg_dir)
    path = f"{pkg_dir}/{name}"
    mat = u.load_asset(path)
    if not mat:
        mat = TOOLS.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Cannot create material {path}")
    MEL.delete_all_material_expressions(mat)
    return mat


def import_texture(src: Path, dst_dir: str, name: str, srgb: bool, compression, lod_group, max_size: int = 4096) -> u.Texture2D:
    if not src.exists():
        raise FileNotFoundError(src)
    EAL.make_directory(dst_dir)
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = dst_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = must_load(f"{dst_dir}/{name}")
    tex.set_editor_property("srgb", srgb)
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("lod_group", lod_group)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", max_size)
    tex.modify()
    EAL.save_loaded_asset(tex, False)
    print(f"[TEX] {dst_dir}/{name} sRGB={srgb} max={max_size} stream=True", flush=True)
    return tex


def import_sound(src: Path, dst_dir: str, name: str, looping: bool = False) -> u.SoundWave:
    if not src.exists():
        raise FileNotFoundError(src)
    EAL.make_directory(dst_dir)
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = dst_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    snd = must_load(f"{dst_dir}/{name}")
    if looping:
        try:
            snd.set_editor_property("looping", True)
        except Exception:
            pass
    snd.modify()
    EAL.save_loaded_asset(snd, False)
    dur = float(snd.get_editor_property("duration"))
    print(f"[AUDIO] {dst_dir}/{name} dur={dur:.3f}s looping={looping}", flush=True)
    return snd


def import_static_mesh(
    fbx_lod0: Path,
    dst_dir: str,
    name: str,
    material,
    extra_lods: list[Path] | None = None,
    lod_screen_sizes: list[float] | None = None,
    simple_collision: str = "none",
    import_normals: bool = True,
) -> dict:
    if not fbx_lod0.exists():
        raise FileNotFoundError(fbx_lod0)
    EAL.make_directory(dst_dir)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    smd = opts.static_mesh_import_data
    smd.combine_meshes = True
    smd.auto_generate_collision = False
    smd.remove_degenerates = False
    smd.build_nanite = False
    smd.generate_lightmap_u_vs = False
    smd.normal_import_method = (
        u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        if import_normals
        else u.FBXNormalImportMethod.FBXNIM_COMPUTE_NORMALS
    )
    smd.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    task = u.AssetImportTask()
    task.filename = str(fbx_lod0)
    task.destination_path = dst_dir
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sm = must_load(f"{dst_dir}/{name}")
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    if material is not None:
        sm.set_material(0, material)

    if extra_lods:
        for idx, lod_path in enumerate(extra_lods, start=1):
            if not lod_path.exists():
                raise FileNotFoundError(lod_path)
            SM_SUB.import_lod(sm, idx, str(lod_path))
        if lod_screen_sizes:
            if not SM_SUB.set_lod_screen_sizes(sm, lod_screen_sizes):
                raise RuntimeError(f"set_lod_screen_sizes failed for {name}")

    SM_SUB.remove_collisions(sm)
    col_enum = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType)
    if simple_collision == "sphere":
        SM_SUB.add_simple_collisions(sm, col_enum.SPHERE)
    elif simple_collision == "box":
        SM_SUB.add_simple_collisions(sm, col_enum.BOX)
    elif simple_collision == "capsule":
        SM_SUB.add_simple_collisions(sm, col_enum.CAPSULE)

    sm.modify()
    EAL.save_loaded_asset(sm, False)

    sm2 = must_load(f"{dst_dir}/{name}")
    n_lods = int(SM_SUB.get_lod_count(sm2))
    tris = [int(sm2.get_num_triangles(i)) for i in range(n_lods)]
    b = sm2.get_bounds()
    info = {
        "asset": sm2.get_path_name(),
        "lods": n_lods,
        "lod_tris": tris,
        "collision": simple_collision,
        "origin": [round(float(b.origin.x), 2), round(float(b.origin.y), 2), round(float(b.origin.z), 2)],
        "extent": [round(float(b.box_extent.x), 2), round(float(b.box_extent.y), 2), round(float(b.box_extent.z), 2)],
    }
    print(f"[SM] {name} lods={n_lods} tris={tris} col={simple_collision} ext={info['extent']}", flush=True)
    return info


# ============================================================================
# 1. M-440 Master PBR Material & Instance
# ============================================================================

def build_m440_material(t_bc, t_orm, t_nrm):
    mat = get_or_create_material(DST_GRENADE, "M_M440_Incendiary")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    e_bc = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, -240)
    e_bc.set_editor_property("parameter_name", "BaseColorTex")
    e_bc.set_editor_property("texture", t_bc)
    e_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    e_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, 80)
    e_orm.set_editor_property("parameter_name", "ORMTex")
    e_orm.set_editor_property("texture", t_orm)
    e_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    e_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, 380)
    e_nrm.set_editor_property("parameter_name", "NormalTex")
    e_nrm.set_editor_property("texture", t_nrm)
    e_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    p_rough = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -420, 120)
    p_rough.set_editor_property("parameter_name", "RoughnessScale")
    p_rough.set_editor_property("default_value", 1.0)

    p_metal = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -420, 220)
    p_metal.set_editor_property("parameter_name", "MetallicScale")
    p_metal.set_editor_property("default_value", 1.0)

    m_rough = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -220, 100)
    MEL.connect_material_expressions(e_orm, "G", m_rough, "A")
    MEL.connect_material_expressions(p_rough, "", m_rough, "B")

    c_rough = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -60, 100)
    c_rough.set_editor_property("min_default", 0.08)
    c_rough.set_editor_property("max_default", 0.96)
    MEL.connect_material_expressions(m_rough, "", c_rough, "")

    m_metal = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -220, 220)
    MEL.connect_material_expressions(e_orm, "B", m_metal, "A")
    MEL.connect_material_expressions(p_metal, "", m_metal, "B")

    p_lift = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -420, -140)
    p_lift.set_editor_property("parameter_name", "AlbedoLift")
    p_lift.set_editor_property("default_value", 1.08)

    m_bc = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -220, -200)
    MEL.connect_material_expressions(e_bc, "RGB", m_bc, "A")
    MEL.connect_material_expressions(p_lift, "", m_bc, "B")

    MEL.connect_material_property(m_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(e_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(m_metal, "", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(e_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, False)

    mi_path = f"{DST_GRENADE}/MI_M440_Incendiary"
    mi = u.load_asset(mi_path)
    if not mi:
        mi = TOOLS.create_asset("MI_M440_Incendiary", DST_GRENADE, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, mat)
    MEL.set_material_instance_scalar_parameter_value(mi, "AlbedoLift", 1.08)
    MEL.set_material_instance_scalar_parameter_value(mi, "RoughnessScale", 0.95)
    MEL.set_material_instance_scalar_parameter_value(mi, "MetallicScale", 0.98)
    mi.modify()
    EAL.save_loaded_asset(mi, False)
    print(f"[MAT] Built {mat.get_path_name()} + {mi.get_path_name()}", flush=True)
    return mat, mi


# ============================================================================
# 2. AAA Thermite VFX Materials (Molten Pool + Incandescent Spark Droplets)
# ============================================================================

def build_thermite_vfx_materials(t_pool, t_flame):
    mats = {}

    # A) M_M440_MoltenPool: Ground-hugging incandescent molten thermite slag & cracked ember crust
    m_pool = get_or_create_material(DST_VFX, "M_M440_MoltenPool")
    m_pool.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_pool.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_pool.set_editor_property("two_sided", False)

    uv0 = MEL.create_material_expression(m_pool, u.MaterialExpressionTextureCoordinate, -1020, -180)
    p_phase = MEL.create_material_expression(m_pool, u.MaterialExpressionScalarParameter, -1020, -40)
    p_phase.set_editor_property("parameter_name", "PulsePhase")
    p_phase.set_editor_property("default_value", 0.0)

    c_boil_uv = MEL.create_material_expression(m_pool, u.MaterialExpressionCustom, -780, 0)
    c_boil_uv.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    c_boil_uv.set_editor_property("code", "return UV * float2(2.6, 2.6) + float2(Phase * 0.09, -Phase * 0.13);")
    c_boil_uv.set_editor_property("inputs", [make_ci("UV"), make_ci("Phase")])
    MEL.connect_material_expressions(uv0, "", c_boil_uv, "UV")
    MEL.connect_material_expressions(p_phase, "", c_boil_uv, "Phase")

    s_pool = MEL.create_material_expression(m_pool, u.MaterialExpressionTextureSample, -540, -220)
    s_pool.set_editor_property("texture", t_pool)
    s_pool.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(uv0, "", s_pool, "UVs")

    s_boil = MEL.create_material_expression(m_pool, u.MaterialExpressionTextureSample, -540, 20)
    s_boil.set_editor_property("texture", t_flame)
    s_boil.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(c_boil_uv, "", s_boil, "UVs")

    df = MEL.create_material_expression(m_pool, u.MaterialExpressionDepthFade, -540, 240)
    df.set_editor_property("fade_distance_default", 18.0)

    p_heat = MEL.create_material_expression(m_pool, u.MaterialExpressionScalarParameter, -540, 340)
    p_heat.set_editor_property("parameter_name", "Heat")
    p_heat.set_editor_property("default_value", 1.0)

    p_op = MEL.create_material_expression(m_pool, u.MaterialExpressionScalarParameter, -540, 420)
    p_op.set_editor_property("parameter_name", "Opacity")
    p_op.set_editor_property("default_value", 0.92)

    p_em = MEL.create_material_expression(m_pool, u.MaterialExpressionScalarParameter, -540, 500)
    p_em.set_editor_property("parameter_name", "EmissiveBoost")
    p_em.set_editor_property("default_value", 16.0)

    c_pcol = MEL.create_material_expression(m_pool, u.MaterialExpressionCustom, -180, -80)
    c_pcol.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_pcol.set_editor_property("code", r'''
float molten = saturate(Pool.r);
float boil   = saturate(Boil.b * 0.65 + Pool.b * 0.35);
float pulse  = 0.80 + 0.38 * boil;
float h = saturate(molten * Heat * pulse);
// Deep charred slag crust -> cherry ember -> molten orange -> blinding magnesium-white thermite heart!
float3 charCol   = float3(0.015, 0.012, 0.010);
float3 cherryCol = float3(0.72, 0.07, 0.01);
float3 orangeCol = float3(1.00, 0.38, 0.04);
float3 whiteCol  = float3(1.00, 0.94, 0.76);
float3 col = lerp(charCol, cherryCol, smoothstep(0.10, 0.34, h));
col = lerp(col, orangeCol, smoothstep(0.34, 0.66, h));
col = lerp(col, whiteCol,  smoothstep(0.66, 0.92, h));
return col * (0.12 + Emissive * pow(h, 1.55));
''')
    c_pcol.set_editor_property("inputs", [make_ci(k) for k in ("Pool", "Boil", "Heat", "Emissive")])
    for ex, pin, dst in ((s_pool, "RGB", "Pool"), (s_boil, "RGB", "Boil"), (p_heat, "", "Heat"), (p_em, "", "Emissive")):
        MEL.connect_material_expressions(ex, pin, c_pcol, dst)
    MEL.connect_material_property(c_pcol, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    c_pop = MEL.create_material_expression(m_pool, u.MaterialExpressionCustom, -180, 180)
    c_pop.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    c_pop.set_editor_property("code", r'''
float mask = saturate(PoolA);
float crust = saturate(Pool.g * 0.72 + Pool.r * Heat * 0.90);
return saturate(mask * crust * Opacity * DF * 1.15);
''')
    c_pop.set_editor_property("inputs", [make_ci(k) for k in ("Pool", "PoolA", "Heat", "Opacity", "DF")])
    for ex, pin, dst in ((s_pool, "RGB", "Pool"), (s_pool, "A", "PoolA"), (p_heat, "", "Heat"), (p_op, "", "Opacity"), (df, "", "DF")):
        MEL.connect_material_expressions(ex, pin, c_pop, dst)
    MEL.connect_material_property(c_pop, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_pool)
    EAL.save_loaded_asset(m_pool, False)
    mats["MoltenPool"] = m_pool

    # B) M_M440_ThermiteSpark: Single-DrawCall ISM incandescent white-gold thermite spark droplets
    m_sp = get_or_create_material(DST_VFX, "M_M440_ThermiteSpark")
    m_sp.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_sp.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_sp.set_editor_property("used_with_instanced_static_meshes", True)

    uv_s = MEL.create_material_expression(m_sp, u.MaterialExpressionTextureCoordinate, -640, -100)
    p_spem = MEL.create_material_expression(m_sp, u.MaterialExpressionScalarParameter, -640, 40)
    p_spem.set_editor_property("parameter_name", "EmissiveBoost")
    p_spem.set_editor_property("default_value", 28.0)

    c_sp = MEL.create_material_expression(m_sp, u.MaterialExpressionCustom, -280, -40)
    c_sp.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_sp.set_editor_property("code", r'''
float tip = saturate(UV.x);
float3 tailCol = float3(1.00, 0.30, 0.03);
float3 headCol = float3(1.00, 0.96, 0.80);
float3 col = lerp(tailCol, headCol, smoothstep(0.25, 0.88, tip));
return col * Emissive * (0.35 + 0.65 * tip);
''')
    c_sp.set_editor_property("inputs", [make_ci("UV"), make_ci("Emissive")])
    MEL.connect_material_expressions(uv_s, "", c_sp, "UV")
    MEL.connect_material_expressions(p_spem, "", c_sp, "Emissive")
    MEL.connect_material_property(c_sp, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_sp)
    EAL.save_loaded_asset(m_sp, False)
    mats["ThermiteSpark"] = m_sp

    for k, m in mats.items():
        print(f"[VFX_MAT] Built {k} -> {m.get_path_name()}", flush=True)
    return mats


def main():
    t0 = time.time()
    # 1) M-440 PBR Textures (streaming: 2K BC/Normal + 1K ORM; 4K source preserved on F:)
    t_bc = import_texture(
        TEX_DIR / "T_M440_Incendiary_BaseColor.png", DST_GRENADE, "T_M440_Incendiary_BaseColor",
        srgb=True, compression=u.TextureCompressionSettings.TC_DEFAULT,
        lod_group=u.TextureGroup.TEXTUREGROUP_WEAPON, max_size=2048,
    )
    t_orm = import_texture(
        TEX_DIR / "T_M440_Incendiary_ORM.png", DST_GRENADE, "T_M440_Incendiary_ORM",
        srgb=False, compression=u.TextureCompressionSettings.TC_MASKS,
        lod_group=u.TextureGroup.TEXTUREGROUP_WEAPON, max_size=1024,
    )
    t_nrm = import_texture(
        TEX_DIR / "T_M440_Incendiary_Normal_DX.png", DST_GRENADE, "T_M440_Incendiary_Normal",
        srgb=False, compression=u.TextureCompressionSettings.TC_NORMALMAP,
        lod_group=u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP, max_size=2048,
    )
    m_m440, mi_m440 = build_m440_material(t_bc, t_orm, t_nrm)

    # 2) M-440 Modular Static Meshes (Non-Nanite + 3-LODs on Full & Body)
    grenade_meshes = {}
    grenade_meshes["Full"] = import_static_mesh(
        FBX_DIR / "SM_M440_Incendiary_Full_LOD0.fbx", DST_GRENADE, "SM_M440_Incendiary_Full", mi_m440,
        extra_lods=[FBX_DIR / "SM_M440_Incendiary_Full_LOD1.fbx", FBX_DIR / "SM_M440_Incendiary_Full_LOD2.fbx"],
        lod_screen_sizes=[1.0, 0.34, 0.14], simple_collision="capsule", import_normals=True,
    )
    grenade_meshes["Body"] = import_static_mesh(
        FBX_DIR / "SM_M440_Incendiary_Body_LOD0.fbx", DST_GRENADE, "SM_M440_Incendiary_Body", mi_m440,
        extra_lods=[FBX_DIR / "SM_M440_Incendiary_Body_LOD1.fbx", FBX_DIR / "SM_M440_Incendiary_Body_LOD2.fbx"],
        lod_screen_sizes=[1.0, 0.34, 0.14], simple_collision="sphere", import_normals=True,
    )
    grenade_meshes["Spoon"] = import_static_mesh(
        FBX_DIR / "SM_M440_Incendiary_Spoon_LOD0.fbx", DST_GRENADE, "SM_M440_Incendiary_Spoon", mi_m440,
        simple_collision="box", import_normals=True,
    )
    grenade_meshes["PinRing"] = import_static_mesh(
        FBX_DIR / "SM_M440_Incendiary_PinRing_LOD0.fbx", DST_GRENADE, "SM_M440_Incendiary_PinRing", mi_m440,
        simple_collision="box", import_normals=True,
    )
    grenade_meshes["PinRing_FingerPivot"] = import_static_mesh(
        FBX_DIR / "SM_M440_Incendiary_PinRing_FingerPivot_LOD0.fbx", DST_GRENADE, "SM_M440_Incendiary_PinRing_FingerPivot", mi_m440,
        simple_collision="none", import_normals=True,
    )

    # 3) AAA Thermite VFX Textures, SM6 Materials & Lightweight Meshes
    t_pool = import_texture(
        VFX_DIR / "T_M440_MoltenPool.png", DST_VFX, "T_M440_MoltenPool",
        srgb=False, compression=u.TextureCompressionSettings.TC_DEFAULT,
        lod_group=u.TextureGroup.TEXTUREGROUP_EFFECTS, max_size=1024,
    )
    t_flame = import_texture(
        VFX_DIR / "T_M440_ThermiteFlame.png", DST_VFX, "T_M440_ThermiteFlame",
        srgb=False, compression=u.TextureCompressionSettings.TC_DEFAULT,
        lod_group=u.TextureGroup.TEXTUREGROUP_EFFECTS, max_size=1024,
    )
    vfx_mats = build_thermite_vfx_materials(t_pool, t_flame)

    vfx_meshes = {}
    vfx_meshes["MoltenDisc"] = import_static_mesh(
        VFX_DIR / "SM_M440_MoltenDisc.fbx", DST_VFX, "SM_M440_MoltenDisc", vfx_mats["MoltenPool"],
        simple_collision="none", import_normals=False,
    )
    vfx_meshes["SparkShard"] = import_static_mesh(
        VFX_DIR / "SM_M440_SparkShard.fbx", DST_VFX, "SM_M440_SparkShard", vfx_mats["ThermiteSpark"],
        simple_collision="none", import_normals=False,
    )

    # 4) 48kHz / 24-bit Thermite Audio
    sounds = {}
    s_ig = import_sound(AUD_DIR / "S_M440_ThermiteIgnite.wav", DST_AUDIO, "S_M440_ThermiteIgnite", looping=False)
    sounds["S_M440_ThermiteIgnite"] = s_ig.get_path_name()
    s_lp = import_sound(AUD_DIR / "S_M440_FireZoneLoop.wav", DST_AUDIO, "S_M440_FireZoneLoop", looping=True)
    sounds["S_M440_FireZoneLoop"] = s_lp.get_path_name()

    # 5) Verify shared project fire/spark/smoke assets available for layering
    shared_check = {}
    for pkg in (
        "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/NS_MeteorGroundFireR8",
        "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/M_MeteorScorchR8",
        "/Game/Skills/FireMagic20260921/ATT_FireMagic",
        "/Game/NiagaraExamples/FX_Sparks/NS_Spark_Burst",
        "/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave",
        "/Game/Weapons/Throwables/VFX/M_XM108_BlastFireball",
        "/Game/Weapons/Throwables/VFX/M_XM108_BillowSmoke",
        "/Game/Weapons/Throwables/VFX/SM_XM108_SmokePlumeMesh",
        "/Game/Weapons/Throwables/VFX/SM_XM108_ShockRingDisc",
    ):
        shared_check[pkg] = bool(u.load_asset(pkg))

    receipt = {
        "batch": "M440Incendiary_And_ThermiteVFX_UE5_20261216",
        "elapsed_s": round(time.time() - t0, 2),
        "grenade_meshes": grenade_meshes,
        "vfx_meshes": vfx_meshes,
        "vfx_materials": {k: m.get_path_name() for k, m in vfx_mats.items()},
        "sounds": sounds,
        "shared_vfx_available": shared_check,
        "status": "PASS",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] M-440 + Thermite VFX + Audio imported in {receipt['elapsed_s']}s -> {RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
