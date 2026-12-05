"""UE 5.8 Headless 4K World-Space Triplanar Karst Material Author & OpenVDB Cavern Shell Importer.

Authors:
  - /Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst
    Zero-seam, zero-stretch, world-space triplanar 4K karst limestone & slate shader driven by
    OpenVDB baked geological vertex colors (R=capillary dampness, G=concave crevice AO,
    B=convex limestone ridge wear, A=smooth 3-room biome blend 0.0=Camp -> 0.5=Split -> 1.0=Mine01).
    Uses tangent_space_normal=False (exact world-space orthogonal normal perturbation -> ZERO UV/tangent
    seam kinks across the entire 103m x 112m continuous 3-room cavern!).

Imports (Non-Nanite, VertexColor=REPLACE, CTF_USE_COMPLEX_AS_SIMPLE, strict <=1.5 cm bounds assert):
  - /Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Meshes/SM_CAV_VDB_Room1_Camp
  - /Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Meshes/SM_CAV_VDB_Room2_Split
  - /Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Meshes/SM_CAV_VDB_Room3_Mine01
  + Also refreshes SM_CAV_R9_FissureChains (re-spanned to exact VDB Crystal Fissure walls!).
"""
import json
from pathlib import Path
import unreal as u

VDB_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/VDB_CavernShell")
R9_SRC   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R9_SplitRoom")

VDB_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell"
VDB_MAT  = f"{VDB_BASE}/Materials"
VDB_MESH = f"{VDB_BASE}/Meshes"
R9_MESH  = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R9_SplitRoom/Meshes"

# 100% verified seamless tileable 4K scanned rock textures already resident in project (0 new VRAM textures!)
KARST_TEX = {
    "cliff_c":   "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffColor",
    "cliff_n":   "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffNormal",
    "cliff_arh": "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffARH",
    "dark_c":    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_B",
    "dark_n":    "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_N",
    "dark_orm":  "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_ORM",
    "raw_n":     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_rock_raw_N",
    "stony_c":   "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyColor",
    "stony_n":   "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyNormal",
    "stony_arh": "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyARH",
}

VDB_TRIPLANAR_HLSL = r'''
struct FVdbKarst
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

    float2x2 Rot2(float a)
    {
        float s = sin(a), c = cos(a);
        return float2x2(c, -s, s, c);
    }
};

FVdbKarst K;
float3 N = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float3 wpM = P * 0.01;
float distCam = length(P - Cam);

// OpenVDB baked geological vertex channels (LINEAR RGBA):
//   R = Capillary floor/water dampness (0..145cm above floor)
//   G = Exact geometric concave crevice / strata undercut AO
//   B = Protruding convex rock ridge highlight wear
//   A = Seamless 3-room biome blend (0.0=Scene1 Mossy Karst, 0.5=Split Slate, 1.0=Mine01 Charcoal Shale)
float dampVC  = saturate(VC.r);
float crevAO  = clamp(VC.g, 0.25, 1.0);
float ridgeVC = saturate(VC.b);
float biomeA  = saturate(VC.a);

// Multi-octave 3D world-space geological variation (100% tile-free across 100m cavern!)
float nHuge  = K.Noise3(wpM * 0.11 + float3(1.7, 4.3, 2.9));
float nMacro = K.Noise3(wpM * 0.29 + float3(8.2, 1.4, 6.1));
float nMid   = K.Noise3(wpM * 0.78 + float3(3.9, 11.5, 4.7));
float nFine  = K.Noise3(wpM * 2.35 + float3(14.1, 7.2, 9.8));
float var01  = 0.44 * nHuge + 0.34 * nMacro + 0.15 * nMid + 0.07 * nFine;

// Broken geological bedding coordinate matching VDB cleavage (avoids uniform horizontal rings!)
float zBedM = wpM.z + 0.11 * wpM.x - 0.08 * wpM.y + 1.85 * (nHuge - 0.5) + 0.55 * (nMacro - 0.5);
float strataBand = frac(zBedM / 1.42);
float strataBreak = smoothstep(0.22, 0.78, nMacro);
float strataCrease = (1.0 - smoothstep(0.0, 0.14, strataBand) * (1.0 - smoothstep(0.86, 1.0, strataBand))) * strataBreak;
float strataTone = lerp(0.90, 1.08, smoothstep(0.15, 0.65, strataBand) * strataBreak + 0.5 * (1.0 - strataBreak));

// Crisp triplanar weights (pow 5.5 keeps sharp rock faces distinct without muddy crossfades!)
float3 triW = pow(abs(N), 5.5) + 1e-4;
triW /= (triW.x + triW.y + triW.z);

// Slight domain-warped world-space UVs for horizontal bedding coherence & zero visual tiling!
float3 pWarp = wpM + float3(nMacro - 0.5, nMid - 0.5, (nHuge - 0.5) * 0.45) * 0.28;
float2 uvX_a = float2(pWarp.y, -zBedM) / 2.75;
float2 uvY_a = float2(pWarp.x, -zBedM) / 2.75;
float2 uvZ_a = float2(pWarp.x,  pWarp.y) / 2.75;

// Secondary rotated 5.1m dark cavern cliff layer (breaks any possible repetition on 25m walls!)
float2x2 rSec = K.Rot2(0.47);
float2 uvX_b = mul(rSec, float2(pWarp.y, -pWarp.z)) / 4.20 + float2(0.37, 0.19);
float2 uvY_b = mul(rSec, float2(pWarp.x, -pWarp.z)) / 4.20 + float2(0.61, 0.43);
float2 uvZ_b = mul(rSec, float2(pWarp.x,  pWarp.y)) / 4.20 + float2(0.23, 0.71);

// Fine 0.92m fractured limestone micro-crag normal detail (close-up tactile rock!)
float2 uvX_d = float2(wpM.y, -wpM.z) / 0.92;
float2 uvY_d = float2(wpM.x, -wpM.z) / 0.92;
float2 uvZ_d = float2(wpM.x,  wpM.y) / 0.92;

float3 cliffCol = float3(0.16, 0.16, 0.15);
float3 cliffARH = float3(0.82, 0.86, 0.50);
float3 darkCol  = float3(0.09, 0.09, 0.09);
float3 darkORM  = float3(0.80, 0.84, 0.0);
float3 mossCol  = float3(0.11, 0.14, 0.09);
float3 mossARH  = float3(0.82, 0.88, 0.50);
float3 pertWS   = float3(0.0, 0.0, 0.0);

float nearFade = 1.0 - smoothstep(650.0, 2100.0, distCam);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gxXa = ddx(uvX_a), gyXa = ddy(uvX_a);
    float2 gxYa = ddx(uvY_a), gyYa = ddy(uvY_a);
    float2 gxZa = ddx(uvZ_a), gyZa = ddy(uvZ_a);

    float3 cXa = Texture2DSampleGrad(CliffCol, CliffColSampler, uvX_a, gxXa, gyXa).rgb;
    float3 cYa = Texture2DSampleGrad(CliffCol, CliffColSampler, uvY_a, gxYa, gyYa).rgb;
    float3 cZa = Texture2DSampleGrad(CliffCol, CliffColSampler, uvZ_a, gxZa, gyZa).rgb;
    cliffCol = cXa * triW.x + cYa * triW.y + cZa * triW.z;

    float3 aXa = Texture2DSampleGrad(CliffARH, CliffARHSampler, uvX_a, gxXa, gyXa).rgb;
    float3 aYa = Texture2DSampleGrad(CliffARH, CliffARHSampler, uvY_a, gxYa, gyYa).rgb;
    float3 aZa = Texture2DSampleGrad(CliffARH, CliffARHSampler, uvZ_a, gxZa, gyZa).rgb;
    cliffARH = aXa * triW.x + aYa * triW.y + aZa * triW.z;

    float3 nXa = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, uvX_a, gxXa, gyXa));
    float3 nYa = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, uvY_a, gxYa, gyYa));
    float3 nZa = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, uvZ_a, gxZa, gyZa));

    float2 gxXb = ddx(uvX_b), gyXb = ddy(uvX_b);
    float2 gxYb = ddx(uvY_b), gyYb = ddy(uvY_b);
    float2 gxZb = ddx(uvZ_b), gyZb = ddy(uvZ_b);

    float3 dXa = Texture2DSampleGrad(DarkCol, DarkColSampler, uvX_b, gxXb, gyXb).rgb;
    float3 dYa = Texture2DSampleGrad(DarkCol, DarkColSampler, uvY_b, gxYb, gyYb).rgb;
    float3 dZa = Texture2DSampleGrad(DarkCol, DarkColSampler, uvZ_b, gxZb, gyZb).rgb;
    darkCol = dXa * triW.x + dYa * triW.y + dZa * triW.z;

    float3 oXa = Texture2DSampleGrad(DarkORM, DarkORMSampler, uvX_b, gxXb, gyXb).rgb;
    float3 oYa = Texture2DSampleGrad(DarkORM, DarkORMSampler, uvY_b, gxYb, gyYb).rgb;
    float3 oZa = Texture2DSampleGrad(DarkORM, DarkORMSampler, uvZ_b, gxZb, gyZb).rgb;
    darkORM = oXa * triW.x + oYa * triW.y + oZa * triW.z;

    float3 dnX = UnpackNormalMap(Texture2DSampleGrad(DarkNrm, DarkNrmSampler, uvX_b, gxXb, gyXb));
    float3 dnY = UnpackNormalMap(Texture2DSampleGrad(DarkNrm, DarkNrmSampler, uvY_b, gxYb, gyYb));
    float3 dnZ = UnpackNormalMap(Texture2DSampleGrad(DarkNrm, DarkNrmSampler, uvZ_b, gxZb, gyZb));
    dnX.xy = mul(transpose(rSec), dnX.xy);
    dnY.xy = mul(transpose(rSec), dnY.xy);
    dnZ.xy = mul(transpose(rSec), dnZ.xy);

    // Fine close-up micro-fracture rock normals
    float3 fnX = float3(0,0,1), fnY = float3(0,0,1), fnZ = float3(0,0,1);
    [branch] if (nearFade > 0.02)
    {
        fnX = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvX_d, ddx(uvX_d), ddy(uvX_d)));
        fnY = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvY_d, ddx(uvY_d), ddy(uvY_d)));
        fnZ = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvZ_d, ddx(uvZ_d), ddy(uvZ_d)));
    }

    // Subtle mossy stone soil on upward ledges (stronger in Scene 1, quiet in Mine Room 01)
    float2 uvM = wpM.xy / 2.20;
    mossCol = Texture2DSampleGrad(StonyCol, StonyColSampler, uvM, ddx(uvM), ddy(uvM)).rgb;
    mossARH = Texture2DSampleGrad(StonyARH, StonyARHSampler, uvM, ddx(uvM), ddy(uvM)).rgb;
    float3 mNrm = UnpackNormalMap(Texture2DSampleGrad(StonyNrm, StonyNrmSampler, uvM, ddx(uvM), ddy(uvM)));

    float darkMixN = saturate(0.32 + 0.34 * biomeA + 0.24 * (nMacro - 0.5));
    float2 xyX = lerp(nXa.xy, dnX.xy, darkMixN) * 1.15 + fnX.xy * (0.46 * nearFade);
    float2 xyY = lerp(nYa.xy, dnY.xy, darkMixN) * 1.15 + fnY.xy * (0.46 * nearFade);
    float2 xyZ = lerp(nZa.xy, dnZ.xy, darkMixN) * 1.15 + fnZ.xy * (0.46 * nearFade);

    float upMossW = smoothstep(0.54, 0.86, N.z) * (1.0 - 0.88 * biomeA) * saturate(0.45 + 0.55 * nMid);
    xyZ = lerp(xyZ, mNrm.xy * 0.95, upMossW * 0.55);

    pertWS = triW.x * float3(0.0, xyX.x, -xyX.y)
           + triW.y * float3(xyY.x, 0.0, -xyY.y)
           + triW.z * float3(xyZ.x, xyZ.y, 0.0);
}
#else
{
    cliffCol = Texture2DSampleLevel(CliffCol, CliffColSampler, uvX_a, 2.0).rgb * triW.x
             + Texture2DSampleLevel(CliffCol, CliffColSampler, uvY_a, 2.0).rgb * triW.y
             + Texture2DSampleLevel(CliffCol, CliffColSampler, uvZ_a, 2.0).rgb * triW.z;
    darkCol  = Texture2DSampleLevel(DarkCol,  DarkColSampler,  uvX_b, 2.0).rgb * triW.x
             + Texture2DSampleLevel(DarkCol,  DarkColSampler,  uvY_b, 2.0).rgb * triW.y
             + Texture2DSampleLevel(DarkCol,  DarkColSampler,  uvZ_b, 2.0).rgb * triW.z;
}
#endif

// Remove any component parallel to geometric normal -> GUARANTEED outward/inward-safe world normal!
pertWS -= N * dot(pertWS, N);
float3 outNormalWS = normalize(N + pertWS * 1.32);

// 1) Blend Primary Quarry Limestone Strata & Dark Cavern Cliff Rock smoothly across 3 rooms
float darkWeight = saturate(0.24 + 0.44 * biomeA + 0.28 * (nMacro - 0.45));
float3 baseRock = lerp(cliffCol, darkCol, darkWeight);

// Desaturate slightly & calibrate exact room-by-room subterranean karst palette:
//   - Scene 1 (biomeA=0.0): authentic cool-warm White Cliffs damp limestone karst (crisp readability in camp & archway!)
//   - Split Room (biomeA=0.5): mineral cool-slate limestone (readable vaulted ceiling & 3 branch mouths!)
//   - Mine Room 01 (biomeA=1.0): rich dark charcoal-shale (harmonizes with dark weathered oak & crushed stone floor!)
float luma = dot(baseRock, float3(0.299, 0.587, 0.114));
float3 desatRock = lerp(baseRock, luma.xxx, lerp(0.22, 0.44, biomeA));

float3 tintR1 = float3(0.92, 0.94, 0.90);
float3 tintR2 = float3(0.76, 0.82, 0.88);
float3 tintR3 = float3(0.32, 0.31, 0.30);
float3 roomTint = (biomeA < 0.5)
    ? lerp(tintR1, tintR2, biomeA * 2.0)
    : lerp(tintR2, tintR3, (biomeA - 0.5) * 2.0);

float3 col = desatRock * roomTint * strataTone * lerp(0.76, 1.24, var01);

// Subtle sedimentary fracture crease darkening & protruding ridge limestone chisel wear!
col *= lerp(1.0, 0.72, strataCrease * 0.52);
col += float3(0.045, 0.046, 0.044) * ridgeVC * (0.65 + 0.35 * cliffARH.b) * lerp(1.0, 0.42, biomeA);

// 2) Subtle damp moss & mineral grit on upward-facing rock ledges (Scene 1 & Split Room ONLY — zero neon!)
float mossMask = smoothstep(0.54, 0.86, outNormalWS.z) * (1.0 - 0.90 * biomeA) * saturate(0.40 + 0.65 * nMid);
float3 mossTinted = mossCol * float3(0.46, 0.56, 0.42) * lerp(0.78, 1.15, nFine);
col = lerp(col, mossTinted, mossMask * 0.52);

// 3) Capillary Floor / Lake Water Wicking (VC.r + micro-noise -> authentic dark damp rock skirting!)
float wetMask = saturate(dampVC * (0.72 + 0.42 * nMid) * (1.0 - 0.18 * ridgeVC));
col = lerp(col, col * float3(0.54, 0.56, 0.58), wetMask * 0.72);

// 4) Geometric Concave Cavity / Crevice AO (VC.g * scan AO)
float scanAO = lerp(cliffARH.r, darkORM.r, darkWeight);
float outAO = clamp(crevAO * lerp(0.62, 1.0, scanAO) * lerp(1.0, 0.80, strataCrease), 0.24, 1.0);
col *= lerp(0.68, 1.02, outAO);

// 5) Physically grounded subterranean karst roughness (matte dry quarry strata 0.82-0.94, damp wet base 0.44-0.62)
float baseRough = lerp(cliffARH.g, darkORM.g, darkWeight);
float rough = lerp(0.74, 0.94, saturate(baseRough * 0.85 + 0.15 * (1.0 - nFine)));
rough = lerp(rough, 0.88, mossMask * 0.45);
rough = lerp(rough, clamp(rough * 0.56, 0.42, 0.62), wetMask * 0.82);

OutNormalWS = outNormalWS;
OutRough    = clamp(rough, 0.42, 0.96);
OutAO       = outAO;
return saturate(col);
'''

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def build_vdb_triplanar_karst_material():
    lib.make_directory(VDB_MAT)
    mpath = f"{VDB_MAT}/M_CAV_VDB_TriplanarKarst"
    if lib.does_asset_exist(mpath):
        mat = u.load_asset(mpath)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset("M_CAV_VDB_TriplanarKarst", VDB_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    # CRITICAL: World-space triplanar normals directly -> ZERO UV/tangent seam kinks on arbitrary 3D VDB topology!
    mat.set_editor_property("tangent_space_normal", False)
    for flag in ("used_with_instanced_static_meshes", "used_with_nanite"):
        try:
            mat.set_editor_property(flag, True)
        except Exception:
            pass

    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -900, -340)
    e_cam = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -900, -240)
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -900, -140)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -1080, -40)
    e_vca = ed.create_material_expression(mat, u.MaterialExpressionAppendVector, -900, -40)
    ed.connect_material_expressions(e_vc, "",  e_vca, "A")
    ed.connect_material_expressions(e_vc, "A", e_vca, "B")

    tex_inputs = [
        ("CliffCol", KARST_TEX["cliff_c"],   u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("CliffNrm", KARST_TEX["cliff_n"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("CliffARH", KARST_TEX["cliff_arh"], u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("DarkCol",  KARST_TEX["dark_c"],    u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("DarkNrm",  KARST_TEX["dark_n"],    u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("DarkORM",  KARST_TEX["dark_orm"],  u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("RawNrm",   KARST_TEX["raw_n"],     u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("StonyCol", KARST_TEX["stony_c"],   u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("StonyNrm", KARST_TEX["stony_n"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("StonyARH", KARST_TEX["stony_arh"], u.MaterialSamplerType.SAMPLERTYPE_MASKS),
    ]

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, -40)
    cust.set_editor_property("desc", "CAV_VDB_4K_TriplanarKarst")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", VDB_TRIPLANAR_HLSL)

    inputs = []
    for nm in ("P", "Cam", "N_ws", "VC") + tuple(k for k, _, _ in tex_inputs):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in [
        ("OutNormalWS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",       u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_pos, "", cust, "P")
    ed.connect_material_expressions(e_cam, "", cust, "Cam")
    ed.connect_material_expressions(e_nrm, "", cust, "N_ws")
    ed.connect_material_expressions(e_vca, "", cust, "VC")
    for idx, (nm, tpath, stype) in enumerate(tex_inputs):
        te = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -900, 60 + idx * 110)
        te.set_editor_property("texture", must_load(tpath))
        te.set_editor_property("sampler_type", stype)
        ed.connect_material_expressions(te, "", cust, nm)

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 120)
    e_spec.set_editor_property("r", 0.36)

    ed.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormalWS", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",       u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "",          u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-VDB] Built & compiled {mat.get_path_name()}")
    return mat


def import_static_mesh_checked(fbx_path: Path, dest_folder: str, asset_name: str, mat_map: dict,
                               expected_min, expected_max, import_vcols=True, enable_nanite=False):
    lib.make_directory(dest_folder)
    dest = f"{dest_folder}/{asset_name}"
    if lib.does_asset_exist(dest):
        lib.delete_asset(dest)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = bool(enable_nanite)
    sm_data.generate_lightmap_u_vs = False  # Real-time Lumen/Movable lighting; avoids 30s UV pack on 240k tris!
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.vertex_color_import_option = (
        u.VertexColorImportOption.REPLACE if import_vcols else u.VertexColorImportOption.IGNORE
    )

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = dest_folder
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    task.options = opts
    tools.import_asset_tasks([task])

    sm = u.load_asset(dest)
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {fbx_path} -> {dest}")

    for idx in range(len(sm.static_materials)):
        sname = str(sm.static_materials[idx].material_slot_name)
        bound = mat_map.get(sname)
        if not bound:
            for k, v in mat_map.items():
                if k in sname:
                    bound = v
                    break
        if not bound and len(mat_map) == 1:
            bound = next(iter(mat_map.values()))
        if bound:
            sm.set_material(idx, bound)
        else:
            raise RuntimeError(f"Unbound material slot '{sname}' on {asset_name}")

    try:
        mesh_sub.remove_collisions(sm)
    except Exception:
        pass
    n_sec = sm.get_num_sections(0) if hasattr(sm, "get_num_sections") else len(sm.static_materials)
    for si in range(n_sec):
        try:
            mesh_sub.enable_section_collision(sm, 0, si, True)
        except Exception:
            pass
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        try:
            bs.set_editor_property("double_sided_geometry", True)
        except Exception:
            pass
        sm.set_editor_property("body_setup", bs)
    try:
        sm.post_edit_change()
    except Exception:
        pass

    lib.save_loaded_asset(sm, False)

    b = sm.get_bounding_box()
    ue_min = [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)]
    ue_max = [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)]
    err = max(max(abs(ue_min[i] - expected_min[i]) for i in range(3)),
              max(abs(ue_max[i] - expected_max[i]) for i in range(3)))
    print(f"[MESH-VDB] {asset_name} | UE={ue_min}..{ue_max} | delta={err:.2f}cm | slots={len(sm.static_materials)}")
    if err > 1.5:
        raise RuntimeError(f"Bounds mismatch on {asset_name}: UE={ue_min}..{ue_max} vs Blender={expected_min}..{expected_max} (err={err:.2f}cm)")
    return sm.get_path_name()


def main():
    import os
    manifest = json.loads((VDB_SRC / "vdb-cavern-shell-manifest.json").read_text(encoding="utf-8"))
    mat_vdb = build_vdb_triplanar_karst_material()
    if os.environ.get("VDB_MAT_ONLY", "0") == "1":
        print("VDB_CAVERN_MAT_ONLY_OK")
        return

    only_chunks = {c.strip() for c in os.environ.get("VDB_CHUNKS_ONLY", "").split(",") if c.strip()}
    chunk_paths = {}
    for cname, meta in manifest["chunks"].items():
        if only_chunks and cname not in only_chunks and lib.does_asset_exist(f"{VDB_MESH}/{cname}"):
            sm_existing = u.load_asset(f"{VDB_MESH}/{cname}")
            chunk_paths[cname] = sm_existing.get_path_name()
            print(f"[MESH-VDB] Keeping unchanged chunk {cname}")
            continue
        chunk_paths[cname] = import_static_mesh_checked(
            Path(meta["fbx"]), VDB_MESH, cname,
            {"M_CAV_VDB_TriplanarKarst": mat_vdb},
            meta["min_cm"], meta["max_cm"],
            import_vcols=True, enable_nanite=False,
        )

    # Also refresh SM_CAV_R9_FissureChains (re-spanned to exact VDB Crystal Fissure walls in R9!)
    r9_plan_path = R9_SRC / "r9-split-room-plan.json"
    if r9_plan_path.exists():
        r9_plan = json.loads(r9_plan_path.read_text(encoding="utf-8"))
        fc_meta = r9_plan.get("kit_metas", {}).get("r9_fissure_chains")
        if fc_meta:
            mat_iron = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
            import_static_mesh_checked(
                Path(fc_meta["fbx"]), R9_MESH, fc_meta["name"],
                {"ScaleIron": mat_iron},
                fc_meta["min_cm"], fc_meta["max_cm"],
                import_vcols=False, enable_nanite=False,
            )

    cat = {
        "batch": "QuarryCavern-VDB-UnifiedWatertightShell",
        "material": mat_vdb.get_path_name(),
        "chunks": chunk_paths,
        "audit": manifest["audit"],
    }
    out_cat = VDB_SRC / "vdb-cavern-assets-catalog.json"
    out_cat.write_text(json.dumps(cat, indent=2), encoding="utf-8")
    print(f"VDB_CAVERN_IMPORT_OK -> {out_cat}")


if __name__ == "__main__":
    main()
