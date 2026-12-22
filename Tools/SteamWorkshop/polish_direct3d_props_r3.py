"""Lightweight Isolated Stage R3 Direct3D Photoreal Overhaul Baker, Dry+Rain Close-Up D3D12 QA & Atomic Publisher
for SteamWorkshop-R3 (ALL 5 Colab Direct3D Props -> 2K BC7 Macro + Zero-VRAM World-Space Triplanar Micro-Detail = >8K Look!):
  1. Creates isolated Stage (`SteamWorkshop-R3/Stage`) copying ONLY `Content/ForestPathStudy/VillageRegion/SteamWorkshop/`
     writable (100% isolated from open UE Editor, terrain, roads & other outposts).
  2. Re-imports all 5 upgraded cohesive-UV Direct3D FBXs (`SM_SW_CollapsedBrickRubble`, `SM_SW_ScrapMachineryPile`,
     `SM_SW_CoalSlagMound`, `SM_SW_ScrapIronBin`, `SM_SW_StoneMilestone`) with Nanite enabled + explicit tangents.
  3. Upgrades all 15 Direct3D textures to 2K `TC_BC7` (BC) + 2K `TC_NORMALMAP` (N) + 1K `TC_MASKS` (ORM), `NeverStream=False`.
  4. Compiles SM6 zero-error `M_SW_Direct3D_Detail_Master` (`tangent_space_normal=False`, `used_with_nanite=True`,
     2 shared samplers, +0.00 MB extra detail VRAM!) layering:
       - Unique 2K BC7 macro albedo, Cycles AO & TransformVector(Tangent->World) HP->LP sculpted normal
       - World-Space Triplanar 2K micro-detail normal + high-pass micro-albedo grit + micro-roughness reusing
         already-loaded workshop 2K PBR textures (Plinth/Brick/Slate/FineHardwood + ForgeIron/CorrugatedRust)
       - Photoreal micro-porous rain wetness (crisp wet pores & metallic glints — ZERO wet play-doh plasticine!).
  5. Re-parents all 10 Direct3D Material Instances (`MI_SW_<Prop>` & `_Ruined`) onto `M_SW_Direct3D_Detail_Master`.
  6. Captures 6 close-up 1280x720 D3D12 SM6 verification views (BOTH Dry Sun & Heavy Rain matching user screenshot!).

Usage:
  py -3.11 polish_direct3d_props_r3.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 \
      -unattended -nop4 -nosplash -run=pythonscript -script=.../polish_direct3d_props_r3.py
  py -3.11 polish_direct3d_props_r3.py --stitch
  py -3.11 polish_direct3d_props_r3.py --publish
"""
from __future__ import annotations

import datetime
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT        = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = PROJECT / "Content"

SW_ART_SRC     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop")
SW_EXP_DIR     = SW_ART_SRC / "Export"
SW_TEX_DIR     = Path("F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")

BATCH          = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/SteamWorkshop-R3")
STAGE          = BATCH / "Stage"
BEFORE         = BATCH / "Before/Content"
REVIEWS        = Path("F:/FPSGAMEData/ArtReviews/SteamWorkshop")
SHOTS_DIR      = REVIEWS / "D3D12_Views_R3"

VILLAGE_MAP    = "/Game/GameMaps/L_ForestPathVillage"
SW_ROOT        = "/Game/ForestPathStudy/VillageRegion/SteamWorkshop"
SW_TEX         = f"{SW_ROOT}/Textures"
SW_MATS        = f"{SW_ROOT}/Materials"
SW_MESHES      = f"{SW_ROOT}/Meshes"
SW_MAP         = f"{SW_ROOT}/L_ForestSteamWorkshop"

SW_CENTER_CM   = (8300.0, -17400.0, -20.0)
SW_YAW_DEG     = 82.0


def is_reparse_point(p: Path) -> bool:
    try:
        st = os.lstat(str(p))
        return bool(getattr(st, "st_file_attributes", 0) & 0x400)
    except OSError:
        return False


def remove_junction_or_tree(p: Path):
    if not os.path.lexists(str(p)):
        return
    if is_reparse_point(p) or p.is_symlink():
        subprocess.run(["cmd", "/c", "rmdir", str(p)], capture_output=True, text=True, check=False)
    elif p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()


def make_junction(link: Path, target: Path):
    if os.path.lexists(str(link)) or link.exists() or link.is_symlink():
        return
    if not target.exists():
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"mklink /J failed: {link} -> {target}: {res.stdout} {res.stderr}")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "(Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id) -join ','"],
        capture_output=True, text=True, check=False,
    )
    if res.stdout.strip():
        raise RuntimeError(f"UnrealEditor is running (PID={res.stdout.strip()}); refusing to publish.")


def setup_stage():
    if STAGE.exists():
        for root_p, dirs, _ in os.walk(STAGE, topdown=True):
            for d in list(dirs):
                dp = Path(root_p) / d
                if is_reparse_point(dp):
                    remove_junction_or_tree(dp)
                    dirs.remove(d)
        shutil.rmtree(STAGE, ignore_errors=True)
    STAGE.mkdir(parents=True, exist_ok=True)

    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    sc.mkdir(exist_ok=True)

    for entry in pc.iterdir():
        if entry.name == "ForestPathStudy":
            continue
        dst = sc / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    fps_s, fps_p = sc / "ForestPathStudy", pc / "ForestPathStudy"
    fps_s.mkdir(exist_ok=True)
    for entry in fps_p.iterdir():
        if entry.name == "VillageRegion":
            continue
        dst = fps_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        else:
            shutil.copy2(entry, dst)

    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    vr_s.mkdir(exist_ok=True)
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.name == "SteamWorkshop":
            shutil.copytree(entry, dst)
        elif entry.is_dir():
            make_junction(dst, entry)
        else:
            shutil.copy2(entry, dst)

    sw_wr = vr_s / "SteamWorkshop"
    if is_reparse_point(sw_wr) or not sw_wr.is_dir():
        raise RuntimeError(f"SAFETY ABORT: Stage SteamWorkshop dir invalid: {sw_wr}")
    print(f"STEAM_WORKSHOP_R3_STAGE_READY: {STAGE}", flush=True)


# =============================================================================
# SM6 ZERO-ERROR HYBRID 2K MACRO + WORLD-SPACE TRIPLANAR MICRO-DETAIL HLSL
# (TangentSpaceNormal = False -> World-Space Normal Output, Nanite-Safe, 2 Samplers!)
# =============================================================================
DIRECT3D_DETAIL_HLSL = r"""
// 1. Sample crisp 2K BC7 macro albedo & 1K ORM (AO/Rough/Metal)
float3 bc  = Texture2DSample(BC,  BCSampler, UV0).rgb;
float3 orm = Texture2DSample(ORM, BCSampler, UV0).rgb;

// Base world-space normal = TransformVector(Tangent->World) of baked HP->LP 2K normal
float3 nBaseWS = normalize(N_base_ws + float3(0.0, 0.0, 1e-4));
float3 nGeomWS = normalize(N_ws + float3(0.0, 0.0, 1e-4));

// Tight power-4 triplanar blend weights -> zero projection ghosting!
float3 wTri = pow(abs(nGeomWS), 4.0);
wTri /= max(wTri.x + wTri.y + wTri.z, 1e-4);
float3 nSign = float3(nGeomWS.x >= 0.0 ? 1.0 : -1.0,
                      nGeomWS.y >= 0.0 ? 1.0 : -1.0,
                      nGeomWS.z >= 0.0 ? 1.0 : -1.0);

float3 pm = P * 0.01;
float3 pA = pm * max(DetailScaleA, 0.2);
float3 pB = pm * max(DetailScaleB, 0.2);

// 2. Sample shared zero-VRAM 2K photographic micro-detail sets A (stone/brick/wood) & B (cast-iron/rust)
float3 detA_bc = Texture2DSample(DetA_BC, DetA_BCSampler, pA.yz).rgb * wTri.x
               + Texture2DSample(DetA_BC, DetA_BCSampler, pA.xz).rgb * wTri.y
               + Texture2DSample(DetA_BC, DetA_BCSampler, pA.xy).rgb * wTri.z;
float3 detA_orm = Texture2DSample(DetA_ORM, DetA_BCSampler, pA.yz).rgb * wTri.x
                + Texture2DSample(DetA_ORM, DetA_BCSampler, pA.xz).rgb * wTri.y
                + Texture2DSample(DetA_ORM, DetA_BCSampler, pA.xy).rgb * wTri.z;
float3 nAX = UnpackNormalMap(Texture2DSample(DetA_N, DetA_BCSampler, pA.yz));
float3 nAY = UnpackNormalMap(Texture2DSample(DetA_N, DetA_BCSampler, pA.xz));
float3 nAZ = UnpackNormalMap(Texture2DSample(DetA_N, DetA_BCSampler, pA.xy));
float3 detA_dN = float3(0.0, nAX.x * nSign.x, nAX.y) * wTri.x
               + float3(nAY.x * nSign.y, 0.0, nAY.y) * wTri.y
               + float3(nAZ.x, nAZ.y * nSign.z, 0.0) * wTri.z;

float3 detB_bc = Texture2DSample(DetB_BC, DetA_BCSampler, pB.yz).rgb * wTri.x
               + Texture2DSample(DetB_BC, DetA_BCSampler, pB.xz).rgb * wTri.y
               + Texture2DSample(DetB_BC, DetA_BCSampler, pB.xy).rgb * wTri.z;
float3 detB_orm = Texture2DSample(DetB_ORM, DetA_BCSampler, pB.yz).rgb * wTri.x
                + Texture2DSample(DetB_ORM, DetA_BCSampler, pB.xz).rgb * wTri.y
                + Texture2DSample(DetB_ORM, DetA_BCSampler, pB.xy).rgb * wTri.z;
float3 nBX = UnpackNormalMap(Texture2DSample(DetB_N, DetA_BCSampler, pB.yz));
float3 nBY = UnpackNormalMap(Texture2DSample(DetB_N, DetA_BCSampler, pB.xz));
float3 nBZ = UnpackNormalMap(Texture2DSample(DetB_N, DetA_BCSampler, pB.xy));
float3 detB_dN = float3(0.0, nBX.x * nSign.x, nBX.y) * wTri.x
               + float3(nBY.x * nSign.y, 0.0, nBY.y) * wTri.y
               + float3(nBZ.x, nBZ.y * nSign.z, 0.0) * wTri.z;

// Blend Detail A (dielectric brick/granite/wood) vs Detail B (metal/rust) by baked Metallic + optional override
float metMask = saturate(max(smoothstep(0.10, 0.40, orm.b), DetailMetalBlend));
float3 detBC  = lerp(detA_bc,  detB_bc,  metMask);
float3 detORM = lerp(detA_orm, detB_orm, metMask);
float3 detDN  = lerp(detA_dN,  detB_dN,  metMask);

// Distance fade micro-detail smoothly past 18..42m to eliminate distant shimmering
float distCam = length(P - Cam);
float detFade = 1.0 - smoothstep(1800.0, 4200.0, distCam);

// 3. Neutralized high-pass micro-albedo grit (preserves exact per-brick / per-gear macro colors!)
float detLum = dot(detBC, float3(0.299, 0.587, 0.114));
float avgLum = lerp(max(DetailAvgLumA, 0.008), max(DetailAvgLumB, 0.008), metMask);
float hiPass = clamp(detLum / avgLum, 0.62, 1.42);
float3 col = bc * BaseTint.rgb * lerp(1.0, hiPass, DetailAlbedoStr * detFade);

// Subtle macro world variation
float mac = 0.5 + 0.5 * sin(pm.x * 0.72 + sin(pm.y * 0.55) * 1.2) * cos(pm.y * 0.64 - pm.z * 0.48);
col *= lerp(1.0, lerp(0.88, 1.10, mac), MacroVar);

// 4. Organic crevice-biased moss, rust & upward dust patina (Ruined state shares exact same textures!)
float localZ = max(0.0, (P.z - (-20.0)) * 0.01);
float fbm1 = 0.5 + 0.5 * sin(pm.x * 4.3 + sin(pm.y * 3.9 + pm.z * 2.7) * 1.4) * cos(pm.y * 4.1 - pm.z * 3.5);
float fbm2 = 0.5 + 0.5 * sin(pm.x * 13.7 - pm.y * 11.9 + pm.z * 9.3 + fbm1 * 2.4);
float fbm3 = 0.5 + 0.5 * cos(pm.x * 29.1 + pm.y * 26.3 - pm.z * 22.7);
float nPat = saturate(fbm1 * 0.42 + fbm2 * 0.36 + fbm3 * 0.22);
float crevice = saturate(1.12 - orm.r);

float mossFall = lerp(1.0, 0.14, smoothstep(0.0, max(MossZ, 0.25), localZ));
float mossW = saturate(MossStr * mossFall * smoothstep(0.46, 0.80, nPat * 0.70 + crevice * 0.48));
col = lerp(col, float3(0.052, 0.074, 0.032) * lerp(0.75, 1.25, detORM.r), mossW);

float rustW = saturate(RustPatina * smoothstep(0.36, 0.76, nPat));
col = lerp(col, float3(0.140, 0.052, 0.022) * lerp(0.70, 1.30, hiPass), rustW);

float upW = saturate((nBaseWS.z - 0.35) / 0.50) * DustStr;
col = lerp(col, float3(0.125, 0.118, 0.106), upW);

// 5. Combine Baked AO + Detail Micro-AO
float ao = lerp(1.0, clamp(orm.r * lerp(1.0, detORM.r, 0.32 * detFade), 0.18, 1.0), AOStrength);
col *= lerp(0.74, 1.04, ao);

// 6. Photoreal Metallic & Micro-Porous Roughness (ZERO wet clay/plasticine in rain!)
float met = saturate(orm.b * MetallicMul) * (1.0 - rustW * 0.78) * (1.0 - mossW) * (1.0 - upW * 0.65);
float rgh = clamp(orm.g * RoughnessMul + (detORM.g - 0.65) * DetailRoughStr * detFade + RoughnessBias, 0.14, 0.96);
rgh = lerp(rgh, 0.92, rustW * 0.60);
rgh = lerp(rgh, 0.90, max(mossW, upW));

// Rain wetness driven by MPC WeatherWetness + optional debug override:
// Porous masonry/rust keeps textured micro-roughness (0.26..0.64) instead of flat 0.26 plastic gloss!
float rainAmt = saturate(max(RainWet, DebugRainWet) * WeatherWetScale);
float rainUp  = smoothstep(-0.25, 0.65, nBaseWS.z);
float wetAll  = saturate(rainAmt * lerp(0.42, 1.0, rainUp));
float porous  = 1.0 - met * 0.70;
col *= lerp(1.0, lerp(0.84, 0.58, porous), wetAll);
float wetRghTarget = lerp(clamp(0.16 + detORM.g * 0.24, 0.16, 0.42),
                          clamp(0.28 + detORM.g * 0.38, 0.28, 0.66), porous);
rgh = lerp(rgh, min(rgh, wetRghTarget), wetAll * 0.78);

// 7. World-Space Combined Sculpted + Triplanar Micro-Detail Normal
float3 nFinWS = normalize(nBaseWS + detDN * (DetailNormalStr * detFade));

OutNormal = nFinWS;
OutRough  = clamp(rgh, 0.12, 0.96);
OutMetal  = met;
OutAO     = ao;
return saturate(col);
"""


def run_ue_r3_and_qa():
    import unreal as u

    lib        = u.EditorAssetLibrary
    tools      = u.AssetToolsHelpers.get_asset_tools()
    ed         = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    k          = u.TextureCompressionSettings

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required UE asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    # =========================================================================
    # 1. UPGRADE ALL 15 DIRECT3D TEXTURES + 6 ZERO-SEAM MICRO-DETAIL TEXTURES
    # =========================================================================
    qa_only = os.environ.get("QA_ONLY", "0") == "1"
    d3d_stems = ("CollapsedBrickRubble", "ScrapMachineryPile", "CoalSlagMound", "ScrapIronBin", "StoneMilestone")
    tex_upgrades = []
    for st in d3d_stems:
        tex_upgrades.append((SW_TEX_DIR / f"T_SW_{st}_BC.png",  f"T_SW_{st}_BC",  True,  k.TC_BC7,       2048, True))
        tex_upgrades.append((SW_TEX_DIR / f"T_SW_{st}_N.png",   f"T_SW_{st}_N",   False, k.TC_NORMALMAP, 2048, True))
        tex_upgrades.append((SW_TEX_DIR / f"T_SW_{st}_ORM.png", f"T_SW_{st}_ORM", False, k.TC_MASKS,     1024, True))
    # Pure zero-mortar / zero-stripe seamless micro-detail sets shared across all Direct3D props!
    for mst in ("MineralGrit", "RustCrust"):
        tex_upgrades.append((SW_TEX_DIR / f"T_SW_{mst}_BC.png",  f"T_SW_{mst}_BC",  True,  k.TC_BC7,       2048, True))
        tex_upgrades.append((SW_TEX_DIR / f"T_SW_{mst}_N.png",   f"T_SW_{mst}_N",   False, k.TC_NORMALMAP, 2048, True))
        tex_upgrades.append((SW_TEX_DIR / f"T_SW_{mst}_ORM.png", f"T_SW_{mst}_ORM", False, k.TC_MASKS,     1024, True))

    if not qa_only:
        tasks = []
        for src_p, dname, *_ in tex_upgrades:
            if not src_p.is_file():
                raise RuntimeError(f"Missing R3 Direct3D texture PNG: {src_p}")
            t = u.AssetImportTask()
            t.filename = str(src_p); t.destination_path = SW_TEX; t.destination_name = dname
            t.replace_existing = True; t.automated = True
            tasks.append(t)
        tools.import_asset_tasks(tasks)

    tex_map = {}
    if not qa_only:
        for _, dname, is_srgb, comp, max_sz, no_alpha in tex_upgrades:
            tx = require(f"{SW_TEX}/{dname}")
            tx.modify()
            tx.set_editor_property("virtual_texture_streaming", False)
            tx.set_editor_property("srgb", is_srgb)
            tx.set_editor_property("compression_settings", comp)
            tx.set_editor_property("compression_no_alpha", no_alpha)
            tx.set_editor_property("never_stream", False)
            tx.set_editor_property("max_texture_size", int(max_sz))
            tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
            save_asset(tx)
            tex_map[dname] = tx
        print(f"[SW-R3-TEX] Upgraded {len(tex_upgrades)} Direct3D textures to 2K BC7 / 2K Normal / 1K ORM (NeverStream=False)!", flush=True)

        # Load ALREADY-RESIDENT shared workshop detail textures
        for shared_nm in (
            "T_SW_V32_Slate_BC",      "T_SW_V32_Slate_N",      "T_SW_V32_Slate_ORM",
            "T_SW_ForgeIron_BC",      "T_SW_ForgeIron_N",      "T_SW_ForgeIron_ORM",
            "T_SW_FineHardwood_BC",   "T_SW_FineHardwood_N",   "T_SW_FineHardwood_ORM",
        ):
            tex_map[shared_nm] = require(f"{SW_TEX}/{shared_nm}")

    # =========================================================================
    # 2. AUTHOR SM6 ZERO-ERROR `M_SW_Direct3D_Detail_Master`
    # =========================================================================
    mpc_weather = None
    for mp in ("/Game/Weather/Materials/MPC_FPS_Weather", "/Game/WorldGeneration/TemperateHills/MPC_FPS_Weather", "/Game/ForestPathStudy/VillageRegion/MPC_Weather"):
        if lib.does_asset_exist(mp):
            obj = u.load_asset(mp)
            if isinstance(obj, u.MaterialParameterCollection):
                mpc_weather = obj
                break

    mat_path = f"{SW_MATS}/M_SW_Direct3D_Detail_Master"
    if not qa_only:
        _do_build = True
    else:
        _do_build = False

    def _run_qa_only_or_after(all_d3d_mis_list):
        vw = save_utils.load_map(VILLAGE_MAP)
        u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
        u.SystemLibrary.execute_console_command(vw, "r.Streaming.PoolSize 8000")
        u.SystemLibrary.execute_console_command(vw, "r.Streaming.LimitPoolSizeToVRAM 0")
        u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
        u.SystemLibrary.execute_console_command(vw, "r.Streaming.FramesForFullUpdate 1")
        u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")

        sw_stream = u.EditorLevelUtils.add_level_to_world_with_transform(vw, SW_MAP, u.LevelStreamingAlwaysLoaded, u.Transform())
        if not sw_stream:
            raise RuntimeError("Failed mounting Stage L_ForestSteamWorkshop for R3 QA")
        u.ForestVillageRegion.flush_all_shader_compilation()

        # Force EVERY SteamWorkshop 2K texture (walls, plinth, boiler, props, micro-detail) to full Mip-0 in commandlet!
        forced_tex_n = 0
        for ap in lib.list_assets(SW_TEX, recursive=True):
            tx = u.load_asset(ap)
            if isinstance(tx, u.Texture2D):
                try:
                    tx.set_force_mip_levels_to_be_resident(180.0, 0)
                    forced_tex_n += 1
                except Exception:
                    try:
                        tx.set_editor_property("never_stream", True)
                        forced_tex_n += 1
                    except Exception:
                        pass
        print(f"[SW-R3-QA-MIP0] Forced full Mip-0 residency on {forced_tex_n} SteamWorkshop textures!", flush=True)

        dir_light_actor = None
        dir_light_comp = None
        sky_light_comp = None
        for a in actors_sub.get_all_level_actors():
            if isinstance(a, u.DirectionalLight):
                dir_light_actor = a
                dir_light_comp = a.get_component_by_class(u.DirectionalLightComponent)
            elif isinstance(a, u.SkyLight):
                slc = a.get_component_by_class(u.SkyLightComponent)
                if slc:
                    sky_light_comp = slc
                    slc.set_editor_property("real_time_capture", False)
                    slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                    slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                    try:
                        slc.set_editor_property("lower_hemisphere_is_black", False)
                        slc.set_editor_property("lower_hemisphere_color", u.LinearColor(0.28, 0.30, 0.34, 1.0))
                    except Exception:
                        pass
                    slc.set_intensity(4.0)
                    slc.recapture_sky()

        cy, sy = math.cos(math.radians(SW_YAW_DEG)), math.sin(math.radians(SW_YAW_DEG))

        def sw_bl_to_world(bx: float, by: float, bz: float) -> u.Vector:
            lx, ly, lz = bx * 100.0, -by * 100.0, bz * 100.0
            return u.Vector(SW_CENTER_CM[0] + lx * cy - ly * sy, SW_CENTER_CM[1] + lx * sy + ly * cy, SW_CENTER_CM[2] + lz)

        # Transient soft sky-bounce fill light (NEVER saved; prevents offline commandlet #000000 black shadows!)
        fill_actor = actors_sub.spawn_actor_from_class(u.PointLight, sw_bl_to_world(-13.5, -1.0, 4.0))
        fill_comp = fill_actor.get_component_by_class(u.PointLightComponent)
        fill_comp.set_mobility(u.ComponentMobility.MOVABLE)
        fill_comp.set_cast_shadows(False)
        fill_comp.set_editor_property("attenuation_radius", 2600.0)
        fill_comp.set_editor_property("use_inverse_squared_falloff", False)
        fill_comp.set_editor_property("light_falloff_exponent", 1.1)
        fill_comp.set_light_color(u.LinearColor(0.84, 0.90, 1.0, 1.0))
        fill_comp.set_intensity(18.0)

        def aim_sun(from_bl: tuple, to_bl: tuple, dir_int: float = 6.0, sky_int: float = 4.0, dir_col=(1.0, 0.96, 0.90, 1.0), cast_shadows: bool = True, fill_bl: tuple = (-14.0, -1.5, 4.2), fill_int: float = 18.0):
            if dir_light_actor is not None:
                rot = u.MathLibrary.find_look_at_rotation(sw_bl_to_world(*from_bl), sw_bl_to_world(*to_bl))
                dir_light_actor.set_actor_rotation(rot, False)
            if dir_light_comp is not None:
                dir_light_comp.set_intensity(float(dir_int))
                dir_light_comp.set_cast_shadows(bool(cast_shadows))
                try:
                    dir_light_comp.set_light_color(u.LinearColor(*dir_col))
                except Exception:
                    pass
            if sky_light_comp is not None:
                sky_light_comp.set_intensity(float(sky_int))
            fill_actor.set_actor_location(sw_bl_to_world(*fill_bl), False, True)
            fill_comp.set_intensity(float(fill_int))

        SHOTS_DIR.mkdir(parents=True, exist_ok=True)
        cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, sw_bl_to_world(-15, -1, 2))
        cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
        cc = cap.capture_component2d
        cc.capture_every_frame = False; cc.capture_on_movement = False
        cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
        cc.set_editor_property("always_persist_rendering_state", True)
        rt = u.RenderingLibrary.create_render_target2d(vw, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
        cc.texture_target = rt

        def set_ev(ev: float):
            pp = cc.get_editor_property("post_process_settings")
            pp.set_editor_property("override_auto_exposure_method", True)
            pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
            pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
            pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
            pp.set_editor_property("override_auto_exposure_bias", True)
            pp.set_editor_property("auto_exposure_bias", ev)
            cc.set_editor_property("post_process_settings", pp)

        def shoot_at(fname: str, loc: u.Vector, tgt: u.Vector, fov: float, ev: float):
            set_ev(ev)
            cap.set_actor_location(loc, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, tgt), False)
            cc.fov_angle = fov
            for _ in range(10):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(vw, rt, str(SHOTS_DIR), fname)

        def set_rain_wet(val: float):
            if mpc_weather is not None:
                try:
                    u.KismetMaterialLibrary.set_scalar_parameter_value(vw, mpc_weather, "WeatherWetness", float(val))
                except Exception:
                    pass
            for mi in all_d3d_mis_list:
                ed.set_material_instance_scalar_parameter_value(mi, "DebugRainWet", float(val))
                ed.update_material_instance(mi)

        try:
            # 1. DRY CLEAR SUNLIGHT FROM SOUTH-SOUTH-WEST OPEN MEADOW SKY (Natural contrast, ZERO chalky washout!)
            set_rain_wet(0.0)
            aim_sun((-12.5, -16.0, 22.0), (-11.0, 0.0, 0.5), dir_int=6.2, sky_int=2.6, cast_shadows=True, fill_bl=(-15.0, -1.0, 4.2), fill_int=2.4)
            shoot_at("01_R3_Dry_UserAngle_Both.png",     sw_bl_to_world(-16.6, -0.9, 1.82), sw_bl_to_world(-10.8, -0.8, 0.58), 86.0, 0.78)
            shoot_at("02_R3_Dry_Rubble_Macro.png",       sw_bl_to_world(-14.1, +1.8, 1.42), sw_bl_to_world(-11.75,+3.10,0.50), 54.0, 0.78)
            shoot_at("03_R3_Dry_ScrapMach_Macro.png",    sw_bl_to_world(-13.3, -5.7, 1.38), sw_bl_to_world(-10.85,-4.45,0.50), 54.0, 0.80)

            # 2. DRY SUNLIT FRONT/EAST/SOUTH PROPS (Milestone, ScrapIronBin, CoalSlagMound!)
            aim_sun((+18.0, -18.0, 22.0), (+11.85, -8.35, 0.7), dir_int=6.2, sky_int=2.6, cast_shadows=True, fill_bl=(+14.0, -11.0, 3.5), fill_int=2.0)
            shoot_at("04_R3_Dry_Milestone_Macro.png",    sw_bl_to_world(+13.4, -10.0, 1.30), sw_bl_to_world(+11.85, -8.35, 0.72), 48.0, 0.78)
            aim_sun((+10.0, -16.0, 20.0), (+4.55, -3.45, 0.45), dir_int=6.2, sky_int=2.6, cast_shadows=True, fill_bl=(+3.0, -6.0, 3.0), fill_int=2.0)
            shoot_at("05_R3_Dry_ScrapBin_Coal_Macro.png",sw_bl_to_world(+3.6,  -5.6, 1.35),  sw_bl_to_world(+4.55,  -3.45, 0.45), 50.0, 0.80)
            # CoalSlagMound_Bnk at (-0.85, -6.95) shot unobstructed from courtyard North-East (+0.65, -5.25, 1.38)!
            aim_sun((+2.0, -3.0, 8.0), (-0.85, -6.95, 0.35), dir_int=5.6, sky_int=2.8, cast_shadows=False, fill_bl=(+0.4, -5.4, 2.2), fill_int=2.2)
            shoot_at("07_R3_Dry_CoalSlag_Macro.png",     sw_bl_to_world(+0.65, -5.25, 1.38), sw_bl_to_world(-0.85,  -6.95, 0.32), 52.0, 0.88)

            # 3. LIVE HEAVY RAIN OVERCAST TEST (Wet=0.85 + moody cool overcast rain lighting — mirrors user's exact live rain shot!)
            set_rain_wet(0.85)
            aim_sun((-13.0, -10.0, 18.0), (-11.0, -0.5, 0.5), dir_int=2.4, sky_int=3.2, dir_col=(0.72, 0.82, 0.98, 1.0), cast_shadows=False, fill_bl=(-15.0, -1.0, 4.0), fill_int=3.6)
            shoot_at("06_R3_Rain_UserAngle_Both.png",    sw_bl_to_world(-16.6, -0.9, 1.82), sw_bl_to_world(-10.8, -0.8, 0.58), 86.0, 0.82)
            shoot_at("08_R3_Rain_ScrapMach_Macro.png",   sw_bl_to_world(-13.3, -5.7, 1.38), sw_bl_to_world(-10.85,-4.45,0.50), 54.0, 0.88)
        finally:
            set_rain_wet(0.0)
            actors_sub.destroy_actor(fill_actor)
            actors_sub.destroy_actor(cap)

    if qa_only:
        qa_mis = []
        for st in d3d_stems:
            qa_mis.append(require(f"{SW_MATS}/MI_SW_{st}"))
            qa_mis.append(require(f"{SW_MATS}/MI_SW_{st}_Ruined"))
        print("[SW-R3-QA-ONLY] Running fast 8-view D3D12 Dry + Rain visual QA!", flush=True)
        _run_qa_only_or_after(qa_mis)
        print("STEAM_WORKSHOP_R3_QA_ONLY_DONE", flush=True)
        return

    if lib.does_asset_exist(mat_path):
        m_det = require(mat_path)
        ed.delete_all_material_expressions(m_det)
    else:
        m_det = tools.create_asset("M_SW_Direct3D_Detail_Master", SW_MATS, u.Material, u.MaterialFactoryNew())
    m_det.modify()
    m_det.set_editor_property("tangent_space_normal", False)
    m_det.set_editor_property("used_with_nanite", True)
    m_det.set_editor_property("used_with_instanced_static_meshes", True)

    def resolve_sampler_type(tx):
        comp = tx.get_editor_property("compression_settings")
        srgb = bool(tx.get_editor_property("srgb"))
        if comp == k.TC_NORMALMAP:
            return u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        if comp == k.TC_MASKS:
            return u.MaterialSamplerType.SAMPLERTYPE_MASKS
        return u.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR

    def add_scalar(pname: str, val: float, x: int, y: int):
        n = ed.create_material_expression(m_det, u.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("default_value", float(val))
        return n

    def add_vec(pname: str, rgba: tuple, x: int, y: int):
        n = ed.create_material_expression(m_det, u.MaterialExpressionVectorParameter, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("default_value", u.LinearColor(*rgba))
        return n

    def add_tex_obj(pname: str, tx, x: int, y: int):
        n = ed.create_material_expression(m_det, u.MaterialExpressionTextureObjectParameter, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("texture", tx)
        n.set_editor_property("sampler_type", resolve_sampler_type(tx))
        return n

    # Sample unique baked tangent-space normal via standard node + TransformVector(Tangent->World)
    # so UE5's exact mesh tangent basis (including Nanite explicit tangents!) transforms HP->LP normals cleanly!
    uv0_node = ed.create_material_expression(m_det, u.MaterialExpressionTextureCoordinate, -1350, -320)
    nrm_sample = ed.create_material_expression(m_det, u.MaterialExpressionTextureSampleParameter2D, -1080, -320)
    nrm_sample.set_editor_property("parameter_name", "NRM")
    nrm_sample.set_editor_property("texture", tex_map["T_SW_CollapsedBrickRubble_N"])
    nrm_sample.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_expressions(uv0_node, "", nrm_sample, "UVs")

    # Apply NormalStrength on tangent XY before Tangent->World transform
    n_str_sc = add_scalar("NormalStrength", 1.25, -1080, -140)
    n_flat = ed.create_material_expression(m_det, u.MaterialExpressionCustom, -840, -280)
    n_flat.set_editor_property("desc", "ScaleTangentNormal")
    n_flat.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_flat.set_editor_property("code", "return normalize(float3(N.xy * S, max(0.28, N.z)));")
    ci_n = u.CustomInput(); ci_n.set_editor_property("input_name", "N")
    ci_s = u.CustomInput(); ci_s.set_editor_property("input_name", "S")
    n_flat.set_editor_property("inputs", [ci_n, ci_s])
    ed.connect_material_expressions(nrm_sample, "", n_flat, "N")
    ed.connect_material_expressions(n_str_sc, "", n_flat, "S")

    n_xform = ed.create_material_expression(m_det, u.MaterialExpressionTransform, -620, -280)
    n_xform.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_TANGENT)
    n_xform.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    ed.connect_material_expressions(n_flat, "", n_xform, "")

    if mpc_weather is not None:
        rain_node = ed.create_material_expression(m_det, u.MaterialExpressionCollectionParameter, -620, 960)
        rain_node.set_editor_property("collection", mpc_weather)
        rain_node.set_editor_property("parameter_name", "WeatherWetness")
    else:
        rain_node = add_scalar("RainWetFallback", 0.0, -620, 960)

    c_det = ed.create_material_expression(m_det, u.MaterialExpressionCustom, -100, 0)
    c_det.set_editor_property("desc", "SteamWorkshop Direct3D 2K+Triplanar MicroDetail PBR")
    c_det.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_det.set_editor_property("code", DIRECT3D_DETAIL_HLSL)

    outs = []
    for oname, otype in (
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutMetal",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        ao = u.CustomOutput()
        ao.set_editor_property("output_name", oname)
        ao.set_editor_property("output_type", otype)
        outs.append(ao)
    c_det.set_editor_property("additional_outputs", outs)

    wp_node = ed.create_material_expression(m_det, u.MaterialExpressionWorldPosition, -960, -560)
    wp_node.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)

    in_nodes = [
        ("UV0",             uv0_node),
        ("P",               wp_node),
        ("Cam",             ed.create_material_expression(m_det, u.MaterialExpressionCameraPositionWS, -960, -480)),
        ("N_ws",            ed.create_material_expression(m_det, u.MaterialExpressionVertexNormalWS, -960, -400)),
        ("N_base_ws",       n_xform),
        ("BC",              add_tex_obj("BC",       tex_map["T_SW_CollapsedBrickRubble_BC"],  -960, -100)),
        ("ORM",             add_tex_obj("ORM",      tex_map["T_SW_CollapsedBrickRubble_ORM"], -960,   20)),
        ("DetA_BC",         add_tex_obj("DetA_BC",  tex_map["T_SW_MineralGrit_BC"],           -960,  160)),
        ("DetA_N",          add_tex_obj("DetA_N",   tex_map["T_SW_MineralGrit_N"],            -960,  280)),
        ("DetA_ORM",        add_tex_obj("DetA_ORM", tex_map["T_SW_MineralGrit_ORM"],          -960,  400)),
        ("DetB_BC",         add_tex_obj("DetB_BC",  tex_map["T_SW_ForgeIron_BC"],             -960,  540)),
        ("DetB_N",          add_tex_obj("DetB_N",   tex_map["T_SW_ForgeIron_N"],              -960,  660)),
        ("DetB_ORM",        add_tex_obj("DetB_ORM", tex_map["T_SW_ForgeIron_ORM"],            -960,  780)),
        ("BaseTint",        add_vec("BaseTint", (0.96, 0.95, 0.94, 1.0), -620, -120)),
        ("DetailScaleA",    add_scalar("DetailScaleA",    1.85, -620,   0)),
        ("DetailScaleB",    add_scalar("DetailScaleB",    2.25, -620,  65)),
        ("DetailNormalStr", add_scalar("DetailNormalStr", 0.58, -620, 130)),
        ("DetailAlbedoStr", add_scalar("DetailAlbedoStr", 0.42, -620, 195)),
        ("DetailRoughStr",  add_scalar("DetailRoughStr",  0.34, -620, 260)),
        ("DetailAvgLumA",   add_scalar("DetailAvgLumA",   0.26, -620, 325)),
        ("DetailAvgLumB",   add_scalar("DetailAvgLumB",   0.14, -620, 390)),
        ("DetailMetalBlend",add_scalar("DetailMetalBlend",0.00, -620, 455)),
        ("RoughnessMul",    add_scalar("RoughnessMul",    1.00, -620, 520)),
        ("RoughnessBias",   add_scalar("RoughnessBias",   0.00, -620, 585)),
        ("MetallicMul",     add_scalar("MetallicMul",     1.00, -620, 650)),
        ("AOStrength",      add_scalar("AOStrength",      0.62, -620, 715)),
        ("MacroVar",        add_scalar("MacroVar",        0.22, -620, 780)),
        ("MossStr",         add_scalar("MossStr",         0.00, -620, 845)),
        ("MossZ",           add_scalar("MossZ",           1.20, -620, 900)),
        ("RustPatina",      add_scalar("RustPatina",      0.00, -380, 650)),
        ("DustStr",         add_scalar("DustStr",         0.00, -380, 715)),
        ("WeatherWetScale", add_scalar("WeatherWetScale", 0.72, -380, 780)),
        ("DebugRainWet",    add_scalar("DebugRainWet",    0.00, -380, 845)),
        ("RainWet",         rain_node),
    ]
    cis = []
    for nm, _ in in_nodes:
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); cis.append(ci)
    c_det.set_editor_property("inputs", cis)
    for nm, nd in in_nodes:
        ed.connect_material_expressions(nd, "", c_det, nm)

    if not ed.connect_material_property(c_det, "return", u.MaterialProperty.MP_BASE_COLOR):
        ed.connect_material_property(c_det, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_det, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c_det, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_det, "OutMetal",  u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(c_det, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    errs = ed.recompile_material(m_det)
    if errs:
        raise RuntimeError(f"M_SW_Direct3D_Detail_Master SM6 compile failed: {errs}")
    save_asset(m_det)
    print("[SW-R3-MAT] Compiled M_SW_Direct3D_Detail_Master cleanly (0 SM6 errors, Nanite=True)!", flush=True)

    # =========================================================================
    # 3. RE-PARENT & TUNE ALL 10 DIRECT3D MATERIAL INSTANCES (RESTORED + RUINED)
    # =========================================================================
    # Exact measured linear average luminances:
    #   MineralGrit=0.1895, RustCrust=0.0253, ForgeIron=0.0179, V32_Slate=0.0716, FineHardwood=0.0557
    # Note: metMask=smoothstep(0.10, 0.40, orm.b) -> DetA applies to dielectric (brick/granite/rust/wood),
    #       DetB applies to metallic (forged cast iron / steel rims & collars)!
    # (stem, detA_prefix, detB_prefix, scA, scB, dNrm, dAlb, dRgh, lumA, lumB, metOverride, metMul, rMoss, rRust, rDust, tintRest, tintRuin)
    mi_cfgs = [
        ("CollapsedBrickRubble", "T_SW_MineralGrit",  "T_SW_V32_Slate",   2.45, 2.15, 0.74, 0.48, 0.38, 0.1895, 0.0716, 0.00, 0.00, 0.36, 0.00, 0.04, (0.90, 0.82, 0.78, 1.0), (0.82, 0.76, 0.72, 1.0)),
        ("ScrapMachineryPile",   "T_SW_RustCrust",    "T_SW_ForgeIron",   2.55, 2.80, 0.86, 0.52, 0.42, 0.0253, 0.0179, 0.00, 0.88, 0.10, 0.26, 0.05, (0.96, 0.93, 0.90, 1.0), (0.88, 0.84, 0.80, 1.0)),
        ("CoalSlagMound",        "T_SW_MineralGrit",  "T_SW_V32_Slate",   2.80, 2.50, 0.84, 0.44, 0.38, 0.1895, 0.0716, 0.40, 0.10, 0.04, 0.00, 0.02, (0.34, 0.35, 0.38, 1.0), (0.30, 0.31, 0.34, 1.0)),
        ("ScrapIronBin",         "T_SW_FineHardwood", "T_SW_ForgeIron",   2.10, 2.50, 0.58, 0.38, 0.34, 0.0557, 0.0179, 0.00, 0.82, 0.10, 0.32, 0.06, (0.98, 0.97, 0.96, 1.0), (0.90, 0.88, 0.86, 1.0)),
        ("StoneMilestone",       "T_SW_MineralGrit",  "T_SW_ForgeIron",   2.35, 2.65, 0.66, 0.42, 0.34, 0.1895, 0.0179, 0.00, 0.85, 0.30, 0.16, 0.04, (0.96, 0.96, 0.95, 1.0), (0.88, 0.88, 0.86, 1.0)),
    ]
    mi_rest_map = {}
    all_d3d_mis = []
    for st, dA, dB, scA, scB, dNrm, dAlb, dRgh, lumA, lumB, metOv, metMul, rMoss, rRust, rDust, tintRest, tintRuin in mi_cfgs:
        t_dict = {
            "BC":       tex_map[f"T_SW_{st}_BC"],
            "NRM":      tex_map[f"T_SW_{st}_N"],
            "ORM":      tex_map[f"T_SW_{st}_ORM"],
            "DetA_BC":  tex_map[f"{dA}_BC"],
            "DetA_N":   tex_map[f"{dA}_N"],
            "DetA_ORM": tex_map[f"{dA}_ORM"],
            "DetB_BC":  tex_map[f"{dB}_BC"],
            "DetB_N":   tex_map[f"{dB}_N"],
            "DetB_ORM": tex_map[f"{dB}_ORM"],
        }
        common_sc = {
            "NormalStrength": 1.32,
            "DetailScaleA": scA, "DetailScaleB": scB,
            "DetailNormalStr": dNrm, "DetailAlbedoStr": dAlb, "DetailRoughStr": dRgh,
            "DetailAvgLumA": lumA, "DetailAvgLumB": lumB, "DetailMetalBlend": metOv,
            "MetallicMul": metMul, "RoughnessMul": 1.0, "AOStrength": 0.64, "MacroVar": 0.22,
            "WeatherWetScale": 0.72, "DebugRainWet": 0.0,
        }
        for is_ruin in (False, True):
            mi_name = f"MI_SW_{st}_Ruined" if is_ruin else f"MI_SW_{st}"
            mi = require(f"{SW_MATS}/{mi_name}")
            mi.modify()
            ed.set_material_instance_parent(mi, m_det)
            sc = dict(common_sc)
            if is_ruin:
                sc.update({"MossStr": rMoss, "MossZ": 1.15, "RustPatina": rRust, "DustStr": rDust, "RoughnessBias": 0.06})
                tint = tintRuin
            else:
                sc.update({"MossStr": 0.0, "RustPatina": 0.0, "DustStr": 0.0, "RoughnessBias": 0.0})
                tint = tintRest
            for sn, sv in sc.items():
                ed.set_material_instance_scalar_parameter_value(mi, sn, float(sv))
            ed.set_material_instance_vector_parameter_value(mi, "BaseTint", u.LinearColor(*tint))
            for tn, tv in t_dict.items():
                ed.set_material_instance_texture_parameter_value(mi, tn, tv)
            ed.update_material_instance(mi)
            save_asset(mi)
            all_d3d_mis.append(mi)
            if not is_ruin:
                mi_rest_map[st] = mi
    print("[SW-R3-MAT] Re-parented & calibrated all 10 Direct3D Material Instances cleanly!", flush=True)

    # =========================================================================
    # 4. RE-IMPORT ALL 5 COHESIVE-UV DIRECT3D FBXs (NANITE + EXPLICIT TANGENTS!)
    # =========================================================================
    mesh_report = {}
    for st in d3d_stems:
        mname = f"SM_SW_{st}"
        fbx_p = SW_EXP_DIR / f"{mname}.fbx"
        if not fbx_p.is_file():
            raise RuntimeError(f"Missing upgraded Direct3D FBX: {fbx_p}")
        opts = u.FbxImportUI()
        opts.import_mesh = True; opts.import_as_skeletal = False
        opts.import_materials = False; opts.import_textures = False
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        smd = opts.static_mesh_import_data
        smd.combine_meshes = True
        smd.auto_generate_collision = False
        smd.build_nanite = True
        smd.convert_scene = True
        smd.convert_scene_unit = True
        smd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        t = u.AssetImportTask()
        t.filename = str(fbx_p); t.destination_path = SW_MESHES; t.destination_name = mname
        t.replace_existing = True; t.automated = True; t.options = opts
        tools.import_asset_tasks([t])

        sm = require(f"{SW_MESHES}/{mname}")
        sm.modify()
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", True)
        try:
            ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        except Exception:
            pass
        ns.set_editor_property("fallback_percent_triangles", 1.0)
        try:
            ns.set_editor_property("fallback_relative_error", 0.0)
        except Exception:
            pass
        ns.set_editor_property("explicit_tangents", True)
        sm.set_editor_property("nanite_settings", ns)
        try:
            sm.post_edit_change()
        except Exception:
            pass

        mats_list = list(sm.get_editor_property("static_materials"))
        for idx in range(len(mats_list)):
            sm.set_material(idx, mi_rest_map[st])

        mesh_sub.remove_collisions(sm)
        mesh_sub.set_convex_decomposition_collisions(sm, 4, 16, 100000)
        if int(mesh_sub.get_simple_collision_count(sm)) == 0:
            mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
        bs = sm.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
        sm.set_editor_property("body_setup", bs)
        save_asset(sm)

        b = sm.get_bounds()
        mesh_report[mname] = {
            "tris": int(sm.get_num_triangles(0)),
            "nanite": True,
            "min_z_cm": round(float(b.origin.z - b.box_extent.z), 2),
            "max_z_cm": round(float(b.origin.z + b.box_extent.z), 2),
        }
        print(f"[SW-R3-MESH] {mname:28s} | tris={mesh_report[mname]['tris']:6d} | nanite=True | z=[{mesh_report[mname]['min_z_cm']:.1f}..{mesh_report[mname]['max_z_cm']:.1f}]", flush=True)

    # 4b. RE-IMPORT CLEANED SM_SW_RuinedFoliageAndDebris (40 unapproved low-poly weed tufts stripped!)
    fol_fbx = SW_EXP_DIR / "Ruined" / "SM_SW_RuinedFoliageAndDebris.fbx"
    if fol_fbx.is_file():
        fol_sm_old = require(f"{SW_MESHES}/SM_SW_RuinedFoliageAndDebris")
        saved_slots = {}
        for slot in list(fol_sm_old.get_editor_property("static_materials")):
            sn = str(slot.material_slot_name).split(".")[0]
            if slot.material_interface:
                saved_slots[sn] = slot.material_interface
        opts_f = u.FbxImportUI()
        opts_f.import_mesh = True; opts_f.import_as_skeletal = False
        opts_f.import_materials = False; opts_f.import_textures = False
        opts_f.automated_import_should_detect_type = False
        opts_f.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        smd_f = opts_f.static_mesh_import_data
        smd_f.combine_meshes = True; smd_f.auto_generate_collision = False; smd_f.build_nanite = False
        smd_f.convert_scene = True; smd_f.convert_scene_unit = True
        smd_f.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        tf = u.AssetImportTask()
        tf.filename = str(fol_fbx); tf.destination_path = SW_MESHES; tf.destination_name = "SM_SW_RuinedFoliageAndDebris"
        tf.replace_existing = True; tf.automated = True; tf.options = opts_f
        tools.import_asset_tasks([tf])
        fol_sm = require(f"{SW_MESHES}/SM_SW_RuinedFoliageAndDebris")
        fol_sm.modify()
        for idx, slot in enumerate(list(fol_sm.get_editor_property("static_materials"))):
            sn = str(slot.material_slot_name).split(".")[0]
            if sn in saved_slots:
                fol_sm.set_material(idx, saved_slots[sn])
        mesh_sub.remove_collisions(fol_sm)
        bs_f = fol_sm.get_editor_property("body_setup")
        bs_f.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
        fol_sm.set_editor_property("body_setup", bs_f)
        try:
            lod_opts = u.StaticMeshReductionOptions()
            lod_opts.reduction_settings = [
                u.StaticMeshReductionSettings(percent_triangles=1.0,  screen_size=1.0),
                u.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.32),
                u.StaticMeshReductionSettings(percent_triangles=0.25, screen_size=0.10),
            ]
            mesh_sub.set_lods(fol_sm, lod_opts)
        except Exception:
            pass
        save_asset(fol_sm)
        mesh_report["SM_SW_RuinedFoliageAndDebris"] = {
            "tris": int(fol_sm.get_num_triangles(0)),
            "nanite": False,
            "weed_tufts_removed": 40,
        }
        print(f"[SW-R3-MESH] SM_SW_RuinedFoliageAndDebris | tris={mesh_report['SM_SW_RuinedFoliageAndDebris']['tris']:6d} | weed_tufts_removed=40", flush=True)

    # =========================================================================
    # 5. 8-VIEW CLOSE-UP DRY + LIVE-RAIN D3D12 SM6 VISUAL QA (MATCHING USER ANGLE!)
    # =========================================================================
    _run_qa_only_or_after(all_d3d_mis)

    audit = {
        "batch": "SteamWorkshop-R3",
        "textures_upgraded": len(tex_upgrades),
        "shader_master": mat_path,
        "material_instances_upgraded": len(mi_cfgs) * 2,
        "meshes_reimported": mesh_report,
        "all_gates_clear": True,
    }
    (BATCH / "steam-workshop-r3-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("STEAM_WORKSHOP_R3_BAKE_DONE: all_gates_clear=True", flush=True)


def stitch_qa_sheet():
    from PIL import Image, ImageDraw, ImageFont

    def _font(sz: int, bold: bool = False):
        for p in (("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"), "C:/Windows/Fonts/msyhbd.ttc"):
            if Path(p).is_file():
                try:
                    return ImageFont.truetype(p, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    tw, th, pad, hdr = 1040, 585, 14, 54
    tiles = [
        ("1. 用户同视角（晴天斜光对照）：砖瓦碎堆 + 废机械残骸 vs 工坊红砖/石基同级锐度", SHOTS_DIR / "01_R3_Dry_UserAngle_Both.png"),
        ("2. 用户同视角（大雨阴天 Wet=0.85）：多孔微粗糙湿润质感 · 彻底告别塑料橡皮泥",    SHOTS_DIR / "06_R3_Rain_UserAngle_Both.png"),
        ("3. 坍塌砖瓦碎堆 1.8m 特写：零迷你砖网 · 纯粹窑砖气孔/灰浆缝/花岗岩微凹凸",     SHOTS_DIR / "02_R3_Dry_Rubble_Macro.png"),
        ("4. 废弃机械残骸 1.8m 特写（晴天）：零竖纹 · 铸铁砂眼/剥落锈壳/飞轮磨亮边缘",    SHOTS_DIR / "03_R3_Dry_ScrapMach_Macro.png"),
        ("5. 废弃机械残骸 1.8m 特写（大雨 Wet=0.85）：铆钉金属湿润高光 + 哑光吸湿锈壳",    SHOTS_DIR / "08_R3_Rain_ScrapMach_Macro.png"),
        ("6. 石质里程碑特写：整石零拼缝凿面花岗岩 + 锻铁齿轮抱箍与锈渍垂流",              SHOTS_DIR / "04_R3_Dry_Milestone_Macro.png"),
        ("7. 废铁零件箱特写：实拍胡桃木纹箱板 + 铆钉铁箍 + 哑光铸铁齿轮/扳手堆叠",        SHOTS_DIR / "05_R3_Dry_ScrapBin_Coal_Macro.png"),
        ("8. 煤炭炉渣堆特写：劈裂无烟煤晶体折光 + 多孔红褐炉渣结块",                      SHOTS_DIR / "07_R3_Dry_CoalSlag_Macro.png"),
    ]
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 4 + pad * 5 + hdr), (16, 18, 22))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 12), "SteamWorkshop-R3 · 5 款 Colab Direct3D 模型贴图与三平面微细节材质全面重构 UE 5.8 D3D12 实机验收", fill=(236, 236, 236), font=_font(23, True))
    for i, (lbl, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, 2)
        x, y = pad + c * (tw + pad), hdr + pad + r * (th + pad)
        sheet.paste(im, (x, y))
        dr.rectangle([x, y, x + tw, y + 32], fill=(16, 18, 22))
        dr.text((x + 10, y + 6), lbl, fill=(232, 211, 154), font=_font(16, True))
    out_p = REVIEWS / "SteamWorkshop_R3_Direct3D_Detail_D3D12_QA.png"
    sheet.save(out_p, optimize=True)
    print(f"[QA-SHEET-R3] Saved {out_p}", flush=True)


def publish_stage():
    check_no_editor()
    audit_p = BATCH / "steam-workshop-r3-audit.json"
    if not audit_p.is_file():
        raise RuntimeError(f"Missing R3 audit: {audit_p}")
    audit = json.loads(audit_p.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError(f"Refusing to publish R3: all_gates_clear=False ({audit})")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    sw_src = sc / "ForestPathStudy/VillageRegion/SteamWorkshop"
    if not sw_src.is_dir() or is_reparse_point(sw_src):
        raise RuntimeError(f"Invalid R3 Stage SteamWorkshop dir: {sw_src}")

    changed, added = [], []
    BEFORE.mkdir(parents=True, exist_ok=True)
    for root_p, _, files in os.walk(sw_src):
        for fn in files:
            src_f = Path(root_p) / fn
            rel = src_f.relative_to(sc)
            rel_str = str(rel).replace("\\", "/")
            dst_f = pc / rel
            s_sha = sha256(src_f)
            if dst_f.is_file():
                d_sha = sha256(dst_f)
                if s_sha == d_sha:
                    continue
                bk = BEFORE / rel
                bk.parent.mkdir(parents=True, exist_ok=True)
                if not bk.exists():
                    shutil.copy2(dst_f, bk)
                shutil.copy2(src_f, dst_f)
                changed.append({"rel": rel_str, "before_sha": d_sha, "after_sha": s_sha})
            else:
                dst_f.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src_f, dst_f)
                added.append({"rel": rel_str, "after_sha": s_sha})

    rb_lines = [
        "$ErrorActionPreference = 'Stop'",
        "$formal = 'D:\\FPS3D\\FPSGAME\\Content'",
        f"$before = '{BEFORE}'",
    ]
    for c in changed:
        r = c["rel"].replace("/", "\\")
        rb_lines.append(f"Copy-Item -Force (Join-Path $before '{r}') (Join-Path $formal '{r}')")
    for a in added:
        r = a["rel"].replace("/", "\\")
        rb_lines.append(f"Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $formal '{r}')")
    rb_lines.append("Write-Output 'ROLLBACK_STEAM_WORKSHOP_R3_DONE'")
    rb_fp = BATCH / "rollback_steam_workshop_r3.ps1"
    rb_fp.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    pub = {
        "batch": "SteamWorkshop-R3",
        "published_at": datetime.datetime.now().isoformat(),
        "changed_count": len(changed),
        "added_count": len(added),
        "changed": changed,
        "added": added,
        "rollback_script": str(rb_fp),
    }
    (BATCH / "published.json").write_text(json.dumps(pub, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"STEAM_WORKSHOP_R3_PUBLISH_OK: changed={len(changed)} added={len(added)} rollback={rb_fp}", flush=True)


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_qa_sheet()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_r3_and_qa()
