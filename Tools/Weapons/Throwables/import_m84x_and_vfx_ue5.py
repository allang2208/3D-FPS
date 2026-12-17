"""Headless UE 5.8 Importer for M-84X 震撼弹 (Stun Grenade) + Flash-Bang VFX + 48kHz Audio.

Packages created / updated (all covered by existing DefaultGame.ini /Game/Weapons/Throwables AlwaysCook):
  1) /Game/Weapons/Throwables/M84XStun/
       - T_M84X_Stun_{BaseColor,ORM,Normal} (4K streaming PBR, NeverStream=False)
       - M_M84X_Stun + MI_M84X_Stun (SM6 Opaque DefaultLit)
       - SM_M84X_Stun_Full (3-LOD Non-Nanite + capsule simple collision)
       - SM_M84X_Stun_Body (3-LOD Non-Nanite + sphere simple collision)
       - SM_M84X_Stun_Spoon (1-LOD Non-Nanite + box simple collision)
       - SM_M84X_Stun_PinRing (1-LOD Non-Nanite + box simple collision)
       - SM_M84X_Stun_PinRing_FingerPivot (1-LOD Non-Nanite, NoCollision)
  2) /Game/Weapons/Throwables/VFX/
       - T_M84X_FlashStar (1024 RGBA streaming)
       - M_M84X_FlashStar (SM6 Additive Unlit blinding starburst sprite/disc material)
  3) /Game/Weapons/Throwables/Audio/
       - S_M84X_StunDetonate (48kHz/24-bit WAV, one-shot)
       - S_M84X_TinnitusRing (48kHz/24-bit WAV, one-shot)

Run via UnrealEditor-Cmd (multi-session safe flags!):
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript ^
    -script=D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/import_m84x_and_vfx_ue5.py ^
    -unattended -nosplash -NullRHI -Multiprocess -NoAssetRegistryCacheWrite -NoTurnkey -NoAutoSDK -NoLiveCoding -nop4 -nosound
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M84XStun")
TEX_DIR = PROD_DIR / "Textures"
FBX_DIR = PROD_DIR / "FBX"
VFX_DIR = PROD_DIR / "VFX"
AUD_DIR = PROD_DIR / "Audio"

BATCH_DIR = Path(r"F:/FPSGAMEData/ArtProduction/Throwables/M84XStun_UE5_20261216")
BATCH_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = BATCH_DIR / "m84x_ue5_import_receipt.json"

DST_GRENADE = "/Game/Weapons/Throwables/M84XStun"
DST_VFX = "/Game/Weapons/Throwables/VFX"
DST_AUDIO = "/Game/Weapons/Throwables/Audio"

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


def build_m84x_material(t_bc, t_orm, t_nrm):
    mat = get_or_create_material(DST_GRENADE, "M_M84X_Stun")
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
    p_lift.set_editor_property("default_value", 1.12)

    m_bc = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -220, -200)
    MEL.connect_material_expressions(e_bc, "RGB", m_bc, "A")
    MEL.connect_material_expressions(p_lift, "", m_bc, "B")

    MEL.connect_material_property(m_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(m_metal, "", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(e_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(e_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    mat.modify()
    EAL.save_loaded_asset(mat, False)

    mi_path = f"{DST_GRENADE}/MI_M84X_Stun"
    mi = u.load_asset(mi_path)
    if not mi:
        mi = TOOLS.create_asset("MI_M84X_Stun", DST_GRENADE, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, mat)
    MEL.set_material_instance_scalar_parameter_value(mi, "AlbedoLift", 1.12)
    MEL.set_material_instance_scalar_parameter_value(mi, "RoughnessScale", 1.0)
    MEL.set_material_instance_scalar_parameter_value(mi, "MetallicScale", 1.0)
    MEL.update_material_instance(mi)
    mi.modify()
    EAL.save_loaded_asset(mi, False)
    print(f"[MAT] Saved {mat.get_path_name()} & {mi.get_path_name()}", flush=True)
    return mat, mi


def build_flash_star_material(t_star):
    """SM6 Additive Unlit blinding magnesium-perchlorate flash starburst material (M_M84X_FlashStar)."""
    mat = get_or_create_material(DST_VFX, "M_M84X_FlashStar")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)

    e_tex = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -100)
    e_tex.set_editor_property("texture", t_star)
    e_tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    p_col = MEL.create_material_expression(mat, u.MaterialExpressionVectorParameter, -620, 180)
    p_col.set_editor_property("parameter_name", "FlashColor")
    p_col.set_editor_property("default_value", u.LinearColor(0.90, 0.96, 1.00, 1.0))

    p_em = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -620, 360)
    p_em.set_editor_property("parameter_name", "EmissiveBoost")
    p_em.set_editor_property("default_value", 36.0)

    p_op = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -620, 460)
    p_op.set_editor_property("parameter_name", "Opacity")
    p_op.set_editor_property("default_value", 1.0)

    m1 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -320, 0)
    MEL.connect_material_expressions(e_tex, "RGB", m1, "A")
    MEL.connect_material_expressions(p_col, "RGB", m1, "B")

    m2 = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -140, 60)
    MEL.connect_material_expressions(m1, "", m2, "A")
    MEL.connect_material_expressions(p_em, "", m2, "B")

    m_final = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, 40, 120)
    MEL.connect_material_expressions(m2, "", m_final, "A")
    MEL.connect_material_expressions(p_op, "", m_final, "B")

    MEL.connect_material_property(m_final, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(mat)
    mat.modify()
    EAL.save_loaded_asset(mat, False)
    print(f"[VFX_MAT] Saved {mat.get_path_name()}", flush=True)
    return mat


def main():
    t0 = time.time()
    receipt = {"status": "RUNNING", "assets": {}}

    # 1. Streaming PBR Textures (2K BC/Normal + 1K ORM; 4K source preserved on F:)
    t_bc = import_texture(
        TEX_DIR / "T_M84X_Stun_BaseColor.png", DST_GRENADE, "T_M84X_Stun_BaseColor",
        srgb=True, compression=u.TextureCompressionSettings.TC_DEFAULT,
        lod_group=u.TextureGroup.TEXTUREGROUP_WEAPON, max_size=2048,
    )
    t_orm = import_texture(
        TEX_DIR / "T_M84X_Stun_ORM.png", DST_GRENADE, "T_M84X_Stun_ORM",
        srgb=False, compression=u.TextureCompressionSettings.TC_MASKS,
        lod_group=u.TextureGroup.TEXTUREGROUP_WEAPON, max_size=1024,
    )
    t_nrm = import_texture(
        TEX_DIR / "T_M84X_Stun_Normal_DX.png", DST_GRENADE, "T_M84X_Stun_Normal",
        srgb=False, compression=u.TextureCompressionSettings.TC_NORMALMAP,
        lod_group=u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP, max_size=2048,
    )

    _, mi_m84x = build_m84x_material(t_bc, t_orm, t_nrm)

    # 2. Modular Static Meshes (Non-Nanite, 3-LODs on Full & Body)
    receipt["assets"]["SM_M84X_Stun_Full"] = import_static_mesh(
        FBX_DIR / "SM_M84X_Stun_Full_LOD0.fbx", DST_GRENADE, "SM_M84X_Stun_Full", mi_m84x,
        extra_lods=[FBX_DIR / "SM_M84X_Stun_Full_LOD1.fbx", FBX_DIR / "SM_M84X_Stun_Full_LOD2.fbx"],
        lod_screen_sizes=[1.0, 0.34, 0.14], simple_collision="capsule",
    )
    receipt["assets"]["SM_M84X_Stun_Body"] = import_static_mesh(
        FBX_DIR / "SM_M84X_Stun_Body_LOD0.fbx", DST_GRENADE, "SM_M84X_Stun_Body", mi_m84x,
        extra_lods=[FBX_DIR / "SM_M84X_Stun_Body_LOD1.fbx", FBX_DIR / "SM_M84X_Stun_Body_LOD2.fbx"],
        lod_screen_sizes=[1.0, 0.34, 0.14], simple_collision="sphere",
    )
    receipt["assets"]["SM_M84X_Stun_Spoon"] = import_static_mesh(
        FBX_DIR / "SM_M84X_Stun_Spoon_LOD0.fbx", DST_GRENADE, "SM_M84X_Stun_Spoon", mi_m84x,
        simple_collision="box",
    )
    receipt["assets"]["SM_M84X_Stun_PinRing"] = import_static_mesh(
        FBX_DIR / "SM_M84X_Stun_PinRing_LOD0.fbx", DST_GRENADE, "SM_M84X_Stun_PinRing", mi_m84x,
        simple_collision="box",
    )
    receipt["assets"]["SM_M84X_Stun_PinRing_FingerPivot"] = import_static_mesh(
        FBX_DIR / "SM_M84X_Stun_PinRing_FingerPivot_LOD0.fbx", DST_GRENADE, "SM_M84X_Stun_PinRing_FingerPivot", mi_m84x,
        simple_collision="none",
    )

    # 3. Flash-Bang VFX Texture + SM6 Material
    t_star = import_texture(
        VFX_DIR / "T_M84X_FlashStar.png", DST_VFX, "T_M84X_FlashStar",
        srgb=True, compression=u.TextureCompressionSettings.TC_DEFAULT,
        lod_group=u.TextureGroup.TEXTUREGROUP_EFFECTS, max_size=1024,
    )
    build_flash_star_material(t_star)

    # 4. 48kHz / 24-bit Tactical Concussion & Tinnitus Audio
    import_sound(AUD_DIR / "S_M84X_StunDetonate.wav", DST_AUDIO, "S_M84X_StunDetonate", looping=False)
    import_sound(AUD_DIR / "S_M84X_TinnitusRing.wav", DST_AUDIO, "S_M84X_TinnitusRing", looping=False)

    receipt["status"] = "PASS"
    receipt["elapsed_sec"] = round(time.time() - t0, 2)
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"M84X_UE5_IMPORT_ALL_PASS elapsed={receipt['elapsed_sec']}s receipt={RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
