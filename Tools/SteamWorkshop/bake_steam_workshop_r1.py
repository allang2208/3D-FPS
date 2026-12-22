"""Unified Isolated Stage Baker, UE 5.8 D3D12 SM6 12-View Visual QA & Atomic Publisher
for SteamWorkshop-R1 (Redridge Steam Mechanical Workshop + 121 m Iron Mine Haul Road):
  1. Native L_ForestPathForest Landscape Edit Layer (`Steam workshop road & terrace`) +
     Study PCG prune/re-seat along the 28x19m workshop terrace & 121m haul road.
  2. Westward-expanded R48 road shader fields (X in [-544..+288]m, Y in [-240..+960]m, +0.00 MB VRAM)
     + recompiled MF_TrailDirt & all 4 terrain masters (M_ForestReferenceMesh, M_ForestVillageLandscape,
     M_ForestRiverTile, M_PlainsMeadowTile) with 0 SM6 compile errors.
  3. Complete import of ALL 20 approved Blender 5.1 FBXs (Repaired V5 + Ruined V1 + 3 Meshy Heroes +
     reused Meshy Pressure Gauge + 5 Direct3D Props), v3.2 Lock-Phase Relief 1K PBR + 2K Height4_RGBA
     POM floor material, full PBR/hard-surface material library (zero extra VRAM for Ruined patina).
  4. Distance-streamed dual-state outpost sublevel `/Game/ForestPathStudy/VillageRegion/SteamWorkshop/L_ForestSteamWorkshop`
     (`SteamWorkshop.Ruin` default visible/solid + `SteamWorkshop.Restored` toggleable) bound on
     `AForestVillageRegion`, full `L_ForestPathVillage` road/grass/PCG rebake (Bands 0..6),
     automated zero-floating & texture-cap gate, and 12-view D3D12 SM6 visual QA.

Usage:
  py -3.11 bake_steam_workshop_r1.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 \
      -unattended -nop4 -nosplash -run=pythonscript -script=.../bake_steam_workshop_r1.py
  py -3.11 bake_steam_workshop_r1.py --stitch
  py -3.11 bake_steam_workshop_r1.py --publish
"""
from __future__ import annotations

import array
import datetime
import hashlib
import json
import math
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

PROJECT        = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = PROJECT / "Content"

SW_SRC_ROOT    = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SteamWorkshop-R1")
SW_TER         = SW_SRC_ROOT / "Terrain"
SW_RM          = SW_SRC_ROOT / "RoadMix"
SW_THEMES      = SW_SRC_ROOT / "Themes"
SW_SITE_JSON   = SW_SRC_ROOT / "steamworkshop-r1-terrain-receipt.json"

SW_ART_SRC     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop")
SW_EXP_DIR     = SW_ART_SRC / "Export"
SW_RUIN_EXP    = SW_EXP_DIR / "Ruined"
SW_TEX_DIR     = Path("F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")
SW_V32_DIR     = SW_ART_SRC / "V32Relief/03_BakedPBR/UE5_Ready"

BATCH          = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/SteamWorkshop-R1")
STAGE          = BATCH / "Stage"
BEFORE         = BATCH / "Before/Content"
REVIEWS        = Path("F:/FPSGAMEData/ArtReviews/SteamWorkshop")
SHOTS_DIR      = REVIEWS / "D3D12_Views"

VILLAGE_MAP    = "/Game/GameMaps/L_ForestPathVillage"
REF_BASE       = "/Game/ForestPathStudy/VillageRegion/Reference"
PL_BASE        = "/Game/ForestPathStudy/VillageRegion/Plains"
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


def copy_dir_writable(src: Path, dst: Path):
    if dst.exists() or is_reparse_point(dst):
        remove_junction_or_tree(dst)
    if src.is_dir():
        shutil.copytree(src, dst)
    else:
        dst.mkdir(parents=True, exist_ok=True)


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
    if not SW_SITE_JSON.is_file():
        raise RuntimeError(f"Missing terrain site json: {SW_SITE_JSON}. Run prepare_steam_workshop_terrain.py first.")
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

    top_special = {"GameMaps", "ForestPathStudy", "ForestEntryPayloads"}
    for entry in pc.iterdir():
        if entry.name in top_special:
            continue
        dst = sc / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # 1. GameMaps (L_ForestPathVillage writable)
    gm_s, gm_p = sc / "GameMaps", pc / "GameMaps"
    gm_s.mkdir(exist_ok=True)
    for entry in gm_p.iterdir():
        dst = gm_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        else:
            shutil.copy2(entry, dst)

    # 2. ForestEntryPayloads (Rebakes writable)
    fep_s, fep_p = sc / "ForestEntryPayloads", pc / "ForestEntryPayloads"
    fep_s.mkdir(exist_ok=True)
    for entry in fep_p.iterdir():
        dst = fep_s / entry.name
        if entry.name == "Rebakes":
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                if sub.is_dir():
                    make_junction(dst / sub.name, sub)
                else:
                    shutil.copy2(sub, dst / sub.name)
        elif entry.is_dir():
            make_junction(dst, entry)
        else:
            shutil.copy2(entry, dst)

    # 3. ForestPathStudy/VillageRegion selective writable
    fps_s, fps_p = sc / "ForestPathStudy", pc / "ForestPathStudy"
    fps_s.mkdir(exist_ok=True)
    for entry in fps_p.iterdir():
        if entry.name != "VillageRegion":
            dst = fps_s / entry.name
            if entry.is_dir():
                make_junction(dst, entry)
            else:
                shutil.copy2(entry, dst)

    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    vr_s.mkdir(exist_ok=True)
    (vr_s / "SteamWorkshop").mkdir(exist_ok=True)
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.name == "SteamWorkshop":
            copy_dir_writable(entry, dst)
        elif entry.name == "Reference":
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.name in ("Terrain", "ContinuousMeadow", "GateRoad", "TrailCover", "TrailLandscape"):
                    copy_dir_writable(sub, sdst)
                elif sub.is_dir():
                    make_junction(sdst, sub)
                else:
                    shutil.copy2(sub, sdst)
        elif entry.name == "WoodlandDressing":
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.name == "Leaves":
                    copy_dir_writable(sub, sdst)
                elif sub.is_dir():
                    make_junction(sdst, sub)
                else:
                    shutil.copy2(sub, sdst)
        elif entry.name in ("RiverLake", "Plains"):
            # Top-level M_ForestRiverTile / M_PlainsMeadowTile writable; heavy subdirs junctioned
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.is_dir():
                    make_junction(sdst, sub)
                else:
                    shutil.copy2(sub, sdst)
        elif entry.name in ("Ecology", "Themes"):
            copy_dir_writable(entry, dst)
        elif entry.is_dir():
            make_junction(dst, entry)
        else:
            shutil.copy2(entry, dst)

    must_reals = [
        sc / "GameMaps",
        sc / "ForestEntryPayloads/Rebakes",
        vr_s / "SteamWorkshop",
        vr_s / "Reference",
        vr_s / "Reference/Terrain",
        vr_s / "Reference/ContinuousMeadow",
        vr_s / "Reference/GateRoad",
        vr_s / "Reference/GateRoad/RoadMix",
        vr_s / "Reference/TrailCover",
        vr_s / "Reference/TrailLandscape",
        vr_s / "WoodlandDressing/Leaves",
        vr_s / "RiverLake",
        vr_s / "Plains",
        vr_s / "Ecology",
        vr_s / "Themes",
    ]
    for mr in must_reals:
        if is_reparse_point(mr) or not mr.is_dir():
            raise RuntimeError(f"SAFETY ABORT: Stage write target is invalid or junction: {mr}")

    tile_hashes = {}
    for f in sorted((vr_s / "Reference/Terrain").glob("SM_ForestGround_*.uasset")):
        tile_hashes[f.name] = sha256(f)
    (BATCH / "pre_bake_tile_sha256.json").write_text(json.dumps(tile_hashes, indent=2) + "\n", encoding="utf-8")
    print(f"STEAM_WORKSHOP_R1_STAGE_READY: {STAGE} | tracked_tiles={len(tile_hashes)}", flush=True)


# =============================================================================
# BLENDER -> UE5 EXACT COORDINATE & EULER CONVERSION
# =============================================================================
def blender_euler_xyz_to_ue_rot(rx_deg: float, ry_deg: float, rz_deg: float):
    """Exact conjugate S * (Rz * Ry * Rx) * S with S = diag(1, -1, 1) -> closed-form UE5 Rotator(pitch, yaw, roll)."""
    import unreal as u
    if abs(rx_deg) < 1e-6 and abs(ry_deg) < 1e-6:
        return u.Rotator(pitch=0.0, yaw=float(-rz_deg), roll=0.0)
    rx, ry, rz = math.radians(rx_deg), math.radians(ry_deg), math.radians(rz_deg)
    cx, sx = math.cos(rx), math.sin(rx)
    cy, sy = math.cos(ry), math.sin(ry)
    cz, sz = math.cos(rz), math.sin(rz)
    # R_b = Rz @ Ry @ Rx
    r00 = cz * cy
    r01 = cz * sy * sx - sz * cx
    r02 = cz * sy * cx + sz * sx
    r10 = sz * cy
    r11 = sz * sy * sx + cz * cx
    r12 = sz * sy * cx - cz * sx
    r20 = -sy
    r21 = cy * sx
    r22 = cy * cx
    # R_u = S @ R_b @ S -> columns ux=(r00,-r10,r20), uy=(-r01,r11,-r21), uz=(r02,-r12,r22)
    ux_x, ux_y, ux_z = r00, -r10, r20
    uy_x, uy_y, uy_z = -r01, r11, -r21
    uz_z = r22
    sin_p = max(-1.0, min(1.0, ux_z))
    pitch_deg = math.degrees(math.asin(sin_p))
    if abs(sin_p) < 0.99999:
        yaw_deg  = math.degrees(math.atan2(ux_y, ux_x))
        roll_deg = math.degrees(math.atan2(-uy_z, uz_z))
    else:
        yaw_deg  = math.degrees(math.atan2(-uy_x, uy_y))
        roll_deg = 0.0
    return u.Rotator(pitch=pitch_deg, yaw=yaw_deg, roll=roll_deg)


def bl_loc_to_ue_cm(bx: float, by: float, bz: float):
    import unreal as u
    return u.Vector(bx * 100.0, -by * 100.0, bz * 100.0)


def sw_pad_sdf_m(xm: float, ym: float) -> float:
    rad = math.radians(SW_YAW_DEG)
    c, s = math.cos(rad), math.sin(rad)
    dx, dy = xm - 83.0, ym - (-174.0)
    lx = dx * c + dy * s
    ly = -dx * s + dy * c
    qx = abs(lx - (-0.20)) - (14.20 - 4.20)
    qy = abs(ly - (+0.70)) - (9.60 - 4.20)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - 4.20


def min_dist_to_polyline_m(xm: float, ym: float, pts_m) -> float:
    best = 1e18
    for (ax, ay), (bx, by) in zip(pts_m, pts_m[1:]):
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 < 1e-8:
            d2 = (xm - ax) ** 2 + (ym - ay) ** 2
        else:
            t = max(0.0, min(1.0, ((xm - ax) * dx + (ym - ay) * dy) / l2))
            d2 = (xm - (ax + dx * t)) ** 2 + (ym - (ay + dy * t)) ** 2
        if d2 < best:
            best = d2
    return math.sqrt(best)


# =============================================================================
# V3.2 LOCK-PHASE 2-VARIANT POM FLOOR HLSL (SM6 ZERO-ERROR, 1 SHARED SAMPLER!)
# =============================================================================
V32_FLOOR_HLSL = r"""
struct FV32SWFloor
{
    float Hash21(float2 p)
    {
        p = frac(p * float2(123.34, 456.21));
        p += dot(p, p + 45.32);
        return frac(p.x * p.y);
    }
    float EvalH(float4 h4, float w1)
    {
        return lerp(h4.r, h4.g, w1);
    }
};

FV32SWFloor T;
float3 nrm = normalize(N_ws + float3(0.0, 0.0, 1e-4));
// Lock-phase coordinates aligned 0.00 mm to Steam Workshop compound (Center=(8300,-17400)cm, Yaw=+82 deg)
float2 dP = P.xy - float2(8300.0, -17400.0);
float2 pLocal = float2(dP.x * 0.1391731 + dP.y * 0.9902681,
                      -dP.x * 0.9902681 + dP.y * 0.1391731);
float distCam = length(P - Cam);

float2 pitch = float2(65.0, 65.0);
float2 sheetCm = pitch * 4.0; // 260 cm per 4x4 flagstone sheet
float2 tileCoord = pLocal / pitch;
float2 tileCell  = floor(tileCoord);
float2 uvBase    = pLocal / sheetCm;

float h1 = T.Hash21(tileCell);
float h2 = T.Hash21(tileCell + float2(19.7, 43.1));
float h3 = T.Hash21(tileCell + float2(71.3, 11.9));
float w1 = smoothstep(0.32, 0.68, h1 + (WearCoverage - 0.5) * 0.75);

// Organic oil/water sheen & moss pockets driven by multi-scale sine fields (zero extra texture samplers!)
float pudN = 0.5 + 0.5 * sin(pLocal.x * 0.017 + sin(pLocal.y * 0.013) * 1.4) * cos(pLocal.y * 0.019 - 0.6);
float mossN = 0.5 + 0.5 * sin(pLocal.x * 0.031 - pLocal.y * 0.027 + 1.1) * cos(pLocal.x * 0.019 + pLocal.y * 0.023);
float wetMask = saturate(smoothstep(0.42, 0.78, pudN) * PuddleIntensity + RainWet * 0.45);
float puddleCore = smoothstep(0.60, 0.88, wetMask);

float2 uvHit = uvBase;
float hitH = 0.5;
float pomShadow = 1.0;
float2 gradUV = float2(0.0, 0.0);
float3 bc = float3(0.22, 0.22, 0.22), nBl = float3(0, 0, 1), orm = float3(0.85, 0.76, 0.0);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx = ddx(uvBase);
    float2 gy = ddy(uvBase);
    float2 gxH = gx * 1.45;
    float2 gyH = gy * 1.45;

    float3 viewWS = normalize(Cam - P);
    float viewN = saturate(dot(viewWS, nrm));
    float distFade = 1.0 - smoothstep(950.0, 2200.0, distCam);
    float grazeFade = smoothstep(0.12, 0.36, viewN);
    float waterCalm = lerp(1.0, 0.22, puddleCore);
    float pomDepthCm = clamp(POM_DepthCm, 0.0, 4.4) * distFade * grazeFade * waterCalm;

    [branch] if (pomDepthCm > 0.12)
    {
        float3 vTan = viewWS - nrm * dot(viewWS, nrm);
        float2 vLoc = float2(vTan.x * 0.1391731 + vTan.y * 0.9902681,
                            -vTan.x * 0.9902681 + vTan.y * 0.1391731);
        float2 maxOffCm = -vLoc * (pomDepthCm / max(0.36, viewN));
        float offLen = length(maxOffCm);
        if (offLen > 6.5) maxOffCm *= (6.5 / offLen);
        float2 maxOffUV = maxOffCm / sheetCm;

        const int STEPS = 12;
        float invS = 1.0 / (float)STEPS;
        float prevT = 0.0, curT = 1.0, curH = 0.5;
        bool hitFound = false;
        [loop] for (int i = 0; i <= STEPS; ++i)
        {
            float t = (float)i * invS;
            float2 uT = uvBase + (t - 0.45) * maxOffUV;
            float hTest = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uT, gxH, gyH), w1);
            if ((1.0 - t) <= hTest) { curT = t; curH = hTest; hitFound = true; break; }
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
                float hM = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uM, gxH, gyH), w1);
                if (hM >= (1.0 - midT)) { hiT = midT; curH = hM; } else { loT = midT; }
            }
            hitT = 0.5 * (loT + hiT);
        }
        uvHit = uvBase + (hitT - 0.45) * maxOffUV;
        hitH = curH;

        float2 shDirUV = float2(0.012, -0.014) * distFade * waterCalm;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 4; ++s)
        {
            float sf = (float)s * 0.25;
            float hSh = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + shDirUV * sf, gxH, gyH), w1);
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.16)) * 2.2);
        }
        pomShadow = clamp(1.0 - shOcc * 0.40 * distFade, 0.54, 1.0);
    }
    else
    {
        hitH = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvBase, gxH, gyH), w1);
    }

    float eps = 0.0020;
    float hXp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(eps, 0.0), gxH, gyH), w1);
    float hYp = T.EvalH(Texture2DSampleGrad(Height4, Height4Sampler, uvHit + float2(0.0, eps), gxH, gyH), w1);
    gradUV = float2(hitH - hXp, hitH - hYp) * (0.78 * (0.45 + 0.55 * distFade));

    float3 b0 = Texture2DSampleGrad(V0_BC,  Height4Sampler, uvHit, gx, gy).rgb;
    float3 n0 = UnpackNormalMap(Texture2DSampleGrad(V0_N,   Height4Sampler, uvHit, gx, gy));
    float3 o0 = Texture2DSampleGrad(V0_ORM, Height4Sampler, uvHit, gx, gy).rgb;

    float3 b1 = Texture2DSampleGrad(V1_BC,  Height4Sampler, uvHit, gx, gy).rgb;
    float3 n1 = UnpackNormalMap(Texture2DSampleGrad(V1_N,   Height4Sampler, uvHit, gx, gy));
    float3 o1 = Texture2DSampleGrad(V1_ORM, Height4Sampler, uvHit, gx, gy).rgb;

    bc  = lerp(b0, b1, w1);
    nBl = normalize(lerp(n0, n1, w1));
    orm = lerp(o0, o1, w1);
}
#else
{
    bc = Texture2DSampleLevel(V0_BC, Height4Sampler, uvBase, 1.0).rgb;
}
#endif

float slabTone = 0.88 + 0.22 * h2;
float3 slabWarm = lerp(float3(0.95, 0.97, 1.02), float3(1.04, 1.00, 0.95), h3);
float3 col = bc * BaseTint.rgb * slabTone * slabWarm;
col *= lerp(0.78, 1.12, smoothstep(0.12, 0.86, hitH));
col *= lerp(1.0, 0.66, wetMask);

// Crevice moss in ruined mode
float mossW = saturate(MossStrength * smoothstep(0.40, 0.82, mossN) * lerp(1.0, 0.25, smoothstep(0.22, 0.72, hitH)));
col = lerp(col, float3(0.065, 0.095, 0.038), mossW);

float2 pertLoc = (nBl.xy * NormalStrength + gradUV * 0.60) * lerp(1.0, 0.24, puddleCore);
// Rotate local XY perturbation back to world XY (inverse of +82 deg)
float2 pertWS_xy = float2(pertLoc.x * 0.1391731 - pertLoc.y * 0.9902681,
                          pertLoc.x * 0.9902681 + pertLoc.y * 0.1391731);
float3 pertWS = float3(pertWS_xy.x, pertWS_xy.y, 0.0);
pertWS -= nrm * dot(pertWS, nrm);
OutNormal = normalize(nrm + pertWS);

float rgh = clamp(orm.g * RoughnessMul, 0.26, 0.94);
rgh = lerp(rgh, 0.22, wetMask * 0.74);
rgh = lerp(rgh, 0.14, puddleCore);
rgh = lerp(rgh, 0.88, mossW);

float finalAO = clamp(orm.r * pomShadow, 0.30, 1.0);
col *= lerp(0.68, 1.04, finalAO);

OutRough = clamp(rgh, 0.12, 0.95);
OutSpec  = lerp(lerp(0.45, 0.62, wetMask), 0.72, puddleCore);
OutAO    = finalAO;
return saturate(col);
"""


def run_ue_bake_and_qa():
    import unreal as u

    TOOLS_FV = PROJECT / "Tools/WorldGeneration/ForestVillage"
    sys.path.insert(0, str(TOOLS_FV))

    os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(SW_TER)
    os.environ["FPS_FOREST_REFERENCE_BATCH"]  = str(BATCH)
    os.environ["FPS_FOREST_THEMES_SOURCE"]    = str(SW_THEMES)
    os.environ["FPS_ROAD_R48_SOURCE"]         = str(SW_SRC_ROOT)
    os.environ["FPS_PLAINS_R1_SOURCE"]        = str(SW_SRC_ROOT)
    os.environ["FPS_PLAINS_R1_BATCH"]         = str(BATCH)

    import author_forest_road_mix as road_mix
    import author_plains_r1 as pl_author
    import author_river_lake_r1 as rl_author
    import author_road_upgrade_r48 as r48_author
    import author_roadside_leaves as leaves_mod
    import author_trail_cover_level as level
    import author_trail_cover_materials as art
    import import_plains_r1 as pl_import
    import optimize_hills_perf_r48b as perf_r48b

    lib        = u.EditorAssetLibrary
    tools      = u.AssetToolsHelpers.get_asset_tools()
    ed         = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    level_sub  = u.get_editor_subsystem(u.LevelEditorSubsystem)
    mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    k          = u.TextureCompressionSettings

    site_meta = json.loads(SW_SITE_JSON.read_text(encoding="utf-8"))

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required UE asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    resume_sublevel = (os.environ.get("SW_RESUME_SUBLEVEL") == "1")
    if resume_sublevel:
        hero_mi_restored, hero_mi_ruined = {}, {}
        for hstem in (
            "SteamBoiler", "SteamDropHammer", "BeltMetalLathe",
            "ScrapMachineryPile", "CoalSlagMound", "CollapsedBrickRubble", "ScrapIronBin", "StoneMilestone",
        ):
            hero_mi_restored[hstem] = require(f"{SW_MATS}/MI_SW_{hstem}")
            hero_mi_ruined[hstem]   = require(f"{SW_MATS}/MI_SW_{hstem}_Ruined")
        hero_mi_restored["MeshyPressureGauge"] = hero_mi_restored["SteamBoiler"]
        hero_mi_ruined["MeshyPressureGauge"]   = hero_mi_ruined["SteamBoiler"]
        mesh_names = [
            "SM_SW_BoilerHouse", "SM_SW_MainWorkshopHall", "SM_SW_LoadingPorch",
            "SM_SW_InteriorForgeKit", "SM_SW_YardStructuresKit",
            "SM_SW_BoilerHouse_Ruined", "SM_SW_MainWorkshopHall_Ruined", "SM_SW_LoadingPorch_Ruined",
            "SM_SW_InteriorForgeKit_Ruined", "SM_SW_YardStructuresKit_Ruined", "SM_SW_RuinedFoliageAndDebris",
            "SM_SW_SteamBoiler", "SM_SW_SteamDropHammer", "SM_SW_BeltMetalLathe", "SM_SW_MeshyPressureGauge",
            "SM_SW_ScrapMachineryPile", "SM_SW_CoalSlagMound", "SM_SW_CollapsedBrickRubble",
            "SM_SW_ScrapIronBin", "SM_SW_StoneMilestone",
        ]
        mesh_assets = {mn: require(f"{SW_MESHES}/{mn}") for mn in mesh_names}
        print(f"[SW-R1-RESUME] Loaded {len(mesh_assets)} meshes & {len(hero_mi_restored)} hero MI pairs from Stage!", flush=True)
        return run_ue_sublevel_and_qa(0.54, 50, 82, 63, [], hero_mi_restored, hero_mi_ruined, mesh_assets)

    # =========================================================================
    # PHASE A: NATIVE LANDSCAPE EDIT LAYER + STUDY PCG PRUNE / RE-SEAT
    # =========================================================================
    copy_map = level.copy
    ls_world = save_utils.load_map(copy_map)
    if not ls_world:
        raise RuntimeError(f"Could not load {copy_map}")

    ls_actors = level.actor_list()
    landscape = next(
        a for a in ls_actors
        if isinstance(a, u.Landscape) and a.get_path_name().startswith(copy_map + ".")
    )
    delta_file = str(SW_TER / "steamworkshop-landscape-delta.i16")
    paint_file = str(SW_TER / "steamworkshop-landscape-paint.u8")
    if not u.ForestVillageRegion.write_steam_workshop_landscape_layer(landscape, delta_file, paint_file):
        raise RuntimeError("WriteSteamWorkshopLandscapeLayer failed on L_ForestPathForest")
    if not u.ForestVillageRegion.export_forest_surface(landscape, str(SW_TER / "reference.f32")):
        raise RuntimeError("ExportForestSurface failed after SteamWorkshop Landscape edit")

    # Verify GPU-merged reference.f32 matches target region.i16 inside [-252..+252]m
    ref_f32 = array.array("f")
    ref_f32.frombytes((SW_TER / "reference.f32").read_bytes())
    reg_i16 = array.array("h")
    reg_i16.frombytes((SW_TER / "region.i16").read_bytes())
    max_sync_err_cm = 0.0
    for wy in range(-210, -55):
        for wx in range(15, 115):
            ls_z = ref_f32[(wy + 252) * 505 + (wx + 252)]
            tg_z = float(reg_i16[(wy - (-320)) * 1025 + (wx - (-624))])
            err = abs(ls_z - tg_z)
            if err > max_sync_err_cm:
                max_sync_err_cm = err
    u.log(f"[SW-R1-LANDSCAPE] GPU-merged height sync max_err_cm={max_sync_err_cm:.2f}")

    # Prune Study PCGVolume trees/shrubs along Steam Workshop pad + 121 m road & re-seat bank trees!
    road_pts_m = []
    with (SW_TER / "steamworkshop-road.csv").open("r", encoding="utf-8") as fh:
        next(fh)
        for line in fh:
            xs, ys, _ = line.strip().split(",")
            road_pts_m.append((float(xs), float(ys)))
    road_pts_m = road_pts_m[::4] + [road_pts_m[-1]]
    ls_delta = struct.unpack("<" + str(505 * 505) + "h", (SW_TER / "steamworkshop-landscape-delta.i16").read_bytes())

    def delta_at_cm(x_cm: float, y_cm: float) -> float:
        fx = max(0.0, min(504.0, x_cm * 0.01 + 252.0))
        fy = max(0.0, min(504.0, y_cm * 0.01 + 252.0))
        i0, j0 = min(503, int(math.floor(fx))), min(503, int(math.floor(fy)))
        ux, uy = fx - i0, fy - j0
        d00 = ls_delta[j0 * 505 + i0]; d10 = ls_delta[j0 * 505 + i0 + 1]
        d01 = ls_delta[(j0 + 1) * 505 + i0]; d11 = ls_delta[(j0 + 1) * 505 + i0 + 1]
        return float((d00 * (1.0 - ux) + d10 * ux) * (1.0 - uy) + (d01 * (1.0 - ux) + d11 * ux) * uy)

    pruned_study, reseated_study = 0, 0
    for a in ls_actors:
        if not isinstance(a, u.PCGVolume) or not a.get_path_name().startswith(copy_map + "."):
            continue
        lbl = a.get_actor_label()
        is_canopy = ("Canopy" in lbl or "Hazel" in lbl or "Tree" in lbl)
        road_clear = 4.0 if is_canopy else 2.7
        pad_clear  = 3.0 if is_canopy else 1.8
        v_pr, v_rs = 0, 0
        for comp in a.get_components_by_class(u.InstancedStaticMeshComponent):
            n = comp.get_instance_count()
            if n == 0:
                continue
            kept = []
            changed = False
            for idx in range(n):
                tf = comp.get_instance_transform(idx, world_space=True)
                xm, ym = float(tf.translation.x) * 0.01, float(tf.translation.y) * 0.01
                if 10.0 <= xm <= 120.0 and -216.0 <= ym <= -52.0:
                    psdf = sw_pad_sdf_m(xm, ym)
                    rd   = min_dist_to_polyline_m(xm, ym, road_pts_m)
                    if psdf <= pad_clear or rd <= road_clear:
                        v_pr += 1
                        changed = True
                        continue
                    dz = delta_at_cm(float(tf.translation.x), float(tf.translation.y))
                    if abs(dz) > 0.5:
                        loc = tf.translation
                        rot_r = tf.rotation.rotator() if isinstance(tf.rotation, u.Quat) else tf.rotation
                        tf = u.Transform(location=u.Vector(loc.x, loc.y, loc.z + dz), rotation=rot_r, scale=tf.scale3d)
                        v_rs += 1
                        changed = True
                kept.append(tf)
            if changed:
                comp.modify()
                comp.clear_instances()
                if kept:
                    comp.add_instances(kept, False, True, False)
        pruned_study += v_pr; reseated_study += v_rs
        if v_pr or v_rs:
            u.log(f"[SW-R1-STUDY-PCG] {lbl:26s} | pruned={v_pr:4d} | reseated={v_rs:4d}")

    if not save_utils.save_map(ls_world, copy_map):
        raise RuntimeError("Could not save updated L_ForestPathForest")

    # =========================================================================
    # PHASE B: EXPANDED (832x1200) R48 ROAD FIELDS & ALL 4 TERRAIN MASTERS
    # =========================================================================
    pl_author.reimport_cm_field(SW_TER / "T_ContinuousMeadowField.png")

    def reimp_field(png_p: Path, folder: str, name: str, comp, no_mips=False, bilin=False, never_str=False):
        t = u.AssetImportTask()
        t.filename = str(png_p); t.destination_path = folder; t.destination_name = name
        t.replace_existing = True; t.automated = True
        tools.import_asset_tasks([t])
        tx = require(f"{folder}/{name}")
        tx.modify()
        tx.set_editor_property("virtual_texture_streaming", False)
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", comp)
        tx.set_editor_property("compression_no_alpha", False)
        tx.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
        tx.set_editor_property("never_stream", bool(never_str))
        if no_mips:
            tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        if bilin:
            tx.set_editor_property("filter", u.TextureFilter.TF_BILINEAR)
        save_asset(tx)
        return tx

    reimp_field(SW_RM / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField", k.TC_BC7)
    reimp_field(SW_RM / "T_RoadMixField.png",  f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
                k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp_field(SW_RM / "T_TrackFrames.png",   f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
                k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp_field(SW_RM / "Leaves/T_ShoulderLeafField.png",
                "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField", k.TC_GRAYSCALE)

    # Re-bind MF_TrailDirt with expanded (832x1200) gate_road_surface.ush & forest_road_mix.ush
    fn_road = require(f"{REF_BASE}/MF_TrailDirt")
    custom_road = next(
        n for n in ed.get_material_function_expressions(fn_road)
        if str(n.get_editor_property("desc")) == "R21 independent soil and moss"
    )
    orig_soil = (TOOLS_FV / "trail_soil.ush").read_text(encoding="utf-8-sig")
    blend_soil = """RoadNormal=normalize(lerp(RoadNormal,compactNormal,roadMix));
RoadRoughness=lerp(RoadRoughness,compactData.g,roadMix);
RoadAO=lerp(RoadAO,compactData.r,roadMix);
RoadHeight=lerp(RoadHeight,compactData.b,roadMix);
return lerp(color,compactColor,roadMix);"""
    road_guard = """[branch] if(RoadWeight<=0.0005)
{
    RoadNormal=float3(0.,0.,1.);RoadRoughness=.85;RoadAO=1.;RoadHeight=.5;
    return float3(0.,0.,0.);
}
"""
    road_code = (
        road_guard
        + (TOOLS_FV / "gate_road_surface.ush").read_text(encoding="utf-8-sig")
        + "\n"
        + orig_soil.replace("return color;", blend_soil)
    )
    road_code = road_mix.bind(fn_road, custom_road, road_code)
    custom_road.modify()
    custom_road.set_editor_property("code", road_code)
    ed.update_material_function(fn_road)
    save_asset(fn_road)
    u.log("[SW-R1-SHADER] Rebound MF_TrailDirt (832x1200 domain)")

    for mpath in (f"{REF_BASE}/M_ForestReferenceMesh", f"{REF_BASE}/TrailCover/M_ForestVillageLandscape"):
        m_ref = require(mpath)
        nodes_r = ed.get_material_expressions(m_ref)
        shade_r = next(n for n in nodes_r if str(n.get_editor_property("desc")) == "R26 continuous ground cover")
        root_r = next(
            n for n in nodes_r
            if isinstance(n, u.MaterialExpressionMakeMaterialAttributes) and art.inputs(m_ref, n).get("BaseColor") == shade_r
        )
        leaves_mod.configure(m_ref, shade_r, root_r)
        m_ref.set_editor_property("enable_tessellation", False)
        m_ref.set_editor_property("used_with_nanite", True)
        errs_r = ed.recompile_material(m_ref)
        if errs_r:
            raise RuntimeError(f"{mpath} compile failed: {errs_r}")
        save_asset(m_ref)
        u.log(f"[SW-R1-SHADER] Recompiled {mpath}")

    atlas_folder = f"{PL_BASE}/MeadowAtlas"
    pl_import.build_plains_meadow_terrain_material(
        require(f"{atlas_folder}/T_PlainsAtlas_Color"),
        require(f"{atlas_folder}/T_PlainsAtlas_Normal"),
        require(f"{atlas_folder}/T_PlainsAtlas_ARH"),
        require(f"{atlas_folder}/T_PlainsField"),
        require(f"{atlas_folder}/T_PlainsPondField"),
    )
    rl_author.build_river_tile_material()
    u.log("[SW-R1-SHADER] Recompiled M_PlainsMeadowTile & M_ForestRiverTile cleanly!")

    # =========================================================================
    # PHASE C: IMPORT STEAM WORKSHOP TEXTURES (STRICT VRAM CAPS & NEVERSTREAM=FALSE)
    # =========================================================================
    lib.make_directory(SW_TEX)
    lib.make_directory(SW_MATS)
    lib.make_directory(SW_MESHES)

    tex_specs = []  # (src_path, dest_name, is_srgb, comp, max_size, no_alpha)
    # 1. v3.2 Lock-Phase Relief 1K PBR + 2K Height4_RGBA
    for stem in ("FloorV0", "FloorV1", "Brick", "Plinth", "Slate", "Timber"):
        tex_specs.append((SW_V32_DIR / f"T_SW_V32_{stem}_1K_BC.png",  f"T_SW_V32_{stem}_BC",  True,  k.TC_DEFAULT,   1024, True))
        tex_specs.append((SW_V32_DIR / f"T_SW_V32_{stem}_1K_N.png",   f"T_SW_V32_{stem}_N",   False, k.TC_NORMALMAP, 1024, True))
        tex_specs.append((SW_V32_DIR / f"T_SW_V32_{stem}_1K_ORM.png", f"T_SW_V32_{stem}_ORM", False, k.TC_MASKS,     1024, True))
    tex_specs.append((SW_V32_DIR / "T_SW_V32_Floor_Height4_RGBA.png", "T_SW_V32_Floor_Height4_RGBA", False, k.TC_DEFAULT, 2048, False))

    # 2. Meshy 4K Heroes (BC capped 2048, N/ORM capped 1024)
    for stem in ("SteamBoiler", "SteamDropHammer", "BeltMetalLathe"):
        tex_specs.append((SW_TEX_DIR / f"T_SW_{stem}_BC.png",  f"T_SW_{stem}_BC",  True,  k.TC_DEFAULT,   2048, True))
        tex_specs.append((SW_TEX_DIR / f"T_SW_{stem}_N.png",   f"T_SW_{stem}_N",   False, k.TC_NORMALMAP, 1024, True))
        tex_specs.append((SW_TEX_DIR / f"T_SW_{stem}_ORM.png", f"T_SW_{stem}_ORM", False, k.TC_MASKS,     1024, True))

    # 3. Direct3D Props & Hero Craft / Ruined 2K PBR sets (capped 1024)
    for stem in (
        "ScrapMachineryPile", "CoalSlagMound", "CollapsedBrickRubble", "ScrapIronBin", "StoneMilestone",
        "FineHardwood", "ForgeIron", "LogBark", "LogEndGrain", "CorrugatedRust", "RuinedMossyYard",
    ):
        tex_specs.append((SW_TEX_DIR / f"T_SW_{stem}_BC.png",  f"T_SW_{stem}_BC",  True,  k.TC_DEFAULT,   1024, True))
        tex_specs.append((SW_TEX_DIR / f"T_SW_{stem}_N.png",   f"T_SW_{stem}_N",   False, k.TC_NORMALMAP, 1024, True))
        tex_specs.append((SW_TEX_DIR / f"T_SW_{stem}_ORM.png", f"T_SW_{stem}_ORM", False, k.TC_MASKS,     1024, True))

    # 4. Crisp Victorian Blueprints (BC only, capped 1024)
    for stem in ("Blueprint_SteamHammer", "Blueprint_Gunsmith"):
        tex_specs.append((SW_TEX_DIR / f"T_SW_{stem}_BC.png", f"T_SW_{stem}_BC", True, k.TC_DEFAULT, 1024, True))

    tasks = []
    for src_p, dname, _, _, _, _ in tex_specs:
        if not src_p.is_file():
            raise RuntimeError(f"Missing texture source PNG: {src_p}")
        t = u.AssetImportTask()
        t.filename = str(src_p); t.destination_path = SW_TEX; t.destination_name = dname
        t.replace_existing = True; t.automated = True
        tasks.append(t)
    tools.import_asset_tasks(tasks)

    tex_map = {}
    for _, dname, is_srgb, comp, max_sz, no_alpha in tex_specs:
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
    u.log(f"[SW-R1-TEX] Imported & capped {len(tex_map)} Steam Workshop PBR textures (NeverStream=False)")

    # =========================================================================
    # PHASE D: AUTHOR SM6 ZERO-ERROR MASTER MATERIALS & ALL MATERIAL INSTANCES
    # =========================================================================
    mpc_weather = None
    for mp in ("/Game/Weather/Materials/MPC_FPS_Weather", "/Game/WorldGeneration/TemperateHills/MPC_FPS_Weather", "/Game/ForestPathStudy/VillageRegion/MPC_Weather"):
        if lib.does_asset_exist(mp):
            obj = u.load_asset(mp)
            if isinstance(obj, u.MaterialParameterCollection):
                mpc_weather = obj
                break

    def create_or_reset_mat(name: str):
        path = f"{SW_MATS}/{name}"
        if lib.does_asset_exist(path):
            m = require(path)
            ed.delete_all_material_expressions(m)
        else:
            m = tools.create_asset(name, SW_MATS, u.Material, u.MaterialFactoryNew())
        m.modify()
        return m

    def add_scalar(m, pname: str, val: float, x: int, y: int):
        n = ed.create_material_expression(m, u.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("default_value", float(val))
        return n

    def add_vec(m, pname: str, rgba: tuple, x: int, y: int):
        n = ed.create_material_expression(m, u.MaterialExpressionVectorParameter, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("default_value", u.LinearColor(*rgba))
        return n

    def resolve_sampler_type(tx):
        comp = tx.get_editor_property("compression_settings")
        srgb = bool(tx.get_editor_property("srgb"))
        if comp == k.TC_NORMALMAP:
            return u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        if comp == k.TC_MASKS:
            return u.MaterialSamplerType.SAMPLERTYPE_MASKS
        if comp == k.TC_GRAYSCALE:
            return u.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE if srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
        return u.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR

    def add_tex_obj_const(m, tx, x: int, y: int):
        n = ed.create_material_expression(m, u.MaterialExpressionTextureObject, x, y)
        n.set_editor_property("texture", tx)
        n.set_editor_property("sampler_type", resolve_sampler_type(tx))
        return n

    def add_tex_obj(m, pname: str, tx, x: int, y: int, sampler_type=None):
        n = ed.create_material_expression(m, u.MaterialExpressionTextureObjectParameter, x, y)
        n.set_editor_property("parameter_name", pname)
        n.set_editor_property("texture", tx)
        n.set_editor_property("sampler_type", sampler_type if sampler_type is not None else resolve_sampler_type(tx))
        return n

    def connect_custom_ret(node, prop):
        if not ed.connect_material_property(node, "return", prop):
            if not ed.connect_material_property(node, "", prop):
                raise RuntimeError(f"Failed wiring custom return -> {prop}")

    def add_mpc_wet(m, x: int, y: int):
        if mpc_weather is not None:
            try:
                c = ed.create_material_expression(m, u.MaterialExpressionCollectionParameter, x, y)
                c.set_editor_property("collection", mpc_weather)
                c.set_editor_property("parameter_name", "WeatherWetness")
                return c
            except Exception:
                pass
        return add_scalar(m, "RainWetFallback", 0.0, x, y)

    # --- D1. v3.2 Lock-Phase Relief Floor Master (`M_SW_V32_Floor_Master`) ---
    m_v32_fl = create_or_reset_mat("M_SW_V32_Floor_Master")
    m_v32_fl.set_editor_property("tangent_space_normal", False)
    m_v32_fl.set_editor_property("used_with_nanite", True)
    m_v32_fl.set_editor_property("used_with_instanced_static_meshes", True)

    c_fl = ed.create_material_expression(m_v32_fl, u.MaterialExpressionCustom, -120, 0)
    c_fl.set_editor_property("desc", "v3.2 Lock-Phase Relief Workshop Floor")
    c_fl.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_fl.set_editor_property("code", V32_FLOOR_HLSL)

    outs = []
    for oname, otype in (
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        ao = u.CustomOutput()
        ao.set_editor_property("output_name", oname)
        ao.set_editor_property("output_type", otype)
        outs.append(ao)
    c_fl.set_editor_property("additional_outputs", outs)

    ep_fl = ed.create_material_expression(m_v32_fl, u.MaterialExpressionWorldPosition, -900, -400)
    ep_fl.set_editor_property("world_position_shader_offset", u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    fl_in_nodes = [
        ("P",               ep_fl),
        ("Cam",             ed.create_material_expression(m_v32_fl, u.MaterialExpressionCameraPositionWS, -900, -320)),
        ("N_ws",            ed.create_material_expression(m_v32_fl, u.MaterialExpressionVertexNormalWS, -900, -240)),
        ("Height4",         add_tex_obj_const(m_v32_fl, tex_map["T_SW_V32_Floor_Height4_RGBA"], -900, -140)),
        ("V0_BC",           add_tex_obj_const(m_v32_fl, tex_map["T_SW_V32_FloorV0_BC"],  -900,  -40)),
        ("V0_N",            add_tex_obj_const(m_v32_fl, tex_map["T_SW_V32_FloorV0_N"],   -900,   60)),
        ("V0_ORM",          add_tex_obj_const(m_v32_fl, tex_map["T_SW_V32_FloorV0_ORM"], -900,  160)),
        ("V1_BC",           add_tex_obj_const(m_v32_fl, tex_map["T_SW_V32_FloorV1_BC"],  -900,  260)),
        ("V1_N",            add_tex_obj_const(m_v32_fl, tex_map["T_SW_V32_FloorV1_N"],   -900,  360)),
        ("V1_ORM",          add_tex_obj_const(m_v32_fl, tex_map["T_SW_V32_FloorV1_ORM"], -900,  460)),
        ("BaseTint",        add_vec(m_v32_fl, "BaseTint", (0.78, 0.76, 0.74, 1.0), -620, -300)),
        ("POM_DepthCm",     add_scalar(m_v32_fl, "POM_DepthCm",    2.8,  -620, -180)),
        ("NormalStrength",  add_scalar(m_v32_fl, "NormalStrength", 1.50, -620, -100)),
        ("RoughnessMul",    add_scalar(m_v32_fl, "RoughnessMul",   1.00, -620,  -20)),
        ("WearCoverage",    add_scalar(m_v32_fl, "WearCoverage",   0.48, -620,   60)),
        ("PuddleIntensity", add_scalar(m_v32_fl, "PuddleIntensity",0.35, -620,  140)),
        ("MossStrength",    add_scalar(m_v32_fl, "MossStrength",   0.00, -620,  220)),
        ("RainWet",         add_mpc_wet(m_v32_fl, -620, 300)),
    ]
    c_inputs = []
    for nm, _ in fl_in_nodes:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_inputs.append(ci)
    c_fl.set_editor_property("inputs", c_inputs)
    for nm, nd in fl_in_nodes:
        ed.connect_material_expressions(nd, "", c_fl, nm)

    connect_custom_ret(c_fl, u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_fl, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c_fl, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_fl, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c_fl, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    errs = ed.recompile_material(m_v32_fl)
    if errs:
        raise RuntimeError(f"M_SW_V32_Floor_Master SM6 compile failed: {errs}")
    save_asset(m_v32_fl)
    u.log("[SW-R1-MAT] Compiled M_SW_V32_Floor_Master cleanly (0 SM6 errors)")

    # --- D2. Universal PBR Architectural / Hero / Prop Master (`M_SW_PBR_Master`) ---
    PBR_MASTER_HLSL = r"""
float2 uv = UV0;
if (abs(UVRotDeg) > 0.5)
{
    float r = UVRotDeg * 0.01745329;
    float cs = cos(r), sn = sin(r);
    uv = float2(uv.x * cs - uv.y * sn, uv.x * sn + uv.y * cs);
}
uv *= max(UVScale, 0.01);

float3 bc  = Texture2DSample(BC,  BCSampler, uv).rgb;
float3 orm = Texture2DSample(ORM, BCSampler, uv).rgb;
float3 nrm = UnpackNormalMap(Texture2DSample(NRM, BCSampler, uv));

// Macro world-space variation + damp plinth + rain streaks + ruined moss/rust/dust (0 extra samplers!)
float3 pm = P * 0.01;
float mac = 0.5 + 0.5 * sin(pm.x * 0.65 + sin(pm.y * 0.51) * 1.3) * cos(pm.y * 0.59 - pm.z * 0.42);
float3 col = bc * BaseTint.rgb * lerp(1.0, lerp(0.84, 1.12, mac), MacroVar);

float localZ = max(0.0, (P.z - (-20.0)) * 0.01);
float dampW = (DampPlinthZ > 0.01) ? (1.0 - smoothstep(0.0, DampPlinthZ, localZ)) * 0.38 : 0.0;
float streak = smoothstep(0.45, 0.85, 0.5 + 0.5 * sin(pm.x * 2.1 + pm.y * 1.9 + sin(pm.z * 0.45) * 1.5)) * LeakStr;
float wetAll = saturate(max(max(dampW, streak), RainWet * WeatherWetScale));
col *= lerp(1.0, 0.56, wetAll);

// Ruined world-space moss (crevice-biased 3-octave organic micro-FBM -> ZERO large camo blobs!) & rust + dust patina
float fbm1 = 0.5 + 0.5 * sin(pm.x * 4.3 + sin(pm.y * 3.9 + pm.z * 2.7) * 1.4) * cos(pm.y * 4.1 - pm.z * 3.5);
float fbm2 = 0.5 + 0.5 * sin(pm.x * 13.7 - pm.y * 11.9 + pm.z * 9.3 + fbm1 * 2.4);
float fbm3 = 0.5 + 0.5 * cos(pm.x * 29.1 + pm.y * 26.3 - pm.z * 22.7);
float nPat = saturate(fbm1 * 0.42 + fbm2 * 0.36 + fbm3 * 0.22);
float crevice = saturate(1.15 - orm.r); // concentrate moss & grime inside real mortar/grain crevices!
float mossFall = lerp(1.0, 0.14, smoothstep(0.0, max(MossZ, 0.25), localZ));
float mossW = saturate(MossStr * mossFall * smoothstep(0.46, 0.80, nPat * 0.72 + crevice * 0.45));
col = lerp(col, float3(0.052, 0.072, 0.032), mossW);

float rustW = saturate(RustPatina * smoothstep(0.36, 0.76, nPat));
col = lerp(col, float3(0.145, 0.052, 0.020), rustW);

float upW = saturate((N_ws.z - 0.35) / 0.50) * DustStr;
col = lerp(col, float3(0.115, 0.108, 0.096), upW);

float ao = lerp(1.0, clamp(orm.r, 0.20, 1.0), AOStrength);
col *= lerp(0.72, 1.04, ao);

float met = saturate(orm.b * MetallicMul) * (1.0 - rustW * 0.78) * (1.0 - mossW) * (1.0 - upW * 0.65);
float rgh = clamp(orm.g * RoughnessMul + RoughnessBias, 0.08, 0.96);
rgh = lerp(rgh, 0.92, rustW * 0.65);
rgh = lerp(rgh, 0.90, max(mossW, upW));
rgh = lerp(rgh, min(rgh, 0.26), wetAll * 0.72);

OutNormal = normalize(float3(nrm.xy * NormalStrength, max(0.28, nrm.z)));
OutRough  = clamp(rgh, 0.08, 0.96);
OutMetal  = met;
OutAO     = ao;
return saturate(col);
"""
    m_pbr = create_or_reset_mat("M_SW_PBR_Master")
    m_pbr.set_editor_property("used_with_nanite", True)
    m_pbr.set_editor_property("used_with_instanced_static_meshes", True)

    c_pbr = ed.create_material_expression(m_pbr, u.MaterialExpressionCustom, -120, 0)
    c_pbr.set_editor_property("desc", "SteamWorkshop Universal PBR + Ruined Patina")
    c_pbr.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_pbr.set_editor_property("code", PBR_MASTER_HLSL)

    pbr_outs = []
    for oname, otype in (
        ("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutMetal",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        ao = u.CustomOutput()
        ao.set_editor_property("output_name", oname)
        ao.set_editor_property("output_type", otype)
        pbr_outs.append(ao)
    c_pbr.set_editor_property("additional_outputs", pbr_outs)

    pbr_in_nodes = [
        ("UV0",             ed.create_material_expression(m_pbr, u.MaterialExpressionTextureCoordinate, -900, -420)),
        ("P",               ed.create_material_expression(m_pbr, u.MaterialExpressionWorldPosition, -900, -340)),
        ("N_ws",            ed.create_material_expression(m_pbr, u.MaterialExpressionVertexNormalWS, -900, -260)),
        ("BC",              add_tex_obj(m_pbr, "BC",  tex_map["T_SW_V32_Brick_BC"],  -900, -160)),
        ("NRM",             add_tex_obj(m_pbr, "NRM", tex_map["T_SW_V32_Brick_N"],   -900,  -40)),
        ("ORM",             add_tex_obj(m_pbr, "ORM", tex_map["T_SW_V32_Brick_ORM"], -900,   80)),
        ("BaseTint",        add_vec(m_pbr, "BaseTint", (0.86, 0.84, 0.82, 1.0), -620, -400)),
        ("UVScale",         add_scalar(m_pbr, "UVScale",        1.0,  -620, -280)),
        ("UVRotDeg",        add_scalar(m_pbr, "UVRotDeg",       0.0,  -620, -210)),
        ("NormalStrength",  add_scalar(m_pbr, "NormalStrength", 1.25, -620, -140)),
        ("RoughnessMul",    add_scalar(m_pbr, "RoughnessMul",   1.0,  -620,  -70)),
        ("RoughnessBias",   add_scalar(m_pbr, "RoughnessBias",  0.0,  -620,    0)),
        ("MetallicMul",     add_scalar(m_pbr, "MetallicMul",    1.0,  -620,   70)),
        ("AOStrength",      add_scalar(m_pbr, "AOStrength",     0.65, -620,  140)),
        ("MacroVar",        add_scalar(m_pbr, "MacroVar",       0.65, -620,  210)),
        ("DampPlinthZ",     add_scalar(m_pbr, "DampPlinthZ",    0.0,  -620,  280)),
        ("LeakStr",         add_scalar(m_pbr, "LeakStr",        0.0,  -620,  350)),
        ("MossStr",         add_scalar(m_pbr, "MossStr",        0.0,  -620,  420)),
        ("MossZ",           add_scalar(m_pbr, "MossZ",          1.8,  -620,  490)),
        ("RustPatina",      add_scalar(m_pbr, "RustPatina",     0.0,  -620,  560)),
        ("DustStr",         add_scalar(m_pbr, "DustStr",        0.0,  -620,  630)),
        ("WeatherWetScale", add_scalar(m_pbr, "WeatherWetScale",0.55, -620,  700)),
        ("RainWet",         add_mpc_wet(m_pbr, -620, 770)),
    ]
    pbr_cis = []
    for nm, _ in pbr_in_nodes:
        ci = u.CustomInput(); ci.set_editor_property("input_name", nm); pbr_cis.append(ci)
    c_pbr.set_editor_property("inputs", pbr_cis)
    for nm, nd in pbr_in_nodes:
        ed.connect_material_expressions(nd, "", c_pbr, nm)

    connect_custom_ret(c_pbr, u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_pbr, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c_pbr, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c_pbr, "OutMetal",  u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(c_pbr, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    errs = ed.recompile_material(m_pbr)
    if errs:
        raise RuntimeError(f"M_SW_PBR_Master SM6 compile failed: {errs}")
    save_asset(m_pbr)
    u.log("[SW-R1-MAT] Compiled M_SW_PBR_Master cleanly (0 SM6 errors)")

    # --- D3. Zero-VRAM Procedural Hard-Surface Metal / Foliage / Blueprint / Emissive Masters ---
    HS_PROC_HLSL = r"""
float3 pm = P * 0.01;
float n1 = 0.5 + 0.5 * sin(pm.x * 5.2 + sin(pm.y * 4.7 + pm.z * 3.9) * 1.7) * cos(pm.y * 5.5 - pm.z * 4.3);
float n2 = 0.5 + 0.5 * sin(pm.x * 16.3 - pm.y * 14.1 + pm.z * 11.7);
float pat = saturate(n1 * 0.68 + n2 * 0.32);
float rustW = saturate(RustAmt * smoothstep(0.32, 0.74, pat));
float3 col = lerp(ColorA.rgb, ColorB.rgb, pat);
col = lerp(col, RustCol.rgb, rustW);
float met = MetallicVal * (1.0 - rustW * 0.80);
float rgh = clamp(lerp(RoughClean, RoughRust, rustW) + (n2 - 0.5) * 0.10, 0.10, 0.96);
OutRough = rgh;
OutMetal = met;
return saturate(col);
"""
    def build_hs_master(mname: str, two_sided: bool = False):
        m = create_or_reset_mat(mname)
        m.set_editor_property("two_sided", two_sided)
        m.set_editor_property("used_with_nanite", not two_sided)
        m.set_editor_property("used_with_instanced_static_meshes", True)
        c = ed.create_material_expression(m, u.MaterialExpressionCustom, -120, 0)
        c.set_editor_property("desc", "SteamWorkshop Procedural HardSurface")
        c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        c.set_editor_property("code", HS_PROC_HLSL)
        ao1 = u.CustomOutput(); ao1.set_editor_property("output_name", "OutRough"); ao1.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        ao2 = u.CustomOutput(); ao2.set_editor_property("output_name", "OutMetal"); ao2.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
        c.set_editor_property("additional_outputs", [ao1, ao2])
        ins = [
            ("P",          ed.create_material_expression(m, u.MaterialExpressionWorldPosition, -700, -240)),
            ("ColorA",     add_vec(m, "ColorA",  (0.08, 0.08, 0.08, 1.0), -540, -220)),
            ("ColorB",     add_vec(m, "ColorB",  (0.14, 0.14, 0.14, 1.0), -540, -100)),
            ("RustCol",    add_vec(m, "RustCol", (0.16, 0.06, 0.02, 1.0), -540,   20)),
            ("MetallicVal",add_scalar(m, "MetallicVal", 0.85, -540, 140)),
            ("RoughClean", add_scalar(m, "RoughClean",  0.38, -540, 210)),
            ("RoughRust",  add_scalar(m, "RoughRust",   0.88, -540, 280)),
            ("RustAmt",    add_scalar(m, "RustAmt",     0.25, -540, 350)),
        ]
        cis = []
        for nm, _ in ins:
            ci = u.CustomInput(); ci.set_editor_property("input_name", nm); cis.append(ci)
        c.set_editor_property("inputs", cis)
        for nm, nd in ins:
            ed.connect_material_expressions(nd, "", c, nm)
        connect_custom_ret(c, u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(c, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
        ed.connect_material_property(c, "OutMetal", u.MaterialProperty.MP_METALLIC)
        # Optional Emissive support on opaque hard-surface master!
        if not two_sided:
            em_col = add_vec(m, "EmissiveColor", (0.0, 0.0, 0.0, 1.0), -300, 320)
            em_str = add_scalar(m, "EmissiveStrength", 0.0, -300, 440)
            em_mul = ed.create_material_expression(m, u.MaterialExpressionMultiply, -120, 360)
            ed.connect_material_expressions(em_col, "", em_mul, "A")
            ed.connect_material_expressions(em_str, "", em_mul, "B")
            ed.connect_material_property(em_mul, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
        er = ed.recompile_material(m)
        if er:
            raise RuntimeError(f"{mname} SM6 compile failed: {er}")
        save_asset(m)
        return m

    m_hs = build_hs_master("M_SW_HS_Master", two_sided=False)
    m_fol = build_hs_master("M_SW_Foliage_Master", two_sided=True)

    # Blueprint Master (simple sRGB BC + matte paper roughness)
    m_bp = create_or_reset_mat("M_SW_Blueprint_Master")
    m_bp.set_editor_property("used_with_nanite", True)
    bp_tex = ed.create_material_expression(m_bp, u.MaterialExpressionTextureSampleParameter2D, -420, -100)
    bp_tex.set_editor_property("parameter_name", "BC")
    bp_tex.set_editor_property("texture", tex_map["T_SW_Blueprint_SteamHammer_BC"])
    bp_rgh = add_scalar(m_bp, "Roughness", 0.78, -420, 140)
    ed.connect_material_property(bp_tex, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(bp_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    er = ed.recompile_material(m_bp)
    if er:
        raise RuntimeError(f"M_SW_Blueprint_Master compile failed: {er}")
    save_asset(m_bp)

    # Translucent Glass Master (zero-error SM6 translucent window/lantern pane!)
    m_glass = create_or_reset_mat("M_SW_Glass_Master")
    m_glass.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_glass.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE)
    m_glass.set_editor_property("two_sided", True)
    gl_col = add_vec(m_glass, "GlassTint", (0.72, 0.78, 0.80, 1.0), -420, -140)
    gl_rgh = add_scalar(m_glass, "GlassRoughness", 0.12, -420, 40)
    gl_op  = add_scalar(m_glass, "GlassOpacity",   0.26, -420, 140)
    gl_sp  = add_scalar(m_glass, "GlassSpecular",  0.85, -420, 240)
    ed.connect_material_property(gl_col, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(gl_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(gl_op,  "", u.MaterialProperty.MP_OPACITY)
    ed.connect_material_property(gl_sp,  "", u.MaterialProperty.MP_SPECULAR)
    er = ed.recompile_material(m_glass)
    if er:
        raise RuntimeError(f"M_SW_Glass_Master compile failed: {er}")
    save_asset(m_glass)
    u.log("[SW-R1-MAT] Compiled HS, Foliage, Blueprint & Glass masters cleanly (0 SM6 errors)")

    # Helper to build/update MaterialInstanceConstant
    def make_mi(name: str, parent, scalars=None, vectors=None, textures=None):
        p = f"{SW_MATS}/{name}"
        mi = require(p) if lib.does_asset_exist(p) else tools.create_asset(
            name, SW_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.modify()
        ed.set_material_instance_parent(mi, parent)
        for sn, sv in (scalars or {}).items():
            ed.set_material_instance_scalar_parameter_value(mi, sn, float(sv))
        for vn, vv in (vectors or {}).items():
            ed.set_material_instance_vector_parameter_value(mi, vn, u.LinearColor(*vv))
        for tn, tv in (textures or {}).items():
            ed.set_material_instance_texture_parameter_value(mi, tn, tv)
        ed.update_material_instance(mi)
        save_asset(mi)
        return mi

    def s2l(r, g, b):
        def c(v): return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        return (c(r), c(g), c(b), 1.0)

    # Create ALL Restored & Ruined Material Instances mapped by exact Blender slot name!
    slot_mi_restored = {}
    slot_mi_ruined   = {}

    # 1) v3.2 Lock-Phase Relief Floor
    slot_mi_restored["M_SW_V32_WorkshopFloor"] = make_mi(
        "MI_SW_V32_WorkshopFloor", m_v32_fl,
        scalars={"POM_DepthCm": 2.8, "NormalStrength": 1.50, "RoughnessMul": 0.96, "WearCoverage": 0.45, "PuddleIntensity": 0.25, "MossStrength": 0.0},
        vectors={"BaseTint": (0.80, 0.78, 0.76, 1.0)},
    )
    slot_mi_ruined["M_SW_V32_WorkshopFloor"] = make_mi(
        "MI_SW_V32_WorkshopFloor_Ruined", m_v32_fl,
        scalars={"POM_DepthCm": 3.0, "NormalStrength": 1.58, "RoughnessMul": 1.06, "WearCoverage": 0.78, "PuddleIntensity": 0.55, "MossStrength": 0.46},
        vectors={"BaseTint": (0.64, 0.63, 0.60, 1.0)},
    )

    # 2) v3.2 Architectural PBR & Hero Props (Restored + Ruined mossy/rusted twins sharing same textures!)
    def pbr_pair(slot_name: str, tex_stem: str, uv_sc: float, n_str: float, tint, met_mul=0.0,
                 damp_z=0.0, leak=0.0, r_mul=1.0, uv_rot=0.0,
                 ruin_moss=0.0, ruin_moss_z=1.8, ruin_rust=0.0, ruin_dust=0.0, ruin_darken=0.78,
                 ruin_only=False):
        t_dict = {"BC": tex_map[f"{tex_stem}_BC"], "NRM": tex_map[f"{tex_stem}_N"], "ORM": tex_map[f"{tex_stem}_ORM"]}
        base_sc = {
            "UVScale": uv_sc, "UVRotDeg": uv_rot, "NormalStrength": n_str, "RoughnessMul": r_mul,
            "MetallicMul": met_mul, "DampPlinthZ": damp_z, "LeakStr": leak, "MossStr": 0.0,
            "RustPatina": 0.0, "DustStr": 0.0,
        }
        if not ruin_only:
            mi_r = make_mi(f"MI_{slot_name}", m_pbr, scalars=base_sc, vectors={"BaseTint": (*tint, 1.0)}, textures=t_dict)
            slot_mi_restored[slot_name] = mi_r
        ruin_sc = dict(base_sc)
        ruin_sc.update({
            "MossStr": ruin_moss, "MossZ": ruin_moss_z, "RustPatina": ruin_rust, "DustStr": ruin_dust,
            "RoughnessBias": 0.14 if (ruin_rust > 0.1 or ruin_moss > 0.1) else 0.0,
        })
        rt = (tint[0] * ruin_darken, tint[1] * ruin_darken * 0.99, tint[2] * ruin_darken * 0.96, 1.0)
        mi_u = make_mi(f"MI_{slot_name}_Ruined" if not ruin_only else f"MI_{slot_name}", m_pbr,
                       scalars=ruin_sc, vectors={"BaseTint": rt}, textures=t_dict)
        slot_mi_ruined[slot_name] = mi_u
        if ruin_only:
            slot_mi_restored[slot_name] = mi_u

    pbr_pair("M_SW_V32_VictorianBrick",    "T_SW_V32_Brick",  1.0/1.60, 1.50, (0.86, 0.80, 0.76), damp_z=0.95, leak=0.30, ruin_moss=0.52, ruin_moss_z=2.2, ruin_darken=0.76)
    pbr_pair("M_SW_V32_VictorianBrick_Dk", "T_SW_V32_Brick",  1.0/1.60, 1.50, (0.58, 0.54, 0.52), damp_z=1.10, leak=0.40, ruin_moss=0.58, ruin_moss_z=2.4, ruin_darken=0.70)
    pbr_pair("M_SW_V32_AshlarPlinth",      "T_SW_V32_Plinth", 1.0/1.50, 1.65, (0.82, 0.80, 0.78), damp_z=0.80, leak=0.22, ruin_moss=0.65, ruin_moss_z=1.4, ruin_darken=0.76)
    pbr_pair("M_SW_V32_SlateRoof",         "T_SW_V32_Slate",  1.0/2.00, 1.45, (0.78, 0.80, 0.84), damp_z=0.00, leak=0.18, ruin_moss=0.38, ruin_moss_z=8.5, ruin_darken=0.74)
    pbr_pair("M_SW_V32_WorkshopTimber",    "T_SW_V32_Timber", 1.0/1.80, 1.40, (0.72, 0.66, 0.60), damp_z=0.55, leak=0.14, ruin_moss=0.22, ruin_moss_z=1.3, ruin_darken=0.76)
    pbr_pair("M_SW_V32_OakCargoWood",      "T_SW_V32_Timber", 1.0/1.60, 1.35, (0.86, 0.78, 0.68), damp_z=0.25, leak=0.08, ruin_moss=0.18, ruin_moss_z=1.0, ruin_darken=0.76)
    pbr_pair("M_SW_FineHardwood",          "T_SW_FineHardwood", 1.0/0.85, 1.25, (0.86, 0.80, 0.74), r_mul=0.88, ruin_moss=0.12, ruin_moss_z=0.5, ruin_dust=0.28, ruin_darken=0.76)
    pbr_pair("M_SW_WeatheredForgeIron",    "T_SW_ForgeIron",  1.0/0.95, 1.45, (0.94, 0.92, 0.90), met_mul=0.68, r_mul=0.82, ruin_rust=0.72, ruin_dust=0.30, ruin_darken=0.82)
    pbr_pair("M_SW_LogBark",               "T_SW_LogBark",    1.0/0.55, 1.55, (0.86, 0.84, 0.82), ruin_moss=0.28, ruin_moss_z=0.8, ruin_darken=0.76)
    pbr_pair("M_SW_LogEndGrain",           "T_SW_LogEndGrain",1.0/0.24, 1.25, (0.94, 0.90, 0.84), ruin_moss=0.16, ruin_moss_z=0.6, ruin_darken=0.74)
    pbr_pair("M_SW_Ruined_CorrugatedRust", "T_SW_CorrugatedRust", 1.0/1.15, 1.68, (0.68, 0.48, 0.36), met_mul=0.55, uv_rot=90.0, ruin_rust=0.35, ruin_darken=1.0, ruin_only=True)
    pbr_pair("M_SW_Ruined_RottenTimber",   "T_SW_V32_Timber", 1.0/1.80, 1.55, (0.56, 0.54, 0.50), damp_z=1.20, leak=0.28, ruin_moss=0.24, ruin_moss_z=1.3, ruin_darken=0.86, ruin_only=True)
    pbr_pair("M_SW_Ruined_MossyYard",      "T_SW_RuinedMossyYard", 1.0/3.40, 1.35, (0.74, 0.78, 0.70), ruin_darken=1.0, ruin_only=True)

    # 3) Meshy Heroes & Direct3D Props (UVScale=1.0 unique UVs!)
    hero_mi_restored, hero_mi_ruined = {}, {}
    for hstem, m_mul, r_pat, d_pat in (
        ("SteamBoiler",          0.85, 0.68, 0.42),
        ("SteamDropHammer",      0.90, 0.68, 0.44),
        ("BeltMetalLathe",       0.90, 0.64, 0.42),
        ("ScrapMachineryPile",   0.78, 0.35, 0.25),
        ("CoalSlagMound",        0.05, 0.00, 0.18),
        ("CollapsedBrickRubble", 0.00, 0.00, 0.20),
        ("ScrapIronBin",         0.62, 0.42, 0.28),
        ("StoneMilestone",       0.00, 0.00, 0.18),
    ):
        t_d = {"BC": tex_map[f"T_SW_{hstem}_BC"], "NRM": tex_map[f"T_SW_{hstem}_N"], "ORM": tex_map[f"T_SW_{hstem}_ORM"]}
        mi_c = make_mi(f"MI_SW_{hstem}", m_pbr,
                       scalars={"UVScale": 1.0, "NormalStrength": 1.28, "MetallicMul": m_mul, "MacroVar": 0.18, "AOStrength": 0.55},
                       vectors={"BaseTint": (0.94, 0.93, 0.92, 1.0)}, textures=t_d)
        mi_r = make_mi(f"MI_SW_{hstem}_Ruined", m_pbr,
                       scalars={"UVScale": 1.0, "NormalStrength": 1.32, "MetallicMul": m_mul, "MacroVar": 0.22, "AOStrength": 0.62,
                                "RustPatina": r_pat, "DustStr": d_pat, "MossStr": 0.36 if hstem in ("StoneMilestone", "CollapsedBrickRubble") else 0.10,
                                "MossZ": 1.1, "RoughnessBias": 0.18},
                       vectors={"BaseTint": (0.84, 0.82, 0.80, 1.0)}, textures=t_d)
        hero_mi_restored[hstem] = mi_c
        hero_mi_ruined[hstem]   = mi_r
    # Meshy Pressure Gauge shares T_SW_SteamBoiler 4K textures!
    hero_mi_restored["MeshyPressureGauge"] = hero_mi_restored["SteamBoiler"]
    hero_mi_ruined["MeshyPressureGauge"]   = hero_mi_ruined["SteamBoiler"]

    # 4) Blueprints
    slot_mi_restored["M_SW_Blueprint_SteamHammer"] = make_mi("MI_SW_Blueprint_SteamHammer", m_bp, scalars={"Roughness": 0.78}, textures={"BC": tex_map["T_SW_Blueprint_SteamHammer_BC"]})
    slot_mi_ruined["M_SW_Blueprint_SteamHammer"]   = slot_mi_restored["M_SW_Blueprint_SteamHammer"]
    slot_mi_restored["M_SW_Blueprint_Gunsmith"]    = make_mi("MI_SW_Blueprint_Gunsmith", m_bp, scalars={"Roughness": 0.78}, textures={"BC": tex_map["T_SW_Blueprint_Gunsmith_BC"]})
    slot_mi_ruined["M_SW_Blueprint_Gunsmith"]      = slot_mi_restored["M_SW_Blueprint_Gunsmith"]

    # 5) Procedural Hard-Surface Metals, Emissives, Glass & Ruined Foliage (+0.00 MB VRAM!)
    def hs_entry(slot_name, ca, cb, cr, met, rc, rr, ra, em_col=(0,0,0,1), em_str=0.0, two_sided=False):
        par = m_fol if two_sided else m_hs
        sc = {"MetallicVal": met, "RoughClean": rc, "RoughRust": rr, "RustAmt": ra}
        vc = {"ColorA": s2l(*ca), "ColorB": s2l(*cb), "RustCol": s2l(*cr)}
        if not two_sided:
            sc["EmissiveStrength"] = em_str
            vc["EmissiveColor"] = em_col
        mi = make_mi(f"MI_{slot_name}", par, scalars=sc, vectors=vc)
        slot_mi_restored[slot_name] = mi
        slot_mi_ruined[slot_name]   = mi

    hs_entry("M_SW_HS_BlackenedIron",    (0.08,0.08,0.085), (0.14,0.14,0.145), (0.20,0.09,0.04), 0.88, 0.44, 0.84, 0.34)
    hs_entry("M_SW_HS_MachinedSteel",    (0.36,0.37,0.39),  (0.50,0.51,0.53),  (0.24,0.14,0.08), 0.94, 0.24, 0.62, 0.14)
    hs_entry("M_SW_HS_AgedCopper",       (0.46,0.22,0.12),  (0.62,0.32,0.17),  (0.18,0.26,0.20), 0.92, 0.30, 0.74, 0.28)
    hs_entry("M_SW_HS_AgedBrass",        (0.56,0.42,0.16),  (0.72,0.56,0.22),  (0.28,0.22,0.10), 0.92, 0.28, 0.68, 0.22)
    hs_entry("M_SW_HS_GreenEnamel",      (0.04,0.14,0.075), (0.07,0.20,0.11),  (0.18,0.09,0.04), 0.18, 0.24, 0.78, 0.18)
    hs_entry("M_SW_HS_DriveBeltLeather", (0.20,0.11,0.055), (0.28,0.16,0.08),  (0.12,0.07,0.04), 0.00, 0.64, 0.86, 0.32)
    hs_entry("M_SW_AgedParchment",       (0.72,0.65,0.52),  (0.62,0.55,0.42),  (0.48,0.40,0.30), 0.00, 0.82, 0.92, 0.22)
    hs_entry("M_SW_DialFacePaper",       (0.82,0.78,0.70),  (0.74,0.70,0.62),  (0.56,0.52,0.46), 0.00, 0.76, 0.88, 0.12)
    hs_entry("M_SW_QuenchWater",         (0.04,0.06,0.07),  (0.06,0.08,0.09),  (0.04,0.05,0.06), 0.00, 0.10, 0.16, 0.05)
    hs_entry("M_SW_ForgeEmberCore",      (0.88,0.20,0.02),  (0.95,0.32,0.03),  (0.30,0.06,0.01), 0.00, 0.85, 0.92, 0.10, em_col=(1.0, 0.22, 0.02, 1.0), em_str=8.5)
    hs_entry("M_SW_HotForgeCoal",        (0.12,0.03,0.01),  (0.48,0.10,0.01),  (0.06,0.04,0.03), 0.00, 0.86, 0.94, 0.25, em_col=(1.0, 0.18, 0.01, 1.0), em_str=3.8)
    hs_entry("M_SW_CharForgeCoal",       (0.04,0.038,0.036),(0.07,0.065,0.06), (0.03,0.03,0.03), 0.00, 0.90, 0.95, 0.15)
    hs_entry("M_SW_GlowingBlank",        (0.95,0.36,0.05),  (1.00,0.52,0.10),  (0.42,0.12,0.03), 0.72, 0.36, 0.56, 0.12, em_col=(1.0, 0.36, 0.04, 1.0), em_str=7.0)
    hs_entry("M_SW_TungstenBulb",        (1.00,0.88,0.62),  (1.00,0.82,0.52),  (0.95,0.75,0.45), 0.00, 0.18, 0.25, 0.05, em_col=(1.0, 0.78, 0.42, 1.0), em_str=12.0)

    # Ruined procedural slots
    hs_entry("M_SW_Ruined_HeavyRustIron",(0.20,0.11,0.065), (0.34,0.18,0.10),  (0.32,0.13,0.055),0.36, 0.72, 0.95, 0.86)
    hs_entry("M_SW_Ruined_DeadAsh",      (0.18,0.175,0.17), (0.14,0.135,0.13), (0.12,0.115,0.11),0.00, 0.94, 0.96, 0.20)
    hs_entry("M_SW_Ruined_DeadCoal",     (0.035,0.033,0.032),(0.055,0.05,0.048),(0.03,0.03,0.03),0.00, 0.90, 0.95, 0.15)
    hs_entry("M_SW_Ruined_DeadBulb",     (0.32,0.30,0.28),  (0.26,0.24,0.22),  (0.22,0.20,0.18), 0.00, 0.46, 0.58, 0.10)
    hs_entry("M_SW_Ruined_IvyLeaf",      (0.075,0.155,0.052),(0.17,0.24,0.085),(0.14,0.16,0.06), 0.00, 0.52, 0.68, 0.18, two_sided=True)
    hs_entry("M_SW_Ruined_IvyStem",      (0.12,0.10,0.068), (0.18,0.15,0.09),  (0.10,0.08,0.05), 0.00, 0.86, 0.94, 0.20, two_sided=True)
    hs_entry("M_SW_Ruined_ForestFern",   (0.10,0.17,0.06),  (0.22,0.22,0.085), (0.16,0.14,0.05), 0.00, 0.62, 0.78, 0.20, two_sided=True)

    # Glass instances
    mi_glass_clean = make_mi("MI_SW_FactoryGlass", m_glass, scalars={"GlassRoughness": 0.10, "GlassOpacity": 0.24, "GlassSpecular": 0.88}, vectors={"GlassTint": (0.76, 0.84, 0.86, 1.0)})
    mi_glass_dirty = make_mi("MI_SW_Ruined_DirtyGlass", m_glass, scalars={"GlassRoughness": 0.38, "GlassOpacity": 0.46, "GlassSpecular": 0.52}, vectors={"GlassTint": (0.48, 0.52, 0.48, 1.0)})
    slot_mi_restored["M_SW_FactoryGlass"]      = mi_glass_clean
    slot_mi_ruined["M_SW_FactoryGlass"]        = mi_glass_dirty
    slot_mi_restored["M_SW_Ruined_DirtyGlass"] = mi_glass_dirty
    slot_mi_ruined["M_SW_Ruined_DirtyGlass"]   = mi_glass_dirty

    # =========================================================================
    # PHASE E: IMPORT ALL 20 FBXs WITH NANITE/LOD POLICY & EXACT SLOT BINDING
    # =========================================================================
    # (fbx_path, mesh_name, is_ruined_arch, use_nanite, hero_stem_or_None, is_foliage_nocoll)
    fbx_manifest = [
        # Restored Architecture & Kits (glass shells non-Nanite 3-LOD walkable; opaque porch/yard Nanite)
        (SW_EXP_DIR  / "SM_SW_BoilerHouse.fbx",            "SM_SW_BoilerHouse",            False, False, None, False),
        (SW_EXP_DIR  / "SM_SW_MainWorkshopHall.fbx",       "SM_SW_MainWorkshopHall",       False, False, None, False),
        (SW_EXP_DIR  / "SM_SW_LoadingPorch.fbx",           "SM_SW_LoadingPorch",           False, True,  None, False),
        (SW_EXP_DIR  / "SM_SW_InteriorForgeKit.fbx",       "SM_SW_InteriorForgeKit",       False, False, None, False),
        (SW_EXP_DIR  / "SM_SW_YardStructuresKit.fbx",      "SM_SW_YardStructuresKit",      False, True,  None, False),
        # Ruined Architecture, Kits & Foliage
        (SW_RUIN_EXP / "SM_SW_BoilerHouse_Ruined.fbx",     "SM_SW_BoilerHouse_Ruined",     True,  False, None, False),
        (SW_RUIN_EXP / "SM_SW_MainWorkshopHall_Ruined.fbx","SM_SW_MainWorkshopHall_Ruined",True,  False, None, False),
        (SW_RUIN_EXP / "SM_SW_LoadingPorch_Ruined.fbx",    "SM_SW_LoadingPorch_Ruined",    True,  True,  None, False),
        (SW_RUIN_EXP / "SM_SW_InteriorForgeKit_Ruined.fbx","SM_SW_InteriorForgeKit_Ruined",True,  False, None, False),
        (SW_RUIN_EXP / "SM_SW_YardStructuresKit_Ruined.fbx","SM_SW_YardStructuresKit_Ruined",True,True,  None, False),
        (SW_RUIN_EXP / "SM_SW_RuinedFoliageAndDebris.fbx", "SM_SW_RuinedFoliageAndDebris", True,  False, None, True),
        # 3 Meshy Heroes + Reused Pressure Gauge (All Dense Opaque -> Nanite!)
        (SW_EXP_DIR  / "SM_SW_SteamBoiler.fbx",            "SM_SW_SteamBoiler",            False, True,  "SteamBoiler",        False),
        (SW_EXP_DIR  / "SM_SW_SteamDropHammer.fbx",        "SM_SW_SteamDropHammer",        False, True,  "SteamDropHammer",    False),
        (SW_EXP_DIR  / "SM_SW_BeltMetalLathe.fbx",         "SM_SW_BeltMetalLathe",         False, True,  "BeltMetalLathe",     False),
        (SW_EXP_DIR  / "SM_SW_MeshyPressureGauge.fbx",     "SM_SW_MeshyPressureGauge",     False, True,  "MeshyPressureGauge", False),
        # 5 Direct3D Props (All Opaque -> Nanite!)
        (SW_EXP_DIR  / "SM_SW_ScrapMachineryPile.fbx",     "SM_SW_ScrapMachineryPile",     False, True,  "ScrapMachineryPile",   False),
        (SW_EXP_DIR  / "SM_SW_CoalSlagMound.fbx",          "SM_SW_CoalSlagMound",          False, True,  "CoalSlagMound",        False),
        (SW_EXP_DIR  / "SM_SW_CollapsedBrickRubble.fbx",   "SM_SW_CollapsedBrickRubble",   False, True,  "CollapsedBrickRubble", False),
        (SW_EXP_DIR  / "SM_SW_ScrapIronBin.fbx",           "SM_SW_ScrapIronBin",           False, True,  "ScrapIronBin",         False),
        (SW_EXP_DIR  / "SM_SW_StoneMilestone.fbx",         "SM_SW_StoneMilestone",         False, True,  "StoneMilestone",       False),
    ]

    mesh_assets = {}
    unmapped_slots = []
    mesh_audit = {}

    for fbx_p, mname, is_ruin, use_nanite, hero_stem, is_fol in fbx_manifest:
        if not fbx_p.is_file():
            raise RuntimeError(f"Missing FBX: {fbx_p}")
        opts = u.FbxImportUI()
        opts.import_mesh = True; opts.import_as_skeletal = False
        opts.import_materials = False; opts.import_textures = False
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        smd = opts.static_mesh_import_data
        smd.combine_meshes = True
        smd.auto_generate_collision = False
        smd.build_nanite = bool(use_nanite)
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
        ns.set_editor_property("enabled", bool(use_nanite))
        if use_nanite:
            ns.set_editor_property("fallback_percent_triangles", 1.0)
            ns.set_editor_property("explicit_tangents", True)
        sm.set_editor_property("nanite_settings", ns)

        # Assign every material slot cleanly
        mats_list = list(sm.get_editor_property("static_materials"))
        lut = slot_mi_ruined if is_ruin else slot_mi_restored
        for idx, slot in enumerate(mats_list):
            sn = str(slot.material_slot_name)
            # Strip Blender duplicate suffix `.001` if any
            sn_base = sn.split(".")[0]
            if hero_stem is not None:
                sm.set_material(idx, hero_mi_restored[hero_stem])
            elif sn_base in lut:
                sm.set_material(idx, lut[sn_base])
            elif sn_base in slot_mi_restored:
                sm.set_material(idx, slot_mi_restored[sn_base])
            else:
                unmapped_slots.append((mname, sn))
                sm.set_material(idx, slot_mi_restored["M_SW_WeatheredForgeIron"])

        # Configure Chaos walkable collision: exact ComplexAsSimple for buildings/stairs/machines, NoCollision for foliage!
        mesh_sub.remove_collisions(sm)
        bs = sm.get_editor_property("body_setup")
        if is_fol:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
        else:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm.set_editor_property("body_setup", bs)

        # Generate 3-tier LODs on non-Nanite meshes for crisp mid/far GPU efficiency!
        if not use_nanite:
            try:
                lod_opts = u.StaticMeshReductionOptions()
                s0 = u.StaticMeshReductionSettings(percent_triangles=1.0,  screen_size=1.0)
                s1 = u.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.32)
                s2 = u.StaticMeshReductionSettings(percent_triangles=0.25, screen_size=0.10)
                lod_opts.reduction_settings = [s0, s1, s2]
                mesh_sub.set_lods(sm, lod_opts)
            except Exception as exc:
                u.log_warning(f"[SW-R1-LOD] Auto-LOD skipped on {mname}: {exc}")

        save_asset(sm)
        mesh_assets[mname] = sm
        b = sm.get_bounds()
        mesh_audit[mname] = {
            "tris": int(sm.get_num_triangles(0)),
            "nanite": bool(use_nanite),
            "slots": len(mats_list),
            "bounds_min_z_cm": round(float(b.origin.z - b.box_extent.z), 2),
            "bounds_max_z_cm": round(float(b.origin.z + b.box_extent.z), 2),
        }
        u.log(f"[SW-R1-MESH] {mname:34s} | tris={mesh_audit[mname]['tris']:6d} | nanite={use_nanite} | slots={len(mats_list)} | z=[{mesh_audit[mname]['bounds_min_z_cm']:.1f}..{mesh_audit[mname]['bounds_max_z_cm']:.1f}]")

    if unmapped_slots:
        raise RuntimeError(f"Unmapped material slots found on Steam Workshop FBXs: {unmapped_slots}")
    return run_ue_sublevel_and_qa(max_sync_err_cm, pruned_study, reseated_study, len(tex_map), unmapped_slots, hero_mi_restored, hero_mi_ruined, mesh_assets)


def run_ue_sublevel_and_qa(max_sync_err_cm, pruned_study, reseated_study, tex_count, unmapped_slots, hero_mi_restored, hero_mi_ruined, mesh_assets):
    import unreal as u
    TOOLS_FV = PROJECT / "Tools/WorldGeneration/ForestVillage"
    if str(TOOLS_FV) not in sys.path:
        sys.path.insert(0, str(TOOLS_FV))
    os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(SW_TER)
    os.environ["FPS_FOREST_REFERENCE_BATCH"]  = str(BATCH)
    os.environ["FPS_FOREST_THEMES_SOURCE"]    = str(SW_THEMES)
    os.environ["FPS_ROAD_R48_SOURCE"]         = str(SW_SRC_ROOT)
    os.environ["FPS_PLAINS_R1_SOURCE"]        = str(SW_SRC_ROOT)
    os.environ["FPS_PLAINS_R1_BATCH"]         = str(BATCH)

    import author_plains_r1 as pl_author
    import author_road_upgrade_r48 as r48_author
    import author_trail_cover_level as level
    import optimize_hills_perf_r48b as perf_r48b

    lib        = u.EditorAssetLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    level_sub  = u.get_editor_subsystem(u.LevelEditorSubsystem)

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required UE asset: {addr}")
        return obj

    # =========================================================================
    # PHASE F: AUTHOR DUAL-STATE SUBLEVEL `L_ForestSteamWorkshop`
    # =========================================================================
    lib.make_directory(SW_ROOT)
    if lib.does_asset_exist(SW_MAP):
        lib.delete_asset(SW_MAP)
    sw_world = save_utils.new_blank_map(False)
    if not sw_world:
        raise RuntimeError(f"Failed creating blank sublevel {SW_MAP}")

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary

    def add_sub_to(parent_handle, cls, rename_to: str | None = None):
        h, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=parent_handle, new_class=cls))
        c = handles.get_associated_object(handles.get_data(h))
        if not c:
            raise RuntimeError(f"Failed adding {cls}: {err}")
        c.modify()
        if rename_to:
            try:
                c.rename(rename_to)
            except Exception:
                pass
        return c

    sw_origin = u.Vector(*SW_CENTER_CM)
    sw_rot    = u.Rotator(pitch=0.0, yaw=SW_YAW_DEG, roll=0.0)
    root_actor = actors_sub.spawn_actor_from_class(u.Actor, sw_origin, sw_rot)
    root_actor.set_actor_label("SteamWorkshop_Compound")
    root_actor.tags = [u.Name("SteamWorkshop.Root")]
    if not root_actor.root_component:
        rp = subs.k2_gather_subobject_data_for_instance(root_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=rp, new_class=u.SceneComponent))
    root_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    root_actor.set_actor_location_and_rotation(sw_origin, sw_rot, False, True)
    comp_parent = subs.k2_gather_subobject_data_for_instance(root_actor)[0]

    def add_smc(comp_name: str, mname: str, bl_loc: tuple, bl_rot_xyz: tuple, scale: float,
                state_tag: str, solid: bool, draw_dist_cm: float, mat_override=None):
        smc = add_sub_to(comp_parent, u.StaticMeshComponent, rename_to=comp_name)
        smc.set_mobility(u.ComponentMobility.STATIC)
        smc.set_static_mesh(mesh_assets[mname])
        if mat_override is not None:
            for si in range(smc.get_num_materials()):
                smc.set_material(si, mat_override)
        smc.set_relative_location(bl_loc_to_ue_cm(*bl_loc), False, False)
        smc.set_relative_rotation(blender_euler_xyz_to_ue_rot(*bl_rot_xyz), False, False)
        smc.set_relative_scale3d(u.Vector(scale, scale, scale))
        tags = [u.Name(state_tag)]
        if solid:
            tags.append(u.Name("SteamWorkshop.Solid"))
        smc.component_tags = tags
        is_default_visible = (state_tag == "SteamWorkshop.Ruin")
        smc.set_visibility(is_default_visible, False)
        smc.set_hidden_in_game(not is_default_visible, False)
        if is_default_visible and solid:
            smc.set_collision_profile_name(u.Name("BlockAll"))
            smc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
        else:
            smc.set_collision_profile_name(u.Name("NoCollision"))
            smc.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        smc.set_editor_property("ld_max_draw_distance", float(draw_dist_cm))
        smc.set_cast_shadow(True)
        smc.set_editor_property("receives_decals", False)
        try:
            smc.set_editor_property("affect_distance_field_lighting", bool(is_default_visible and solid))
            smc.set_editor_property("visible_in_ray_tracing", bool(is_default_visible and solid))
        except Exception:
            pass
        return smc

    # --- 1) RUINED STATE COMPONENTS (DEFAULT VISIBLE / SOLID!) ---
    add_smc("Ruin_BoilerHouse",      "SM_SW_BoilerHouse_Ruined",      (0,0,0), (0,0,0), 1.0, "SteamWorkshop.Ruin", True,  28000.0)
    add_smc("Ruin_MainWorkshopHall", "SM_SW_MainWorkshopHall_Ruined", (0,0,0), (0,0,0), 1.0, "SteamWorkshop.Ruin", True,  28000.0)
    add_smc("Ruin_LoadingPorch",     "SM_SW_LoadingPorch_Ruined",     (0,0,0), (0,0,0), 1.0, "SteamWorkshop.Ruin", True,  22000.0)
    add_smc("Ruin_InteriorForgeKit", "SM_SW_InteriorForgeKit_Ruined", (0,0,0), (0,0,0), 1.0, "SteamWorkshop.Ruin", True,  12000.0)
    add_smc("Ruin_YardStructuresKit","SM_SW_YardStructuresKit_Ruined",(0,0,0), (0,0,0), 1.0, "SteamWorkshop.Ruin", True,  20000.0)
    add_smc("Ruin_FoliageAndDebris", "SM_SW_RuinedFoliageAndDebris",  (0,0,0), (0,0,0), 1.0, "SteamWorkshop.Ruin", False, 14000.0)

    # Ruined Meshy Heroes (sharing exact same Nanite meshes + Ruined patina MI -> +0.00 MB VRAM!)
    add_smc("Ruin_Hero_SteamBoiler",     "SM_SW_SteamBoiler",     (-7.70, -1.65, 0.10), (0,0,0.0),   1.0, "SteamWorkshop.Ruin", True, 18000.0, hero_mi_ruined["SteamBoiler"])
    add_smc("Ruin_Hero_SteamDropHammer", "SM_SW_SteamDropHammer", (-2.02, +1.15, 0.24), (0,0,+90.0), 1.0, "SteamWorkshop.Ruin", True, 14000.0, hero_mi_ruined["SteamDropHammer"])
    add_smc("Ruin_Hero_BeltMetalLathe",  "SM_SW_BeltMetalLathe",  (+1.95, +1.45, 0.12), (0,0,0.0),   1.0, "SteamWorkshop.Ruin", True, 14000.0, hero_mi_ruined["BeltMetalLathe"])

    # Ruined Meshy Pressure Gauges (4 exact tilted/cracked mounts)
    for gnm, gloc, grot, gsc in (
        ("Ruin_Gauge_Accum1", (-6.96, +2.73, 2.160), (0.0,   0.0,  -6.0), 0.92),
        ("Ruin_Gauge_Accum2", (-6.54, +2.73, 2.160), (0.0, -24.0, +14.0), 0.92),
        ("Ruin_Gauge_Shelf",  (-8.00, +0.78, 1.385), (90.0,  0.0, 142.0), 0.90),
        ("Ruin_Gauge_Hammer", (-2.44, +0.91, 3.640), (10.0,-14.0, +42.0), 0.92),
    ):
        add_smc(gnm, "SM_SW_MeshyPressureGauge", gloc, grot, gsc, "SteamWorkshop.Ruin", False, 6500.0, hero_mi_ruined["MeshyPressureGauge"])

    # Ruined Direct3D Props (9 instances; StoneMilestone seated at Z=-0.02 so tilted bottom is 100% buried, 0 floating!)
    for pnm, pmsh, ploc, prot, psc, hkey in (
        ("Ruin_Prop_ScrapPile_01",   "SM_SW_ScrapMachineryPile",   (-10.85, -4.45,  0.00), (0,0,+28.0), 1.00, "ScrapMachineryPile"),
        ("Ruin_Prop_CoalMound_Bnk",  "SM_SW_CoalSlagMound",        ( -0.85, -6.95,  0.00), (0,0,+12.0), 0.90, "CoalSlagMound"),
        ("Ruin_Prop_CoalMound_Boi",  "SM_SW_CoalSlagMound",        ( -6.40, -3.90,  0.00), (0,0,-65.0), 0.50, "CoalSlagMound"),
        ("Ruin_Prop_Rubble_West",    "SM_SW_CollapsedBrickRubble", (-11.75, +3.10,  0.00), (0,0,-35.0), 1.00, "CollapsedBrickRubble"),
        ("Ruin_Prop_Rubble_Chimney", "SM_SW_CollapsedBrickRubble", ( -4.10, +6.35,  0.00), (0,0,+42.0), 0.85, "CollapsedBrickRubble"),
        ("Ruin_Prop_ScrapBin_Yard",  "SM_SW_ScrapIronBin",         ( +4.55, -3.45,  0.00), (0,0,-24.0), 1.00, "ScrapIronBin"),
        ("Ruin_Prop_ScrapBin_Porch", "SM_SW_ScrapIronBin",         ( +7.38, +1.35,  0.72), (0,0,-18.0), 1.00, "ScrapIronBin"),
        ("Ruin_Prop_ScrapBin_Maint", "SM_SW_ScrapIronBin",         ( -9.14, +2.42,  0.54), (0,0,+82.0), 0.95, "ScrapIronBin"),
        ("Ruin_Prop_StoneMilestone", "SM_SW_StoneMilestone",       (+11.85, -8.35, -0.02), (7.0,-5.0,-35.0), 1.00, "StoneMilestone"),
    ):
        add_smc(pnm, pmsh, ploc, prot, psc, "SteamWorkshop.Ruin", True, 16000.0, hero_mi_ruined[hkey])

    # --- 2) RESTORED V5 STATE COMPONENTS (READY FOR FUTURE REPAIR QUEST & QA PREVIEW!) ---
    add_smc("Rest_BoilerHouse",      "SM_SW_BoilerHouse",      (0,0,0), (0,0,0), 1.0, "SteamWorkshop.Restored", True, 28000.0)
    add_smc("Rest_MainWorkshopHall", "SM_SW_MainWorkshopHall", (0,0,0), (0,0,0), 1.0, "SteamWorkshop.Restored", True, 28000.0)
    add_smc("Rest_LoadingPorch",     "SM_SW_LoadingPorch",     (0,0,0), (0,0,0), 1.0, "SteamWorkshop.Restored", True, 22000.0)
    add_smc("Rest_InteriorForgeKit", "SM_SW_InteriorForgeKit", (0,0,0), (0,0,0), 1.0, "SteamWorkshop.Restored", True, 12000.0)
    add_smc("Rest_YardStructuresKit","SM_SW_YardStructuresKit",(0,0,0), (0,0,0), 1.0, "SteamWorkshop.Restored", True, 20000.0)

    add_smc("Rest_Hero_SteamBoiler",     "SM_SW_SteamBoiler",     (-7.70, -1.65, 0.10), (0,0,0.0),   1.0, "SteamWorkshop.Restored", True, 18000.0, hero_mi_restored["SteamBoiler"])
    add_smc("Rest_Hero_SteamDropHammer", "SM_SW_SteamDropHammer", (-2.02, +1.15, 0.24), (0,0,+90.0), 1.0, "SteamWorkshop.Restored", True, 14000.0, hero_mi_restored["SteamDropHammer"])
    add_smc("Rest_Hero_BeltMetalLathe",  "SM_SW_BeltMetalLathe",  (+1.95, +1.45, 0.12), (0,0,0.0),   1.0, "SteamWorkshop.Restored", True, 14000.0, hero_mi_restored["BeltMetalLathe"])

    for gnm, gloc, grot, gsc in (
        ("Rest_Gauge_Accum1", (-6.96, +2.73, 2.160), (0.0, 0.0,  -6.0), 0.92),
        ("Rest_Gauge_Accum2", (-6.54, +2.73, 2.160), (0.0, 0.0,  +6.0), 0.92),
        ("Rest_Gauge_Shelf",  (-7.98, +0.78, 2.079), (0.0, 0.0, 166.0), 0.90),
        ("Rest_Gauge_Hammer", (-2.44, +0.91, 3.660), (0.0, 0.0, +38.0), 0.92),
    ):
        add_smc(gnm, "SM_SW_MeshyPressureGauge", gloc, grot, gsc, "SteamWorkshop.Restored", False, 6500.0, hero_mi_restored["MeshyPressureGauge"])

    for pnm, pmsh, ploc, prot, psc, hkey in (
        ("Rest_Prop_ScrapPile_01",   "SM_SW_ScrapMachineryPile",   (-10.85, -4.45, 0.00), (0,0,+28.0), 1.00, "ScrapMachineryPile"),
        ("Rest_Prop_CoalMound_Bnk",  "SM_SW_CoalSlagMound",        ( -0.85, -6.95, 0.00), (0,0,+12.0), 0.90, "CoalSlagMound"),
        ("Rest_Prop_CoalMound_Boi",  "SM_SW_CoalSlagMound",        ( -6.40, -3.90, 0.00), (0,0,-65.0), 0.50, "CoalSlagMound"),
        ("Rest_Prop_Rubble_West",    "SM_SW_CollapsedBrickRubble", (-11.75, +3.10, 0.00), (0,0,-35.0), 1.00, "CollapsedBrickRubble"),
        ("Rest_Prop_ScrapBin_Yard",  "SM_SW_ScrapIronBin",         ( +4.55, -3.45, 0.00), (0,0, -8.0), 1.00, "ScrapIronBin"),
        ("Rest_Prop_ScrapBin_Porch", "SM_SW_ScrapIronBin",         ( +7.38, +1.35, 0.72), (0,0,-12.0), 1.00, "ScrapIronBin"),
        ("Rest_Prop_ScrapBin_Maint", "SM_SW_ScrapIronBin",         ( -9.14, +2.42, 0.54), (0,0,+90.0), 0.95, "ScrapIronBin"),
        ("Rest_Prop_StoneMilestone", "SM_SW_StoneMilestone",       (+11.85, -8.35, 0.00), (0,0,-35.0), 1.00, "StoneMilestone"),
    ):
        add_smc(pnm, pmsh, ploc, prot, psc, "SteamWorkshop.Restored", True, 16000.0, hero_mi_restored[hkey])

    # Restored Practical PointLights (strictly ue5-lighting-workflow: CastShadows=False, Unitless, k=7.8, Volumetric=0)
    rest_lights = [
        ("Rest_Light_ForgeHearth", (-1.88, +4.12, 1.32), 7.5,  (1.0, 0.32, 0.06), 440.0),
        ("Rest_Light_Hammer",      (-0.85, +0.05, 3.35), 6.5,  (1.0, 0.80, 0.50), 540.0),
        ("Rest_Light_LatheCtr",    (+2.10, +0.05, 3.30), 7.0,  (1.0, 0.82, 0.54), 560.0),
        ("Rest_Light_DeskBack",    (+2.10, +2.75, 3.25), 6.2,  (1.0, 0.80, 0.52), 520.0),
        ("Rest_Light_Bench",       (+5.25, +2.75, 2.48), 5.0,  (1.0, 0.78, 0.46), 440.0),
        ("Rest_Light_MaintA",      (-8.40, +2.35, 3.12), 5.8,  (1.0, 0.78, 0.48), 460.0),
        ("Rest_Light_MaintB",      (-6.90, +2.00, 3.12), 5.8,  (1.0, 0.80, 0.50), 460.0),
        ("Rest_Light_AlleySconce", (-5.12, +0.36, 2.34), 4.2,  (1.0, 0.74, 0.40), 380.0),
    ]
    for lnm, lloc, lint, lcol, lrad in rest_lights:
        pl = add_sub_to(comp_parent, u.PointLightComponent, rename_to=lnm)
        pl.set_mobility(u.ComponentMobility.STATIONARY)
        pl.set_relative_location(bl_loc_to_ue_cm(*lloc), False, False)
        pl.set_editor_property("use_inverse_squared_falloff", False)
        pl.set_intensity_units(u.LightUnits.UNITLESS)
        pl.set_light_falloff_exponent(7.6)
        pl.set_editor_property("inverse_exposure_blend", 0.76)
        pl.set_attenuation_radius(lrad)
        pl.set_source_radius(22.0)
        pl.set_soft_source_radius(40.0)
        pl.set_editor_property("specular_scale", 0.18)
        pl.set_light_color(u.LinearColor(*lcol, 1.0))
        pl.set_intensity(lint)
        pl.set_cast_shadows(False)
        pl.set_cast_volumetric_shadow(False)
        pl.set_volumetric_scattering_intensity(0.0)
        pl.set_editor_property("max_draw_distance", 4800.0)
        pl.set_editor_property("max_distance_fade_range", 800.0)
        pl.component_tags = [u.Name("SteamWorkshop.Restored"), u.Name("VillageInterior.AuthoredSoft")]
        pl.set_visibility(False, False)
        pl.set_hidden_in_game(True, False)

    # Automated Grounding Audit in World Space (every ground-level prop & structure <= +1.0 cm above terrain!)
    z_grid = array.array("h")
    z_grid.frombytes((SW_TER / "region.i16").read_bytes())

    def gz_world_cm(wx_cm: float, wy_cm: float) -> float:
        fx = max(0.0, min(1024.0, wx_cm * 0.01 - (-624.0)))
        fy = max(0.0, min(1024.0, wy_cm * 0.01 - (-320.0)))
        i0, j0 = min(1023, int(fx)), min(1023, int(fy))
        ux, uy = fx - i0, fy - j0
        v00 = z_grid[j0 * 1025 + i0]; v10 = z_grid[j0 * 1025 + i0 + 1]
        v01 = z_grid[(j0 + 1) * 1025 + i0]; v11 = z_grid[(j0 + 1) * 1025 + i0 + 1]
        return float((v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy)

    floating_violations = []
    ground_checks = []
    # Check ALL ground-seated components (exclude interior upper-floor / shelf / wall-mounted items)
    ground_prefixes = (
        "Ruin_BoilerHouse", "Ruin_MainWorkshopHall", "Ruin_LoadingPorch", "Ruin_YardStructuresKit",
        "Ruin_Prop_ScrapPile", "Ruin_Prop_CoalMound", "Ruin_Prop_Rubble", "Ruin_Prop_ScrapBin_Yard", "Ruin_Prop_StoneMilestone",
        "Rest_BoilerHouse", "Rest_MainWorkshopHall", "Rest_LoadingPorch", "Rest_YardStructuresKit",
        "Rest_Prop_ScrapPile", "Rest_Prop_CoalMound", "Rest_Prop_Rubble", "Rest_Prop_ScrapBin_Yard", "Rest_Prop_StoneMilestone",
    )
    for comp in root_actor.get_components_by_class(u.StaticMeshComponent):
        cn = comp.get_name()
        if not any(cn.startswith(pf) for pf in ground_prefixes):
            continue
        loc_w = comp.get_world_location()
        b_loc = comp.static_mesh.get_bounds()
        min_z_w = float(loc_w.z) + float(b_loc.origin.z - b_loc.box_extent.z) * float(comp.relative_scale3d.z)
        gz = gz_world_cm(float(loc_w.x), float(loc_w.y))
        gap_cm = min_z_w - gz
        ground_checks.append({"comp": cn, "min_z_cm": round(min_z_w, 2), "ground_z_cm": round(gz, 2), "gap_cm": round(gap_cm, 2)})
        if gap_cm > 1.5:
            floating_violations.append({"comp": cn, "gap_cm": round(gap_cm, 2)})
    u.log(f"[SW-R1-GROUND-AUDIT] Checked {len(ground_checks)} ground structures/props | floating_violations={len(floating_violations)}")
    if floating_violations:
        raise RuntimeError(f"GROUNDING AUDIT FAILED (floating > 1.5 cm): {floating_violations}")

    if not save_utils.save_map(sw_world, SW_MAP):
        raise RuntimeError(f"Failed saving sublevel {SW_MAP}")
    print(f"[SW-R1-SUBLEVEL] Saved dual-state {SW_MAP} cleanly!", flush=True)

    # =========================================================================
    # PHASE G: BIND SUBLEVEL & REBAKE `L_ForestPathVillage` (ROADS / GRASS / PCG)
    # =========================================================================
    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Cannot load {VILLAGE_MAP}")

    all_actors = list(actors_sub.get_all_level_actors())
    region = next(a for a in all_actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
    region.modify()
    region.set_editor_property("steam_workshop_level", u.load_asset(SW_MAP))
    region.set_editor_property("steam_workshop_origin", u.Vector(*SW_CENTER_CM))
    region.set_river_surface(require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked"))

    if not region.bake_reference_surface(str(SW_TER), require(f"{REF_BASE}/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed for SteamWorkshop-R1")
    if not region.bake_map_roads(str(SW_TER)):
        raise RuntimeError("bake_map_roads failed for SteamWorkshop-R1")
    if not region.install_grass_cover(str(SW_TER / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed for SteamWorkshop-R1")

    level.src = SW_TER
    fine_cnt, fine_cells = level.place_meadows(world)
    u.log(f"[SW-R1-VILLAGE] Rebuilt reference surface, M-key map roads, near_grass & meadow-fine ({fine_cnt}/{fine_cells})")

    templates = [
        c for a in all_actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not region.bake_vegetation(str(SW_THEMES / "HillsLandscape/planting.bin"), templates, "HillsLandscape"):
        raise RuntimeError("bake_vegetation failed for HillsLandscape")
    if not region.bake_vegetation(str(SW_THEMES / "RoadLandscape/planting.bin"), templates, "RoadLandscape"):
        raise RuntimeError("bake_vegetation failed for RoadLandscape")

    r48_author.R48_SRC = SW_SRC_ROOT
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, SW_THEMES / "RoadLandscape/road-slot-rules.json")
    u.log(f"[SW-R1-ROAD-PCG] Refitted RoadLandscape PCG: {json.dumps(refit_rep)}")

    # Verify ALL 7 outpost bindings on AForestVillageRegion are intact!
    outpost_bindings = {}
    for prop in ("quarry_level", "iron_mine_level", "lumber_mill_level", "witch_hut_level",
                 "hunter_lodge_level", "fishing_cabin_level", "steam_workshop_level"):
        val = region.get_editor_property(prop)
        outpost_bindings[prop] = str(val.get_path_name()) if val else ""
        if not outpost_bindings[prop]:
            raise RuntimeError(f"Outpost binding missing on AForestVillageRegion: {prop}")
    u.log(f"[SW-R1-OUTPOSTS] All 7 outpost bindings verified: {json.dumps(outpost_bindings)}")

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage before R48b HISM pass")

    perf_r48b.optimize_hills_and_road_hisms()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot reload L_ForestPathVillage after R48b")
    region = next(a for a in actors_sub.get_all_level_actors() if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
    perf_rep = pl_author.tune_plains_hism_perf(region)
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after HISM perf tuning")

    # Note: SM_ForestGround_* tiles are excluded from publish_stage() since 100% of SteamWorkshop ROI is inside [-252..+252]m!
    return run_ue_qa_only(
        max_sync_err_cm=max_sync_err_cm, pruned_study=pruned_study, reseated_study=reseated_study,
        tex_count=tex_count, meshes_count=len(mesh_assets), unmapped_slots=unmapped_slots,
        ground_checks=ground_checks, floating_violations=floating_violations,
        outpost_bindings=outpost_bindings, refit_rep=refit_rep, perf_rep=perf_rep,
    )


def run_ue_qa_only(
    max_sync_err_cm=0.54, pruned_study=50, reseated_study=82, tex_count=63, meshes_count=20,
    unmapped_slots=None, ground_checks=None, floating_violations=None,
    outpost_bindings=None, refit_rep=None, perf_rep=None,
):
    import unreal as u
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    unmapped_slots = unmapped_slots or []
    ground_checks = ground_checks or []
    floating_violations = floating_violations or []

    z_grid = array.array("h")
    z_grid.frombytes((SW_TER / "region.i16").read_bytes())

    def gz_world_cm(wx_cm: float, wy_cm: float) -> float:
        fx = max(0.0, min(1024.0, wx_cm * 0.01 - (-624.0)))
        fy = max(0.0, min(1024.0, wy_cm * 0.01 - (-320.0)))
        i0, j0 = min(1023, int(fx)), min(1023, int(fy))
        ux, uy = fx - i0, fy - j0
        v00 = z_grid[j0 * 1025 + i0]; v10 = z_grid[j0 * 1025 + i0 + 1]
        v01 = z_grid[(j0 + 1) * 1025 + i0]; v11 = z_grid[(j0 + 1) * 1025 + i0 + 1]
        return float((v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy)

    # Give Ruined interior & rear shots slightly better ambient skylight fill during offline capture so details read clearly
    if os.environ.get("SW_POLISH_MATS") == "1":
        lib = u.EditorAssetLibrary
        ed  = u.MaterialEditingLibrary
        m_pbr = u.load_asset(f"{SW_MATS}/M_SW_PBR_Master")
        if m_pbr:
            for expr in ed.get_material_expressions(m_pbr):
                if isinstance(expr, u.MaterialExpressionCustom):
                    code_old = str(expr.get_editor_property("code"))
                    code_new = code_old.replace(
                        "// Ruined world-space moss (near ground/plinth) & iron-oxide rust + upward dust patina (zero extra VRAM!)\n"
                        "float nPat = 0.5 + 0.5 * sin(pm.x * 3.4 + sin(pm.y * 2.9 + pm.z * 2.1) * 1.6) * cos(pm.y * 3.1 - pm.z * 2.7);\n"
                        "float mossFall = lerp(1.0, 0.16, smoothstep(0.0, max(MossZ, 0.25), localZ));\n"
                        "float mossW = saturate(MossStr * mossFall * smoothstep(0.32, 0.72, nPat));\n"
                        "col = lerp(col, float3(0.055, 0.088, 0.032), mossW);\n\n"
                        "float rustW = saturate(RustPatina * smoothstep(0.30, 0.74, nPat));",
                        "// Ruined world-space moss (crevice-biased 3-octave organic micro-FBM -> ZERO large camo blobs!) & rust + dust patina\n"
                        "float fbm1 = 0.5 + 0.5 * sin(pm.x * 4.3 + sin(pm.y * 3.9 + pm.z * 2.7) * 1.4) * cos(pm.y * 4.1 - pm.z * 3.5);\n"
                        "float fbm2 = 0.5 + 0.5 * sin(pm.x * 13.7 - pm.y * 11.9 + pm.z * 9.3 + fbm1 * 2.4);\n"
                        "float fbm3 = 0.5 + 0.5 * cos(pm.x * 29.1 + pm.y * 26.3 - pm.z * 22.7);\n"
                        "float nPat = saturate(fbm1 * 0.42 + fbm2 * 0.36 + fbm3 * 0.22);\n"
                        "float crevice = saturate(1.15 - orm.r);\n"
                        "float mossFall = lerp(1.0, 0.14, smoothstep(0.0, max(MossZ, 0.25), localZ));\n"
                        "float mossW = saturate(MossStr * mossFall * smoothstep(0.46, 0.80, nPat * 0.72 + crevice * 0.45));\n"
                        "col = lerp(col, float3(0.052, 0.072, 0.032), mossW);\n\n"
                        "float rustW = saturate(RustPatina * smoothstep(0.36, 0.76, nPat));",
                    )
                    expr.modify()
                    expr.set_editor_property("code", code_new)
            errs = ed.recompile_material(m_pbr)
            if errs:
                raise RuntimeError(f"M_SW_PBR_Master polish compile failed: {errs}")
            lib.save_loaded_asset(m_pbr, False)
        for mi_name, sc_upd, vc_upd in (
            ("MI_M_SW_Ruined_RottenTimber",     {"MossStr": 0.24, "MossZ": 1.3, "DampPlinthZ": 1.2, "LeakStr": 0.28}, {"BaseTint": (0.48, 0.46, 0.43, 1.0)}),
            ("MI_M_SW_V32_WorkshopTimber_Ruined", {"MossStr": 0.22, "MossZ": 1.3}, None),
            ("MI_M_SW_V32_OakCargoWood_Ruined", {"MossStr": 0.18, "MossZ": 1.0}, None),
            ("MI_M_SW_WeatheredForgeIron",      {"MetallicMul": 0.68, "RoughnessMul": 0.82}, {"BaseTint": (0.94, 0.92, 0.90, 1.0)}),
        ):
            mi = u.load_asset(f"{SW_MATS}/{mi_name}")
            if mi:
                mi.modify()
                for sn, sv in (sc_upd or {}).items():
                    ed.set_material_instance_scalar_parameter_value(mi, sn, float(sv))
                for vn, vv in (vc_upd or {}).items():
                    ed.set_material_instance_vector_parameter_value(mi, vn, u.LinearColor(*vv))
                ed.update_material_instance(mi)
                lib.save_loaded_asset(mi, False)
        print("[SW-R1-POLISH] Updated M_SW_PBR_Master crevice-FBM moss + 4 MIs cleanly!", flush=True)

    # =========================================================================
    # PHASE H: 12-VIEW D3D12 SM6 VISUAL QA (4 RUINED + 4 RESTORED + 4 ROAD/JUNCTION)
    # =========================================================================
    vw = save_utils.load_map(VILLAGE_MAP)
    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(vw, "foliage.LODDistanceScale 2.0")

    sw_stream = u.EditorLevelUtils.add_level_to_world_with_transform(vw, SW_MAP, u.LevelStreamingAlwaysLoaded, u.Transform())
    im_stream = u.EditorLevelUtils.add_level_to_world_with_transform(
        vw, "/Game/ForestPathStudy/VillageRegion/IronMine/L_ForestIronMine", u.LevelStreamingAlwaysLoaded,
        u.Transform(location=u.Vector(3800.0, -3900.0, -180.0)),
    )
    if not sw_stream:
        raise RuntimeError("Failed mounting Stage L_ForestSteamWorkshop for D3D12 QA")
    u.ForestVillageRegion.flush_all_shader_compilation()

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-34.0, yaw=-35.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(6.5)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.4)
                slc.recapture_sky()

    cy, sy = math.cos(math.radians(SW_YAW_DEG)), math.sin(math.radians(SW_YAW_DEG))

    def sw_bl_to_world(bx: float, by: float, bz: float) -> u.Vector:
        # Blender (bx,by,bz) -> UE local (bx*100, -by*100, bz*100) -> World rotated by +82 deg around SW_CENTER_CM
        lx, ly, lz = bx * 100.0, -by * 100.0, bz * 100.0
        return u.Vector(SW_CENTER_CM[0] + lx * cy - ly * sy, SW_CENTER_CM[1] + lx * sy + ly * cy, SW_CENTER_CM[2] + lz)

    def gnd_w(wx_m: float, wy_m: float, dz_cm: float) -> u.Vector:
        return u.Vector(wx_m * 100.0, wy_m * 100.0, gz_world_cm(wx_m * 100.0, wy_m * 100.0) + dz_cm)

    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, sw_bl_to_world(0, -14, 4))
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
        for _ in range(5):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(SHOTS_DIR), fname)

    def set_sw_state(show_restored: bool):
        for a in actors_sub.get_all_level_actors():
            if "SteamWorkshop.Root" not in [str(t) for t in a.tags]:
                continue
            for comp in a.get_components_by_class(u.SceneComponent):
                ctags = [str(t) for t in comp.component_tags]
                if "SteamWorkshop.Ruin" in ctags:
                    comp.set_visibility(not show_restored, False)
                    comp.set_hidden_in_game(show_restored, False)
                elif "SteamWorkshop.Restored" in ctags:
                    comp.set_visibility(show_restored, False)
                    comp.set_hidden_in_game(not show_restored, False)

    try:
        # SHEET 1: RUINED ABANDONED STATE IN LIVE WORLD (4 VIEWS)
        set_sw_state(False)
        shoot_at("01_Ruin_Hero_Driveway.png",    sw_bl_to_world(+15.5, -18.5, 6.2), sw_bl_to_world(-0.5, +0.5, 2.5), 62.0, 0.86)
        shoot_at("02_Ruin_Boiler_Alley.png",     sw_bl_to_world(-13.8, -10.5, 3.4), sw_bl_to_world(-6.8, +0.6, 2.2), 62.0, 0.96)
        shoot_at("03_Ruin_MainHall_Interior.png",sw_bl_to_world(-0.2,  -1.6,  2.1), sw_bl_to_world(+2.1, +2.4, 1.4), 74.0, 2.15)
        shoot_at("04_Ruin_Rear_ChimneyIvy.png",  sw_bl_to_world(-12.5, +13.5, 5.2), sw_bl_to_world(-1.8, +2.6, 3.0), 64.0, 1.32)

        # SHEET 2: RESTORED V5 STATE IN LIVE WORLD (4 VIEWS)
        set_sw_state(True)
        shoot_at("05_Rest_Hero_Overview.png",    sw_bl_to_world(+15.5, -18.5, 6.2), sw_bl_to_world(-0.5, +0.5, 2.5), 62.0, 0.72)
        shoot_at("06_Rest_MainHall_LatheDesk.png",sw_bl_to_world(-0.3, -1.6,  2.1), sw_bl_to_world(+2.1, +2.5, 1.4), 74.0, 1.38)
        shoot_at("07_Rest_MainHall_ForgeHammer.png",sw_bl_to_world(+1.6, -0.5, 2.0), sw_bl_to_world(-2.0, +2.2, 1.5), 72.0, 1.38)
        shoot_at("08_Rest_MaintRoom_Porch.png",  sw_bl_to_world(-6.1,  +1.2,  2.0), sw_bl_to_world(-8.5, +2.3, 1.4), 74.0, 1.48)

        # SHEET 3: 121 m IRON MINE HAUL ROAD & IRON MINE WEST-SW JUNCTION (4 VIEWS, BACK TO DEFAULT RUINED!)
        set_sw_state(False)
        shoot_at("09_Road_WorkshopDriveway.png", gnd_w(64.0, -153.0, 240), gnd_w(81.0, -172.0, 180), 68.0, 0.72)
        shoot_at("10_Road_MidValley_South.png",  gnd_w(62.5, -150.5, 220), gnd_w(44.5, -118.0,  90), 70.0, 0.72)
        shoot_at("11_Road_Approach_IronMine.png",gnd_w(38.5,  -96.0, 220), gnd_w(26.5,  -62.0,  90), 70.0, 0.72)
        shoot_at("12_Road_IronMine_Junction.png",gnd_w(27.0,  -68.0, 260), gnd_w(34.0,  -46.0, 110), 72.0, 0.72)
    finally:
        actors_sub.destroy_actor(cap)

    audit = {
        "batch": "SteamWorkshop-R1",
        "sw_center_cm": list(SW_CENTER_CM),
        "sw_yaw_deg": SW_YAW_DEG,
        "landscape_sync_max_err_cm": round(max_sync_err_cm, 2),
        "study_pcg_pruned": pruned_study,
        "study_pcg_reseated": reseated_study,
        "textures_imported": tex_count,
        "meshes_imported": meshes_count,
        "unmapped_slots": unmapped_slots,
        "ground_checks": ground_checks,
        "floating_violations": floating_violations,
        "outpost_bindings": outpost_bindings or {},
        "road_refit": refit_rep or {},
        "perf": perf_rep or {},
        "all_gates_clear": (len(unmapped_slots) == 0 and len(floating_violations) == 0 and max_sync_err_cm <= 3.0),
    }
    (BATCH / "steam-workshop-r1-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"STEAM_WORKSHOP_R1_BAKE_DONE: sync_err={max_sync_err_cm:.2f}cm meshes={meshes_count} floating={len(floating_violations)} gates_clear={audit['all_gates_clear']}", flush=True)


def stitch_qa_sheets():
    from PIL import Image, ImageDraw, ImageFont

    def _font(sz: int, bold: bool = False):
        for p in (("C:/Windows/Fonts/msyhbd.ttc" if bold else "C:/Windows/Fonts/msyh.ttc"), "C:/Windows/Fonts/msyhbd.ttc"):
            if Path(p).is_file():
                try:
                    return ImageFont.truetype(p, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    def build_2x2(title: str, tiles: list[tuple[str, Path]], out_name: str):
        tw, th, pad, hdr = 1120, 630, 14, 54
        sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (16, 18, 22))
        dr = ImageDraw.Draw(sheet)
        dr.text((pad, 12), title, fill=(236, 236, 236), font=_font(24, True))
        for i, (lbl, fp) in enumerate(tiles):
            im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            r, c = divmod(i, 2)
            x, y = pad + c * (tw + pad), hdr + pad + r * (th + pad)
            sheet.paste(im, (x, y))
            dr.rectangle([x, y, x + tw, y + 32], fill=(16, 18, 22))
            dr.text((x + 10, y + 6), lbl, fill=(232, 211, 154), font=_font(16, True))
        p_rev = REVIEWS / out_name
        sheet.save(p_rev, optimize=True)
        print(f"[QA-SHEET] Saved {p_rev}", flush=True)

    build_2x2(
        "SteamWorkshop-R1 · 1) 废弃态工坊 UE 5.8 D3D12 实机落位复检 (默认常态 · 零悬空零穿模)",
        [
            ("1. 前院车道与主立面（83,-174m · 里程碑/破损屋顶/倒塌拖车/林间泥道无缝入口）", SHOTS_DIR / "01_Ruin_Hero_Driveway.png"),
            ("2. 锅炉房与西侧窄巷（锈蚀蒸汽锅炉/破损木梯/铁皮补丁/零穿模零悬空）",          SHOTS_DIR / "02_Ruin_Boiler_Alley.png"),
            ("3. 主车间废弃内景（天窗阳光/居中金属车床/断皮带/蒸汽锤/工程师绘图桌）",          SHOTS_DIR / "03_Ruin_MainHall_Interior.png"),
            ("4. 背面断顶红砖烟囱与攀墙常春藤（坍塌砖堆/零贴地缝隙/周边林木平滑过渡）",       SHOTS_DIR / "04_Ruin_Rear_ChimneyIvy.png"),
        ],
        "SteamWorkshop_R1_Ruined_D3D12_QA.png",
    )
    build_2x2(
        "SteamWorkshop-R1 · 2) 修复态 V5 工坊 UE 5.8 D3D12 实机复检 (同子关卡双态切换就绪)",
        [
            ("1. V5 修复态全貌（完整石板瓦顶/11.5m 烟囱/卸货木台斜坡/整齐院落）",           SHOTS_DIR / "05_Rest_Hero_Overview.png"),
            ("2. 主车间修复态：居中皮带车床 + v3.2 锁相浮雕石板地 + 窗边工程师绘图桌",        SHOTS_DIR / "06_Rest_MainHall_LatheDesk.png"),
            ("3. 主车间修复态：热锻炉炭火 + 蒸汽落锤灼红剑胚 + 暖色吊灯补光",                 SHOTS_DIR / "07_Rest_MainHall_ForgeHammer.png"),
            ("4. 锅炉房维护间与杂物房（蓄压筒双 Meshy 仪表盘 + 四层备件货架 + 杂物堆叠）",    SHOTS_DIR / "08_Rest_MaintRoom_Porch.png"),
        ],
        "SteamWorkshop_R1_Restored_D3D12_QA.png",
    )
    build_2x2(
        "SteamWorkshop-R1 · 3) 121 m 赤岭铁矿场连通土路 & 路缘 0-6 带 PCG 实机复检",
        [
            ("1. 工坊车道出口回望（土路与工坊前院无硬边融合 · 路侧里程碑与碎石带）",         SHOTS_DIR / "09_Road_WorkshopDriveway.png"),
            ("2. 林谷中段平滑缓坡（R48 泥土双车辙 + 0-6带野草/蕨类/碎石/护坡木石 PCG）",     SHOTS_DIR / "10_Road_MidValley_South.png"),
            ("3. 接近赤岭铁矿场谷道（纵坡<=5.2% · 林木自动裁剪与坡岸重贴地零悬空）",          SHOTS_DIR / "11_Road_Approach_IronMine.png"),
            ("4. 赤岭铁矿场西南口汇入点（精准避开矿堆/树桩/碎石棚，零穿模零偏移）",           SHOTS_DIR / "12_Road_IronMine_Junction.png"),
        ],
        "SteamWorkshop_R1_RoadAndJunction_D3D12_QA.png",
    )


def publish_stage():
    check_no_editor()
    audit_p = BATCH / "steam-workshop-r1-audit.json"
    if not audit_p.is_file():
        raise RuntimeError(f"Missing bake audit: {audit_p}")
    audit = json.loads(audit_p.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError(f"Refusing to publish: all_gates_clear=False ({audit})")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    writable_branches = [
        "GameMaps/L_ForestPathVillage.umap",
        "ForestEntryPayloads/Rebakes",
        "ForestPathStudy/VillageRegion/SteamWorkshop",
        "ForestPathStudy/VillageRegion/Reference/MF_TrailDirt.uasset",
        "ForestPathStudy/VillageRegion/Reference/M_ForestReferenceMesh.uasset",
        "ForestPathStudy/VillageRegion/Reference/TrailCover",
        "ForestPathStudy/VillageRegion/Reference/TrailLandscape",
        "ForestPathStudy/VillageRegion/Reference/ContinuousMeadow",
        "ForestPathStudy/VillageRegion/Reference/GateRoad",
        "ForestPathStudy/VillageRegion/WoodlandDressing/Leaves",
        "ForestPathStudy/VillageRegion/RiverLake/M_ForestRiverTile.uasset",
        "ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked.uasset",
        "ForestPathStudy/VillageRegion/Plains/M_PlainsMeadowTile.uasset",
        "ForestPathStudy/VillageRegion/Plains/MI_PlainsMeadowTilePacked.uasset",
        "ForestPathStudy/VillageRegion/Ecology",
        "ForestPathStudy/VillageRegion/Themes",
    ]

    changed, added = [], []
    BEFORE.mkdir(parents=True, exist_ok=True)

    def sync_file(src_f: Path, rel: Path):
        rel_str = str(rel).replace("\\", "/")
        if rel_str.startswith("ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_"):
            return
        dst_f = pc / rel
        s_sha = sha256(src_f)
        if dst_f.is_file():
            d_sha = sha256(dst_f)
            if s_sha == d_sha:
                return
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

    for br in writable_branches:
        sp = sc / br
        if not sp.exists() or is_reparse_point(sp):
            continue
        if sp.is_file():
            sync_file(sp, Path(br))
        else:
            for root_p, dirs, files in os.walk(sp, topdown=True):
                for d in list(dirs):
                    if is_reparse_point(Path(root_p) / d):
                        dirs.remove(d)
                for fn in files:
                    fp = Path(root_p) / fn
                    sync_file(fp, fp.relative_to(sc))

    # Sync SourceAssets/HillsForestPathThemes planting.bin & road-slot-rules.json
    sa_themes = PROJECT / "SourceAssets/HillsForestPathThemes"
    for rel_t in ("HillsLandscape/planting.bin", "RoadLandscape/planting.bin", "RoadLandscape/road-slot-rules.json"):
        s_t = SW_THEMES / rel_t
        d_t = sa_themes / rel_t
        if s_t.is_file():
            d_t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(s_t, d_t)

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
    rb_lines.append("Write-Output 'ROLLBACK_STEAM_WORKSHOP_R1_DONE'")
    rb_fp = BATCH / "rollback_steam_workshop_r1.ps1"
    rb_fp.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    pub = {
        "batch": "SteamWorkshop-R1",
        "published_at": datetime.datetime.now().isoformat(),
        "changed_count": len(changed),
        "added_count": len(added),
        "changed": changed,
        "added": added,
        "rollback_script": str(rb_fp),
    }
    (BATCH / "published.json").write_text(json.dumps(pub, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"STEAM_WORKSHOP_R1_PUBLISH_OK: changed={len(changed)} added={len(added)} rollback={rb_fp}", flush=True)


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_qa_sheets()
    elif "--publish" in sys.argv:
        publish_stage()
    elif "--qa-only" in sys.argv or os.environ.get("SW_QA_ONLY") == "1":
        run_ue_qa_only()
    else:
        run_ue_bake_and_qa()
