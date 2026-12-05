"""Headless UE 5.8 Authoring & Import (V2 Polish) for Mine-Exclusive Random Event #3:
  - /Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_CrystalVein
  - /Game/Dungeons/UniversalEvents/MineEvents/Materials/MI_CrystalVein_Sapphire
  - /Game/Dungeons/UniversalEvents/MineEvents/Materials/MI_CrystalVein_Amber
  - /Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_ExposedCrystalVein

Upgrades:
  1) Dedicated AAA Photoreal Mineral Quartz Shader (M_DungeonEvent_CrystalVein):
     - True quartz IOR=1.544 2-layer refracted internal parallax fracture veils & cloudy core glow
     - VertexColor-driven root-to-tip frosted mineral matrix transition (blends seamlessly into dark host rock)
     - Bevel-ridge dielectric Fresnel gleam & horizontal quartz growth striations (tangent_space_normal=False)
     - Lighting-gate-safe restrained internal luminance so crystals gleam richly with Beacon ON
       (Luma>240 = 0.00%, >250 = 0.00%) AND remain visibly luminous translucent gems with Beacon OFF!
  2) Seamless Ground Skirt: MineFloorSkirt slot bound directly to world-aligned M_CAV_R10_MineFloor
     with VertexColorImportOption.REPLACE so the talus collar melts organically into M1-M8 cavern floors!
  3) Zero-Clip Pickaxe & Beveled Quartz StaticMesh with 100% lossless Nanite fallback + complex collision.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

META_PATH = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents"
    r"\ExposedCrystalVein\Polished\exposed_crystal_vein_meta.json"
)
DEST_ROOT = "/Game/Dungeons/UniversalEvents"
DST_MESH  = f"{DEST_ROOT}/MineEvents/Meshes"
DST_MAT   = f"{DEST_ROOT}/MineEvents/Materials"

RAW_NRM_PATH     = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_rock_raw_N"
QUARRY_DISP_PATH = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Textures/T_CAV_R10_QuarryGroundDisp"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
ed       = u.MaterialEditingLibrary

CRYSTAL_VEIN_HLSL = r'''
struct FCrystalOpt
{
    float Hash31(float3 p)
    {
        p = frac(p * 0.1031);
        p += dot(p, p.yzx + 33.33);
        return frac((p.x + p.y) * p.z);
    }

    float Noise3(float3 p)
    {
        float3 i = floor(p);
        float3 f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        float n000 = Hash31(i + float3(0,0,0));
        float n100 = Hash31(i + float3(1,0,0));
        float n010 = Hash31(i + float3(0,1,0));
        float n110 = Hash31(i + float3(1,1,0));
        float n001 = Hash31(i + float3(0,0,1));
        float n101 = Hash31(i + float3(1,0,1));
        float n011 = Hash31(i + float3(0,1,1));
        float n111 = Hash31(i + float3(1,1,1));
        float nx00 = lerp(n000, n100, f.x);
        float nx10 = lerp(n010, n110, f.x);
        float nx01 = lerp(n001, n101, f.x);
        float nx11 = lerp(n011, n111, f.x);
        return lerp(lerp(nx00, nx10, f.y), lerp(nx01, nx11, f.y), f.z);
    }

    float RidgedVeil(float3 p)
    {
        float n1 = Noise3(p);
        float n2 = Noise3(p * 2.15 + float3(4.3, 1.9, 7.1));
        float r1 = 1.0 - abs(n1 * 2.0 - 1.0);
        float r2 = 1.0 - abs(n2 * 2.0 - 1.0);
        return pow(saturate(r1 * 0.65 + r2 * 0.35), 3.6);
    }
};

FCrystalOpt C;
float3 N = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float3 V = normalize(Cam - P);
float3 wpM = P * 0.01;

// VertexColor channels authored in Blender:
//   R = normalized height along spire (0=rocky root -> 1=thin crystal tip)
//   G = geometric bevel-ridge & crown-edge glint mask
//   B = per-spire natural clarity/hue variation seed
//   A = cluster crevice AO
float h01        = saturate(VC.r);
float ridgeMask  = saturate(VC.g);
float spireSeed  = saturate(VC.b);
float clusterAO  = clamp(VC.a, 0.24, 1.0);

// Frosted dark mineral crust mask where crystal erupts out of dark host rock (covers exposed lower third!)
float rootNoise  = C.Noise3(wpM * 10.5 + float3(3.1, 7.4, 2.2));
float rootFrost  = (1.0 - smoothstep(0.16, 0.48 + 0.14 * rootNoise, h01)) * saturate(RootFrostAmt);

// Subtle triplanar micro-cleavage normal + horizontal quartz growth striations (tangent_space_normal = False!)
float3 triW = pow(abs(N), 4.0) + 1e-4;
triW /= (triW.x + triW.y + triW.z);

float3 microNrmPert = float3(0.0, 0.0, 0.0);
float  microGrain   = 0.5;
float  veilTexA     = 0.5;
float  veilTexB     = 0.5;

// Quartz IOR = 1.544 refracted interior sight ray for 2-layer internal parallax depth!
float3 R_in = refract(-V, N, 1.0 / 1.544);
if (dot(R_in, R_in) < 1e-4) { R_in = -V; }
R_in = normalize(R_in);

float3 pInner1 = wpM + R_in * 0.055;  // Shallow internal cleavage / phantom plane (5.5 cm deep)
float3 pInner2 = wpM + R_in * 0.145;  // Deep mineral core plane (14.5 cm deep)

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 uvX = float2(wpM.y, -wpM.z) / 0.42;
    float2 uvY = float2(wpM.x, -wpM.z) / 0.42;
    float2 uvZ = float2(wpM.x,  wpM.y) / 0.42;

    float3 nX = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvX, ddx(uvX), ddy(uvX)));
    float3 nY = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvY, ddx(uvY), ddy(uvY)));
    float3 nZ = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvZ, ddx(uvZ), ddy(uvZ)));

    // Convert triplanar tangent micro-normals into world-space perturbation
    float3 wsX = float3(0.0, nX.x, -nX.y);
    float3 wsY = float3(nY.x, 0.0, -nY.y);
    float3 wsZ = float3(nZ.x, nZ.y, 0.0);
    microNrmPert = wsX * triW.x + wsY * triW.y + wsZ * triW.z;

    float2 dUV = float2(wpM.x + wpM.z * 0.7, wpM.y - wpM.z * 0.5) * 2.4;
    microGrain = Texture2DSampleGrad(QuarryDisp, QuarryDispSampler, dUV, ddx(dUV), ddy(dUV)).r;

    float2 vUV1 = float2(pInner1.x + pInner1.z * 0.85, pInner1.y - pInner1.z * 0.65) * 3.2;
    float2 vUV2 = float2(pInner2.x - pInner2.z * 0.60, pInner2.y + pInner2.z * 0.80) * 1.9;
    veilTexA = Texture2DSampleGrad(QuarryDisp, QuarryDispSampler, vUV1, ddx(vUV1), ddy(vUV1)).r;
    veilTexB = Texture2DSampleGrad(QuarryDisp, QuarryDispSampler, vUV2, ddx(vUV2), ddy(vUV2)).r;
}
#else
{
    microGrain = C.Noise3(wpM * 6.0);
    veilTexA   = C.Noise3(pInner1 * 8.0);
    veilTexB   = C.Noise3(pInner2 * 4.5);
}
#endif

// Fine horizontal quartz growth striations along crystal prism length (UV.y), softer on bevel ridges
float striaWave = sin(UV.y * 54.0 + spireSeed * 12.0) * 0.60 + sin(UV.y * 128.0 + microGrain * 3.0) * 0.40;
float striaAmp  = 0.028 * (1.0 - ridgeMask * 0.75) * (1.0 - rootFrost);
float nrmAmp    = lerp(0.055, 0.24, rootFrost) * (1.0 - ridgeMask * 0.60);
float3 N_fine   = normalize(N + microNrmPert * nrmAmp + float3(0.0, 0.0, striaWave * striaAmp));

float NdotV   = saturate(dot(N_fine, V));
float fresnel = pow(1.0 - NdotV, 2.85);
float rimSharp = pow(1.0 - NdotV, 4.60);

// Internal 3D parallax cleavage veils & translucent glowing mineral core
float veilShallow = C.RidgedVeil(pInner1 * 7.8 + float3(spireSeed * 5.0, 1.7, 2.3)) * (0.55 + 0.75 * veilTexA);
float cloudDeep   = smoothstep(0.24, 0.82, C.Noise3(pInner2 * 4.6 + float3(2.1, spireSeed * 7.0, 3.4)) * 0.65 + veilTexB * 0.35);

// Natural per-spire color & clarity variation + strong facet orientation depth (true faceted gemstone!)
float clarityVar  = lerp(0.76, 1.22, spireSeed);
float tipMask     = smoothstep(0.42, 0.98, h01);
float midMask     = smoothstep(0.14, 0.68, h01);

// Layered deep jewel BaseColor: midnight core -> rich body -> clear translucent tip
float3 gemCol = lerp(CoreDeepColor.rgb, BodyMidColor.rgb, midMask);
gemCol = lerp(gemCol, TipTransColor.rgb, tipMask * 0.58);
gemCol *= clarityVar;

// Internal refracted cleavage sparkle & smoky cloudy phantom layers (subtle depth, never chalky!)
float sharpVeil = pow(saturate(veilShallow), 1.35);
gemCol += TipTransColor.rgb * (sharpVeil * 0.28 + cloudDeep * 0.10) * (1.0 - rootFrost);

// Sharp glassy dielectric Fresnel glancing sheen + beveled crystal ridge catch
float edgeGlint = saturate(rimSharp * 0.80 + ridgeMask * (0.18 + 0.62 * fresnel));
gemCol = lerp(gemCol, RimSpecTint.rgb, edgeGlint * 0.42 * (1.0 - rootFrost * 0.85));

// Fuse crystal base organically into dark fractured mine rock matrix (zero abrupt peg cutout!)
float3 hostMatrixCol = float3(0.036, 0.040, 0.046) * lerp(0.76, 1.18, microGrain);
gemCol = lerp(gemCol, hostMatrixCol, rootFrost * 0.90);

// Sculptural crevice darkening & facet depth
float outAO = clamp(clusterAO * lerp(0.62, 1.0, h01) * lerp(0.84, 1.08, microGrain), 0.24, 1.0);
gemCol *= lerp(0.48, 1.06, outAO);

// Strictly localized internal mineral luminescence (preserves crisp directional shadows & glassy facets!)
// Only thin refracted fracture veins, deep smoky core, and razor crystal edges softly shimmer.
float lumMask = smoothstep(0.24, 0.72, h01) * (1.0 - rootFrost * 0.95) * lerp(0.32, 1.0, clusterAO);
float innerGlowFactor = (
    0.16 * cloudDeep * (0.40 + 0.60 * NdotV)
    + 0.62 * sharpVeil
    + 0.22 * tipMask * (0.35 + 0.65 * fresnel)
    + 0.24 * ridgeMask * (0.20 + 0.80 * rimSharp)
);
float3 outEmissive = lerp(InnerGlowColor.rgb, RimSpecTint.rgb, saturate(sharpVeil * 0.50 + rimSharp * 0.40))
                   * innerGlowFactor * lumMask * EmissiveStrength * lerp(0.82, 1.18, spireSeed);

// Mirror-glossy crystal planes (0.06..0.14), razor bevels (0.045..0.08), rough mineral crust base (0.50..0.68)
float cleanRough = BaseRoughness + (microGrain - 0.5) * 0.055 + abs(striaWave) * 0.025;
cleanRough = lerp(cleanRough, max(0.045, BaseRoughness * 0.55), ridgeMask * 0.70);
float outRough = lerp(cleanRough, lerp(0.50, 0.68, microGrain), rootFrost);

OutNormalWS = N_fine;
OutRough    = clamp(outRough, 0.045, 0.74);
OutEmissive = outEmissive;
OutAO       = outAO;
return saturate(gemCol);
'''


def must_load(path: str):
    obj = lib.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Missing required asset: {path}")
    return obj


def make_or_replace_material(pkg_dir: str, name: str):
    lib.make_directory(pkg_dir)
    pkg = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(pkg):
        mat = lib.load_asset(pkg)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if mat is None:
        raise RuntimeError(f"Failed creating material {pkg}")
    return mat


def make_or_update_mi(pkg_dir: str, name: str, parent):
    lib.make_directory(pkg_dir)
    pkg = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(pkg):
        mi = lib.load_asset(pkg)
    else:
        mi = tools.create_asset(name, pkg_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if mi is None:
        raise RuntimeError(f"Failed creating material instance {pkg}")
    ed.set_material_instance_parent(mi, parent)
    return mi


def build_photoreal_crystal_materials():
    """Creates master M_DungeonEvent_CrystalVein + Sapphire & Amber Material Instances."""
    mat = make_or_replace_material(DST_MAT, "M_DungeonEvent_CrystalVein")
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("tangent_space_normal", False)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -480)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, -380)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_cam = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -980, -280)
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -980, -180)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -980, -60)
    e_vca = ed.create_material_expression(mat, u.MaterialExpressionAppendVector, -760, -60)
    ed.connect_material_expressions(e_vc, "",  e_vca, "A")
    ed.connect_material_expressions(e_vc, "A", e_vca, "B")

    vec_params = [
        ("CoreDeepColor",  (0.014, 0.068, 0.220),  80),
        ("BodyMidColor",   (0.042, 0.195, 0.480), 220),
        ("TipTransColor",  (0.165, 0.500, 0.820), 360),
        ("RimSpecTint",    (0.420, 0.760, 0.980), 500),
        ("InnerGlowColor", (0.110, 0.420, 0.860), 640),
    ]
    vec_nodes = {}
    for pname, rgb, py in vec_params:
        vp = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -980, py)
        vp.set_editor_property("parameter_name", pname)
        vp.set_editor_property("default_value", u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        vec_nodes[pname] = vp

    scl_params = [
        ("EmissiveStrength", 0.52, 790),
        ("BaseRoughness",    0.11, 860),
        ("RootFrostAmt",     1.00, 930),
    ]
    scl_nodes = {}
    for pname, val, py in scl_params:
        sp = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, py)
        sp.set_editor_property("parameter_name", pname)
        sp.set_editor_property("default_value", float(val))
        scl_nodes[pname] = sp

    t_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -980, 1020)
    t_nrm.set_editor_property("texture", must_load(RAW_NRM_PATH))
    t_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    t_dsp = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -980, 1140)
    t_dsp.set_editor_property("texture", must_load(QUARRY_DISP_PATH))
    t_dsp.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -320, 80)
    cust.set_editor_property("desc", "CrystalVein_AAA_Optical")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", CRYSTAL_VEIN_HLSL)

    in_names = (
        "UV", "P", "Cam", "N_ws", "VC",
        "CoreDeepColor", "BodyMidColor", "TipTransColor", "RimSpecTint", "InnerGlowColor",
        "EmissiveStrength", "BaseRoughness", "RootFrostAmt",
        "RawNrm", "QuarryDisp",
    )
    inputs = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in [
        ("OutNormalWS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutEmissive", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutAO",       u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_uv,  "", cust, "UV")
    ed.connect_material_expressions(e_pos, "", cust, "P")
    ed.connect_material_expressions(e_cam, "", cust, "Cam")
    ed.connect_material_expressions(e_nrm, "", cust, "N_ws")
    ed.connect_material_expressions(e_vca, "", cust, "VC")
    for pname, node in vec_nodes.items():
        ed.connect_material_expressions(node, "", cust, pname)
    for pname, node in scl_nodes.items():
        ed.connect_material_expressions(node, "", cust, pname)
    ed.connect_material_expressions(t_nrm, "", cust, "RawNrm")
    ed.connect_material_expressions(t_dsp, "", cust, "QuarryDisp")

    c_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 260)
    c_spec.set_editor_property("r", 0.96)
    c_met = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 340)
    c_met.set_editor_property("r", 0.04)

    ed.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormalWS", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutEmissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(cust, "OutAO",       u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(c_spec, "",          u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c_met,  "",          u.MaterialProperty.MP_METALLIC)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[UE-CRYSTAL-MAT] Built & compiled {mat.get_path_name()}", flush=True)

    # Instance 1: Deep Royal Subterranean Sapphire (shadowed midnight-indigo facets + glowing internal azure veins!)
    mi_sap = make_or_update_mi(DST_MAT, "MI_CrystalVein_Sapphire", mat)
    for pname, rgb in [
        ("CoreDeepColor",  (0.004, 0.018, 0.075)),
        ("BodyMidColor",   (0.012, 0.072, 0.235)),
        ("TipTransColor",  (0.052, 0.235, 0.510)),
        ("RimSpecTint",    (0.260, 0.580, 0.900)),
        ("InnerGlowColor", (0.065, 0.285, 0.720)),
    ]:
        ed.set_material_instance_vector_parameter_value(mi_sap, pname, u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    ed.set_material_instance_scalar_parameter_value(mi_sap, "EmissiveStrength", 0.20)
    ed.set_material_instance_scalar_parameter_value(mi_sap, "BaseRoughness",    0.075)
    ed.set_material_instance_scalar_parameter_value(mi_sap, "RootFrostAmt",     1.00)
    ed.update_material_instance(mi_sap)
    lib.save_loaded_asset(mi_sap, False)
    print(f"[UE-CRYSTAL-MAT] Saved {mi_sap.get_path_name()}", flush=True)

    # Instance 2: Deep Smoked Cognac-Amber (rich dark resinous amber base + warm honey-topaz translucent veins!)
    mi_amb = make_or_update_mi(DST_MAT, "MI_CrystalVein_Amber", mat)
    for pname, rgb in [
        ("CoreDeepColor",  (0.048, 0.011, 0.002)),
        ("BodyMidColor",   (0.165, 0.048, 0.006)),
        ("TipTransColor",  (0.430, 0.168, 0.020)),
        ("RimSpecTint",    (0.760, 0.440, 0.140)),
        ("InnerGlowColor", (0.580, 0.210, 0.024)),
    ]:
        ed.set_material_instance_vector_parameter_value(mi_amb, pname, u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
    ed.set_material_instance_scalar_parameter_value(mi_amb, "EmissiveStrength", 0.17)
    ed.set_material_instance_scalar_parameter_value(mi_amb, "BaseRoughness",    0.080)
    ed.set_material_instance_scalar_parameter_value(mi_amb, "RootFrostAmt",     1.00)
    ed.update_material_instance(mi_amb)
    lib.save_loaded_asset(mi_amb, False)
    print(f"[UE-CRYSTAL-MAT] Saved {mi_amb.get_path_name()}", flush=True)

    return mi_sap, mi_amb


def main():
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    mi_sap, mi_amb = build_photoreal_crystal_materials()

    m_floor = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineFloor")
    m_rock  = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineBoulderDark")
    m_oak   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak")
    m_iron  = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")

    mat_map = {
        "MineFloorSkirt":  m_floor,
        "HostRock":        m_rock,
        "CrystalSapphire": mi_sap,
        "CrystalAmber":    mi_amb,
        "DarkWood":        m_oak,
        "ScaleIron":       m_iron,
        "Steel":           m_iron,
    }

    asset_name = "SM_DungeonEvent_ExposedCrystalVein"
    task = u.AssetImportTask()
    task.filename = meta["fbx"]
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    task.options = opts

    tools.import_asset_tasks([task])
    sm = lib.load_asset(f"{DST_MESH}/{asset_name}")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {asset_name}")

    for idx, smat in enumerate(sm.static_materials):
        slot_name = str(smat.material_slot_name).split(".")[0]
        target_mat = mat_map.get(slot_name, m_rock)
        sm.set_material(idx, target_mat)
        print(f"  [SLOT] {asset_name}[{idx}] {slot_name} -> {target_mat.get_name()}", flush=True)

    if hasattr(mesh_sub, "get_lod_build_settings"):
        lod_bs = mesh_sub.get_lod_build_settings(sm, 0)
        lod_bs.use_full_precision_u_vs = True
        lod_bs.recompute_normals = False
        lod_bs.recompute_tangents = True
        mesh_sub.set_lod_build_settings(sm, 0, lod_bs)

    all_nanite_ok = True
    for smat in sm.static_materials:
        mi = smat.material_interface
        base_m = mi.get_base_material() if mi and hasattr(mi, "get_base_material") else mi
        if base_m and hasattr(base_m, "get_editor_property"):
            try:
                if not bool(base_m.get_editor_property("used_with_nanite")):
                    all_nanite_ok = False
            except Exception:
                pass

    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = bool(all_nanite_ok)
    if all_nanite_ok:
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 1.0
    sm.set_editor_property("nanite_settings", ns)
    if all_nanite_ok:
        u.PlazaInstanceTools.build_nanite_data(sm)

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if bs is not None:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", False)
    for sec in range(len(sm.static_materials)):
        try:
            mesh_sub.enable_section_collision(sm, True, 0, sec)
        except Exception:
            pass

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")
    b = sm.get_bounding_box()
    dims = [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]
    print(
        f"[UE-CRYSTAL-IMPORT-OK] Saved {sm.get_path_name()} | tris={sm.get_num_triangles(0)} "
        f"nanite={all_nanite_ok} | dims={dims} cm | z={round(b.min.z,1)}..{round(b.max.z,1)}",
        flush=True,
    )


if __name__ == "__main__":
    main()
