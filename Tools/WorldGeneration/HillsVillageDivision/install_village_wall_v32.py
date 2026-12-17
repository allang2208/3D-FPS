"""Stage 3: UE 5.8 Headless Importer & SM6 v3.2 Lock-Phase Relief Wall Master Installer
for FPSGAME Temperate Hills Village High Curtain Walls (城墙) & Low Perimeter/Yard Walls (矮墙).

Imports 26 streaming-compliant textures (13 HighWall Ashlar + 13 LowWall Fieldstone),
compiles 0-error SM6 Master M_VillageWall_V32Relief (1 shared HW sampler, 16+4 bisect POM,
4-tap crevice self-shadow, 1.45x mip bias anti-needle, MPC_FPS_Weather rain wetness,
and 0..24cm capillary mud/moss ground-contact gradient), creates 4 tailored Material Instances,
and binds them cleanly onto:
  - High Curtain Walls, Shards, Gatehouses & Watchtower -> MI_VillageHighWall_V32
  - Low Perimeter Walls & Piers -> MI_VillageLowPerimeter_V32
  - Village Yard Low Walls (L_AbandonedVillage SM_H_StoneWall_00A*) -> MI_VillageYardWall_V32[_Mossy]
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/VillageWallV32")
RECEIPT_PATH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/VillageDivisionUpgrade-R1/v32_wall_install_receipt.json")

DST_ROOT = "/Game/WorldGeneration/TemperateHills/VillageWallV32"
DST_TEX  = f"{DST_ROOT}/Textures"
DST_MAT  = f"{DST_ROOT}/Materials"
MPC_WEATHER = "/Game/Weather/Materials/MPC_FPS_Weather"
RVT_HEIGHT  = "/Game/WorldGeneration/TemperateHills/EcologyUpgrade/RVT_VillageHeight"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed_mat = u.MaterialEditingLibrary


def import_tex(src_png: Path, asset_name: str, comp, srgb: bool, max_size: int, lod_group, keep_alpha: bool = False):
    if not src_png.exists():
        raise FileNotFoundError(f"Missing texture: {src_png}")
    lib.make_directory(DST_TEX)
    pkg = f"{DST_TEX}/{asset_name}"

    task = u.AssetImportTask()
    task.filename = str(src_png)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = u.load_asset(pkg)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Failed importing Texture2D {pkg}")
    tex.modify()
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("srgb", bool(srgb))
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("lod_group", lod_group)
    tex.set_editor_property("address_x", u.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_WRAP)
    tex.set_editor_property("compression_no_alpha", not bool(keep_alpha))
    if comp == u.TextureCompressionSettings.TC_NORMALMAP:
        tex.set_editor_property("flip_green_channel", False)  # Blender baked NEG_Y DirectX
    if keep_alpha:
        try:
            tex.set_editor_property("compression_quality", u.TextureCompressionQuality.TCQ_HIGHEST)
        except Exception:
            pass
    if not lib.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed saving {pkg}")
    print(f"[V32-TEX] {asset_name} max={max_size} srgb={srgb} keep_alpha={keep_alpha}", flush=True)
    return tex


def import_suite(suite_dir: str, prefix: str, caps: list[str]) -> dict[str, u.Texture2D]:
    ue_dir = SRC_ROOT / suite_dir / "03_BakedPBR" / "UE5_Ready"
    out = {}
    out["H4"] = import_tex(
        ue_dir / f"T_{prefix}_Height4_RGBA.png",
        f"T_{prefix}_Height4_RGBA",
        u.TextureCompressionSettings.TC_DEFAULT,
        False,
        2048,
        u.TextureGroup.TEXTUREGROUP_WORLD,
        keep_alpha=True,
    )
    for idx, cap in enumerate(caps):
        out[f"V{idx}_BC"] = import_tex(
            ue_dir / f"T_{prefix}_{cap}_BC.png",
            f"T_{prefix}_{cap}_BC",
            u.TextureCompressionSettings.TC_DEFAULT,
            True,
            1024,
            u.TextureGroup.TEXTUREGROUP_WORLD,
            keep_alpha=False,
        )
        out[f"V{idx}_N"] = import_tex(
            ue_dir / f"T_{prefix}_{cap}_N.png",
            f"T_{prefix}_{cap}_N",
            u.TextureCompressionSettings.TC_NORMALMAP,
            False,
            1024,
            u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP,
            keep_alpha=False,
        )
        out[f"V{idx}_ORM"] = import_tex(
            ue_dir / f"T_{prefix}_{cap}_ORM.png",
            f"T_{prefix}_{cap}_ORM",
            u.TextureCompressionSettings.TC_MASKS,
            False,
            1024,
            u.TextureGroup.TEXTUREGROUP_WORLD,
            keep_alpha=False,
        )
    return out


def resolve_sampler_type(tex):
    comp = tex.get_editor_property("compression_settings")
    srgb = bool(tex.get_editor_property("srgb"))
    if comp == u.TextureCompressionSettings.TC_NORMALMAP:
        return u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    if comp == u.TextureCompressionSettings.TC_MASKS:
        return u.MaterialSamplerType.SAMPLERTYPE_MASKS
    return u.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR


def wire(src, dst, pin: str = ""):
    n, out = src if isinstance(src, tuple) else (src, "")
    in_names = [str(x) for x in ed_mat.get_material_expression_input_names(dst)]
    if pin == "Input" and len(in_names) == 1:
        pin = in_names[0]
    if not ed_mat.connect_material_expressions(n, out, dst, pin):
        raise RuntimeError(f"Wire failed: {n.get_name()}.{out} -> {dst.get_name()}.{pin} (avail={in_names})")


def wire_out(src, prop):
    n, out = src if isinstance(src, tuple) else (src, "")
    if not ed_mat.connect_material_property(n, out, prop):
        raise RuntimeError(f"Output wire failed: {n.get_name()}.{out} -> {prop}")


WALL_V32_HLSL = r'''
struct FV32Wall
{
    float Hash21(float2 p)
    {
        p = frac(p * float2(127.1, 311.7));
        p += dot(p, p + 34.53);
        return frac(p.x * p.y);
    }

    float Noise2(float2 p)
    {
        float2 i = floor(p);
        float2 f = frac(p);
        f = f * f * (3.0 - 2.0 * f);
        float a = Hash21(i);
        float b = Hash21(i + float2(1.0, 0.0));
        float c = Hash21(i + float2(0.0, 1.0));
        float d = Hash21(i + float2(1.0, 1.0));
        return lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
    }

    float EvalH(float4 h4, float4 w)
    {
        float hAvg = dot(h4, w);
        float hMax = max(max(h4.r * step(0.02, w.r), h4.g * step(0.02, w.g)),
                         max(h4.b * step(0.02, w.b), h4.a * step(0.02, w.a)));
        return lerp(hAvg, hMax, 0.42);
    }
};

FV32Wall R;
float3 N_geom = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float3 T_basis = normalize(T_ws);
float3 B_basis = normalize(B_ws);
float distCam = length(P - Cam);
float invTileM = 1.0 / max(0.5, TileScaleM);
float3 wpM = P * 0.01;

// 1) Dual Lock-Phase Elevation Mapping:
//    Mode 0 (HighWall / LowPerimeter): continuous authored UV0 + CustomPrimitiveData[8..9] wall phase!
//    Mode 1 (Village Yard Walls):      world-aligned dominant-plane vertical masonry (2.0m tile, Z up!)
float2 uvBase = UV0 + float2(PhaseU, PhaseV);
float3 T_use = T_basis;
float3 B_use = B_basis;
float3 N_use = N_geom;
float seamFade = 1.0;

if (UseTriplanar > 0.5)
{
    float3 aw = abs(N_geom);
    float hi = max(aw.x, max(aw.y, aw.z));
    float mid = max(min(aw.x, aw.y), min(max(aw.x, aw.y), aw.z));
    seamFade = smoothstep(0.03, 0.18, hi - mid);
    if (aw.x >= aw.y && aw.x >= aw.z)
    {
        float sx = (N_geom.x >= 0.0) ? 1.0 : -1.0;
        uvBase = float2(wpM.y * sx, -wpM.z) * invTileM;
        T_use = float3(0.0, sx, 0.0);
        B_use = float3(0.0, 0.0, -1.0);
        N_use = float3(sx, 0.0, 0.0);
    }
    else if (aw.y >= aw.z)
    {
        float sy = (N_geom.y >= 0.0) ? 1.0 : -1.0;
        uvBase = float2(-wpM.x * sy, -wpM.z) * invTileM;
        T_use = float3(-sy, 0.0, 0.0);
        B_use = float3(0.0, 0.0, -1.0);
        N_use = float3(0.0, sy, 0.0);
    }
    else
    {
        float sz = (N_geom.z >= 0.0) ? 1.0 : -1.0;
        uvBase = float2(wpM.x, wpM.y * sz) * invTileM;
        T_use = float3(1.0, 0.0, 0.0);
        B_use = float3(0.0, sz, 0.0);
        N_use = float3(0.0, 0.0, sz);
    }
    // Re-orthonormalize T/B to smooth geometric normal so curved stone edges stay smooth
    T_use = normalize(T_use - N_geom * dot(T_use, N_geom));
    B_use = normalize(cross(N_geom, T_use));
    if (dot(B_use, float3(0.0, 0.0, -1.0)) < 0.0 && aw.z < max(aw.x, aw.y)) B_use = -B_use;
    N_use = N_geom;
}

// 2) Continuous World-Space Height Above Ground (cm) for Root Mud & Moss Band
float hAboveGroundCm = (UseTriplanar > 0.5)
    ? ((RVT_Valid > 0.5) ? (P.z - RVT_H) : max(0.0, P.z))
    : (UV1.x * 170.0);

// 3) Multi-Scale Anti-Repetition & Per-Course/Block Lock-Phase Variant Selection
float2 macroCoord = float2(wpM.x + wpM.y * 0.63, wpM.z * 1.15);
float nHuge  = R.Noise2(macroCoord * 0.14 + float2(2.3, 7.1));
float nMacro = R.Noise2(macroCoord * 0.37 + float2(9.4, 3.8));
float nMid   = R.Noise2(macroCoord * 0.92 + float2(17.2, 5.4));
float nFine  = R.Noise2(uvBase * 5.26 + float2(3.7, 11.9)); // ~38cm mineral detail!

// Optional Ashlar per-block hash (locked to 6-course HighWall grid; zero on organic LowWall!)
float blockVar = 0.5;
if (AshlarRows > 0.5)
{
    float rowId = floor(uvBase.y * AshlarRows);
    float colId = floor(uvBase.x * 2.5 + frac(rowId * 0.37) * 0.5);
    blockVar = R.Hash21(float2(colId, rowId));
}
else
{
    blockVar = 0.55 * nMacro + 0.45 * nMid;
}

float dampLow = 1.0 - smoothstep(10.0, 88.0, hAboveGroundCm);
float dampTop = smoothstep(0.42, 0.85, N_geom.z);

float w0 = max(0.08, W_V0);
float w1 = max(0.0,  W_V1 * (0.35 + 1.35 * smoothstep(0.28, 0.78, 0.55 * nMacro + 0.45 * blockVar)));
float w2 = max(0.0,  W_V2 * (0.30 + 1.45 * smoothstep(0.24, 0.76, 0.48 * nHuge + 0.32 * nMacro + 0.20 * dampLow + 0.25 * dampTop)));
float w3 = max(0.0,  W_V3 * (0.28 + 1.45 * smoothstep(0.22, 0.74, 0.45 * nHuge + 0.35 * dampLow + 0.20 * nMid + 0.22 * Wet)));

float4 rawW = float4(w0, w1, w2, w3);
rawW /= max(1e-4, rawW.r + rawW.g + rawW.b + rawW.a);

// 4) 1-Sampler Lock-Phase POM Raymarch (16 coarse + 4 binary) + 1.45x Mip Bias + 4-Tap Self-Shadow!
float2 uvHit = uvBase;
float4 h4Hit = float4(0.5, 0.5, 0.5, 0.5);
float  hitH  = 0.5;
float  pomShadow = 1.0;

float3 bc0 = float3(0.12, 0.12, 0.11), n0 = float3(0,0,1), orm0 = float3(0.9, 0.78, 0.0);
float3 bc1 = bc0, n1 = n0, orm1 = orm0;
float3 bc2 = bc0, n2 = n0, orm2 = orm0;
float3 bc3 = bc0, n3 = n0, orm3 = orm0;

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx = ddx(uvBase);
    float2 gy = ddy(uvBase);
    float2 gxPom = gx * 1.45; // v3.2 anti-needle mip bias
    float2 gyPom = gy * 1.45;

    float3 viewWS = normalize(Cam - P);
    float viewN = saturate(dot(viewWS, N_use));
    float distFade  = 1.0 - smoothstep(1200.0, 2800.0, distCam);
    float grazeFade = smoothstep(0.18, 0.48, viewN);
    float pomDepthM = (POM_DepthCm * 0.01) * distFade * grazeFade * seamFade;

    [branch] if (pomDepthM > 0.0012)
    {
        float2 vTS = float2(dot(viewWS, T_use), dot(viewWS, B_use));
        float2 maxOffM = -vTS * (pomDepthM / max(0.42, viewN));
        float offLen = length(maxOffM);
        if (offLen > 0.056) maxOffM *= (0.056 / offLen);
        float2 maxOffUV = maxOffM * invTileM;

        const int COARSE_STEPS = 16;
        float invS = 1.0 / (float)COARSE_STEPS;
        float prevT = 0.0, curT = 1.0;
        float4 curH4 = float4(0.5, 0.5, 0.5, 0.5);
        float  curH  = 0.5;
        bool hitFound = false;

        [loop] for (int i = 0; i <= COARSE_STEPS; ++i)
        {
            float t = (float)i * invS;
            float rayH = 1.0 - t;
            float2 uTest = uvBase + (t - 0.50) * maxOffUV;
            float4 h4t = Texture2DSampleGrad(Tex_H4, Tex_H4Sampler, uTest, gxPom, gyPom);
            float hTest = R.EvalH(h4t, rawW);
            if (rayH <= hTest)
            {
                curT = t; curH4 = h4t; curH = hTest; hitFound = true;
                break;
            }
            prevT = t; curH4 = h4t; curH = hTest;
        }

        float hitT = curT;
        if (hitFound && curT > 0.0)
        {
            float loT = prevT, hiT = curT;
            [unroll] for (int b = 0; b < 4; ++b)
            {
                float midT = 0.5 * (loT + hiT);
                float2 uMid = uvBase + (midT - 0.50) * maxOffUV;
                float4 h4m = Texture2DSampleGrad(Tex_H4, Tex_H4Sampler, uMid, gxPom, gyPom);
                float hm = R.EvalH(h4m, rawW);
                if (hm >= (1.0 - midT)) { hiT = midT; curH4 = h4m; curH = hm; }
                else { loT = midT; }
            }
            hitT = 0.5 * (loT + hiT);
        }

        uvHit = uvBase + (hitT - 0.50) * maxOffUV;
        h4Hit = curH4;
        hitH  = curH;

        // 4-tap mortar crevice self-shadowing (sun from upper-diagonal -V = up in our UV space)
        float2 shDirUV = float2(0.0085, -0.0115) * distFade;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 4; ++s)
        {
            float sf = (float)s * 0.25;
            float4 h4s = Texture2DSampleGrad(Tex_H4, Tex_H4Sampler, uvHit + shDirUV * sf, gxPom, gyPom);
            float hSh = R.EvalH(h4s, rawW);
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.14)) * 2.35);
        }
        pomShadow = clamp(1.0 - shOcc * 0.44 * distFade, 0.54, 1.0);
    }
    else
    {
        h4Hit = Texture2DSampleGrad(Tex_H4, Tex_H4Sampler, uvBase, gx, gy);
        hitH  = R.EvalH(h4Hit, rawW);
    }

    // Branch-guarded PBR fetches using ONE shared hardware sampler (Tex_H4Sampler)!
    [branch] if (rawW.r > 0.01)
    {
        bc0  = Texture2DSampleGrad(Tex_V0_BC,  Tex_H4Sampler, uvHit, gx, gy).rgb;
        n0   = UnpackNormalMap(Texture2DSampleGrad(Tex_V0_N, Tex_H4Sampler, uvHit, gx, gy));
        orm0 = Texture2DSampleGrad(Tex_V0_ORM, Tex_H4Sampler, uvHit, gx, gy).rgb;
    }
    [branch] if (rawW.g > 0.01)
    {
        bc1  = Texture2DSampleGrad(Tex_V1_BC,  Tex_H4Sampler, uvHit, gx, gy).rgb;
        n1   = UnpackNormalMap(Texture2DSampleGrad(Tex_V1_N, Tex_H4Sampler, uvHit, gx, gy));
        orm1 = Texture2DSampleGrad(Tex_V1_ORM, Tex_H4Sampler, uvHit, gx, gy).rgb;
    }
    [branch] if (rawW.b > 0.01)
    {
        bc2  = Texture2DSampleGrad(Tex_V2_BC,  Tex_H4Sampler, uvHit, gx, gy).rgb;
        n2   = UnpackNormalMap(Texture2DSampleGrad(Tex_V2_N, Tex_H4Sampler, uvHit, gx, gy));
        orm2 = Texture2DSampleGrad(Tex_V2_ORM, Tex_H4Sampler, uvHit, gx, gy).rgb;
    }
    [branch] if (rawW.a > 0.01)
    {
        bc3  = Texture2DSampleGrad(Tex_V3_BC,  Tex_H4Sampler, uvHit, gx, gy).rgb;
        n3   = UnpackNormalMap(Texture2DSampleGrad(Tex_V3_N, Tex_H4Sampler, uvHit, gx, gy));
        orm3 = Texture2DSampleGrad(Tex_V3_ORM, Tex_H4Sampler, uvHit, gx, gy).rgb;
    }
}
#else
{
    h4Hit = Texture2DSampleLevel(Tex_H4, Tex_H4Sampler, uvBase, 1.0);
    hitH  = R.EvalH(h4Hit, rawW);
    bc0   = Texture2DSampleLevel(Tex_V0_BC, Tex_H4Sampler, uvBase, 1.0).rgb;
    bc1   = Texture2DSampleLevel(Tex_V1_BC, Tex_H4Sampler, uvBase, 1.0).rgb;
    bc2   = Texture2DSampleLevel(Tex_V2_BC, Tex_H4Sampler, uvBase, 1.0).rgb;
    bc3   = Texture2DSampleLevel(Tex_V3_BC, Tex_H4Sampler, uvBase, 1.0).rgb;
}
#endif

// 5) Height-Contrast Interlocking 4-State Blend
float4 hScore = float4(
    h4Hit.r * rawW.r,
    h4Hit.g * rawW.g,
    (h4Hit.b + orm2.b * 0.26) * rawW.b,
    (h4Hit.a + orm3.b * 0.26) * rawW.a
);
float hMaxS = max(max(hScore.r, hScore.g), max(hScore.b, hScore.a));
float4 bw = pow(max(0.0001, hScore - (hMaxS - 0.22)), 2.2) * step(0.001, rawW);
bw /= max(1e-4, bw.r + bw.g + bw.b + bw.a);

float3 bc  = bc0 * bw.r + bc1 * bw.g + bc2 * bw.b + bc3 * bw.a;
float3 nTS = normalize(n0 * bw.r + n1 * bw.g + n2 * bw.b + n3 * bw.a);
float3 orm = orm0 * bw.r + orm1 * bw.g + orm2 * bw.b + orm3 * bw.a;

// Apply Tint + Per-block/Macro Patina + 38cm Mineral Micro-Contrast + Crevice Self-Shadow
float macroPatina = lerp(0.86, 1.12, 0.55 * nHuge + 0.45 * blockVar);
float grain38 = lerp(0.93, 1.07, nFine);
bc *= Tint.rgb * macroPatina * grain38 * pomShadow;

float ao = saturate(orm.r * lerp(0.82, 1.0, pomShadow));
float rough = clamp(orm.g + (nFine - 0.5) * 0.06, 0.42, 0.96);

// 6) Bottom 0..24cm Capillary Ground-Contact Mud & Damp Moss Gradient (rises +6cm in rain!)
float ragCm = 4.2 * sin(P.x * 0.043 + P.y * 0.037) + 2.4 * cos(P.x * 0.11 - P.y * 0.09) + 4.5 * (1.0 - hitH);
float mudTop = RootMudCm + 6.0 * Wet + ragCm;
float mudMask = (1.0 - smoothstep(1.5, max(4.0, mudTop), hAboveGroundCm)) * smoothstep(-22.0, -2.0, hAboveGroundCm);
mudMask = saturate(mudMask * RootMudStrength);

float3 mudDry = float3(0.052, 0.050, 0.043) * lerp(0.86, 1.14, nMid);
float3 mudWet = float3(0.022, 0.021, 0.018) * lerp(0.85, 1.15, nMid);
float3 mudCol = lerp(mudDry, mudWet, Wet);
bc = lerp(bc, mudCol, mudMask * lerp(0.56, 0.76, Wet));
rough = lerp(rough, lerp(0.88, 0.34, Wet), mudMask * 0.85);

// 7) Live MPC_FPS_Weather Rain Wetness (porous stone darkening + realistic damp-satin sheen, NEVER glazed plastic!)
float upExposure = smoothstep(-0.15, 0.45, N_geom.z);
float streak = 0.76 + 0.24 * R.Noise2(float2(wpM.x * 2.1 + wpM.y * 1.7, wpM.z * 0.35));
float wetEff = saturate(Wet * lerp(0.60, 1.0, upExposure) * streak);
// Crevices and moss stay rougher while stone crowns catch realistic porous wet sheen (0.28..0.56)
float isMoss = saturate(orm.b * (bw.b + bw.a));
bc *= lerp(1.0, 0.58, wetEff);
float wetRoughTarget = lerp(0.28, 0.56, isMoss);
rough = lerp(rough, min(rough, wetRoughTarget), wetEff * lerp(0.70, 0.96, upExposure));
// Slightly calm micro-normal on wet stone crowns for realistic damp film
nTS.xy *= NormalStrength * lerp(1.0, 0.88, wetEff * (1.0 - isMoss));
nTS = normalize(nTS);

// Transform tangent-space normal into World Space (tangent_space_normal = False!)
float3 nWS = normalize(nTS.x * T_use + nTS.y * B_use + nTS.z * N_use);

OutNormalWS = nWS;
OutRough = clamp(rough, 0.22, 0.96);
OutAO = ao;
return bc;
'''


def build_master_material(default_tex: dict[str, u.Texture2D]) -> u.Material:
    lib.make_directory(DST_MAT)
    mat_path = f"{DST_MAT}/M_VillageWall_V32Relief"
    if lib.does_asset_exist(mat_path):
        mat = u.load_asset(mat_path)
        ed_mat.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset("M_VillageWall_V32Relief", DST_MAT, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Cannot create master {mat_path}")

    mat.modify()
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_SURFACE)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("tangent_space_normal", False)  # World-space output for seamless UV0 & Triplanar!
    mat.set_editor_property("two_sided", False)
    try:
        mat.set_editor_property("enable_tessellation", False)
    except Exception:
        pass
    ed_mat.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NANITE, True)
    ed_mat.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

    def _s(name: str, val: float, x: int, y: int, cpd_idx: int = -1):
        n = ed_mat.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", float(val))
        if cpd_idx >= 0:
            n.set_editor_property("use_custom_primitive_data", True)
            n.set_editor_property("primitive_data_index", int(cpd_idx))
        return n

    def _v(name: str, rgba: tuple, x: int, y: int):
        n = ed_mat.create_material_expression(mat, u.MaterialExpressionVectorParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", u.LinearColor(*rgba))
        return n

    def _texp(name: str, tex: u.Texture2D, x: int, y: int):
        n = ed_mat.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("texture", tex)
        n.set_editor_property("sampler_type", resolve_sampler_type(tex))
        return n

    # Geometry & Space Inputs
    pos = ed_mat.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1400, -500)
    pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cam = ed_mat.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1400, -400)
    n_ws = ed_mat.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1400, -300)

    # Tangent & Bitangent in World Space (via Transform Vector Tangent->World!)
    c_t = ed_mat.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1620, -200)
    c_t.set_editor_property("constant", u.LinearColor(1.0, 0.0, 0.0, 1.0))
    t_ws = ed_mat.create_material_expression(mat, u.MaterialExpressionTransform, -1400, -200)
    t_ws.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
    t_ws.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    wire(c_t, t_ws, "Input")

    c_b = ed_mat.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1620, -100)
    c_b.set_editor_property("constant", u.LinearColor(0.0, 1.0, 0.0, 1.0))
    b_ws = ed_mat.create_material_expression(mat, u.MaterialExpressionTransform, -1400, -100)
    b_ws.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
    b_ws.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    wire(c_b, b_ws, "Input")

    uv0 = ed_mat.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1400, 0)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = ed_mat.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1400, 80)
    uv1.set_editor_property("coordinate_index", 1)

    # WeatherWetness from MPC_FPS_Weather
    mpc_node = ed_mat.create_material_expression(mat, u.MaterialExpressionCollectionParameter, -1400, 180)
    mpc_node.set_editor_property("collection", u.load_asset(MPC_WEATHER))
    mpc_node.set_editor_property("parameter_name", "WeatherWetness")

    # Optional RVT Village Height (for World-Triplanar yard walls ground contact!)
    rvt_h_asset = u.load_asset(RVT_HEIGHT)
    rvt_h_node = ed_mat.create_material_expression(mat, u.MaterialExpressionRuntimeVirtualTextureSample, -1400, 280)
    rvt_h_node.set_editor_property("virtual_texture", rvt_h_asset)
    rvt_h_node.set_editor_property("material_type", u.RuntimeVirtualTextureMaterialType.WORLD_HEIGHT)
    vt_sw_h = ed_mat.create_material_expression(mat, u.MaterialExpressionVirtualTextureFeatureSwitch, -1120, 280)
    c_zero = ed_mat.create_material_expression(mat, u.MaterialExpressionConstant, -1350, 380)
    c_zero.set_editor_property("r", 0.0)
    c_one = ed_mat.create_material_expression(mat, u.MaterialExpressionConstant, -1350, 440)
    c_one.set_editor_property("r", 1.0)
    wire((rvt_h_node, "WorldHeight"), vt_sw_h, "Yes")
    wire(c_zero, vt_sw_h, "No")
    vt_sw_ok = ed_mat.create_material_expression(mat, u.MaterialExpressionVirtualTextureFeatureSwitch, -1120, 400)
    wire(c_one, vt_sw_ok, "Yes")
    wire(c_zero, vt_sw_ok, "No")

    # Scalar / Vector Parameters (CPD[8..9] matches VillageMasonry::ApplyCurtainPhase!)
    params = {
        "P": pos, "Cam": cam, "N_ws": n_ws, "T_ws": t_ws, "B_ws": b_ws,
        "UV0": uv0, "UV1": uv1, "Wet": mpc_node,
        "RVT_H": vt_sw_h, "RVT_Valid": vt_sw_ok,
        "PhaseU": _s("Wall phase U", 0.0, -1080, -480, cpd_idx=8),
        "PhaseV": _s("Wall phase V", 0.0, -1080, -400, cpd_idx=9),
        "UseTriplanar": _s("UseWorldTriplanar", 0.0, -1080, -320),
        "TileScaleM": _s("TileScaleM", 2.0, -1080, -240),
        "AshlarRows": _s("AshlarCourseRows", 6.0, -1080, -160),
        "POM_DepthCm": _s("POM_DepthCm", 3.0, -1080, -80),
        "NormalStrength": _s("NormalStrength", 1.15, -1080, 0),
        "RootMudCm": _s("RootMudHeightCm", 24.0, -1080, 80),
        "RootMudStrength": _s("RootMudStrength", 0.78, -1080, 160),
        "W_V0": _s("W_V0", 0.48, -1080, 240),
        "W_V1": _s("W_V1", 0.22, -1080, 320),
        "W_V2": _s("W_V2", 0.14, -1080, 400),
        "W_V3": _s("W_V3", 0.16, -1080, 480),
        "Tint": _v("StoneTint", (1.0, 1.0, 1.0, 1.0), -1080, 560),
    }

    # 13 TextureObjectParameters (all share Tex_H4Sampler -> 1 HW sampler!)
    tex_keys = [
        ("Tex_H4", "H4"),
        ("Tex_V0_BC", "V0_BC"), ("Tex_V0_N", "V0_N"), ("Tex_V0_ORM", "V0_ORM"),
        ("Tex_V1_BC", "V1_BC"), ("Tex_V1_N", "V1_N"), ("Tex_V1_ORM", "V1_ORM"),
        ("Tex_V2_BC", "V2_BC"), ("Tex_V2_N", "V2_N"), ("Tex_V2_ORM", "V2_ORM"),
        ("Tex_V3_BC", "V3_BC"), ("Tex_V3_N", "V3_N"), ("Tex_V3_ORM", "V3_ORM"),
    ]
    for idx, (pin_nm, key) in enumerate(tex_keys):
        params[pin_nm] = _texp(pin_nm, default_tex[key], -780, -520 + idx * 90)

    # Custom HLSL Core Node with Additional Outputs (OutNormalWS, OutRough, OutAO)
    cust = ed_mat.create_material_expression(mat, u.MaterialExpressionCustom, -320, 0)
    cust.set_editor_property("desc", "VillageWall_V32_LockPhase_POM")
    cust.set_editor_property("description", "VillageWall_V32_LockPhase_POM")
    cust.set_editor_property("code", WALL_V32_HLSL)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)

    in_pins = []
    for k in params:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        in_pins.append(ci)
    cust.set_editor_property("inputs", in_pins)

    out_defs = [
        ("OutNormalWS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]
    add_outs = []
    for onm, otype in out_defs:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        add_outs.append(co)
    cust.set_editor_property("additional_outputs", add_outs)

    for k, src in params.items():
        wire(src, cust, k)

    c_spec = ed_mat.create_material_expression(mat, u.MaterialExpressionConstant, -80, 260)
    c_spec.set_editor_property("r", 0.45)

    wire_out((cust, "return"), u.MaterialProperty.MP_BASE_COLOR)
    wire_out((cust, "OutNormalWS"), u.MaterialProperty.MP_NORMAL)
    wire_out((cust, "OutRough"), u.MaterialProperty.MP_ROUGHNESS)
    wire_out((cust, "OutAO"), u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    wire_out(c_spec, u.MaterialProperty.MP_SPECULAR)

    ed_mat.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Cannot save {mat_path}")
    st = ed_mat.get_statistics(mat)
    print(
        f"[V32-MASTER] {mat_path} compiled! samplers={st.get_editor_property('num_samplers')} "
        f"ps={st.get_editor_property('num_pixel_shader_instructions')}",
        flush=True,
    )
    return mat


def make_instance(name: str, parent: u.Material, tex_map: dict[str, u.Texture2D], scalars: dict[str, float], tint=(1.0, 1.0, 1.0, 1.0)) -> u.MaterialInstanceConstant:
    pkg = f"{DST_MAT}/{name}"
    if lib.does_asset_exist(pkg):
        mi = u.load_asset(pkg)
    else:
        mi = tools.create_asset(name, DST_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    mi.modify()
    ed_mat.set_material_instance_parent(mi, parent)
    for pin_nm, key in (
        ("Tex_H4", "H4"),
        ("Tex_V0_BC", "V0_BC"), ("Tex_V0_N", "V0_N"), ("Tex_V0_ORM", "V0_ORM"),
        ("Tex_V1_BC", "V1_BC"), ("Tex_V1_N", "V1_N"), ("Tex_V1_ORM", "V1_ORM"),
        ("Tex_V2_BC", "V2_BC"), ("Tex_V2_N", "V2_N"), ("Tex_V2_ORM", "V2_ORM"),
        ("Tex_V3_BC", "V3_BC"), ("Tex_V3_N", "V3_N"), ("Tex_V3_ORM", "V3_ORM"),
    ):
        ed_mat.set_material_instance_texture_parameter_value(mi, pin_nm, tex_map[key])
    for snm, sval in scalars.items():
        ed_mat.set_material_instance_scalar_parameter_value(mi, snm, float(sval))
    ed_mat.set_material_instance_vector_parameter_value(mi, "StoneTint", u.LinearColor(*tint))
    ed_mat.update_material_instance(mi)
    if not lib.save_loaded_asset(mi, False):
        raise RuntimeError(f"Failed saving {pkg}")
    print(f"[V32-MI] Saved {pkg}", flush=True)
    return mi


def rebind_static_mesh_slots(mesh_paths: list[str], slot_names: set[str], target_mat: u.MaterialInterface) -> list[dict]:
    results = []
    for mp in mesh_paths:
        if not lib.does_asset_exist(mp):
            continue
        sm = u.load_asset(mp)
        if not isinstance(sm, u.StaticMesh):
            continue
        changed = []
        sm.modify()
        for idx, slot in enumerate(sm.static_materials):
            snm = str(slot.material_slot_name)
            if snm in slot_names:
                old_p = slot.material_interface.get_path_name() if slot.material_interface else "None"
                sm.set_material(idx, target_mat)
                changed.append({"slot": snm, "old": old_p, "new": target_mat.get_path_name()})
        if changed:
            if not lib.save_loaded_asset(sm, False):
                raise RuntimeError(f"Failed saving {mp}")
            results.append({"mesh": mp, "slots": changed})
            print(f"[V32-BIND] {mp} -> {len(changed)} slot(s)", flush=True)
    return results


def rebind_village_yard_walls(mi_yard: u.MaterialInterface, mi_yard_mossy: u.MaterialInterface) -> dict:
    lvl = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
    world = u.EditorLoadingAndSavingUtils.load_map(lvl)
    if not world:
        raise RuntimeError(f"Cannot load {lvl}")
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    bound_comps = 0
    bound_instances = 0
    for a in actors_sub.get_all_level_actors():
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent):
            sm = c.get_editor_property("static_mesh")
            if not sm:
                continue
            sm_name = sm.get_name()
            if not sm_name.startswith("SM_H_StoneWall_00A"):
                continue
            # Slot 0 is always the main stone wall masonry (Slot 1 is either Moss or Mortar)
            target = mi_yard_mossy if "Mossy" in sm_name else mi_yard
            a.modify()
            c.modify()
            c.set_material(0, target)
            bound_comps += 1
            bound_instances += int(c.get_instance_count())
    if not u.EditorLoadingAndSavingUtils.save_map(world, lvl):
        raise RuntimeError(f"Failed saving {lvl}")
    print(f"[V32-YARD-WALLS] Bound {bound_comps} ISM comps ({bound_instances} instances) in L_AbandonedVillage", flush=True)
    return {"components": bound_comps, "instances": bound_instances}


def main():
    hi_tex = import_suite("HighWall", "VillageHighWall_V32", ["Base", "Chipped", "Spalled", "Moss"])
    lo_tex = import_suite("LowWall",  "VillageLowWall_V32",  ["Base", "Chipped", "Moss",    "Grime"])

    master = build_master_material(hi_tex)

    mi_high = make_instance(
        "MI_VillageHighWall_V32",
        master,
        hi_tex,
        {
            "UseWorldTriplanar": 0.0,
            "TileScaleM": 2.0,
            "AshlarCourseRows": 6.0,
            "POM_DepthCm": 3.0,
            "NormalStrength": 1.18,
            "RootMudHeightCm": 24.0,
            "RootMudStrength": 0.80,
            "W_V0": 0.46,
            "W_V1": 0.22,
            "W_V2": 0.14,
            "W_V3": 0.18,
        },
        tint=(1.02, 0.99, 0.94, 1.0),
    )

    mi_low_perim = make_instance(
        "MI_VillageLowPerimeter_V32",
        master,
        lo_tex,
        {
            "UseWorldTriplanar": 0.0,
            "TileScaleM": 1.55,
            "AshlarCourseRows": 0.0,
            "POM_DepthCm": 2.4,
            "NormalStrength": 1.18,
            "RootMudHeightCm": 22.0,
            "RootMudStrength": 0.78,
            "W_V0": 0.44,
            "W_V1": 0.22,
            "W_V2": 0.18,
            "W_V3": 0.16,
        },
        tint=(1.01, 0.99, 0.95, 1.0),
    )

    mi_yard = make_instance(
        "MI_VillageYardWall_V32",
        master,
        lo_tex,
        {
            "UseWorldTriplanar": 1.0,
            "TileScaleM": 1.35,
            "AshlarCourseRows": 0.0,
            "POM_DepthCm": 2.2,
            "NormalStrength": 1.16,
            "RootMudHeightCm": 22.0,
            "RootMudStrength": 0.75,
            "W_V0": 0.46,
            "W_V1": 0.22,
            "W_V2": 0.16,
            "W_V3": 0.16,
        },
        tint=(1.0, 0.98, 0.94, 1.0),
    )

    mi_yard_mossy = make_instance(
        "MI_VillageYardWall_V32_Mossy",
        master,
        lo_tex,
        {
            "UseWorldTriplanar": 1.0,
            "TileScaleM": 1.35,
            "AshlarCourseRows": 0.0,
            "POM_DepthCm": 2.3,
            "NormalStrength": 1.18,
            "RootMudHeightCm": 24.0,
            "RootMudStrength": 0.80,
            "W_V0": 0.26,
            "W_V1": 0.16,
            "W_V2": 0.42,
            "W_V3": 0.16,
        },
        tint=(0.98, 0.98, 0.93, 1.0),
    )

    # Bind High Curtain Walls, Shards, Gatehouses & Watchtower -> MI_VillageHighWall_V32
    cg = "/Game/WorldGeneration/TemperateHills/HighVillageDefense/ChapelGatehouse"
    high_meshes = [
        f"{cg}/SM_HighWall",
        f"{cg}/SM_HighWallCorner",
        f"{cg}/SquareKeep/SM_HighPortalGalleryWest",
        f"{cg}/SquareKeep/SM_HighPortalGalleryEast",
        f"{cg}/SquareKeep/SM_HighWatchtower",
    ] + [f"{cg}/SM_HighWallShard_{i:02d}" for i in range(9)]
    high_binds = rebind_static_mesh_slots(high_meshes, {"ChapelWall"}, mi_high)

    # Bind Low Perimeter Walls & Piers -> MI_VillageLowPerimeter_V32
    low_meshes = [
        f"{cg}/SM_VillageWall{suf}"
        for suf in ("RepairedA", "RepairedB", "RuinedA", "RuinedB", "RuinedC", "RuinedD", "PierRepaired", "PierRuined")
    ]
    low_binds = rebind_static_mesh_slots(low_meshes, {"YardField", "YardSlate"}, mi_low_perim)

    # Bind 154+ Village Yard Low Walls in L_AbandonedVillage -> MI_VillageYardWall_V32 / _Mossy
    yard_info = rebind_village_yard_walls(mi_yard, mi_yard_mossy)

    st = ed_mat.get_statistics(master)
    receipt = {
        "master": master.get_path_name(),
        "samplers": int(st.get_editor_property("num_samplers")),
        "ps_instructions": int(st.get_editor_property("num_pixel_shader_instructions")),
        "instances": [mi_high.get_path_name(), mi_low_perim.get_path_name(), mi_yard.get_path_name(), mi_yard_mossy.get_path_name()],
        "high_wall_meshes_bound": len(high_binds),
        "low_perimeter_meshes_bound": len(low_binds),
        "yard_walls_bound": yard_info,
    }
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("VILLAGE_WALL_V32_INSTALL_DONE", json.dumps(receipt), flush=True)


if __name__ == "__main__":
    main()
