"""UE 5.8 Headless Material Authoring & FBX Importer for Quarry Cavern R10 — First Miners' Area ("矿工一区 · 轨道转盘采掘厅").

Authors 4 unified dark-subterranean materials under /Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/:
  - MI_CAV_R10_MineWallRock      (Parent M_CAV_R4_KarstRockDetail: warm-neutral dark charcoal stratified limestone,
                                  ZERO blue/purple wall cast, ZERO neon-green ceiling blobs!)
  - MI_CAV_R10_MineBoulderDark   (Parent M_CAV_R4_KarstRockDetail: dark wet slate karst boulder, subtle moss 0.12)
  - M_CAV_R10_MineWeatheredOak   (Aged damp dark-umber mine oak PBR unifying bents, mezzanine, stairs, carts & portals)
  - M_CAV_R10_MineFloor          (Dedicated calm, functionally-zoned AAA mine ground shader: 2.0cm natural POM,
                                  restrained 0.72x/0.38x analytic normals + 1.05x scanned normals, 4 functional zones:
                                  R=compacted shale earth, G=crushed limestone rail ballast, B=damp ruts/seepage, A=bedrock)

Imports under /Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Meshes/:
  - SM_CAV_R10_Mine01Terrain     (bound to M_CAV_R10_MineFloor, VertexColor=REPLACE, CTF_USE_COMPLEX_AS_SIMPLE)
  - All 11 AAA sculpted kits (including SM_CAV_R10_Mine01VaultShell, SM_CAV_R10_FloorDuckboards, SM_CAV_R10_MineOreCart)
  - Strict <= 1.5 cm UE-vs-Blender bounds assert on every mesh!
"""
import json
from pathlib import Path
import unreal as u

R10_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R10_MineRoom01")
R10_BASE = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01"
R10_MAT  = f"{R10_BASE}/Materials"
R10_MESH = f"{R10_BASE}/Meshes"

R3_TEX = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R3_SinkholeGrotto/Textures"
R4_MAT = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R4_SinkholeGrotto/Materials"
R8_TEX = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/R8_CampGrotto/Textures"

FLOOR_TEX = {
    "stony_c":     "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyColor",
    "stony_n":     "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyNormal",
    "stony_arh":   "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_StonyARH",
    "tire_c":      "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TireColor",
    "tire_n":      "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TireNormal",
    "tire_arh":    "/Game/ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TireARH",
    "cliff_c":     "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffColor",
    "cliff_n":     "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffNormal",
    "cliff_arh":   "/Game/ForestPathStudy/VillageRegion/CliffExposure/T_CliffARH",
    "coal_c":      "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_coal_debris_B",
    "coal_n":      "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_coal_debris_N",
    "raw_n":       "/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_rock_raw_N",
    "moss_c":      "/Game/ForestPathStudy/Materials/T_NordicMoss_BaseColor",
    "moss_n":      "/Game/ForestPathStudy/Materials/T_NordicMoss_Normal",
    "moss_orm":    "/Game/ForestPathStudy/Materials/T_NordicMoss_ORM",
    "quarry_disp": f"{R8_TEX}/T_CAV_R10_QuarryGroundDisp",
}

MINE_GROUND_ROCK_HLSL = r'''
struct FMineRock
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
};

FMineRock K;
float3 N = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float3 wpM = P * 0.01;
float distCam = length(P - Cam);

float nHuge  = K.Noise3(wpM * 0.14 + float3(2.3, 5.7, 1.9));
float nMacro = K.Noise3(wpM * 0.42 + float3(7.1, 3.4, 8.2));
float nMid   = K.Noise3(wpM * 1.35 + float3(11.9, 6.2, 4.5));
float nFine  = K.Noise3(wpM * 3.80 + float3(17.3, 12.1, 9.4));
float var01  = 0.40 * nHuge + 0.34 * nMacro + 0.18 * nMid + 0.08 * nFine;

float3 triW = pow(abs(N), 5.0) + 1e-4;
triW /= (triW.x + triW.y + triW.z);

float3 pWarp = wpM + float3(nMacro - 0.5, nMid - 0.5, (nMacro - 0.5) * 0.4) * 0.16;
float2 uvX_a = float2(pWarp.y, -pWarp.z) / 2.15;
float2 uvY_a = float2(pWarp.x, -pWarp.z) / 2.15;
float2 uvZ_a = float2(pWarp.x,  pWarp.y) / 2.15;

float2 uvX_b = float2(pWarp.y, -pWarp.z) / 1.38 + float2(0.27, 0.41);
float2 uvY_b = float2(pWarp.x, -pWarp.z) / 1.38 + float2(0.53, 0.19);
float2 uvZ_b = float2(pWarp.x,  pWarp.y) / 1.38 + float2(0.17, 0.67);

float2 uvX_d = float2(wpM.y, -wpM.z) / 0.68;
float2 uvY_d = float2(wpM.x, -wpM.z) / 0.68;
float2 uvZ_d = float2(wpM.x,  wpM.y) / 0.68;

float3 cliffCol = float3(0.16, 0.16, 0.16);
float3 cliffARH = float3(0.84, 0.84, 0.50);
float3 coalCol  = float3(0.08, 0.08, 0.08);
float3 mossCol  = float3(0.08, 0.11, 0.06);
float3 mossORM  = float3(0.84, 0.88, 0.0);
float3 pertWS   = float3(0.0, 0.0, 0.0);

float nearFade = 1.0 - smoothstep(550.0, 1800.0, distCam);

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

    float3 bXa = Texture2DSampleGrad(CoalCol, CoalColSampler, uvX_b, gxXb, gyXb).rgb;
    float3 bYa = Texture2DSampleGrad(CoalCol, CoalColSampler, uvY_b, gxYb, gyYb).rgb;
    float3 bZa = Texture2DSampleGrad(CoalCol, CoalColSampler, uvZ_b, gxZb, gyZb).rgb;
    coalCol = bXa * triW.x + bYa * triW.y + bZa * triW.z;

    float3 bnX = UnpackNormalMap(Texture2DSampleGrad(CoalNrm, CoalNrmSampler, uvX_b, gxXb, gyXb));
    float3 bnY = UnpackNormalMap(Texture2DSampleGrad(CoalNrm, CoalNrmSampler, uvY_b, gxYb, gyYb));
    float3 bnZ = UnpackNormalMap(Texture2DSampleGrad(CoalNrm, CoalNrmSampler, uvZ_b, gxZb, gyZb));

    float3 fnX = float3(0,0,1), fnY = float3(0,0,1), fnZ = float3(0,0,1);
    [branch] if (nearFade > 0.02)
    {
        fnX = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvX_d, ddx(uvX_d), ddy(uvX_d)));
        fnY = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvY_d, ddx(uvY_d), ddy(uvY_d)));
        fnZ = UnpackNormalMap(Texture2DSampleGrad(RawNrm, RawNrmSampler, uvZ_d, ddx(uvZ_d), ddy(uvZ_d)));
    }

    float3 mNrm = float3(0,0,1);
    [branch] if (MossAmt > 0.005)
    {
        float2 uvM = wpM.xy / 1.70;
        float2 gmx = ddx(uvM), gmy = ddy(uvM);
        mossCol = Texture2DSampleGrad(MossCol, MossColSampler, uvM, gmx, gmy).rgb;
        mossORM = Texture2DSampleGrad(MossORM, MossORMSampler, uvM, gmx, gmy).rgb;
        mNrm = UnpackNormalMap(Texture2DSampleGrad(MossNrm, MossNrmSampler, uvM, gmx, gmy));
    }

    float cMixN = saturate(CoalMix * (0.72 + 0.48 * nMid));
    float2 xyX = lerp(nXa.xy, bnX.xy, cMixN) * 1.08 + fnX.xy * (0.42 * nearFade);
    float2 xyY = lerp(nYa.xy, bnY.xy, cMixN) * 1.08 + fnY.xy * (0.42 * nearFade);
    float2 xyZ = lerp(nZa.xy, bnZ.xy, cMixN) * 1.08 + fnZ.xy * (0.42 * nearFade);

    float upMossW = smoothstep(0.56, 0.88, N.z) * saturate(MossAmt) * saturate(0.45 + 0.55 * nMid);
    xyZ = lerp(xyZ, mNrm.xy * 0.90, upMossW * 0.50);

    pertWS = triW.x * float3(0.0, xyX.x, -xyX.y)
           + triW.y * float3(xyY.x, 0.0, -xyY.y)
           + triW.z * float3(xyZ.x, xyZ.y, 0.0);
}
#else
{
    // Full 3-axis world-space triplanar for UE 5.8 Nanite Compute Shaders & RT HitGroups (ZERO vertical streaking!)
    float3 cXa = Texture2DSampleLevel(CliffCol, CliffColSampler, uvX_a, 0.5).rgb;
    float3 cYa = Texture2DSampleLevel(CliffCol, CliffColSampler, uvY_a, 0.5).rgb;
    float3 cZa = Texture2DSampleLevel(CliffCol, CliffColSampler, uvZ_a, 0.5).rgb;
    cliffCol = cXa * triW.x + cYa * triW.y + cZa * triW.z;

    float3 aXa = Texture2DSampleLevel(CliffARH, CliffARHSampler, uvX_a, 0.5).rgb;
    float3 aYa = Texture2DSampleLevel(CliffARH, CliffARHSampler, uvY_a, 0.5).rgb;
    float3 aZa = Texture2DSampleLevel(CliffARH, CliffARHSampler, uvZ_a, 0.5).rgb;
    cliffARH = aXa * triW.x + aYa * triW.y + aZa * triW.z;

    float3 nXa = UnpackNormalMap(Texture2DSampleLevel(CliffNrm, CliffNrmSampler, uvX_a, 0.5));
    float3 nYa = UnpackNormalMap(Texture2DSampleLevel(CliffNrm, CliffNrmSampler, uvY_a, 0.5));
    float3 nZa = UnpackNormalMap(Texture2DSampleLevel(CliffNrm, CliffNrmSampler, uvZ_a, 0.5));

    float3 bXa = Texture2DSampleLevel(CoalCol, CoalColSampler, uvX_b, 0.5).rgb;
    float3 bYa = Texture2DSampleLevel(CoalCol, CoalColSampler, uvY_b, 0.5).rgb;
    float3 bZa = Texture2DSampleLevel(CoalCol, CoalColSampler, uvZ_b, 0.5).rgb;
    coalCol = bXa * triW.x + bYa * triW.y + bZa * triW.z;

    float3 bnX = UnpackNormalMap(Texture2DSampleLevel(CoalNrm, CoalNrmSampler, uvX_b, 0.5));
    float3 bnY = UnpackNormalMap(Texture2DSampleLevel(CoalNrm, CoalNrmSampler, uvY_b, 0.5));
    float3 bnZ = UnpackNormalMap(Texture2DSampleLevel(CoalNrm, CoalNrmSampler, uvZ_b, 0.5));

    float3 fnX = float3(0,0,1), fnY = float3(0,0,1), fnZ = float3(0,0,1);
    [branch] if (nearFade > 0.02)
    {
        fnX = UnpackNormalMap(Texture2DSampleLevel(RawNrm, RawNrmSampler, uvX_d, 0.5));
        fnY = UnpackNormalMap(Texture2DSampleLevel(RawNrm, RawNrmSampler, uvY_d, 0.5));
        fnZ = UnpackNormalMap(Texture2DSampleLevel(RawNrm, RawNrmSampler, uvZ_d, 0.5));
    }

    float3 mNrm = float3(0,0,1);
    [branch] if (MossAmt > 0.005)
    {
        float2 uvM = wpM.xy / 1.70;
        mossCol = Texture2DSampleLevel(MossCol, MossColSampler, uvM, 0.5).rgb;
        mossORM = Texture2DSampleLevel(MossORM, MossORMSampler, uvM, 0.5).rgb;
        mNrm = UnpackNormalMap(Texture2DSampleLevel(MossNrm, MossNrmSampler, uvM, 0.5));
    }

    float cMixN = saturate(CoalMix * (0.72 + 0.48 * nMid));
    float2 xyX = lerp(nXa.xy, bnX.xy, cMixN) * 1.08 + fnX.xy * (0.42 * nearFade);
    float2 xyY = lerp(nYa.xy, bnY.xy, cMixN) * 1.08 + fnY.xy * (0.42 * nearFade);
    float2 xyZ = lerp(nZa.xy, bnZ.xy, cMixN) * 1.08 + fnZ.xy * (0.42 * nearFade);

    float upMossW = smoothstep(0.56, 0.88, N.z) * saturate(MossAmt) * saturate(0.45 + 0.55 * nMid);
    xyZ = lerp(xyZ, mNrm.xy * 0.90, upMossW * 0.50);

    pertWS = triW.x * float3(0.0, xyX.x, -xyX.y)
           + triW.y * float3(xyY.x, 0.0, -xyY.y)
           + triW.z * float3(xyZ.x, xyZ.y, 0.0);
}
#endif

pertWS -= N * dot(pertWS, N);
float3 outNormalWS = normalize(N + pertWS * 1.22);

// Exact cool-neutral charcoal-slate calibration matching M_CAV_R10_MineFloor & M_CAV_VDB_TriplanarKarst!
float3 lumaW = float3(0.299, 0.587, 0.114);
float3 desatCliff = lerp(cliffCol, dot(cliffCol, lumaW).xxx, saturate(Desat));
float3 rockCal = desatCliff * RockTint * ValueMul;

float3 desatCoal = lerp(coalCol, dot(coalCol, lumaW).xxx, saturate(Desat * 0.55));
float3 balCal = (desatCoal * (RockTint * 2.58) + float3(0.011, 0.012, 0.014)) * ValueMul;

float coalW = saturate(CoalMix * (0.65 + 0.55 * nMid));
float3 col = lerp(rockCal, balCal, coalW) * lerp(0.84, 1.14, var01);

// Subtle upward-facing limestone grit continuity with cavern floor
float upFace = smoothstep(0.42, 0.88, outNormalWS.z);
col *= lerp(0.92, 1.04, upFace);

// Restrained deep damp cave moss on boulders when MossAmt > 0 (muted dark forest-slate moss, NEVER lime-yellow!)
float mossMask = smoothstep(0.54, 0.86, outNormalWS.z) * saturate(MossAmt) * saturate(0.38 + 0.68 * nMid);
float3 mossMuted = lerp(mossCol, dot(mossCol, lumaW).xxx, 0.42) * float3(0.32, 0.40, 0.30) * ValueMul * lerp(0.82, 1.14, nFine);
col = lerp(col, mossMuted, mossMask * 0.72);

// Floor-contact capillary damp darkening + VertexColor mud/grime skirt so plinths, walls, rubble & boulders melt organically into the cavern floor!
float hasVC = 1.0 - step(0.992, VC.r) * step(0.992, VC.g) * step(0.992, VC.b);
float vcSkirt = hasVC * saturate(1.0 - VC.r);
float vcAO    = lerp(1.0, clamp(VC.g, 0.42, 1.0), hasVC);
float hAbove = max(0.0, P.z - DampBaseZ);
float zDamp  = (1.0 - smoothstep(0.0, max(6.0, DampHeight), hAbove)) * (0.72 + 0.28 * nMid);
float dampZone = saturate(max(zDamp, vcSkirt * (0.78 + 0.30 * nMid)));
col = lerp(col, col * float3(0.56, 0.58, 0.61), dampZone * 0.58);

float rough = lerp(0.72, 0.92, saturate(cliffARH.g * 0.80 + 0.20 * (1.0 - nFine)));
rough = lerp(rough, 0.86, mossMask * 0.50);
rough = lerp(rough, clamp(rough * 0.72, 0.46, 0.74), dampZone * 0.68);

float outAO = clamp(lerp(0.66, 1.0, cliffARH.r) * lerp(0.84, 1.02, upFace) * vcAO, 0.36, 1.0);
col *= lerp(0.74, 1.02, outAO);

OutNormalWS = outNormalWS;
OutRough    = clamp(rough, 0.46, 0.96);
OutAO       = outAO;
return saturate(col);
'''

TIMBER_TEX = {
    "c":   "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces/T_ChapelTimber_Color",
    "n":   "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces/T_ChapelTimber_NormalDX",
    "arh": "/Game/WorldGeneration/TemperateHills/OldChapel/Textures/Surfaces/T_ChapelTimber_ARH",
}

ROPE_TEX = {
    "c":   "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures/T_StableRope_BaseColor",
    "n":   "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures/T_StableRope_NormalDX",
    "orm": "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures/T_StableRope_ORM",
}

MINE_OAK_HLSL = r'''
struct FMineOak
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
};

FMineOak W;
float3 wpM = P * 0.01;
float3 nWS = normalize(N_ws + float3(0.0, 0.0, 1e-4));

// Detect whether mesh carries authored per-board vertex colors (R=1-mud, G=AO<=0.96, B=plankSeed) vs default (1,1,1)
float hasVC     = 1.0 - step(0.992, VC.r) * step(0.992, VC.g) * step(0.992, VC.b);
float mudHem    = hasVC * saturate(1.0 - VC.r);
float vertAO    = lerp(1.0, clamp(VC.g, 0.34, 1.0), hasVC);
float plankSeed = lerp(W.Hash31(floor(wpM * float3(2.8, 0.72, 1.2)) + float3(3.7, 9.1, 2.3)), saturate(VC.b), hasVC);

// Multi-scale world-space subterranean weathering, coal-dust grime & moisture streaking
float nHuge  = W.Noise3(wpM * 0.16 + float3(1.4, 5.2, 3.1));
float nMacro = W.Noise3(wpM * 0.48 + float3(3.1, 7.4, 1.9));
float nMid   = W.Noise3(wpM * 1.65 + float3(11.7, 2.3, 5.8));
float nFine  = W.Noise3(wpM * 4.60 + float3(19.3, 13.1, 8.2));
float weather01 = 0.34 * nHuge + 0.34 * nMacro + 0.22 * nMid + 0.10 * nFine;

// Anti-tiling dual-scale UV sampling: breaks up recurring dark knots/stains across wide timber decks & long beams!
float2 uvA = UV;
float2 uvB = UV * float2(0.79, 1.23) + float2(plankSeed * 1.73 + 0.41, frac(plankSeed * 3.17) * 1.59 + 0.29);
float blendB = smoothstep(0.32, 0.76, nMacro * 0.65 + nMid * 0.35) * 0.56;

float3 baseCol = float3(0.18, 0.15, 0.12);
float3 nrmTS   = float3(0.0, 0.0, 1.0);
float3 arh     = float3(0.85, 0.80, 0.50);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 duxA = ddx(uvA), duyA = ddy(uvA);
    float2 duxB = duxA * float2(0.79, 1.23), duyB = duyA * float2(0.79, 1.23);
    float3 cA = Texture2DSampleGrad(ColTex, ColTexSampler, uvA, duxA, duyA).rgb;
    float3 cB = Texture2DSampleGrad(ColTex, ColTexSampler, uvB, duxB, duyB).rgb;
    float3 nA = UnpackNormalMap(Texture2DSampleGrad(NrmTex, NrmTexSampler, uvA, duxA, duyA));
    float3 nB = UnpackNormalMap(Texture2DSampleGrad(NrmTex, NrmTexSampler, uvB, duxB, duyB));
    float3 aA = Texture2DSampleGrad(ArhTex, ArhTexSampler, uvA, duxA, duyA).rgb;
    float3 aB = Texture2DSampleGrad(ArhTex, ArhTexSampler, uvB, duxB, duyB).rgb;
    baseCol = lerp(cA, cB, blendB);
    nrmTS   = normalize(lerp(nA, nB, blendB * 0.65));
    arh     = lerp(aA, aB, blendB);
}
#else
{
    float3 cA = Texture2DSampleLevel(ColTex, ColTexSampler, uvA, 1.0).rgb;
    float3 cB = Texture2DSampleLevel(ColTex, ColTexSampler, uvB, 1.0).rgb;
    baseCol = lerp(cA, cB, blendB);
    nrmTS   = UnpackNormalMap(Texture2DSampleLevel(NrmTex, NrmTexSampler, uvA, 1.0));
    arh     = Texture2DSampleLevel(ArhTex, ArhTexSampler, uvA, 1.0).rgb;
}
#endif

// Per-board randomized tint, value & desaturation (clear wood hierarchy across beams, decks & rail sleepers!)
float pShift  = (plankSeed - 0.5) * 2.0;  // [-1, +1] per plank
float boardT  = saturate(0.50 + 0.44 * pShift + 0.24 * (nHuge - 0.5));
float luma    = dot(baseCol, float3(0.299, 0.587, 0.114));
float3 desatCol = lerp(baseCol, luma.xxx, saturate(DesatAmt + 0.16 * (1.0 - boardT)));

float3 ageTint = lerp(TintCool, TintWarm, boardT);
float valJitter = 1.0 + pShift * (PlankVar * 0.42);
float3 col = desatCol * ageTint * ValueMul * valJitter * lerp(0.76, 1.22, weather01);

// Organic sparse heavy-usage wood scratches, cart/boot gouges, frayed splinter scuffs & drying checks!
// Uses jittered Voronoi/cell-anchored random-angle micro-strokes (eliminates regular parallel contour stripes!)
float3 wpScr = wpM * 1.15;
float wearCluster = smoothstep(0.46, 0.84, W.Noise3(wpM * 0.72 + float3(5.3, 14.1, 2.7)) * 0.65 + nMid * 0.35);
float upFace      = smoothstep(0.52, 0.88, nWS.z);

// Layer 1 & 2: Jittered per-cell random-angle straight drag scratches (each cell picks its own angle, length & presence!)
float scHits = 0.0;
float scDark = 0.0;
[unroll]
for (int li = 0; li < 2; li++)
{
    float scScale = (li == 0) ? 2.6 : 5.2;
    float2 cellUV = UV * float2(scScale * 0.65, scScale * 1.45) + float2(plankSeed * (4.3 + li * 3.1), li * 7.7);
    float2 cid = floor(cellUV);
    float2 cf  = frac(cellUV) - 0.5;
    float hA = W.Hash31(float3(cid, plankSeed * 19.0 + li * 11.3));
    float hB = W.Hash31(float3(cid + 17.3, plankSeed * 23.0 + li * 5.7));
    float hC = W.Hash31(float3(cid + 41.9, plankSeed * 31.0 + li * 8.9));
    // Sparse authentic occurrence (~36% of cells carry a visible drag gouge, never uniform cross-hatching!)
    float active = smoothstep(0.58, 0.86, hA);
    // Slight grain-biased random angle (-35..+35 deg from plank axis for realistic cart/boot scrapes)
    float ang = (hB - 0.5) * 1.25;
    float ca = cos(ang), sa = sin(ang);
    float2 rc = float2(cf.x * ca - cf.y * sa, cf.x * sa + cf.y * ca);
    // Subtle organic fiber jitter along the scratch length
    float wobble = (W.Noise3(float3(cellUV * 2.8, hC * 12.0)) - 0.5) * 0.045;
    float dPerp = abs(rc.y + (hC - 0.5) * 0.28 + wobble);
    float dAlong = abs(rc.x) / lerp(0.24, 0.46, hA);
    float lenMask = 1.0 - smoothstep(0.62, 1.0, dAlong);
    float width = (li == 0) ? 0.026 : 0.020;
    float lineS = (1.0 - smoothstep(0.0, width, dPerp)) * lenMask * active;
    float troughS = (1.0 - smoothstep(0.0, width * 1.4, abs(rc.y + (hC - 0.5) * 0.28 + wobble - width * 0.85))) * lenMask * active;
    scHits = max(scHits, lineS * ((li == 0) ? 0.92 : 0.70));
    scDark = max(scDark, troughS * ((li == 0) ? 0.80 : 0.55));
}
// Layer 3: Subtle longitudinal grain splinters & deep drying checks (rare & natural)
float checkWob = (W.Noise3(float3(UV.x * 0.65, UV.y * 1.8, plankSeed * 5.1)) - 0.5) * 0.35;
float deepCheck = (1.0 - smoothstep(0.0, 0.028, abs(W.Noise3(float3(UV.x * 0.28, UV.y * 5.4 + checkWob, plankSeed * 13.0)) - 0.5)))
                * smoothstep(0.56, 0.86, nMid) * saturate(ScratchAmt);
float scFine   = saturate(scHits * (0.48 + 0.52 * wearCluster) * saturate(ScratchAmt));
float scTrough = saturate(scDark * (0.48 + 0.52 * wearCluster) * saturate(ScratchAmt));
// Heavy boot/cart wear scuff path on upward walkable planks (matte abrasion + oil/soot darkening)
float bootScuff = upFace * smoothstep(0.36, 0.78, nMacro * 0.55 + nMid * 0.45) * saturate(ScratchAmt);
// Natural aged scraped raw-oak fiber (warm matte tan, never over-bright!) + darkened gouge beds & drying splits
float3 rawFiber = col * float3(1.36, 1.28, 1.18) + float3(0.016, 0.013, 0.009);
col = lerp(col, col * float3(0.58, 0.55, 0.52), scTrough * 0.42);
col = lerp(col, rawFiber, scFine * (0.54 + 0.22 * upFace));
col = lerp(col, col * float3(0.46, 0.43, 0.41), deepCheck * 0.68);
col = lerp(col, col * float3(0.76, 0.74, 0.72), bootScuff * 0.36);

// Subtle dark grain-groove emphasis using height channel (ARH.b)
float groove = smoothstep(0.18, 0.72, arh.b);
col *= lerp(0.70, 1.08, groove);

// Upward-facing charcoal quarry-shale dust settling in horizontal plank grooves & buried rail ties!
float dustMask = saturate(upFace * DustAmt * (0.42 + 0.58 * nMid) * lerp(1.20, 0.60, groove));
float3 shaleDust = float3(0.115, 0.122, 0.130) * lerp(0.82, 1.18, nFine);
col = lerp(col, shaleDust, dustMask * 0.62);

// Oxidized iron-rust bleed along rail sleepers & spike fasteners (active on MI_CAV_R10_MineRailSleeper!)
float rustPatch = smoothstep(0.46, 0.84, nMid * 0.62 + nFine * 0.38) * saturate(RustBleed);
float3 rustCol  = float3(0.155, 0.072, 0.042) * lerp(0.80, 1.20, nFine);
col = lerp(col, rustCol, rustPatch * 0.46);

// Strong floor-contact capillary damp wicking & mud splash near cavern ground/water (VC.r + DampMul)
float dampMask = saturate(mudHem * DampMul * (0.74 + 0.36 * nMid));
col = lerp(col, col * float3(0.46, 0.46, 0.47), dampMask * 0.82);

// Tactile rough-hewn oak normal boost + carved gouge/check normal grooves + damp moisture sheen at floor base
float2 scrGrad = float2((scFine - scTrough) * 0.55, (deepCheck - scTrough * 0.65) * 0.52) * saturate(ScratchAmt);
float3 outN = normalize(float3(nrmTS.xy * 1.32 + scrGrad, max(0.22, nrmTS.z)));
float rough = lerp(0.66, 0.94, saturate(arh.g * 0.84 + 0.16 * (1.0 - nFine)));
rough = lerp(rough, 0.94, scFine * 0.60);
rough = lerp(rough, clamp(rough - 0.10, 0.54, 0.86), bootScuff * 0.45);
rough = lerp(rough, 0.92, dustMask * 0.55);
rough = lerp(rough, clamp(rough * 0.64, 0.42, 0.70), dampMask);

// Combined scan AO + vertex crevice AO + darkened deep drying splits
float outAO = saturate(lerp(0.60, 1.0, arh.r) * vertAO * lerp(0.84, 1.04, groove) * (1.0 - deepCheck * 0.35));
col *= lerp(0.74, 1.02, outAO);

OutNormal = outN;
OutRough  = clamp(rough, 0.40, 0.96);
OutAO     = clamp(outAO, 0.34, 1.0);
return saturate(col);
'''

lib = u.EditorAssetLibrary
ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

# -----------------------------------------------------------------------------
# Dedicated AAA Mine Room 01 Ground HLSL (Calm 2.0 cm POM, Functional 4-Zone Blend,
# Warm-Neutral Dark Subterranean Charcoal-Slate Palette — ZERO forced spikes or blue cast!)
# Vertex Color Channels:
#   R = Compacted Dark Shale & Tamped Haulage Dirt (central court, walkways, work bays)
#   G = Crushed Limestone Rail Ballast & Quarry Grit (rail beds, turntable collar, chute apron)
#   B = Damp Wheel Ruts & Shallow Seepage Film (subtle wet sheen, matte crevices)
#   A = Exposed Layered Karst Bedrock Outcrops (wall-foot fringes & East excavation bank)
# -----------------------------------------------------------------------------
MINE_FLOOR_HLSL = r'''
struct FMineFloor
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

    float2 DomainWarp(float2 pM)
    {
        float2 w1 = float2(
            Noise(pM * 0.21 + float2(2.3, 6.1)) - 0.5,
            Noise(pM * 0.21 + float2(7.9, 1.7)) - 0.5
        );
        float2 w2 = float2(
            Noise(pM * 0.57 + float2(4.7, 10.3)) - 0.5,
            Noise(pM * 0.57 + float2(12.1, 5.9)) - 0.5
        );
        return w1 * 0.36 + w2 * 0.12;
    }

    void HexLattice(float2 uv, out float2 v0, out float2 v1, out float2 v2, out float3 bw)
    {
        float2 s = float2(uv.x + uv.y * 0.57735027, uv.y * 1.15470054);
        float2 i = floor(s);
        float2 f = frac(s);
        if (f.x > f.y)
        {
            v0 = i; v1 = i + float2(1.0, 0.0); v2 = i + float2(1.0, 1.0);
            bw = float3(1.0 - f.x, f.x - f.y, f.y);
        }
        else
        {
            v0 = i; v1 = i + float2(0.0, 1.0); v2 = i + float2(1.0, 1.0);
            bw = float3(1.0 - f.y, f.y - f.x, f.x);
        }
    }

    // Calm, physically grounded subterranean quarry heightfield (no over-boosted contrast!)
    float EvalDispH(Texture2D DispT, SamplerState Smp, float2 pM, float rockW, float ballastW, float2 dpx, float2 dpy)
    {
        float2x2 r1 = float2x2(0.857167, 0.515038, -0.515038, 0.857167);
        float2 uv1 = mul(r1, pM) / 2.45 + float2(0.17, 0.43);
        float4 d1 = Texture2DSampleGrad(DispT, Smp, uv1, mul(r1, dpx) / 2.45, mul(r1, dpy) / 2.45);

        float2x2 r2 = float2x2(0.656059, -0.754710, 0.754710, 0.656059);
        float2 uv2 = mul(r2, pM) / 1.28 + float2(0.61, 0.29);
        float4 d2 = Texture2DSampleGrad(DispT, Smp, uv2, mul(r2, dpx) / 1.28, mul(r2, dpy) / 1.28);

        float hBroad = lerp(d1.r, d1.b, saturate(0.22 + 0.58 * rockW));
        float hGrit  = lerp(d2.g, d2.a, 0.35);
        float h = lerp(hBroad, hGrit, saturate(0.32 + 0.38 * ballastW)) + (d2.a - 0.5) * 0.14;
        return saturate((h - 0.5) * 0.92 + 0.5);
    }

    void SampleHexFull(Texture2D ColT, Texture2D NrmT, SamplerState Smp, float2 uv, float2 dux, float2 duy, float seed, out float3 outCol, out float3 outNrm)
    {
        float2 v0, v1, v2; float3 bw;
        HexLattice(uv, v0, v1, v2, bw);
        float2 h0 = Hash(v0 + seed), h1 = Hash(v1 + seed), h2 = Hash(v2 + seed);
        float2x2 r0 = Rot2((h0.x - 0.5) * 6.2831853), r1 = Rot2((h1.x - 0.5) * 6.2831853), r2 = Rot2((h2.x - 0.5) * 6.2831853);
        float2 uv0 = mul(r0, uv) + h0 * 7.31, uv1 = mul(r1, uv) + h1 * 7.31, uv2 = mul(r2, uv) + h2 * 7.31;
        float2 gx0 = mul(r0, dux), gy0 = mul(r0, duy), gx1 = mul(r1, dux), gy1 = mul(r1, duy), gx2 = mul(r2, dux), gy2 = mul(r2, duy);

        float3 c0 = Texture2DSampleGrad(ColT, Smp, uv0, gx0, gy0).rgb;
        float3 c1 = Texture2DSampleGrad(ColT, Smp, uv1, gx1, gy1).rgb;
        float3 c2 = Texture2DSampleGrad(ColT, Smp, uv2, gx2, gy2).rgb;
        float3 n0 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv0, gx0, gy0));
        float3 n1 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv1, gx1, gy1));
        float3 n2 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv2, gx2, gy2));
        n0.xy = mul(transpose(r0), n0.xy); n1.xy = mul(transpose(r1), n1.xy); n2.xy = mul(transpose(r2), n2.xy);

        float3 w = pow(max(bw, 1e-4), 2.6);
        w /= max(w.x + w.y + w.z, 1e-4);
        outCol = c0 * w.x + c1 * w.y + c2 * w.z;
        outNrm = normalize(n0 * w.x + n1 * w.y + n2 * w.z);
    }

    void SampleHexFullARH(Texture2D ColT, Texture2D NrmT, Texture2D ArhT, SamplerState Smp, float2 uv, float2 dux, float2 duy, float seed, out float3 outCol, out float3 outNrm, out float3 outARH)
    {
        float2 v0, v1, v2; float3 bw;
        HexLattice(uv, v0, v1, v2, bw);
        float2 h0 = Hash(v0 + seed), h1 = Hash(v1 + seed), h2 = Hash(v2 + seed);
        float2x2 r0 = Rot2((h0.x - 0.5) * 6.2831853), r1 = Rot2((h1.x - 0.5) * 6.2831853), r2 = Rot2((h2.x - 0.5) * 6.2831853);
        float2 uv0 = mul(r0, uv) + h0 * 7.31, uv1 = mul(r1, uv) + h1 * 7.31, uv2 = mul(r2, uv) + h2 * 7.31;
        float2 gx0 = mul(r0, dux), gy0 = mul(r0, duy), gx1 = mul(r1, dux), gy1 = mul(r1, duy), gx2 = mul(r2, dux), gy2 = mul(r2, duy);

        float3 a0 = Texture2DSampleGrad(ArhT, Smp, uv0, gx0, gy0).rgb;
        float3 a1 = Texture2DSampleGrad(ArhT, Smp, uv1, gx1, gy1).rgb;
        float3 a2 = Texture2DSampleGrad(ArhT, Smp, uv2, gx2, gy2).rgb;
        float3 c0 = Texture2DSampleGrad(ColT, Smp, uv0, gx0, gy0).rgb;
        float3 c1 = Texture2DSampleGrad(ColT, Smp, uv1, gx1, gy1).rgb;
        float3 c2 = Texture2DSampleGrad(ColT, Smp, uv2, gx2, gy2).rgb;
        float3 n0 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv0, gx0, gy0));
        float3 n1 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv1, gx1, gy1));
        float3 n2 = UnpackNormalMap(Texture2DSampleGrad(NrmT, Smp, uv2, gx2, gy2));
        n0.xy = mul(transpose(r0), n0.xy); n1.xy = mul(transpose(r1), n1.xy); n2.xy = mul(transpose(r2), n2.xy);

        float3 w = pow(max(bw, 1e-4), 2.6) * (0.45 + float3(a0.b, a1.b, a2.b) * 1.10);
        w /= max(w.x + w.y + w.z, 1e-4);
        outCol = c0 * w.x + c1 * w.y + c2 * w.z;
        outNrm = normalize(n0 * w.x + n1 * w.y + n2 * w.z);
        outARH = a0 * w.x + a1 * w.y + a2 * w.z;
    }

    void SampleHexAtlas(Texture2D ColT, Texture2D NrmT, Texture2D ArhT, SamplerState Smp, float2 uv, float2 tileIdx, float2 atlasDims, float2 dux, float2 duy, float seed, out float3 outCol, out float3 outNrm, out float3 outARH)
    {
        float2 v0, v1, v2; float3 bw;
        HexLattice(uv, v0, v1, v2, bw);
        float2 h0 = Hash(v0 + tileIdx * 13.7 + seed), h1 = Hash(v1 + tileIdx * 13.7 + seed), h2 = Hash(v2 + tileIdx * 13.7 + seed);
        float2x2 r0 = Rot2((h0.x - 0.5) * 6.2831853), r1 = Rot2((h1.x - 0.5) * 6.2831853), r2 = Rot2((h2.x - 0.5) * 6.2831853);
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
        n0.xy = mul(transpose(r0), n0.xy); n1.xy = mul(transpose(r1), n1.xy); n2.xy = mul(transpose(r2), n2.xy);

        float3 w = pow(max(bw, 1e-4), 2.6) * (0.45 + float3(a0.b, a1.b, a2.b) * 1.10);
        w /= max(w.x + w.y + w.z, 1e-4);
        outCol = c0 * w.x + c1 * w.y + c2 * w.z;
        outNrm = normalize(n0 * w.x + n1 * w.y + n2 * w.z);
        outARH = a0 * w.x + a1 * w.y + a2 * w.z;
    }

    float3 BlendRNM(float3 baseN, float3 detN)
    {
        float3 t = baseN + float3(0.0, 0.0, 1.0);
        float3 u = detN * float3(-1.0, -1.0, 1.0);
        return normalize(t * (dot(t, u) / max(t.z, 1e-4)) - u);
    }
};

FMineFloor R;
float3 nrm = normalize(N + float3(0.0, 0.0, 1e-4));
float2 wpM = P.xy * 0.01;

// Functional 4-zone vertex weights authored in SM_CAV_R10_Mine01Terrain:
//   R = Compacted Shale/Haulage Dirt, G = Crushed Rail Ballast, B = Damp Wheel Ruts/Seepage, A = Karst Bedrock
float wShale   = saturate(VC.r);
float wBallast = saturate(VC.g);
float wMoist   = saturate(VC.b);
float wRock    = saturate(VC.a);

float nHuge  = R.Noise(wpM * 0.08 + float2(1.4, 9.2));
float nMacro = R.Noise(wpM * 0.21 + float2(3.1, 7.4));
float nMid   = R.Noise(wpM * 0.56 + float2(11.3, 2.7));
float nFine  = R.Noise(wpM * 1.85 + float2(27.9, 14.2));
float var01  = 0.42 * nHuge + 0.34 * nMacro + 0.17 * nMid + 0.07 * nFine;
float slopeRock = smoothstep(0.14, 0.44, 1.0 - saturate(nrm.z));

float3 shaleCol = float3(0.10, 0.095, 0.09), shaleNrm = float3(0,0,1), shaleARH = float3(0.82, 0.88, 0.5);
float3 mudCol   = float3(0.06, 0.056, 0.05), mudNrm   = float3(0,0,1), mudARH   = float3(0.78, 0.62, 0.45);
float3 rockCol  = float3(0.09, 0.09, 0.088), rockNrm  = float3(0,0,1), rockARH  = float3(0.84, 0.82, 0.5);
float3 balCol   = float3(0.08, 0.078, 0.075), balNrm  = float3(0,0,1);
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

    // 1) Goldilocks natural 3.2 cm POM (12 coarse + 4 binary) — tactile crushed stone & shale depth without artificial spikes!
    float distFade = 1.0 - smoothstep(750.0, 2200.0, distCam);
    float grazeFade = smoothstep(0.16, 0.44, viewN);
    float pomDepthM = 0.032 * distFade * grazeFade;

    float2 pHitM = wpM;
    [branch] if (pomDepthM > 0.0012)
    {
        float3 vTan = viewWS - nrm * dot(viewWS, nrm);
        float2 maxOffM = -(vTan.xy) * (pomDepthM / max(0.40, viewN));
        float offLen = length(maxOffM);
        if (offLen > 0.056) maxOffM *= (0.056 / offLen);

        const int COARSE_STEPS = 12;
        float invSteps = 1.0 / (float)COARSE_STEPS;
        float prevT = 0.0, curT = 1.0, curH = 0.5;
        bool hitFound = false;

        [loop] for (int i = 0; i <= COARSE_STEPS; ++i)
        {
            float t = (float)i * invSteps;
            float rayH = 1.0 - t;
            float hTest = R.EvalDispH(QuarryDisp, QuarryDispSampler, wpM + (t - 0.45) * maxOffM, wRock, wBallast, dpx, dpy);
            if (rayH <= hTest) { curT = t; curH = hTest; hitFound = true; break; }
            prevT = t; curH = hTest;
        }
        float hitT = curT;
        if (hitFound && curT > 0.0)
        {
            float loT = prevT, hiT = curT;
            [unroll] for (int b = 0; b < 4; ++b)
            {
                float midT = 0.5 * (loT + hiT);
                float hMid = R.EvalDispH(QuarryDisp, QuarryDispSampler, wpM + (midT - 0.45) * maxOffM, wRock, wBallast, dpx, dpy);
                if (hMid >= (1.0 - midT)) { hiT = midT; curH = hMid; } else { loT = midT; }
            }
            hitT = 0.5 * (loT + hiT);
        }
        pHitM = wpM + (hitT - 0.45) * maxOffM;
        hitH = curH;

        // Crisp, balanced 4-tap micro-crevice self-shadowing (natural stone grit relief without black cracks!)
        float2 shDirM = float2(0.020, -0.024) * distFade;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 4; ++s)
        {
            float sf = (float)s * 0.25;
            float hSh = R.EvalDispH(QuarryDisp, QuarryDispSampler, pHitM + shDirM * sf, wRock, wBallast, dpx, dpy);
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.17)) * 2.3);
        }
        pomShadow = clamp(1.0 - shOcc * 0.34 * distFade, 0.66, 1.0);
    }
    else
    {
        hitH = R.EvalDispH(QuarryDisp, QuarryDispSampler, wpM, wRock, wBallast, dpx, dpy);
    }

    // 2) Tactile natural dual-scale analytic displacement normal (crisp crushed stone grit — NOT crumpled foil!)
    float epsM = 0.025;
    float hXp = R.EvalDispH(QuarryDisp, QuarryDispSampler, pHitM + float2(epsM, 0.0), wRock, wBallast, dpx, dpy);
    float hYp = R.EvalDispH(QuarryDisp, QuarryDispSampler, pHitM + float2(0.0, epsM), wRock, wBallast, dpx, dpy);
    float nearFade = 1.0 - smoothstep(450.0, 1400.0, distCam);
    float2 uFine = pHitM / 0.66;
    float2 gFx = dpx / 0.66, gFy = dpy / 0.66;
    float fC  = Texture2DSampleGrad(QuarryDisp, QuarryDispSampler, uFine, gFx, gFy).a;
    float fXp = Texture2DSampleGrad(QuarryDisp, QuarryDispSampler, uFine + float2(0.020, 0.0), gFx, gFy).a;
    float fYp = Texture2DSampleGrad(QuarryDisp, QuarryDispSampler, uFine + float2(0.0, 0.020), gFx, gFy).a;

    float2 gradWS = float2(hitH - hXp, hitH - hYp) * (1.35 * (0.45 + 0.55 * distFade))
                  + float2(fC - fXp, fC - fYp) * (0.75 * nearFade);
    float3 worldSlope = float3(gradWS.x, gradWS.y, 0.0);
    float2 dispTS = float2(dot(worldSlope, Parameters.TangentToWorld[0]), dot(worldSlope, Parameters.TangentToWorld[1]));
    dispTS *= min(1.0, 0.70 / max(length(dispTS), 1e-4));
    dispNrmTS = normalize(float3(dispTS, 1.0));

    float2 pSampleM = pHitM + R.DomainWarp(pHitM);

    // 3) Zero-tiling 3-tap Hex-Barycentric Photoscanned Layers (warm-neutral charcoal/shale/limestone!)
    // A) Crushed Limestone Rail Ballast & Fine Quarry Grit (CoalDebris @ 1.48m)
    R.SampleHexFull(CoalCol, CoalNrm, QuarryDispSampler, pSampleM / 1.48, dpx / 1.48, dpy / 1.48, 17.3, balCol, balNrm);

    // B) Layered Dark Karst Bedrock (CliffExposure @ 2.35m)
    R.SampleHexFullARH(CliffCol, CliffNrm, CliffARH, QuarryDispSampler, pSampleM / 2.35, dpx / 2.35, dpy / 2.35, 31.7, rockCol, rockNrm, rockARH);

    // C) Compacted Dark Shale & Tamped Haulage Earth (Stony GravelDirt + FineStony @ 1.90m / 1.05m)
    float3 grvCol, grvNrm, grvARH, fsCol, fsNrm, fsARH;
    R.SampleHexAtlas(StonyCol, StonyNrm, StonyARH, QuarryDispSampler, pSampleM / 1.90, float2(1.0, 0.0), float2(2.0, 2.0), dpx / 1.90, dpy / 1.90, 5.1, grvCol, grvNrm, grvARH);
    R.SampleHexAtlas(StonyCol, StonyNrm, StonyARH, QuarryDispSampler, pSampleM / 1.05, float2(0.0, 0.0), float2(2.0, 2.0), dpx / 1.05, dpy / 1.05, 9.4, fsCol, fsNrm, fsARH);
    float gMix = smoothstep(0.28, 0.75, nMid * 0.60 + hitH * 0.40);
    shaleCol = lerp(grvCol, fsCol, 0.30 + 0.45 * gMix);
    shaleNrm = normalize(lerp(grvNrm, fsNrm, 0.30 + 0.45 * gMix));
    shaleARH = lerp(grvARH, fsARH, 0.30 + 0.45 * gMix);

    // D) Damp Wheel-Rutted Haulage Earth (Stony DarkMud + Tire MudTracks)
    float3 dmCol, dmNrm, dmARH, mtCol, mtNrm, mtARH;
    R.SampleHexAtlas(StonyCol, StonyNrm, StonyARH, QuarryDispSampler, pSampleM / 1.85, float2(0.0, 1.0), float2(2.0, 2.0), dpx / 1.85, dpy / 1.85, 23.1, dmCol, dmNrm, dmARH);
    R.SampleHexAtlas(TireCol,  TireNrm,  TireARH,  QuarryDispSampler, pSampleM / 2.15, float2(1.0, 0.0), float2(2.0, 1.0), dpx / 2.15, dpy / 2.15, 41.9, mtCol, mtNrm, mtARH);
    mudCol = lerp(dmCol, mtCol, 0.38 * nMid);
    mudNrm = normalize(lerp(dmNrm, mtNrm, 0.38 * nMid));
    mudARH = lerp(dmARH, mtARH, 0.38 * nMid);
}
#else
{
    shaleCol = Texture2DSampleLevel(StonyCol, QuarryDispSampler, float2(0.75, 0.25), 2.0).rgb;
    mudCol   = Texture2DSampleLevel(StonyCol, QuarryDispSampler, float2(0.25, 0.75), 2.0).rgb;
    rockCol  = Texture2DSampleLevel(CliffCol, QuarryDispSampler, wpM / 2.35, 2.0).rgb * 0.55;
    balCol   = Texture2DSampleLevel(CoalCol,  QuarryDispSampler, wpM / 1.48, 2.0).rgb;
    hitH     = Texture2DSampleLevel(QuarryDisp, QuarryDispSampler, wpM / 2.00, 2.0).r;
}
#endif

// 4) Unified Cool-Neutral Dark Subterranean Charcoal-Slate Calibration (harmonizes 1:1 with MI_CAV_R10_MineWallRock & PCG rubble!)
float3 desatShale = lerp(shaleCol, dot(shaleCol, float3(0.3, 0.59, 0.11)).xxx, 0.64);
float3 shaleCal   = desatShale * float3(0.42, 0.44, 0.46) * lerp(0.84, 1.16, var01);

float3 desatMud   = lerp(mudCol, dot(mudCol, float3(0.3, 0.59, 0.11)).xxx, 0.58);
float3 mudCal     = desatMud * float3(0.34, 0.36, 0.38) * lerp(0.86, 1.14, nMid);

float3 desatRock  = lerp(rockCol, dot(rockCol, float3(0.3, 0.59, 0.11)).xxx, 0.62);
float3 rockCal    = desatRock * float3(0.46, 0.49, 0.52) * lerp(0.84, 1.16, var01);

// Crushed dark-slate rail ballast & broken quarry grit: crisp textural contrast matching PCG ballast stones!
float3 balCal     = (balCol * float3(1.26, 1.30, 1.35) + float3(0.014, 0.015, 0.017)) * lerp(0.84, 1.16, nMid);

// Natural functional zone weights (protruding grit biases softly toward crushed stone/bedrock so PCG blends naturally!)
float gritPoke = smoothstep(0.46, 0.80, hitH);
float aShale   = max(0.02, wShale * (1.0 - 0.52 * slopeRock)) * lerp(0.65, 1.30, shaleARH.b);
float aBallast = max(0.012, (wBallast * 1.48 + gritPoke * 0.28) * (1.0 - 0.42 * slopeRock)) * lerp(0.60, 1.55, hitH);
float aMud     = max(0.005, wMoist * 0.92 * (1.0 - 0.55 * slopeRock)) * lerp(0.70, 1.30, 1.0 - hitH);
float aRock    = max(0.018, (wRock * 0.92 + slopeRock * 1.60 + gritPoke * 0.22)) * lerp(0.68, 1.40, rockARH.b);

float wSum = max(1e-4, aShale + aBallast + aMud + aRock);
aShale /= wSum; aBallast /= wSum; aMud /= wSum; aRock /= wSum;

float3 col = shaleCal * aShale + balCal * aBallast + mudCal * aMud + rockCal * aRock;

// Clean natural normals (1.22x scanned + Goldilocks analytic displacement!)
float3 scanN = normalize(shaleNrm * aShale + balNrm * aBallast + mudNrm * aMud + rockNrm * aRock);
scanN = normalize(float3(scanN.xy * 1.22, max(0.32, scanN.z)));
float3 outN = R.BlendRNM(scanN, dispNrmTS);

float rough = clamp(shaleARH.g, 0.80, 0.95) * aShale
            + lerp(0.86, 0.64, hitH) * aBallast
            + clamp(mudARH.g, 0.54, 0.76) * aMud
            + clamp(rockARH.g, 0.68, 0.88) * aRock;

float texAO = saturate(shaleARH.r * aShale + lerp(0.64, 0.98, hitH) * aBallast + mudARH.r * aMud + rockARH.r * aRock);

// Subtle broad geological mineral variation across the 28m chamber (zero warm olive-tan wash!)
float3 macroTint = lerp(float3(0.90, 0.92, 0.95), float3(1.04, 1.03, 1.01), smoothstep(0.22, 0.78, nHuge));
col *= macroTint * lerp(0.88, 1.10, nMacro);

// Calm damp seepage sheen in low depressions (matte soil elsewhere, gentle 0.24..0.38 wet sheen in puddles)
float dampZone = smoothstep(0.28, 0.74, wMoist * (0.85 + 0.30 * nFine));
col = lerp(col, col * float3(0.66, 0.65, 0.63), dampZone * 0.55);
rough = lerp(rough, clamp(rough * 0.74, 0.50, 0.78), dampZone);

float flatPocket = smoothstep(0.92, 0.98, nrm.z) * step(-382.0, P.z);
float puddle = smoothstep(0.42, 0.72, wMoist + (0.42 - hitH) * 0.85) * flatPocket * (1.0 - smoothstep(0.42, 0.52, hitH));
[branch] if (puddle > 0.002)
{
    col = lerp(col, col * float3(0.62, 0.63, 0.64), puddle * 0.75);
    outN = normalize(lerp(outN, float3(0.0, 0.0, 1.0), puddle * 0.78));
    rough = lerp(rough, lerp(0.22, 0.34, nFine), puddle);
}

// Gentle, natural crevice AO + restrained POM shadow (keeps ground grounded and organic!)
float finalAO = saturate(lerp(0.72, 1.04, hitH) * texAO * pomShadow);
col *= lerp(0.74, 1.04, finalAO);

OutNormal = outN;
OutRough  = clamp(rough, 0.22, 0.96);
OutAO     = clamp(finalAO, 0.45, 1.0);
return saturate(col);
'''


def must_load(path: str):
    a = u.load_asset(path.split(".")[0])
    if not a:
        raise RuntimeError(f"Missing required asset: {path}")
    return a


def make_or_replace_material(pkg_dir: str, name: str):
    lib.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(full):
        mat = u.load_asset(full)
        ed.delete_all_material_expressions(mat)
        return mat
    mat = tools.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")
    return mat


def make_or_replace_mi(pkg_dir: str, name: str, parent):
    lib.make_directory(pkg_dir)
    full = f"{pkg_dir}/{name}"
    if lib.does_asset_exist(full):
        mi = u.load_asset(full)
    else:
        mi = tools.create_asset(name, pkg_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    ed.set_material_instance_parent(mi, parent)
    return mi


def build_mine_ground_rock_master():
    """Creates 4K World-Space Triplanar Ground-Unified Charcoal-Slate Rock Master (M_CAV_R10_MineGroundRock).
    Uses the EXACT same T_CliffColor + T_cavern_coal_debris_B palette as M_CAV_R10_MineFloor & M_CAV_VDB_TriplanarKarst,
    eliminating 100% of purple/brown ground rubble color mismatch and lime-yellow boulder pop!"""
    mat = make_or_replace_material(R10_MAT, "M_CAV_R10_MineGroundRock")
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, -480)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_cam = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -980, -380)
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -980, -280)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -980, -200)

    p_tint = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -980, -160)
    p_tint.set_editor_property("parameter_name", "RockTint")
    p_tint.set_editor_property("default_value", u.LinearColor(0.45, 0.48, 0.51, 1.0))

    scalar_defs = [
        ("Desat",      0.66, -20),
        ("ValueMul",   1.00,  60),
        ("CoalMix",    0.38, 140),
        ("MossAmt",    0.00, 220),
        ("DampBaseZ",  18.0, 300),
        ("DampHeight", 28.0, 380),
    ]
    scalar_nodes = {}
    for sname, sval, sy in scalar_defs:
        sp = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, sy)
        sp.set_editor_property("parameter_name", sname)
        sp.set_editor_property("default_value", float(sval))
        scalar_nodes[sname] = sp

    SC = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    SN = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    SM = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    tex_inputs = [
        ("CliffCol", FLOOR_TEX["cliff_c"],   SC),
        ("CliffNrm", FLOOR_TEX["cliff_n"],   SN),
        ("CliffARH", FLOOR_TEX["cliff_arh"], SM),
        ("CoalCol",  FLOOR_TEX["coal_c"],    SC),
        ("CoalNrm",  FLOOR_TEX["coal_n"],    SN),
        ("RawNrm",   FLOOR_TEX["raw_n"],     SN),
        ("MossCol",  FLOOR_TEX["moss_c"],    SC),
        ("MossNrm",  FLOOR_TEX["moss_n"],    SN),
        ("MossORM",  FLOOR_TEX["moss_orm"],  SM),
    ]

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -380, -60)
    cust.set_editor_property("desc", "CAV_R10_MineGroundRock_Triplanar")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", MINE_GROUND_ROCK_HLSL)

    in_names = ("P", "Cam", "N_ws", "VC", "RockTint", "Desat", "ValueMul", "CoalMix", "MossAmt", "DampBaseZ", "DampHeight") + tuple(k for k, _, _ in tex_inputs)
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
    ed.connect_material_expressions(e_vc,  "", cust, "VC")
    ed.connect_material_expressions(p_tint, "", cust, "RockTint")
    for sname, sp in scalar_nodes.items():
        ed.connect_material_expressions(sp, "", cust, sname)
    for idx, (nm, tpath, stype) in enumerate(tex_inputs):
        te = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -720, -340 + idx * 110)
        te.set_editor_property("texture", must_load(tpath))
        te.set_editor_property("sampler_type", stype)
        ed.connect_material_expressions(te, "", cust, nm)

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 140)
    e_spec.set_editor_property("r", 0.28)

    ed.connect_material_property(cust, "return",      u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormalWS", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",    u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",       u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "",          u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R10] Built & compiled {mat.get_path_name()}")
    return mat


def build_mine_rock_mis():
    """Creates ground-unified charcoal-slate rock MIs for Mine Rubble, Mine Boulders & Split Room Boulders
    (all derived from M_CAV_R10_MineGroundRock -> 100% floor-color unified, 0 purple cast, 0 lime-yellow boulders!)."""
    ground_master = build_mine_ground_rock_master()

    def _make_tri_mi(name: str, tint_rgb, params: dict):
        mi = make_or_replace_mi(R10_MAT, name, ground_master)
        ed.set_material_instance_vector_parameter_value(mi, "RockTint", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
        for k, v in params.items():
            ed.set_material_instance_scalar_parameter_value(mi, k, float(v))
        ed.update_material_instance(mi)
        lib.save_loaded_asset(mi, False)
        print(f"[MAT-R10] Built Triplanar MI -> {mi.get_path_name()}")
        return mi

    # 1) Exact floor-matched charcoal-slate rock for ALL PCG ground rubble, ballast, spoil, collapse rockslide & ore loads!
    mi_wall = _make_tri_mi(
        "MI_CAV_R10_MineWallRock",
        tint_rgb=(0.44, 0.47, 0.50),
        params=dict(Desat=0.68, ValueMul=0.95, CoalMix=0.40, MossAmt=0.0, DampBaseZ=18.0, DampHeight=28.0),
    )
    # 2) Mine Room 01 dark slate karst boulders (matching floor & VDB walls, whisper of dark damp moss!)
    mi_boulder = _make_tri_mi(
        "MI_CAV_R10_MineBoulderDark",
        tint_rgb=(0.43, 0.46, 0.49),
        params=dict(Desat=0.68, ValueMul=0.92, CoalMix=0.32, MossAmt=0.06, DampBaseZ=18.0, DampHeight=60.0),
    )
    # 3) Split Room damp dark mineral slate boulders, Wayfinder Plinth & River Stepping Stones (bridges VDB walls & floor!)
    mi_split_boulder = _make_tri_mi(
        "MI_CAV_R9_SplitBoulderSlate",
        tint_rgb=(0.44, 0.46, 0.48),
        params=dict(Desat=0.62, ValueMul=0.86, CoalMix=0.26, MossAmt=0.16, DampBaseZ=36.0, DampHeight=80.0),
    )
    # 4) Mine Room 02 Pit-Calibrated Ground-Contact Shale Rock (DampBaseZ=-368 cm -> gantry plinths, retaining walls & ballast melt into pit floor!)
    mi_wall_pit = _make_tri_mi(
        "MI_CAV_R11_MineWallRockPit",
        tint_rgb=(0.44, 0.47, 0.50),
        params=dict(Desat=0.68, ValueMul=0.93, CoalMix=0.44, MossAmt=0.0, DampBaseZ=-368.0, DampHeight=76.0),
    )
    return mi_wall, mi_boulder, mi_split_boulder, mi_wall_pit


def build_cavern_quixel_prop_mis():
    """Creates 9 100% texture-preserving subterranean-graded MIs for approved VillageWarehouse, Quarry & LumberMill Quixel props!
    All 9 inherit from clean M_WarehousePropScan (ZERO outdoor green moss tint, preserves real 2K/4K scanned weave/staves/rope!)."""
    wh_master = must_load("/Game/WorldGeneration/TemperateHills/VillageWarehouse/Materials/M_WarehousePropScan")
    wh_tex = "/Game/WorldGeneration/TemperateHills/VillageWarehouse/Props/Textures"

    out = {}
    wh_specs = {
        "qx_sack_jute":   ("MI_CAV_Quixel_SackJute",   f"{wh_tex}/T_sack_jute",   (0.18, 0.165, 0.145), 0.56, 1.22, 0.08, 0.00),
        "qx_sack_burlap": ("MI_CAV_Quixel_SackBurlap", f"{wh_tex}/T_sack_burlap", (0.19, 0.175, 0.155), 0.56, 1.22, 0.08, 0.00),
        "qx_crate_a":     ("MI_CAV_Quixel_CrateA",     f"{wh_tex}/T_crate_a",     (0.42, 0.38,  0.33),  0.44, 1.14, 0.05, 0.85),
        "qx_crate_b":     ("MI_CAV_Quixel_CrateB",     f"{wh_tex}/T_crate_b",     (0.41, 0.37,  0.32),  0.44, 1.14, 0.05, 0.85),
        "qx_chest":       ("MI_CAV_Quixel_Chest",      f"{wh_tex}/T_chest",       (0.44, 0.40,  0.35),  0.40, 1.08, 0.04, 0.88),
        "qx_barrel":      ("MI_CAV_Quixel_Barrel",     f"{wh_tex}/T_barrel",      (0.36, 0.34,  0.31),  0.54, 1.14, 0.05, 0.88),
        "qry_rope":       ("MI_CAV_Quixel_Rope",       "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_rope_coil_vhnmee2s/T_vhnmee2s",  (0.28, 0.24, 0.19), 0.48, 1.20, 0.08, 0.00),
        "qry_bucket":     ("MI_CAV_Quixel_Bucket",     "/Game/ForestPathStudy/VillageRegion/Quarry/Props/quarry_wood_bucket_ubupeirfa/T_ubupeirfa", (0.40, 0.36, 0.31), 0.46, 1.14, 0.05, 0.85),
        "lm_ladder":      ("MI_CAV_Quixel_Ladder",     "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_ladder_ukimedmaw/T_ukimedmaw",    (0.38, 0.34, 0.29), 0.48, 1.16, 0.06, 0.40),
    }
    for key, (mi_name, tprefix, tint, desat, rmul, rbias, mmul) in wh_specs.items():
        mi = make_or_replace_mi(R10_MAT, mi_name, wh_master)
        ed.set_material_instance_texture_parameter_value(mi, "B",   must_load(f"{tprefix}_B"))
        ed.set_material_instance_texture_parameter_value(mi, "N",   must_load(f"{tprefix}_N"))
        ed.set_material_instance_texture_parameter_value(mi, "ORM", must_load(f"{tprefix}_ORM"))
        ed.set_material_instance_vector_parameter_value(mi, "StyleTint", u.LinearColor(tint[0], tint[1], tint[2], 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "Desaturate", float(desat))
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", float(rmul))
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", float(rbias))
        ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", float(mmul))
        ed.set_material_instance_scalar_parameter_value(mi, "InstanceJitter", 0.06)
        ed.update_material_instance(mi)
        lib.save_loaded_asset(mi, False)
        out[key] = mi
        print(f"[MAT-R10] Built Texture-Preserving Quixel MI -> {mi.get_path_name()}")

    return out


def build_mine_dark_burlap_material():
    """Creates coal-dusted damp dark burlap PBR (100% replaces glowing white flour sacks in Mine Room 01!)."""
    mat = make_or_replace_material(R10_MAT, "M_CAV_R10_MineDarkBurlap")
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    e_uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -900, 0)
    e_tile = ed.create_material_expression(mat, u.MaterialExpressionConstant, -900, 120)
    e_tile.set_editor_property("r", 2.4)
    e_uvm = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -740, 40)
    ed.connect_material_expressions(e_uv, "", e_uvm, "A")
    ed.connect_material_expressions(e_tile, "", e_uvm, "B")

    e_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -560, -200)
    e_bc.set_editor_property("texture", must_load("/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Textures/T_Workwear_Canvas_BaseColor"))
    ed.connect_material_expressions(e_uvm, "", e_bc, "UVs")

    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -560, 60)
    e_nrm.set_editor_property("texture", must_load("/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Textures/T_Workwear_Canvas_Normal"))
    e_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(e_uvm, "", e_nrm, "UVs")

    e_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -560, 300)
    e_orm.set_editor_property("texture", must_load("/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Textures/T_Workwear_Canvas_ORM"))
    e_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(e_uvm, "", e_orm, "UVs")

    # Desaturate + coal-dust tint -> muted dark weathered ore-sack burlap (never glowing white!)
    e_lum_w = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -560, -340)
    e_lum_w.set_editor_property("constant", u.LinearColor(0.299, 0.587, 0.114, 1.0))
    e_lum = ed.create_material_expression(mat, u.MaterialExpressionDotProduct, -400, -280)
    ed.connect_material_expressions(e_bc, "", e_lum, "A")
    ed.connect_material_expressions(e_lum_w, "", e_lum, "B")

    e_df = ed.create_material_expression(mat, u.MaterialExpressionConstant, -400, -140)
    e_df.set_editor_property("r", 0.58)
    e_desat = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -270, -220)
    ed.connect_material_expressions(e_bc, "", e_desat, "A")
    ed.connect_material_expressions(e_lum, "", e_desat, "B")
    ed.connect_material_expressions(e_df, "", e_desat, "Alpha")

    e_tint = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -270, -370)
    e_tint.set_editor_property("constant", u.LinearColor(0.26, 0.24, 0.21, 1.0))
    e_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -130, -220)
    ed.connect_material_expressions(e_desat, "", e_mul, "A")
    ed.connect_material_expressions(e_tint, "", e_mul, "B")

    e_r_lo = ed.create_material_expression(mat, u.MaterialExpressionConstant, -300, 240)
    e_r_lo.set_editor_property("r", 0.84)
    e_r_hi = ed.create_material_expression(mat, u.MaterialExpressionConstant, -300, 320)
    e_r_hi.set_editor_property("r", 0.96)
    e_r_lerp = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -130, 260)
    ed.connect_material_expressions(e_r_lo, "", e_r_lerp, "A")
    ed.connect_material_expressions(e_r_hi, "", e_r_lerp, "B")
    ed.connect_material_expressions(e_orm, "G", e_r_lerp, "Alpha")

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -130, 160)
    e_spec.set_editor_property("r", 0.14)

    ed.connect_material_property(e_mul, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(e_nrm, "", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(e_r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(e_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "", u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R10] Built & compiled {mat.get_path_name()}")
    return mat


def build_mine_tarred_rope_material():
    """Creates dark coal-dusted tarred-hemp rope PBR (eliminates glowing bright-white coiled rope in mine!)."""
    mat = make_or_replace_material(R10_MAT, "M_CAV_R10_MineTarredRope")
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    e_uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -900, 0)
    e_tile = ed.create_material_expression(mat, u.MaterialExpressionConstant, -900, 120)
    e_tile.set_editor_property("r", 2.0)
    e_uvm = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -740, 40)
    ed.connect_material_expressions(e_uv, "", e_uvm, "A")
    ed.connect_material_expressions(e_tile, "", e_uvm, "B")

    e_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -560, -200)
    e_bc.set_editor_property("texture", must_load(ROPE_TEX["c"]))
    ed.connect_material_expressions(e_uvm, "", e_bc, "UVs")

    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -560, 60)
    e_nrm.set_editor_property("texture", must_load(ROPE_TEX["n"]))
    e_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(e_uvm, "", e_nrm, "UVs")

    e_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -560, 300)
    e_orm.set_editor_property("texture", must_load(ROPE_TEX["orm"]))
    e_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ed.connect_material_expressions(e_uvm, "", e_orm, "UVs")

    e_lum_w = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -560, -340)
    e_lum_w.set_editor_property("constant", u.LinearColor(0.299, 0.587, 0.114, 1.0))
    e_lum = ed.create_material_expression(mat, u.MaterialExpressionDotProduct, -400, -280)
    ed.connect_material_expressions(e_bc, "", e_lum, "A")
    ed.connect_material_expressions(e_lum_w, "", e_lum, "B")

    e_df = ed.create_material_expression(mat, u.MaterialExpressionConstant, -400, -140)
    e_df.set_editor_property("r", 0.45)
    e_desat = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -270, -220)
    ed.connect_material_expressions(e_bc, "", e_desat, "A")
    ed.connect_material_expressions(e_lum, "", e_desat, "B")
    ed.connect_material_expressions(e_df, "", e_desat, "Alpha")

    e_tint = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -270, -370)
    e_tint.set_editor_property("constant", u.LinearColor(0.28, 0.24, 0.19, 1.0))
    e_mul = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -130, -220)
    ed.connect_material_expressions(e_desat, "", e_mul, "A")
    ed.connect_material_expressions(e_tint, "", e_mul, "B")

    e_r_lo = ed.create_material_expression(mat, u.MaterialExpressionConstant, -300, 240)
    e_r_lo.set_editor_property("r", 0.80)
    e_r_hi = ed.create_material_expression(mat, u.MaterialExpressionConstant, -300, 320)
    e_r_hi.set_editor_property("r", 0.95)
    e_r_lerp = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -130, 260)
    ed.connect_material_expressions(e_r_lo, "", e_r_lerp, "A")
    ed.connect_material_expressions(e_r_hi, "", e_r_lerp, "B")
    ed.connect_material_expressions(e_orm, "G", e_r_lerp, "Alpha")

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -130, 160)
    e_spec.set_editor_property("r", 0.14)

    ed.connect_material_property(e_mul, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(e_nrm, "", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(e_r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(e_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "", u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R10] Built & compiled {mat.get_path_name()}")
    return mat


def build_mine_weathered_oak_material():
    """Creates second-dev anti-tiling scanned dark weathered mine oak master (M_CAV_R10_MineWeatheredOak)
    + two palette-harmonized Material Instances:
      - MI_CAV_R10_MineDeckPlank   (boot-worn dusty walkable timber decks, catwalks, ramps & stair treads!)
      - MI_CAV_R10_MineRailSleeper (darker creosote-tarred, ballast-dusted, iron-rust-stained rail cross-ties!)"""
    mat = make_or_replace_material(R10_MAT, "M_CAV_R10_MineWeatheredOak")
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -980, -440)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -980, -340)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -980, -240)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -980, -140)

    p_warm = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -980, -20)
    p_warm.set_editor_property("parameter_name", "TintWarm")
    p_warm.set_editor_property("default_value", u.LinearColor(0.56, 0.44, 0.33, 1.0))

    p_cool = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -980, 120)
    p_cool.set_editor_property("parameter_name", "TintCool")
    p_cool.set_editor_property("default_value", u.LinearColor(0.34, 0.31, 0.28, 1.0))

    oak_scalars = [
        ("ValueMul",   0.96, 260),
        ("DesatAmt",   0.40, 330),
        ("DustAmt",    0.14, 400),
        ("RustBleed",  0.04, 470),
        ("PlankVar",   0.28, 540),
        ("DampMul",    1.00, 610),
        ("ScratchAmt", 0.58, 680),
    ]
    oak_snodes = {}
    for sname, sval, sy in oak_scalars:
        sp = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -980, sy)
        sp.set_editor_property("parameter_name", sname)
        sp.set_editor_property("default_value", float(sval))
        oak_snodes[sname] = sp

    SC = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    SN = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    SM = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    tex_inputs = [
        ("ColTex", TIMBER_TEX["c"],   SC),
        ("NrmTex", TIMBER_TEX["n"],   SN),
        ("ArhTex", TIMBER_TEX["arh"], SM),
    ]

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -320, -100)
    cust.set_editor_property("desc", "CAV_R10_MineWeatheredOak_AAA")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", MINE_OAK_HLSL)

    inputs = []
    for nm in ("UV", "P", "N_ws", "VC", "TintWarm", "TintCool", "ValueMul", "DesatAmt", "DustAmt", "RustBleed", "PlankVar", "DampMul", "ScratchAmt", "ColTex", "NrmTex", "ArhTex"):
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

    ed.connect_material_expressions(e_uv,   "", cust, "UV")
    ed.connect_material_expressions(e_pos,  "", cust, "P")
    ed.connect_material_expressions(e_nrm,  "", cust, "N_ws")
    ed.connect_material_expressions(e_vc,   "", cust, "VC")
    ed.connect_material_expressions(p_warm, "", cust, "TintWarm")
    ed.connect_material_expressions(p_cool, "", cust, "TintCool")
    for sname, sp in oak_snodes.items():
        ed.connect_material_expressions(sp, "", cust, sname)
    for idx, (nm, tpath, stype) in enumerate(tex_inputs):
        te = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -720, 40 + idx * 130)
        te.set_editor_property("texture", must_load(tpath))
        te.set_editor_property("sampler_type", stype)
        ed.connect_material_expressions(te, "", cust, nm)

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 140)
    e_spec.set_editor_property("r", 0.16)

    ed.connect_material_property(cust, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "",        u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R10] Built & compiled {mat.get_path_name()}")

    def _make_wood_mi(name: str, warm_rgb, cool_rgb, scalars: dict):
        mi = make_or_replace_mi(R10_MAT, name, mat)
        ed.set_material_instance_vector_parameter_value(mi, "TintWarm", u.LinearColor(warm_rgb[0], warm_rgb[1], warm_rgb[2], 1.0))
        ed.set_material_instance_vector_parameter_value(mi, "TintCool", u.LinearColor(cool_rgb[0], cool_rgb[1], cool_rgb[2], 1.0))
        for k, v in scalars.items():
            ed.set_material_instance_scalar_parameter_value(mi, k, float(v))
        ed.update_material_instance(mi)
        lib.save_loaded_asset(mi, False)
        print(f"[MAT-R10] Built Wood MI -> {mi.get_path_name()}")
        return mi

    # Walkable Timber Platforms / Catwalks / Ramps / Stair Treads:
    # Heavily boot-scuffed, cart-scratched, splintered & shale-dusted oak planks!
    mi_deck = _make_wood_mi(
        "MI_CAV_R10_MineDeckPlank",
        warm_rgb=(0.66, 0.53, 0.40),
        cool_rgb=(0.38, 0.35, 0.32),
        scalars=dict(ValueMul=1.06, DesatAmt=0.45, DustAmt=0.28, RustBleed=0.03, PlankVar=0.44, DampMul=1.05, ScratchAmt=0.86),
    )

    # Buried Railway Cross-Ties / Sleepers:
    # Distinctly darker, cooler creosote-tarred, spike-scarred, ballast-dusted hardwood ties!
    mi_sleeper = _make_wood_mi(
        "MI_CAV_R10_MineRailSleeper",
        warm_rgb=(0.34, 0.27, 0.22),
        cool_rgb=(0.20, 0.21, 0.23),
        scalars=dict(ValueMul=0.64, DesatAmt=0.66, DustAmt=0.40, RustBleed=0.34, PlankVar=0.34, DampMul=1.25, ScratchAmt=0.68),
    )

    return mat, mi_deck, mi_sleeper


def build_mine_floor_material():
    """Creates dedicated calm, functionally-zoned AAA Mine Room 01 ground shader (M_CAV_R10_MineFloor)."""
    mat = make_or_replace_material(R10_MAT, "M_CAV_R10_MineFloor")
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
        ("StonyCol",   FLOOR_TEX["stony_c"],     SC),
        ("StonyNrm",   FLOOR_TEX["stony_n"],     SN),
        ("StonyARH",   FLOOR_TEX["stony_arh"],   SM),
        ("TireCol",    FLOOR_TEX["tire_c"],      SC),
        ("TireNrm",    FLOOR_TEX["tire_n"],      SN),
        ("TireARH",    FLOOR_TEX["tire_arh"],    SM),
        ("CliffCol",   FLOOR_TEX["cliff_c"],     SC),
        ("CliffNrm",   FLOOR_TEX["cliff_n"],     SN),
        ("CliffARH",   FLOOR_TEX["cliff_arh"],   SM),
        ("CoalCol",    FLOOR_TEX["coal_c"],      SC),
        ("CoalNrm",    FLOOR_TEX["coal_n"],      SN),
        ("QuarryDisp", FLOOR_TEX["quarry_disp"], SL),
    ]

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -320, -100)
    cust.set_editor_property("desc", "CAV_R10_MineFloor_CalmZoned")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", MINE_FLOOR_HLSL)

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
        te = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -900, 40 + idx * 120)
        te.set_editor_property("texture", must_load(tpath))
        te.set_editor_property("sampler_type", stype)
        ed.connect_material_expressions(te, "", cust, nm)

    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -80, 120)
    e_spec.set_editor_property("r", 0.34)

    ed.connect_material_property(cust, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(e_spec, "",        u.MaterialProperty.MP_SPECULAR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-R10] Built & compiled {mat.get_path_name()}")
    return mat


def import_fbx_mesh(fbx_path: Path, asset_name: str, mat_map: dict, expected_min, expected_max,
                    import_vcols=False, enable_nanite=False):
    lib.make_directory(R10_MESH)
    dest = f"{R10_MESH}/{asset_name}"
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
    sm_data.generate_lightmap_u_vs = True
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.vertex_color_import_option = (
        u.VertexColorImportOption.REPLACE if import_vcols else u.VertexColorImportOption.IGNORE
    )

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = R10_MESH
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
        if bound:
            sm.set_material(idx, bound)
        else:
            raise RuntimeError(f"Unbound material slot '{sname}' on {asset_name} (avail={list(mat_map.keys())})")

    try:
        mesh_sub.remove_collisions(sm)
    except Exception:
        pass
    bs = sm.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm.set_editor_property("body_setup", bs)

    lib.save_loaded_asset(sm, False)

    b = sm.get_bounding_box()
    ue_min = [round(b.min.x, 2), round(b.min.y, 2), round(b.min.z, 2)]
    ue_max = [round(b.max.x, 2), round(b.max.y, 2), round(b.max.z, 2)]
    err = max(max(abs(ue_min[i] - expected_min[i]) for i in range(3)),
              max(abs(ue_max[i] - expected_max[i]) for i in range(3)))
    print(f"[MESH-R10] {asset_name} | UE={ue_min}..{ue_max} | delta={err:.2f}cm | slots={len(sm.static_materials)}")
    if err > 1.5:
        raise RuntimeError(f"Bounds mismatch on {asset_name}: UE={ue_min}..{ue_max} vs Blender={expected_min}..{expected_max} (err={err:.2f}cm)")
    return sm.get_path_name()


def main():
    import os
    if os.environ.get("R10_ONLY_OAK_MAT", "0") == "1":
        build_mine_weathered_oak_material()
        print("CAVERN_R10_OAK_MAT_REBUILT_OK")
        return
    plan = json.loads((R10_SRC / "r10-mine-room01-plan.json").read_text(encoding="utf-8"))

    # 1) Author or reuse the unified dark-subterranean Cavern & Mine Room 01 materials!
    if os.environ.get("R10_SKIP_MATS", "0") == "1":
        mi_wall          = must_load(f"{R10_MAT}/MI_CAV_R10_MineWallRock")
        mi_boulder       = must_load(f"{R10_MAT}/MI_CAV_R10_MineBoulderDark")
        mi_split_boulder = must_load(f"{R10_MAT}/MI_CAV_R9_SplitBoulderSlate")
        mi_wall_pit      = must_load(f"{R10_MAT}/MI_CAV_R11_MineWallRockPit")
        mat_oak          = must_load(f"{R10_MAT}/M_CAV_R10_MineWeatheredOak")
        mi_deck_plank    = must_load(f"{R10_MAT}/MI_CAV_R10_MineDeckPlank")
        mi_rail_sleeper  = must_load(f"{R10_MAT}/MI_CAV_R10_MineRailSleeper")
        mat_floor        = must_load(f"{R10_MAT}/M_CAV_R10_MineFloor")
        mat_burlap       = must_load(f"{R10_MAT}/M_CAV_R10_MineDarkBurlap")
        mat_rope         = must_load(f"{R10_MAT}/M_CAV_R10_MineTarredRope")
        qx_mis = {
            "qx_sack_jute":   must_load(f"{R10_MAT}/MI_CAV_Quixel_SackJute"),
            "qx_sack_burlap": must_load(f"{R10_MAT}/MI_CAV_Quixel_SackBurlap"),
            "qx_crate_a":     must_load(f"{R10_MAT}/MI_CAV_Quixel_CrateA"),
            "qx_crate_b":     must_load(f"{R10_MAT}/MI_CAV_Quixel_CrateB"),
            "qx_chest":       must_load(f"{R10_MAT}/MI_CAV_Quixel_Chest"),
            "qx_barrel":      must_load(f"{R10_MAT}/MI_CAV_Quixel_Barrel"),
            "qry_rope":       must_load(f"{R10_MAT}/MI_CAV_Quixel_Rope"),
            "qry_bucket":     must_load(f"{R10_MAT}/MI_CAV_Quixel_Bucket"),
            "lm_ladder":      must_load(f"{R10_MAT}/MI_CAV_Quixel_Ladder"),
        }
    else:
        mi_wall, mi_boulder, mi_split_boulder, mi_wall_pit = build_mine_rock_mis()
        qx_mis = build_cavern_quixel_prop_mis()
        mat_oak, mi_deck_plank, mi_rail_sleeper = build_mine_weathered_oak_material()
        mat_burlap = build_mine_dark_burlap_material()
        mat_rope = build_mine_tarred_rope_material()
        mat_floor = build_mine_floor_material()

    mat_scaleiron = must_load("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
    mat_steel     = u.load_asset("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Materials/M_CarpenterSteel") or mat_scaleiron

    common_mats = {
        "M_CAV_R10_MineFloor": mat_floor,
        "M_CAV_R8_RoadAndCampGround": mat_floor,
        "DarkWood": mat_oak,
        "DeckPlank": mi_deck_plank,
        "RailSleeper": mi_rail_sleeper,
        "ScaleIron": mat_scaleiron,
        "Steel": mat_steel,
        "HostRock": mi_wall,
        "Rope": mat_rope,
    }
    rail_sleeper_mats = dict(common_mats, DarkWood=mi_rail_sleeper)

    only_set = {x.strip() for x in os.environ.get("R10_ONLY_MESHES", "").split(",") if x.strip()}
    tb = plan["terrain_bounds"]
    if not only_set or "terrain" in only_set:
        terrain_path = import_fbx_mesh(
            Path(plan["terrain_fbx"]), "SM_CAV_R10_Mine01Terrain", common_mats,
            tb["min_cm"], tb["max_cm"], import_vcols=True, enable_nanite=False,
        )
    else:
        terrain_path = must_load(f"{R10_MESH}/SM_CAV_R10_Mine01Terrain").get_path_name()

    kit_paths = {}
    for k, meta in plan["kit_metas"].items():
        if not only_set or k in only_set:
            use_vc = (k != "r10_vault_shell")
            km = rail_sleeper_mats if k == "r10_mine_rails" else common_mats
            kit_paths[k] = import_fbx_mesh(
                Path(meta["fbx"]), meta["name"], km,
                meta["min_cm"], meta["max_cm"], import_vcols=use_vc, enable_nanite=False,
            )
        else:
            kit_paths[k] = must_load(f"{R10_MESH}/{meta['name']}").get_path_name()

    cat = {
        "batch": "QuarryCavern-R10-MineRoom01",
        "materials": {
            "mine_wall": mi_wall.get_path_name(),
            "mine_wall_pit": mi_wall_pit.get_path_name(),
            "mine_boulder": mi_boulder.get_path_name(),
            "split_boulder": mi_split_boulder.get_path_name(),
            "mine_oak": mat_oak.get_path_name(),
            "mine_deck_plank": mi_deck_plank.get_path_name(),
            "mine_rail_sleeper": mi_rail_sleeper.get_path_name(),
            "mine_burlap": mat_burlap.get_path_name(),
            "mine_rope": mat_rope.get_path_name(),
            "mine_floor": mat_floor.get_path_name(),
            "quixel_mis": {k: v.get_path_name() for k, v in qx_mis.items()},
        },
        "terrain_mesh": terrain_path,
        "kit_meshes": kit_paths,
    }
    out_cat = R10_SRC / "r10-mine01-assets-catalog.json"
    out_cat.write_text(json.dumps(cat, indent=2), encoding="utf-8")
    print(f"CAVERN_R10_MINE01_IMPORT_OK -> {out_cat}")


if __name__ == "__main__":
    main()
