"""UE 5.8 Headless (-NullRHI) V2 Importer for R11 Boss 「绞骸铁魔 (GantryWinchJuggernaut)」.

Imports & builds into AlwaysCook /Game/Monsters/MineZombies/GantryWinchJuggernaut/:
  - Textures/T_GantryWinchJuggernaut_{BC,ORM,N,Emissive}     (2048px streaming, NeverStream=False)
  - Materials/M_GantryWinchJuggernaut                        (Slot 0: SM6 Opaque, SkeletalMesh, cast-iron + sapphire)
  - Materials/M_GantryWinchJuggernaut_FurnaceCore            (Slot 1: SM6 Opaque, SkeletalMesh, animated roaring coal/magma boiler!)
  - Materials/M_GantryWinchJuggernaut_FurnaceEmber           (SM6 Unlit InstancedStaticMesh glowing rising embers!)
  - Meshes/SK_GantryWinchJuggernaut                          (4 explicit LODs, 2 material slots, 38 bones, LOD0 CPUAccess=True)
  - Meshes/SK_GantryWinchJuggernaut_PhysicsAsset             (Living query hitbox + unobstructed winch_core weakspot)
  - Meshes/PA_GantryWinchJuggernaut_Corpse                   (14 vertex-fitted convex hulls Chaos Ragdoll + 14 anatomical joints!)
  - Animations/A_Juggernaut_{Idle,Move,HookSweep,CrusherSlam,Hit,Stagger,Death} (7x 60fps AnimSequences)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

MON_SRC      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/GantryWinchJuggernaut")
TEX_DIR      = MON_SRC / "Textures"
MESH_EXP_DIR = MON_SRC / "Exports" / "Mesh"
ANIM_EXP_DIR = MON_SRC / "Exports" / "Animations"
RECEIPT_DIR  = Path(r"F:/FPSGAMEData/ArtProduction/GantryWinchJuggernaut")
RECEIPT_PATH = RECEIPT_DIR / "ue5_juggernaut_import_receipt.json"

DEST_ROOT = "/Game/Monsters/MineZombies/GantryWinchJuggernaut"
DST_TEX   = f"{DEST_ROOT}/Textures"
DST_MAT   = f"{DEST_ROOT}/Materials"
DST_MESH  = f"{DEST_ROOT}/Meshes"
DST_ANIM  = f"{DEST_ROOT}/Animations"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

JUGGERNAUT_EMISSIVE_HLSL = r'''
// Separates subtle inner-rim thermal bleed (R>B) from parasitic deep-sapphire dorsal crystals & helmet visor (B>R).
float furnaceMask = saturate((EmissiveTex.r - EmissiveTex.b - 0.06) * 3.5);
float crystalMask = saturate((EmissiveTex.b - EmissiveTex.r - 0.04) * 3.8);

float furnaceWave = 0.85 + 0.15 * sin(TimeVal * 4.2);
float3 furnaceCol = float3(EmissiveTex.r * 2.4, EmissiveTex.g * 0.95, EmissiveTex.b * 0.18)
                  * (furnaceMask * max(0.0, FurnaceIntensity) * furnaceWave * 1.9);

float crystalWave = 0.88 + 0.12 * sin(TimeVal * 2.2 + 1.2);
float3 crystalCol = float3(EmissiveTex.r * 0.20, EmissiveTex.g * 0.62, EmissiveTex.b * 1.65)
                  * (crystalMask * max(0.0, CrystalIntensity) * crystalWave * 1.45);

return furnaceCol + crystalCol;
'''

# Rich high-contrast charred coal slag + deep crimson crevices + blazing molten orange veins (NEVER blows out to flat cream!)
FURNACE_CORE_HLSL = r'''
float2 p1 = float2(UV.x * 8.5, UV.y * 7.5 - TimeVal * 1.15);
float2 p2 = float2(UV.x * 18.0 + sin(UV.y * 10.0 - TimeVal * 2.6) * 0.55, UV.y * 16.0 - TimeVal * 2.35);
float2 p3 = float2(UV.x * 32.0 - TimeVal * 0.5, UV.y * 28.0 - TimeVal * 3.8);

float n1 = sin(p1.x) * cos(p1.y) * 0.5 + 0.5;
float n2 = sin(p2.x + cos(p2.y * 1.3)) * 0.5 + 0.5;
float n3 = sin(p3.x * 1.1 + sin(p3.y * 1.4)) * 0.5 + 0.5;
float turb = n1 * 0.45 + n2 * 0.37 + n3 * 0.18;

// Sharp charred black-iron slag crusts separated by intensely glowing crimson/orange/gold magma fissures!
float2 dCenter = (UV - float2(0.5, 0.36)) * float2(1.45, 1.30);
float radial = saturate(1.0 - dot(dCenter, dCenter) * 1.55);
float bottomBed = saturate(1.0 - UV.y * 1.45);
float flicker = 0.88 + 0.12 * sin(TimeVal * 10.5 + UV.x * 6.0);

float crackNoise = abs(n2 - 0.5) * 2.0; // Crisp ridge/vein contrast!
float heatField = saturate(radial * 0.58 + bottomBed * 0.28 + turb * 0.58 - crackNoise * 0.42 - 0.12);

float3 charredCoal = float3(0.03, 0.006, 0.002);
float3 cherryEmber = float3(0.95, 0.075, 0.004);
float3 moltenOrg   = float3(2.40, 0.480, 0.020);
float3 goldCore    = float3(3.80, 1.850, 0.280);

float3 col = lerp(charredCoal, cherryEmber, smoothstep(0.18, 0.42, heatField));
col = lerp(col, moltenOrg, smoothstep(0.42, 0.72, heatField));
col = lerp(col, goldCore,  smoothstep(0.74, 0.96, heatField));

return col * (max(0.0, FurnaceHeat) * flicker * 1.05);
'''

# Volumetric Roaring 3D Flame Tongues HLSL (Slot 2: Additive Translucent Two-Sided SkeletalMesh!)
# Returns float4(EmissiveRGB, Opacity) via custom output OR two clean custom nodes (Emissive + Opacity)!
FURNACE_FLAME_COLOR_HLSL = r'''
float u = UV.x;
float v = UV.y; // 0 = bottom coal bed, 1 = licking upper flame crown!
float sway = sin(v * 7.5 - TimeVal * 6.8 + u * 4.0) * 0.12 * v;
float ux = saturate(u + sway);

// Multi-octave upward-roaring flame turbulence
float f1 = sin(ux * 11.0 + sin(v * 6.5 - TimeVal * 5.2)) * 0.5 + 0.5;
float f2 = sin(ux * 23.0 - v * 14.0 + TimeVal * 9.5) * 0.5 + 0.5;
float flame = f1 * 0.62 + f2 * 0.38;

// Sharp tapered tongue silhouette fading cleanly at side edges & jagged licking top tips!
float edge = 1.0 - abs(ux - 0.5) * 2.0;
float tongue = saturate(edge * (1.35 - v * 0.95) - (1.0 - flame) * (0.25 + v * 0.75));
float mask = smoothstep(0.08, 0.52, tongue) * smoothstep(0.0, 0.14, v) * smoothstep(1.0, 0.62, v);

float3 tipRed   = float3(1.90, 0.16, 0.01);
float3 midOrg   = float3(4.20, 1.05, 0.05);
float3 baseGold = float3(6.50, 3.40, 0.55);

float3 col = lerp(tipRed, midOrg, smoothstep(0.15, 0.55, tongue));
col = lerp(col, baseGold, smoothstep(0.55, 0.92, tongue * (1.15 - v * 0.65)));

float pulse = 0.86 + 0.14 * sin(TimeVal * 13.0 + u * 9.0);
return col * (mask * max(0.0, FurnaceHeat) * pulse * 1.15);
'''


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset or not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}")
    print(f"[UE-SAVED] {label:42s} -> {asset.get_path_name()}", flush=True)


def make_ci(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def import_texture(src_file: Path, asset_name: str, is_srgb: bool, comp: u.TextureCompressionSettings, is_normal: bool = False) -> u.Texture2D:
    if not src_file.exists():
        raise FileNotFoundError(src_file)
    EAL.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = must_load(f"{DST_TEX}/{asset_name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("never_stream", False)
    if is_normal:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    save_strict(tex, asset_name)
    return tex


def build_juggernaut_material(tex_bc, tex_orm, tex_n, tex_em) -> u.Material:
    EAL.make_directory(DST_MAT)
    name = "M_GantryWinchJuggernaut"
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, -320); n_bc.texture  = tex_bc;  n_bc.sampler_type  = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760,  -40); n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760,  220); n_nrm.texture = tex_n;   n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    n_em  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760,  480); n_em.texture  = tex_em;  n_em.sampler_type  = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -760, 760)
    n_fi   = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, 900)
    n_fi.set_editor_property("parameter_name", "FurnaceIntensity")
    n_fi.set_editor_property("default_value", 1.0)
    n_ci   = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -760, 1040)
    n_ci.set_editor_property("parameter_name", "CrystalIntensity")
    n_ci.set_editor_property("default_value", 1.0)

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -320, -20)
    n_r_clamp.set_editor_property("min_default", 0.14)
    n_r_clamp.set_editor_property("max_default", 0.94)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    n_em_c = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -280, 520)
    n_em_c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em_c.set_editor_property("description", "JuggernautFurnaceAndCrystalEmissive")
    n_em_c.set_editor_property("code", JUGGERNAUT_EMISSIVE_HLSL)
    n_em_c.set_editor_property("inputs", [make_ci("EmissiveTex"), make_ci("TimeVal"), make_ci("FurnaceIntensity"), make_ci("CrystalIntensity")])
    MEL.connect_material_expressions(n_em,   "RGB", n_em_c, "EmissiveTex")
    MEL.connect_material_expressions(n_time, "",    n_em_c, "TimeVal")
    MEL.connect_material_expressions(n_fi,   "",    n_em_c, "FurnaceIntensity")
    MEL.connect_material_expressions(n_ci,   "",    n_em_c, "CrystalIntensity")

    MEL.connect_material_property(n_bc,      "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm,     "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm,     "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm,     "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(n_em_c,    "",    u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


def build_furnace_core_material() -> u.Material:
    """Slot 1: Re-Engineered 3D Belly Furnace Core (animated roaring fire & glowing coal bed)."""
    EAL.make_directory(DST_MAT)
    name = "M_GantryWinchJuggernaut_FurnaceCore"
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    n_base = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -520, -240)
    n_base.set_editor_property("constant", u.LinearColor(0.035, 0.015, 0.008, 1.0))  # Charred industrial coal slag!
    n_met = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -520, -80)
    n_met.set_editor_property("r", 0.20)
    n_rgh = MEL.create_material_expression(mat, u.MaterialExpressionConstant, -520, 40)
    n_rgh.set_editor_property("r", 0.72)

    n_uv   = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -640, 260)
    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -640, 380)
    n_heat = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -640, 500)
    n_heat.set_editor_property("parameter_name", "FurnaceHeat")
    n_heat.set_editor_property("default_value", 1.0)

    n_em = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -260, 320)
    n_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em.set_editor_property("description", "RoaringBellyFurnaceConvection")
    n_em.set_editor_property("code", FURNACE_CORE_HLSL)
    n_em.set_editor_property("inputs", [make_ci("UV"), make_ci("TimeVal"), make_ci("FurnaceHeat")])
    MEL.connect_material_expressions(n_uv,   "", n_em, "UV")
    MEL.connect_material_expressions(n_time, "", n_em, "TimeVal")
    MEL.connect_material_expressions(n_heat, "", n_em, "FurnaceHeat")

    MEL.connect_material_property(n_base, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_met,  "", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_rgh,  "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_em,   "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


def build_furnace_flame_material() -> u.Material:
    """Slot 2: Roaring Animated Volumetric 3D Belly Fire Tongues (Additive, Unlit, Two-Sided, SkeletalMesh)."""
    EAL.make_directory(DST_MAT)
    name = "M_GantryWinchJuggernaut_FurnaceFlame"
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    n_uv   = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -640, 0)
    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -640, 120)
    n_heat = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -640, 240)
    n_heat.set_editor_property("parameter_name", "FurnaceHeat")
    n_heat.set_editor_property("default_value", 1.0)

    n_em = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -260, 80)
    n_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em.set_editor_property("description", "VolumetricBellyFlameTongues")
    n_em.set_editor_property("code", FURNACE_FLAME_COLOR_HLSL)
    n_em.set_editor_property("inputs", [make_ci("UV"), make_ci("TimeVal"), make_ci("FurnaceHeat")])
    MEL.connect_material_expressions(n_uv,   "", n_em, "UV")
    MEL.connect_material_expressions(n_time, "", n_em, "TimeVal")
    MEL.connect_material_expressions(n_heat, "", n_em, "FurnaceHeat")

    MEL.connect_material_property(n_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


def build_furnace_ember_material() -> u.Material:
    """1-DC ISM Rising Glowing Ember Sparks material (Unlit, UsedWithInstancedStaticMeshes)."""
    EAL.make_directory(DST_MAT)
    name = "M_GantryWinchJuggernaut_FurnaceEmber"
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    n_col = MEL.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -320, 0)
    n_col.set_editor_property("constant", u.LinearColor(8.5, 2.6, 0.25, 1.0))
    MEL.connect_material_property(n_col, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


def import_skeletal_mesh_and_7_anims(mat_body: u.Material, mat_furnace: u.Material, mat_flame: u.Material) -> dict:
    EAL.make_directory(DST_MESH)
    EAL.make_directory(DST_ANIM)
    asset_name = "SK_GantryWinchJuggernaut"

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.create_physics_asset = True

    sd = opts.skeletal_mesh_import_data
    sd.convert_scene = True
    sd.convert_scene_unit = False
    sd.import_uniform_scale = 1.0
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    for k, v in (
        ("use_t0_as_ref_pose", True),
        ("preserve_smoothing_groups", True),
    ):
        try:
            sd.set_editor_property(k, v)
        except Exception:
            pass

    t = u.AssetImportTask()
    t.filename = str(MESH_EXP_DIR / "SK_GantryWinchJuggernaut_LOD0.fbx")
    t.destination_name = asset_name
    t.destination_path = DST_MESH
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sk = must_load(f"{DST_MESH}/{asset_name}")
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Expected SkeletalMesh: {DST_MESH}/{asset_name}")

    # Import explicit LOD1, LOD2, LOD3 (4 total Non-Nanite SkeletalMesh LODs!)
    lod_res = []
    for lod_idx in (1, 2, 3):
        lf = MESH_EXP_DIR / f"SK_GantryWinchJuggernaut_LOD{lod_idx}.fbx"
        if lf.exists():
            r = SK_SUB.import_lod(sk, lod_idx, str(lf))
            lod_res.append({"lod": lod_idx, "result": int(r)})

    # Bind Slot 0 -> M_GantryWinchJuggernaut, Slot 1 -> FurnaceCore, Slot 2 -> FurnaceFlame
    old_mats = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    bound = []
    for idx, osm in enumerate(old_mats):
        sn = str(osm.get_editor_property("material_slot_name"))
        if ("FurnaceFlame" in sn) or (idx == 2):
            chosen = mat_flame
        elif ("FurnaceCore" in sn) or (idx == 1):
            chosen = mat_furnace
        else:
            chosen = mat_body
        sm = u.SkeletalMaterial()
        sm.set_editor_property("material_interface", chosen)
        sm.set_editor_property("material_slot_name", u.Name(sn))
        try:
            sm.set_editor_property("imported_material_slot_name", u.Name(sn))
        except Exception:
            pass
        new_mats.append(sm)
        bound.append({"idx": idx, "slot": sn, "material": chosen.get_path_name()})
    sk.set_editor_property("materials", new_mats)

    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")

    # 1) Bake crisp living query hitbox PhysicsAsset (`SK_GantryWinchJuggernaut_PhysicsAsset`)
    phys_baked = False
    if hasattr(u, "GantryWinchJuggernautBoss") and hasattr(u.GantryWinchJuggernautBoss, "prepare_juggernaut_physics"):
        phys_baked = bool(u.GantryWinchJuggernautBoss.prepare_juggernaut_physics(sk, True))
        u.log(f"[UE-PHYS] PrepareJuggernautPhysics baked={phys_baked}")
    if not phys_baked:
        raise RuntimeError("PrepareJuggernautPhysics did not execute or returned False!")

    # 2) Bake 14 vertex-fitted convex hull Chaos Ragdoll PhysicsAsset (`PA_GantryWinchJuggernaut_Corpse`)!
    corpse_pa = None
    if hasattr(u, "GantryWinchJuggernautBoss") and hasattr(u.GantryWinchJuggernautBoss, "build_corpse_physics"):
        corpse_pa = u.GantryWinchJuggernautBoss.build_corpse_physics(sk)
        u.log(f"[UE-CORPSE-PHYS] BuildCorpsePhysics asset={corpse_pa.get_path_name() if corpse_pa else None}")
    if not corpse_pa:
        raise RuntimeError("BuildCorpsePhysics failed to create PA_GantryWinchJuggernaut_Corpse!")

    if skel:
        save_strict(skel, f"{asset_name}_Skeleton")
    if phys:
        save_strict(phys, f"{asset_name}_PhysicsAsset")
    save_strict(corpse_pa, "PA_GantryWinchJuggernaut_Corpse")
    iron_pm = u.load_asset("/Game/Monsters/MineZombies/GantryWinchJuggernaut/Physics/PM_GantryJuggernaut_HeavyIron")
    if iron_pm:
        save_strict(iron_pm, "PM_GantryJuggernaut_HeavyIron")
    save_strict(sk, asset_name)

    b = sk.get_bounds()
    o, e = b.origin, b.box_extent
    mesh_h = round((o.z + e.z) - (o.z - e.z), 2)
    if not (330.0 <= mesh_h <= 370.0):
        raise RuntimeError(f"SkeletalMesh cm scale gate failed! Expected ~350 cm, got {mesh_h:.2f} cm")

    clip_names = [
        "A_Juggernaut_Idle",
        "A_Juggernaut_Move",
        "A_Juggernaut_HookSweep",
        "A_Juggernaut_CrusherSlam",
        "A_Juggernaut_FurnaceErupt",
        "A_Juggernaut_FireballCast",
        "A_Juggernaut_Hit",
        "A_Juggernaut_Stagger",
        "A_Juggernaut_Death",
    ]
    anims_out = {}
    for aname in clip_names:
        afbx = ANIM_EXP_DIR / f"{aname}.fbx"
        if not afbx.exists():
            raise FileNotFoundError(afbx)
        aopts = u.FbxImportUI()
        aopts.automated_import_should_detect_type = False
        aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        aopts.import_as_skeletal = False
        aopts.import_mesh = False
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.import_animations = True
        aopts.skeleton = skel

        adata = aopts.anim_sequence_import_data
        for k, v in (
            ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
            ("import_meshes_in_bone_hierarchy", False),
            ("convert_scene", True),
            ("convert_scene_unit", False),
            ("import_uniform_scale", 1.0),
            ("use_default_sample_rate", False),
            ("custom_sample_rate", 60),
        ):
            try:
                adata.set_editor_property(k, v)
            except Exception:
                pass

        at = u.AssetImportTask()
        at.filename = str(afbx)
        at.destination_name = aname
        at.destination_path = DST_ANIM
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])

        aseq = must_load(f"{DST_ANIM}/{aname}")
        for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
            try:
                aseq.set_editor_property(k, v)
            except Exception:
                pass
        save_strict(aseq, aname)
        play_len = round(float(aseq.get_play_length()), 4)
        anims_out[aname] = {"path": aseq.get_path_name(), "length_sec": play_len}

    return {
        "skeletal_mesh": sk.get_path_name(),
        "skeleton": skel.get_path_name() if skel else None,
        "physics_asset": phys.get_path_name() if phys else None,
        "corpse_physics_asset": corpse_pa.get_path_name(),
        "physics_baked": phys_baked,
        "lod_count": int(SK_SUB.get_lod_count(sk)),
        "lods_imported": lod_res,
        "bounds_min_cm": [round(o.x - e.x, 2), round(o.y - e.y, 2), round(o.z - e.z, 2)],
        "bounds_max_cm": [round(o.x + e.x, 2), round(o.y + e.y, 2), round(o.z + e.z, 2)],
        "height_cm": mesh_h,
        "materials": bound,
        "animations": anims_out,
    }


def main() -> None:
    t0 = time.time()
    print("=== START import_juggernaut_ue5.py (V2 Rigid + Belly Furnace + Chaos Ragdoll) ===", flush=True)

    tex_bc  = import_texture(TEX_DIR / "T_GantryWinchJuggernaut_BC.png",       "T_GantryWinchJuggernaut_BC",       True,  u.TextureCompressionSettings.TC_DEFAULT)
    tex_orm = import_texture(TEX_DIR / "T_GantryWinchJuggernaut_ORM.png",      "T_GantryWinchJuggernaut_ORM",      False, u.TextureCompressionSettings.TC_MASKS)
    tex_n   = import_texture(TEX_DIR / "T_GantryWinchJuggernaut_N.png",        "T_GantryWinchJuggernaut_N",        False, u.TextureCompressionSettings.TC_NORMALMAP, is_normal=True)
    tex_em  = import_texture(TEX_DIR / "T_GantryWinchJuggernaut_Emissive.png", "T_GantryWinchJuggernaut_Emissive", True,  u.TextureCompressionSettings.TC_DEFAULT)

    mat_body    = build_juggernaut_material(tex_bc, tex_orm, tex_n, tex_em)
    mat_furnace = build_furnace_core_material()
    mat_flame   = build_furnace_flame_material()
    mat_ember   = build_furnace_ember_material()
    sk_rec      = import_skeletal_mesh_and_7_anims(mat_body, mat_furnace, mat_flame)

    RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
    rec = {
        "version": "V2_RigidArmor_LiveFurnace_ChaosRagdoll",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "materials": [
            mat_body.get_path_name().split(".")[0],
            mat_furnace.get_path_name().split(".")[0],
            mat_flame.get_path_name().split(".")[0],
            mat_ember.get_path_name().split(".")[0],
        ],
        "skeletal": sk_rec,
    }
    RECEIPT_PATH.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("UE_IMPORT_RECEIPT=" + json.dumps(rec, ensure_ascii=False), flush=True)
    print(f"=== DONE import_juggernaut_ue5.py (V2) in {rec['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
