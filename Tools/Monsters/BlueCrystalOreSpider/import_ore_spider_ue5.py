"""Headless UE 5.8 Importer for Blue Crystal Ore Spider (/Game/Monsters/MineZombies/BlueCrystalOreSpider/).

Imports & wires into /Game/Monsters/MineZombies/BlueCrystalOreSpider/ (covered by existing DefaultGame.ini Cook!):
  - 6x 1K PBR Textures (Boot BC/N/ORM + FleshCrystalSeam BC/N/ORM; reuses MineZombies & QuarryCavern 4K maps with +0 MB!)
  - 9x SkeletalMesh-compatible Materials:
      * M_BlueCrystalSpider_Crystal   (Port of AAA M_DungeonEvent_CrystalVein IOR=1.544 2-layer parallax quartz HLSL w/ SkeletalMesh + StaticMesh + ISM usage!)
      * M_BlueCrystalSpider_HostRock  (Dark wet cavern basalt reusing QuarryCavern T_cavern_rock_raw_{B,N,ORM})
      * M_BlueCrystalSpider_Boot      (Weathered muddy leather miner work boot)
      * M_BlueCrystalSpider_Seam      (Dark bruised necrotic sinew + delicate blue crystal filaments)
      * M_BlueCrystalSpider_Eye       (Cold-blue eerie emissive eyes)
      * M_BlueCrystalSpider_Helmet    (Battered dark iron reusing MineZombies T_MineProp_Helmet_{BC,N,ORM})
      * Reused directly: /Game/Monsters/MineZombies/Materials/M_MinerZombie_{Body,Head,Hand}
      * M_BlueCrystalSpider_Shockwave (Translucent sapphire-crystal ground shockwave ring for Slam & Shard impact)
  - SK_BlueCrystalOreSpider (50-bone SkeletalMesh, explicit LOD0/LOD1/LOD2, REPLACE VertexColors, PhysicsAsset)
  - SM_BlueCrystalSpider_Shard & SM_BlueCrystalSpider_Debris (StaticMeshes with REPLACE VertexColors & sapphire shader)
  - 8x 60fps AnimSequences (Idle, Walk, Throw, Slam, Hit, Stagger, DeathSlam, DeathShatter)
  - 3x 48kHz/24-bit Crystal SFX SoundWaves (Rip, Impact, DeathShatter)

Run (headless, zero interactive UI):
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "D:/FPS3D/FPSGAME/FPSGAME.uproject" ^
    -run=pythonscript -script="D:/FPS3D/FPSGAME/Tools/Monsters/BlueCrystalOreSpider/import_ore_spider_ue5.py" ^
    -unattended -nop4 -nosplash -nosound -NoLiveCoding -NoAssetRegistryCacheWrite
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import unreal as u

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalOreSpider")
TEX_DIR   = SRC / "Textures"
CHAR_DIR  = SRC / "Exports" / "Character"
PROP_DIR  = SRC / "Exports" / "Props"
ANIM_DIR  = SRC / "Exports" / "Animations"
AUDIO_DIR = SRC / "Audio" / "Master48k"

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BlueCrystalOreSpider\V1_20261207")
PROD_DIR.mkdir(parents=True, exist_ok=True)

DEST = "/Game/Monsters/MineZombies/BlueCrystalOreSpider"

# Ensure classic FBX importer path (same proven convention as SupportBeamBrute / HeavyTacticalSet)
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
LIB   = u.MaterialEditingLibrary
EAL   = u.EditorAssetLibrary

receipt = {
    "feature": "BlueCrystalOreSpider_V1_20261207",
    "package_root": DEST,
    "textures": {},
    "materials": {},
    "skeletal_mesh": {},
    "static_meshes": {},
    "animations": {},
    "audio": {},
    "runtime_tested": False,
    "timestamp": time.time(),
}


def must_load(path: str):
    obj = u.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Required UE asset missing: {path}")
    return obj


def save_asset(asset, retries: int = 6):
    for i in range(retries):
        if EAL.save_loaded_asset(asset, only_if_is_dirty=False):
            return
        if i + 1 < retries:
            time.sleep(1.5)
    raise RuntimeError(f"Failed saving asset: {asset.get_path_name()}")


def node(mat, kind, x=0, y=0, **props):
    n = LIB.create_material_expression(mat, kind, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def wire(a, b, pin=None, output=""):
    names = [str(n) for n in LIB.get_material_expression_input_names(b)]
    if pin is None:
        pin = names[0]
    if pin not in names:
        pin = next((n for n in names if n.replace(" ", "") == pin.replace(" ", "")), pin)
    if not LIB.connect_material_expressions(a, output, b, pin):
        raise RuntimeError(f"Failed wiring {output} -> {pin} (available: {names})")


def prop(n, mp, output=""):
    if not LIB.connect_material_property(n, output, mp):
        raise RuntimeError(f"Failed connecting material property {mp}")


def make_or_reset_mat(name: str, is_skeletal: bool = True, is_ism: bool = False, two_sided: bool = False):
    pkg_dir = f"{DEST}/Materials"
    EAL.make_directory(pkg_dir)
    pkg = f"{pkg_dir}/{name}"
    if EAL.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        LIB.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, pkg_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed creating material {pkg}")
    mat.set_editor_property("two_sided", two_sided)
    if is_skeletal:
        mat.set_editor_property("used_with_skeletal_mesh", True)
    if is_ism:
        mat.set_editor_property("used_with_instanced_static_meshes", True)
    return mat


def import_texture(src_file: Path, name: str, is_srgb: bool, is_normal: bool, max_size: int = 1024):
    dest_dir = f"{DEST}/Textures"
    EAL.make_directory(dest_dir)
    pkg = f"{dest_dir}/{name}"
    t = u.AssetImportTask()
    t.filename = str(src_file)
    t.destination_name = name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    TOOLS.import_asset_tasks([t])
    tex = u.load_asset(pkg)
    if not isinstance(tex, u.Texture2D):
        raise RuntimeError(f"Texture import failed: {name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", max_size)
    if is_normal:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    elif not is_srgb:
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
    save_asset(tex)
    receipt["textures"][name] = tex.get_path_name()
    return tex


# ---------------------------------------------------------------------------
# V7 Dual-Layer Optical Fractured Raw Sapphire Shader (MSM_CLEAR_COAT + 4K Cycles Bake, SM6)
# - UV0 (4K Unique Baked Atlas):
#     * SculptN:  4K DirectX -Y Tangent Normal baked from ~200k-tri Voxel-Remeshed Fractured High-Poly Sculpt
#     * BakeMask: 4K R=Real Sculpted Curvature (chipped edges), G=Real Cavity+Cleavage Steps, B=Real Cycles 3D Optical Thickness
#     * WorldAO:  2K R=Full-Scene Raytraced Rock+Hand AO, G=Millimeter BVH RockProximity, B=Per-Crystal Seed
# - UV1 (World-Scale Planar Detail UV):
#     * 4-Slice Snell IOR=1.544 Refracted Internal Milky-Cyan Fracture Webs (locked tightly to real 3D fracture steps!)
#     * Micro-mineral grain, angular scrapes & exact 1:1 4K T_cavern_dark_cliff_{B,N} rock encrustation
# - Dual-Lobe MSM_CLEAR_COAT:
#     * Bottom layer: Deep moody dark sapphire core + cloudy ice-cyan fractures + dusty matte rock/cavities (Rough 0.46..0.90)
#     * Top ClearCoat: Razor-crisp wet mineral specular glint ONLY on clean chipped sapphire sub-facets (0.0 on dust/rock/cavities!)
# ---------------------------------------------------------------------------
SPIDER_CRYSTAL_HLSL = r'''
struct FSpCry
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

FSpCry C;
float3 N0  = normalize(N_ws + float3(0.0, 0.0, 1e-4));
float3 V   = normalize(Cam - P);
float3 wpM = P * 0.01;

// Tangent basis for UV1 parallax & world-scale rock detail
float3 upRef = (abs(N0.z) < 0.90) ? float3(0.0, 0.0, 1.0) : float3(1.0, 0.0, 0.0);
float3 T_ws  = normalize(cross(upRef, N0));
float3 B_ws  = normalize(cross(N0, T_ws));

float3 nSculptTS    = float3(0.0, 0.0, 1.0);
float3 nMicroTS     = float3(0.0, 0.0, 1.0);
float3 cliffNrmPert = float3(0.0, 0.0, 0.0);
float3 cliffColRaw  = float3(0.040, 0.043, 0.047);

float  curv         = saturate(VC.g);
float  cavStep      = 0.18;
float  thickness    = 0.65;
float  worldAO      = 0.85;
float  rockProx     = saturate(1.0 - VC.a);
float  spireSeed    = saturate(VC.b);

float  veinSurf     = 0.0;
float  veinMid      = 0.0;
float  veinDeep     = 0.0;
float  cloudSurf    = 0.0;
float  cloudMid     = 0.0;
float  cloudDeep    = 0.0;
float  facetSub     = 0.50;
float  sparkleIn    = 0.0;
float  scratchN     = 0.0;
float  grimeN       = 0.25;
float  edgeChipN    = 0.50;

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    // 1) Sample 4K Unique Cycles-Baked Maps at UV0!
    nSculptTS = UnpackNormalMap(Texture2DSampleGrad(SculptN, SculptNSampler, UV0, ddx(UV0), ddy(UV0)));
    float3 bm = Texture2DSampleGrad(BakeMask, BakeMaskSampler, UV0, ddx(UV0), ddy(UV0)).rgb;
    float3 wa = Texture2DSampleGrad(WorldAO,  WorldAOSampler,  UV0, ddx(UV0), ddy(UV0)).rgb;

    curv      = saturate(bm.r);
    cavStep   = saturate(bm.g);
    thickness = saturate(bm.b);
    worldAO   = clamp(wa.r, 0.08, 1.0);
    rockProx  = saturate(wa.g);
    spireSeed = saturate(wa.b);

    // 2) World-Space Sculpted Normal for True Snell Refraction (IOR = 1.544) along UV1!
    float3 N_scWS = normalize(TransformTangentVectorToWorld(Parameters.TangentToWorld, nSculptTS));
    float3 R_in   = refract(-V, N_scWS, 1.0 / 1.544);
    if (dot(R_in, R_in) < 1e-4) { R_in = -V; }
    R_in = normalize(R_in);

    float3 uR2 = (abs(N_scWS.z) < 0.90) ? float3(0.0, 0.0, 1.0) : float3(1.0, 0.0, 0.0);
    float3 T2  = normalize(cross(uR2, N_scWS));
    float3 B2  = normalize(cross(N_scWS, T2));
    float2 parDir = float2(dot(R_in, T2), dot(R_in, B2));

    // 4-Slice Snell-Refracted Volumetric Interior March along UV1
    float2 u0 = UV1;
    float2 u1 = UV1 + parDir * 0.060 + float2(spireSeed * 0.19,  spireSeed * 0.31);
    float2 u2 = UV1 + parDir * 0.135 + float2(spireSeed * 0.37, -spireSeed * 0.23);
    float2 u3 = UV1 + parDir * 0.235 + float2(-spireSeed * 0.21, spireSeed * 0.43);

    float2 uW1 = UV1 * 1.15 + float2(spireSeed * 0.63, spireSeed * 0.41);
    float2 uW2 = float2(UV1.y * 0.72 - UV1.x * 0.48, UV1.x * 0.72 + UV1.y * 0.48) + float2(spireSeed * 0.31, -spireSeed * 0.53);
    float2 uRk = UV1 * 0.54 + float2(spireSeed * 0.47, spireSeed * 0.83);

    nMicroTS   = UnpackNormalMap(Texture2DSampleGrad(CryNrm, CryNrmSampler, u0, ddx(u0), ddy(u0)));
    float3 nIn = UnpackNormalMap(Texture2DSampleGrad(CryNrm, CryNrmSampler, u1, ddx(u1), ddy(u1)));

    float3 f0 = Texture2DSampleGrad(CryFrac, CryFracSampler, u0, ddx(u0), ddy(u0)).rgb;
    float3 f1 = Texture2DSampleGrad(CryFrac, CryFracSampler, u1, ddx(u1), ddy(u1)).rgb;
    float3 f2 = Texture2DSampleGrad(CryFrac, CryFracSampler, u2, ddx(u2), ddy(u2)).rgb;
    float3 f3 = Texture2DSampleGrad(CryFrac, CryFracSampler, u3, ddx(u3), ddy(u3)).rgb;

    float3 w1 = Texture2DSampleGrad(CryWear, CryWearSampler, uW1, ddx(uW1), ddy(uW1)).rgb;
    float3 w2 = Texture2DSampleGrad(CryWear, CryWearSampler, uW2, ddx(uW2), ddy(uW2)).rgb;

    scratchN  = saturate(max(w1.r, w2.r * 0.72));
    grimeN    = saturate(w1.g * 0.65 + w2.g * 0.50);
    edgeChipN = saturate(w1.b * 0.65 + w2.b * 0.35);

    cliffColRaw = Texture2DSampleGrad(CliffBC, CliffBCSampler, uRk, ddx(uRk), ddy(uRk)).rgb;
    float3 nRk  = UnpackNormalMap(Texture2DSampleGrad(CliffNrm, CliffNrmSampler, uRk, ddx(uRk), ddy(uRk)));
    cliffNrmPert = T_ws * nRk.x + B_ws * nRk.y;

    veinSurf  = f0.r;
    veinMid   = f1.r;
    veinDeep  = f2.r * 0.65 + f3.r * 0.45;
    cloudSurf = f0.g;
    cloudMid  = f1.g;
    cloudDeep = saturate(f2.g * 0.58 + f3.g * 0.42);
    facetSub  = lerp(f0.b, f1.b, 0.50);

    float3 N_int   = normalize(N_scWS + (T2 * nIn.x + B2 * nIn.y) * 0.85);
    float tirGlint = pow(saturate(abs(dot(R_in, N_int))), 11.0);
    float flecks   = saturate((f1.b - 0.72) * 4.2) * tirGlint;
    sparkleIn      = saturate(flecks * 0.55 + veinMid * tirGlint * 0.78 + veinDeep * tirGlint * 0.48);
}
#endif

// 3) Tight Organic Rock-to-Crystal Collar (3-6 cm around rock exit seam -> preserves full bold Concept-Art sapphire volume!)
float wNoise1  = C.Noise3(wpM * 10.5 + float3(3.1, 7.4, 2.2));
float wNoise2  = C.Noise3(wpM * 26.0 + float3(9.2, 1.7, 5.8));
float orgBreak = (grimeN - 0.46) * 0.24 + (wNoise1 - 0.5) * 0.22 + (wNoise2 - 0.5) * 0.10;

float rockCrust   = smoothstep(0.70, 0.93, rockProx + orgBreak * 0.48) * saturate(RootFrostAmt);
float mineralSeam = saturate(smoothstep(0.48, 0.80, rockProx + orgBreak * 0.46) * (1.0 - rockCrust * 0.78) * (0.46 + 0.54 * grimeN));
float dustHaze    = saturate(smoothstep(0.45, 0.95, rockProx) * 0.42 + cavStep * 0.34 + saturate(0.68 - worldAO) * 0.65 + grimeN * 0.22);

// 4) Combine 4K Sculpted MikkTSpace Normal + Subtle Engraved Micro-Grain + Exact 4K Cliff Rock Normal!
float scratchMask = saturate(smoothstep(0.24, 0.84, scratchN) * (1.0 - rockCrust * 0.90));
float microAmp    = lerp(0.32, 0.56, scratchMask);
float3 nCryTS     = normalize(float3(nSculptTS.xy * 1.15 + nMicroTS.xy * microAmp, max(0.25, nSculptTS.z)));
#if PIXELSHADER && !RAYHITGROUPSHADER
float3 N_cry      = normalize(TransformTangentVectorToWorld(Parameters.TangentToWorld, nCryTS));
#else
float3 N_cry      = N0;
#endif
float3 N_rock     = normalize(N0 + cliffNrmPert * 1.18);
float3 N_fine     = normalize(lerp(N_cry, N_rock, saturate(rockCrust * 0.94 + mineralSeam * 0.34)));

float NdotV    = saturate(dot(N_fine, V));
float fresnel  = pow(1.0 - NdotV, 2.8);
float rimSharp = pow(1.0 - NdotV, 4.2);

// 5) Concept-Art 4-Layer Raw Sapphire Coloring Driven by 4K Real 3D Thickness + Curvature + Cavity!
//    - Thickness = 0.0 on razor-thin chipped blades/tips -> cool translucent icy steel-sapphire!
//    - Thickness = 1.0 in thick solid boulder heart      -> deep abyssal smoky midnight indigo!
float thinness = saturate((1.0 - thickness) * 1.25 + curv * 0.32 + fresnel * 0.30) * (1.0 - rockCrust * 0.96);
float optDepth = lerp(1.62, 0.38, thinness);

float3 absorb    = exp(-float3(2.45, 1.32, 0.42) * optDepth);
float clarityVar = lerp(0.78, 1.25, spireSeed);
float3 deepVol   = lerp(CoreDeepColor.rgb, BodyMidColor.rgb, saturate(0.18 + 0.82 * absorb.b));
deepVol         *= lerp(0.70, 1.22, facetSub) * clarityVar;

// Signature Concept-Art Detail: Luminous Milky Icy-Cyan Internal Fracture Webs along real 3D fracture steps & chipped shoulders!
float crackFocus  = saturate(0.28 + cavStep * 1.40 + curv * 0.60 + thinness * 0.32);
float3 iceCyanCol = float3(0.210, 0.435, 0.680);
float3 layerDeep  = TipTransColor.rgb * (0.48 * pow(cloudDeep, 1.30) + 0.85 * veinDeep) * absorb;
float3 layerMid   = lerp(TipTransColor.rgb, iceCyanCol, 0.60) * (0.44 * pow(cloudMid, 1.45) + 1.18 * veinMid) * crackFocus;
float3 layerTop   = lerp(iceCyanCol, RimSpecTint.rgb, 0.45) * (0.30 * pow(cloudSurf, 1.65) + 0.70 * veinSurf) * crackFocus;

float3 gemCol = deepVol + (layerDeep * 0.56 + layerMid * 0.88 + layerTop * 0.50) * (1.0 - rockCrust * 0.96) * (1.0 - dustHaze * 0.24);
// Restrained backlit/edge thin-blade translucency lift (keeps body deep moody royal sapphire, NOT pale baby-blue!)
gemCol = lerp(gemCol, lerp(TipTransColor.rgb, iceCyanCol, 0.22) * 1.05, thinness * 0.19 * (1.0 - dustHaze * 0.45));
gemCol += RimSpecTint.rgb * (sparkleIn * 0.30) * (1.0 - rockCrust) * (1.0 - dustHaze * 0.48);

// Localized milky-quartz fault frost sitting directly inside real sculpted cleavage step ledges!
float stepFrost = saturate(smoothstep(0.24, 0.74, cavStep) * (0.45 + 0.55 * cloudSurf) * (1.0 - rockCrust * 0.92));
gemCol = lerp(gemCol, lerp(iceCyanCol, float3(0.28, 0.44, 0.62), 0.40), stepFrost * 0.44);

// Grounded cave-mineral desaturation pass (deep moody ancient sapphire matching Concept Art!)
float gemLuma = dot(gemCol, float3(0.299, 0.587, 0.114));
gemCol = lerp(gemCol, float3(gemLuma * 0.84, gemLuma * 0.93, gemLuma * 1.12), 0.16 + dustHaze * 0.22);

// Real 4K Sculpted Chipped Ridges (4K High-Poly Curvature broken by mineral chip noise — ZERO straight CAD stripes!)
float chippedEdge = saturate(smoothstep(0.18, 0.76, curv) * (0.42 + 0.68 * edgeChipN) * (1.0 - rockCrust * 0.90));
float3 chipCol    = lerp(float3(0.115, 0.175, 0.275), RimSpecTint.rgb * 0.86, 0.36 + 0.48 * fresnel);
gemCol = lerp(gemCol, chipCol, chippedEdge * 0.52);

// Sparse angular surface stone scrapes
float3 scratchCol = lerp(float3(0.085, 0.115, 0.160), float3(0.180, 0.230, 0.305), saturate(0.30 + 0.50 * scratchN));
gemCol = lerp(gemCol, scratchCol, scratchMask * 0.48);

// Damp charcoal cave soot settled strictly in deep rock crevices & clutching-hand contact shadows
float3 mineDustCol = float3(0.026, 0.030, 0.036);
float grimeApply   = saturate(dustHaze * 0.46 + saturate(0.55 - worldAO) * 0.68);
gemCol = lerp(gemCol, mineDustCol, grimeApply * 0.48);

// Cloudy pale-slate mineral fusion collar right above emerging rock crust
float3 seamCol = lerp(float3(0.038, 0.046, 0.060), float3(0.072, 0.095, 0.130), cloudSurf * 0.5 + grimeN * 0.5);
gemCol = lerp(gemCol, seamCol, mineralSeam * 0.70);

// Exact 1:1 color-matched 4K QuarryCavern dark cliff rock encrustation (identical transform to HostRock!)
float cliffLuma    = dot(cliffColRaw, float3(0.299, 0.587, 0.114));
float3 hostRockCol = lerp(cliffColRaw, float3(cliffLuma, cliffLuma, cliffLuma), 0.58) * float3(0.46, 0.48, 0.52);
hostRockCol        = lerp(hostRockCol, float3(0.105, 0.112, 0.122), curv * 0.32);
gemCol = lerp(gemCol, hostRockCol, rockCrust * 0.97);

// Apply 2K Full-Scene Raytraced AO (crisp real shadows under clutching miner hands & rock overhangs, without crushing open crowns!)
float outAO = clamp(lerp(0.20, 1.0, worldAO) * (1.0 - cavStep * 0.18 - scratchMask * 0.14), 0.12, 1.0);
gemCol *= lerp(0.30, 1.06, outAO);

// 6) Restrained Internal Optical Luminance ONLY inside thin backlit blades & deep milky-cyan cleavage faults!
float lumMask = saturate((1.0 - rockCrust) * (1.0 - grimeApply * 0.70) * lerp(0.26, 1.0, outAO));
float innerGlow = (
    0.26 * thinness * (0.40 + 0.60 * rimSharp)
    + 0.90 * veinMid * crackFocus
    + 0.45 * sparkleIn
    + 0.38 * stepFrost
);
float3 outEmissive = lerp(InnerGlowColor.rgb, iceCyanCol, saturate(veinMid * 0.58 + stepFrost * 0.48))
                   * innerGlow * lumMask * EmissiveStrength * lerp(0.86, 1.14, spireSeed);

// 6B) Optional Eerie Bioluminescent Cavern Crystal Glow (default EerieGlowStrength=0 -> zero change on OreSpider!)
//     Preserves deep sculpted royal-sapphire crystal facets while making internal fracture veins, thin translucent
//     blades, and grazing Fresnel silhouettes radiate a haunted royal-cobalt/electric-blue luminescence (NO flat neon!).
if (EerieGlowStrength > 0.001)
{
    float ePhase = TimeVal * EeriePulseSpeed + dot(P.xyz, float3(0.0042, -0.0037, 0.0051)) + spireSeed * 6.283;
    float ePulse = 0.86 + 0.14 * sin(ePhase) + 0.05 * sin(ePhase * 2.13 + 1.4);
    float facetDepth = lerp(0.55, 1.25, facetSub);
    float eThin  = pow(saturate(thinness), 1.65) * (1.0 - rockCrust * 1.15);
    float eHeart = (0.07 + 0.42 * eThin) * (1.0 - rockCrust * 1.15) * (1.0 - grimeApply * 0.65) * facetDepth;
    float eRim   = pow(saturate(1.0 - NdotV), 3.0) * (0.45 + 0.55 * thinness) * (1.0 - rockCrust * 1.15);
    float eVein  = saturate(pow(saturate(veinMid), 1.25) * 1.35 + stepFrost * 0.80 + sparkleIn * 0.70 + curv * 0.35) * (1.0 - rockCrust * 1.05);
    float3 eerieCol = EerieCoreColor.rgb * (eHeart + eVein * 0.95)
                    + EerieRimColor.rgb  * (eRim * 1.15 + eVein * 0.48 + eThin * 0.28);
    outEmissive += eerieCol * lumMask * EerieGlowStrength * ePulse * lerp(0.84, 1.18, spireSeed);
}

// 7) Silky-Frost Dual-Lobe MSM_CLEAR_COAT (eliminates harsh white mirror glare -> authentic cold raw-sapphire sheen!)
float baseRough = BaseRoughness + cloudSurf * 0.18 + (1.0 - facetSub) * 0.08;
baseRough = lerp(baseRough, 0.78, saturate(chippedEdge * 0.68 + cavStep * 0.52));
baseRough = lerp(baseRough, 0.84, saturate(grimeApply * 0.65 + scratchMask * 0.75));
baseRough = lerp(baseRough, 0.82, mineralSeam * 0.75);
float outRough = lerp(baseRough, 0.90, rockCrust);

float coatMask  = saturate(1.0 - rockCrust * 1.40 - mineralSeam * 0.85 - scratchMask * 0.80 - chippedEdge * 0.65 - grimeApply * 0.60 - cavStep * 0.45);
float outCoat   = coatMask * 0.50;
float outCoatR  = clamp(0.21 + cloudSurf * 0.14 + grimeN * 0.12 + (1.0 - facetSub) * 0.06, 0.19, 0.40);
float outSpec   = lerp(0.40, 0.32, saturate(rockCrust + grimeApply * 0.60 + scratchMask * 0.50));

OutNormalWS   = N_fine;
OutRough      = clamp(outRough, 0.34, 0.96);
OutEmissive   = outEmissive;
OutAO         = outAO;
OutSpecular   = outSpec;
OutClearCoat  = outCoat;
OutClearCoatR = outCoatR;
return saturate(gemCol);
'''


def build_crystal_material(t_cry_frac, t_cry_n, t_cry_wear, t_sculpt_n, t_bake_mask, t_world_ao):
    mat = make_or_reset_mat("M_BlueCrystalSpider_Crystal", is_skeletal=True, is_ism=True, two_sided=False)
    mat.set_editor_property("tangent_space_normal", False)
    # V7: UE 5.8 MSM_CLEAR_COAT Dual-Lobe Optical Sapphire via MaterialAttributes (crisp wet crystal facets over weathered smoky core!)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)

    e_uv0 = node(mat, u.MaterialExpressionTextureCoordinate, -980, -540, coordinate_index=0)
    e_uv1 = node(mat, u.MaterialExpressionTextureCoordinate, -980, -450, coordinate_index=1)
    e_pos = node(mat, u.MaterialExpressionWorldPosition, -980, -350)
    e_pos.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    e_cam = node(mat, u.MaterialExpressionCameraPositionWS, -980, -250)
    e_nrm = node(mat, u.MaterialExpressionVertexNormalWS, -980, -150)
    e_vc  = node(mat, u.MaterialExpressionVertexColor, -980, -40)
    e_vca = node(mat, u.MaterialExpressionAppendVector, -760, -40)
    wire(e_vc, e_vca, "A", "")
    wire(e_vc, e_vca, "B", "A")

    # Concept-art calibrated DEEP MOODY ROYAL SAPPHIRE BODY + ICY-CYAN FRACTURE FAULTS palette
    vec_params = [
        ("CoreDeepColor",  (0.0014, 0.0038, 0.0175),  80),
        ("BodyMidColor",   (0.0075, 0.0210, 0.0820), 210),
        ("TipTransColor",  (0.032,  0.078,  0.205),  340),
        ("RimSpecTint",    (0.220,  0.365,  0.540),  470),
        ("InnerGlowColor", (0.024,  0.078,  0.200),  600),
        ("EerieCoreColor", (0.030,  0.240,  0.980),  660),
        ("EerieRimColor",  (0.140,  0.720,  1.000),  720),
    ]
    vec_nodes = {}
    for pname, rgb, py in vec_params:
        vp = node(mat, u.MaterialExpressionVectorParameter, -980, py)
        vp.set_editor_property("parameter_name", pname)
        vp.set_editor_property("default_value", u.LinearColor(rgb[0], rgb[1], rgb[2], 1.0))
        vec_nodes[pname] = vp

    scl_nodes = {}
    for pname, val, py in [
        ("EmissiveStrength",  0.115, 790),
        ("BaseRoughness",     0.42,  850),
        ("RootFrostAmt",      0.98,  910),
        ("EerieGlowStrength", 0.0,   970),
        ("EeriePulseSpeed",   1.25, 1030),
    ]:
        sp = node(mat, u.MaterialExpressionScalarParameter, -980, py)
        sp.set_editor_property("parameter_name", pname)
        sp.set_editor_property("default_value", float(val))
        scl_nodes[pname] = sp

    e_time = node(mat, u.MaterialExpressionTime, -980, -620)

    # Parameterized 4K Cycles-Baked Maps (swappable in MI_BlueCrystalSpider_CrystalShard / CrystalDebris!)
    tp_sculpt = node(mat, u.MaterialExpressionTextureObjectParameter, -980, 980)
    tp_sculpt.set_editor_property("parameter_name", "SculptN")
    tp_sculpt.set_editor_property("texture", t_sculpt_n)
    tp_sculpt.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    tp_bmask = node(mat, u.MaterialExpressionTextureObjectParameter, -980, 1100)
    tp_bmask.set_editor_property("parameter_name", "BakeMask")
    tp_bmask.set_editor_property("texture", t_bake_mask)
    tp_bmask.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    tp_wao = node(mat, u.MaterialExpressionTextureObjectParameter, -980, 1220)
    tp_wao.set_editor_property("parameter_name", "WorldAO")
    tp_wao.set_editor_property("texture", t_world_ao)
    tp_wao.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    t_nrm = node(mat, u.MaterialExpressionTextureObject, -980, 1340)
    t_nrm.set_editor_property("texture", t_cry_n)
    t_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    t_frc = node(mat, u.MaterialExpressionTextureObject, -980, 1460)
    t_frc.set_editor_property("texture", t_cry_frac)
    t_frc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    t_wear = node(mat, u.MaterialExpressionTextureObject, -980, 1580)
    t_wear.set_editor_property("texture", t_cry_wear)
    t_wear.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)

    t_cliff_b = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_B")
    t_cliff_n = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_N")

    to_cliff_b = node(mat, u.MaterialExpressionTextureObject, -980, 1700)
    to_cliff_b.set_editor_property("texture", t_cliff_b)
    to_cliff_b.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    to_cliff_n = node(mat, u.MaterialExpressionTextureObject, -980, 1820)
    to_cliff_n.set_editor_property("texture", t_cliff_n)
    to_cliff_n.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    cust = node(mat, u.MaterialExpressionCustom, -320, 80)
    cust.set_editor_property("desc", "BlueCrystalSpider_SculptedSapphireV7")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", SPIDER_CRYSTAL_HLSL)

    in_names = (
        "UV0", "UV1", "P", "Cam", "N_ws", "VC", "TimeVal",
        "CoreDeepColor", "BodyMidColor", "TipTransColor", "RimSpecTint", "InnerGlowColor",
        "EerieCoreColor", "EerieRimColor",
        "EmissiveStrength", "BaseRoughness", "RootFrostAmt", "EerieGlowStrength", "EeriePulseSpeed",
        "SculptN", "BakeMask", "WorldAO",
        "CryNrm", "CryFrac", "CryWear", "CliffBC", "CliffNrm",
    )
    inputs = []
    for nm in in_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        inputs.append(ci)
    cust.set_editor_property("inputs", inputs)

    outs = []
    for onm, otype in [
        ("OutNormalWS",   u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",      u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutEmissive",   u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutAO",         u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpecular",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutClearCoat",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutClearCoatR", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    wire(e_uv0, cust, "UV0")
    wire(e_uv1, cust, "UV1")
    wire(e_pos, cust, "P")
    wire(e_cam, cust, "Cam")
    wire(e_nrm, cust, "N_ws")
    wire(e_vca, cust, "VC")
    wire(e_time, cust, "TimeVal")
    for pname, n in vec_nodes.items():
        wire(n, cust, pname)
    for pname, n in scl_nodes.items():
        wire(n, cust, pname)
    wire(tp_sculpt,  cust, "SculptN")
    wire(tp_bmask,   cust, "BakeMask")
    wire(tp_wao,     cust, "WorldAO")
    wire(t_nrm,      cust, "CryNrm")
    wire(t_frc,      cust, "CryFrac")
    wire(t_wear,     cust, "CryWear")
    wire(to_cliff_b, cust, "CliffBC")
    wire(to_cliff_n, cust, "CliffNrm")

    c_met = node(mat, u.MaterialExpressionConstant, -80, 420, r=0.02)
    mma   = node(mat, u.MaterialExpressionMakeMaterialAttributes, 80, 120)

    wire(cust,  mma, "BaseColor",          "")
    wire(c_met, mma, "Metallic",           "")
    wire(cust,  mma, "Specular",           "OutSpecular")
    wire(cust,  mma, "Roughness",          "OutRough")
    wire(cust,  mma, "EmissiveColor",      "OutEmissive")
    wire(cust,  mma, "Normal",             "OutNormalWS")
    wire(cust,  mma, "AmbientOcclusion",   "OutAO")
    wire(cust,  mma, "ClearCoat",          "OutClearCoat")
    wire(cust,  mma, "ClearCoatRoughness", "OutClearCoatR")

    prop(mma, u.MaterialProperty.MP_MATERIAL_ATTRIBUTES, "")

    LIB.recompile_material(mat)
    save_asset(mat)
    receipt["materials"]["M_BlueCrystalSpider_Crystal"] = mat.get_path_name()
    return mat


def make_crystal_prop_mi(name: str, parent_mat, t_sculpt_n, t_bake_mask, t_world_ao):
    pkg_dir = f"{DEST}/Materials"
    EAL.make_directory(pkg_dir)
    pkg = f"{pkg_dir}/{name}"
    if EAL.does_asset_exist(pkg):
        mi = u.load_asset(pkg)
    else:
        mi = TOOLS.create_asset(name, pkg_dir, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if not isinstance(mi, u.MaterialInstanceConstant):
        raise RuntimeError(f"Failed creating MI {pkg}")
    LIB.set_material_instance_parent(mi, parent_mat)
    LIB.set_material_instance_texture_parameter_value(mi, "SculptN",  t_sculpt_n)
    LIB.set_material_instance_texture_parameter_value(mi, "BakeMask", t_bake_mask)
    LIB.set_material_instance_texture_parameter_value(mi, "WorldAO",  t_world_ao)
    LIB.update_material_instance(mi)
    save_asset(mi)
    receipt["materials"][name] = mi.get_path_name()
    return mi


def build_host_rock_material(t_rock_bc, t_rock_n, t_rock_orm):
    """V4.1 Photoreal Quarry Cliff Granite Material (SM6 SkeletalMesh + ISM):
       Directly reuses QuarryCavern's real 4K photogrammetry T_cavern_dark_cliff_{B,N,ORM} +
       T_cavern_rock_raw_N micro-detail + baked mesh Vertex Colors (R=EdgeWear, G=CreviceAO, B=BlockSeed)!
       ZERO procedural Voronoi tile lines, ZERO UV seams, 100% native QuarryCavern rock realism!
    """
    mat = make_or_reset_mat("M_BlueCrystalSpider_HostRock", is_skeletal=True, is_ism=True, two_sided=False)
    uv = node(mat, u.MaterialExpressionTextureCoordinate, -920, -100, u_tiling=1.15, v_tiling=1.15)
    uv_det = node(mat, u.MaterialExpressionTextureCoordinate, -920, 240, u_tiling=2.8, v_tiling=2.8)

    t_cliff_b   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_B")
    t_cliff_n   = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_N")
    t_cliff_orm = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_dark_cliff_ORM")
    t_raw_n     = must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/Textures/T_cavern_rock_raw_N")

    s_bc  = node(mat, u.MaterialExpressionTextureSample, -660, -280, texture=t_cliff_b,   sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_n   = node(mat, u.MaterialExpressionTextureSample, -660,   20, texture=t_cliff_n,   sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    s_orm = node(mat, u.MaterialExpressionTextureSample, -660,  340, texture=t_cliff_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    s_dn  = node(mat, u.MaterialExpressionTextureSample, -660,  180, texture=t_raw_n,     sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(uv, s_bc, "UVs")
    wire(uv, s_n,  "UVs")
    wire(uv, s_orm, "UVs")
    wire(uv_det, s_dn, "UVs")

    vc = node(mat, u.MaterialExpressionVertexColor, -660, -480)
    vca = node(mat, u.MaterialExpressionAppendVector, -480, -480)
    wire(vc, vca, "A", "")
    wire(vc, vca, "B", "A")

    hlsl_rock = r'''
float edgeWear    = saturate(VC.r);
float creviceAO   = clamp(VC.g, 0.16, 1.0);
float blockSeed   = saturate(VC.b);
float crystalProx = saturate(VC.a);

// Desaturate slightly & deepen QuarryCavern 4K cliff stone to Concept-Art cool dark charcoal-granite (#262A2F..#4E535A)
float luma = dot(RockBC.rgb, float3(0.299, 0.587, 0.114));
float3 baseRock = lerp(RockBC.rgb, float3(luma, luma, luma), 0.58) * float3(0.46, 0.48, 0.52);
float3 seedTint = lerp(float3(0.82, 0.84, 0.87), float3(1.18, 1.15, 1.12), blockSeed);
float3 col = baseRock * seedTint;

// Crisp pale cool-slate mineral wear along sharp chiseled slab edges (>42 deg ridges)
float3 wearCol = float3(0.125, 0.132, 0.144);
col = lerp(col, wearCol, edgeWear * 0.40);

// V6.1 Two-Way Crystal-Rock Junction Staining:
// Where crystals erupt out of basalt (crystalProx > 0.2), mineralize rock sockets with dark damp slate-blue dust & deep root shadow!
float mineralStain = smoothstep(0.15, 0.95, crystalProx);
float3 mineralTint = float3(0.022, 0.032, 0.052);
col = lerp(col, mineralTint, mineralStain * 0.44 * (0.45 + 0.55 * (1.0 - RockORM.r)));

// Grounded deep AO inside inter-block crevices & right along emerging crystal sockets
float finalAO = clamp(creviceAO * lerp(0.55, 1.0, RockORM.r) * lerp(1.0, 0.46, mineralStain), 0.12, 1.0);
col *= lerp(0.24, 1.05, finalAO);

// Authentic matte weathered quarry granite roughness, slightly damp/mineralized right at crystal eruption sockets!
float outRough = clamp(max(0.76, RockORM.g) - edgeWear * 0.06 + (1.0 - creviceAO) * 0.08 - mineralStain * 0.14, 0.62, 0.96);

// Blend 4K cliff photogrammetry macro normal + 4K raw cave rock micro-grain normal
float3 n1 = normalize(RockN.xyz);
float3 n2 = normalize(DetailN.xyz);
float3 outN = normalize(float3(n1.xy * 1.15 + n2.xy * 0.42, n1.z));

OutNormalTS = outN;
OutRough    = outRough;
OutAO       = finalAO;
OutMetal    = 0.02;
return saturate(col);
'''
    cust = node(mat, u.MaterialExpressionCustom, -240, -120)
    cust.set_editor_property("desc", "BlueCrystalSpider_BasaltRockV6")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl_rock)
    ins = []
    for nm in ("RockBC", "RockN", "DetailN", "RockORM", "VC"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cust.set_editor_property("inputs", ins)
    outs = []
    for onm, otype in [
        ("OutNormalTS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",    u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",       u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutMetal",    u.CustomMaterialOutputType.CMOT_FLOAT1),
    ]:
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    cust.set_editor_property("additional_outputs", outs)

    wire(s_bc,  cust, "RockBC",  "RGB")
    wire(s_n,   cust, "RockN",   "RGB")
    wire(s_dn,  cust, "DetailN", "RGB")
    wire(s_orm, cust, "RockORM", "RGB")
    wire(vca,   cust, "VC",      "")

    c_spec = node(mat, u.MaterialExpressionConstant, -40, 120, r=0.34)
    prop(cust, u.MaterialProperty.MP_BASE_COLOR, "")
    prop(cust, u.MaterialProperty.MP_METALLIC, "OutMetal")
    prop(c_spec, u.MaterialProperty.MP_SPECULAR, "")
    prop(cust, u.MaterialProperty.MP_ROUGHNESS, "OutRough")
    prop(cust, u.MaterialProperty.MP_NORMAL, "OutNormalTS")
    prop(cust, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "OutAO")

    LIB.recompile_material(mat)
    save_asset(mat)
    receipt["materials"]["M_BlueCrystalSpider_HostRock"] = mat.get_path_name()
    return mat


def build_pbr_mat(name: str, tex_bc, tex_n, tex_orm, is_skeletal=True, is_ism=False, tint=(1.0, 1.0, 1.0), uv_tile=1.0):
    mat = make_or_reset_mat(name, is_skeletal=is_skeletal, is_ism=is_ism, two_sided=False)
    uv = node(mat, u.MaterialExpressionTextureCoordinate, -640, 0, u_tiling=uv_tile, v_tiling=uv_tile)
    s_bc = node(mat, u.MaterialExpressionTextureSample, -420, -180, texture=tex_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_n  = node(mat, u.MaterialExpressionTextureSample, -420,  100, texture=tex_n,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    s_orm = node(mat, u.MaterialExpressionTextureSample, -420, 360, texture=tex_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv, s_bc, "UVs")
    wire(uv, s_n,  "UVs")
    wire(uv, s_orm, "UVs")

    if any(abs(c - 1.0) > 1e-3 for c in tint):
        mul = node(mat, u.MaterialExpressionMultiply, -180, -180)
        c3 = node(mat, u.MaterialExpressionConstant3Vector, -360, -280)
        c3.set_editor_property("constant", u.LinearColor(tint[0], tint[1], tint[2], 1.0))
        wire(s_bc, mul, "A", "RGB")
        wire(c3,   mul, "B", "")
        prop(mul, u.MaterialProperty.MP_BASE_COLOR, "")
    else:
        prop(s_bc, u.MaterialProperty.MP_BASE_COLOR, "RGB")

    prop(s_orm, u.MaterialProperty.MP_AMBIENT_OCCLUSION, "R")
    prop(s_orm, u.MaterialProperty.MP_ROUGHNESS, "G")
    prop(s_orm, u.MaterialProperty.MP_METALLIC, "B")
    prop(s_n,   u.MaterialProperty.MP_NORMAL, "RGB")

    LIB.recompile_material(mat)
    save_asset(mat)
    receipt["materials"][name] = mat.get_path_name()
    return mat


def build_eye_material():
    mat = make_or_reset_mat("M_BlueCrystalSpider_Eye", is_skeletal=True)
    bc = node(mat, u.MaterialExpressionConstant3Vector, -360, -120)
    bc.set_editor_property("constant", u.LinearColor(0.20, 0.72, 1.0, 1.0))
    em = node(mat, u.MaterialExpressionConstant3Vector, -360, 40)
    em.set_editor_property("constant", u.LinearColor(0.85, 2.90, 4.60, 1.0))
    rg = node(mat, u.MaterialExpressionConstant, -360, 180, r=0.06)
    prop(bc, u.MaterialProperty.MP_BASE_COLOR, "")
    prop(em, u.MaterialProperty.MP_EMISSIVE_COLOR, "")
    prop(rg, u.MaterialProperty.MP_ROUGHNESS, "")
    LIB.recompile_material(mat)
    save_asset(mat)
    receipt["materials"]["M_BlueCrystalSpider_Eye"] = mat.get_path_name()
    return mat


def build_shockwave_material():
    """Additive sapphire-crystal ground shockwave ring (zero texture samplers, MID Progress/Opacity driven)."""
    mat = make_or_reset_mat("M_BlueCrystalSpider_Shockwave", is_skeletal=False, two_sided=True)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)

    e_uv = node(mat, u.MaterialExpressionTextureCoordinate, -700, -100)
    e_op = node(mat, u.MaterialExpressionScalarParameter, -700, 60, parameter_name="Opacity", default_value=0.9)
    e_pr = node(mat, u.MaterialExpressionScalarParameter, -700, 150, parameter_name="Progress", default_value=0.35)

    hlsl = r'''
float2 d = UV - float2(0.5, 0.5);
float r = length(d) * 2.0;
float ang = atan2(d.y, d.x);
float jag = 0.035 * sin(ang * 12.0 + Progress * 6.0) + 0.02 * cos(ang * 23.0 - Progress * 4.0);
float rEff = r + jag;
float outerBand = exp(-pow((rEff - 0.88) / 0.085, 2.0));
float innerRim  = exp(-pow((rEff - 0.74) / 0.050, 2.0)) * 0.55;
float mask = saturate((outerBand + innerRim) * smoothstep(1.0, 0.94, rEff) * Opacity);
OutAlpha = mask;
float3 col = lerp(float3(0.18, 0.52, 1.35), float3(0.85, 1.45, 2.20), saturate(outerBand * 1.15));
return col * (1.25 - 0.35 * Progress);
'''
    cust = node(mat, u.MaterialExpressionCustom, -320, 0)
    cust.set_editor_property("desc", "BlueCrystalShockwave")
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl)
    ins = []
    for nm in ("UV", "Opacity", "Progress"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    cust.set_editor_property("inputs", ins)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "OutAlpha")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
    cust.set_editor_property("additional_outputs", [co])

    wire(e_uv, cust, "UV")
    wire(e_op, cust, "Opacity")
    wire(e_pr, cust, "Progress")
    prop(cust, u.MaterialProperty.MP_EMISSIVE_COLOR, "")
    prop(cust, u.MaterialProperty.MP_OPACITY, "OutAlpha")
    LIB.recompile_material(mat)
    save_asset(mat)
    receipt["materials"]["M_BlueCrystalSpider_Shockwave"] = mat.get_path_name()
    return mat


def bind_skeletal_materials(sk: u.SkeletalMesh, slot_map: dict[str, object]):
    old_mats = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    bound = []
    for idx, osm in enumerate(old_mats):
        sn = str(osm.get_editor_property("material_slot_name"))
        target = slot_map.get(sn)
        if target is None:
            for k, v in slot_map.items():
                if k.lower() in sn.lower():
                    target = v
                    break
        if target is None:
            raise RuntimeError(f"Unmapped SkeletalMesh material slot[{idx}] = {sn}")
        sm = u.SkeletalMaterial()
        sm.set_editor_property("material_interface", target)
        sm.set_editor_property("material_slot_name", u.Name(sn))
        try:
            sm.set_editor_property("imported_material_slot_name", u.Name(sn))
        except Exception:
            pass
        new_mats.append(sm)
        bound.append({"idx": idx, "slot": sn, "material": target.get_path_name()})
    sk.set_editor_property("materials", new_mats)
    save_asset(sk)
    return bound


def import_spider_skeletal(slot_map: dict[str, object]):
    dest_dir = f"{DEST}/Meshes"
    EAL.make_directory(dest_dir)
    asset_name = "SK_BlueCrystalOreSpider"

    # Remove old animations first if re-importing fresh skeleton
    for fbx_a in sorted(ANIM_DIR.glob("A_OreSpider_*.fbx")):
        ap = f"{DEST}/Animations/{fbx_a.stem}"
        if EAL.does_asset_exist(ap):
            EAL.delete_asset(ap)
    for suf in ("", "_Skeleton", "_PhysicsAsset"):
        p = f"{dest_dir}/{asset_name}{suf}"
        if EAL.does_asset_exist(p):
            EAL.delete_asset(p)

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
        ("vertex_color_import_option", u.VertexColorImportOption.REPLACE),
    ):
        try:
            sd.set_editor_property(k, v)
        except Exception:
            pass

    t = u.AssetImportTask()
    t.filename = str(CHAR_DIR / "SK_BlueCrystalOreSpider_LOD0.fbx")
    t.destination_name = asset_name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sk = u.load_asset(f"{dest_dir}/{asset_name}")
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError("Failed importing SK_BlueCrystalOreSpider")

    # Import explicit safe LOD1 & LOD2 (never destructive auto-simplify!)
    lod_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lod_imported = []
    for lod_idx, lod_file in [(1, CHAR_DIR / "SK_BlueCrystalOreSpider_LOD1.fbx"), (2, CHAR_DIR / "SK_BlueCrystalOreSpider_LOD2.fbx")]:
        if lod_sub and lod_file.exists():
            res = lod_sub.import_lod(sk, lod_idx, str(lod_file))
            lod_imported.append({"lod": lod_idx, "result": int(res)})

    bound = bind_skeletal_materials(sk, slot_map)
    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if skel:
        save_asset(skel)
    if phys:
        save_asset(phys)
    save_asset(sk)

    b = sk.get_bounds()
    receipt["skeletal_mesh"] = {
        "path": sk.get_path_name(),
        "skeleton": skel.get_path_name() if skel else None,
        "physics_asset": phys.get_path_name() if phys else None,
        "bounds_origin": [round(b.origin.x, 1), round(b.origin.y, 1), round(b.origin.z, 1)],
        "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
        "lods_imported": lod_imported,
        "materials": bound,
    }
    print("[OK] SkeletalMesh imported:", json.dumps(receipt["skeletal_mesh"], ensure_ascii=False))
    return sk, skel


def import_static_prop(fbx_path: Path, name: str, m_rock, m_crystal):
    dest_dir = f"{DEST}/Props"
    EAL.make_directory(dest_dir)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    sd = opts.static_mesh_import_data
    sd.combine_meshes = True
    sd.convert_scene = True
    sd.convert_scene_unit = False
    sd.import_uniform_scale = 1.0
    sd.auto_generate_collision = True
    sd.vertex_color_import_option = u.VertexColorImportOption.REPLACE

    t = u.AssetImportTask()
    t.filename = str(fbx_path)
    t.destination_name = name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sm = u.load_asset(f"{dest_dir}/{name}")
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {name}")

    old_mats = list(sm.get_editor_property("static_materials"))
    new_mats = u.Array(u.StaticMaterial)
    for idx, osm in enumerate(old_mats):
        sn = str(osm.get_editor_property("material_slot_name"))
        target = m_crystal if "crystal" in sn.lower() else m_rock
        nsm = u.StaticMaterial()
        nsm.set_editor_property("material_interface", target)
        nsm.set_editor_property("material_slot_name", u.Name(sn))
        new_mats.append(nsm)
    sm.set_editor_property("static_materials", new_mats)
    save_asset(sm)

    b = sm.get_bounds()
    receipt["static_meshes"][name] = {
        "path": sm.get_path_name(),
        "bounds_extent": [round(b.box_extent.x, 1), round(b.box_extent.y, 1), round(b.box_extent.z, 1)],
    }
    print(f"[OK] StaticMesh {name}: extent={receipt['static_meshes'][name]['bounds_extent']}")
    return sm


def import_animations(skel: u.Skeleton):
    dest_dir = f"{DEST}/Animations"
    EAL.make_directory(dest_dir)
    fbx_files = sorted(ANIM_DIR.glob("A_OreSpider_*.fbx"))
    if len(fbx_files) != 8:
        raise RuntimeError(f"Expected 8 animations, found {len(fbx_files)}")
    for fbx_path in fbx_files:
        name = fbx_path.stem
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
        at.filename = str(fbx_path)
        at.destination_name = name
        at.destination_path = dest_dir
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])
        aseq = u.load_asset(f"{dest_dir}/{name}")
        if not isinstance(aseq, u.AnimSequence):
            raise RuntimeError(f"AnimSequence import failed: {name}")
        for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
            try:
                aseq.set_editor_property(k, v)
            except Exception:
                pass
        save_asset(aseq)
        dur = float(aseq.get_play_length())
        receipt["animations"][name] = {"path": aseq.get_path_name(), "seconds": round(dur, 3)}
        print(f"[OK] Anim {name}: {dur:.2f}s")


def import_audio():
    dest_dir = f"{DEST}/Audio"
    EAL.make_directory(dest_dir)
    for wav in sorted(AUDIO_DIR.glob("S_OreSpider_*.wav")):
        name = wav.stem
        t = u.AssetImportTask()
        t.filename = str(wav)
        t.destination_name = name
        t.destination_path = dest_dir
        t.automated = True
        t.replace_existing = True
        t.save = False
        TOOLS.import_asset_tasks([t])
        sw = u.load_asset(f"{dest_dir}/{name}")
        if not isinstance(sw, u.SoundWave):
            raise RuntimeError(f"Audio import failed: {name}")
        save_asset(sw)
        receipt["audio"][name] = sw.get_path_name()
        print(f"[OK] Audio {name}")


def main():
    materials_only = os.environ.get("ORESPIDER_MATERIALS_ONLY", "0") == "1"

    # 1) Import V7 4K Cycles-Baked Crystal Sculpt Maps + 2K Detail Maps + 1K Prop Bakes
    t_cry_frac   = import_texture(TEX_DIR / "T_OreSpider_Crystal_Fracture.png", "T_OreSpider_Crystal_Fracture", False, False, max_size=2048)
    t_cry_n      = import_texture(TEX_DIR / "T_OreSpider_Crystal_N.png",        "T_OreSpider_Crystal_N",        False, True,  max_size=2048)
    t_cry_wear   = import_texture(TEX_DIR / "T_OreSpider_Crystal_Wear.png",     "T_OreSpider_Crystal_Wear",     False, False, max_size=2048)
    t_sculpt_n   = import_texture(TEX_DIR / "T_OreSpider_Crystal_SculptN.png",  "T_OreSpider_Crystal_SculptN",  False, True,  max_size=4096)
    t_bake_mask  = import_texture(TEX_DIR / "T_OreSpider_Crystal_BakeMask.png", "T_OreSpider_Crystal_BakeMask", False, False, max_size=4096)
    t_world_ao   = import_texture(TEX_DIR / "T_OreSpider_Crystal_WorldAO.png",  "T_OreSpider_Crystal_WorldAO",  False, False, max_size=2048)

    t_sh_n   = import_texture(TEX_DIR / "T_OreSpider_PropShard_SculptN.png",  "T_OreSpider_PropShard_SculptN",  False, True,  max_size=1024)
    t_sh_bm  = import_texture(TEX_DIR / "T_OreSpider_PropShard_BakeMask.png", "T_OreSpider_PropShard_BakeMask", False, False, max_size=1024)
    t_sh_ao  = import_texture(TEX_DIR / "T_OreSpider_PropShard_WorldAO.png",  "T_OreSpider_PropShard_WorldAO",  False, False, max_size=512)

    t_db_n   = import_texture(TEX_DIR / "T_OreSpider_PropDebris_SculptN.png",  "T_OreSpider_PropDebris_SculptN",  False, True,  max_size=1024)
    t_db_bm  = import_texture(TEX_DIR / "T_OreSpider_PropDebris_BakeMask.png", "T_OreSpider_PropDebris_BakeMask", False, False, max_size=1024)
    t_db_ao  = import_texture(TEX_DIR / "T_OreSpider_PropDebris_WorldAO.png",  "T_OreSpider_PropDebris_WorldAO",  False, False, max_size=512)

    if materials_only:
        m_cry = build_crystal_material(t_cry_frac, t_cry_n, t_cry_wear, t_sculpt_n, t_bake_mask, t_world_ao)
        make_crystal_prop_mi("MI_BlueCrystalSpider_CrystalShard",  m_cry, t_sh_n, t_sh_bm, t_sh_ao)
        make_crystal_prop_mi("MI_BlueCrystalSpider_CrystalDebris", m_cry, t_db_n, t_db_bm, t_db_ao)
        print("[FAST DONE] V7 Crystal 4K baked maps & ClearCoat shader rebuilt.")
        return

    t_rock_bc  = import_texture(TEX_DIR / "T_OreSpider_HostRock_BC.png",  "T_OreSpider_HostRock_BC",  True,  False, max_size=2048)
    t_rock_n   = import_texture(TEX_DIR / "T_OreSpider_HostRock_N.png",   "T_OreSpider_HostRock_N",   False, True,  max_size=2048)
    t_rock_orm = import_texture(TEX_DIR / "T_OreSpider_HostRock_ORM.png", "T_OreSpider_HostRock_ORM", False, False, max_size=2048)

    t_boot_bc  = import_texture(TEX_DIR / "T_OreSpider_Boot_BC.png",  "T_OreSpider_Boot_BC",  True,  False, max_size=1024)
    t_boot_n   = import_texture(TEX_DIR / "T_OreSpider_Boot_N.png",   "T_OreSpider_Boot_N",   False, True,  max_size=1024)
    t_boot_orm = import_texture(TEX_DIR / "T_OreSpider_Boot_ORM.png", "T_OreSpider_Boot_ORM", False, False, max_size=1024)

    t_seam_bc  = import_texture(TEX_DIR / "T_OreSpider_Seam_BC.png",  "T_OreSpider_Seam_BC",  True,  False, max_size=1024)
    t_seam_n   = import_texture(TEX_DIR / "T_OreSpider_Seam_N.png",   "T_OreSpider_Seam_N",   False, True,  max_size=1024)
    t_seam_orm = import_texture(TEX_DIR / "T_OreSpider_Seam_ORM.png", "T_OreSpider_Seam_ORM", False, False, max_size=1024)

    # 2) Build SkeletalMesh-compatible V7 materials (4K Cycles-Baked ClearCoat Sapphire + 4K Cliff Basalt + reused miner PBR!)
    m_crystal        = build_crystal_material(t_cry_frac, t_cry_n, t_cry_wear, t_sculpt_n, t_bake_mask, t_world_ao)
    mi_crystal_shard = make_crystal_prop_mi("MI_BlueCrystalSpider_CrystalShard",  m_crystal, t_sh_n, t_sh_bm, t_sh_ao)
    mi_crystal_debr  = make_crystal_prop_mi("MI_BlueCrystalSpider_CrystalDebris", m_crystal, t_db_n, t_db_bm, t_db_ao)
    m_rock    = build_host_rock_material(t_rock_bc, t_rock_n, t_rock_orm)
    m_boot   = build_pbr_mat("M_BlueCrystalSpider_Boot", t_boot_bc, t_boot_n, t_boot_orm, is_skeletal=True)
    m_seam   = build_pbr_mat("M_BlueCrystalSpider_Seam", t_seam_bc, t_seam_n, t_seam_orm, is_skeletal=True)
    m_eye    = build_eye_material()
    m_helmet = build_pbr_mat(
        "M_BlueCrystalSpider_Helmet",
        must_load("/Game/Monsters/MineZombies/Textures/T_MineProp_Helmet_BC"),
        must_load("/Game/Monsters/MineZombies/Textures/T_MineProp_Helmet_N"),
        must_load("/Game/Monsters/MineZombies/Textures/T_MineProp_Helmet_ORM"),
        is_skeletal=True, tint=(0.68, 0.70, 0.74),
    )
    build_shockwave_material()

    m_miner_body = must_load("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Body")
    m_miner_head = must_load("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Head")
    m_miner_hand = must_load("/Game/Monsters/MineZombies/Materials/M_MinerZombie_Hand")

    slot_map = {
        "Mat_HostRock":         m_rock,
        "Mat_BlueCrystal":      m_crystal,
        "Mat_MinerBody":        m_miner_body,
        "Mat_MinerHead":        m_miner_head,
        "Mat_MinerHand":        m_miner_hand,
        "Mat_MinerBoot":        m_boot,
        "Mat_FleshCrystalSeam": m_seam,
        "Mat_BlueCrystalEye":   m_eye,
        "Mat_DentedHelmet":     m_helmet,
    }

    # 3) Import SkeletalMesh (with LOD1/LOD2), StaticMeshes (with dedicated baked MI), Animations, Audio
    sk, skel = import_spider_skeletal(slot_map)
    import_static_prop(PROP_DIR / "SM_BlueCrystalSpider_Shard.fbx",  "SM_BlueCrystalSpider_Shard",  m_rock, mi_crystal_shard)
    import_static_prop(PROP_DIR / "SM_BlueCrystalSpider_Debris.fbx", "SM_BlueCrystalSpider_Debris", m_rock, mi_crystal_debr)
    import_animations(skel)
    import_audio()

    rec_path = PROD_DIR / "assets_import_receipt.json"
    rec_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[ALL DONE] Receipt written to:", rec_path)


if __name__ == "__main__":
    main()
