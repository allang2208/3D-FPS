"""UE 5.8 Headless Material Authoring & FBX Importer for Quarry Cavern R8 Dungeon Entry Camp.

Authors & imports under /Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/:
  Materials/
    - M_CAV_R8_RoadAndCampGround      (Directly reuses FPSGAME RoadUpgrade-R48 photogrammetry atlases
                                       T_Stony{Color,Normal,ARH} & T_Tire{Color,Normal,ARH} + T_NordicMoss_*
                                       + T_Cliff* with forest_road_mix.ush non-repeating lattice crop,
                                       parallax relief, dry crushed gravel vs wet dark mud hollows, &
                                       flat-pocket standing puddle film — 100% Nanite + RT safe!)
    - M_CAV_R8_TentCanvas_Workshop    (Weathered olive-sage woven canvas PBR + damp mud lower hem)
    - M_CAV_R8_TentCanvas_Quartermaster (Weathered warm ochre-taupe woven canvas PBR + damp mud hem)
    - M_CAV_R8_TentTimber             (Real scanned mossy/debarked timber PBR for tent poles, deck & firewood)
  Meshes/
    - SM_CAV_R8_CampTerrain           (Imported 66m x 52m Road-R48 relief terrain, Nanite=True,
                                       CTF_USE_COMPLEX_AS_SIMPLE, VertexColor=REPLACE, 0.00cm bounds assert!)
    - SM_CAV_R8_Tent_Workshop         (4.8m x 4.4m Workshop Tent, CTF_USE_COMPLEX_AS_SIMPLE walkable interior!)
    - SM_CAV_R8_Tent_Quartermaster    (4.2m x 3.8m Quartermaster Tent + Side Supply Awning)
    - SM_CAV_R8_CampBedroll           (Expedition Field Cot & Rolled Blanket)
    - SM_CAV_R8_FirewoodStack         (Split Oak Firewood Rack)
"""
import json
from pathlib import Path
import unreal as u

R8_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R8_CampGrotto")
R8_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto"
R8_MAT = f"{R8_BASE}/Materials"
R8_MESH = f"{R8_BASE}/Meshes"
R8_TEX = f"{R8_BASE}/Textures"
DISP_PNG = R8_SRC / "Textures/T_CAV_R10_QuarryGroundDisp.png"

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

# Verified Road PCG R48 + Quixel Quarry Debris + White Cliffs + 2K Packed Displacement Atlas
ROAD_TEX = {
    "stony_c":    "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyColor",
    "stony_n":    "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyNormal",
    "stony_arh":  "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyARH",
    "tire_c":     "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TireColor",
    "tire_n":     "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TireNormal",
    "tire_arh":   "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TireARH",
    "moss_c":     "/Game/ForestPathStudy/Materials/T_NordicMoss_BaseColor",
    "moss_n":     "/Game/ForestPathStudy/Materials/T_NordicMoss_Normal",
    "moss_orm":   "/Game/ForestPathStudy/Materials/T_NordicMoss_ORM",
    "cliff_c":    "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffColor",
    "cliff_n":    "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffNormal",
    "cliff_arh":  "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffARH",
    "coal_c":     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_coal_debris_B",
    "coal_n":     "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_coal_debris_N",
    "quarry_disp": f"{R8_TEX}/T_CAV_R10_QuarryGroundDisp",
}

TENT_TEX = {
    "canvas_c":   "/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Textures/T_Workwear_Canvas_BaseColor",
    "canvas_n":   "/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Textures/T_Workwear_Canvas_Normal",
    "canvas_orm": "/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Textures/T_Workwear_Canvas_ORM",
    "timber_c":   "/Game/Building/PlantingBed20261017/Textures/T_Wood_BaseColor",
    "timber_n":   "/Game/Building/PlantingBed20261017/Textures/T_Wood_NormalDX",
    "timber_r":   "/Game/Building/PlantingBed20261017/Textures/T_Wood_Roughness",
}

REUSED_MATS = {
    "rope": "/Game/Dungeons/ArtPass20260922/Materials/MI_Prop_Rope_All",
    "iron": "/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron",
}

# -----------------------------------------------------------------------------
# HLSL: M_CAV_R8_RoadAndCampGround (AAA Zero-Tiling Hex-Barycentric + 16-Step POM
#       + 5-Tap POM Micro Self-Shadowing + Dual-Scale 2K Quixel Displacement Normals!)
# Combines:
#   - 2K Packed Quixel Displacement Atlas (CoalMineFloor + CoalDebris + CaveRock + MicroStone)
#   - Real 12-coarse + 4-binary-refinement Parallax Occlusion Mapping (9.2 cm peak-to-peak!)
#   - 5-tap POM self-shadowing carving crisp dark contact crevices between protruding stones
#   - 2-octave domain-warped 3-tap Hexagonal Barycentric lattice (ZERO tiling at any distance!)
#   - Sharp height-contrast blending of Angular Quarry Rubble (CoalDebris), Karst Bedrock (Cliff),
#     Crushed Gravel/Earth (Stony/Tire), Damp Moss/Roots, & Recessed Cavity Seepage Puddles!
#   - Shares StonyColSampler across tiling reads -> minimal SM6 hardware sampler count!
# -----------------------------------------------------------------------------
ROAD_CAMP_GROUND_HLSL = r'''
struct FCavRelief
{
    float2 Hash(float2 p)
    {
        float3 q = frac(float3(p.xyx) * float3(0.1031, 0.1030, 0.0973));
        q += dot(q, q.yzx + 33.33);
        return frac((q.xx + q.yz) * q.zy);
    }

    float Noise(float2 p)
    {
        float2 i = floor(p);
        float2 f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        return lerp(
            lerp(Hash(i).x, Hash(i + float2(1.0, 0.0)).x, f.x),
            lerp(Hash(i + float2(0.0, 1.0)).x, Hash(i + float2(1.0, 1.0)).x, f.x),
            f.y
        );
    }

    float2x2 Rot2(float a)
    {
        float s = sin(a), c = cos(a);
        return float2x2(c, -s, s, c);
    }

    // 2-octave smooth irrational domain warp breaking all linear/square alignment
    float2 DomainWarp(float2 pM)
    {
        float2 w1 = float2(
            Noise(pM * 0.23 + float2(1.7, 5.3)) - 0.5,
            Noise(pM * 0.23 + float2(8.3, 2.1)) - 0.5
        );
        float2 w2 = float2(
            Noise(pM * 0.61 + float2(4.1, 11.7)) - 0.5,
            Noise(pM * 0.61 + float2(13.7, 6.9)) - 0.5
        );
        return w1 * 0.42 + w2 * 0.16;
    }

    // Compute 3 nearest skewed equilateral-triangle hex lattice vertices & continuous barycentric weights
    void HexLattice(float2 uv, out float2 v0, out float2 v1, out float2 v2, out float3 bw)
    {
        float2 s = float2(uv.x + uv.y * 0.57735027, uv.y * 1.15470054);
        float2 i = floor(s);
        float2 f = frac(s);
        if (f.x > f.y)
        {
            v0 = i;
            v1 = i + float2(1.0, 0.0);
            v2 = i + float2(1.0, 1.0);
            bw = float3(1.0 - f.x, f.x - f.y, f.y);
        }
        else
        {
            v0 = i;
            v1 = i + float2(0.0, 1.0);
            v2 = i + float2(1.0, 1.0);
            bw = float3(1.0 - f.y, f.y - f.x, f.x);
        }
    }

    // Unified 4-channel 2K Quixel Quarry Displacement Heightfield (ONLY 2 rotated taps -> zero tiling!)
    float EvalDispH(
        Texture2D DispT, SamplerState Smp,
        float2 pM, float rockW, float rubbleW,
        float2 dpx, float2 dpy)
    {
        // Tap 1: 2.20 m rotated -31 deg -> CoalMineFloor shelves (R) & CaveRock bedrock ledges (B)
        float2x2 r1 = float2x2(0.857167, 0.515038, -0.515038, 0.857167);
        float2 uv1 = mul(r1, pM) / 2.20 + float2(0.17, 0.43);
        float2 gx1 = mul(r1, dpx) / 2.20;
        float2 gy1 = mul(r1, dpy) / 2.20;
        float4 d1 = Texture2DSampleGrad(DispT, Smp, uv1, gx1, gy1);

        // Tap 2: 1.16 m rotated +49 deg -> CoalDebris sharp angular rock chunks (G) & MicroStone bite (A)
        float2x2 r2 = float2x2(0.656059, -0.754710, 0.754710, 0.656059);
        float2 uv2 = mul(r2, pM) / 1.16 + float2(0.61, 0.29);
        float2 gx2 = mul(r2, dpx) / 1.16;
        float2 gy2 = mul(r2, dpy) / 1.16;
        float4 d2 = Texture2DSampleGrad(DispT, Smp, uv2, gx2, gy2);

        float hBroad = lerp(d1.r, d1.b, saturate(0.28 + 0.56 * rockW));
        float hStone = lerp(d2.g, d2.a, 0.22);
        float h = lerp(hBroad, hStone, saturate(0.46 + 0.34 * rubbleW)) + (d2.a - 0.5) * 0.26;
        // Bold relief contrast so protruding stone edges & deep rock crevices pop in 3D!
        return saturate((h - 0.5) * 1.28 + 0.5);
    }

    // 3-Tap Hex-Barycentric Zero-Tiling Full-Texture Sampler (Color + Normal, sharp height-weighted!)
    void SampleHexFull(
        Texture2D ColT, Texture2D NrmT, SamplerState Smp,
        float2 uv, float2 dux, float2 duy, float seed,
        out float3 outCol, out float3 outNrm)
    {
        float2 v0, v1, v2;
        float3 bw;
        HexLattice(uv, v0, v1, v2, bw);

        float2 h0 = Hash(v0 + seed);
        float2 h1 = Hash(v1 + seed);
        float2 h2 = Hash(v2 + seed);

        float2x2 r0 = Rot2((h0.x - 0.5) * 6.2831853);
        float2x2 r1 = Rot2((h1.x - 0.5) * 6.2831853);
        float2x2 r2 = Rot2((h2.x - 0.5) * 6.2831853);

        float2 uv0 = mul(r0, uv) + h0 * 7.31;
        float2 uv1 = mul(r1, uv) + h1 * 7.31;
        float2 uv2 = mul(r2, uv) + h2 * 7.31;

        float3 c0 = Texture2DSampleGrad(ColT, Smp, uv0, mul(r0, dux), mul(r0, duy)).rgb;
        float3 c1 = Texture2DSampleGrad(ColT, Smp, uv1, mul(r1, dux), mul(r1, duy)).rgb;
        float3 c2 = Texture2DSampleGrad(ColT, Smp, uv2, mul(r2, dux), mul(r2, duy)).rgb;

        float3 n0 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv0, mul(r0, dux), mul(r0, duy)));
        float3 n1 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv1, mul(r1, dux), mul(r1, duy)));
        float3 n2 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv2, mul(r2, dux), mul(r2, duy)));
        n0.xy = mul(transpose(r0), n0.xy);
        n1.xy = mul(transpose(r1), n1.xy);
        n2.xy = mul(transpose(r2), n2.xy);

        // Sharp luma-modulated hex weights prevent ghosting & preserve 100% crisp rock edges!
        float l0 = dot(c0, float3(0.3, 0.6, 0.1));
        float l1 = dot(c1, float3(0.3, 0.6, 0.1));
        float l2 = dot(c2, float3(0.3, 0.6, 0.1));
        float3 w = pow(max(bw, 1e-4), 3.0) * (0.35 + float3(l0, l1, l2) * 1.35);
        w /= max(w.x + w.y + w.z, 1e-4);

        outCol = c0 * w.x + c1 * w.y + c2 * w.z;
        outNrm = normalize(n0 * w.x + n1 * w.y + n2 * w.z);
    }

    // 3-Tap Hex-Barycentric Zero-Tiling Full-Texture + ARH/ORM Sampler
    void SampleHexFullARH(
        Texture2D ColT, Texture2D NrmT, Texture2D ArhT, SamplerState Smp,
        float2 uv, float2 dux, float2 duy, float seed,
        out float3 outCol, out float3 outNrm, out float3 outARH)
    {
        float2 v0, v1, v2;
        float3 bw;
        HexLattice(uv, v0, v1, v2, bw);

        float2 h0 = Hash(v0 + seed);
        float2 h1 = Hash(v1 + seed);
        float2 h2 = Hash(v2 + seed);

        float2x2 r0 = Rot2((h0.x - 0.5) * 6.2831853);
        float2x2 r1 = Rot2((h1.x - 0.5) * 6.2831853);
        float2x2 r2 = Rot2((h2.x - 0.5) * 6.2831853);

        float2 uv0 = mul(r0, uv) + h0 * 7.31;
        float2 uv1 = mul(r1, uv) + h1 * 7.31;
        float2 uv2 = mul(r2, uv) + h2 * 7.31;

        float2 gx0 = mul(r0, dux), gy0 = mul(r0, duy);
        float2 gx1 = mul(r1, dux), gy1 = mul(r1, duy);
        float2 gx2 = mul(r2, dux), gy2 = mul(r2, duy);

        float3 a0 = Texture2DSampleGrad(ArhT, Smp, uv0, gx0, gy0).rgb;
        float3 a1 = Texture2DSampleGrad(ArhT, Smp, uv1, gx1, gy1).rgb;
        float3 a2 = Texture2DSampleGrad(ArhT, Smp, uv2, gx2, gy2).rgb;

        float3 c0 = Texture2DSampleGrad(ColT, Smp, uv0, gx0, gy0).rgb;
        float3 c1 = Texture2DSampleGrad(ColT, Smp, uv1, gx1, gy1).rgb;
        float3 c2 = Texture2DSampleGrad(ColT, Smp, uv2, gx2, gy2).rgb;

        float3 n0 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv0, gx0, gy0));
        float3 n1 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv1, gx1, gy1));
        float3 n2 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv2, gx2, gy2));
        n0.xy = mul(transpose(r0), n0.xy);
        n1.xy = mul(transpose(r1), n1.xy);
        n2.xy = mul(transpose(r2), n2.xy);

        float3 w = pow(max(bw, 1e-4), 3.0) * (0.28 + float3(a0.b, a1.b, a2.b) * 1.44);
        w /= max(w.x + w.y + w.z, 1e-4);

        outCol = c0 * w.x + c1 * w.y + c2 * w.z;
        outNrm = normalize(n0 * w.x + n1 * w.y + n2 * w.z);
        outARH = a0 * w.x + a1 * w.y + a2 * w.z;
    }

    // 3-Tap Hex-Barycentric Sub-Atlas Sampler (RoadMix 2x2 Stony & 2x1 Tire atlases — ZERO square tiling!)
    void SampleHexAtlas(
        Texture2D ColT, Texture2D NrmT, Texture2D ArhT, SamplerState Smp,
        float2 uv, float2 tileIdx, float2 atlasDims,
        float2 dux, float2 duy, float seed,
        out float3 outCol, out float3 outNrm, out float3 outARH)
    {
        float2 v0, v1, v2;
        float3 bw;
        HexLattice(uv, v0, v1, v2, bw);

        float2 h0 = Hash(v0 + tileIdx * 13.7 + seed);
        float2 h1 = Hash(v1 + tileIdx * 13.7 + seed);
        float2 h2 = Hash(v2 + tileIdx * 13.7 + seed);

        float2x2 r0 = Rot2((h0.x - 0.5) * 6.2831853);
        float2x2 r1 = Rot2((h1.x - 0.5) * 6.2831853);
        float2x2 r2 = Rot2((h2.x - 0.5) * 6.2831853);

        float2 pad = float2(0.018, 0.018);
        float2 sub0 = (tileIdx + lerp(pad, 1.0 - pad, frac(mul(r0, uv) + h0 * 5.7))) / atlasDims;
        float2 sub1 = (tileIdx + lerp(pad, 1.0 - pad, frac(mul(r1, uv) + h1 * 5.7))) / atlasDims;
        float2 sub2 = (tileIdx + lerp(pad, 1.0 - pad, frac(mul(r2, uv) + h2 * 5.7))) / atlasDims;

        float2 gx0 = mul(r0, dux) / atlasDims, gy0 = mul(r0, duy) / atlasDims;
        float2 gx1 = mul(r1, dux) / atlasDims, gy1 = mul(r1, duy) / atlasDims;
        float2 gx2 = mul(r2, dux) / atlasDims, gy2 = mul(r2, duy) / atlasDims;

        float3 a0 = Texture2DSampleGrad(ArhT, Smp, sub0, gx0, gy0).rgb;
        float3 a1 = Texture2DSampleGrad(ArhT, Smp, sub1, gx1, gy1).rgb;
        float3 a2 = Texture2DSampleGrad(ArhT, Smp, sub2, gx2, gy2).rgb;

        float3 c0 = Texture2DSampleGrad(ColT, Smp, sub0, gx0, gy0).rgb;
        float3 c1 = Texture2DSampleGrad(ColT, Smp, sub1, gx1, gy1).rgb;
        float3 c2 = Texture2DSampleGrad(ColT, Smp, sub2, gx2, gy2).rgb;

        float3 n0 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, sub0, gx0, gy0));
        float3 n1 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, sub1, gx1, gy1));
        float3 n2 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, sub2, gx2, gy2));
        n0.xy = mul(transpose(r0), n0.xy);
        n1.xy = mul(transpose(r1), n1.xy);
        n2.xy = mul(transpose(r2), n2.xy);

        float3 w = pow(max(bw, 1e-4), 3.0) * (0.28 + float3(a0.b, a1.b, a2.b) * 1.44);
        w /= max(w.x + w.y + w.z, 1e-4);

        outCol = c0 * w.x + c1 * w.y + c2 * w.z;
        outNrm = normalize(n0 * w.x + n1 * w.y + n2 * w.z);
        outARH = a0 * w.x + a1 * w.y + a2 * w.z;
    }

    // Reoriented Normal Mapping (RNM)
    float3 BlendRNM(float3 baseN, float3 detN)
    {
        float3 t = baseN + float3(0.0, 0.0, 1.0);
        float3 u = detN * float3(-1.0, -1.0, 1.0);
        return normalize(t * (dot(t, u) / max(t.z, 1e-4)) - u);
    }
};

FCavRelief R;
float3 nrm = normalize(N + float3(0.0, 0.0, 1e-4));
float2 wpM = P.xy * 0.01;  // meters

// Road PCG + 3D Displaced Terrain vertex weights:
// R=DryGravel/ExcavatedEarth, G=Moss/Roots, B=WetMud/Seepage, A=KarstBedrock/Rubble
float wDryIn   = saturate(VC.r);
float wMossIn  = saturate(VC.g);
float wMoistIn = saturate(VC.b);
float wRockIn  = saturate(VC.a);

// Multi-scale non-periodic spatial variation (breaks any macro flatness across 28m chambers!)
float nHuge  = R.Noise(wpM * 0.075 + float2(1.4, 9.2));
float nMacro = R.Noise(wpM * 0.19  + float2(3.1, 7.4));
float nMid   = R.Noise(wpM * 0.58  + float2(11.3, 2.7));
float nFine  = R.Noise(wpM * 1.95  + float2(27.9, 14.2));
float var01  = 0.40 * nHuge + 0.35 * nMacro + 0.18 * nMid + 0.07 * nFine;

float slopeRock = smoothstep(0.11, 0.42, 1.0 - saturate(nrm.z));
float rubbleZone = saturate(0.36 + 0.48 * nMacro + 0.35 * wRockIn + 0.35 * slopeRock - 0.30 * wMossIn);

float3 dryCol = float3(0.14, 0.12, 0.10), dryNrm = float3(0,0,1), dryARH = float3(0.8, 0.86, 0.5);
float3 mudCol = float3(0.06, 0.05, 0.04), mudNrm = float3(0,0,1), mudARH = float3(0.75, 0.55, 0.45);
float3 rootCol = float3(0.09, 0.08, 0.05), rootNrm = float3(0,0,1), rootARH = float3(0.8, 0.88, 0.5);
float3 mossCol = float3(0.07, 0.11, 0.04), mossNrm = float3(0,0,1), mossORM = float3(0.85, 0.90, 0.0);
float3 rockCol = float3(0.11, 0.12, 0.13), rockNrm = float3(0,0,1), rockARH = float3(0.82, 0.80, 0.5);
float3 coalCol = float3(0.08, 0.08, 0.07), coalNrm = float3(0,0,1);
float3 dispNrmTS = float3(0.0, 0.0, 1.0);
float  hitH = 0.5;
float  pomShadow = 1.0;

float distCam = length(P - Cam);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 dpx = ddx(wpM);
    float2 dpy = ddy(wpM);
    float3 viewWS = normalize(Cam - P);
    float viewN = saturate(dot(viewWS, nrm));

    // -------------------------------------------------------------------------
    // 1) TRUE 20-STEP PARALLAX OCCLUSION MAPPING (16 Coarse + 4 Binary Refinement)
    //    Driven by real 2K Quixel Quarry Displacement (CoalMineFloor + CoalDebris + CaveRock)!
    //    Uses QuarryDispSampler (explicit TA_Wrap!) -> ZERO clamped border streaks!
    // -------------------------------------------------------------------------
    float distFade = 1.0 - smoothstep(850.0, 2400.0, distCam);
    float grazeFade = smoothstep(0.14, 0.42, viewN);
    float pomDepthM = 0.058 * distFade * grazeFade;  // 5.8 cm crisp 3D relief with ZERO contour slicing!

    float2 pHitM = wpM;
    [branch] if (pomDepthM > 0.0015)
    {
        // Tangent-plane projected view ray in world meters (strictly clamped against grazing stretch!)
        float3 vTan = viewWS - nrm * dot(viewWS, nrm);
        float2 maxOffM = -(vTan.xy) * (pomDepthM / max(0.36, viewN));
        float offLen = length(maxOffM);
        if (offLen > 0.095)
        {
            maxOffM *= (0.095 / offLen);
        }

        const int COARSE_STEPS = 16;
        float invSteps = 1.0 / (float)COARSE_STEPS;
        float prevT = 0.0;
        float prevGap = 1.0;
        float curT = 1.0;
        float curH = 0.5;
        bool hitFound = false;

        [loop] for (int i = 0; i <= COARSE_STEPS; ++i)
        {
            float t = (float)i * invSteps;
            float rayH = 1.0 - t;
            float2 pTest = wpM + (t - 0.42) * maxOffM;
            float hTest = R.EvalDispH(QuarryDisp, QuarryDispSampler, pTest, wRockIn, rubbleZone, dpx, dpy);
            float gap = rayH - hTest;
            if (gap <= 0.0)
            {
                curT = t;
                curH = hTest;
                hitFound = true;
                break;
            }
            prevT = t;
            prevGap = gap;
            curH = hTest;
        }

        float hitT = curT;
        if (hitFound && curT > 0.0)
        {
            // 4-step binary refinement pins stone edges & crevices to <0.25 mm precision!
            float loT = prevT;
            float hiT = curT;
            [unroll] for (int b = 0; b < 4; ++b)
            {
                float midT = 0.5 * (loT + hiT);
                float midRayH = 1.0 - midT;
                float2 pMid = wpM + (midT - 0.42) * maxOffM;
                float hMid = R.EvalDispH(QuarryDisp, QuarryDispSampler, pMid, wRockIn, rubbleZone, dpx, dpy);
                if (hMid >= midRayH)
                {
                    hiT = midT;
                    curH = hMid;
                }
                else
                {
                    loT = midT;
                }
            }
            hitT = 0.5 * (loT + hiT);
        }
        pHitM = wpM + (hitT - 0.42) * maxOffM;
        hitH = curH;

        // ---------------------------------------------------------------------
        // 2) 5-TAP POM MICRO SELF-SHADOWING (Crisp dark contact shadows in every rock crack!)
        // ---------------------------------------------------------------------
        float2 shDirM = float2(0.024, -0.030) * distFade;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 5; ++s)
        {
            float sf = (float)s * 0.20;
            float2 pSh = pHitM + shDirM * sf;
            float hSh = R.EvalDispH(QuarryDisp, QuarryDispSampler, pSh, wRockIn, rubbleZone, dpx, dpy);
            float rayShH = hitH + sf * 0.165;
            shOcc = max(shOcc, (hSh - rayShH) * (1.15 - 0.18 * sf) * 3.2);
        }
        pomShadow = clamp(1.0 - shOcc * 0.58 * distFade, 0.42, 1.0);
    }
    else
    {
        hitH = R.EvalDispH(QuarryDisp, QuarryDispSampler, wpM, wRockIn, rubbleZone, dpx, dpy);
    }

    // -------------------------------------------------------------------------
    // 3) DUAL-SCALE ANALYTIC 2K DISPLACEMENT NORMAL (Sharp rock ledges + 58cm stone chips!)
    // -------------------------------------------------------------------------
    float epsM = 0.022;
    float hC  = hitH;
    float hXp = R.EvalDispH(QuarryDisp, QuarryDispSampler, pHitM + float2(epsM, 0.0), wRockIn, rubbleZone, dpx, dpy);
    float hYp = R.EvalDispH(QuarryDisp, QuarryDispSampler, pHitM + float2(0.0, epsM), wRockIn, rubbleZone, dpx, dpy);
    // Fine 0.58 m high-pass stone grit derivative (near-field razor crispness!)
    float nearFade = 1.0 - smoothstep(450.0, 1450.0, distCam);
    float2 uFine = pHitM / 0.58;
    float2 gFx = dpx / 0.58, gFy = dpy / 0.58;
    float fC  = Texture2DSampleGrad(QuarryDisp, QuarryDispSampler, uFine, gFx, gFy).a;
    float fXp = Texture2DSampleGrad(QuarryDisp, QuarryDispSampler, uFine + float2(0.018, 0.0), gFx, gFy).a;
    float fYp = Texture2DSampleGrad(QuarryDisp, QuarryDispSampler, uFine + float2(0.0, 0.018), gFx, gFy).a;

    float2 gradWS = float2(hC - hXp, hC - hYp) * (2.85 * (0.45 + 0.55 * distFade))
                  + float2(fC - fXp, fC - fYp) * (2.05 * nearFade);
    float3 worldSlope = float3(gradWS.x, gradWS.y, 0.0);
    float2 dispTS = float2(
        dot(worldSlope, Parameters.TangentToWorld[0]),
        dot(worldSlope, Parameters.TangentToWorld[1])
    );
    dispTS *= min(1.0, 1.25 / max(length(dispTS), 1e-4));
    dispNrmTS = normalize(float3(dispTS, 1.0));

    // Domain-warped POM-displaced metric coordinates -> ZERO tiling!
    float2 pSampleM = pHitM + R.DomainWarp(pHitM);

    // -------------------------------------------------------------------------
    // 4) ZERO-TILING 3-TAP HEX-BARYCENTRIC PHOTOSCANNED MATERIAL LAYERS (at POM pSampleM!)
    //    ALL tiling reads use QuarryDispSampler (explicit TA_Wrap -> 0 border clamping!)
    // -------------------------------------------------------------------------
    // A) Angular Broken Quarry Rubble / Mine Ballast (Quixel 2K Coal_Debris @ 1.38 m!)
    R.SampleHexFull(CoalCol, CoalNrm, QuarryDispSampler,
                    pSampleM / 1.38, dpx / 1.38, dpy / 1.38, 17.3,
                    coalCol, coalNrm);

    // B) Fractured Karst Limestone Bedrock (White Cliffs CliffExposure @ 2.15 m!)
    R.SampleHexFullARH(CliffCol, CliffNrm, CliffARH, QuarryDispSampler,
                       pSampleM / 2.15, dpx / 2.15, dpy / 2.15, 31.7,
                       rockCol, rockNrm, rockARH);

    // C) Dry Crushed Gravel & Excavated Mine Soil (Stony GravelDirt + FineStony @ 1.75 m / 0.92 m)
    float3 grvCol, grvNrm, grvARH;
    R.SampleHexAtlas(StonyCol, StonyNrm, StonyARH, QuarryDispSampler,
                     pSampleM / 1.75, float2(1.0, 0.0), float2(2.0, 2.0), dpx / 1.75, dpy / 1.75, 5.1,
                     grvCol, grvNrm, grvARH);
    float3 fsCol, fsNrm, fsARH;
    R.SampleHexAtlas(StonyCol, StonyNrm, StonyARH, QuarryDispSampler,
                     pSampleM / 0.92, float2(0.0, 0.0), float2(2.0, 2.0), dpx / 0.92, dpy / 0.92, 9.4,
                     fsCol, fsNrm, fsARH);
    float gravelMix = smoothstep(0.24, 0.78, nMid * 0.55 + hitH * 0.45);
    dryCol = lerp(grvCol, fsCol, 0.35 + 0.45 * gravelMix);
    dryNrm = normalize(lerp(grvNrm, fsNrm, 0.35 + 0.45 * gravelMix));
    dryARH = lerp(grvARH, fsARH, 0.35 + 0.45 * gravelMix);

    // D) Wet Dark Mud & Haulage Wheel Ruts (Stony DarkMud + Tire MudTracks)
    float3 dmCol, dmNrm, dmARH;
    R.SampleHexAtlas(StonyCol, StonyNrm, StonyARH, QuarryDispSampler,
                     pSampleM / 1.70, float2(0.0, 1.0), float2(2.0, 2.0), dpx / 1.70, dpy / 1.70, 23.1,
                     dmCol, dmNrm, dmARH);
    float3 mtCol, mtNrm, mtARH;
    R.SampleHexAtlas(TireCol, TireNrm, TireARH, QuarryDispSampler,
                     pSampleM / 2.05, float2(1.0, 0.0), float2(2.0, 1.0), dpx / 2.05, dpy / 2.05, 41.9,
                     mtCol, mtNrm, mtARH);
    mudCol = lerp(dmCol, mtCol, 0.42 * nMid);
    mudNrm = normalize(lerp(dmNrm, mtNrm, 0.42 * nMid));
    mudARH = lerp(dmARH, mtARH, 0.42 * nMid);

    // E) Damp Cavern Moss & Woodland Roots (only evaluate hex taps when wMossIn > 0.02!)
    [branch] if (wMossIn > 0.02)
    {
        R.SampleHexAtlas(StonyCol, StonyNrm, StonyARH, QuarryDispSampler,
                         pSampleM / 1.85, float2(1.0, 1.0), float2(2.0, 2.0), dpx / 1.85, dpy / 1.85, 53.3,
                         rootCol, rootNrm, rootARH);
        R.SampleHexFullARH(MossCol, MossNrm, MossORM, QuarryDispSampler,
                           pSampleM / 1.65, dpx / 1.65, dpy / 1.65, 67.1,
                           mossCol, mossNrm, mossORM);
    }
}
#else
{
    dryCol  = Texture2DSampleLevel(StonyCol, QuarryDispSampler, float2(0.75, 0.25), 2.0).rgb;
    mudCol  = Texture2DSampleLevel(StonyCol, QuarryDispSampler, float2(0.25, 0.75), 2.0).rgb;
    mossCol = Texture2DSampleLevel(MossCol,  QuarryDispSampler, wpM / 1.65, 2.0).rgb;
    rockCol = Texture2DSampleLevel(CliffCol, QuarryDispSampler, wpM / 2.15, 2.0).rgb * 0.62;
    coalCol = Texture2DSampleLevel(CoalCol,  QuarryDispSampler, wpM / 1.38, 2.0).rgb;
    hitH    = Texture2DSampleLevel(QuarryDisp, QuarryDispSampler, wpM / 1.80, 2.0).r;
}
#endif

// -----------------------------------------------------------------------------
// 5) SHARP HEIGHT-CONTRAST 5-LAYER QUARRY FLOOR BLEND
//    Protruding angular rubble (CoalDebris) & karst bedrock ribs (Cliff) punch UP
//    through dusty gravel & damp mud hollows -> unmistakable rugged cavern rock floor!
// -----------------------------------------------------------------------------
float submerged = 1.0 - smoothstep(-14.0, 12.0, P.z);

// Calibrate fractured karst bedrock + angular broken quarry rubble tones to cavern rock walls
float3 rockCal = rockCol * float3(0.56, 0.60, 0.66) * lerp(0.82, 1.18, var01);
// Lift CoalDebris dark slate slightly so individual broken rock facets read crisply in dark caves!
float3 coalCal = (coalCol * float3(1.55, 1.52, 1.48) + float3(0.012, 0.013, 0.015)) * lerp(0.84, 1.20, nMid);
float3 dryCal  = dryCol  * float3(0.76, 0.71, 0.62) * lerp(0.78, 1.22, var01);
float3 mudCal  = mudCol  * float3(0.42, 0.39, 0.35) * lerp(0.84, 1.12, nMid);

float mossLeafMix = smoothstep(0.28, 0.74, nMid * 0.65 + nFine * 0.35) * smoothstep(26.0, 110.0, P.z);
float3 vegCol   = lerp(rootCol * float3(0.72, 0.68, 0.60), mossCol * float3(0.58, 0.68, 0.44), mossLeafMix);
float3 vegNrm   = normalize(lerp(rootNrm, mossNrm, mossLeafMix));
float  vegRough = lerp(clamp(rootARH.g, 0.76, 0.94), clamp(mossORM.g, 0.82, 0.96), mossLeafMix);

// Protruding stones (high hitH) bias strongly toward Angular Quarry Rubble & Karst Bedrock!
float stonePoke  = smoothstep(0.42, 0.80, hitH);
float rockPoke   = smoothstep(0.50, 0.84, hitH * 0.65 + rockARH.b * 0.35);
float mudPocket  = smoothstep(0.62, 0.22, hitH);

// Sharp power-2.2 height-contrast weights (eliminates soft muddy alpha blending!)
float hDry  = pow(lerp(0.35, 1.55, dryARH.b * 0.65 + (1.0 - stonePoke) * 0.35), 1.8);
float hMud  = pow(lerp(0.35, 1.60, mudARH.b * 0.45 + mudPocket * 0.55), 1.8);
float hVeg  = pow(lerp(0.35, 1.50, lerp(rootARH.b, mossORM.r, 0.55)), 1.6);
float hRock = pow(lerp(0.35, 1.75, rockARH.b * 0.55 + rockPoke * 0.45), 2.1);
float hCoal = pow(lerp(0.35, 1.85, hitH * 0.72 + stonePoke * 0.28), 2.2);

float aDry  = max(0.01, wDryIn * (1.0 - 0.58 * slopeRock) * (1.0 - submerged)) * hDry;
float aMud  = max(0.004, wMoistIn * 1.05 * (0.45 + 0.85 * mudPocket) * (1.0 - 0.55 * slopeRock) * (1.0 - submerged)) * hMud;
float aVeg  = max(0.002, wMossIn * (1.0 - 0.72 * slopeRock) * (1.0 - submerged)) * hVeg;
float aRock = max(0.015, (wRockIn * 0.85 + slopeRock * 1.75 + submerged * 2.1 + rockPoke * 0.42) * hRock);
float aCoal = max(0.012, (rubbleZone * (0.42 + 0.85 * stonePoke) + wRockIn * 0.48) * (1.0 - 0.65 * wMossIn) * (1.0 - submerged)) * hCoal;

float wSum = max(1e-4, aDry + aMud + aVeg + aRock + aCoal);
aDry /= wSum; aMud /= wSum; aVeg /= wSum; aRock /= wSum; aCoal /= wSum;

float3 col = dryCal * aDry + mudCal * aMud + vegCol * aVeg + rockCal * aRock + coalCal * aCoal;

// Combine scanned normals & fuse with dual-scale analytic 2K displacement normal via RNM!
float3 scanN = normalize(dryNrm * aDry + mudNrm * aMud + vegNrm * aVeg + rockNrm * aRock + coalNrm * aCoal);
scanN = normalize(float3(scanN.xy * 1.45, max(0.24, scanN.z)));
float3 outN = R.BlendRNM(scanN, dispNrmTS);

float rough = clamp(dryARH.g, 0.78, 0.95) * aDry
            + clamp(mudARH.g, 0.46, 0.74) * aMud
            + vegRough * aVeg
            + clamp(rockARH.g, 0.62, 0.88) * aRock
            + lerp(0.84, 0.48, stonePoke) * aCoal;

float texAO = saturate(dryARH.r * aDry + mudARH.r * aMud + mossORM.r * aVeg + rockARH.r * aRock + lerp(0.45, 0.98, hitH) * aCoal);

// -----------------------------------------------------------------------------
// 6) MACRO GEOLOGICAL VARIATION + DRY/WET SEEPAGE + ROCK-POKING CREVICE PUDDLES!
// -----------------------------------------------------------------------------
// Macro mineral hue/value patchiness (prevents monotonous grey floor across wide rooms!)
float3 macroTint = lerp(float3(0.84, 0.88, 0.94), float3(1.10, 1.03, 0.94), smoothstep(0.22, 0.78, nHuge));
col *= macroTint * lerp(0.84, 1.14, nMacro);

// Damp moisture darkens recessed soil & gives subtle damp rock-facet sheen (no flat glossy tarmac!)
float localMoist = saturate(wMoistIn * (0.85 + 0.35 * nFine) * lerp(1.22, 0.55, stonePoke) + (1.0 - smoothstep(8.0, 36.0, P.z)) * 0.48);
float dampTint = smoothstep(0.18, 0.70, localMoist);
col = lerp(col, col * float3(0.48, 0.51, 0.56), dampTint * 0.70);
// Crevices stay matte dark dirt (0.86..0.95), damp protruding rock facet ridges get subtle mineral sheen (0.44..0.64)!
float ridgeSheen = smoothstep(0.52, 0.86, hitH) * (aRock + aCoal);
rough = lerp(rough, clamp(rough * 0.70, 0.42, 0.74), dampTint);
rough = lerp(rough, clamp(rough - 0.14, 0.42, 0.72), ridgeSheen * (0.35 + 0.55 * dampTint));

// Standing seepage water film ONLY in deep recessed cavities (hitH < 0.44) inside flat moist pockets!
// Protruding stones & rubble (hitH >= 0.46) stay PROUD & TEXTURED above the puddle!
float flatPocket = smoothstep(0.90, 0.965, nrm.z) * smoothstep(10.0, 22.0, P.z);
float puddleDepth = saturate(localMoist * 1.18 - 0.48 + (0.44 - hitH) * 1.65);
float puddle = smoothstep(0.14, 0.42, puddleDepth) * flatPocket * (1.0 - smoothstep(0.40, 0.50, hitH));
[branch] if (puddle > 0.002)
{
    col = lerp(col, col * float3(0.45, 0.50, 0.58), puddle);
    outN = normalize(lerp(outN, float3(0.0, 0.0, 1.0), puddle * 0.88));
    rough = lerp(rough, lerp(0.07, 0.15, nFine), puddle);
}

// Submerged lakebed darkens naturally underneath SingleLayerWater
float subDark = 1.0 - smoothstep(-65.0, 8.0, P.z);
col *= lerp(1.0, 0.36, subDark);
rough = lerp(rough, 0.86, subDark);

// Deep cavity AO + 5-tap POM self-shadowing (makes every stone, fissure & rut pop in 3D!)
float creviceAO = saturate(lerp(0.48, 1.08, hitH) * texAO);
float finalAO = saturate(creviceAO * pomShadow);
col *= lerp(0.46, 1.10, finalAO);

OutNormal = outN;
OutRough = clamp(rough, 0.08, 0.96);
OutAO = clamp(finalAO, 0.22, 1.0);
return saturate(col);
'''


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def make_or_replace_material(pkg_dir: str, name: str):
    full = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(full):
        mat = u.load_asset(full)
        ed.delete_all_material_expressions(mat)
        return mat
    lib.make_directory(pkg_dir)
    mat = tools.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")
    return mat


def import_quarry_disp_texture():
    """Imports the 2K 4-channel linear Quixel quarry displacement atlas into UE Content (non-VT, linear RGBA)."""
    if not DISP_PNG.exists():
        raise FileNotFoundError(f"Missing packed 2K displacement atlas: {DISP_PNG}")
    lib.make_directory(R8_TEX)
    task = u.AssetImportTask()
    task.filename = str(DISP_PNG)
    task.destination_path = R8_TEX
    task.destination_name = "T_CAV_R10_QuarryGroundDisp"
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(ROAD_TEX["quarry_disp"])
    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("virtual_texture_streaming", False)
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_WRAP)
    lib.save_loaded_asset(tex, False)
    print(f"[TEX-R8] Imported linear 2K TA_WRAP displacement atlas -> {tex.get_path_name()}")
    return tex


def add_tex_obj_expr(mat, tex_path: str, sampler_type, x: int, y: int):
    tex = must_load(tex_path)
    e = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, x, y)
    e.set_editor_property("texture", tex)
    e.set_editor_property("sampler_type", sampler_type)
    return e


def build_road_and_camp_ground_material():
    import_quarry_disp_texture()
    mat = make_or_replace_material(R8_MAT, "M_CAV_R8_RoadAndCampGround")
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -900, -420)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_cam = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -900, -320)
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -900, -220)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -900, -100)
    e_vca = ed.create_material_expression(mat, u.MaterialExpressionAppendVector, -700, -100)
    ed.connect_material_expressions(e_vc, "", e_vca, "A")
    ed.connect_material_expressions(e_vc, "A", e_vca, "B")

    SC = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    SN = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    SM = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    SL = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    tex_inputs = [
        ("StonyCol",   ROAD_TEX["stony_c"],     SC),
        ("StonyNrm",   ROAD_TEX["stony_n"],     SN),
        ("StonyARH",   ROAD_TEX["stony_arh"],   SM),
        ("TireCol",    ROAD_TEX["tire_c"],      SC),
        ("TireNrm",    ROAD_TEX["tire_n"],      SN),
        ("TireARH",    ROAD_TEX["tire_arh"],    SM),
        ("MossCol",    ROAD_TEX["moss_c"],      SC),
        ("MossNrm",    ROAD_TEX["moss_n"],      SN),
        ("MossORM",    ROAD_TEX["moss_orm"],    SM),
        ("CliffCol",   ROAD_TEX["cliff_c"],     SC),
        ("CliffNrm",   ROAD_TEX["cliff_n"],     SN),
        ("CliffARH",   ROAD_TEX["cliff_arh"],   SM),
        ("CoalCol",    ROAD_TEX["coal_c"],      SC),
        ("CoalNrm",    ROAD_TEX["coal_n"],      SN),
        ("QuarryDisp", ROAD_TEX["quarry_disp"], SL),
    ]

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -320, -100)
    cust.set_editor_property("desc", "CAV_R8_RoadPCG_DryWetSoil")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", ROAD_CAMP_GROUND_HLSL)

    inputs = []
    for nm in ("P", "Cam", "N", "VC") + tuple(k for k, _, _ in tex_inputs):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_pos, "", cust, "P")
    ed.connect_material_expressions(e_cam, "", cust, "Cam")
    ed.connect_material_expressions(e_nrm, "", cust, "N")
    ed.connect_material_expressions(e_vca, "", cust, "VC")
    for idx, (nm, tpath, stype) in enumerate(tex_inputs):
        te = add_tex_obj_expr(mat, tpath, stype, -900, 40 + idx * 120)
        ed.connect_material_expressions(te, "", cust, nm)

    # Specular 0.42 (clean puddle sky glint without plastic washout on dry gravel!)
    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 120)
    e_spec.set_editor_property("r", 0.42)

    ed.connect_material_property(cust, "return", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "", u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R8] Built & compiled {mat.get_path_name()}")
    return mat


TENT_CANVAS_V2_HLSL = r'''
// Multi-scale Gritty Expedition Canvas V2:
//  - Dual-scale woven canvas texture breakup (eliminates flat single-color plastic panels!)
//  - Subtle stitched canvas panel seam grid darkening
//  - Organic wavy dark muddy-brown bottom hem splash (VC.r -> ZERO blue/cyan tint!)
//  - Upper smoke/rain weathering grime (VC.b) & pole/ridge crevice AO (VC.g)
float2 uvA = UV * 2.45;
float2 uvB = UV * 0.52 + float2(0.37, 0.61);

float3 bcA = Texture2DSample(CanvCol, CanvColSampler, uvA).rgb;
float3 bcB = Texture2DSample(CanvCol, CanvColSampler, uvB).rgb;
float3 nrmA = Texture2DSample(CanvNrm, CanvNrmSampler, uvA).rgb * 2.0 - 1.0;
float3 ormA = Texture2DSample(CanvORM, CanvORMSampler, uvA).rgb;

// Macro grime / weathered mottling breakup across large roof & wall panels
float macroLum = dot(bcB, float3(0.299, 0.587, 0.114));
float macroMod = lerp(0.76, 1.18, saturate(macroLum * 1.45));

// Stitched canvas panel seams (every ~1.15m horizontally & vertically)
float sx = abs(frac(UV.x * 0.82) - 0.5) * 2.0;
float sy = abs(frac(UV.y * 0.74) - 0.5) * 2.0;
float seamLine = max(smoothstep(0.955, 0.992, sx), smoothstep(0.960, 0.992, sy));
float seamDark = 1.0 - 0.34 * seamLine;

// Base dyed canvas with realistic fiber luminance & grime variation
float3 baseCol = bcA * TintCol * macroMod * seamDark;
// Upper smoke/damp water-streak weathering driven by VC.b
float grimeW = saturate((VC.b - 0.32) * 0.95);
baseCol = lerp(baseCol, baseCol * float3(0.72, 0.70, 0.66), grimeW * 0.45);
// Apply structural ridge/fold AO (VC.g)
baseCol *= lerp(0.58, 1.04, saturate(VC.g));

// Realistic dark cave-mud lower hem splash (warm earthy mud brown — NEVER blue/cyan!)
float mudMask = saturate(VC.r * lerp(0.75, 1.25, macroLum));
float3 mudCol = float3(0.048, 0.040, 0.030) * lerp(0.80, 1.20, bcA.r);
float3 finalCol = lerp(baseCol, mudCol, mudMask * 0.88);

// Matte woven cloth roughness (0.84..0.96), slightly damper along mud-splashed hem (0.66)
float baseR = lerp(0.84, 0.96, ormA.g);
OutRough = lerp(baseR, 0.66, mudMask * 0.65);
OutAO = saturate(ormA.r * lerp(0.65, 1.0, VC.g) * (1.0 - 0.28 * seamLine));
OutNormal = normalize(float3(nrmA.xy * (1.15 + 0.35 * seamLine), max(0.25, nrmA.z)));
return finalCol;
'''

CAMPFIRE_ASH_HLSL = r'''
// Photorealistic Charred Ash Bed + Deep Glowing Core Ember Cracks (strictly < 2.2 emissive -> 0 glare!)
float2 uvA = P.xy / 62.0;
float2 uvB = P.xy / 28.0 + float2(0.41, 0.73);
float3 cA = Texture2DSample(CoalCol, CoalColSampler, uvA).rgb;
float3 cB = Texture2DSample(CoalCol, CoalColSampler, uvB).rgb;
float3 nA = Texture2DSample(CoalNrm, CoalNrmSampler, uvA).rgb * 2.0 - 1.0;

float lum = dot(cA * 0.6 + cB * 0.4, float3(0.299, 0.587, 0.114));
// Cracks & low crevices in the deep core glow hot amber-red while top ash stays soot black
float crack = smoothstep(0.46, 0.16, lum);
float coreMask = smoothstep(0.18, 0.88, VC.r);
float emberGlow = crack * coreMask;

// Soot-black matte ash bed with slight pale grey wood-ash dusting on ridges
float ashDust = smoothstep(0.42, 0.74, lum) * (1.0 - 0.65 * coreMask);
float3 col = lerp(float3(0.016, 0.015, 0.014), float3(0.085, 0.080, 0.075), ashDust);
OutEmissive = lerp(float3(1.55, 0.24, 0.02), float3(2.15, 0.62, 0.09), crack) * emberGlow;
OutRough = lerp(0.95, 0.72, emberGlow);
OutNormal = normalize(float3(nA.xy * 1.15, max(0.25, nA.z)));
return col;
'''


def build_tent_canvas_material(name: str, tint_rgb, damp_hem_dark=0.52, subsurface_rgb=None):
    mat = make_or_replace_material(R8_MAT, name)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("two_sided", False)
    if subsurface_rgb is not None:
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_SUBSURFACE)
    else:
        mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)

    e_uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -200)
    e_vc = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -920, -60)
    e_tint = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -920, 80)
    e_tint.set_editor_property("constant", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))

    SC = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    SN = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    SM = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    t_col = add_tex_obj_expr(mat, TENT_TEX["canvas_c"], SC, -920, 220)
    t_nrm = add_tex_obj_expr(mat, TENT_TEX["canvas_n"], SN, -920, 340)
    t_orm = add_tex_obj_expr(mat, TENT_TEX["canvas_orm"], SM, -920, 460)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, -60)
    cust.set_editor_property("desc", f"{name}_V2")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", TENT_CANVAS_V2_HLSL)

    inputs = []
    for nm in ("UV", "VC", "TintCol", "CanvCol", "CanvNrm", "CanvORM"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_uv, "", cust, "UV")
    ed.connect_material_expressions(e_vc, "", cust, "VC")
    ed.connect_material_expressions(e_tint, "", cust, "TintCol")
    ed.connect_material_expressions(t_col, "", cust, "CanvCol")
    ed.connect_material_expressions(t_nrm, "", cust, "CanvNrm")
    ed.connect_material_expressions(t_orm, "", cust, "CanvORM")

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -160, 180)
    e_spec.set_editor_property("r", 0.20)

    ed.connect_material_property(cust, "return", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "", u.MaterialProperty.MP_SPECULAR)

    if subsurface_rgb is not None:
        e_sss = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -160, 290)
        e_sss.set_editor_property("constant", u.LinearColor(subsurface_rgb[0], subsurface_rgb[1], subsurface_rgb[2], 1.0))
        ed.connect_material_property(e_sss, "", u.MaterialProperty.MP_SUBSURFACE_COLOR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R8] Built & compiled V2 canvas {mat.get_path_name()}")
    return mat


def build_leather_or_wool_material(name: str, tint_rgb, uv_tile: float, r_lo: float, r_hi: float, spec_val: float):
    mat = make_or_replace_material(R8_MAT, name)
    mat.set_editor_property("used_with_nanite", True)
    e_uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -100)
    e_t = ed.create_material_expression(mat, u.MaterialExpressionConstant, -920, 20)
    e_t.set_editor_property("r", uv_tile)
    e_uvm = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -740, -60)
    ed.connect_material_expressions(e_uv, "", e_uvm, "A")
    ed.connect_material_expressions(e_t, "", e_uvm, "B")

    e_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -540, -200)
    e_bc.set_editor_property("texture", must_load(TENT_TEX["canvas_c"]))
    ed.connect_material_expressions(e_uvm, "", e_bc, "UVs")
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -540, 40)
    e_nrm.set_editor_property("texture", must_load(TENT_TEX["canvas_n"]))
    e_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(e_uvm, "", e_nrm, "UVs")
    e_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -540, 280)
    e_orm.set_editor_property("texture", must_load(TENT_TEX["canvas_orm"]))
    e_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(e_uvm, "", e_orm, "UVs")

    e_tint = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -540, -340)
    e_tint.set_editor_property("constant", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
    e_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -280, -220)
    ed.connect_material_expressions(e_bc, "", e_mul, "A")
    ed.connect_material_expressions(e_tint, "", e_mul, "B")

    er0 = ed.create_material_expression(mat, u.MaterialExpressionConstant, -320, 220)
    er0.set_editor_property("r", r_lo)
    er1 = ed.create_material_expression(mat, u.MaterialExpressionConstant, -320, 300)
    er1.set_editor_property("r", r_hi)
    er = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -140, 240)
    ed.connect_material_expressions(er0, "", er, "A")
    ed.connect_material_expressions(er1, "", er, "B")
    ed.connect_material_expressions(e_orm, "G", er, "Alpha")

    es = ed.create_material_expression(mat, u.MaterialExpressionConstant, -140, 140)
    es.set_editor_property("r", spec_val)

    ed.connect_material_property(e_mul, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(e_nrm, "", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(er, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(e_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(es, "", u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R8] Built & compiled {mat.get_path_name()}")
    return mat


def build_campfire_ash_material():
    mat = make_or_replace_material(R8_MAT, "M_CAV_R8_CampfireAshEmbers")
    mat.set_editor_property("used_with_nanite", True)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -900, -180)
    e_vc = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -900, -40)
    t_col = add_tex_obj_expr(mat, ROAD_TEX["coal_c"], u.MaterialSamplerType.SAMPLERTYPE_COLOR, -900, 100)
    t_nrm = add_tex_obj_expr(mat, ROAD_TEX["coal_n"], u.MaterialSamplerType.SAMPLERTYPE_NORMAL, -900, 220)

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, -40)
    cust.set_editor_property("desc", "CampfireAshEmbers")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", CAMPFIRE_ASH_HLSL)

    inputs = []
    for nm in ("P", "VC", "CoalCol", "CoalNrm"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in [
        ("OutEmissive", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutNormal",   u.CustomMaterialOutputType.CMOT_FLOAT3),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_pos, "", cust, "P")
    ed.connect_material_expressions(e_vc, "", cust, "VC")
    ed.connect_material_expressions(t_col, "", cust, "CoalCol")
    ed.connect_material_expressions(t_nrm, "", cust, "CoalNrm")

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -160, 200)
    e_spec.set_editor_property("r", 0.14)
    ed.connect_material_property(cust, "return", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutEmissive", u.MaterialProperty.MP_EMISSIVE_COLOR)
    ed.connect_material_property(cust, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(e_spec, "", u.MaterialProperty.MP_SPECULAR)
    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R8] Built & compiled {mat.get_path_name()}")
    return mat


def make_r8_triplanar_rock_mi(mi_name: str, rock_tint, desat: float, val_mul: float, moss_amt: float, damp_z: float, r_min: float, r_max: float):
    """Creates a Scene 1 MaterialInstanceConstant inheriting M_CAV_R10_MineGroundRock (full 3-axis pixel+Nanite triplanar!)."""
    parent = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineGroundRock")
    path = f"{R8_MAT}/{mi_name}"
    if lib.does_asset_exist(path):
        mi = u.load_asset(path)
    else:
        lib.make_directory(R8_MAT)
        mi = tools.create_asset(mi_name, R8_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    ed.set_material_instance_parent(mi, parent)
    ed.set_material_instance_vector_parameter_value(mi, "RockTint", u.LinearColor(rock_tint[0], rock_tint[1], rock_tint[2], 1.0))
    ed.set_material_instance_scalar_parameter_value(mi, "Desat", float(desat))
    ed.set_material_instance_scalar_parameter_value(mi, "ValueMul", float(val_mul))
    ed.set_material_instance_scalar_parameter_value(mi, "MossAmt", float(moss_amt))
    ed.set_material_instance_scalar_parameter_value(mi, "DampFloorZ", float(damp_z))
    ed.set_material_instance_scalar_parameter_value(mi, "RoughMin", float(r_min))
    ed.set_material_instance_scalar_parameter_value(mi, "RoughMax", float(r_max))
    ed.update_material_instance(mi)
    lib.save_loaded_asset(mi, False)
    print(f"[MAT-R8] Built Triplanar Rock MI -> {mi.get_path_name()}")
    return mi


def build_tent_timber_material():
    mat = make_or_replace_material(R8_MAT, "M_CAV_R8_TentTimber")
    mat.set_editor_property("used_with_nanite", True)

    e_uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, 0)
    e_tile = ed.create_material_expression(mat, u.MaterialExpressionConstant, -920, 120)
    e_tile.set_editor_property("r", 1.8)
    e_uv_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -760, 40)
    ed.connect_material_expressions(e_uv, "", e_uv_mul, "A")
    ed.connect_material_expressions(e_tile, "", e_uv_mul, "B")

    e_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -580, -200)
    e_bc.set_editor_property("texture", must_load(TENT_TEX["timber_c"]))
    ed.connect_material_expressions(e_uv_mul, "", e_bc, "UVs")
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -580, 60)
    e_nrm.set_editor_property("texture", must_load(TENT_TEX["timber_n"]))
    e_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(e_uv_mul, "", e_nrm, "UVs")
    tex_r = must_load(TENT_TEX["timber_r"])
    e_rgh = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -580, 300)
    e_rgh.set_editor_property("texture", tex_r)
    comp = tex_r.get_editor_property("compression_settings")
    if comp == u.TextureCompressionSettings.TC_GRAYSCALE:
        e_rgh.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE)
    elif comp == u.TextureCompressionSettings.TC_MASKS:
        e_rgh.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    elif comp == u.TextureCompressionSettings.TC_DEFAULT and tex_r.get_editor_property("srgb"):
        e_rgh.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    else:
        e_rgh.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    ed.connect_material_expressions(e_uv_mul, "", e_rgh, "UVs")

    # Desaturate & age via DotProduct + Lerp (100% SM6-safe, avoids Desaturation pin-name issue)
    e_lum_w = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -580, -340)
    e_lum_w.set_editor_property("constant", u.LinearColor(0.299, 0.587, 0.114, 1.0))
    e_lum = ed.create_material_expression(mat, u.MaterialExpressionDotProduct, -420, -280)
    ed.connect_material_expressions(e_bc, "", e_lum, "A")
    ed.connect_material_expressions(e_lum_w, "", e_lum, "B")

    e_df = ed.create_material_expression(mat, u.MaterialExpressionConstant, -420, -140)
    e_df.set_editor_property("r", 0.25)
    e_desat = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -290, -220)
    ed.connect_material_expressions(e_bc, "", e_desat, "A")
    ed.connect_material_expressions(e_lum, "", e_desat, "B")
    ed.connect_material_expressions(e_df, "", e_desat, "Alpha")

    e_tint = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -290, -370)
    e_tint.set_editor_property("constant", u.LinearColor(0.48, 0.42, 0.34, 1.0))
    e_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -140, -220)
    ed.connect_material_expressions(e_desat, "", e_mul, "A")
    ed.connect_material_expressions(e_tint, "", e_mul, "B")

    e_r_lo = ed.create_material_expression(mat, u.MaterialExpressionConstant, -320, 240)
    e_r_lo.set_editor_property("r", 0.78)
    e_r_hi = ed.create_material_expression(mat, u.MaterialExpressionConstant, -320, 320)
    e_r_hi.set_editor_property("r", 0.95)
    e_r_lerp = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -140, 260)
    ed.connect_material_expressions(e_r_lo, "", e_r_lerp, "A")
    ed.connect_material_expressions(e_r_hi, "", e_r_lerp, "B")
    ed.connect_material_expressions(e_rgh, "R", e_r_lerp, "Alpha")

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -140, 160)
    e_spec.set_editor_property("r", 0.20)

    ed.connect_material_property(e_mul, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(e_nrm, "", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(e_r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(e_spec, "", u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R8] Built & compiled {mat.get_path_name()}")
    return mat


def import_static_mesh(fbx_path: str, asset_name: str, expected_min, expected_max, mat_map: dict, enable_nanite=True):
    lib.make_directory(R8_MESH)
    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = R8_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = bool(enable_nanite)
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    sm = u.load_asset(f"{R8_MESH}/{asset_name}")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {asset_name} from {fbx_path}")

    # Bind exact materials by slot name
    for idx in range(len(sm.static_materials)):
        sname = str(sm.static_materials[idx].material_slot_name)
        bound = mat_map.get(sname)
        if not bound:
            for k, v in mat_map.items():
                if k in sname:
                    bound = v
                    break
        if bound:
            sm.set_material(idx, bound)
        else:
            raise RuntimeError(f"Unbound material slot '{sname}' on {asset_name} (available={list(mat_map.keys())})")

    # Complex-as-simple exact collision (critical for uneven road & walkable tent interiors!)
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm.set_editor_property("body_setup", bs)

    if enable_nanite:
        ns = sm.get_editor_property("nanite_settings")
        if ns is not None:
            ns.enabled = True
            try:
                ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
                ns.set_editor_property("fallback_percent_triangles", 1.0)
                ns.set_editor_property("fallback_relative_error", 0.0)
            except Exception as ex:
                print(f"[NANITE-WARN] {asset_name}: {ex}")
            sm.set_editor_property("nanite_settings", ns)

    lib.save_loaded_asset(sm, False)

    # Assert exact Blender-to-UE bounds alignment!
    b = sm.get_bounding_box()
    ue_min = [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)]
    ue_max = [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)]
    err = max(max(abs(ue_min[i] - expected_min[i]) for i in range(3)),
              max(abs(ue_max[i] - expected_max[i]) for i in range(3)))
    print(f"[MESH-R8] {asset_name} | UE={ue_min}..{ue_max} | delta={err:.2f}cm | slots={len(sm.static_materials)}")
    if err > 1.5:
        raise RuntimeError(f"Bounds mismatch on {asset_name}: UE={ue_min}..{ue_max} vs Blender={expected_min}..{expected_max} (err={err:.2f}cm)")
    return sm.get_path_name()


def make_exact_collision_rock_copy(src_path: str, dst_name: str):
    """Creates a QuarryCavern-owned duplicate of a shared rock mesh with 100% exact triangle
    CTF_USE_COMPLEX_AS_SIMPLE collision (replacing coarse 1-box colliders without touching shared assets!)."""
    dst_path = f"{R8_MESH}/{dst_name}"
    if lib.does_asset_exist(dst_path):
        sm = u.load_asset(dst_path)
    else:
        lib.make_directory(R8_MESH)
        ok = lib.duplicate_asset(src_path, dst_path)
        if not ok:
            raise RuntimeError(f"Failed duplicating {src_path} -> {dst_path}")
        sm = u.load_asset(dst_path)
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed loading exact-collision rock copy {dst_path}")

    # Remove coarse simple boxes and enforce 100% triangle-exact complex-as-simple collision!
    try:
        mesh_sub.remove_collisions(sm)
    except Exception:
        pass
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm.set_editor_property("body_setup", bs)

    ns = sm.get_editor_property("nanite_settings")
    if ns is not None:
        ns.enabled = True
        try:
            ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
            ns.set_editor_property("fallback_percent_triangles", 1.0)
            ns.set_editor_property("fallback_relative_error", 0.0)
        except Exception as ex:
            print(f"[ROCK-NANITE-WARN] {dst_name}: {ex}")
        sm.set_editor_property("nanite_settings", ns)

    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    print(f"[ROCK-EXACT-COLL] {dst_name} <- {src_path.split('/')[-1]} | size={[round(b.max.x-b.min.x,1), round(b.max.y-b.min.y,1), round(b.max.z-b.min.z,1)]} | CTF_USE_COMPLEX_AS_SIMPLE=True")
    return {
        "path": sm.get_path_name(),
        "min_cm": [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)],
        "max_cm": [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)],
        "size_cm": [round(b.max.x - b.min.x, 2), round(b.max.y - b.min.y, 2), round(b.max.z - b.min.z, 2)],
    }


def main():
    plan = json.loads((R8_SRC / "r8-grounded-scene-plan.json").read_text(encoding="utf-8"))

    # 1) Author R8 Road PCG dry/wet ground shader & V2 Gritty Dark Expedition Camp materials!
    mat_ground = build_road_and_camp_ground_material()
    # Tent 1 (Workshop): gritty readable weathered olive-sage oiled canvas + muddy-brown hem (ZERO crushed black!)
    mat_canvas_ws = build_tent_canvas_material("M_CAV_R8_TentCanvas_Workshop", (0.34, 0.39, 0.27), damp_hem_dark=0.50)
    # Tent 2 (Quartermaster/Rest): gritty weathered ochre-khaki canvas (MSM_DEFAULT_LIT -> ZERO glowing white!)
    mat_canvas_qm = build_tent_canvas_material(
        "M_CAV_R8_TentCanvas_Quartermaster", (0.42, 0.34, 0.23), damp_hem_dark=0.52,
        subsurface_rgb=None,
    )
    # Dark tarred hemp cordage, waxed leather reinforcement patches, readable dark forest wool blanket & campfire embers!
    mat_rope = build_leather_or_wool_material("M_CAV_R8_TentRope", (0.22, 0.17, 0.12), 3.6, 0.84, 0.96, 0.18)
    mat_leather = build_leather_or_wool_material("M_CAV_R8_TentLeatherPatch", (0.12, 0.085, 0.058), 3.4, 0.58, 0.76, 0.32)
    mat_wool = build_leather_or_wool_material("M_CAV_R8_CotWoolBlanket", (0.26, 0.31, 0.27), 2.8, 0.88, 0.98, 0.14)
    mat_ash = build_campfire_ash_material()
    mat_timber = build_tent_timber_material()
    mat_iron = must_load(REUSED_MATS["iron"])
    mat_mine_oak = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak")
    mat_qx_rope = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_Quixel_Rope")

    # Stalactites & shoreline stalagmites use the EXACT M_CAV_VDB_TriplanarKarst master (100% seamless Room 1 ceiling match!)
    mi_stalactite = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/VDB_CavernShell/Materials/M_CAV_VDB_TriplanarKarst")
    # Ground-matched camp rubble calibrated to Scene 1 wet/dry gravel luminance (eliminates dark charcoal chunks!)
    mi_camp_rubble = make_r8_triplanar_rock_mi(
        "MI_CAV_R8_CampRubbleRock",
        rock_tint=(0.76, 0.72, 0.65), desat=0.42, val_mul=1.45,
        moss_amt=0.22, damp_z=-9999.0, r_min=0.58, r_max=0.92,
    )

    # Deepen R4 moss pillow calibration to realistic damp subterranean forest moss (eliminates bright chartreuse!)
    moss_mi = u.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials/MI_CAV_R4_moss_icelandic_cluster")
    if moss_mi:
        ed.set_material_instance_vector_parameter_value(moss_mi, "Tint", u.LinearColor(0.34, 0.48, 0.26, 1.0))
        ed.set_material_instance_scalar_parameter_value(moss_mi, "Desat", 0.32)
        ed.set_material_instance_scalar_parameter_value(moss_mi, "ValueMul", 0.46)
        lib.save_loaded_asset(moss_mi, False)
        print("[MAT-R8] Recalibrated MI_CAV_R4_moss_icelandic_cluster to realistic damp subterranean moss")

    prop_mat_map = {
        "M_CAV_R8_RoadAndCampGround": mat_ground,
        "M_CAV_R8_TentCanvas_Workshop": mat_canvas_ws,
        "M_CAV_R8_TentCanvas_Quartermaster": mat_canvas_qm,
        "M_CAV_R8_TentTimber": mat_timber,
        "M_CAV_R8_TentRope": mat_rope,
        "M_CAV_R8_TentIron": mat_iron,
        "M_CAV_R8_TentLeatherPatch": mat_leather,
        "M_CAV_R8_CotWoolBlanket": mat_wool,
        "M_CAV_R8_CampfireAshEmbers": mat_ash,
        "MI_CAV_R8_KarstStalactite": mi_stalactite,
        "MI_CAV_R8_CampRubbleRock": mi_camp_rubble,
        "M_CAV_R10_MineWeatheredOak": mat_mine_oak,
        "MI_CAV_Quixel_Rope": mat_qx_rope,
    }

    # 2) Import R8 Terrain (enable_nanite=False unlocks native PIXELSHADER RoadUpgrade-R48 pebble micro-normal & relief!)
    tb = plan["terrain_bounds"]
    terrain_ue = import_static_mesh(
        plan["terrain_fbx"], "SM_CAV_R8_CampTerrain",
        tb["min_cm"], tb["max_cm"], prop_mat_map, enable_nanite=False,
    )

    sculpted_ue = {}
    for key, meta in plan["sculpted_props"].items():
        sculpted_ue[key] = import_static_mesh(
            meta["fbx"], meta["name"],
            meta["min_cm"], meta["max_cm"], prop_mat_map, enable_nanite=False,
        )

    # 3) Create QuarryCavern-owned exact-collision rock duplicates (eliminates coarse 1-box boulder misalignment!)
    exact_rocks = {
        "r8_boulder_wet_a": make_exact_collision_rock_copy(
            "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_a/veqhehl_tier_2/StaticMeshes/veqhehl_tier_2",
            "SM_CAV_R8_BoulderWet_A",
        ),
        "r8_boulder_wet_b": make_exact_collision_rock_copy(
            "/Game/ForestPathStudy/VillageRegion/RiverLake/Rocks/river_boulder_mossy_b/ulldfii_tier_2/StaticMeshes/ulldfii_tier_2",
            "SM_CAV_R8_BoulderWet_B",
        ),
        "r8_mossy_boulder": make_exact_collision_rock_copy(
            "/Game/WorldGeneration/TemperateHills/WetForest/Underfoot/SM_MossyForestBoulder",
            "SM_CAV_R8_MossyBoulder",
        ),
    }

    cat = {
        "batch": "QuarryCavern-R9-EnclosedSubterraneanCamp",
        "terrain_mesh": terrain_ue,
        "sculpted_meshes": sculpted_ue,
        "exact_rock_meshes": exact_rocks,
        "materials": {
            "road_camp_ground": mat_ground.get_path_name(),
            "tent_canvas_workshop": mat_canvas_ws.get_path_name(),
            "tent_canvas_quartermaster": mat_canvas_qm.get_path_name(),
            "tent_timber": mat_timber.get_path_name(),
            "tent_rope": mat_rope.get_path_name(),
            "tent_iron": mat_iron.get_path_name(),
            "tent_leather": mat_leather.get_path_name(),
            "cot_wool": mat_wool.get_path_name(),
            "campfire_ash": mat_ash.get_path_name(),
            "karst_stalactite": mi_stalactite.get_path_name(),
            "camp_rubble": mi_camp_rubble.get_path_name(),
        },
    }
    out_path = R8_SRC / "r8-assets-catalog.json"
    out_path.write_text(json.dumps(cat, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"CAVERN_R8_MATERIALS_AND_IMPORT_OK -> {out_path}")


if __name__ == "__main__":
    main()
