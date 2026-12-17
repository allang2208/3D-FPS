"""Headless UE 5.8 Importer for GRENADE, FRAG, XM-108 + AAA Explosion VFX + 48kHz Tactical Audio.

Packages created / updated:
  1) /Game/Weapons/Throwables/XM108Frag/
       - T_XM108_Frag_{BaseColor,ORM,Normal} (4K streaming PBR)
       - M_XM108_Frag + MI_XM108_Frag (SM6 Opaque DefaultLit)
       - SM_XM108_Frag_Full (3-LOD Non-Nanite + simple collision)
       - SM_XM108_Frag_Body (3-LOD Non-Nanite + simple collision)
       - SM_XM108_Frag_Spoon (1-LOD Non-Nanite + simple collision)
       - SM_XM108_Frag_PinRing (1-LOD Non-Nanite + simple collision)
       - SM_XM108_Frag_PinRing_FingerPivot (1-LOD Non-Nanite, NoCollision)
  2) /Game/Weapons/Throwables/VFX/
       - T_XM108_{BlastSmokeCloud,ShockwaveMistRing,FireballPlasma} (1024 streaming)
       - SM_XM108_{ShockRingDisc,ShockDome,SmokePlumeMesh,DebrisChunk} (1-LOD Non-Nanite)
       - M_XM108_{BlastFireball,ShockwaveDome,GroundMistRing,BillowSmoke,DebrisChunk} (SM6)
  3) /Game/Weapons/Throwables/Audio/
       - S_XM108_{PinPull,SpoonPing,Bounce,ThrowWhoosh,BlastCrack} (48kHz/24-bit WAV)

Run via UnrealEditor-Cmd (while UE Editor GUI is closed):
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript ^
    -script=D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/import_xm108_and_vfx_ue5.py ^
    -unattended -nosplash -NullRHI
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/XM108Frag")
TEX_DIR = PROD_DIR / "Textures"
FBX_DIR = PROD_DIR / "FBX"
VFX_DIR = PROD_DIR / "VFX"
AUD_DIR = PROD_DIR / "Audio"

BATCH_DIR = Path(r"F:/FPSGAMEData/ArtProduction/Throwables/XM108Frag_UE5_20261216")
BATCH_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = BATCH_DIR / "xm108_ue5_import_receipt.json"

DST_GRENADE = "/Game/Weapons/Throwables/XM108Frag"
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


def import_sound(src: Path, dst_dir: str, name: str) -> u.SoundWave:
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
    snd.modify()
    EAL.save_loaded_asset(snd, False)
    dur = float(snd.get_editor_property("duration"))
    print(f"[AUDIO] {dst_dir}/{name} dur={dur:.3f}s", flush=True)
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
# 1. XM-108 Master PBR Material & Instance
# ============================================================================

def build_xm108_material(t_bc, t_orm, t_nrm):
    mat = get_or_create_material(DST_GRENADE, "M_XM108_Frag")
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
    p_lift.set_editor_property("default_value", 1.25)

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

    mi_path = f"{DST_GRENADE}/MI_XM108_Frag"
    mi = u.load_asset(mi_path)
    if not mi:
        mi = TOOLS.create_asset("MI_XM108_Frag", DST_GRENADE, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, mat)
    MEL.set_material_instance_scalar_parameter_value(mi, "AlbedoLift", 1.28)
    MEL.set_material_instance_scalar_parameter_value(mi, "RoughnessScale", 0.90)
    MEL.set_material_instance_scalar_parameter_value(mi, "MetallicScale", 0.96)
    mi.modify()
    EAL.save_loaded_asset(mi, False)
    print(f"[MAT] Built {mat.get_path_name()} + {mi.get_path_name()}", flush=True)
    return mat, mi


# ============================================================================
# 2. AAA Explosion VFX SM6 Materials (Fireball / Shockwave Dome / Ground Mist Ring / Billow Smoke / Debris)
# ============================================================================

def build_vfx_materials(t_smoke, t_ring, t_fire):
    mats = {}

    # A) M_XM108_BlastFireball: Incandescent turbulent blast fireball with white-hot core, fiery lobes & soot rim
    m_fire = get_or_create_material(DST_VFX, "M_XM108_BlastFireball")
    m_fire.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_fire.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_fire.set_editor_property("two_sided", False)

    uv0 = MEL.create_material_expression(m_fire, u.MaterialExpressionTextureCoordinate, -1100, -160)
    t_node = MEL.create_material_expression(m_fire, u.MaterialExpressionTime, -1100, -40)
    p_pan = MEL.create_material_expression(m_fire, u.MaterialExpressionScalarParameter, -1100, 60)
    p_pan.set_editor_property("parameter_name", "PanPhase")
    p_pan.set_editor_property("default_value", 0.0)

    # Dual panning UV via Custom HLSL for organic roiling turbulence
    c_uv1 = MEL.create_material_expression(m_fire, u.MaterialExpressionCustom, -860, -180)
    c_uv1.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    c_uv1.set_editor_property("code", "return UV * float2(2.2, 2.2) + float2(Pan * 0.28, -Pan * 0.65);")
    c_uv1.set_editor_property("inputs", [make_ci("UV"), make_ci("Pan")])
    MEL.connect_material_expressions(uv0, "", c_uv1, "UV")
    MEL.connect_material_expressions(p_pan, "", c_uv1, "Pan")

    c_uv2 = MEL.create_material_expression(m_fire, u.MaterialExpressionCustom, -860, -20)
    c_uv2.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    c_uv2.set_editor_property("code", "return UV * float2(3.6, 3.6) + float2(-Pan * 0.42, -Pan * 0.95);")
    c_uv2.set_editor_property("inputs", [make_ci("UV"), make_ci("Pan")])
    MEL.connect_material_expressions(uv0, "", c_uv2, "UV")
    MEL.connect_material_expressions(p_pan, "", c_uv2, "Pan")

    s_f1 = MEL.create_material_expression(m_fire, u.MaterialExpressionTextureSample, -620, -200)
    s_f1.set_editor_property("texture", t_fire)
    s_f1.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(c_uv1, "", s_f1, "UVs")

    s_f2 = MEL.create_material_expression(m_fire, u.MaterialExpressionTextureSample, -620, 20)
    s_f2.set_editor_property("texture", t_fire)
    s_f2.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(c_uv2, "", s_f2, "UVs")

    fres = MEL.create_material_expression(m_fire, u.MaterialExpressionFresnel, -620, 240)
    fres.set_editor_property("exponent", 1.8)

    df_f = MEL.create_material_expression(m_fire, u.MaterialExpressionDepthFade, -620, 360)
    df_f.set_editor_property("fade_distance_default", 32.0)

    p_temp = MEL.create_material_expression(m_fire, u.MaterialExpressionScalarParameter, -620, 480)
    p_temp.set_editor_property("parameter_name", "FireTemp")
    p_temp.set_editor_property("default_value", 1.0)

    p_op = MEL.create_material_expression(m_fire, u.MaterialExpressionScalarParameter, -620, 560)
    p_op.set_editor_property("parameter_name", "Opacity")
    p_op.set_editor_property("default_value", 1.0)

    p_em = MEL.create_material_expression(m_fire, u.MaterialExpressionScalarParameter, -620, 640)
    p_em.set_editor_property("parameter_name", "EmissiveBoost")
    p_em.set_editor_property("default_value", 18.0)

    c_fire_col = MEL.create_material_expression(m_fire, u.MaterialExpressionCustom, -260, -80)
    c_fire_col.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_fire_col.set_editor_property("code", r'''
float n = saturate(F1.r * 0.58 + F2.r * 0.42);
float veins = saturate(F1.g * 0.50 + F2.g * 0.50);
float centerMask = saturate(1.0 - Fres);
float heat = saturate((n * 0.78 + veins * 0.62 - 0.14) * Temp * (0.42 + 0.88 * centerMask));
float3 soot = float3(0.012, 0.011, 0.011);
float3 deepRed = float3(0.88, 0.14, 0.015);
float3 hotOrg = float3(1.00, 0.48, 0.07);
float3 whiteCore = float3(1.00, 0.94, 0.72);
float3 col = lerp(soot, deepRed, smoothstep(0.18, 0.44, heat));
col = lerp(col, hotOrg, smoothstep(0.44, 0.72, heat));
col = lerp(col, whiteCore, smoothstep(0.72, 0.94, heat));
return col * (0.08 + Emissive * pow(heat, 1.55));
''')
    c_fire_col.set_editor_property("inputs", [make_ci(k) for k in ("F1", "F2", "Fres", "Temp", "Emissive")])
    for ex, pin, dst in ((s_f1, "RGB", "F1"), (s_f2, "RGB", "F2"), (fres, "", "Fres"), (p_temp, "", "Temp"), (p_em, "", "Emissive")):
        MEL.connect_material_expressions(ex, pin, c_fire_col, dst)
    MEL.connect_material_property(c_fire_col, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    c_fire_op = MEL.create_material_expression(m_fire, u.MaterialExpressionCustom, -260, 220)
    c_fire_op.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    c_fire_op.set_editor_property("code", r'''
float n = saturate(F1.r * 0.60 + F2.r * 0.40);
float edgeSoft = pow(saturate(1.0 - Fres), 1.45);
float erode = smoothstep(1.0 - Opacity * 1.15, 1.0 - Opacity * 0.35 + 0.25, n);
return saturate(edgeSoft * erode * Opacity * DF * 1.15);
''')
    c_fire_op.set_editor_property("inputs", [make_ci(k) for k in ("F1", "F2", "Fres", "Opacity", "DF")])
    for ex, pin, dst in ((s_f1, "RGB", "F1"), (s_f2, "RGB", "F2"), (fres, "", "Fres"), (p_op, "", "Opacity"), (df_f, "", "DF")):
        MEL.connect_material_expressions(ex, pin, c_fire_op, dst)
    MEL.connect_material_property(c_fire_op, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_fire)
    EAL.save_loaded_asset(m_fire, False)
    mats["Fireball"] = m_fire

    # B) M_XM108_ShockwaveDome: High-impact Supersonic Mach Condensation Vapor Shell!
    m_dome = get_or_create_material(DST_VFX, "M_XM108_ShockwaveDome")
    m_dome.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_dome.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_dome.set_editor_property("two_sided", True)

    uv_d = MEL.create_material_expression(m_dome, u.MaterialExpressionTextureCoordinate, -920, -160)
    p_dpan = MEL.create_material_expression(m_dome, u.MaterialExpressionScalarParameter, -920, -40)
    p_dpan.set_editor_property("parameter_name", "PanPhase")
    p_dpan.set_editor_property("default_value", 0.0)

    c_duv = MEL.create_material_expression(m_dome, u.MaterialExpressionCustom, -700, -140)
    c_duv.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    c_duv.set_editor_property("code", "return UV * float2(4.0, 2.0) + float2(Pan * 0.22, -Pan * 0.55);")
    c_duv.set_editor_property("inputs", [make_ci("UV"), make_ci("Pan")])
    MEL.connect_material_expressions(uv_d, "", c_duv, "UV")
    MEL.connect_material_expressions(p_dpan, "", c_duv, "Pan")

    s_dn = MEL.create_material_expression(m_dome, u.MaterialExpressionTextureSample, -480, -160)
    s_dn.set_editor_property("texture", t_smoke)
    s_dn.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(c_duv, "", s_dn, "UVs")

    fres_d = MEL.create_material_expression(m_dome, u.MaterialExpressionFresnel, -480, 80)
    fres_d.set_editor_property("exponent", 1.0)
    df_d = MEL.create_material_expression(m_dome, u.MaterialExpressionDepthFade, -480, 180)
    df_d.set_editor_property("fade_distance_default", 42.0)

    p_dop = MEL.create_material_expression(m_dome, u.MaterialExpressionScalarParameter, -480, 280)
    p_dop.set_editor_property("parameter_name", "Opacity")
    p_dop.set_editor_property("default_value", 0.85)

    p_drim = MEL.create_material_expression(m_dome, u.MaterialExpressionScalarParameter, -480, 360)
    p_drim.set_editor_property("parameter_name", "RimPower")
    p_drim.set_editor_property("default_value", 2.6)

    p_dwarm = MEL.create_material_expression(m_dome, u.MaterialExpressionScalarParameter, -480, 440)
    p_dwarm.set_editor_property("parameter_name", "WarmFlash")
    p_dwarm.set_editor_property("default_value", 0.5)

    c_dcol = MEL.create_material_expression(m_dome, u.MaterialExpressionCustom, -180, -60)
    c_dcol.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_dcol.set_editor_property("code", r'''
float rim = pow(saturate(Fres), max(2.5, RimPow));
float mist = 0.55 + 0.65 * Noise.g;
float3 coolVapor = float3(0.48, 0.50, 0.53);
float3 warmShock = float3(0.78, 0.58, 0.38);
float3 tint = lerp(coolVapor, warmShock, saturate(Warm));
return tint * (0.55 + 1.35 * rim) * mist;
''')
    c_dcol.set_editor_property("inputs", [make_ci(k) for k in ("Noise", "Fres", "RimPow", "Warm")])
    for ex, pin, dst in ((s_dn, "RGB", "Noise"), (fres_d, "", "Fres"), (p_drim, "", "RimPow"), (p_dwarm, "", "Warm")):
        MEL.connect_material_expressions(ex, pin, c_dcol, dst)
    MEL.connect_material_property(c_dcol, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    c_dop = MEL.create_material_expression(m_dome, u.MaterialExpressionCustom, -180, 180)
    c_dop.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    c_dop.set_editor_property("code", r'''
float rim = pow(saturate(Fres), max(3.0, RimPow));
float topFade = smoothstep(0.0, 0.20, UV.y);
return saturate(rim * (0.45 + 0.75 * Noise.g) * Opacity * DF * topFade);
''')
    c_dop.set_editor_property("inputs", [make_ci(k) for k in ("Noise", "Fres", "RimPow", "Opacity", "DF", "UV")])
    for ex, pin, dst in ((s_dn, "RGB", "Noise"), (fres_d, "", "Fres"), (p_drim, "", "RimPow"), (p_dop, "", "Opacity"), (df_d, "", "DF"), (uv_d, "", "UV")):
        MEL.connect_material_expressions(ex, pin, c_dop, dst)
    MEL.connect_material_property(c_dop, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_dome)
    EAL.save_loaded_asset(m_dome, False)
    mats["ShockwaveDome"] = m_dome

    # C) M_XM108_GroundMistRing: Violent Ground-Hugging Radial Smoke/Dust/Mist Shockwave Curtain!
    m_ring = get_or_create_material(DST_VFX, "M_XM108_GroundMistRing")
    m_ring.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_ring.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_ring.set_editor_property("two_sided", True)

    uv_r = MEL.create_material_expression(m_ring, u.MaterialExpressionTextureCoordinate, -1040, -160)
    p_rscroll = MEL.create_material_expression(m_ring, u.MaterialExpressionScalarParameter, -1040, -40)
    p_rscroll.set_editor_property("parameter_name", "ScrollPhase")
    p_rscroll.set_editor_property("default_value", 0.0)

    c_ruv1 = MEL.create_material_expression(m_ring, u.MaterialExpressionCustom, -800, -180)
    c_ruv1.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    c_ruv1.set_editor_property("code", "return float2(UV.x * 2.0 + Scroll * 0.08, saturate(UV.y));")
    c_ruv1.set_editor_property("inputs", [make_ci("UV"), make_ci("Scroll")])
    MEL.connect_material_expressions(uv_r, "", c_ruv1, "UV")
    MEL.connect_material_expressions(p_rscroll, "", c_ruv1, "Scroll")

    c_ruv2 = MEL.create_material_expression(m_ring, u.MaterialExpressionCustom, -800, -20)
    c_ruv2.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    c_ruv2.set_editor_property("code", "return float2(UV.x * 5.0 - Scroll * 0.14, UV.y * 2.4 - Scroll * 1.15);")
    c_ruv2.set_editor_property("inputs", [make_ci("UV"), make_ci("Scroll")])
    MEL.connect_material_expressions(uv_r, "", c_ruv2, "UV")
    MEL.connect_material_expressions(p_rscroll, "", c_ruv2, "Scroll")

    s_r1 = MEL.create_material_expression(m_ring, u.MaterialExpressionTextureSample, -540, -200)
    s_r1.set_editor_property("texture", t_ring)
    s_r1.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(c_ruv1, "", s_r1, "UVs")

    s_r2 = MEL.create_material_expression(m_ring, u.MaterialExpressionTextureSample, -540, 20)
    s_r2.set_editor_property("texture", t_smoke)
    s_r2.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(c_ruv2, "", s_r2, "UVs")

    df_r = MEL.create_material_expression(m_ring, u.MaterialExpressionDepthFade, -540, 240)
    df_r.set_editor_property("fade_distance_default", 68.0)

    p_rop = MEL.create_material_expression(m_ring, u.MaterialExpressionScalarParameter, -540, 340)
    p_rop.set_editor_property("parameter_name", "Opacity")
    p_rop.set_editor_property("default_value", 0.90)

    p_rcore = MEL.create_material_expression(m_ring, u.MaterialExpressionScalarParameter, -540, 420)
    p_rcore.set_editor_property("parameter_name", "CoreGlow")
    p_rcore.set_editor_property("default_value", 0.85)

    p_rmist = MEL.create_material_expression(m_ring, u.MaterialExpressionVectorParameter, -540, 520)
    p_rmist.set_editor_property("parameter_name", "MistColor")
    p_rmist.set_editor_property("default_value", u.LinearColor(0.56, 0.54, 0.51, 1.0))

    c_rcol = MEL.create_material_expression(m_ring, u.MaterialExpressionCustom, -200, -80)
    c_rcol.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_rcol.set_editor_property("code", r'''
float streaks = saturate(R1.r * 0.72 + R2.r * 0.48);
float crest   = saturate(R1.b);
float billow  = saturate(R2.b);
// Gritty battlefield dust & mist shock curtain: dark ash shadow + warm earth-tan dust + crisp leading vapor lip + inner fiery bounce!
float3 darkDust   = MistCol * 0.24;
float3 brightMist = lerp(MistCol, float3(0.46, 0.44, 0.40), 0.42);
float3 col = lerp(darkDust, brightMist, saturate(billow * 0.72 + crest * 0.52));
float innerWarm = pow(saturate(1.0 - UV.y), 1.75) * saturate(CoreGlow);
col += float3(1.00, 0.40, 0.08) * innerWarm * (0.75 + 1.35 * streaks) * 2.1;
col += float3(0.55, 0.54, 0.52) * crest * (0.18 + 0.35 * saturate(CoreGlow));
return col;
''')
    c_rcol.set_editor_property("inputs", [make_ci(k) for k in ("R1", "R2", "UV", "CoreGlow", "MistCol")])
    for ex, pin, dst in ((s_r1, "RGB", "R1"), (s_r2, "RGB", "R2"), (uv_r, "", "UV"), (p_rcore, "", "CoreGlow"), (p_rmist, "", "MistCol")):
        MEL.connect_material_expressions(ex, pin, c_rcol, dst)
    MEL.connect_material_property(c_rcol, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    c_rop = MEL.create_material_expression(m_ring, u.MaterialExpressionCustom, -200, 180)
    c_rop.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    c_rop.set_editor_property("code", r'''
float radialMask = saturate(R1A);
float detail = saturate(0.42 + 0.78 * R2.r + 0.40 * R1.b);
// Deep smooth inner & outer radial feather eliminates any visible circular ring edge!
float softEdge = smoothstep(0.02, 0.38, UV.y) * smoothstep(1.0, 0.78, UV.y);
return saturate(radialMask * detail * softEdge * Opacity * DF * 1.10);
''')
    c_rop.set_editor_property("inputs", [make_ci(k) for k in ("R1", "R1A", "R2", "UV", "Opacity", "DF")])
    for ex, pin, dst in ((s_r1, "RGB", "R1"), (s_r1, "A", "R1A"), (s_r2, "RGB", "R2"), (uv_r, "", "UV"), (p_rop, "", "Opacity"), (df_r, "", "DF")):
        MEL.connect_material_expressions(ex, pin, c_rop, dst)
    MEL.connect_material_property(c_rop, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_ring)
    EAL.save_loaded_asset(m_ring, False)
    mats["GroundMistRing"] = m_ring

    # D) M_XM108_BillowSmoke: Volumetric-Shaded Billowing Tactical Charcoal Smoke & Ground Mist Plumes!
    m_smoke = get_or_create_material(DST_VFX, "M_XM108_BillowSmoke")
    m_smoke.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_smoke.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_smoke.set_editor_property("two_sided", False)

    uv_s = MEL.create_material_expression(m_smoke, u.MaterialExpressionTextureCoordinate, -1080, -180)
    wn_s = MEL.create_material_expression(m_smoke, u.MaterialExpressionVertexNormalWS, -1080, -60)
    p_span = MEL.create_material_expression(m_smoke, u.MaterialExpressionScalarParameter, -1080, 40)
    p_span.set_editor_property("parameter_name", "PanPhase")
    p_span.set_editor_property("default_value", 0.0)

    c_suv1 = MEL.create_material_expression(m_smoke, u.MaterialExpressionCustom, -820, -180)
    c_suv1.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    c_suv1.set_editor_property("code", "return UV * float2(2.2, 2.2) + float2(Pan * 0.14, -Pan * 0.32);")
    c_suv1.set_editor_property("inputs", [make_ci("UV"), make_ci("Pan")])
    MEL.connect_material_expressions(uv_s, "", c_suv1, "UV")
    MEL.connect_material_expressions(p_span, "", c_suv1, "Pan")

    c_suv2 = MEL.create_material_expression(m_smoke, u.MaterialExpressionCustom, -820, -20)
    c_suv2.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT2)
    c_suv2.set_editor_property("code", "return UV * float2(4.2, 4.2) + float2(-Pan * 0.22, -Pan * 0.54);")
    c_suv2.set_editor_property("inputs", [make_ci("UV"), make_ci("Pan")])
    MEL.connect_material_expressions(uv_s, "", c_suv2, "UV")
    MEL.connect_material_expressions(p_span, "", c_suv2, "Pan")

    s_s1 = MEL.create_material_expression(m_smoke, u.MaterialExpressionTextureSample, -560, -200)
    s_s1.set_editor_property("texture", t_smoke)
    s_s1.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(c_suv1, "", s_s1, "UVs")

    s_s2 = MEL.create_material_expression(m_smoke, u.MaterialExpressionTextureSample, -560, 20)
    s_s2.set_editor_property("texture", t_smoke)
    s_s2.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    MEL.connect_material_expressions(c_suv2, "", s_s2, "UVs")

    fres_s = MEL.create_material_expression(m_smoke, u.MaterialExpressionFresnel, -560, 240)
    fres_s.set_editor_property("exponent", 1.0)
    df_s = MEL.create_material_expression(m_smoke, u.MaterialExpressionDepthFade, -560, 340)
    df_s.set_editor_property("fade_distance_default", 95.0)

    p_sop = MEL.create_material_expression(m_smoke, u.MaterialExpressionScalarParameter, -560, 440)
    p_sop.set_editor_property("parameter_name", "Opacity")
    p_sop.set_editor_property("default_value", 0.85)

    p_sdis = MEL.create_material_expression(m_smoke, u.MaterialExpressionScalarParameter, -560, 520)
    p_sdis.set_editor_property("parameter_name", "Dissolve")
    p_sdis.set_editor_property("default_value", 0.15)

    p_score = MEL.create_material_expression(m_smoke, u.MaterialExpressionScalarParameter, -560, 600)
    p_score.set_editor_property("parameter_name", "CoreGlow")
    p_score.set_editor_property("default_value", 0.0)

    p_sdark = MEL.create_material_expression(m_smoke, u.MaterialExpressionVectorParameter, -560, 700)
    p_sdark.set_editor_property("parameter_name", "SmokeDarkColor")
    p_sdark.set_editor_property("default_value", u.LinearColor(0.06, 0.062, 0.068, 1.0))

    p_slight = MEL.create_material_expression(m_smoke, u.MaterialExpressionVectorParameter, -560, 840)
    p_slight.set_editor_property("parameter_name", "SmokeLightColor")
    p_slight.set_editor_property("default_value", u.LinearColor(0.46, 0.46, 0.45, 1.0))

    c_scol = MEL.create_material_expression(m_smoke, u.MaterialExpressionCustom, -180, -80)
    c_scol.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_scol.set_editor_property("code", r'''
float density = saturate(S1.r * 0.62 + S2.r * 0.38);
float relief  = saturate(S1.b * 0.62 + S2.b * 0.38);
// Dramatic Comp-B military smoke shading: deep charcoal-soot folds + crisp sunlit top ridges + fiery blast core glow from below!
float upLight = saturate(WN.z * 0.5 + 0.5);
float rimScatter = pow(saturate(Fres), 2.5) * 0.24;
float shade = saturate(upLight * 0.58 + relief * 0.52 - 0.18 + rimScatter);
float3 col = lerp(DarkCol, LightCol, shade);
float underMask = pow(saturate(1.0 - upLight * 0.82), 1.35) * (0.35 + 0.95 * (1.0 - density));
col += float3(1.00, 0.36, 0.05) * saturate(CoreGlow) * underMask * 4.2;
return col;
''')
    c_scol.set_editor_property("inputs", [make_ci(k) for k in ("S1", "S2", "WN", "Fres", "CoreGlow", "DarkCol", "LightCol")])
    for ex, pin, dst in (
        (s_s1, "RGB", "S1"), (s_s2, "RGB", "S2"), (wn_s, "", "WN"), (fres_s, "", "Fres"),
        (p_score, "", "CoreGlow"), (p_sdark, "", "DarkCol"), (p_slight, "", "LightCol"),
    ):
        MEL.connect_material_expressions(ex, pin, c_scol, dst)
    MEL.connect_material_property(c_scol, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    c_sop = MEL.create_material_expression(m_smoke, u.MaterialExpressionCustom, -180, 220)
    c_sop.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    c_sop.set_editor_property("code", r'''
float n = saturate(S1.r * 0.62 + S2.g * 0.38);
// Soft volumetric sphere edge feathering (eliminates any hard polygon silhouette!)
float volEdge = pow(saturate(1.0 - Fres), 1.65);
float erode = smoothstep(saturate(Dissolve), saturate(Dissolve) + 0.42, n * (0.45 + 0.75 * volEdge));
return saturate(erode * volEdge * Opacity * DF * 1.35);
''')
    c_sop.set_editor_property("inputs", [make_ci(k) for k in ("S1", "S2", "Fres", "Opacity", "Dissolve", "DF")])
    for ex, pin, dst in (
        (s_s1, "RGB", "S1"), (s_s2, "RGB", "S2"), (fres_s, "", "Fres"),
        (p_sop, "", "Opacity"), (p_sdis, "", "Dissolve"), (df_s, "", "DF"),
    ):
        MEL.connect_material_expressions(ex, pin, c_sop, dst)
    MEL.connect_material_property(c_sop, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_smoke)
    EAL.save_loaded_asset(m_smoke, False)
    mats["BillowSmoke"] = m_smoke

    # E) M_XM108_DebrisChunk: Opaque charred rock/dirt/shrapnel clod for ISM ballistic debris spray
    m_deb = get_or_create_material(DST_VFX, "M_XM108_DebrisChunk")
    m_deb.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_deb.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m_deb.set_editor_property("used_with_instanced_static_meshes", True)

    c_db = MEL.create_material_expression(m_deb, u.MaterialExpressionConstant3Vector, -320, -120)
    c_db.set_editor_property("constant", u.LinearColor(0.055, 0.048, 0.042, 1.0))
    c_dr = MEL.create_material_expression(m_deb, u.MaterialExpressionConstant, -320, 40)
    c_dr.set_editor_property("r", 0.86)
    p_dem = MEL.create_material_expression(m_deb, u.MaterialExpressionScalarParameter, -460, 160)
    p_dem.set_editor_property("parameter_name", "EmberGlow")
    p_dem.set_editor_property("default_value", 0.0)
    c_dec = MEL.create_material_expression(m_deb, u.MaterialExpressionConstant3Vector, -460, 260)
    c_dec.set_editor_property("constant", u.LinearColor(1.35, 0.32, 0.04, 1.0))
    m_dem = MEL.create_material_expression(m_deb, u.MaterialExpressionMultiply, -220, 180)
    MEL.connect_material_expressions(p_dem, "", m_dem, "A")
    MEL.connect_material_expressions(c_dec, "", m_dem, "B")

    MEL.connect_material_property(c_db, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(c_dr, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(m_dem, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_deb)
    EAL.save_loaded_asset(m_deb, False)
    mats["DebrisChunk"] = m_deb

    for k, m in mats.items():
        print(f"[VFX_MAT] Built {k} -> {m.get_path_name()}", flush=True)
    return mats


def main():
    t0 = time.time()
    # 1) XM-108 PBR Textures (streaming: 2K BC/Normal + 1K ORM; 4K source preserved on F:)
    t_bc = import_texture(
        TEX_DIR / "T_XM108_Frag_BaseColor.png", DST_GRENADE, "T_XM108_Frag_BaseColor",
        srgb=True, compression=u.TextureCompressionSettings.TC_DEFAULT,
        lod_group=u.TextureGroup.TEXTUREGROUP_WEAPON, max_size=2048,
    )
    t_orm = import_texture(
        TEX_DIR / "T_XM108_Frag_ORM.png", DST_GRENADE, "T_XM108_Frag_ORM",
        srgb=False, compression=u.TextureCompressionSettings.TC_MASKS,
        lod_group=u.TextureGroup.TEXTUREGROUP_WEAPON, max_size=1024,
    )
    t_nrm = import_texture(
        TEX_DIR / "T_XM108_Frag_Normal_DX.png", DST_GRENADE, "T_XM108_Frag_Normal",
        srgb=False, compression=u.TextureCompressionSettings.TC_NORMALMAP,
        lod_group=u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP, max_size=2048,
    )
    m_xm108, mi_xm108 = build_xm108_material(t_bc, t_orm, t_nrm)

    # 2) XM-108 Modular Static Meshes (Non-Nanite Category E/F + 3-LODs on Full & Body)
    grenade_meshes = {}
    grenade_meshes["Full"] = import_static_mesh(
        FBX_DIR / "SM_XM108_Frag_Full_LOD0.fbx", DST_GRENADE, "SM_XM108_Frag_Full", mi_xm108,
        extra_lods=[FBX_DIR / "SM_XM108_Frag_Full_LOD1.fbx", FBX_DIR / "SM_XM108_Frag_Full_LOD2.fbx"],
        lod_screen_sizes=[1.0, 0.34, 0.14], simple_collision="capsule", import_normals=True,
    )
    grenade_meshes["Body"] = import_static_mesh(
        FBX_DIR / "SM_XM108_Frag_Body_LOD0.fbx", DST_GRENADE, "SM_XM108_Frag_Body", mi_xm108,
        extra_lods=[FBX_DIR / "SM_XM108_Frag_Body_LOD1.fbx", FBX_DIR / "SM_XM108_Frag_Body_LOD2.fbx"],
        lod_screen_sizes=[1.0, 0.34, 0.14], simple_collision="sphere", import_normals=True,
    )
    grenade_meshes["Spoon"] = import_static_mesh(
        FBX_DIR / "SM_XM108_Frag_Spoon_LOD0.fbx", DST_GRENADE, "SM_XM108_Frag_Spoon", mi_xm108,
        simple_collision="box", import_normals=True,
    )
    grenade_meshes["PinRing"] = import_static_mesh(
        FBX_DIR / "SM_XM108_Frag_PinRing_LOD0.fbx", DST_GRENADE, "SM_XM108_Frag_PinRing", mi_xm108,
        simple_collision="box", import_normals=True,
    )
    grenade_meshes["PinRing_FingerPivot"] = import_static_mesh(
        FBX_DIR / "SM_XM108_Frag_PinRing_FingerPivot_LOD0.fbx", DST_GRENADE, "SM_XM108_Frag_PinRing_FingerPivot", mi_xm108,
        simple_collision="none", import_normals=True,
    )

    # 3) AAA Explosion VFX Textures, Materials, and Meshes
    t_smoke = import_texture(
        VFX_DIR / "T_XM108_BlastSmokeCloud.png", DST_VFX, "T_XM108_BlastSmokeCloud",
        srgb=False, compression=u.TextureCompressionSettings.TC_DEFAULT,
        lod_group=u.TextureGroup.TEXTUREGROUP_EFFECTS, max_size=1024,
    )
    t_ring = import_texture(
        VFX_DIR / "T_XM108_ShockwaveMistRing.png", DST_VFX, "T_XM108_ShockwaveMistRing",
        srgb=False, compression=u.TextureCompressionSettings.TC_DEFAULT,
        lod_group=u.TextureGroup.TEXTUREGROUP_EFFECTS, max_size=1024,
    )
    t_fire = import_texture(
        VFX_DIR / "T_XM108_FireballPlasma.png", DST_VFX, "T_XM108_FireballPlasma",
        srgb=False, compression=u.TextureCompressionSettings.TC_DEFAULT,
        lod_group=u.TextureGroup.TEXTUREGROUP_EFFECTS, max_size=1024,
    )
    vfx_mats = build_vfx_materials(t_smoke, t_ring, t_fire)

    vfx_meshes = {}
    vfx_meshes["ShockRingDisc"] = import_static_mesh(
        VFX_DIR / "SM_XM108_ShockRingDisc.fbx", DST_VFX, "SM_XM108_ShockRingDisc", vfx_mats["GroundMistRing"],
        simple_collision="none", import_normals=False,
    )
    vfx_meshes["ShockDome"] = import_static_mesh(
        VFX_DIR / "SM_XM108_ShockDome.fbx", DST_VFX, "SM_XM108_ShockDome", vfx_mats["ShockwaveDome"],
        simple_collision="none", import_normals=False,
    )
    vfx_meshes["SmokePlumeMesh"] = import_static_mesh(
        VFX_DIR / "SM_XM108_SmokePlumeMesh.fbx", DST_VFX, "SM_XM108_SmokePlumeMesh", vfx_mats["BillowSmoke"],
        simple_collision="none", import_normals=False,
    )
    vfx_meshes["DebrisChunk"] = import_static_mesh(
        VFX_DIR / "SM_XM108_DebrisChunk.fbx", DST_VFX, "SM_XM108_DebrisChunk", vfx_mats["DebrisChunk"],
        simple_collision="none", import_normals=False,
    )

    # 4) Tactical Grenade Audio (48kHz / 24-bit WAV)
    sounds = {}
    for sname in ("S_XM108_PinPull", "S_XM108_SpoonPing", "S_XM108_Bounce", "S_XM108_ThrowWhoosh", "S_XM108_BlastCrack"):
        snd = import_sound(AUD_DIR / f"{sname}.wav", DST_AUDIO, sname)
        sounds[sname] = snd.get_path_name()

    # 5) Sanity-check project Niagara explosion assets we layer on top
    niagara_check = {}
    for npkg in (
        "/Game/NiagaraExamples/FX_Explosions/NS_Explosion_Medium",
        "/Game/NiagaraExamples/FX_Explosions/NS_Dirt_Explosion_Medium",
        "/Game/NiagaraExamples/FX_Sparks/NS_Spark_Burst",
        "/Game/Skills/Fireball/ImpactRealistic20260914/M_FireballHeatShockwave",
        "/Game/Skills/FireMagic20260921/MeteorCataclysmR8/M_MeteorScorchR8",
        "/Game/Skills/FireMagic20260921/MeteorImpactWeightV5/S_MeteorImpact",
    ):
        niagara_check[npkg] = bool(u.load_asset(npkg))

    receipt = {
        "batch": "XM108Frag_And_AAAVFX_UE5_20261216",
        "elapsed_s": round(time.time() - t0, 2),
        "grenade_meshes": grenade_meshes,
        "vfx_meshes": vfx_meshes,
        "vfx_materials": {k: m.get_path_name() for k, m in vfx_mats.items()},
        "sounds": sounds,
        "shared_vfx_available": niagara_check,
        "status": "PASS",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] XM-108 + AAA VFX + Audio imported in {receipt['elapsed_s']}s -> {RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
