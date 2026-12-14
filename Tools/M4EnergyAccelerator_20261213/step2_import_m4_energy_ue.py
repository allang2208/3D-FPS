"""
Step 2: UE 5.8 Headless Import & SM6 Shader Builder for M4A1 Legendary Body System
        "能量加速系统" (m4a1_energy_accelerator_system) + 3 Cut-Out Attachments:
  Creates under /Game/Weapons/M4/EnergyAccelerator_20261213/:
    - Textures/T_M4Energy_{BC,N,ORM}              (4K, NeverStream=False, OpenGL->DX normal green flip)
    - Materials/M_M4Energy_PBR                    (SM6 aerospace brushed titanium + copper + matte polymer)
    - Materials/M_M4Energy_PlasmaCore             (SM6 swirling receiver plasma core + gyro rings + axial beam)
    - Materials/M_M4Energy_ArcLightning           (SM6 Additive Unlit animated 3D plasma lightning arcs & ring halos)
    - Materials/M_M4Energy_Accents                (SM6 magwell diagonal cyan vents)
    - Materials/M_M4Energy_MagBar                 (SM6 animated 9-cell vertical magazine energy charge bar)
    - SK_M4_EnergyAccelerator_HK416               (11 slots: 0..7 index parity + 8 Core + 9 Arcs + 10 Accents, 4 LODs, Non-Nanite)
    - Attachments/SM_M4_EnergyAccel_Stock         (Non-Nanite, NoCollision, 3 LODs, WPN_root cm)
    - Attachments/SM_M4_EnergyAccel_RearGrip      (Non-Nanite, NoCollision, 3 LODs, WPN_root cm)
    - Attachments/SM_M4_EnergyAccel_Magazine      (Non-Nanite, NoCollision, 3 LODs, 2 slots, weapon_comp cm)
    - Syncs Content/ColdSteelData/modular_outfits.json (hide_source_materials: [6, 7])
    - Syncs Config/DefaultGame.ini (+DirectoriesToAlwaysCook for /Game/Weapons/M4/EnergyAccelerator_20261213)
"""

import array
import hashlib
import json
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M4EnergyAccelerator_20261213")
TEX_SRC = PROD / "Textures"
EXP_DIR = PROD / "Exports"
ATT_DIR = PROD / "Attachments"

ENERGY_GAME = "/Game/Weapons/M4/EnergyAccelerator_20261213"
SRC_SK = "/Game/Weapons/M4HK416Replica/SK_M4_FoldingSights_HK416"
DST_SK = f"{ENERGY_GAME}/SK_M4_EnergyAccelerator_HK416"
REV_TAG = "M4EnergyAccelerator_20261213_v10"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
AU = u.GeometryScript_AssetUtils
Q = u.GeometryScript_MeshQueries
LU = u.GeometryScript_List
ED = u.GeometryScript_MeshEdits
UVS = u.GeometryScript_UVs
NRM = u.GeometryScript_Normals
MATS = u.GeometryScript_Materials
BW = u.GeometryScript_BoneWeights
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def persist(obj):
    obj.modify()
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj


def wire(src, spin: str, dst, dpin: str):
    if not L.connect_material_expressions(src, spin, dst, dpin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{dpin}")


def pick(result, cls):
    return next(x for x in result if isinstance(x, cls)) if isinstance(result, tuple) else result


def ids(fn, *args):
    return LU.convert_index_list_to_array(pick(fn(*args), u.GeometryScriptIndexList))


def check_ok(result, label):
    pins = [x for x in result if isinstance(x, u.GeometryScriptOutcomePins)] if isinstance(result, tuple) else []
    if pins and pins[0] != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError(f"{label} failed: {pins}")


def get_or_create_mat(dest_dir: str, name: str) -> u.Material:
    pkg = f"{dest_dir}/{name}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset(name, dest_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed to create material {pkg}")
    return mat


def import_one_tex(fp: Path, dest_dir: str, tname: str, kind: str):
    if not fp.exists():
        raise FileNotFoundError(f"Missing texture PNG: {fp}")
    pkg = f"{dest_dir}/{tname}"
    fsha = sha_file(fp) + f"_{kind}_v1"
    existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if existing is not None and E.get_metadata_tag(existing, "M4EnergyTexSHA") == fsha:
        return existing

    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = dest_dir
    task.destination_name = tname
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])

    tx = u.load_asset(pkg)
    if not tx:
        raise RuntimeError(f"Texture import failed: {fp}")
    tx.set_editor_property("never_stream", False)
    tx.set_editor_property("virtual_texture_streaming", False)

    if kind == "BC":
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    elif kind == "N":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        # glTF/Meshy normal maps are OpenGL (+Y green up) -> flip green for UE5 DirectX (-Y green down)!
        try:
            tx.set_editor_property("flip_green_channel", True)
        except Exception:
            pass
    else:  # ORM (glTF metallicRoughnessTexture: R=AO, G=Roughness, B=Metallic)
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)

    E.set_metadata_tag(tx, "M4EnergyTexSHA", fsha)
    persist(tx)
    u.log(f"IMPORTED_M4ENERGY_TEX: {pkg} ({kind})")
    return tx


def import_all_textures():
    tex_dest = f"{ENERGY_GAME}/Textures"
    return {
        "BC":  import_one_tex(TEX_SRC / "T_M4Energy_BC.png",  tex_dest, "T_M4Energy_BC",  "BC"),
        "N":   import_one_tex(TEX_SRC / "T_M4Energy_N.png",   tex_dest, "T_M4Energy_N",   "N"),
        "ORM": import_one_tex(TEX_SRC / "T_M4Energy_ORM.png", tex_dest, "T_M4Energy_ORM", "ORM"),
    }


def make_custom_input(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def make_custom_output(name: str, out_type=u.CustomMaterialOutputType.CMOT_FLOAT3):
    co = u.CustomOutput()
    co.set_editor_property("output_name", name)
    co.set_editor_property("output_type", out_type)
    return co


def build_pbr_material(mat_dest: str, tex_map: dict) -> u.Material:
    """V5 Faithful Native Liquid-Chrome Aerospace Titanium + Warm Copper + Matte Polymer PBR Shader.
    Fixes V1-V4 material degradation:
      - NEVER feeds ORM.r (binary UV-gutter mask, NOT AO!) into MP_AMBIENT_OCCLUSION.
      - Preserves native Metallic (ORM.b: true 0.95-1.0 titanium/copper vs 0.0 polymer; ZERO 0.78 crushing).
      - Preserves native Roughness (ORM.g: crisp liquid-satin titanium ~0.16 vs matte polymer ~0.77).
      - Preserves native BaseColor (T_M4Energy_BC: ZERO artificial *1.24+0.055 washout).
      - Pairs T_M4Energy_N (DX flipped green) cleanly with preserved & (J^-1)^T-transformed custom normals!
    """
    mat = get_or_create_mat(mat_dest, "M_M4Energy_PBR")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("used_with_nanite", False)

    t_bc = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, -260)
    t_bc.set_editor_property("parameter_name", "BaseColorTex")
    t_bc.set_editor_property("texture", tex_map["BC"])
    t_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    t_orm = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, 20)
    t_orm.set_editor_property("parameter_name", "ORMTex")
    t_orm.set_editor_property("texture", tex_map["ORM"])
    t_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    t_n = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, 300)
    t_n.set_editor_property("parameter_name", "NormalTex")
    t_n.set_editor_property("texture", tex_map["N"])
    t_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    hlsl = """
    // V5.1 Calibrated Native-Fidelity Aerospace Satin Titanium + Warm Copper + Matte Polymer PBR!
    // Fixes BOTH V1-V4 washout/fake-AO AND the UE5 pure-mirror (Rough=0.16, Metal=1.0) black-void trap:
    //   - ZERO fake ORM.r gutter AO!
    //   - Matte polymer/carbon (ORM.b < 0.2): 100% native dark charcoal albedo, crisp matte roughness (0.54..0.92).
    //   - Warm copper induction collars: rich satin metallic bronze-copper (Metal=0.92, Rough=0.24..0.38).
    //   - Aerospace brushed silver titanium: lifts dark reflection-baked Meshy blotches smoothly via pow(0.66)
    //     while preserving crisp machined recess contrast, with true brushed satin roughness (0.26..0.44) & Metal=0.86
    //     so panels shine bright metallic silver across Gunsmith, Catalog Icon, Daylight, Indoor & Night!
    float roughRaw = saturate(ORM.g);
    float metalRaw = saturate(ORM.b);
    float isMetal  = smoothstep(0.25, 0.75, metalRaw);
    float isCopper = saturate((BC.r - BC.b) * 3.6) * isMetal;

    // Polymer stays faithful native dark charcoal; silver titanium gets clean reflection-de-baking tone lift
    float3 polyBC   = saturate(BC.rgb * 1.12);
    float3 silverBC = saturate(pow(max(BC.rgb, 0.0005), 0.64) * 0.94 + 0.04);
    float3 copperBC = saturate(pow(max(BC.rgb, 0.0005), 0.80) * float3(1.16, 1.02, 0.86));
    float3 metalBC  = lerp(silverBC, copperBC, isCopper);
    float3 bcOut    = lerp(polyBC, metalBC, isMetal);

    float polyRough   = clamp(roughRaw, 0.54, 0.92);
    float silverRough = clamp(0.26 + roughRaw * 0.42, 0.26, 0.44);
    float copperRough = clamp(0.22 + roughRaw * 0.36, 0.22, 0.38);
    RoughOut = lerp(polyRough, lerp(silverRough, copperRough, isCopper), isMetal);
    MetalOut = lerp(0.0, lerp(0.86, 0.92, isCopper), isMetal);
    return bcOut;
    """
    cust = L.create_material_expression(mat, u.MaterialExpressionCustom, -260, -80)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)
    cust.set_editor_property("inputs", [make_custom_input("BC"), make_custom_input("ORM")])
    cust.set_editor_property("additional_outputs", [
        make_custom_output("RoughOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        make_custom_output("MetalOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])

    wire(t_bc, "RGB", cust, "BC")
    wire(t_orm, "RGB", cust, "ORM")

    L.connect_material_property(cust, "return",   u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(cust, "MetalOut", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(cust, "RoughOut", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(t_n,  "RGB",      u.MaterialProperty.MP_NORMAL)

    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_MAT: M_M4Energy_PBR (V5 Native Fidelity, no ORM.r gutter AO)")
    return mat


def build_hardware_material(mat_dest: str) -> u.Material:
    """Clean Matte-Charcoal Anodized Tactical Hardware Material for Cut-Caps, Couplers & Mag Feed Tower (0 normal artifacts!)."""
    mat = get_or_create_mat(mat_dest, "M_M4Energy_Hardware")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("used_with_nanite", False)

    c_bc = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, -140)
    c_bc.set_editor_property("constant", u.LinearColor(0.026, 0.028, 0.032, 1.0))
    c_m = L.create_material_expression(mat, u.MaterialExpressionConstant, -360, 40)
    c_m.set_editor_property("r", 0.25)
    c_r = L.create_material_expression(mat, u.MaterialExpressionConstant, -360, 140)
    c_r.set_editor_property("r", 0.62)

    L.connect_material_property(c_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(c_m,  "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(c_r,  "", u.MaterialProperty.MP_ROUGHNESS)

    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_MAT: M_M4Energy_Hardware")
    return mat


def build_plasma_core_material(mat_dest: str) -> u.Material:
    """SM6 Opaque Electric-Cyan Swirling Plasma Core Orb + Orbiting Gyro Rings + Axial Accelerator Beam (Slot 8).
    Supports dynamic ChargeAlpha (0..1 = 0..100 聚能 stacks), SemiAutoReady (0/1), and V9 HoldCharge (0..1 = 1.5s hold)!"""
    hlsl = """
    float zone  = UV1.x;
    float fres  = saturate(FresIn);
    float surge = saturate(EnergySurge);
    float chg   = saturate(ChargeAlpha);
    float semi  = saturate(SemiAutoReady);
    float hold  = saturate(HoldCharge);
    float ads   = clamp(AdsDim, 0.35, 1.25);

    // Charge-driven + 1.5s Semi-Auto HoldCharge 3-stage escalation:
    //   Stage 1 (0.00..0.45): gathering swirl & electric-cyan buildup
    //   Stage 2 (0.45..0.80): incandescent ion-white core shift & intense accelerator rush
    //   Stage 3 (0.80..1.00): critical high-frequency resonance overdrive right before discharge!
    float chgPow   = pow(chg, 0.82);
    float chgHi    = smoothstep(0.45, 1.0, chg);
    float holdPow  = pow(hold, 0.88);
    float holdHi   = smoothstep(0.35, 1.0, hold);
    float holdCrit = smoothstep(0.75, 1.0, hold);
    float holdHarm = 1.0 + holdCrit * (0.26 + 0.28 * sin(Time * 42.0));
    float spdMul   = 1.0 + chg * 2.15 + semi * 0.55 + hold * 3.85;
    float brMul    = (1.0 + chgPow * 1.95 + chgHi * 0.55) * (1.0 + semi * 0.28)
                   * (1.0 + holdPow * 2.45 + holdHi * 1.10) * holdHarm * (1.0 + surge * 1.35);

    // ACES-safe electric cyan-blue palette shifting smoothly toward blazing ion-white/azure core at high charge/hold!
    float3 deepBlue   = lerp(float3(0.004, 0.22, 1.00), float3(0.020, 0.44, 1.00), saturate(chg * 0.55 + semi * 0.25 + hold * 0.55));
    float3 elecCyan   = lerp(float3(0.018, 0.66, 1.00), float3(0.160, 0.90, 1.00), saturate(chg * 0.65 + hold * 0.72));
    float3 hotCore    = lerp(float3(0.22,  0.90, 1.00), float3(0.88,  0.99, 1.00), saturate(chgHi * 0.75 + semi * 0.22 + holdHi * 0.95));
    float  semiPulse  = 1.0 + semi * (0.14 + 0.16 * sin(Time * (11.0 + chg * 9.0 + hold * 22.0)));

    float3 baseCol = float3(0.01, 0.26, 0.68);
    float3 emCol   = elecCyan;
    float  emInt   = 2.6;

    if (zone < 0.30)
    {
        // Zone 0: Receiver Spherical Plasma Energy Core Orb (swirling vortex accelerates & blazes with stacks + HoldCharge!)
        float2 p = UV0 * float2(6.28318, 3.14159);
        float w1 = sin(p.x * 3.0 - Time * (3.8 * spdMul) + sin(p.y * 4.0 + Time * (2.3 * spdMul)));
        float w2 = cos(p.y * 5.0 + Time * (3.1 * spdMul) - sin(p.x * 2.0 - Time * (2.9 * spdMul)));
        float w3 = sin((p.x + p.y) * 7.0 - Time * (5.2 * spdMul));
        float swirl = saturate(0.48 + 0.30 * w1 + 0.26 * w2 + (0.16 * chg + 0.24 * hold) * w3);
        float coreCenter = pow(saturate(1.0 - fres), lerp(1.65, 0.92, saturate(chg + hold * 0.85)));
        float rimShell   = pow(fres, lerp(2.00, 1.20, saturate(chg + hold * 0.85)));
        float pulse = 0.88 + 0.12 * sin(Time * (6.0 + chg * 8.0 + hold * 24.0));

        baseCol = lerp(deepBlue, elecCyan, swirl * 0.65 + coreCenter * 0.35);
        emCol = lerp(deepBlue, elecCyan, saturate(0.32 + 0.68 * swirl));
        emCol = lerp(emCol, hotCore, saturate(coreCenter * (0.50 + 0.42 * chg + 0.50 * hold) + rimShell * (0.26 + 0.36 * chg + 0.48 * hold) + surge * 0.32));
        emInt = (2.1 + 2.7 * coreCenter + 1.8 * rimShell + 1.2 * swirl) * pulse * brMul * semiPulse;
    }
    else if (zone < 0.65)
    {
        // Zone 1: Twin Concentric Energy Containment Gyro Rings orbiting the Receiver Core!
        float orbWave  = 0.5 + 0.5 * sin(UV0.x * 18.8495 - Time * (7.2 * spdMul));
        float orbWave2 = 0.5 + 0.5 * cos(UV0.x * 12.5663 + Time * (4.8 * spdMul));
        float spark = pow(saturate(orbWave * 0.7 + orbWave2 * 0.45 + chg * 0.22 + hold * 0.35), lerp(1.9, 1.05, saturate(chg + hold)));
        baseCol = lerp(deepBlue, elecCyan, 0.55);
        emCol = lerp(elecCyan, hotCore, saturate(spark * (0.52 + 0.38 * chg + 0.45 * hold) + fres * 0.28 + surge * 0.28));
        emInt = (1.9 + 2.7 * spark) * brMul * semiPulse;
    }
    else
    {
        // Zone 2: Axial Magnetic Accelerator Plasma Core Beam rushing forward through all 3 floating rings!
        float stream1 = 0.5 + 0.5 * sin(UV0.x * 26.0 - Time * (16.5 * spdMul) + sin(UV0.y * 12.566) * 0.8);
        float stream2 = 0.5 + 0.5 * sin(UV0.x * 52.0 - Time * (26.0 * spdMul));
        float coreAxis = pow(saturate(1.0 - fres), lerp(1.25, 0.72, saturate(chg + hold * 0.90)));
        float beamEnergy = saturate(0.50 + 0.34 * stream1 + 0.26 * stream2 + 0.18 * chg + 0.32 * hold);
        baseCol = elecCyan;
        emCol = lerp(deepBlue, elecCyan, saturate(0.42 + 0.58 * beamEnergy));
        emCol = lerp(emCol, hotCore, saturate(coreAxis * (0.56 + 0.38 * chg + 0.48 * hold) + stream2 * 0.24 + surge * 0.32));
        emInt = (2.6 + 3.1 * coreAxis + 1.9 * beamEnergy) * brMul * semiPulse;
    }

    EmissiveOut = emCol * emInt * ads * EyeInv;
    return baseCol;
    """
    mat = get_or_create_mat(mat_dest, "M_M4Energy_PlasmaCore")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -240)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -160)
    uv1.set_editor_property("coordinate_index", 1)
    t_n = L.create_material_expression(mat, u.MaterialExpressionTime, -940, -80)
    fres = L.create_material_expression(mat, u.MaterialExpressionFresnel, -940, 0)
    fres.set_editor_property("exponent", 2.0)
    fres.set_editor_property("base_reflect_fraction", 0.08)

    p_surge = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 100)
    p_surge.set_editor_property("parameter_name", "EnergySurge")
    p_surge.set_editor_property("default_value", 0.0)
    p_chg = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 180)
    p_chg.set_editor_property("parameter_name", "ChargeAlpha")
    p_chg.set_editor_property("default_value", 0.0)
    p_semi = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 260)
    p_semi.set_editor_property("parameter_name", "SemiAutoReady")
    p_semi.set_editor_property("default_value", 0.0)
    p_hold = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 340)
    p_hold.set_editor_property("parameter_name", "HoldCharge")
    p_hold.set_editor_property("default_value", 0.0)
    p_ads = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 420)
    p_ads.set_editor_property("parameter_name", "AdsDim")
    p_ads.set_editor_property("default_value", 1.0)

    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1120, 500)
    n_ec = L.create_material_expression(mat, u.MaterialExpressionClamp, -940, 500)
    n_ec.set_editor_property("min_default", 0.45)
    n_ec.set_editor_property("max_default", 2.20)
    wire(n_eye, "", n_ec, "")

    cust = L.create_material_expression(mat, u.MaterialExpressionCustom, -380, -40)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)
    cust.set_editor_property("inputs", [
        make_custom_input("UV0"), make_custom_input("UV1"), make_custom_input("Time"),
        make_custom_input("FresIn"), make_custom_input("EnergySurge"),
        make_custom_input("ChargeAlpha"), make_custom_input("SemiAutoReady"),
        make_custom_input("HoldCharge"), make_custom_input("AdsDim"), make_custom_input("EyeInv"),
    ])
    cust.set_editor_property("additional_outputs", [
        make_custom_output("EmissiveOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
    ])

    wire(uv0, "", cust, "UV0")
    wire(uv1, "", cust, "UV1")
    wire(t_n, "", cust, "Time")
    wire(fres, "", cust, "FresIn")
    wire(p_surge, "", cust, "EnergySurge")
    wire(p_chg, "", cust, "ChargeAlpha")
    wire(p_semi, "", cust, "SemiAutoReady")
    wire(p_hold, "", cust, "HoldCharge")
    wire(p_ads, "", cust, "AdsDim")
    wire(n_ec, "", cust, "EyeInv")

    c_r = L.create_material_expression(mat, u.MaterialExpressionConstant, -380, 210)
    c_r.set_editor_property("r", 0.08)
    c_m = L.create_material_expression(mat, u.MaterialExpressionConstant, -380, 290)
    c_m.set_editor_property("r", 0.15)

    L.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(cust, "EmissiveOut", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(c_r,  "",            u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(c_m,  "",            u.MaterialProperty.MP_METALLIC)

    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_MAT: M_M4Energy_PlasmaCore (V9 ChargeAlpha + SemiAutoReady + HoldCharge)")
    return mat


def build_arc_lightning_material(mat_dest: str) -> u.Material:
    """SM6 Zero-Texture Additive Unlit High-Voltage Plasma Lightning Arcs, Ring Halos & Muzzle Crescent (Slot 9).
    Scales arc thickness, frequency, secondary fork brightness, and halo brilliance cleanly from ChargeAlpha & V9 HoldCharge!"""
    hlsl = """
    float seed  = UV1.x;
    float mode  = UV1.y;   // ~0.5 = 3D lightning/crescent ribbon, 0.3/0.8 = ring/collar/orb plasma halo
    float surge = saturate(EnergySurge);
    float chg   = saturate(ChargeAlpha);
    float semi  = saturate(SemiAutoReady);
    float hold  = saturate(HoldCharge);
    float ads   = clamp(AdsDim, 0.30, 1.25);

    float chgPow   = pow(chg, 0.80);
    float chgHi    = smoothstep(0.40, 1.0, chg);
    float holdPow  = pow(hold, 0.85);
    float holdHi   = smoothstep(0.35, 1.0, hold);
    float holdCrit = smoothstep(0.75, 1.0, hold);
    float holdHarm = 1.0 + holdCrit * (0.28 + 0.32 * sin(Time * 46.0 + seed * 19.0));
    float effChg   = saturate(chg + hold * 0.95);
    float brMul    = (0.85 + chgPow * 2.15 + chgHi * 0.65) * (1.0 + semi * 0.32)
                   * (1.0 + holdPow * 2.55 + holdHi * 1.15) * holdHarm * (1.0 + surge * 1.40);

    float3 deepArc  = lerp(float3(0.008, 0.34, 1.00), float3(0.035, 0.56, 1.00), saturate(chg * 0.55 + hold * 0.65));
    float3 cyanArc  = lerp(float3(0.045, 0.76, 1.00), float3(0.220, 0.94, 1.00), saturate(chg * 0.65 + hold * 0.75));
    float3 whiteArc = lerp(float3(0.38,  0.94, 1.00), float3(0.94,  0.99, 1.00), saturate(chgHi * 0.75 + semi * 0.25 + holdHi * 0.92));

    float mask  = 0.0;
    float core  = 0.0;
    float inten = 1.0;

    if (abs(mode - 0.5) < 0.12)
    {
        // 3D Lightning Arc Ribbon or Muzzle Crescent Arc!
        float isCrescent = step(0.88, seed);
        float endFade = smoothstep(0.0, 0.10, UV0.x) * smoothstep(1.0, 0.90, UV0.x);

        // Multi-harmonic animated electrical bolt displacement speeds up & forks aggressively as HoldCharge rises!
        float tSpd = lerp(14.0, 7.5, isCrescent) * (1.0 + chg * 1.45 + hold * 2.65 + surge * 0.65 + semi * 0.40);
        float kink1 = sin(UV0.x * 23.0 - Time * tSpd + seed * 41.0);
        float kink2 = sin(UV0.x * 47.0 + Time * (tSpd * 1.4) + seed * 73.0);
        float kink3 = cos(UV0.x * 89.0 - Time * (tSpd * 2.1) + seed * 19.0);
        float dispAmp = lerp(0.20 + 0.10 * chg + 0.12 * hold, 0.09 + 0.05 * chg + 0.08 * hold, isCrescent);
        float boltCenter = 0.5 + dispAmp * (kink1 * 0.55 + kink2 * 0.30 + kink3 * 0.15) * endFade;

        // Secondary twin high-voltage filament ignites strongly during HoldCharge!
        float boltCenter2 = 0.5 - dispAmp * 0.85 * (kink2 * 0.60 - kink3 * 0.40) * endFade;

        float d1 = abs(UV0.y - boltCenter);
        float d2 = abs(UV0.y - boltCenter2);
        float tight = lerp(9.2, 5.8, isCrescent) / (1.0 + chg * 0.55 + hold * 0.85 + surge * 0.32 + semi * 0.18);
        float haloW = lerp(3.4, 2.4, isCrescent) / (1.0 + chg * 0.40 + hold * 0.65);

        float core1 = exp(-pow(d1 * tight, 2.0)) * endFade;
        float core2 = exp(-pow(d2 * (tight * 1.25), 2.0)) * endFade * smoothstep(0.15, 0.80, chg + semi * 0.25 + hold * 1.15);
        float glow  = (exp(-pow(d1 * haloW, 2.0)) + (0.45 * chg + 0.65 * hold) * exp(-pow(d2 * haloW, 2.0))) * endFade;
        core = saturate(core1 + core2 * 0.90);

        // High-voltage traveling pulse + crackling flicker intensifies with stack charge & HoldCharge!
        float wave = lerp(0.55, 0.78, effChg) + lerp(0.45, 0.22, effChg) * sin(UV0.x * 16.0 - Time * (20.0 + chg * 22.0 + hold * 36.0) + seed * 29.0);
        float crackle = lerp(0.55, 0.86, effChg) + lerp(0.45, 0.14, effChg) * saturate(sin(Time * (18.0 + chg * 14.0 + hold * 28.0) + seed * 53.0) * sin(Time * 31.0 + seed * 17.0) + 0.65);
        crackle = lerp(crackle, 0.94 + 0.06 * sin(Time * (11.0 + chg * 9.0 + hold * 24.0)), isCrescent);

        mask = saturate(core * (1.35 + 0.65 * chg + 0.75 * hold) + glow * (0.65 + 0.55 * chg + 0.68 * hold)) * wave * crackle;
        inten = lerp(3.8, 5.2, isCrescent) * brMul;
    }
    else
    {
        // Magnetic Ring Halos (3 Accelerator Rings, Dual Copper Collars, Receiver Core Halo)!
        float dEdge = abs(UV0.y - 0.5) * 2.0;
        float softBand   = pow(saturate(1.0 - dEdge), lerp(1.85, 1.00, effChg));
        float sharpRidge = exp(-pow(dEdge * lerp(4.4, 2.3, effChg), 2.0));

        float ang = UV0.x * 6.283185;
        float rSpd = 1.0 + chg * 1.75 + semi * 0.45 + hold * 3.40;
        float w1 = 0.5 + 0.5 * sin(ang * 4.0 - Time * (9.0 * rSpd) + seed * 31.0);
        float w2 = 0.5 + 0.5 * cos(ang * 9.0 + Time * (13.5 * rSpd) + seed * 17.0);
        float arcSparks = pow(saturate(w1 * 0.65 + w2 * 0.55 + chg * 0.22 + hold * 0.35), lerp(2.1, 1.15, effChg));

        core = sharpRidge * (0.45 + 0.55 * arcSparks);
        mask = saturate((softBand * (0.48 + 0.42 * chg + 0.55 * hold) + sharpRidge * (0.65 + 0.45 * chg + 0.65 * hold)) * (0.62 + 0.55 * arcSparks));
        inten = 3.4 * brMul;
    }

    float3 col = lerp(deepArc, cyanArc, saturate(mask * 1.05));
    col = lerp(col, whiteArc, saturate(core * (0.68 + 0.32 * chg + 0.45 * hold) + surge * 0.25 + semi * 0.14));
    OpacityOut = saturate(mask * (1.05 + 0.45 * chg + 0.55 * hold) * ads);
    return col * mask * inten * ads * EyeInv;
    """
    mat = get_or_create_mat(mat_dest, "M_M4Energy_ArcLightning")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -220)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -140)
    uv1.set_editor_property("coordinate_index", 1)
    t_n = L.create_material_expression(mat, u.MaterialExpressionTime, -940, -60)
    p_surge = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 30)
    p_surge.set_editor_property("parameter_name", "EnergySurge")
    p_surge.set_editor_property("default_value", 0.0)
    p_chg = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 110)
    p_chg.set_editor_property("parameter_name", "ChargeAlpha")
    p_chg.set_editor_property("default_value", 0.0)
    p_semi = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 190)
    p_semi.set_editor_property("parameter_name", "SemiAutoReady")
    p_semi.set_editor_property("default_value", 0.0)
    p_hold = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 270)
    p_hold.set_editor_property("parameter_name", "HoldCharge")
    p_hold.set_editor_property("default_value", 0.0)
    p_ads = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 350)
    p_ads.set_editor_property("parameter_name", "AdsDim")
    p_ads.set_editor_property("default_value", 1.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1120, 430)
    n_ec = L.create_material_expression(mat, u.MaterialExpressionClamp, -940, 430)
    n_ec.set_editor_property("min_default", 0.45)
    n_ec.set_editor_property("max_default", 2.00)
    wire(n_eye, "", n_ec, "")

    cust = L.create_material_expression(mat, u.MaterialExpressionCustom, -380, -20)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)
    cust.set_editor_property("inputs", [
        make_custom_input("UV0"), make_custom_input("UV1"), make_custom_input("Time"),
        make_custom_input("EnergySurge"), make_custom_input("ChargeAlpha"),
        make_custom_input("SemiAutoReady"), make_custom_input("HoldCharge"),
        make_custom_input("AdsDim"), make_custom_input("EyeInv"),
    ])
    cust.set_editor_property("additional_outputs", [
        make_custom_output("OpacityOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])

    wire(uv0, "", cust, "UV0")
    wire(uv1, "", cust, "UV1")
    wire(t_n, "", cust, "Time")
    wire(p_surge, "", cust, "EnergySurge")
    wire(p_chg, "", cust, "ChargeAlpha")
    wire(p_semi, "", cust, "SemiAutoReady")
    wire(p_hold, "", cust, "HoldCharge")
    wire(p_ads, "", cust, "AdsDim")
    wire(n_ec, "", cust, "EyeInv")

    L.connect_material_property(cust, "return",     u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(cust, "OpacityOut", u.MaterialProperty.MP_OPACITY)

    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_MAT: M_M4Energy_ArcLightning (V9 ChargeAlpha + SemiAutoReady + HoldCharge)")
    return mat


def build_mag_bar_native_material(mat_dest: str, tex_map: dict) -> u.Material:
    """V9 Native Sculpted Gray-Protrusion Magazine Energy Cell Shader (`M_M4Energy_MagBar`) with HoldCharge upward surge."""
    hlsl = """
    float chg   = saturate(ChargeAlpha);
    float semi  = saturate(SemiAutoReady);
    float surge = saturate(EnergySurge);
    float hold  = saturate(HoldCharge);

    // Exact native bump cell index (bottom -> top: 0..8 on Standard Mag, 0..14 on ExtMag)
    float cellPos = 1.0 - UV1.y;
    float cellF   = frac(cellPos);

    // Detect native sculpted gray protrusion from T_M4Energy_BC brightness (vs dark polymer trough luma ~0.12)
    float luma     = dot(BC.rgb, float3(0.299, 0.587, 0.114));
    float grayBump = smoothstep(0.18, 0.34, luma) * (1.0 - smoothstep(0.20, 0.42, ORM.b));

    // Crisp CNC-machined rectangular emitter lens aperture centered 1:1 on each native sculpted gray bump!
    float cellPad  = smoothstep(0.15, 0.27, UV1.x) * smoothstep(0.85, 0.73, UV1.x)
                   * smoothstep(0.14, 0.28, cellF) * smoothstep(0.86, 0.72, cellF);
    float cellCore = smoothstep(0.26, 0.44, UV1.x) * smoothstep(0.74, 0.56, UV1.x)
                   * smoothstep(0.26, 0.44, cellF) * smoothstep(0.74, 0.56, cellF);

    // Dark-anodized titanium micro-bezel rim framing the raised perimeter of each gray protrusion
    float bezelMask = saturate(grayBump * (1.0 - cellPad * 0.90));

    // Upward-traveling plasma charge wave & ChargeAlpha + HoldCharge escalation!
    float holdCrit  = smoothstep(0.75, 1.0, hold);
    float waveSpd   = 4.2 + chg * 9.5 + semi * 4.5 + hold * 22.0;
    float upWave    = 0.74 + 0.26 * sin(cellPos * 1.35 - Time * waveSpd);
    float semiPulse = 1.0 + semi * (0.14 + 0.14 * sin(Time * (10.5 + chg * 8.0 + hold * 22.0)));
    float holdHarm  = 1.0 + holdCrit * (0.24 + 0.26 * sin(Time * 42.0));
    float brMul     = (1.0 + pow(chg, 0.82) * 2.05) * semiPulse * (1.0 + pow(hold, 0.85) * 2.35) * holdHarm * (1.0 + surge * 1.25);

    float3 colEdge = lerp(float3(0.015, 0.48, 1.00), float3(0.12, 0.84, 1.00), saturate(chg * 0.65 + hold * 0.70));
    float3 colCore = lerp(float3(0.16,  0.86, 1.00), float3(0.86, 0.99, 1.00), saturate(pow(chg, 0.88) * 0.75 + semi * 0.20 + pow(hold, 0.85) * 0.90));
    float3 glowCol = lerp(colEdge, colCore, cellCore);

    // Seamless blend: trough = exact native M_M4Energy_PBR polymer -> bezel = satin gunmetal -> cellPad = glowing glass cell!
    float3 troughBC = saturate(BC.rgb * 1.12);
    float  troughR  = clamp(saturate(ORM.g), 0.54, 0.92);
    float  troughM  = 0.0;

    float3 bc1 = lerp(troughBC, float3(0.052, 0.060, 0.072), bezelMask);
    float3 bcOut = lerp(bc1, float3(0.020, 0.34, 0.68), cellPad);

    float r1 = lerp(troughR, 0.26, bezelMask);
    RoughOut = lerp(r1, 0.12, cellPad);

    float m1 = lerp(troughM, 0.72, bezelMask);
    MetalOut = lerp(m1, 0.08, cellPad);

    // Emit strictly inside the crisp native-protrusion lens pads (ZERO glow bleed into dark polymer trough!)
    EmissiveOut = glowCol * cellPad * (2.0 + 4.4 * cellCore) * upWave * brMul * EyeInv;
    return bcOut;
    """
    mat = get_or_create_mat(mat_dest, "M_M4Energy_MagBar")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", False)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1160, -280)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -20)
    uv1.set_editor_property("coordinate_index", 1)

    t_bc = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -920, -440)
    t_bc.set_editor_property("parameter_name", "BaseColorTex")
    t_bc.set_editor_property("texture", tex_map["BC"])
    t_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv0, "", t_bc, "UVs")

    t_orm = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -920, -220)
    t_orm.set_editor_property("parameter_name", "ORMTex")
    t_orm.set_editor_property("texture", tex_map["ORM"])
    t_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv0, "", t_orm, "UVs")

    t_n = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -920, 520)
    t_n.set_editor_property("parameter_name", "NormalTex")
    t_n.set_editor_property("texture", tex_map["N"])
    t_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(uv0, "", t_n, "UVs")

    t_time = L.create_material_expression(mat, u.MaterialExpressionTime, -920, 60)
    p_surge = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 140)
    p_surge.set_editor_property("parameter_name", "EnergySurge")
    p_surge.set_editor_property("default_value", 0.0)
    p_chg = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 220)
    p_chg.set_editor_property("parameter_name", "ChargeAlpha")
    p_chg.set_editor_property("default_value", 0.0)
    p_semi = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 300)
    p_semi.set_editor_property("parameter_name", "SemiAutoReady")
    p_semi.set_editor_property("default_value", 0.0)
    p_hold = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 380)
    p_hold.set_editor_property("parameter_name", "HoldCharge")
    p_hold.set_editor_property("default_value", 0.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 450)
    n_ec = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 450)
    n_ec.set_editor_property("min_default", 0.45)
    n_ec.set_editor_property("max_default", 2.20)
    wire(n_eye, "", n_ec, "")

    cust = L.create_material_expression(mat, u.MaterialExpressionCustom, -360, -40)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)
    cust.set_editor_property("inputs", [
        make_custom_input("BC"), make_custom_input("ORM"), make_custom_input("UV1"),
        make_custom_input("Time"), make_custom_input("EnergySurge"),
        make_custom_input("ChargeAlpha"), make_custom_input("SemiAutoReady"),
        make_custom_input("HoldCharge"), make_custom_input("EyeInv"),
    ])
    cust.set_editor_property("additional_outputs", [
        make_custom_output("EmissiveOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
        make_custom_output("RoughOut",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        make_custom_output("MetalOut",    u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])

    wire(t_bc,    "RGB", cust, "BC")
    wire(t_orm,   "RGB", cust, "ORM")
    wire(uv1,     "",    cust, "UV1")
    wire(t_time,  "",    cust, "Time")
    wire(p_surge, "",    cust, "EnergySurge")
    wire(p_chg,   "",    cust, "ChargeAlpha")
    wire(p_semi,  "",    cust, "SemiAutoReady")
    wire(p_hold,  "",    cust, "HoldCharge")
    wire(n_ec,    "",    cust, "EyeInv")

    L.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(cust, "MetalOut",    u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(cust, "RoughOut",    u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(cust, "EmissiveOut", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(t_n,  "RGB",         u.MaterialProperty.MP_NORMAL)

    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_MAT: M_M4Energy_MagBar (V9 Native Gray Protrusions + HoldCharge)")
    return mat


def build_accents_material(mat_dest: str, name: str, is_mag_bar: bool) -> u.Material:
    """SM6 Opaque Electric-Cyan Accents (Magwell Diagonal Vents) with ChargeAlpha + SemiAutoReady + HoldCharge."""
    hlsl = """
    // Receiver Lower Magwell Diagonal Electric-Cyan Accent Vents!
    float chg   = saturate(ChargeAlpha);
    float semi  = saturate(SemiAutoReady);
    float surge = saturate(EnergySurge);
    float hold  = saturate(HoldCharge);
    float inner = smoothstep(0.04, 0.22, UV0.x) * smoothstep(0.96, 0.78, UV0.x)
                * smoothstep(0.06, 0.24, UV0.y) * smoothstep(0.94, 0.76, UV0.y);
    float pulse = 0.84 + 0.16 * sin(Time * (5.0 + chg * 8.5 + semi * 4.0 + hold * 26.0) + UV1.x * 6.0);
    float holdCrit = smoothstep(0.75, 1.0, hold);
    float holdHarm = 1.0 + holdCrit * (0.24 + 0.26 * sin(Time * 42.0));
    float3 colHi = lerp(float3(0.36, 0.94, 1.00), float3(0.88, 0.99, 1.00), saturate(chg * 0.70 + semi * 0.22 + hold * 0.85));
    float3 col = lerp(float3(0.02, 0.52, 0.98), colHi, inner);
    float brMul = (1.0 + pow(chg, 0.85) * 1.90) * (1.0 + semi * 0.26) * (1.0 + pow(hold, 0.85) * 2.35) * holdHarm * (1.0 + surge * 1.25);
    EmissiveOut = col * (2.0 + 4.6 * inner) * pulse * brMul * EyeInv;
    return float3(0.03, 0.32, 0.62);
    """
    mat = get_or_create_mat(mat_dest, name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", not is_mag_bar)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -880, -180)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -880, -100)
    uv1.set_editor_property("coordinate_index", 1)
    t_n = L.create_material_expression(mat, u.MaterialExpressionTime, -880, -20)
    p_surge = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -880, 60)
    p_surge.set_editor_property("parameter_name", "EnergySurge")
    p_surge.set_editor_property("default_value", 0.0)
    p_chg = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -880, 140)
    p_chg.set_editor_property("parameter_name", "ChargeAlpha")
    p_chg.set_editor_property("default_value", 0.0)
    p_semi = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -880, 220)
    p_semi.set_editor_property("parameter_name", "SemiAutoReady")
    p_semi.set_editor_property("default_value", 0.0)
    p_hold = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -880, 300)
    p_hold.set_editor_property("parameter_name", "HoldCharge")
    p_hold.set_editor_property("default_value", 0.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1060, 380)
    n_ec = L.create_material_expression(mat, u.MaterialExpressionClamp, -880, 380)
    n_ec.set_editor_property("min_default", 0.45)
    n_ec.set_editor_property("max_default", 2.20)
    wire(n_eye, "", n_ec, "")

    cust = L.create_material_expression(mat, u.MaterialExpressionCustom, -360, -20)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)
    cust.set_editor_property("inputs", [
        make_custom_input("UV0"), make_custom_input("UV1"), make_custom_input("Time"),
        make_custom_input("EnergySurge"), make_custom_input("ChargeAlpha"),
        make_custom_input("SemiAutoReady"), make_custom_input("HoldCharge"), make_custom_input("EyeInv"),
    ])
    cust.set_editor_property("additional_outputs", [
        make_custom_output("EmissiveOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
    ])

    wire(uv0, "", cust, "UV0")
    wire(uv1, "", cust, "UV1")
    wire(t_n, "", cust, "Time")
    wire(p_surge, "", cust, "EnergySurge")
    wire(p_chg, "", cust, "ChargeAlpha")
    wire(p_semi, "", cust, "SemiAutoReady")
    wire(p_hold, "", cust, "HoldCharge")
    wire(n_ec, "", cust, "EyeInv")

    c_r = L.create_material_expression(mat, u.MaterialExpressionConstant, -360, 190)
    c_r.set_editor_property("r", 0.14)
    L.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(cust, "EmissiveOut", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(c_r,  "",            u.MaterialProperty.MP_ROUGHNESS)

    L.recompile_material(mat)
    persist(mat)
    u.log(f"BUILT_MAT: {name} (V9 ChargeAlpha + SemiAutoReady + HoldCharge)")
    return mat


def build_discharge_burst_material(mat_dest: str) -> u.Material:
    """V9 Dedicated SM6 Additive Unlit 3-Zone Muzzle Discharge Explosion Shader (`M_M4Energy_DischargeBurst`):
    - Zone 0 (UV1.x < 0.30): Twin expanding electromagnetic shockwave rings sweeping radially outward!
    - Zone 1 (0.30..0.70):   4-fin axial railgun plasma lance + 8-point muzzle diffraction star bloom!
    - Zone 2 (>= 0.70):      8 radial branching 3D high-voltage discharge lightning arcs!
    Driven by scalar `BurstProgress` (0..1 over ~0.24s), `ChargeScale` (0..1), and `AdsDim` (0.38..1.0).
    """
    hlsl = """
    float zone  = UV1.x;
    float sub   = UV1.y;
    float prog  = saturate(BurstProgress);
    float csc   = saturate(ChargeScale);
    float ads   = clamp(AdsDim, 0.32, 1.25);

    float3 deepCol  = float3(0.015, 0.38, 1.00);
    float3 cyanCol  = float3(0.080, 0.86, 1.00);
    float3 whiteCol = float3(0.92,  0.99, 1.00);

    float boost = 1.0 + csc * 0.75;
    float mask  = 0.0;
    float core  = 0.0;
    float inten = 1.0;

    if (zone < 0.30)
    {
        // Zone 0: Twin Expanding Electromagnetic Shockwave Rings!
        float delay = sub > 0.5 ? 0.09 : 0.0;
        float rp    = saturate((prog - delay) / max(0.01, 1.0 - delay));
        float rFront = pow(rp, 0.56);
        float dRing  = abs(UV0.y - rFront);
        float ang    = UV0.x * 6.2831853;
        float harm   = 0.82 + 0.18 * sin(ang * 12.0 - Time * 28.0 + sub * 11.0);
        float ridge  = exp(-pow(dRing * lerp(10.5, 6.0, rp), 2.0));
        float halo   = exp(-pow(dRing * 3.4, 2.0)) * 0.55;
        float edgeFade = smoothstep(0.0, 0.08, UV0.y) * smoothstep(1.0, 0.82, UV0.y);
        float life   = smoothstep(0.0, 0.05, rp) * pow(saturate(1.0 - rp), 1.35);
        core  = ridge * edgeFade * life;
        mask  = saturate((ridge + halo) * harm) * edgeFade * life;
        inten = 11.5 * boost;
    }
    else if (zone < 0.70)
    {
        if (sub > 0.85)
        {
            // Muzzle Crown 8-Point Diffraction Star-Bloom!
            float2 d = (UV0 - 0.5) * 2.0;
            float r = length(d);
            float a = atan2(d.y, d.x);
            float spikes = pow(abs(cos(a * 4.0)), 6.0) * 0.75 + pow(abs(cos(a * 2.0)), 12.0) * 0.65;
            float life = smoothstep(0.0, 0.03, prog) * pow(saturate(1.0 - prog * 1.45), 1.55);
            float radExp = lerp(0.55, 1.15, pow(prog, 0.45));
            float rn = r / max(0.05, radExp);
            float cDisk = exp(-rn * rn * 7.5);
            float star  = exp(-rn * 3.2) * (0.45 + spikes);
            core = cDisk * life;
            mask = saturate((cDisk * 1.35 + star) * smoothstep(1.0, 0.75, r)) * life;
            inten = 15.0 * boost;
        }
        else
        {
            // 4-Fin Crossed Axial Railgun Plasma Lance!
            float along = UV0.x;
            float lat   = abs(UV0.y - 0.5) * 2.0;
            float life  = smoothstep(0.0, 0.03, prog) * pow(saturate(1.0 - prog), 1.25);
            float tipReach = smoothstep(0.0, 0.14, prog);
            float reachMask = smoothstep(min(1.0, tipReach * 1.15 + 0.25), max(0.0, tipReach - 0.12), along);
            float shear = 0.72 + 0.28 * sin(along * 24.0 - Time * 55.0 + sub * 17.0);
            float cBeam = exp(-pow(lat * lerp(5.2, 2.8, prog), 2.0));
            float gBeam = exp(-pow(lat * 2.1, 2.0)) * 0.65;
            float axialFade = smoothstep(0.0, 0.08, along) * smoothstep(1.0, 0.72, along);
            core = cBeam * axialFade * life * reachMask;
            mask = saturate((cBeam * 1.25 + gBeam) * shear) * axialFade * life * reachMask;
            inten = 13.5 * boost;
        }
    }
    else
    {
        // Zone 2: 8 Radial Branching 3D High-Voltage Discharge Lightning Arcs!
        float endFade = smoothstep(0.0, 0.08, UV0.x) * smoothstep(1.0, 0.85, UV0.x);
        float k1 = sin(UV0.x * 27.0 - Time * 48.0 + sub * 53.0);
        float k2 = cos(UV0.x * 59.0 + Time * 64.0 + sub * 29.0);
        float ctr = 0.5 + 0.24 * (k1 * 0.65 + k2 * 0.35) * endFade;
        float dArc = abs(UV0.y - ctr);
        float life = smoothstep(0.0, 0.04, prog) * pow(saturate(1.0 - prog * 1.08), 1.20);
        float bolt = exp(-pow(dArc * 8.0, 2.0)) * endFade;
        float glow = exp(-pow(dArc * 2.8, 2.0)) * endFade * 0.65;
        float crackle = 0.68 + 0.32 * sin(UV0.x * 19.0 - prog * 22.0 + sub * 37.0);
        core = bolt * life;
        mask = saturate((bolt * 1.45 + glow) * crackle) * life;
        inten = 12.0 * boost;
    }

    float3 col = lerp(deepCol, cyanCol, saturate(mask * 1.15));
    col = lerp(col, whiteCol, saturate(core * 0.92));
    OpacityOut = saturate(mask * ads);
    return col * mask * inten * ads * EyeInv;
    """
    mat = get_or_create_mat(mat_dest, "M_M4Energy_DischargeBurst")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", False)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -200)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -120)
    uv1.set_editor_property("coordinate_index", 1)
    t_n = L.create_material_expression(mat, u.MaterialExpressionTime, -920, -40)
    p_prog = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 40)
    p_prog.set_editor_property("parameter_name", "BurstProgress")
    p_prog.set_editor_property("default_value", 0.25)
    p_csc = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 120)
    p_csc.set_editor_property("parameter_name", "ChargeScale")
    p_csc.set_editor_property("default_value", 1.0)
    p_ads = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 200)
    p_ads.set_editor_property("parameter_name", "AdsDim")
    p_ads.set_editor_property("default_value", 1.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 280)
    n_ec = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 280)
    n_ec.set_editor_property("min_default", 0.45)
    n_ec.set_editor_property("max_default", 2.00)
    wire(n_eye, "", n_ec, "")

    cust = L.create_material_expression(mat, u.MaterialExpressionCustom, -360, -20)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)
    cust.set_editor_property("inputs", [
        make_custom_input("UV0"), make_custom_input("UV1"), make_custom_input("Time"),
        make_custom_input("BurstProgress"), make_custom_input("ChargeScale"),
        make_custom_input("AdsDim"), make_custom_input("EyeInv"),
    ])
    cust.set_editor_property("additional_outputs", [
        make_custom_output("OpacityOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])

    wire(uv0,    "", cust, "UV0")
    wire(uv1,    "", cust, "UV1")
    wire(t_n,    "", cust, "Time")
    wire(p_prog, "", cust, "BurstProgress")
    wire(p_csc,  "", cust, "ChargeScale")
    wire(p_ads,  "", cust, "AdsDim")
    wire(n_ec,   "", cust, "EyeInv")

    L.connect_material_property(cust, "return",     u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(cust, "OpacityOut", u.MaterialProperty.MP_OPACITY)

    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_MAT: M_M4Energy_DischargeBurst (V9 3-Zone Shockwave + Lance + Lightning)")
    return mat


def build_railgun_trail_material(mat_dest: str) -> u.Material:
    """V10.2 AAA 5-Layer Lingering 2.0s Electromagnetic Railgun Trajectory Residue Shader (`M_M4Energy_RailTrail`):
    Uses `worldX = UV0.x * TrailLengthM` so helices, supersonic Mach-diamond shock rings, razor-thin jagged Tesla
    arcs, domain-warped ionized plasma smoke, and cellular velocity-streaked pinpoint embers keep 100% constant
    physical scale from 1m to 200m!
      - 0.00..0.16s: Hyper-velocity incandescent white-cyan railgun spear blast + supersonic Mach shockwaves
      - 0.16..2.00s: Sleek AAA 5-layer lingering electromagnetic wake (razor core thread, silk double-helix plasma
                     flux ribbons, crisp Mach-diamond shock rings, jagged hairline static arcs, wispy ionized vapor
                     & pinpoint velocity-streaked sparks)
      - 2.00..2.50s: Organic multi-octave noise-dissolve breaking into shimmering drifting cyan-white micro-embers!
    """
    hlsl = """
    float zone  = UV1.x;
    float sub   = UV1.y;
    float age   = max(0.0, TrailAge);
    float lenM  = max(0.4, TrailLengthM);
    float csc   = saturate(ChargeScale);
    float ads   = clamp(AdsDim, 0.45, 1.25);
    float fres  = saturate(FresIn);
    float centerSoft = saturate(1.0 - fres);

    float worldX = UV0.x * lenM;
    float theta  = UV0.y * 6.2831853;

    // 3-Stage Temporal Choreography: Supersonic Blast (0..0.16s) -> 2.0s Ionized Residue -> Organic Dissolve (2.0..2.50s)
    float birth     = smoothstep(0.0, 0.016, age);
    float blast     = exp(-age * 11.5) * birth;
    float earlyArc  = exp(-age * 2.40) * birth;
    float holdEnv   = birth * (1.0 - smoothstep(1.92, 2.48, age));
    float coolT     = saturate(age / 2.0);
    float fadePhase = saturate((age - 1.78) / 0.72);

    // Distance-aware endpoint softeners (zero camera near-clipping + intense impact corona bloom)
    float nearCore  = smoothstep(0.0, 0.05, worldX);
    float nearOuter = smoothstep(0.08, 0.42, worldX);
    float endFade   = smoothstep(0.0, 0.12, max(0.0, lenM - worldX));
    float impactHot = exp(-pow(max(0.0, lenM - worldX) * 3.4, 2.0)) * (blast * 1.65 + holdEnv * 0.42);

    // Multi-octave organic FBM dissolve field (breaks filaments cleanly into glowing embers during 1.8..2.5s)
    float d1 = 0.5 + 0.5 * sin(worldX * 6.7 + theta * 2.0 - Time * 1.9 + sin(worldX * 2.3 + theta));
    float d2 = 0.5 + 0.5 * cos(worldX * 16.3 - theta * 3.0 + Time * 2.7 + sub * 11.0);
    float d3 = 0.5 + 0.5 * sin(worldX * 37.0 + theta * 5.0 - Time * 3.8);
    float dissNoise = d1 * 0.50 + d2 * 0.32 + d3 * 0.18;
    float dissolve  = smoothstep(fadePhase * 0.94 - 0.10, fadePhase * 0.94 + 0.16, dissNoise);

    // Refined AAA Railgun Palette: Incandescent White-Cyan -> Laser Electric Cyan -> Deep Ion Sapphire
    float3 deepIon  = lerp(float3(0.006, 0.22, 1.00), float3(0.004, 0.14, 0.88), coolT * 0.72);
    float3 elecCyan = lerp(float3(0.045, 0.82, 1.00), float3(0.018, 0.56, 1.00), coolT * 0.68);
    float3 whiteHot = lerp(float3(0.95,  0.99, 1.00), float3(0.55,  0.92, 1.00), coolT * 0.70);

    float boost = 1.0 + csc * 0.45;
    float mask  = 0.0;
    float core  = 0.0;
    float inten = 1.0;

    if (zone < 0.20)
    {
        // Zone 0: Laser-Tight Central Plasma Filament (zero hard cylinder edge even at 1m macro!)
        float tight = lerp(2.8, 5.4, coolT);
        float radProf = (sub < 0.35)
            ? pow(centerSoft, lerp(3.2, 4.8, coolT))
            : exp(-pow(abs(UV0.y - 0.5) * 2.0 * tight, 2.0));
        // Subtle supersonic pressure ripple along core
        float ripple = 0.78 + 0.22 * sin(worldX * 7.5 - Time * (14.0 * exp(-age * 0.6) + 3.2) + sin(worldX * 2.9) * 1.2);
        float coreEnv = blast * 2.15 + holdEnv * lerp(0.82, 0.26, coolT) * dissolve;
        core  = radProf * (blast * 1.65 + holdEnv * 0.52 * dissolve) * nearCore * endFade;
        mask  = saturate(radProf * ripple * coreEnv + impactHot * radProf) * nearCore * endFade;
        inten = (12.5 * blast + 4.4) * boost;
    }
    else if (zone < 0.44)
    {
        // Zone 1: Sleek Silk-Thin Magnetic Flux Double-Helix (world-metric twist with subtle organic turbulence!)
        float spinSpd = 5.4 * exp(-age * 0.45) + 1.25;
        float warp = 0.28 * sin(worldX * 3.1 - Time * 2.2) + 0.14 * cos(worldX * 7.3 + Time * 1.6);
        float hPhase1 = theta - worldX * 3.6 + Time * spinSpd + warp;
        float hPhase2 = hPhase1 + 3.1415926;
        float expThin = lerp(20.0, 32.0, coolT);
        float r1 = pow(saturate(1.0 - abs(sin(hPhase1))), expThin);
        float r2 = pow(saturate(1.0 - abs(sin(hPhase2))), expThin);
        float halo = (pow(saturate(1.0 - abs(sin(hPhase1))), 5.5) + pow(saturate(1.0 - abs(sin(hPhase2))), 5.5)) * 0.11;
        float pulse = 0.74 + 0.26 * sin(worldX * 4.5 - Time * 8.0);
        float shellSoft = pow(centerSoft, 1.65);
        float env = (blast * 1.20 + holdEnv * lerp(0.95, 0.42, coolT) * dissolve);
        core = saturate(r1 + r2) * shellSoft * env * nearOuter * endFade;
        mask = saturate((r1 + r2 + halo) * pulse) * shellSoft * env * nearOuter * endFade;
        inten = (6.2 * blast + 4.2) * boost;
    }
    else if (zone < 0.66)
    {
        // Zone 2: Razor-Crisp Supersonic Mach-Diamond Hollow Shock Rings + Delicate Counter-Helix Containment!
        float spinSpd = 2.2 * exp(-age * 0.35) + 0.55;
        float hOut = abs(sin(theta * 1.5 + worldX * 1.85 - Time * spinSpd));
        float rib  = pow(saturate(1.0 - hOut), lerp(22.0, 34.0, coolT)) * 0.55 * pow(centerSoft, 1.85);
        // Razor-thin luminous supersonic Mach shock rings spaced every ~1.35m (sharp ring disk, ZERO fuzzy sphere blob!)
        float ringCoord = worldX * 2.30 - age * 0.50;
        float ringSharp = lerp(13.5, 22.0, coolT);
        float machMain  = exp(-pow(sin(ringCoord) * ringSharp, 2.0));
        float machEcho  = exp(-pow(sin(ringCoord - 0.15) * (ringSharp * 1.35), 2.0)) * 0.42;
        float machRim   = 0.38 + 0.62 * pow(fres, 0.90); // hollow glowing shock ring rim!
        float ringShimmer = 0.80 + 0.20 * sin(theta * 8.0 + Time * 7.0);
        float ringSoft  = smoothstep(0.0, 0.18, centerSoft);
        float env = (blast * 1.45 + holdEnv * lerp(0.85, 0.30, coolT) * dissolve);
        float machVis = (machMain * 1.20 + machEcho) * machRim * ringShimmer * ringSoft;
        core = (machMain * 1.05 * machRim * ringSoft + rib * 0.50) * env * nearOuter * endFade;
        mask = saturate(machVis + rib) * env * nearOuter * endFade;
        inten = (6.8 * blast + 4.0) * boost;
    }
    else if (zone < 0.85)
    {
        // Zone 3: Razor-Thin Jagged High-Voltage Tesla Filaments (piecewise-hash jagged lightning, ZERO cartoon zigzags!)
        // Quantized time flicker for authentic electrical snapping (18Hz early -> 9Hz late crackle)
        float tStep = floor(Time * lerp(18.0, 9.0, coolT) + sub * 13.0);
        float xSeg  = worldX * 6.5;
        float i0    = floor(xSeg);
        float f0    = frac(xSeg);
        // Piecewise linear hash-interpolated lightning vertices (true sharp electrical bends!)
        float hA = frac(sin(i0 * 127.1 + tStep * 31.7 + sub * 91.3) * 43758.5453) * 2.0 - 1.0;
        float hB = frac(sin((i0 + 1.0) * 127.1 + tStep * 31.7 + sub * 91.3) * 43758.5453) * 2.0 - 1.0;
        float jag1 = lerp(hA, hB, f0);

        float xSeg2 = worldX * 17.0;
        float j0    = floor(xSeg2);
        float jf    = frac(xSeg2);
        float hC = frac(sin(j0 * 269.5 + tStep * 57.3 + sub * 43.1) * 43758.5453) * 2.0 - 1.0;
        float hD = frac(sin((j0 + 1.0) * 269.5 + tStep * 57.3 + sub * 43.1) * 43758.5453) * 2.0 - 1.0;
        float jag2 = lerp(hC, hD, jf);

        float amp = lerp(0.16, 0.24, coolT);
        float path1 = 0.5 + amp * (jag1 * 0.72 + jag2 * 0.28);
        float path2 = 0.5 - amp * 0.78 * (jag2 * 0.65 - jag1 * 0.35);
        float d1 = abs(UV0.y - path1);
        float d2 = abs(UV0.y - path2);

        // Razor-thin hairline bolts (36..48 sharpness!) + subtle tight electric corona
        float sharp = lerp(34.0, 48.0, coolT);
        float b1 = exp(-pow(d1 * sharp, 2.0));
        float b2 = exp(-pow(d2 * (sharp * 1.25), 2.0)) * 0.58;
        float corona = (exp(-pow(d1 * 11.0, 2.0)) + exp(-pow(d2 * 13.0, 2.0)) * 0.45) * 0.20;

        // Intermittent crackling arc bursts along the wake (dense at fire, sporadic crackles across 0.4..2.0s)
        float segRand = frac(sin(floor(worldX * 1.6) * 73.1 + tStep * 19.3 + sub * 37.0) * 43758.5453);
        float staticGate = smoothstep(lerp(0.18, 0.58, coolT), lerp(0.42, 0.82, coolT), segRand);
        float arcGate = lerp(1.0, staticGate, smoothstep(0.12, 0.55, age));

        // Grazing-angle fade prevents star-spike silhouette when looking straight down the barrel (1P)!
        float finAngleFade = pow(centerSoft, 1.45);
        float edgeMask = smoothstep(0.0, 0.16, UV0.y) * smoothstep(1.0, 0.84, UV0.y);
        float env = (earlyArc * 1.35 + holdEnv * 0.82 * dissolve) * arcGate * finAngleFade;
        core = saturate(b1 + b2) * edgeMask * env * nearOuter * endFade;
        mask = saturate((b1 * 1.45 + b2 + corona) * edgeMask) * env * nearOuter * endFade;
        inten = (7.5 * blast + 5.2) * boost;
    }
    else
    {
        // Zone 4: Domain-Warped Wispy Ionized Plasma Smoke + Cellular Velocity-Streaked Pinpoint Micro-Sparks!
        float driftX = worldX - age * 0.45;
        // Domain-warped turbulent ionized mist wisps (smooth volumetric trail haze)
        float warp1 = sin(driftX * 2.1 + theta * 2.0 - Time * 1.2) * 0.85;
        float warp2 = cos(driftX * 4.3 - theta * 3.0 + Time * 1.5) * 0.55;
        float w1 = 0.5 + 0.5 * sin(driftX * 3.4 + warp1 + theta * 1.0 - Time * 1.4);
        float w2 = 0.5 + 0.5 * cos(driftX * 8.2 + warp2 - theta * 2.0 + Time * 2.1);
        float w3 = 0.5 + 0.5 * sin(driftX * 15.5 - warp1 + theta * 4.0 - Time * 2.6);
        float vapor = pow(saturate(w1 * 0.52 + w2 * 0.33 + w3 * 0.15), 1.95);

        // True cellular hash pinpoint micro-sparks (2 jittered layers, velocity-streaked along worldX -> ZERO polka dots!)
        float2 gA = float2(driftX * 2.8, UV0.y * 10.0);
        float2 idA = floor(gA);
        float2 fvA = frac(gA) - 0.5;
        float rA1 = frac(sin(dot(idA, float2(127.1, 311.7))) * 43758.5453);
        float rA2 = frac(sin(dot(idA, float2(269.5, 183.3))) * 43758.5453);
        float2 offA = (float2(rA1, rA2) - 0.5) * 0.68;
        float2 dA = (fvA - offA) * float2(0.55, 2.40); // sleek longitudinal spark streak!
        float twkA = 0.55 + 0.45 * sin(Time * (7.0 + rA1 * 11.0) + rA2 * 25.0);
        float spkA = exp(-dot(dA, dA) * 165.0) * step(0.52, rA1) * twkA;

        float2 gB = float2((driftX + 0.37) * 5.2, UV0.y * 16.0);
        float2 idB = floor(gB);
        float2 fvB = frac(gB) - 0.5;
        float rB1 = frac(sin(dot(idB, float2(419.2, 371.9))) * 43758.5453);
        float rB2 = frac(sin(dot(idB, float2(113.5, 271.9))) * 43758.5453);
        float2 offB = (float2(rB1, rB2) - 0.5) * 0.72;
        float2 dB = (fvB - offB) * float2(0.75, 2.20);
        float twkB = 0.45 + 0.55 * sin(Time * (9.0 + rB2 * 14.0) + rB1 * 31.0);
        float spkB = exp(-dot(dB, dB) * 210.0) * step(0.60, rB2) * twkB;

        float sparks = (spkA * 1.50 + spkB * 1.20) * (1.0 - fadePhase * 0.60);
        float volSoft = pow(centerSoft, 2.85);
        float vaporEnv = (blast * 0.75 + holdEnv * lerp(0.72, 0.32, coolT) * dissolve);
        core = sparks * volSoft * holdEnv * nearOuter * endFade;
        mask = saturate(vapor * 0.62 * vaporEnv + sparks * holdEnv) * volSoft * nearOuter * endFade;
        inten = 3.5 * boost;
    }

    float3 col = lerp(deepIon, elecCyan, saturate(mask * 1.12));
    col = lerp(col, whiteHot, saturate(core * 0.90 + blast * 0.28));
    OpacityOut = saturate(mask * ads);
    return col * mask * inten * ads * EyeInv;
    """
    mat = get_or_create_mat(mat_dest, "M_M4Energy_RailTrail")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", False)
    mat.set_editor_property("used_with_static_lighting", False)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -240)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -940, -160)
    uv1.set_editor_property("coordinate_index", 1)
    t_n = L.create_material_expression(mat, u.MaterialExpressionTime, -940, -80)
    fres = L.create_material_expression(mat, u.MaterialExpressionFresnel, -940, 0)
    fres.set_editor_property("exponent", 1.6)
    fres.set_editor_property("base_reflect_fraction", 0.0)

    p_age = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 90)
    p_age.set_editor_property("parameter_name", "TrailAge")
    p_age.set_editor_property("default_value", 0.35)
    p_len = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 170)
    p_len.set_editor_property("parameter_name", "TrailLengthM")
    p_len.set_editor_property("default_value", 12.0)
    p_csc = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 250)
    p_csc.set_editor_property("parameter_name", "ChargeScale")
    p_csc.set_editor_property("default_value", 1.0)
    p_ads = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -940, 330)
    p_ads.set_editor_property("parameter_name", "AdsDim")
    p_ads.set_editor_property("default_value", 1.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1120, 410)
    n_ec = L.create_material_expression(mat, u.MaterialExpressionClamp, -940, 410)
    n_ec.set_editor_property("min_default", 0.45)
    n_ec.set_editor_property("max_default", 2.00)
    wire(n_eye, "", n_ec, "")

    cust = L.create_material_expression(mat, u.MaterialExpressionCustom, -360, -20)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)
    cust.set_editor_property("inputs", [
        make_custom_input("UV0"), make_custom_input("UV1"), make_custom_input("Time"),
        make_custom_input("FresIn"), make_custom_input("TrailAge"), make_custom_input("TrailLengthM"),
        make_custom_input("ChargeScale"), make_custom_input("AdsDim"), make_custom_input("EyeInv"),
    ])
    cust.set_editor_property("additional_outputs", [
        make_custom_output("OpacityOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])

    wire(uv0,   "", cust, "UV0")
    wire(uv1,   "", cust, "UV1")
    wire(t_n,   "", cust, "Time")
    wire(fres,  "", cust, "FresIn")
    wire(p_age, "", cust, "TrailAge")
    wire(p_len, "", cust, "TrailLengthM")
    wire(p_csc, "", cust, "ChargeScale")
    wire(p_ads, "", cust, "AdsDim")
    wire(n_ec,  "", cust, "EyeInv")

    L.connect_material_property(cust, "return",     u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(cust, "OpacityOut", u.MaterialProperty.MP_OPACITY)

    L.recompile_material(mat)
    persist(mat)
    u.log("BUILT_MAT: M_M4Energy_RailTrail (V10 AAA 5-Layer 2.0s Lingering Electromagnetic Trajectory)")
    return mat


def append_bin_to_dm(dm, bin_path: Path, slot_idx: int, bone_weights_map=None, per_tri_mat=False, mat_id_remap=None):
    raw = bin_path.read_bytes()
    nl = raw.index(b"\n")
    head = json.loads(raw[:nl].decode("utf-8"))
    nv = int(head["vertices"])
    nt = int(head["triangles"])
    nuv = int(head.get("uv_sets", 1))
    has_per_tri_mat = bool(per_tri_mat or head.get("per_tri_mat", False))
    mv = memoryview(raw)[nl + 1:]
    off = 0

    def take(tp, count):
        nonlocal off
        a = array.array(tp)
        nb = count * a.itemsize
        a.frombytes(mv[off:off + nb])
        off += nb
        return a

    pos = take("f", nv * 3)
    tri = take("i", nt * 3)
    nrm = take("f", nt * 9)
    uvs = [take("f", nt * 6) for _ in range(nuv)]
    mat_ids = take("i", nt) if has_per_tri_mat else None

    # V6 Wedge-Split Vertex Construction:
    # Split vertices cleanly along UV seams & hard bevel creases (unique `(vi, nrm, uv0, uv1)` wedge)
    # while keeping smooth interior vertices welded -> 100% bit-exact split normals, ZERO cross-seam normal clobber!
    wedge_map = {}
    pos_list = []
    used_dir = set()
    tri_list = []
    split_tris = 0
    uv0_arr = uvs[0]
    uv1_arr = uvs[1] if nuv > 1 else None
    for ti in range(nt):
        oa, ob, oc = tri[ti * 3], tri[ti * 3 + 1], tri[ti * 3 + 2]
        if oa == ob or ob == oc or oc == oa:
            continue
        b9 = ti * 9
        b6 = ti * 6
        w_tri = []
        for ci, vi in enumerate((oa, ob, oc)):
            nx, ny, nz = nrm[b9 + ci * 3], nrm[b9 + ci * 3 + 1], nrm[b9 + ci * 3 + 2]
            u0, v0 = uv0_arr[b6 + ci * 2], uv0_arr[b6 + ci * 2 + 1]
            if uv1_arr is not None:
                u1, v1 = uv1_arr[b6 + ci * 2], uv1_arr[b6 + ci * 2 + 1]
                key = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5), round(u1, 5), round(v1, 5))
            else:
                key = (vi, round(nx, 4), round(ny, 4), round(nz, 4), round(u0, 5), round(v0, 5))
            wi = wedge_map.get(key)
            if wi is None:
                wi = len(pos_list)
                wedge_map[key] = wi
                pos_list.append((pos[vi * 3], pos[vi * 3 + 1], pos[vi * 3 + 2]))
            w_tri.append(wi)
        a, b, c = w_tri[0], w_tri[1], w_tri[2]
        if a == b or b == c or c == a:
            continue
        if (a, b) in used_dir or (b, c) in used_dir or (c, a) in used_dir:
            na = len(pos_list); pos_list.append(pos_list[a])
            nb = len(pos_list); pos_list.append(pos_list[b])
            nc = len(pos_list); pos_list.append(pos_list[c])
            a, b, c = na, nb, nc
            split_tris += 1
        used_dir.add((a, b)); used_dir.add((b, c)); used_dir.add((c, a))
        tri_list.append((a, b, c, ti))
    u.log(f"WEDGE_SPLIT_LOAD: {bin_path.name} src_verts={nv} -> wedges={len(pos_list)} tris={len(tri_list)} manifold_splits={split_tris}")

    verts_in = LU.convert_array_to_vector_list([u.Vector(p[0], p[1], p[2]) for p in pos_list])
    v_ids = ids(ED.add_vertices_to_mesh, dm, verts_in, True)

    bname = head.get("bone")
    if bname and bone_weights_map is not None:
        bw_list = bone_weights_map[bname]
        for vid in v_ids:
            BW.set_vertex_bone_weights(dm, vid, bw_list)

    tris_in = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[a], v_ids[b], v_ids[c]) for (a, b, c, _) in tri_list
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris_in, 0, True)
    if len(t_ids) != len(tri_list) or any(t < 0 for t in t_ids):
        raise RuntimeError(f"Append triangles failed on {bin_path.name}")

    for tid, (_, _, _, orig_i) in zip(t_ids, tri_list):
        if mat_ids is not None:
            raw_mid = int(mat_ids[orig_i])
            mid = int(mat_id_remap[raw_mid]) if mat_id_remap is not None else raw_mid
        else:
            mid = int(slot_idx)
        MATS.set_triangle_material_id(dm, tid, mid, True)
        b9 = orig_i * 9
        gn = u.GeometryScriptTriangle()
        gn.vector0 = u.Vector(nrm[b9], nrm[b9 + 1], nrm[b9 + 2])
        gn.vector1 = u.Vector(nrm[b9 + 3], nrm[b9 + 4], nrm[b9 + 5])
        gn.vector2 = u.Vector(nrm[b9 + 6], nrm[b9 + 7], nrm[b9 + 8])
        NRM.set_mesh_triangle_normals(dm, tid, gn, True)
        b6 = orig_i * 6
        for ch, ch_arr in enumerate(uvs):
            guv = u.GeometryScriptUVTriangle()
            guv.uv0 = u.Vector2D(ch_arr[b6], ch_arr[b6 + 1])
            guv.uv1 = u.Vector2D(ch_arr[b6 + 2], ch_arr[b6 + 3])
            guv.uv2 = u.Vector2D(ch_arr[b6 + 4], ch_arr[b6 + 5])
            UVS.set_mesh_triangle_u_vs(dm, ch, tid, guv, True)
    return len(tri_list)


def append_micro_placeholder(dm, center: u.Vector, radius: float, slot_idx: int, bw_list):
    """Add tiny concealed internal quad assigned to slot_idx so every M4 slot 0..7 stays populated with 0 empty-section warnings."""
    pts = [
        u.Vector(center.x - radius, center.y - radius, center.z),
        u.Vector(center.x + radius, center.y - radius, center.z),
        u.Vector(center.x + radius, center.y + radius, center.z),
        u.Vector(center.x - radius, center.y + radius, center.z),
    ]
    v_ids = ids(ED.add_vertices_to_mesh, dm, LU.convert_array_to_vector_list(pts), True)
    for vid in v_ids:
        BW.set_vertex_bone_weights(dm, vid, bw_list)
    tris = LU.convert_array_to_triangle_list([
        u.IntVector(v_ids[0], v_ids[1], v_ids[2]),
        u.IntVector(v_ids[0], v_ids[2], v_ids[3]),
    ])
    t_ids = ids(ED.add_triangles_to_mesh, dm, tris, 0, True)
    for tid in t_ids:
        MATS.set_triangle_material_id(dm, tid, int(slot_idx), True)
        guv = u.GeometryScriptUVTriangle()
        guv.uv0 = u.Vector2D(0.293, 0.027)
        guv.uv1 = u.Vector2D(0.295, 0.027)
        guv.uv2 = u.Vector2D(0.295, 0.029)
        UVS.set_mesh_triangle_u_vs(dm, 0, tid, guv, True)
        UVS.set_mesh_triangle_u_vs(dm, 1, tid, guv, True)


def ensure_energy_lod_settings() -> u.SkeletalMeshLODSettings:
    """V6 Dedicated Safe Far-Distance LOD Policy (`DA_M4Energy_LODSettings`):
    - LOD0 (100% native Meshy): ScreenSize 1.0 -> ALWAYS active in 1P Viewmodel, Gunsmith & close-mid 3P (<7.4m)!
    - LOD1 (55%): ScreenSize 0.18, lock_edges=True, recalc_normals=False (only kicks in far away in 3P!)
    - LOD2 (28%): ScreenSize 0.08, lock_edges=True, recalc_normals=False
    - LOD3 (12%): ScreenSize 0.03, lock_edges=True, recalc_normals=False
    """
    policy_path = f"{ENERGY_GAME}/DA_M4Energy_LODSettings"
    if E.does_asset_exist(policy_path):
        policy = u.load_asset(policy_path)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset("DA_M4Energy_LODSettings", ENERGY_GAME, u.SkeletalMeshLODSettings, factory)
    levels = []
    lod_specs = (
        (1.00, 1.00, 0.00),
        (0.18, 0.55, 0.00),
        (0.08, 0.28, 0.25),
        (0.03, 0.12, 0.50),
    )
    for lod_i, (screen, tri_pct, max_dev) in enumerate(lod_specs):
        grp = u.SkeletalMeshLODGroupSettings()
        rs = grp.get_editor_property("reduction_settings")
        for field, val in (
            ("base_lod", 0),
            ("num_of_triangles_percentage", float(tri_pct)),
            ("num_of_vert_percentage", 1.0),
            ("max_deviation_percentage", float(max_dev)),
            ("max_bones_per_vertex", 8),
            ("enforce_bone_boundaries", True),
            ("merge_coincident_vert_bones", False),
            ("welding_threshold", 0.0),
            ("recalc_normals", False),
            ("lock_edges", True),
        ):
            try:
                rs.set_editor_property(field, val)
            except Exception as ex:
                u.log_warning(f"LODSettings field {field} note: {ex}")
        grp.set_editor_property("screen_size", u.PerPlatformFloat(default=float(screen)))
        grp.set_editor_property("reduction_settings", rs)
        levels.append(grp)
    policy.set_editor_property("lod_groups", levels)
    persist(policy)
    u.log("SAVED_LOD_POLICY: DA_M4Energy_LODSettings screens=[1.0, 0.18, 0.08, 0.03] tris=[1.0, 0.55, 0.28, 0.12] lock_edges=True")
    return policy


def build_sk_m4_energy(mats: dict, manifest: dict):
    """Build 11-slot SK_M4_EnergyAccelerator_HK416 preserving M4 slots 0..7 contract + 8..10 Energy VFX!
    Note: Factory slot 0 (Flash_Hider_001) is recessed inside the front copper bore throat so the iconic open
    3-ring accelerator muzzle shines cleanly without a protruding AR birdcage, while Gunsmith muzzle mods still attach cleanly!"""
    src_sk = u.load_asset(SRC_SK)
    if not src_sk:
        raise RuntimeError(f"Failed to load source {SRC_SK}")
    if E.does_asset_exist(DST_SK):
        sk = u.load_asset(DST_SK)
    else:
        sk = A.duplicate_asset("SK_M4_EnergyAccelerator_HK416", ENERGY_GAME, src_sk)
    if not sk:
        raise RuntimeError(f"Failed to create {DST_SK}")

    dm = u.DynamicMesh()
    check_ok(
        AU.copy_mesh_from_skeletal_mesh(
            src_sk, dm,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        ),
        "Read factory SK_M4_FoldingSights_HK416 LOD0",
    )

    src_slots = [str(m.material_slot_name) for m in src_sk.materials]
    src_mats = [m.material_interface for m in src_sk.materials]
    expected_base = [
        "Flash_Hider_001",
        "Grip_Default_001",
        "Keymod_material_001",
        "Body_001",
        "Magazine_Light_001",
        "Classic_Stock_001",
        "MI_Manny_01",
        "MI_Manny_02",
    ]
    if src_slots[:8] != expected_base:
        raise RuntimeError(f"Unexpected M4 SRC_SK slot layout: {src_slots}")

    UVS.set_num_uv_sets(dm, 2)

    bi_ret = BW.get_all_bones_info(dm)
    bones_arr = bi_ret[1] if isinstance(bi_ret, tuple) else bi_ret
    bone_name_to_idx = {str(b.name): int(b.index) for b in bones_arr}
    bone_weights_map = {}
    for bn in ("WPN_root", "WPN_bolt", "WPN_ChargingHandle", "WPN_BoltCatch", "WPN_Trigger"):
        bw = u.GeometryScriptBoneWeight()
        bw.bone_index = bone_name_to_idx[bn]
        bw.weight = 1.0
        bone_weights_map[bn] = [bw]

    # Delete slots 0 (birdcage flash hider -> open 3-ring accelerator muzzle!), 2 (Keymod HG), 3 (Body);
    # preserve factory slots 1 (Grip), 4 (Mag), 5 (Stock), 6/7 (Manny arms) verbatim!
    replace_slot_indices = {0, 2, 3}
    all_tids = ids(Q.get_all_triangle_i_ds, dm)
    to_delete = []
    preserved_factory_tris = 0
    arm_tri_count = 0
    for tid in all_tids:
        ret = MATS.get_triangle_material_id(dm, tid)
        mid = int(ret[0]) if isinstance(ret, tuple) else int(ret)
        if mid in replace_slot_indices:
            to_delete.append(tid)
        elif mid in (6, 7):
            arm_tri_count += 1
        else:
            preserved_factory_tris += 1
    ED.delete_triangles_from_mesh(dm, LU.convert_array_to_index_list(to_delete), True)
    u.log(f"FACTORY_PRESERVED: kept_gun_tris={preserved_factory_tris} arm_tris={arm_tri_count} deleted_replaced={len(to_delete)}")

    # Tiny internal placeholders inside the receiver for slots 0 & 2 so UE never collapses slot indices 0..7!
    append_micro_placeholder(dm, u.Vector(5.0, -24.0, -4.0), 0.12, 0, bone_weights_map["WPN_root"])
    append_micro_placeholder(dm, u.Vector(5.0, -24.5, -4.0), 0.12, 2, bone_weights_map["WPN_root"])

    new_slot_names = [
        "Flash_Hider_001",
        "Grip_Default_001",
        "Keymod_material_001",
        "Body_001",
        "Magazine_Light_001",
        "Classic_Stock_001",
        "MI_Manny_01",
        "MI_Manny_02",
        "M_M4Energy_PlasmaCore",
        "M_M4Energy_ArcLightning",
        "M_M4Energy_Accents",
        "M_M4Energy_Hardware",
    ]
    new_materials = [
        mats["M_M4Energy_PBR"],          # 0 Flash_Hider_001 (recessed)
        src_mats[1],                     # 1 Factory Rear Grip
        mats["M_M4Energy_PBR"],          # 2 Keymod_material_001
        mats["M_M4Energy_PBR"],          # 3 Body_001 (Silver Vanguard Receiver + Collars + Handguard + 3-Ring Claw!)
        src_mats[4],                     # 4 Factory Magazine
        src_mats[5],                     # 5 Factory Classic Stock
        src_mats[6],                     # 6 Manny Arm 01
        src_mats[7],                     # 7 Manny Arm 02
        mats["M_M4Energy_PlasmaCore"],   # 8 Plasma Core Orb + Gyro Rings + Axial Beam
        mats["M_M4Energy_ArcLightning"], # 9 Additive 3D Plasma Lightning Arcs + Ring Halos + Muzzle Crescent
        mats["M_M4Energy_Accents"],      # 10 Magwell Diagonal Cyan Vents
        mats["M_M4Energy_Hardware"],     # 11 Clean Anodized Cut-Cap & Coupler Hardware (zero normal bleed!)
    ]

    added_tris = 0
    for part in manifest["body_parts"]:
        if part.get("per_tri_mat", False):
            remap = [new_slot_names.index(sn) for sn in part["slots"]]
            nt = append_bin_to_dm(dm, EXP_DIR / part["file"], remap[0], bone_weights_map, per_tri_mat=True, mat_id_remap=remap)
            u.log(f"APPENDED_M4ENERGY: {part['name']} -> slots{remap} {part['slots']} ({nt} tris)")
        else:
            sidx = new_slot_names.index(part["slot"])
            nt = append_bin_to_dm(dm, EXP_DIR / part["file"], sidx, bone_weights_map)
            u.log(f"APPENDED_M4ENERGY: {part['name']} -> slot[{sidx}] {part['slot']} ({nt} tris)")
        added_tris += nt

    old_lods = int(S.get_lod_count(sk))
    if old_lods > 1:
        S.remove_lods(sk, list(range(old_lods - 1, 0, -1)))

    b0 = S.get_lod_build_settings(sk, 0)
    b0.set_editor_property("use_full_precision_u_vs", True)
    b0.set_editor_property("use_high_precision_tangent_basis", True)
    b0.set_editor_property("recompute_normals", False)
    b0.set_editor_property("recompute_tangents", True)
    try:
        b0.set_editor_property("compute_weighted_normals", False)
        b0.set_editor_property("remove_degenerates", False)
    except Exception:
        pass
    S.set_lod_build_settings(sk, 0, b0)

    copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=new_materials,
        new_material_slot_names=new_slot_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
        use_original_vertex_order=True,
    )
    check_ok(
        AU.copy_mesh_to_skeletal_mesh(dm, sk, copy_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)),
        "Write SK_M4_EnergyAccelerator_HK416 LOD0",
    )

    lod_policy = ensure_energy_lod_settings()
    sk.set_editor_property("lod_settings", lod_policy)
    if not S.regenerate_lod(sk, 4, True, False):
        raise RuntimeError("regenerate_lod(4) failed on SK_M4_EnergyAccelerator_HK416")
    # Ensure LOD0..LOD3 build settings keep high-precision normals/UVs & NEVER recompute normals!
    for li in range(int(S.get_lod_count(sk))):
        try:
            bli = S.get_lod_build_settings(sk, li)
            bli.set_editor_property("use_full_precision_u_vs", True)
            bli.set_editor_property("use_high_precision_tangent_basis", True)
            bli.set_editor_property("recompute_normals", False)
            bli.set_editor_property("recompute_tangents", True)
            bli.set_editor_property("remove_degenerates", False)
            S.set_lod_build_settings(sk, li, bli)
        except Exception as ex:
            u.log_warning(f"SK LOD{li} build settings note: {ex}")

    E.set_metadata_tag(sk, "M4EnergyRev", REV_TAG)
    persist(sk)
    final_lods = int(S.get_lod_count(sk))
    u.log(f"SAVED_SK_M4_ENERGY: energy_tris={added_tris} factory_tris={preserved_factory_tris} arm_tris={arm_tri_count} slots={len(new_slot_names)} lods={final_lods}")
    return {
        "asset": DST_SK,
        "energy_tris": added_tris,
        "factory_gun_tris": preserved_factory_tris,
        "arm_tris": arm_tri_count,
        "slots": new_slot_names,
        "lods": final_lods,
    }


def build_attachment_sm(att_info: dict, mats: dict):
    """Build Non-Nanite, NoCollision StaticMesh directly from exact .bin via GeometryScript (0 FBX axis issues!)."""
    name = att_info["name"]
    dest_subdir = att_info.get("dest_subdir", "Attachments")
    dest_dir = f"{ENERGY_GAME}/{dest_subdir}"
    pkg = f"{dest_dir}/{name}"
    bin_path = ATT_DIR / att_info["file"]
    slot_names = list(att_info["slots"])
    slot_mats = [mats[sn] for sn in slot_names]

    dm = u.DynamicMesh()
    nuv = int(att_info.get("uv_sets", 2))
    UVS.set_num_uv_sets(dm, nuv)
    nt = append_bin_to_dm(dm, bin_path, 0, bone_weights_map=None, per_tri_mat=True)

    if E.does_asset_exist(pkg):
        sm = u.load_asset(pkg)
    else:
        src_cube = u.load_asset("/Engine/BasicShapes/Cube")
        if not src_cube:
            raise RuntimeError("Missing /Engine/BasicShapes/Cube template!")
        sm = A.duplicate_asset(name, dest_dir, src_cube)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed creating StaticMesh {pkg}")

    # V6: Preserve 16-bit high-precision custom split normals & full-precision UVs on LOD0!
    try:
        bs0 = SM_SUB.get_lod_build_settings(sm, 0)
        bs0.set_editor_property("recompute_normals", False)
        bs0.set_editor_property("recompute_tangents", True)
        bs0.set_editor_property("use_full_precision_u_vs", True)
        bs0.set_editor_property("use_high_precision_tangent_basis", True)
        bs0.set_editor_property("remove_degenerates", False)
        SM_SUB.set_lod_build_settings(sm, 0, bs0)
    except Exception as ex:
        u.log_warning(f"SM LOD0 build settings note on {name}: {ex}")

    copy_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=slot_mats,
        new_material_slot_names=slot_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
        use_original_vertex_order=True,
    )
    check_ok(
        AU.copy_mesh_to_static_mesh(dm, sm, copy_opts, u.GeometryScriptMeshWriteLOD(lod_index=0)),
        f"Write StaticMesh {name} LOD0",
    )

    # Enforce Non-Nanite, NoCollision, and Safe Far-Distance LODs (NEVER drops out of LOD0 in 1P/Gunsmith/near-3P!)
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception as ex:
        u.log_warning(f"Nanite toggle note on {name}: {ex}")

    try:
        SM_SUB.remove_collisions(sm)
    except Exception:
        pass

    try:
        lod_opts = u.StaticMeshReductionOptions()
        if att_info.get("single_lod", False):
            lod0 = u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00)
            lod_opts.set_editor_property("reduction_settings", [lod0])
        else:
            lod0 = u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00)
            lod1 = u.StaticMeshReductionSettings(percent_triangles=0.60, screen_size=0.08)
            lod2 = u.StaticMeshReductionSettings(percent_triangles=0.28, screen_size=0.03)
            lod_opts.set_editor_property("reduction_settings", [lod0, lod1, lod2])
        lod_opts.set_editor_property("auto_compute_lod_screen_size", False)
        SM_SUB.set_lods(sm, lod_opts)
    except Exception as ex:
        u.log_warning(f"SM LOD gen note on {name}: {ex}")

    E.set_metadata_tag(sm, "M4EnergyRev", REV_TAG)
    persist(sm)

    bb = sm.get_bounding_box()
    num_lods = int(SM_SUB.get_lod_count(sm))
    u.log(f"SAVED_ATT_SM: {pkg} tris={nt} lods={num_lods} slots={slot_names} bbox=[{bb.min.x:.2f},{bb.min.y:.2f},{bb.min.z:.2f}]..[{bb.max.x:.2f},{bb.max.y:.2f},{bb.max.z:.2f}]")
    return {"asset": pkg, "tris": nt, "lods": num_lods, "slots": slot_names}


def sync_modular_outfits():
    mo_path = ROOT / "Content/ColdSteelData/modular_outfits.json"
    data = json.loads(mo_path.read_text(encoding="utf-8-sig"))
    base_key = f"{SRC_SK}.SK_M4_FoldingSights_HK416"
    energy_key = f"{DST_SK}.SK_M4_EnergyAccelerator_HK416"
    base_prof = dict(data["profiles"][base_key])
    base_prof["hide_source_materials"] = [6, 7]
    data["profiles"][energy_key] = base_prof
    for variant in data.get("body_variants", {}).values():
        vprofs = variant.get("profiles", {})
        if base_key in vprofs:
            vbase = dict(vprofs[base_key])
            vbase["hide_source_materials"] = [6, 7]
            vprofs[energy_key] = vbase
    mo_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    u.log(f"SYNCED_MODULAR_OUTFITS: {energy_key} hide_source_materials=[6, 7]")
    return energy_key


def sync_always_cook():
    ini_path = ROOT / "Config/DefaultGame.ini"
    txt = ini_path.read_text(encoding="utf-8")
    line = f'+DirectoriesToAlwaysCook=(Path="{ENERGY_GAME}")'
    if line not in txt:
        anchor = '+DirectoriesToAlwaysCook=(Path="/Game/Weapons/M4/FrostArcane_20261213")'
        if anchor in txt:
            txt = txt.replace(anchor, anchor + "\n" + line, 1)
        else:
            txt = txt.rstrip() + "\n" + line + "\n"
        ini_path.write_text(txt, encoding="utf-8")
        u.log(f"SYNCED_ALWAYS_COOK: {line}")
    else:
        u.log(f"ALREADY_IN_ALWAYS_COOK: {line}")


def main():
    manifest = json.loads((EXP_DIR / "manifest.json").read_text(encoding="utf-8"))
    tex_map = import_all_textures()
    mat_dest = f"{ENERGY_GAME}/Materials"

    # Resolve exact native MI_RG01_balanced material directly from factory SM_BalancedRearGrip Slot 0 (100% material parity!)
    ref_bal = u.load_asset("/Game/Weapons/RearGripFinish20260913/M4/balanced/Seam20260914/SM_BalancedRearGrip")
    mat_bal = ref_bal.static_materials[0].material_interface if (ref_bal and len(ref_bal.static_materials) > 0) else None
    if mat_bal is None:
        mat_bal = u.load_asset("/Game/Weapons/RearGripSurface20261007/Materials/MI_RG01_balanced_207c1e1b6e16")
    if mat_bal is None:
        raise RuntimeError("Failed to resolve MI_RG01_balanced material for SM_M4Energy_BalancedRearGrip!")

    # V10 Full Rebuild: Native-Fidelity PBR + Hardware + HoldCharge Shaders + DischargeBurst + AAA 2.0s RailTrail!
    mats = {
        "M_M4Energy_PBR":            build_pbr_material(mat_dest, tex_map),
        "M_M4Energy_Hardware":       build_hardware_material(mat_dest),
        "M_M4Energy_PlasmaCore":     build_plasma_core_material(mat_dest),
        "M_M4Energy_ArcLightning":   build_arc_lightning_material(mat_dest),
        "M_M4Energy_Accents":        build_accents_material(mat_dest, "M_M4Energy_Accents", is_mag_bar=False),
        "M_M4Energy_MagBar":         build_mag_bar_native_material(mat_dest, tex_map),
        "M_M4Energy_DischargeBurst": build_discharge_burst_material(mat_dest),
        "M_M4Energy_RailTrail":      build_railgun_trail_material(mat_dest),
        "MI_RG01_balanced":          mat_bal,
    }

    # Always rebuild SK & all 4 cut-out attachments from fresh V5 .bin exports!
    sk_res = build_sk_m4_energy(mats, manifest)

    att_res = []
    for att in manifest["attachments"]:
        att_res.append(build_attachment_sm(att, mats))

    mo_key = sync_modular_outfits()
    sync_always_cook()

    receipt = {
        "rev": REV_TAG,
        "sk_m4_energy": sk_res,
        "attachments": att_res,
        "modular_outfits_key": mo_key,
    }
    (PROD / "stage2_ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("M4_ENERGY_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
