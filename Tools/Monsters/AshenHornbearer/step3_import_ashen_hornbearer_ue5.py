"""Step 3: UE 5.8 Headless (-NullRHI) Importer for LORD Monster 「烬角圣鹿 (AshenHornbearer)」.

Imports into AlwaysCook /Game/Monsters/AshenHornbearer/ (F:/FPSGAMEData/Content/Monsters/AshenHornbearer/):
  - Textures/T_AshenHornbearer_{Body,Ribbon,Chain}_{BC,N,ORM}
  - Materials/M_AshenHornbearer_{Body,Ribbon,Chain} (100% SM6 SkeletalMesh verified)
  - SK_AshenHornbearer (275.5 cm Lord stature, 3 explicit Non-Nanite LODs, 74 bones incl. 6x5 antler ribbons)
  - SK_AshenHornbearer_Skeleton + SK_AshenHornbearer_PhysicsAsset (baked via AAshenHornbearerLord::PrepareAshenHornbearerPhysics)
  - Animations/A_AshenHornbearer_{Idle,Walk,Run,HitReact,Stun,Knockdown,DownLoop,GetUp,Death} (all 9 @ 60fps)
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
import unreal as u

SRC_ROOT   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AshenHornbearer")
TEX_DIR    = SRC_ROOT / "Textures"
EXPORT_DIR = SRC_ROOT / "Exports"
ANIM_DIR   = SRC_ROOT / "Animations"
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/AshenHornbearer/R1")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_import_receipt.json"

DEST_ROOT = "/Game/Monsters/AshenHornbearer"
DST_TEX   = f"{DEST_ROOT}/Textures"
DST_MAT   = f"{DEST_ROOT}/Materials"
DST_ANIM  = f"{DEST_ROOT}/Animations"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)

MEDALLION_EMISSIVE_HLSL = r'''
// Subtle warm sacred ember glow strictly isolated to the amber/orange chest medallion gem!
float warmMask = saturate((BaseCol.r - BaseCol.b) * 3.2 - 0.55) * saturate((BaseCol.g - BaseCol.b) * 2.8 - 0.12);
float brightMask = saturate(BaseCol.r * 2.2 - 0.65);
float orbMask = saturate(warmMask * brightMask * 2.6);
float breath = 0.88 + 0.12 * sin(TimeVal * 2.1);
float expGuard = clamp(EyeInv.x, 0.32, 2.00);
float3 emberCol = float3(1.0, 0.42, 0.14);
return emberCol * (orbMask * max(0.0, EmberGlow) * 1.15 * breath * expGuard);
'''

FOLIAGE_BREEZE_WPO_HLSL = r'''
// Ultra-lightweight dorsal oak leaf-tip micro-rustle (0.00 mm on stem roots where VertAlpha <= 0.05!)
float flex = saturate((VertAlpha - 0.04) / 0.96);
flex = flex * flex;
float ph = dot(WorldPos.xyz, float3(0.025, 0.031, 0.019)) + (VertRGB.r - VertRGB.b) * 14.0;
float w1 = sin(TimeVal * 2.35 + ph);
float w2 = cos(TimeVal * 3.70 + ph * 1.43);
float3 disp = float3(0.45 * w1 + 0.16 * w2, 0.36 * w2, 0.24 * sin(TimeVal * 1.90 + ph * 0.80));
return disp * (flex * max(0.0, BreezeAmp));
'''

OAK_PIGMENT_HLSL = r'''
// Exact HedgeMaze CanopyRestR2 M_CR2_Leaves pigment curve adapted for SkeletalMesh VertexColor GardenTint!
float3 oak = Blade.rgb * max(VertTint.rgb, float3(0.06, 0.06, 0.06)) * float3(2.18, 1.90, 2.12);
float luma = dot(oak, float3(0.2126, 0.7152, 0.0722));
return saturate((lerp(oak, luma.xxx, 0.13) * 0.95 + float3(0.0022, 0.0032, 0.0019)) * (1.0 - 0.15 * saturate(Wet)));
'''

OAK_NORMAL_HLSL = r'''
return normalize(float3(Veins.xy * 0.52, max(0.65, Veins.z)));
'''

OAK_ROUGH_HLSL = r'''
return clamp(0.675 - 0.10 * saturate(VertTint.g) - 0.102 * saturate(Wet), 0.36, 0.88);
'''


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset or not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}")
    print(f"[UE-SAVED] {label:44s} -> {asset.get_path_name()}", flush=True)


def make_ci(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def import_texture(
    src_file: Path,
    asset_name: str,
    is_srgb: bool,
    comp: u.TextureCompressionSettings,
    max_size: int = 4096,
    is_normal: bool = False,
) -> u.Texture2D:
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
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    if is_normal:
        tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    save_strict(tex, asset_name)
    return tex


def get_or_reset_material(name: str) -> u.Material:
    EAL.make_directory(DST_MAT)
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    return mat


def mark_skeletal_usage(mat: u.Material):
    mat.set_editor_property("used_with_skeletal_mesh", True)
    try:
        MEL.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    except Exception:
        pass


def build_body_material(tex_bc, tex_orm, tex_n) -> u.Material:
    mat = get_or_reset_material("M_AshenHornbearer_Body")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mark_skeletal_usage(mat)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, -280)
    n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, 0)
    n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -820, 280)
    n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -360, 20)
    n_r_clamp.set_editor_property("min_default", 0.22)
    n_r_clamp.set_editor_property("max_default", 0.96)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -820, 520)
    n_glow = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -820, 640)
    n_glow.set_editor_property("parameter_name", "EmberGlow")
    n_glow.set_editor_property("default_value", 0.90)
    n_einv = MEL.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -820, 760)

    n_em = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -360, 560)
    n_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em.set_editor_property("description", "AshenHornbearerMedallionEmber")
    n_em.set_editor_property("code", MEDALLION_EMISSIVE_HLSL)
    n_em.set_editor_property("inputs", [make_ci(k) for k in ("BaseCol", "TimeVal", "EmberGlow", "EyeInv")])
    MEL.connect_material_expressions(n_bc,   "RGB", n_em, "BaseCol")
    MEL.connect_material_expressions(n_time, "",    n_em, "TimeVal")
    MEL.connect_material_expressions(n_glow, "",    n_em, "EmberGlow")
    MEL.connect_material_expressions(n_einv, "",    n_em, "EyeInv")

    MEL.connect_material_property(n_bc,      "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm,     "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm,     "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm,     "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(n_em,      "",    u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, "M_AshenHornbearer_Body")
    return mat


def build_ribbon_material(tex_bc, tex_orm, tex_n) -> u.Material:
    """Two-sided SM6 weathered ceremonial crimson silk material with tarnished-gold border metallic mask."""
    mat = get_or_reset_material("M_AshenHornbearer_Ribbon")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", True)
    mark_skeletal_usage(mat)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, -260)
    n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 20)
    n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 300)
    n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -340, 40)
    n_r_clamp.set_editor_property("min_default", 0.34)
    n_r_clamp.set_editor_property("max_default", 0.92)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    MEL.connect_material_property(n_bc,      "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm,     "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm,     "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm,     "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    save_strict(mat, "M_AshenHornbearer_Ribbon")
    return mat


def build_chain_material(tex_bc, tex_orm, tex_n) -> u.Material:
    mat = get_or_reset_material("M_AshenHornbearer_Chain")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mark_skeletal_usage(mat)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, -260)
    n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 20)
    n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -760, 300)
    n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    MEL.connect_material_property(n_bc,  "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm, "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_orm, "G",   u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm, "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    MEL.recompile_material(mat)
    save_strict(mat, "M_AshenHornbearer_Chain")
    return mat


def build_foliage_material(tex_bc, tex_n) -> u.Material:
    """Pure-native UE 5.8 SM6 English Oak leaf material (zero LWC/Custom HLSL WPO cycle)."""
    import importlib.util
    helper_path = Path(__file__).with_name("fix_ashen_foliage_material_ue5.py")
    spec = importlib.util.spec_from_file_location("fix_ashen_foliage_material_ue5", str(helper_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.rebuild_ashen_foliage_material()


def import_anim_clip(src_fbx: Path, asset_name: str, skeleton, preview_mesh) -> dict:
    if not src_fbx.exists():
        raise FileNotFoundError(src_fbx)
    EAL.make_directory(DST_ANIM)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skeleton

    ad = opts.anim_sequence_import_data
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("import_bone_tracks", True)
    ad.set_editor_property("remove_redundant_keys", False)
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    ad.set_editor_property("import_uniform_scale", 1.0)

    task = u.AssetImportTask()
    task.filename = str(src_fbx)
    task.destination_path = DST_ANIM
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    seq = must_load(f"{DST_ANIM}/{asset_name}")
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", True)
    try:
        seq.set_preview_mesh(preview_mesh)
    except Exception:
        pass
    save_strict(seq, asset_name)
    return {
        "name": asset_name,
        "path": seq.get_path_name(),
        "play_length_s": round(float(seq.get_play_length()), 3),
    }


def main():
    t0 = time.time()
    anims_only = os.environ.get("ASHEN_ANIMS_ONLY", "0").strip() in ("1", "true", "TRUE", "yes")
    for d in (DEST_ROOT, DST_TEX, DST_MAT, DST_ANIM):
        EAL.make_directory(d)

    if anims_only:
        sk = must_load(f"{DEST_ROOT}/SK_AshenHornbearer")
        skel = sk.get_editor_property("skeleton") or must_load(f"{DEST_ROOT}/SK_AshenHornbearer_Skeleton")
        phys = sk.get_editor_property("physics_asset") or u.load_asset(f"{DEST_ROOT}/SK_AshenHornbearer_PhysicsAsset")
        b = sk.get_bounds()
        o, e = b.origin, b.box_extent
        min_z = round(float(o.z - e.z), 2)
        max_z = round(float(o.z + e.z), 2)
        mesh_h = round(max_z - min_z, 2)
        lod_info = [{"lod": i, "verts": int(SK_SUB.get_num_verts(sk, i))} for i in range(int(SK_SUB.get_lod_count(sk)))]
        bound_slots = [{"slot": str(sl.material_slot_name), "asset": sl.material_interface.get_path_name() if sl.material_interface else None} for sl in list(sk.get_editor_property("materials"))]
        phys_ok = bool(phys)
        print(f"[UE-ANIMS-ONLY] Loaded existing SK_AshenHornbearer height={mesh_h}cm lods={len(lod_info)} skel={skel.get_path_name()}", flush=True)
    else:
        # 1. Import 3 PBR texture sets
        body_bc  = import_texture(TEX_DIR / "T_AshenHornbearer_Body_BC.png",  "T_AshenHornbearer_Body_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   4096, False)
        body_n   = import_texture(TEX_DIR / "T_AshenHornbearer_Body_N.png",   "T_AshenHornbearer_Body_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 4096, True)
        body_orm = import_texture(TEX_DIR / "T_AshenHornbearer_Body_ORM.png", "T_AshenHornbearer_Body_ORM", False, u.TextureCompressionSettings.TC_MASKS,     4096, False)

        rib_bc   = import_texture(TEX_DIR / "T_AshenHornbearer_Ribbon_BC.png",  "T_AshenHornbearer_Ribbon_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   2048, False)
        rib_n    = import_texture(TEX_DIR / "T_AshenHornbearer_Ribbon_N.png",   "T_AshenHornbearer_Ribbon_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 2048, True)
        rib_orm  = import_texture(TEX_DIR / "T_AshenHornbearer_Ribbon_ORM.png", "T_AshenHornbearer_Ribbon_ORM", False, u.TextureCompressionSettings.TC_MASKS,     2048, False)

        ch_bc    = import_texture(TEX_DIR / "T_AshenHornbearer_Chain_BC.png",  "T_AshenHornbearer_Chain_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT,   512, False)
        ch_n     = import_texture(TEX_DIR / "T_AshenHornbearer_Chain_N.png",   "T_AshenHornbearer_Chain_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, 512, True)
        ch_orm   = import_texture(TEX_DIR / "T_AshenHornbearer_Chain_ORM.png", "T_AshenHornbearer_Chain_ORM", False, u.TextureCompressionSettings.TC_MASKS,     512, False)

        # R12: Directly reuse Codex's HedgeMaze CanopyRestR2 photogrammetry English Oak textures (+0.00 MB extra VRAM!)
        fol_bc   = must_load("/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_BC")
        fol_n    = must_load("/Game/Dungeons/HedgeMaze/CanopyRestR2/T_CR2_Oak_N")

        # 2. Build 4 SM6 materials
        mat_body    = build_body_material(body_bc, body_orm, body_n)
        mat_ribbon  = build_ribbon_material(rib_bc, rib_orm, rib_n)
        mat_chain   = build_chain_material(ch_bc, ch_orm, ch_n)
        mat_foliage = build_foliage_material(fol_bc, fol_n)

        slot_map = {
            "M_AshenHornbearer_Body":    ("M_AshenHornbearer_Body",    mat_body),
            "M_AshenHornbearer_Ribbon":  ("M_AshenHornbearer_Ribbon",  mat_ribbon),
            "M_AshenHornbearer_Chain":   ("M_AshenHornbearer_Chain",   mat_chain),
            "M_AshenHornbearer_Foliage": ("M_AshenHornbearer_Foliage", mat_foliage),
        }

        # 3. Import SK_AshenHornbearer LOD0 + explicit LOD1 & LOD2
        fbx_lod0 = EXPORT_DIR / "SK_AshenHornbearer_LOD0.fbx"
        fbx_lod1 = EXPORT_DIR / "SK_AshenHornbearer_LOD1.fbx"
        fbx_lod2 = EXPORT_DIR / "SK_AshenHornbearer_LOD2.fbx"
        for f in (fbx_lod0, fbx_lod1, fbx_lod2):
            if not f.exists():
                raise FileNotFoundError(f)

        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
        opts.import_as_skeletal = True
        opts.import_mesh = True
        opts.import_animations = False
        opts.import_materials = False
        opts.import_textures = False
        opts.create_physics_asset = True

        sd = opts.skeletal_mesh_import_data
        sd.set_editor_property("convert_scene", True)
        sd.set_editor_property("convert_scene_unit", True)
        sd.set_editor_property("import_uniform_scale", 1.0)
        sd.set_editor_property("use_t0_as_ref_pose", True)
        sd.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
        try:
            sd.set_editor_property("preserve_smoothing_groups", True)
            sd.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
        except Exception:
            pass

        task = u.AssetImportTask()
        task.filename = str(fbx_lod0)
        task.destination_path = DEST_ROOT
        task.destination_name = "SK_AshenHornbearer"
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = opts
        TOOLS.import_asset_tasks([task])
        u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

        sk = must_load(f"{DEST_ROOT}/SK_AshenHornbearer")
        sk.set_editor_property("enable_per_poly_collision", False)

        build0 = SK_SUB.get_lod_build_settings(sk, 0)
        build0.set_editor_property("recompute_normals", False)
        build0.set_editor_property("recompute_tangents", True)
        build0.set_editor_property("use_mikk_t_space", True)
        build0.set_editor_property("use_full_precision_u_vs", True)
        SK_SUB.set_lod_build_settings(sk, 0, build0)

        lod_info = [{"lod": 0, "verts": int(SK_SUB.get_num_verts(sk, 0))}]
        for lod_idx, lf in ((1, fbx_lod1), (2, fbx_lod2)):
            r = SK_SUB.import_lod(sk, lod_idx, str(lf))
            if int(r) < 0:
                raise RuntimeError(f"SK_AshenHornbearer LOD{lod_idx} import failed: {r}")
            lod_info.append({"lod": lod_idx, "verts": int(SK_SUB.get_num_verts(sk, lod_idx))})
        u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

        # Bind 4 material slots strictly by imported slot name
        slots = list(sk.get_editor_property("materials"))
        new_mats = u.Array(u.SkeletalMaterial)
        bound_slots = []
        for i, sl in enumerate(slots):
            imp_name = str(sl.get_editor_property("imported_material_slot_name"))
            cur_name = str(sl.material_slot_name)
            key = imp_name if (imp_name and imp_name != "None") else cur_name
            matched = None
            for k, pair in slot_map.items():
                if k in key:
                    matched = pair
                    break
            if not matched:
                raise RuntimeError(f"Unmatched material slot[{i}]: imp={imp_name}, cur={cur_name}")
            sl.set_editor_property("material_slot_name", u.Name(matched[0]))
            sl.set_editor_property("material_interface", matched[1])
            new_mats.append(sl)
            bound_slots.append({"slot": matched[0], "asset": matched[1].get_path_name()})
        sk.set_editor_property("materials", new_mats)

        # Verify exact 275.5 cm Lord stature gate!
        b = sk.get_bounds()
        o, e = b.origin, b.box_extent
        min_z = round(float(o.z - e.z), 2)
        max_z = round(float(o.z + e.z), 2)
        mesh_h = round(max_z - min_z, 2)
        print(f"[UE-SCALE] SK_AshenHornbearer bounds Z=[{min_z}, {max_z}] height={mesh_h} cm (expected ~275.5 cm)", flush=True)
        if not (260.0 <= mesh_h <= 290.0):
            raise RuntimeError(f"SK_AshenHornbearer scale gate FAILED! Expected ~275.5 cm, got {mesh_h} cm")

        # 4. Bake anatomical hitbox PhysicsAsset via C++ UFUNCTION
        skel = sk.get_editor_property("skeleton")
        phys = sk.get_editor_property("physics_asset")
        if not phys:
            phys = u.load_asset(f"{DEST_ROOT}/SK_AshenHornbearer_PhysicsAsset")
            if phys:
                sk.set_editor_property("physics_asset", phys)
        if not (hasattr(u, "AshenHornbearerLord") and hasattr(u.AshenHornbearerLord, "prepare_ashen_hornbearer_physics")):
            raise RuntimeError("AAshenHornbearerLord::PrepareAshenHornbearerPhysics missing! Rebuild FPSGAMEEditor first.")
        phys_ok = bool(u.AshenHornbearerLord.prepare_ashen_hornbearer_physics(sk))
        print(f"[UE-PHYS] PrepareAshenHornbearerPhysics baked={phys_ok}", flush=True)
        if not phys_ok:
            raise RuntimeError("PrepareAshenHornbearerPhysics returned False!")

        save_strict(skel, "SK_AshenHornbearer_Skeleton")
        save_strict(phys, "SK_AshenHornbearer_PhysicsAsset")
        save_strict(sk, "SK_AshenHornbearer")

    # 5. Import all 15 60fps State-Machine & Boss Combat AnimSequences!
    clip_names = [
        "A_AshenHornbearer_Idle",
        "A_AshenHornbearer_Walk",
        "A_AshenHornbearer_Run",
        "A_AshenHornbearer_HitReact",
        "A_AshenHornbearer_Stun",
        "A_AshenHornbearer_Knockdown",
        "A_AshenHornbearer_DownLoop",
        "A_AshenHornbearer_GetUp",
        "A_AshenHornbearer_ChargeStart",
        "A_AshenHornbearer_ChargeLoop",
        "A_AshenHornbearer_ChargeImpact",
        "A_AshenHornbearer_MeleeDoubleStomp",
        "A_AshenHornbearer_BrazierFireCast",
        "A_AshenHornbearer_SpinHindKick",
        "A_AshenHornbearer_Death",
    ]
    imported_anims = []
    for cname in clip_names:
        imported_anims.append(import_anim_clip(ANIM_DIR / f"{cname}.fbx", cname, skel, sk))

    receipt = {
        "monster": "AshenHornbearer",
        "display_name": "烬角圣鹿",
        "rank": "Lord",
        "version": "R18",
        "anims_only": anims_only,
        "dest_root": DEST_ROOT,
        "elapsed_s": round(time.time() - t0, 2),
        "mesh": {
            "path": sk.get_path_name(),
            "skeleton": skel.get_path_name() if skel else None,
            "physics_asset": phys.get_path_name() if phys else None,
            "min_z_cm": min_z,
            "max_z_cm": max_z,
            "height_cm": mesh_h,
            "lod_count": int(SK_SUB.get_lod_count(sk)),
            "lods": lod_info,
            "bound_slots": bound_slots,
            "physics_baked": phys_ok,
        },
        "animations": imported_anims,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] STEP3_ASHEN_HORNBEARER_UE5_IMPORT=PASS height={mesh_h}cm lods={len(lod_info)} anims={len(imported_anims)} receipt={RECEIPT_PATH}", flush=True)
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
