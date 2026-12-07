"""Headless UE 5.8 importer & SM6 POM + Normal + WPO Material builder for Wooden Buckler wood_material variants:
  1. tanned_leather_wrap (熟牛皮包覆) -> MI_WoodenBuckler_TannedHide
  2. ironwood_inlay      (铁木镶嵌)   -> MI_WoodenBuckler_Ironwood

Assets written (formal UE assets under /Game/Weapons/Shields/WoodenBuckler20261128/ -> F:/FPSGAMEData/Content/):
  * Textures/Materials/T_WoodenBuckler_TannedHide_{BaseColor,ORM,Normal,Height}
  * Textures/Materials/T_WoodenBuckler_Ironwood_{BaseColor,ORM,Normal,Height}
  * Materials/M_WoodenBuckler_WoodSurfaceMaster   (Local-Space 2:1 Planar 16-step SM6 POM + 4-step Self-Shadow +
                                                   Gram-Schmidt World-Space DirectX Normal + Edge-Locked WPO micro-relief)
  * Materials/MI_WoodenBuckler_TannedHide
  * Materials/MI_WoodenBuckler_Ironwood

Production receipt:
  F:/FPSGAMEData/ArtProduction/WoodenBucklerWoodMaterials20261206/import_receipt.json
"""
import hashlib
import json
from pathlib import Path
import unreal as u

SRC_TEX_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\Textures\Materials")
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerWoodMaterials20261206")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/Shields/WoodenBuckler20261128"
TEX_DEST = f"{PKG_ROOT}/Textures/Materials"
MAT_DEST = f"{PKG_ROOT}/Materials"
REVISION = "WoodenBucklerWoodMaterials20261206-v2-SilverWalnut"

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary
M = u.MaterialEditingLibrary

receipt = {
    "revision": REVISION,
    "complete": False,
    "textures": {},
    "master_material": "",
    "material_instances": {},
    "stats": {},
    "source_sha256": {},
    "assets": [],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def save_asset(asset):
    if not asset or not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed to save asset: {asset}")
    p = asset.get_path_name()
    if p not in receipt["assets"]:
        receipt["assets"].append(p)


def import_texture(filepath: Path, dest_dir: str, asset_name: str, is_srgb: bool, comp, flip_green: bool = False):
    if not filepath.exists():
        raise RuntimeError(f"Missing texture source: {filepath}")
    receipt["source_sha256"][asset_name] = sha256_file(filepath)
    task = u.AssetImportTask()
    task.filename = str(filepath)
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    A.import_asset_tasks([task])
    tex = u.load_asset(f"{dest_dir}/{asset_name}")
    if not tex:
        raise RuntimeError(f"Texture import failed: {dest_dir}/{asset_name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
    tex.set_editor_property("max_texture_size", 4096)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN1)
    if comp == u.TextureCompressionSettings.TC_NORMALMAP:
        tex.set_editor_property("flip_green_channel", flip_green)
    E.set_metadata_tag(tex, "Shield.Revision", REVISION)
    E.set_metadata_tag(tex, "Shield.AuthorSource", str(filepath))
    save_asset(tex)
    u.log(f"BUCKLER_WOODMAT_TEX_SAVED {tex.get_path_name()} srgb={is_srgb} comp={comp}")
    return tex


def node(mat, cls_name: str, x: int = 0, y: int = 0, **props):
    n = M.create_material_expression(mat, getattr(u, "MaterialExpression" + cls_name), x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(src, dst, dst_pin: str = ""):
    n, out_pin = src if isinstance(src, tuple) else (src, "")
    if not M.connect_material_expressions(n, out_pin, dst, dst_pin):
        raise RuntimeError(f"Wire failed: {n.get_name()}.{out_pin} -> {dst.get_name()}.{dst_pin}")


def wire_out(src, prop_name: str):
    n, out_pin = src if isinstance(src, tuple) else (src, "")
    if not M.connect_material_property(n, out_pin, getattr(u.MaterialProperty, "MP_" + prop_name)):
        raise RuntimeError(f"Output wire failed: {n.get_name()}.{out_pin} -> MP_{prop_name}")


def make_custom(mat, desc: str, code: str, out_size: int, x: int, y: int, **inputs):
    n = node(
        mat,
        "Custom",
        x,
        y,
        description=desc,
        code=code,
        output_type=getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{out_size}"),
    )
    ins = []
    for k in inputs:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        ins.append(ci)
    n.set_editor_property("inputs", ins)
    for k, v in inputs.items():
        wire(v, n, k)
    return n


def build_master_material(default_tex: dict):
    mat_name = "M_WoodenBuckler_WoodSurfaceMaster"
    mat_path = f"{MAT_DEST}/{mat_name}"
    if E.does_asset_exist(mat_path):
        mat = u.load_asset(mat_path)
        M.delete_all_material_expressions(mat)
    else:
        E.make_directory(MAT_DEST)
        mat = A.create_asset(mat_name, MAT_DEST, u.Material, u.MaterialFactoryNew())

    # World-space normal computed from exact local planar (T, B, N) basis -> ZERO Meshy UV0 seams!
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    M.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

    # ---- Texture Parameters (swapped cleanly per Material Instance!) ----
    # CRITICAL: Height uses TC_DEFAULT + Linear Color (NEVER TC_Grayscale -> 100% SM6 clean!)
    p_hgt = node(mat, "TextureObjectParameter", -1200, 360, parameter_name="HeightTex", texture=default_tex["Height"],
                 sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    # ---- Scalar Tuning Parameters ----
    s_pom_scale = node(mat, "ScalarParameter", -1200, 620, parameter_name="HeightScale", default_value=0.022)
    s_nrm_str = node(mat, "ScalarParameter", -1200, 720, parameter_name="NormalStrength", default_value=1.20)
    s_shd_str = node(mat, "ScalarParameter", -1200, 820, parameter_name="ShadowStrength", default_value=0.42)
    s_rgh_mul = node(mat, "ScalarParameter", -1200, 920, parameter_name="RoughnessScale", default_value=1.00)
    s_met_mul = node(mat, "ScalarParameter", -1200, 1020, parameter_name="MetallicScale", default_value=1.00)
    s_alb_mul = node(mat, "ScalarParameter", -1200, 1120, parameter_name="AlbedoScale", default_value=1.00)
    s_wpo_cm = node(mat, "ScalarParameter", -1200, 1220, parameter_name="WpoHeightCm", default_value=0.00)
    s_em_str = node(mat, "ScalarParameter", -1200, 1320, parameter_name="EmissiveStrength", default_value=0.00)
    v_em_col = node(mat, "VectorParameter", -1200, 1420, parameter_name="EmissiveColor",
                    default_value=u.LinearColor(0.24, 0.70, 1.00, 1.0))

    # ---- Local-Space Coordinates (World -> Instance so 1P / 3P / Thrown / Workbench all lock 1:1!) ----
    wp_excl = node(mat, "WorldPosition", -1500, -40,
                   world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    local_pos = node(
        mat,
        "TransformPosition",
        -1220,
        -40,
        transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
        transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE,
    )
    wire(wp_excl, local_pos, "")

    vnorm_ws = node(mat, "VertexNormalWS", -1500, 120)
    local_norm = node(
        mat,
        "Transform",
        -1220,
        120,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_INSTANCE,
    )
    wire(vnorm_ws, local_norm, "")

    cam_ws = node(mat, "CameraVectorWS", -1500, 260)
    local_view = node(
        mat,
        "Transform",
        -1220,
        260,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_INSTANCE,
    )
    wire(cam_ws, local_view, "")

    # ---- 1. Pixel Shader: 16-Step Local-Space Steep POM + 4-Step Directional Micro Self-Shadow ----
    pom_hlsl = r"""
float3 N = normalize(LocalNormal);
float sgn = (N.x >= 0.0) ? 1.0 : -1.0;
float uCenter = (sgn > 0.0) ? 0.25 : 0.75;
float uMin = (sgn > 0.0) ? 0.002 : 0.502;
float uMax = (sgn > 0.0) ? 0.498 : 0.998;

float2 baseUV = float2(
    clamp(uCenter + (sgn * LocalPos.y / 48.0) * 0.48, uMin, uMax),
    clamp(0.50 - (LocalPos.z / 48.0) * 0.96, 0.002, 0.998)
);

float2 ddxUV = ddx(baseUV);
float2 ddyUV = ddy(baseUV);

float3 T = float3(0.0, sgn, 0.0);
float3 B = float3(0.0, 0.0, -1.0);
float3 FN = float3(sgn, 0.0, 0.0);

float rCm = length(LocalPos.yz);
float edgeFade = smoothstep(7.3, 9.0, rCm) * (1.0 - smoothstep(22.1, 23.25, rCm)) * smoothstep(0.32, 0.72, abs(N.x));

float3 V = normalize(LocalView);
float vDotN = max(0.30, abs(dot(V, FN)));
float2 uvAspect = float2(0.5, 1.0);
float2 viewTS = float2(dot(V, T), dot(V, B));
float2 maxOffset = (-viewTS / vDotN) * uvAspect * (HeightScale * edgeFade);

const int NumSteps = 16;
float layerStep = 1.0 / (float)NumSteps;
float curLayer = 1.0;
float2 curUV = baseUV - maxOffset * 0.50;
float2 deltaUV = maxOffset * layerStep;

float2 uvLo = float2(uMin, 0.002);
float2 uvHi = float2(uMax, 0.998);
float hCur = Texture2DSampleGrad(HeightTex, HeightTexSampler, clamp(curUV, uvLo, uvHi), ddxUV, ddyUV).r;
float hPrev = hCur;
float2 prevUV = curUV;
float prevLayer = curLayer;

[loop]
for (int i = 0; i < NumSteps; ++i)
{
    if (curLayer <= hCur) break;
    prevUV = curUV;
    prevLayer = curLayer;
    hPrev = hCur;
    curUV += deltaUV;
    curLayer -= layerStep;
    hCur = Texture2DSampleGrad(HeightTex, HeightTexSampler, clamp(curUV, uvLo, uvHi), ddxUV, ddyUV).r;
}

float afterD = hCur - curLayer;
float beforeD = prevLayer - hPrev;
float w = saturate(afterD / max(1e-5, afterD + beforeD));
float2 finalUV = clamp(lerp(curUV, prevUV, w), uvLo, uvHi);

float4 hHit4 = Texture2DSampleGrad(HeightTex, HeightTexSampler, finalUV, ddxUV, ddyUV);
float hHit = hHit4.r;
float emisMask = hHit4.g;
float2 lightDirUV = normalize(float2(0.52, -0.85)) * uvAspect * (HeightScale * 0.72 * edgeFade);
float occ = 0.0;
[unroll]
for (int s = 1; s <= 4; ++s)
{
    float f = (float)s * 0.25;
    float2 sUV = clamp(finalUV + lightDirUV * f, uvLo, uvHi);
    float hS = Texture2DSampleGrad(HeightTex, HeightTexSampler, sUV, ddxUV, ddyUV).r;
    occ = max(occ, saturate((hS - hHit - 0.045 * f) * 3.0));
}
float microShadow = 1.0 - occ * saturate(ShadowStrength);
return float4(finalUV.x, finalUV.y, microShadow, emisMask);
"""
    n_pom = make_custom(
        mat,
        "LocalPlanarPOM16",
        pom_hlsl,
        4,
        -860,
        200,
        LocalPos=local_pos,
        LocalNormal=local_norm,
        LocalView=local_view,
        HeightTex=p_hgt,
        HeightScale=s_pom_scale,
        ShadowStrength=s_shd_str,
    )

    uv_mask = node(mat, "ComponentMask", -620, 120, r=True, g=True, b=False, a=False)
    wire(n_pom, uv_mask, "")

    shd_mask = node(mat, "ComponentMask", -620, 260, r=False, g=False, b=True, a=False)
    wire(n_pom, shd_mask, "")

    emis_mask = node(mat, "ComponentMask", -620, 380, r=False, g=False, b=False, a=True)
    wire(n_pom, emis_mask, "")

    # ---- 2. Sample BaseColor, ORM, and DirectX Normal at POM-displaced UV ----
    s_bc = node(mat, "TextureSampleParameter2D", -360, -340, parameter_name="BaseColorTex",
                texture=default_tex["BaseColor"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv_mask, s_bc, "UVs")

    s_orm = node(mat, "TextureSampleParameter2D", -360, -60, parameter_name="ORMTex",
                 texture=default_tex["ORM"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv_mask, s_orm, "UVs")

    s_nrm = node(mat, "TextureSampleParameter2D", -360, 220, parameter_name="NormalTex",
                 texture=default_tex["Normal"], sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(uv_mask, s_nrm, "UVs")

    # BaseColor * AlbedoScale * lerp(1.0, MicroShadow, 0.55)
    bc_scaled = node(mat, "Multiply", -100, -340)
    wire((s_bc, "RGB"), bc_scaled, "A")
    wire(s_alb_mul, bc_scaled, "B")

    shd_lerp = node(mat, "LinearInterpolate", -100, -200, const_a=1.0, const_alpha=0.55)
    wire(shd_mask, shd_lerp, "B")

    bc_final = node(mat, "Multiply", 120, -300)
    wire(bc_scaled, bc_final, "A")
    wire(shd_lerp, bc_final, "B")
    wire_out(bc_final, "BASE_COLOR")

    # Ambient Occlusion = ORM.R * MicroShadow
    ao_final = node(mat, "Multiply", 120, -120)
    wire((s_orm, "R"), ao_final, "A")
    wire(shd_mask, ao_final, "B")
    wire_out(ao_final, "AMBIENT_OCCLUSION")

    # Roughness = saturate(ORM.G * RoughnessScale)
    rgh_mul = node(mat, "Multiply", -60, 10)
    wire((s_orm, "G"), rgh_mul, "A")
    wire(s_rgh_mul, rgh_mul, "B")
    rgh_sat = node(mat, "Saturate", 120, 10)
    wire(rgh_mul, rgh_sat, "")
    wire_out(rgh_sat, "ROUGHNESS")

    # Metallic = saturate(ORM.B * MetallicScale)
    met_mul = node(mat, "Multiply", -60, 120)
    wire((s_orm, "B"), met_mul, "A")
    wire(s_met_mul, met_mul, "B")
    met_sat = node(mat, "Saturate", 120, 120)
    wire(met_mul, met_sat, "")
    wire_out(met_sat, "METALLIC")

    # Restrained Arcane Emissive = HeightTex.G (POM-shifted) * EmissiveStrength * EmissiveColor (0.0 on leather/ironwood!)
    em_w = node(mat, "Multiply", -60, 740)
    wire(emis_mask, em_w, "A")
    wire(s_em_str, em_w, "B")
    em_col = node(mat, "Multiply", 120, 740)
    wire(em_w, em_col, "A")
    wire((v_em_col, "RGB"), em_col, "B")
    wire_out(em_col, "EMISSIVE_COLOR")

    # ---- 3. Gram-Schmidt Local-Space DirectX Normal -> World-Space Normal (ZERO UV0 seams!) ----
    nrm_hlsl = r"""
float3 N = normalize(LocalNormal);
float sgn = (N.x >= 0.0) ? 1.0 : -1.0;
float3 T0 = float3(0.0, sgn, 0.0);
float3 T = normalize(T0 - N * dot(T0, N));
float3 B0 = float3(0.0, 0.0, -1.0);
float3 B = normalize(B0 - N * dot(B0, N) - T * dot(B0, T));
float3 ts = float3(TSNormal.x * NormalStrength, TSNormal.y * NormalStrength, max(0.05, TSNormal.z));
return normalize(T * ts.x + B * ts.y + N * ts.z);
"""
    n_local_nrm = make_custom(
        mat,
        "LocalPlanarNormalWS",
        nrm_hlsl,
        3,
        -80,
        290,
        LocalNormal=local_norm,
        TSNormal=(s_nrm, "RGB"),
        NormalStrength=s_nrm_str,
    )
    n_world_nrm = node(
        mat,
        "Transform",
        160,
        290,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
    )
    wire(n_local_nrm, n_world_nrm, "")
    wire_out(n_world_nrm, "NORMAL")

    # ---- 4. Vertex Shader: Subtle Edge-Locked Local-Normal Micro-Relief Displacement (WPO) ----
    # Safely tapers to 0.0 at inner boss hole (R<=9.5cm) & outer iron rim (R>=22.2cm) -> zero rim/boss separation!
    wpo_hlsl = r"""
if (abs(WpoHeightCm) < 1e-4) return float3(0.0, 0.0, 0.0);
float3 N = normalize(LocalNormal);
float sgn = (N.x >= 0.0) ? 1.0 : -1.0;
float uCenter = (sgn > 0.0) ? 0.25 : 0.75;
float uMin = (sgn > 0.0) ? 0.002 : 0.502;
float uMax = (sgn > 0.0) ? 0.498 : 0.998;
float2 uv = float2(
    clamp(uCenter + (sgn * LocalPos.y / 48.0) * 0.48, uMin, uMax),
    clamp(0.50 - (LocalPos.z / 48.0) * 0.96, 0.002, 0.998)
);
float rCm = length(LocalPos.yz);
float edgeFade = smoothstep(9.5, 11.2, rCm) * (1.0 - smoothstep(21.4, 22.6, rCm)) * smoothstep(0.45, 0.80, abs(N.x));
float h = Texture2DSampleLevel(HeightTex, HeightTexSampler, uv, 0).r;
float disp = (h - 0.46) * WpoHeightCm * edgeFade;
return N * disp;
"""
    n_wpo_local = make_custom(
        mat,
        "LocalPlanarMicroWPO",
        wpo_hlsl,
        3,
        -80,
        560,
        LocalPos=local_pos,
        LocalNormal=local_norm,
        HeightTex=p_hgt,
        WpoHeightCm=s_wpo_cm,
    )
    n_wpo_world = node(
        mat,
        "Transform",
        160,
        560,
        transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_INSTANCE,
        transform_type=u.MaterialVectorCoordTransform.TRANSFORM_WORLD,
    )
    wire(n_wpo_local, n_wpo_world, "")
    wire_out(n_wpo_world, "WORLD_POSITION_OFFSET")

    M.layout_material_expressions(mat)
    M.recompile_material(mat)

    stats = M.get_statistics(mat)
    stat_dict = {
        "num_vertex_shader_instructions": int(getattr(stats, "num_vertex_shader_instructions", -1)),
        "num_pixel_shader_instructions": int(getattr(stats, "num_pixel_shader_instructions", -1)),
        "num_samplers": int(getattr(stats, "num_samplers", -1)),
        "num_pixel_texture_samples": int(getattr(stats, "num_pixel_texture_samples", -1)),
        "num_vertex_texture_samples": int(getattr(stats, "num_vertex_texture_samples", -1)),
    }
    receipt["stats"] = stat_dict
    u.log(f"BUCKLER_WOODMAT_MASTER_STATS {json.dumps(stat_dict)}")

    E.set_metadata_tag(mat, "Shield.Revision", REVISION)
    save_asset(mat)
    receipt["master_material"] = mat.get_path_name()
    u.log(f"BUCKLER_WOODMAT_MASTER_SAVED {mat.get_path_name()}")
    return mat


def create_material_instance(name: str, parent_mat, tex_map: dict, scalars: dict, vectors: dict = None):
    mi_path = f"{MAT_DEST}/{name}"
    if E.does_asset_exist(mi_path):
        mi = u.load_asset(mi_path)
    else:
        mi = A.create_asset(name, MAT_DEST, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    M.set_material_instance_parent(mi, parent_mat)
    M.clear_all_material_instance_parameters(mi)

    M.set_material_instance_texture_parameter_value(mi, "BaseColorTex", tex_map["BaseColor"])
    M.set_material_instance_texture_parameter_value(mi, "ORMTex", tex_map["ORM"])
    M.set_material_instance_texture_parameter_value(mi, "NormalTex", tex_map["Normal"])
    M.set_material_instance_texture_parameter_value(mi, "HeightTex", tex_map["Height"])

    for k, v in scalars.items():
        M.set_material_instance_scalar_parameter_value(mi, k, float(v))
    if vectors:
        for k, rgba in vectors.items():
            M.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*rgba))

    M.update_material_instance(mi)
    E.set_metadata_tag(mi, "Shield.Revision", REVISION)
    save_asset(mi)
    receipt["material_instances"][name] = mi.get_path_name()
    u.log(f"BUCKLER_WOODMAT_MI_SAVED {mi.get_path_name()} scalars={scalars}")
    return mi


def main():
    E.make_directory(TEX_DEST)
    E.make_directory(MAT_DEST)

    suites = {}
    for variant in ("TannedHide", "Ironwood", "SilverWalnut"):
        tmap = {}
        specs = [
            ("BaseColor", True, u.TextureCompressionSettings.TC_DEFAULT, False),
            ("ORM", False, u.TextureCompressionSettings.TC_MASKS, False),
            ("Normal", False, u.TextureCompressionSettings.TC_NORMALMAP, False),
            # CRITICAL: Height uses TC_DEFAULT (Linear Color), NEVER TC_GRAYSCALE!
            ("Height", False, u.TextureCompressionSettings.TC_DEFAULT, False),
        ]
        for suffix, is_srgb, comp, flip_g in specs:
            fname = f"T_WoodenBuckler_{variant}_{suffix}"
            tex = import_texture(SRC_TEX_DIR / f"{fname}.png", TEX_DEST, fname, is_srgb, comp, flip_g)
            tmap[suffix] = tex
            receipt["textures"][fname] = tex.get_path_name()
        suites[variant] = tmap

    master = build_master_material(suites["TannedHide"])

    create_material_instance(
        "MI_WoodenBuckler_TannedHide",
        master,
        suites["TannedHide"],
        {
            "HeightScale": 0.022,
            "NormalStrength": 1.25,
            "ShadowStrength": 0.45,
            "RoughnessScale": 1.00,
            "MetallicScale": 1.00,
            "AlbedoScale": 1.05,
            "WpoHeightCm": 0.14,
            "EmissiveStrength": 0.00,
        },
    )
    create_material_instance(
        "MI_WoodenBuckler_Ironwood",
        master,
        suites["Ironwood"],
        {
            "HeightScale": 0.028,
            "NormalStrength": 1.35,
            "ShadowStrength": 0.52,
            "RoughnessScale": 1.00,
            "MetallicScale": 1.00,
            "AlbedoScale": 1.05,
            "WpoHeightCm": 0.22,
            "EmissiveStrength": 0.00,
        },
    )
    create_material_instance(
        "MI_WoodenBuckler_SilverWalnut",
        master,
        suites["SilverWalnut"],
        {
            "HeightScale": 0.025,
            "NormalStrength": 1.30,
            "ShadowStrength": 0.48,
            "RoughnessScale": 1.00,
            "MetallicScale": 1.00,
            "AlbedoScale": 1.08,
            "WpoHeightCm": 0.18,
            "EmissiveStrength": 1.55,
        },
        vectors={
            "EmissiveColor": (0.24, 0.70, 1.00, 1.0),
        },
    )

    receipt["complete"] = True
    out_json = RECEIPT_DIR / "import_receipt.json"
    out_json.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"BUCKLER_WOODMAT_IMPORT_COMPLETE receipt={out_json}")


if __name__ == "__main__":
    main()
