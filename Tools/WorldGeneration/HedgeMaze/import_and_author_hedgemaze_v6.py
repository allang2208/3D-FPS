"""UE 5.8 Headless V6 Importer, v3.2 Lock-Phase AI-Relief Flagstone Shader Author & Monolithic Map Assembler.

Builds:
  1. Imports all 13 v3.2 Lock-Phase Flagstone textures (2K RGBA Height4 + 4x 1K BC/N/ORM) with strict
     SM6 streaming/compression compliance (never_stream=False, virtual_texture_streaming=False, 0 TC_Grayscale).
  2. Authors M_HM_V6_FlagstoneRelief (exact ue5-hard-surface-relief-v32 single-sampler 16+4 step anti-spike POM,
     4-variant per-tile hash Clean/Chipped/Moss/Gravel, 38cm T_Detail_Concrete01a, T_Puddle_02_M rain mirrors).
  3. Creates dark nocturnal material instances for reused project foliage/cones without ever modifying source assets.
  4. Imports all V6 unified 9.6 m monolithic wall meshes, BVH zero-clip gothic gate pillars & archways,
     dedicated v3.2 flagstone paving, 3D stone curbs, and BVH-AO baked gothic props.
  5. Assembles /Game/GameMaps/Design/L_HedgeMaze_Subject with:
     - ZERO outer floating backdrop walls (100% unified 9.6 m monolithic architecture!)
     - Reused HighVillageDefense wrought-iron vista grilles, QuarryCavern brazier stands + NS_CampfireTorchFire,
       OldChapel font/headstones, VillagePerimeter stone rubble, ArtPass cobwebs
     - HISM micro-ecology (dark bracken ferns & Normandy stone debris; NoCollision, NoNav, NoShadow)
     - Compliant ue5-lighting-workflow IES_SconceWash (-90 deg pitch), subtle fake-volumetric mist cones, 0 shadow casters!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
V32_UE_DIR   = SRC_ROOT / "V6_AIRelief" / "03_BakedPBR" / "UE5_Ready"
PLAN_V6_PATH = SRC_ROOT / "hedgemaze-v6-plan.json"
RECEIPT_DIR  = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261213-CampAndT1_V6")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Dungeons/HedgeMaze"
PKG_TEX  = f"{PKG_ROOT}/Textures/V6_Flagstone"
PKG_MAT  = f"{PKG_ROOT}/Materials"
PKG_MESH = f"{PKG_ROOT}/MeshesV6"
MAP_PATH = "/Game/GameMaps/Design/L_HedgeMaze_Subject"

lib        = u.EditorAssetLibrary
tools      = u.AssetToolsHelpers.get_asset_tools()
ed         = u.MaterialEditingLibrary
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def make_rot(pyr):
    return u.Rotator(pitch=float(pyr[0]), yaw=float(pyr[1]), roll=float(pyr[2]))


def import_texture_v32(png_path: Path, asset_name: str, kind: str) -> u.Texture2D:
    """Imports v3.2 texture with strict SM6 compression & streaming compliance (never_stream=False!)."""
    lib.make_directory(PKG_TEX)
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = PKG_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{PKG_TEX}/{asset_name}")
    set_prop_safe(tex, "never_stream", False)
    set_prop_safe(tex, "virtual_texture_streaming", False)

    if kind == "height4":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "compression_no_alpha", False)
        set_prop_safe(tex, "compression_quality", u.TextureCompressionQuality.TCQ_HIGHEST)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "bc":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        set_prop_safe(tex, "max_texture_size", 1024)
    elif kind == "normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 1024)
    elif kind == "orm":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 1024)

    tex.modify()
    lib.save_loaded_asset(tex, False)
    print(f"[TEX-V32] {asset_name:34s} | kind={kind:7s}")
    return tex


def build_v32_flagstone_relief_material(t_pack: dict) -> u.Material:
    """Authors M_HM_V6_FlagstoneRelief: exact ue5-hard-surface-relief-v32 4-Variant Lock-Phase POM (SM6, 1 HW sampler!)."""
    mat_path = f"{PKG_MAT}/M_HM_V6_FlagstoneRelief"
    if lib.does_asset_exist(mat_path):
        mat = must_load(mat_path)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset("M_HM_V6_FlagstoneRelief", PKG_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("tangent_space_normal", False)  # World-space rotation-invariant normal!
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    # Verified v3.1 micro-aggregate & puddle textures (SM6 zero-error library!)
    t_det_bc = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo")
    t_det_n  = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal")
    t_pud_m  = must_load("/Game/HospitalCorridor/Textures/Decals/T_Puddle_02_M")

    # Inputs
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -950, -320)
    e_cam = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -950, -240)
    e_nws = ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -950, -160)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -950, -80)

    tex_objs = {}
    tex_defs = [
        ("Height4", t_pack["height4"], u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR),
        ("V0_BC",   t_pack["Clean_BC"],   u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("V0_N",    t_pack["Clean_N"],    u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("V0_ORM",  t_pack["Clean_ORM"],  u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("V1_BC",   t_pack["Chipped_BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("V1_N",    t_pack["Chipped_N"],  u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("V1_ORM",  t_pack["Chipped_ORM"],u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("V2_BC",   t_pack["Moss_BC"],    u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("V2_N",    t_pack["Moss_N"],     u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("V2_ORM",  t_pack["Moss_ORM"],   u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("V3_BC",   t_pack["Gravel_BC"],  u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("V3_N",    t_pack["Gravel_N"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("V3_ORM",  t_pack["Gravel_ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("Det_BC",  t_det_bc,             u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("Det_N",   t_det_n,              u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
        ("Pud_M",   t_pud_m,              u.MaterialSamplerType.SAMPLERTYPE_COLOR),
    ]
    for idx, (nm, tex, stype) in enumerate(tex_defs):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -950, 40 + idx * 75)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        tex_objs[nm] = to

    hlsl = r'''
struct FV32HM
{
    float Hash21(float2 p)
    {
        p = frac(p * float2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return frac(p.x * p.y);
    }
    float EvalH(float4 h4, float4 w4)
    {
        float hAvg = dot(h4, w4);
        float hMax = max(max(h4.r * step(0.02, w4.x), h4.g * step(0.02, w4.y)),
                         max(h4.b * step(0.02, w4.z), h4.a * step(0.02, w4.w)));
        return lerp(hAvg, hMax, 0.35);
    }
};

FV32HM T;
float3 nrm = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float2 p = P.xy;
float distCam = length(P - Cam);

// 1) v3.2 Lock-Phase Tile Coordinates (0.00 mm aligned to T1_X0=2180, Y=0 @ 50 cm exact slab pitch!)
float2 pitch = float2(50.0, 50.0);
float2 sheetCm = pitch * 4.0; // 200 cm per 4x4 sheet
float2 tileCoord = (p + float2(-2180.0, 0.0)) / pitch;
float2 tileCell  = floor(tileCoord);
float2 uvBase    = (p + float2(-2180.0, 0.0)) / sheetCm;

// 2) Per-Tile Deterministic Hash -> Breaks single-sheet repetition cleanly across 4 semantic variants!
float h1 = T.Hash21(tileCell);
float h2 = T.Hash21(tileCell + float2(19.7, 43.1));
float h3 = T.Hash21(tileCell + float2(71.3, 11.9));

// Corridor/parterre edges naturally grow more crevice moss (driven by VC.g!)
float mossBias = saturate(0.36 + VC.g * 0.44);
float wDam = step(0.58, h1);
float wMos = step(1.0 - mossBias, h2) * (1.0 - wDam * 0.45);
float wGrv = step(0.68, h3) * (1.0 - saturate(wDam + wMos) * 0.60);
float wCln = max(0.05, 1.0 - saturate(wDam + wMos + wGrv));
float4 w4 = float4(wCln, wDam, wMos, wGrv);
w4 /= max(1e-4, w4.x + w4.y + w4.z + w4.w);

// 3) v3.1 Rainwater Puddle Wetness Mask (T_Puddle_02_M @ 4.6m + 2.1m -> Mirror reflection in puddles!)
float pud1 = Texture2DSample(Pud_M, Height4Sampler, p / 460.0 + float2(0.13, 0.27)).r;
float pud2 = Texture2DSample(Pud_M, Height4Sampler, p / 215.0 + float2(0.61, 0.09)).r;
float wetMask    = smoothstep(0.46, 0.74, saturate(pud1 * 0.64 + pud2 * 0.44) * (0.68 + 0.48 * VC.r)) * 0.85;
float puddleCore = smoothstep(0.64, 0.88, wetMask);

float2 uvHit = uvBase;
float4 hHit  = float4(0.5, 0.5, 0.5, 0.5);
float  hitH  = 0.5;
float  pomShadow = 1.0;
float2 gradUV = float2(0.0, 0.0);

float3 bc = float3(0.10, 0.11, 0.12), nBl = float3(0,0,1), orm = float3(0.85, 0.72, 0.0);
float3 detBC = float3(0.5, 0.5, 0.5), detN = float3(0,0,1);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx = ddx(uvBase);
    float2 gy = ddy(uvBase);
    float2 gxH = gx * 1.45;
    float2 gyH = gy * 1.45;

    float3 viewWS = normalize(Cam - P);
    float viewN = saturate(dot(viewWS, nrm));
    float distFade  = 1.0 - smoothstep(1050.0, 2400.0, distCam);
    float grazeFade = smoothstep(0.10, 0.34, viewN);
    float waterCalm = lerp(1.0, 0.18, puddleCore);
    float pomDepthCm = 3.6 * distFade * grazeFade * waterCalm;

    [branch] if (pomDepthCm > 0.12)
    {
        float3 vTan = viewWS - nrm * dot(viewWS, nrm);
        float2 maxOffCm = -(vTan.xy) * (pomDepthCm / max(0.36, viewN));
        float offLen = length(maxOffCm);
        if (offLen > 7.5) maxOffCm *= (7.5 / offLen);
        float2 maxOffUV = maxOffCm / sheetCm;

        const int COARSE_STEPS = 16;
        float invS = 1.0 / (float)COARSE_STEPS;
        float prevT = 0.0, curT = 1.0;
        float4 curH4 = hHit; float curH = 0.5; bool hitFound = false;

        [loop] for (int i = 0; i <= COARSE_STEPS; ++i)
        {
            float t = (float)i * invS;
            float2 uT = uvBase + (t - 0.45) * maxOffUV;
            float4 hm = Texture2DSampleGrad(Height4, Height4Sampler, uT, gxH, gyH);
            float hTest = T.EvalH(hm, w4);
            if ((1.0 - t) <= hTest) { curT = t; curH4 = hm; curH = hTest; hitFound = true; break; }
            prevT = t; curH = hTest;
        }
        float hitT = curT;
        if (hitFound && curT > 0.0)
        {
            float loT = prevT, hiT = curT;
            [unroll] for (int b = 0; b < 4; ++b)
            {
                float midT = 0.5 * (loT + hiT);
                float2 uM = uvBase + (midT - 0.45) * maxOffUV;
                float4 hm = Texture2DSampleGrad(Height4, Height4Sampler, uM, gxH, gyH);
                float hM = T.EvalH(hm, w4);
                if (hM >= (1.0 - midT)) { hiT = midT; curH4 = hm; curH = hM; } else { loT = midT; }
            }
            hitT = 0.5 * (loT + hiT);
        }
        uvHit = uvBase + (hitT - 0.45) * maxOffUV;
        hHit  = curH4;
        hitH  = curH;

        float2 shDirUV = float2(0.012, -0.014) * distFade * waterCalm;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 4; ++s)
        {
            float sf = (float)s * 0.25;
            float hSh = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + shDirUV * sf, gxH, gyH), w4);
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.16)) * 2.3);
        }
        pomShadow = clamp(1.0 - shOcc * 0.44 * distFade, 0.50, 1.0);
    }
    else
    {
        hHit = Texture2DSampleGrad(Height4, Height4Sampler, uvBase, gxH, gyH);
        hitH = T.EvalH(hHit, w4);
    }

    float eps = 0.0020;
    float hXp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(eps, 0.0), gxH, gyH), w4);
    float hYp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(0.0, eps), gxH, gyH), w4);
    gradUV = float2(hitH - hXp, hitH - hYp) * (0.90 * (0.45 + 0.55 * distFade));

    // Branch-guarded 4-variant PBR fetch (1 shared HW sampler!)
    float3 b0=0, n0=float3(0,0,1), o0=float3(0.85,0.72,0);
    float3 b1=0, n1=float3(0,0,1), o1=float3(0.85,0.72,0);
    float3 b2=0, n2=float3(0,0,1), o2=float3(0.85,0.72,0);
    float3 b3=0, n3=float3(0,0,1), o3=float3(0.85,0.72,0);
    [branch] if (w4.x > 0.01) { b0 = Texture2DSampleGrad(V0_BC, Height4Sampler, uvHit, gx, gy).rgb; n0 = UnpackNormalMap(Texture2DSampleGrad(V0_N, Height4Sampler, uvHit, gx, gy)); o0 = Texture2DSampleGrad(V0_ORM, Height4Sampler, uvHit, gx, gy).rgb; }
    [branch] if (w4.y > 0.01) { b1 = Texture2DSampleGrad(V1_BC, Height4Sampler, uvHit, gx, gy).rgb; n1 = UnpackNormalMap(Texture2DSampleGrad(V1_N, Height4Sampler, uvHit, gx, gy)); o1 = Texture2DSampleGrad(V1_ORM, Height4Sampler, uvHit, gx, gy).rgb; }
    [branch] if (w4.z > 0.01) { b2 = Texture2DSampleGrad(V2_BC, Height4Sampler, uvHit, gx, gy).rgb; n2 = UnpackNormalMap(Texture2DSampleGrad(V2_N, Height4Sampler, uvHit, gx, gy)); o2 = Texture2DSampleGrad(V2_ORM, Height4Sampler, uvHit, gx, gy).rgb; }
    [branch] if (w4.w > 0.01) { b3 = Texture2DSampleGrad(V3_BC, Height4Sampler, uvHit, gx, gy).rgb; n3 = UnpackNormalMap(Texture2DSampleGrad(V3_N, Height4Sampler, uvHit, gx, gy)); o3 = Texture2DSampleGrad(V3_ORM, Height4Sampler, uvHit, gx, gy).rgb; }

    bc  = b0 * w4.x + b1 * w4.y + b2 * w4.z + b3 * w4.w;
    nBl = normalize(n0 * w4.x + n1 * w4.y + n2 * w4.z + n3 * w4.w);
    orm = o0 * w4.x + o1 * w4.y + o2 * w4.z + o3 * w4.w;

    float2 detUV = p / 38.0;
    detBC = Texture2DSample(Det_BC, Height4Sampler, detUV).rgb;
    detN  = UnpackNormalMap(Texture2DSample(Det_N, Height4Sampler, detUV));
}
#else
{
    bc = Texture2DSampleLevel(V0_BC, Height4Sampler, uvBase, 1.0).rgb;
}
#endif

// 4) Gothic Dark Slate Calibration + Per-Tile Subtle Variation + Rainwater Darkening
float detLum = dot(detBC, float3(0.299, 0.587, 0.114));
float slabTone = (0.86 + 0.26 * h1) * lerp(0.90, 1.10, saturate(detLum * 1.25));
float3 slabTint = lerp(float3(0.92, 0.98, 1.05), float3(1.02, 0.99, 0.94), h3);
float3 col = bc * 0.76 * slabTone * slabTint;
col *= lerp(0.74, 1.15, smoothstep(0.14, 0.86, hitH));
col *= lerp(1.0, 0.66, wetMask);

// 5) World-Space Rotation-Invariant Normal (flattened in puddle mirrors!)
float2 pertXY = (nBl.xy * 1.95 + gradUV * 0.82 + detN.xy * 0.44) * lerp(1.0, 0.16, puddleCore);
float3 pertWS = float3(pertXY.x, pertXY.y, 0.0);
pertWS -= nrm * dot(pertWS, nrm);
OutNormal = normalize(nrm + pertWS);

// 6) Dynamic Roughness Spread (0.12 wet mirror -> 0.92 dry moss/mortar) + Cycles/POM Cavity AO
float rgh = clamp(orm.g, 0.38, 0.93);
rgh = lerp(rgh, 0.25, wetMask * 0.75);
rgh = lerp(rgh, 0.12, puddleCore);

float finalAO = clamp(orm.r * pomShadow, 0.28, 1.0);
col *= lerp(0.64, 1.05, finalAO);

OutRough = clamp(rgh, 0.12, 0.95);
OutSpec  = lerp(lerp(0.46, 0.62, wetMask), 0.74, puddleCore);
OutAO    = finalAO;
return saturate(col);
'''

    cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -300, -100)
    cust.set_editor_property("desc", "HM_V6_V32_LockPhaseFlagstones")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)

    input_names = ["P", "Cam", "N_ws", "VC"] + [d[0] for d in tex_defs]
    ins = []
    for nm in input_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cust.set_editor_property("inputs", ins)

    outs = []
    for nm, ot in [
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", nm)
        co.set_editor_property("output_type", ot)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    ed.connect_material_expressions(e_pos, "", cust, "P")
    ed.connect_material_expressions(e_cam, "", cust, "Cam")
    ed.connect_material_expressions(e_nws, "", cust, "N_ws")
    ed.connect_material_expressions(e_vc,  "", cust, "VC")
    for nm, to in tex_objs.items():
        ed.connect_material_expressions(to, "", cust, nm)

    ed.connect_material_property(cust, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(cust, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(cust, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(cust, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(cust, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-V6-V32] Built {mat.get_path_name()} (4-Variant Lock-Phase POM, 1 HW sampler)")
    return mat


def build_dark_bracken_fern_material() -> u.Material:
    """Dedicated SM6 Masked Two-Sided Dark Nocturnal Forest Fern material (replaces bright autumn-orange fern!)."""
    mat_path = f"{PKG_MAT}/M_HM_V6_DarkBrackenFern"
    if lib.does_asset_exist(mat_path):
        lib.delete_asset(mat_path)
    mat = tools.create_asset("M_HM_V6_DarkBrackenFern", PKG_MAT, u.Material, u.MaterialFactoryNew())
    mat.modify()

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)
    set_prop_safe(mat, "used_with_nanite", True)

    t_ca = must_load("/Game/Megaplant_Library/Plant_Bracken_Fern/Textures/T_Bracken_Fern_01_CA")
    is_vt = bool(t_ca.get_editor_property("virtual_texture_streaming"))

    s_ca = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -140)
    s_ca.set_editor_property("texture", t_ca)
    set_prop_safe(s_ca, "sampler_type", u.MaterialSamplerType.SAMPLERTYPE_VIRTUAL_COLOR if is_vt else u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    # Desaturate autumn orange into damp cold nocturnal gothic forest green (0.055, 0.095, 0.052)!
    c_desat = ed.create_material_expression(mat, u.MaterialExpressionDesaturation, -360, -180)
    c_frac  = ed.create_material_expression(mat, u.MaterialExpressionConstant, -520, -240)
    c_frac.set_editor_property("r", 0.88)
    ed.connect_material_expressions(s_ca, "RGB", c_desat, "")
    ed.connect_material_expressions(c_frac, "", c_desat, "Fraction")

    c_tint = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, -40)
    c_tint.set_editor_property("constant", u.LinearColor(0.075, 0.130, 0.068, 1.0))
    c_mul  = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -180, -140)
    ed.connect_material_expressions(c_desat, "", c_mul, "A")
    ed.connect_material_expressions(c_tint, "", c_mul, "B")

    c_rgh = ed.create_material_expression(mat, u.MaterialExpressionConstant, -180, 40)
    c_rgh.set_editor_property("r", 0.74)

    ed.connect_material_property(c_mul, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(s_ca, "A", u.MaterialProperty.MP_OPACITY_MASK)
    ed.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-V6] Built {mat.get_path_name()} (dark damp nocturnal fern, vt={is_vt})")
    return mat


def build_dark_mi_override(src_mat_path: str, dest_name: str, vector_overrides: dict, scalar_overrides: dict):
    """Creates an isolated MaterialInstanceConstant in /Game/Dungeons/HedgeMaze/Materials/ (ZERO source mutation!)."""
    dest_path = f"{PKG_MAT}/{dest_name}"
    parent = must_load(src_mat_path)
    if lib.does_asset_exist(dest_path):
        mi = must_load(dest_path)
    else:
        mi = tools.create_asset(dest_name, PKG_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    ed.set_material_instance_parent(mi, parent)
    for k, v in vector_overrides.items():
        try:
            ed.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*v))
        except Exception:
            pass
    for k, v in scalar_overrides.items():
        try:
            ed.set_material_instance_scalar_parameter_value(mi, k, float(v))
        except Exception:
            pass
    ed.update_material_instance(mi)
    lib.save_loaded_asset(mi, False)
    print(f"[MI-V6] Built {dest_path} (parent={parent.get_name()})")
    return mi


def import_fbx_mesh(fbx_path: str, asset_name: str, materials, enable_nanite: bool, collision_mode: str):
    lib.make_directory(PKG_MESH)
    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = PKG_MESH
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
    sm_data.auto_generate_collision = (collision_mode == "simple_box")
    sm_data.build_nanite = bool(enable_nanite)
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    sm = must_load(f"{PKG_MESH}/{asset_name}")

    mat_list = materials if isinstance(materials, (list, tuple)) else [materials]
    for idx in range(len(sm.static_materials)):
        sm.set_material(idx, mat_list[min(idx, len(mat_list) - 1)])

    bs = sm.get_editor_property("body_setup")
    if bs:
        if collision_mode == "complex":
            try:
                mesh_sub.remove_collisions(sm)
            except Exception:
                pass
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        elif collision_mode == "none":
            try:
                mesh_sub.remove_collisions(sm)
            except Exception:
                pass
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
        sm.set_editor_property("body_setup", bs)

    if enable_nanite:
        ns = sm.get_editor_property("nanite_settings")
        if ns is not None:
            ns.enabled = True
            set_prop_safe(ns, "fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
            set_prop_safe(ns, "fallback_percent_triangles", 1.0)
            set_prop_safe(ns, "fallback_relative_error", 0.0)
            sm.set_editor_property("nanite_settings", ns)

    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    sz = [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]
    print(f"[MESH-V6] {asset_name:34s} | size_cm={sz} | nanite={enable_nanite} | coll={collision_mode}")
    return sm


def apply_prop_material_override(comp, profile: str, prop_mats: dict):
    if not profile:
        return
    n = comp.get_num_materials()
    if profile in ("tent_workshop", "tent_quartermaster"):
        canvas_m = prop_mats["tent_canvas_ws"] if profile == "tent_workshop" else prop_mats["tent_canvas_qm"]
        for i in range(n):
            old = comp.get_material(i)
            onm = old.get_name().lower() if old else ""
            if "canvas" in onm or i == 0: nm = canvas_m
            elif "timber" in onm or "wood" in onm or i == 1: nm = prop_mats["tent_timber"]
            elif "rope" in onm or i == 2: nm = prop_mats["tent_rope"]
            elif "iron" in onm or "metal" in onm or i == 3: nm = prop_mats["rusted_iron"]
            elif "leather" in onm or i == 4: nm = prop_mats["tent_leather"]
            else: nm = prop_mats["tent_timber"]
            comp.set_material(i, nm)
    elif profile == "wood_timber":
        for i in range(n): comp.set_material(i, prop_mats["tent_timber"])
    elif profile == "bedroll":
        for i in range(n):
            old = comp.get_material(i)
            onm = old.get_name().lower() if old else ""
            comp.set_material(i, prop_mats["tent_leather"] if ("leather" in onm or "strap" in onm) else prop_mats["bedroll_cloth"])
    elif profile == "gothic_stone":
        for i in range(n): comp.set_material(i, prop_mats["gothic_stone"])
    elif profile == "rusted_iron":
        for i in range(n): comp.set_material(i, prop_mats["rusted_iron"])
    elif profile == "dark_mossy_rock":
        for i in range(n): comp.set_material(i, prop_mats["mossy_boulder"])


def assemble_v6_map(plan: dict, kit_meshes: dict, prop_mats: dict, mi_mist_cone, mi_dark_fern):
    lib.make_directory("/Game/GameMaps/Design")
    world = save_utils.new_blank_map(False)
    if not world:
        raise RuntimeError("Failed creating blank map for L_HedgeMaze_Subject")

    ws = world.get_world_settings()
    gm_cls = u.load_class(None, "/Script/FPSGAME.FPSGAMEGameMode")
    if ws and gm_cls:
        ws.set_editor_property("default_game_mode", gm_cls)

    # Single persistent ExponentialHeightFog_0 (synced 1:1 with FPSUDSHillsAtmosphere bHedgeMazeMap!)
    fog = actors_sub.spawn_actor_from_class(u.ExponentialHeightFog, u.Vector(0.0, 0.0, 90.0), make_rot((0, 0, 0)))
    fog.set_actor_label("ExponentialHeightFog_0")
    fc = fog.component
    fc.set_fog_density(0.026)
    fc.set_fog_height_falloff(0.30)
    fc.set_start_distance(120.0)
    fc.set_fog_max_opacity(0.88)
    fc.set_fog_inscattering_color(u.LinearColor(0.024, 0.036, 0.044, 1.0))
    fc.set_volumetric_fog(True)
    fc.set_volumetric_fog_distance(7500.0)
    fc.set_volumetric_fog_extinction_scale(1.80)
    fc.set_volumetric_fog_scattering_distribution(0.64)
    set_prop_safe(fc, "volumetric_fog_start_distance", 100.0)
    try:
        sfd = fc.get_editor_property("second_fog_data")
        sfd.set_editor_property("fog_density", 0.042)
        sfd.set_editor_property("fog_height_falloff", 0.55)
        sfd.set_editor_property("fog_height_offset", 20.0)
        fc.set_editor_property("second_fog_data", sfd)
    except Exception:
        pass

    # V6 Dark Gothic Horror Filmic PPV (aligned with v3.1 dark shadow detail protection -> zero muddy crushed blacks!)
    ppv = actors_sub.spawn_actor_from_class(u.PostProcessVolume, u.Vector(0.0, 0.0, 300.0), make_rot((0, 0, 0)))
    ppv.set_actor_label("HM_Camp_FilmicPPV")
    ppv.set_editor_property("unbound", True)
    ppv.set_editor_property("priority", 10.0)
    pps = ppv.get_editor_property("settings")
    for k, v in [
        ("override_color_contrast", True), ("color_contrast", u.Vector4(0.96, 0.96, 0.97, 1.0)),
        ("override_color_saturation", True), ("color_saturation", u.Vector4(0.80, 0.80, 0.82, 1.0)),
        ("override_color_saturation_midtones", True), ("color_saturation_midtones", u.Vector4(0.86, 0.90, 0.92, 1.0)),
        ("override_color_gain_shadows", True), ("color_gain_shadows", u.Vector4(0.90, 0.97, 1.04, 1.0)),
        ("override_color_offset_shadows", True), ("color_offset_shadows", u.Vector4(0.0018, 0.0024, 0.0032, 0.0)),
        ("override_local_exposure_shadow_contrast_scale", True), ("local_exposure_shadow_contrast_scale", 0.52),
        ("override_indirect_lighting_intensity", True), ("indirect_lighting_intensity", 1.72),
        ("override_film_slope", True), ("film_slope", 0.84),
        ("override_film_toe", True), ("film_toe", 0.36),
        ("override_film_shoulder", True), ("film_shoulder", 0.30),
        ("override_bloom_intensity", True), ("bloom_intensity", 0.16),
        ("override_bloom_threshold", True), ("bloom_threshold", 1.45),
        ("override_vignette_intensity", True), ("vignette_intensity", 0.24),
        ("override_film_grain_intensity", True), ("film_grain_intensity", 0.0),
        ("override_auto_exposure_min_brightness", True), ("auto_exposure_min_brightness", -0.55),
        ("override_auto_exposure_max_brightness", True), ("auto_exposure_max_brightness", 1.35),
        ("override_auto_exposure_bias", True), ("auto_exposure_bias", -0.38),
    ]:
        set_prop_safe(pps, k, v)
    ppv.set_editor_property("settings", pps)

    def spawn_sm(label: str, sm, loc, rot_pyr, scale, solid: bool, cast_shadow: bool, max_draw: float = 0.0, visible: bool = True, no_df_rt: bool = False):
        a = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(*loc), make_rot(rot_pyr))
        a.set_actor_label(label)
        a.set_actor_scale3d(u.Vector(*scale))
        comp = a.static_mesh_component
        comp.set_mobility(u.ComponentMobility.STATIC)
        comp.set_static_mesh(sm)
        comp.set_collision_profile_name("BlockAll" if solid else "NoCollision")
        comp.set_cast_shadow(cast_shadow)
        comp.set_visibility(visible, True)
        set_prop_safe(comp, "hidden_in_game", not visible)
        if not solid:
            set_prop_safe(comp, "can_ever_affect_navigation", False)
            set_prop_safe(comp, "generate_overlap_events", False)
        if no_df_rt:
            set_prop_safe(comp, "affect_distance_field_lighting", False)
            set_prop_safe(comp, "visible_in_ray_tracing", False)
            set_prop_safe(comp, "receives_decals", False)
        if max_draw > 0.0:
            set_prop_safe(comp, "ld_max_draw_distance", max_draw)
        return a

    # 1) Sculpted Wet Mud Terrain + Dedicated v3.2 Lock-Phase Flagstone Paving Slab!
    spawn_sm("HM_CampTerrain", kit_meshes["terrain"], (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), True, True)
    spawn_sm("HM_V6_FlagstonePaving", kit_meshes["flagstone_paving"], (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), True, True)

    # 2) Unified 9.6 m Monolithic Hedge Walls + Fine Top Fringe (ZERO outer floating walls!)
    for item in plan["hedge_actors"]:
        spawn_sm(item["label"], kit_meshes[item["mesh_key"]], item["loc"], item["rot_pyr"], item["scale"], item["solid"], True)
    for fitem in plan["fringe_actors"]:
        spawn_sm(fitem["label"], kit_meshes[fitem["mesh_key"]], fitem["loc"], fitem["rot_pyr"], fitem["scale"], False, False, max_draw=9500.0, no_df_rt=True)

    # 3) BVH Zero-Clip Vine Archways & Smooth Wall Spline Vines + Companion Ivy
    for vitem in plan["vine_actors"]:
        is_arch = ("Archway" in vitem["label"])
        spawn_sm(vitem["label"], kit_meshes[vitem["mesh_key"]], vitem["loc"], vitem["rot_pyr"], vitem["scale"], False, True, max_draw=0.0 if is_arch else 6800.0, no_df_rt=not is_arch)
    for iitem in plan["ivy_actors"]:
        spawn_sm(iitem["label"], kit_meshes[iitem["mesh_key"]], iitem["loc"], iitem["rot_pyr"], iitem["scale"], False, False, max_draw=5600.0, no_df_rt=True)

    # 4) Grounded High-Craft Gothic Ornaments, Gate Pillars, Curbs & Pilasters
    for oitem in plan["ornament_actors"]:
        mk = oitem["mesh_key"]
        hero_keys = ("gothic_pilaster_960", "gothic_gate_pillar", "rune_wall_monument", "iron_sconce_lit", "stone_plinth_4m", "stone_plinth_6m", "stone_curb_480", "stone_curb_370", "vista_parapet", "stone_obelisk_marker")
        max_d = 0.0 if mk in hero_keys else 5400.0
        no_dfrt = mk in ("pilaster_chain_pendant", "portal_stone_chain")
        spawn_sm(oitem["label"], kit_meshes[mk], oitem["loc"], oitem["rot_pyr"], oitem["scale"], oitem["solid"], oitem["cast_shadow"], max_draw=max_d, no_df_rt=no_dfrt)

    # 5) Airtight Full-Height 9.6 m Wall Colliders
    cube_sm = must_load("/Engine/BasicShapes/Cube")
    for col in plan["ring_colliders"]:
        ext = col["extent"]
        a = spawn_sm(col["label"], cube_sm, col["loc"], col["rot_pyr"], (ext[0] / 50.0, ext[1] / 50.0, ext[2] / 50.0), True, False, visible=False, no_df_rt=True)
        a.set_actor_hidden_in_game(True)

    # 6) Reused High-Craft Project Props (Braziers, Wrought Grilles, Font, Rubble, Tents, Cobwebs)
    reused = {k: must_load(p) for k, p in plan["reused_meshes"].items()}
    mesh_lookup = {**kit_meshes, **reused}
    for prop in plan["static_props"]:
        mk = prop["mesh_key"]
        sm = mesh_lookup[mk]
        max_d = 0.0 if mk in ("shrine_dais", "r8_tent_workshop", "r8_tent_quartermaster", "gate_wrought_grille", "cav_brazier_stand") else 4800.0
        a = spawn_sm(prop["label"], sm, prop["loc"], prop["rot_pyr"], prop["scale"], prop["solid"], prop["cast_shadow"], max_draw=max_d, no_df_rt=(mk in ("camp_lantern", "prop_cobweb")))
        apply_prop_material_override(a.static_mesh_component, prop.get("mat_override_profile", ""), prop_mats)

    # 7) Subtle Fake-Volumetric Lantern Mist Halos (SM_VillageLightCone + EyeAdaptationInverse MI -> 0 blown-out whites!)
    cone_sm = reused["village_light_cone"]
    for lc in plan["light_cones"]:
        a = spawn_sm(lc["label"], cone_sm, lc["loc"], (0, 0, 0), lc["scale"], False, False, max_draw=3800.0, no_df_rt=True)
        a.static_mesh_component.set_material(0, mi_mist_cone)

    # 8) Approved Live Fire VFX on T1 Exit Braziers (NS_CampfireTorchFire per ue5-lighting-workflow §3.6!)
    ns_fire = u.load_asset("/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire")
    if ns_fire:
        for fv in plan["fire_vfx"]:
            na = actors_sub.spawn_actor_from_class(u.NiagaraActor, u.Vector(*fv["loc"]), make_rot((0, 0, 0)))
            na.set_actor_label(fv["label"])
            na.set_actor_scale3d(u.Vector(*fv["scale"]))
            nc = na.niagara_component
            nc.set_asset(ns_fire)
            set_prop_safe(nc, "auto_activate", True)

    # 9) Micro-Ecology Ground Clusters (UE 5.8 GPU-scene auto-instanced, NoCollision, NoNav, NoShadow, dark calibrated!)
    for idx, it in enumerate(plan["h_ecology"]):
        mk = it["mesh_key"]
        sm = reused[mk]
        a = spawn_sm(f"HM_V6_Eco_{mk}_{idx:02d}", sm, it["loc"], it["rot_pyr"], it["scale"], False, False, max_draw=3800.0, no_df_rt=True)
        smc = a.static_mesh_component
        if "fern" in mk and mi_dark_fern:
            for si in range(smc.get_num_materials()):
                smc.set_material(si, mi_dark_fern)
        elif "debris" in mk:
            for si in range(smc.get_num_materials()):
                smc.set_material(si, prop_mats["gothic_stone"])

    # 10) Compliant Practical Lights (IES rotated -90 deg pitch per ue5-lighting-workflow §3.5, ALL CastShadows=False!)
    ies_cache = {}
    for lspec in plan["lights"]:
        ies_path = lspec.get("ies", "")
        rot = (-90.0, 0.0, 0.0) if ies_path else (0.0, 0.0, 0.0)
        lp = actors_sub.spawn_actor_from_class(u.PointLight, u.Vector(*lspec["loc"]), make_rot(rot))
        lp.set_actor_label(lspec["label"])
        plc = lp.point_light_component
        plc.set_mobility(u.ComponentMobility.MOVABLE)
        plc.set_editor_property("use_inverse_squared_falloff", False)
        plc.set_editor_property("intensity_units", u.LightUnits.UNITLESS)
        plc.set_editor_property("light_falloff_exponent", float(lspec["falloff_k"]))
        plc.set_editor_property("intensity", float(lspec["intensity"]))
        plc.set_editor_property("attenuation_radius", float(lspec["radius"]))
        set_prop_safe(plc, "source_radius", 22.0)
        set_prop_safe(plc, "soft_source_radius", 38.0)
        c = lspec["color"]
        plc.set_editor_property("light_color", u.Color(r=int(c[0]*255), g=int(c[1]*255), b=int(c[2]*255), a=255))
        plc.set_cast_shadows(False)
        set_prop_safe(plc, "cast_volumetric_shadow", False)
        set_prop_safe(plc, "volumetric_scattering_intensity", 0.0)
        set_prop_safe(plc, "specular_scale", 0.24)
        set_prop_safe(plc, "inverse_exposure_blend", 0.76)
        set_prop_safe(plc, "max_draw_distance", float(lspec["max_draw"]))
        set_prop_safe(plc, "max_distance_fade_range", 800.0)
        if ies_path:
            if ies_path not in ies_cache:
                ies_cache[ies_path] = u.load_asset(ies_path)
            if ies_cache[ies_path]:
                set_prop_safe(plc, "ies_texture", ies_cache[ies_path])
                set_prop_safe(plc, "use_ies_brightness", False)

    # 11) PlayerStart, Expanded NavMeshBoundsVolume & AHedgeMazeCampController
    ps_spec = plan["interactive_anchors"]["player_start"]
    ps = actors_sub.spawn_actor_from_class(u.PlayerStart, u.Vector(*ps_spec["loc"]), make_rot(ps_spec["rot_pyr"]))
    ps.set_actor_label("HM_PlayerStart")

    nav = actors_sub.spawn_actor_from_class(u.NavMeshBoundsVolume, u.Vector(1550.0, 0.0, 120.0), make_rot((0, 0, 0)))
    nav.set_actor_label("HM_NavMeshBounds")
    nav.set_actor_scale3d(u.Vector(68.0, 26.0, 5.0))

    ctrl_cls = u.load_class(None, "/Script/FPSGAME.HedgeMazeCampController")
    if not ctrl_cls:
        raise RuntimeError("Missing compiled C++ class /Script/FPSGAME.HedgeMazeCampController!")
    ctrl = actors_sub.spawn_actor_from_class(ctrl_cls, u.Vector(0.0, 0.0, 0.0), make_rot((0, 0, 0)))
    ctrl.set_actor_label("HM_CampController")
    ia = plan["interactive_anchors"]
    ctrl.set_editor_property("shrine_anchor_location", u.Vector(*ia["random_shrine"]["loc"]))
    ctrl.set_editor_property("shrine_face_target", u.Vector(*ia["random_shrine"]["face_target"]))
    ctrl.set_editor_property("shrine_statue_scale", 1.0)
    ctrl.set_editor_property("workbench_anchor_location", u.Vector(*ia["interactive_workbench"]["loc"]))
    ctrl.set_editor_property("workbench_anchor_rotation", make_rot(ia["interactive_workbench"]["rot_pyr"]))
    ctrl.set_editor_property("campfire_anchor_location", u.Vector(*ia["interactive_campfire"]["loc"]))
    ctrl.set_editor_property("campfire_anchor_rotation", make_rot(ia["interactive_campfire"]["rot_pyr"]))
    ctrl.set_editor_property("initial_campfire_fuel_seconds", 3600.0)

    # 12) Zombie audit & save
    all_actors = actors_sub.get_all_level_actors()
    zombie_comps = sum(
        1 for a in all_actors if a.get_actor_label() != "HM_CampController"
        for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh is None
    )
    if zombie_comps > 0:
        raise RuntimeError(f"Detected {zombie_comps} zombie StaticMeshComponents!")
    if not save_utils.save_map(world, MAP_PATH):
        raise RuntimeError(f"Failed saving map {MAP_PATH}")
    print(f"[MAP-V6] Saved {MAP_PATH} cleanly (actors={len(all_actors)}, zombie_comps=0)")
    return {"map_path": MAP_PATH, "actor_count": len(all_actors), "zombie_comps": 0}


def main():
    plan = json.loads(PLAN_V6_PATH.read_text(encoding="utf-8"))

    # 1) Import all 13 v3.2 Lock-Phase Flagstone Textures & build M_HM_V6_FlagstoneRelief!
    t_pack = {
        "height4": import_texture_v32(V32_UE_DIR / "T_HM_Flagstone_Height4_RGBA.png", "T_HM_Flagstone_Height4_RGBA", "height4")
    }
    for cap in ("Clean", "Chipped", "Moss", "Gravel"):
        t_pack[f"{cap}_BC"]  = import_texture_v32(V32_UE_DIR / f"T_HM_Flagstone_{cap}_BC.png",  f"T_HM_Flagstone_{cap}_BC",  "bc")
        t_pack[f"{cap}_N"]   = import_texture_v32(V32_UE_DIR / f"T_HM_Flagstone_{cap}_N.png",   f"T_HM_Flagstone_{cap}_N",   "normal")
        t_pack[f"{cap}_ORM"] = import_texture_v32(V32_UE_DIR / f"T_HM_Flagstone_{cap}_ORM.png", f"T_HM_Flagstone_{cap}_ORM", "orm")

    mat_flagstone_v32 = build_v32_flagstone_relief_material(t_pack)

    # 2) Isolated dark-horror MaterialInstances for reused lantern mist cone & Megaplant ferns
    mi_mist_cone = build_dark_mi_override(
        "/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageFakeVolumetricCone",
        "MI_HM_V6_LanternMistCone",
        {"ConeColor": (1.0, 0.56, 0.22, 1.0), "Tint": (1.0, 0.56, 0.22, 1.0)},
        {"Opacity": 0.14, "ConeOpacity": 0.14, "Intensity": 0.35, "FadePower": 2.4},
    )
    mi_dark_fern = build_dark_bracken_fern_material()

    # 3) Load existing calibrated V4.1 Dark Gothic Materials
    mat_ground    = must_load(f"{PKG_MAT}/M_HM_CampMudGround")
    mat_hedge     = must_load(f"{PKG_MAT}/M_HM_FlatHedgeCore")
    mat_fringe    = must_load(f"{PKG_MAT}/M_HM_HedgeSprigFringe")
    mat_ivy       = must_load(f"{PKG_MAT}/M_HM_DarkIvySprig")
    mat_vine      = must_load(f"{PKG_MAT}/M_HM_GnarledVineBark")
    mat_gstone    = must_load(f"{PKG_MAT}/M_HM_GothicRuneStone")
    mat_iron      = must_load(f"{PKG_MAT}/M_HM_RustedWroughtIron")
    mat_glass_lit = must_load(f"{PKG_MAT}/M_HM_LanternGlass_Lit")
    mat_glass_off = must_load(f"{PKG_MAT}/M_HM_LanternGlass_Dead")
    mat_dais      = must_load(f"{PKG_MAT}/M_HM_ShrineDaisStone")

    prop_mats = {
        "tent_canvas_ws": must_load(f"{PKG_MAT}/M_HM_TentCanvas_Workshop"),
        "tent_canvas_qm": must_load(f"{PKG_MAT}/M_HM_TentCanvas_Quartermaster"),
        "tent_timber":    must_load(f"{PKG_MAT}/M_HM_TentTimber"),
        "tent_rope":      must_load(f"{PKG_MAT}/M_HM_TentRope"),
        "tent_leather":   must_load(f"{PKG_MAT}/M_HM_TentLeather"),
        "bedroll_cloth":  must_load(f"{PKG_MAT}/M_HM_BedrollCloth"),
        "mossy_boulder":  must_load(f"{PKG_MAT}/M_HM_MossyBoulder"),
        "gothic_stone":   mat_gstone,
        "rusted_iron":    mat_iron,
    }

    # 4) Import all V6 meshes into clean /Game/Dungeons/HedgeMaze/MeshesV6/
    ki = plan["kit_meshes"]
    kit_meshes = {
        "terrain":          import_fbx_mesh(ki["terrain"]["fbx"],          "SM_HM_CampTerrain",        mat_ground,        True,  "complex"),
        "flagstone_paving": import_fbx_mesh(ki["flagstone_paving"]["fbx"], "SM_HM_V6_FlagstonePaving", mat_flagstone_v32, True,  "complex"),
    }
    for wk in ("wall_courtyard", "wall_portal_wing", "wall_corridor_9m", "wall_t1_side_780", "wall_t1_endwing",
               "wall_vista_back", "wall_vista_cheek", "wall_vista_lintel", "wall_stub_side", "wall_stub_end"):
        kit_meshes[wk] = import_fbx_mesh(ki[wk]["fbx"], ki[wk]["name"], mat_hedge, True, "simple_box")
        fk = f"{wk}_fringe"
        kit_meshes[fk] = import_fbx_mesh(ki[fk]["fbx"], ki[fk]["name"], mat_fringe, False, "none")

    for vk in ("vine_archway_v6", "vine_sweep_l", "vine_sweep_r", "vine_top_drape"):
        kit_meshes[vk] = import_fbx_mesh(ki[vk]["fbx"], ki[vk]["name"], mat_vine, True, "none")
        ik = f"{vk}_ivy"
        kit_meshes[ik] = import_fbx_mesh(ki[ik]["fbx"], ki[ik]["name"], mat_ivy, False, "none")

    for ok, mat_arg, nan, col in [
        ("gothic_gate_pillar",     mat_gstone, True, "simple_box"),
        ("gothic_pilaster_960",    mat_gstone, True, "simple_box"),
        ("rune_wall_monument",     mat_gstone, True, "simple_box"),
        ("iron_sconce_dead",       [mat_iron, mat_glass_off], True, "none"),
        ("iron_sconce_lit",        [mat_iron, mat_glass_lit], True, "none"),
        ("pilaster_chain_pendant", mat_iron,   True, "none"),
        ("portal_stone_chain",     mat_iron,   True, "none"),
        ("stone_plinth_4m",        mat_gstone, True, "simple_box"),
        ("stone_plinth_6m",        mat_gstone, True, "simple_box"),
        ("stone_curb_480",         mat_gstone, True, "simple_box"),
        ("stone_curb_370",         mat_gstone, True, "simple_box"),
        ("gothic_stone_bench",     mat_gstone, True, "simple_box"),
        ("stone_urn_pedestal",     mat_gstone, True, "simple_box"),
        ("stone_obelisk_marker",   mat_gstone, True, "simple_box"),
        ("vista_parapet",          mat_gstone, True, "simple_box"),
        ("arched_iron_grille",     mat_iron,   True, "simple_box"),
        ("root_buttress",          mat_vine,   True, "none"),
        ("shrine_dais",            mat_dais,   True, "complex"),
    ]:
        kit_meshes[ok] = import_fbx_mesh(ki[ok]["fbx"], ki[ok]["name"], mat_arg, nan, col)

    map_res = assemble_v6_map(plan, kit_meshes, prop_mats, mi_mist_cone, mi_dark_fern)
    receipt = {
        "feature": "HedgeMazeCampAndT1",
        "batch": "20261213-CampAndT1_V6",
        "version": "V6_Monolithic960_BVHZeroClip_V32Relief",
        "map_result": map_res,
        "room_standard_json": str(SRC_ROOT / "hedgemaze-room-standard.json"),
        "v32_flagstone_mat": mat_flagstone_v32.get_path_name(),
        "kit_meshes": {k: v.get_path_name() for k, v in kit_meshes.items()},
        "stats": plan["stats"],
        "status": "PASS",
    }
    rp = RECEIPT_DIR / "ue_import_and_map_v6_receipt.json"
    rp.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V6] HedgeMaze V6 Monolithic + v3.2 Relief UE import & assembly PASS -> {rp}")


if __name__ == "__main__":
    main()
