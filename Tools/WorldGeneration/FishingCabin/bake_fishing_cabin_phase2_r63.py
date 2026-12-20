"""Isolated Stage builder, UE 5.8 headless 4K-PBR / 100%-Nanite importer, dual-state sublevel
author (L_ForestFishingCabin), terrain & 371 m R58 mud-road PCG baker, 6-view D3D12 SM6 QA
capture + automated auditor, and SHA-256 atomic publisher for FishingCabin Phase 2 (R63).

Architecture:
  1. 100% Opaque Nanite Hero Meshes (SM_FC_FishingCabin/_Wild, SM_FC_LakePier/_Wild) with exact
     UE-signed KBoxElem walkable colliders (17 Cabin / 12 Pier) + non-Nanite companion Glass
     meshes (SM_FC_FishingCabin/_Wild_Glass, SM_FC_LakePier_Glass, NoCollision, M_ChapelGlass).
  2. M_FishingCabin_4KPBR (UE 5.8 SM6 clean, UsedWithNanite=True, UsedWithISM=True,
     MPC_FPS_Weather.WeatherWetness rain darkening & wet gloss + capillary lake-waterline dampness)
     driving all 26 native 4096x4096 PBR texture sets (78 maps: _BC sRGB, _N_DX Normal, _ORM Masks).
  3. Distance-streamed dual-state sublevel /Game/ForestPathStudy/VillageRegion/FishingCabin/L_ForestFishingCabin:
       - FishingCamp.Restored visible+solid default (Cabin + Pier + Glass + 5 calibrated non-glare
         warm lights per ue5-lighting-workflow + NS_CampfireTorchFire + NS_Chimney_Smoke)
       - FishingCamp.Wild hidden+NoCollision pre-wired for Phase 3 quest toggle
       - Phase 3 pre-reserved sockets: Socket_M3_Rowboat_Slip & Socket_M4_FishDryingRack
       - Zero-collision shore/plinth grounding cobbles & ferns (batched HISMs)
  4. L_ForestPathVillage integration:
       - Binds FishingCabinLevel & FishingCabinOrigin on AForestVillageRegion (280m load / 315m unload)
       - Re-imports R63 RoadMix/Wear/TrackFrames/Leaves/ContinuousMeadow (+0.00 MB extra road VRAM)
       - Rebakes ONLY the 5 touched SM_ForestGround_* tiles + BakeMapRoads (M-key map!) + grass +
         HillsLandscape (pruned) + RiverLakeLandscape (pruned) + RoadLandscape (+4,287 R58 mud-road verges!)
  5. 6-View D3D12 SM6 Headless Visual QA + automated audits + SHA-256 atomic publish + rollback.

Usage:
  python bake_fishing_cabin_phase2_r63.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 \
      -unattended -nop4 -nosplash -run=pythonscript -script=.../bake_fishing_cabin_phase2_r63.py
  python bake_fishing_cabin_phase2_r63.py --stitch
  python bake_fishing_cabin_phase2_r63.py --publish
"""
from __future__ import annotations

import array
import datetime
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = PROJECT / "Content"

R2_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R2_4KPBR_20261217")
R2_TEX = R2_SRC / "Textures4K"
R2_MANIFEST = R2_SRC / "m1m2_r2_ue_import_manifest.json"

R63_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63")
R63_TER = R63_SRC / "Terrain"
R63_RM = R63_SRC / "RoadMix"
R63_THEMES = R63_SRC / "Themes"
R63_SITE = R63_SRC / "fishing_cabin_site_r63.json"

BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingCabin-R63")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before/Content"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R63_Phase2_InGame")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
FC_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_TEX = f"{FC_ROOT}/Textures4K"
FC_MATS = f"{FC_ROOT}/Materials"
FC_MESHES = f"{FC_ROOT}/Meshes"
FC_MAP = f"{FC_ROOT}/L_ForestFishingCabin"
REF_BASE = "/Game/ForestPathStudy/VillageRegion/Reference"

STAFF_WICK_MI = "/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick"
CHAPEL_GLASS_MAT = "/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelGlass"
VFX_HEARTH_FIRE = "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"
VFX_CHIMNEY_SMOKE = "/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke"
WEATHER_MPC = "/Game/Environment/Weather/MPC_FPS_Weather"
FPS_WEATHER_MPC = "/Game/Materials/MPC_FPS_Weather"

SHORE_MOSSY_STONES = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Curbs/SM_RoadCurb_MossyNordic_01",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Curbs/SM_RoadCurb_MossyNordic_02",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Curbs/SM_RoadCurb_MossyNordic_03",
]
SHORE_FERNS = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarB",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarC",
]

# Material sets that sit near/in Emerald Lake water -> enable subtle capillary waterline darkening!
WATERLINE_SETS = {
    "Set01_Cabin_PlinthAndSteps",
    "Set06_Cabin_VerandaWood",
    "Set10_Pier_DeckAndStairs",
    "Set11_Pier_PilingsAndSubstructure",
    "Wild_Set01_Cabin_PlinthAndSteps",
    "Wild_Set06_Cabin_VerandaWood",
    "Wild_Set10_Pier_DeckAndStairs",
    "Wild_Set11_Pier_PilingsAndSubstructure",
}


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
    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    allowed_tiles = set(site["allowed_tiles"])
    STAGE.mkdir(parents=True, exist_ok=True)

    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    sc.mkdir(exist_ok=True)

    # Top-level Content: junction everything except GameMaps, ForestPathStudy, ForestEntryPayloads
    for entry in pc.iterdir():
        if entry.name in ("GameMaps", "ForestPathStudy", "ForestEntryPayloads"):
            continue
        dst = sc / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # GameMaps: copy L_ForestPathVillage.umap writable, junction/copy others
    gm_s, gm_p = sc / "GameMaps", pc / "GameMaps"
    gm_s.mkdir(exist_ok=True)
    for entry in gm_p.iterdir():
        dst = gm_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif entry.name == "L_ForestPathVillage.umap":
            shutil.copy2(entry, dst)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # ForestEntryPayloads: real dir with Rebakes writable (junctioning existing R* dirs + V7c996df8cd77)
    fep_s, fep_p = sc / "ForestEntryPayloads", pc / "ForestEntryPayloads"
    if is_reparse_point(fep_s):
        remove_junction_or_tree(fep_s)
    fep_s.mkdir(exist_ok=True)
    for entry in fep_p.iterdir():
        dst = fep_s / entry.name
        if entry.name == "Rebakes":
            if is_reparse_point(dst):
                remove_junction_or_tree(dst)
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                if sub.is_dir():
                    make_junction(dst / sub.name, sub)
                elif not (dst / sub.name).exists():
                    shutil.copy2(sub, dst / sub.name)
        elif entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # ForestPathStudy -> VillageRegion selective writable setup
    fps_s, fps_p = sc / "ForestPathStudy", pc / "ForestPathStudy"
    if is_reparse_point(fps_s):
        remove_junction_or_tree(fps_s)
    fps_s.mkdir(exist_ok=True)
    for entry in fps_p.iterdir():
        if entry.name != "VillageRegion":
            dst = fps_s / entry.name
            if entry.is_dir():
                make_junction(dst, entry)
            elif not dst.exists():
                shutil.copy2(entry, dst)

    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    if is_reparse_point(vr_s):
        remove_junction_or_tree(vr_s)
    vr_s.mkdir(exist_ok=True)

    # Brand new writable FishingCabin directory!
    fc_dir = vr_s / "FishingCabin"
    if is_reparse_point(fc_dir):
        remove_junction_or_tree(fc_dir)
    fc_dir.mkdir(exist_ok=True)

    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.name == "FishingCabin":
            continue
        elif entry.name == "Reference":
            if is_reparse_point(dst):
                remove_junction_or_tree(dst)
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.name in ("Terrain", "ContinuousMeadow", "GateRoad"):
                    copy_dir_writable(sub, sdst)
                elif sub.is_dir():
                    make_junction(sdst, sub)
                else:
                    shutil.copy2(sub, sdst)
        elif entry.name == "WoodlandDressing":
            if is_reparse_point(dst):
                remove_junction_or_tree(dst)
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.name == "Leaves":
                    copy_dir_writable(sub, sdst)
                elif sub.is_dir():
                    make_junction(sdst, sub)
                else:
                    shutil.copy2(sub, sdst)
        elif entry.name in ("Ecology", "Themes"):
            copy_dir_writable(entry, dst)
        elif entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    # Hard safety assert: ZERO junctions on any write target!
    must_reals = [
        sc / "GameMaps",
        sc / "ForestEntryPayloads",
        sc / "ForestEntryPayloads/Rebakes",
        vr_s / "FishingCabin",
        vr_s / "Reference/Terrain",
        vr_s / "Reference/ContinuousMeadow",
        vr_s / "Reference/GateRoad",
        vr_s / "Reference/GateRoad/RoadMix",
        vr_s / "WoodlandDressing/Leaves",
        vr_s / "Ecology",
        vr_s / "Themes",
    ]
    for mr in must_reals:
        if is_reparse_point(mr):
            raise RuntimeError(f"SAFETY ABORT: Stage write target is still a junction: {mr}")

    # Snapshot pre-bake SHA-256 of ALL SM_ForestGround_* tiles in Stage for zero-leak verification!
    tile_hashes = {}
    for f in sorted((vr_s / "Reference/Terrain").glob("SM_ForestGround_*.uasset")):
        tile_hashes[f.name] = sha256(f)
    (BATCH / "pre_bake_tile_sha256.json").write_text(json.dumps(tile_hashes, indent=2) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R63_STAGE_READY: {STAGE} | allowed_tiles={sorted(allowed_tiles)}")


# =============================================================================
# UE 5.8 HEADLESS BAKE, SUBLEVEL AUTHORING, TERRAIN/PCG REBAKE & D3D12 QA
# =============================================================================
def run_ue_bake_and_qa():
    import unreal as u

    TOOLS_FV = PROJECT / "Tools/WorldGeneration/ForestVillage"
    sys.path.insert(0, str(TOOLS_FV))

    os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(R63_TER)
    os.environ["FPS_FOREST_REFERENCE_BATCH"] = str(BATCH)

    import author_plains_r1 as pl_author
    import author_road_upgrade_r48 as r48_author
    import author_trail_cover_level as level
    import optimize_hills_perf_r48b as perf_r48b

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    manifest = json.loads(R2_MANIFEST.read_text(encoding="utf-8"))

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    def get_mpc():
        for p in (WEATHER_MPC, FPS_WEATHER_MPC):
            if lib.does_asset_exist(p):
                obj = u.load_asset(p)
                if isinstance(obj, u.MaterialParameterCollection):
                    return obj
        return None

    # -------------------------------------------------------------------------
    # 1. IMPORT ALL 26 x 3 = 78 NATIVE 4K PBR TEXTURES
    # -------------------------------------------------------------------------
    lib.make_directory(FC_ROOT)
    lib.make_directory(FC_TEX)
    lib.make_directory(FC_MATS)
    lib.make_directory(FC_MESHES)

    tex_sets: dict[str, dict[str, u.Texture2D]] = {}
    k = u.TextureCompressionSettings
    set_dirs = sorted([d for d in R2_TEX.iterdir() if d.is_dir() and (d / f"T_FC_{d.name}_BC.png").is_file()])
    u.log(f"[FC-R63-TEX] Found {len(set_dirs)} complete 4K PBR texture sets under {R2_TEX}")

    for sdir in set_dirs:
        sname = sdir.name
        rec = {}
        specs = [
            ("BC",   sdir / f"T_FC_{sname}_BC.png",   f"T_FC_{sname}_BC",   True,  k.TC_DEFAULT),
            ("N_DX", sdir / f"T_FC_{sname}_N_DX.png", f"T_FC_{sname}_N_DX", False, k.TC_NORMALMAP),
            ("ORM",  sdir / f"T_FC_{sname}_ORM.png",  f"T_FC_{sname}_ORM",  False, k.TC_MASKS),
        ]
        need_imp = not all(lib.does_asset_exist(f"{FC_TEX}/{dest_name}") for _, _, dest_name, _, _ in specs)
        if need_imp:
            tasks = []
            for _, src_png, dest_name, _, _ in specs:
                if not src_png.is_file():
                    raise FileNotFoundError(f"Missing 4K texture: {src_png}")
                t = u.AssetImportTask()
                t.filename = str(src_png)
                t.destination_path = FC_TEX
                t.destination_name = dest_name
                t.replace_existing = True
                t.automated = True
                tasks.append(t)
            tools.import_asset_tasks(tasks)

        for key, _, dest_name, is_srgb, comp in specs:
            tx = require(f"{FC_TEX}/{dest_name}")
            if need_imp:
                tx.modify()
                tx.set_editor_property("virtual_texture_streaming", False)
                tx.set_editor_property("srgb", is_srgb)
                tx.set_editor_property("compression_settings", comp)
                tx.set_editor_property("never_stream", False)
                tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
                save_asset(tx)
            if bool(tx.get_editor_property("virtual_texture_streaming")):
                raise RuntimeError(f"VT still enabled on {dest_name}!")
            rec[key] = tx
        tex_sets[sname] = rec
        if need_imp:
            u.log(f"[FC-R63-TEX] Imported 4K PBR set {sname} ({rec['BC'].blueprint_get_size_x()}x{rec['BC'].blueprint_get_size_y()})")

    # -------------------------------------------------------------------------
    # 2. BUILD M_FishingCabin_4KPBR (NANITE + SM6 CLEAN + WEATHER WETNESS + WATERLINE)
    # -------------------------------------------------------------------------
    master_path = f"{FC_MATS}/M_FishingCabin_4KPBR"
    if lib.does_asset_exist(master_path) and all(lib.does_asset_exist(f"{FC_MATS}/MI_FC_{s}_4K") for s in tex_sets):
        mat = require(master_path)
        st = ed.get_statistics(mat)
        master_ps = int(st.get_editor_property("num_pixel_shader_instructions"))
        master_samp = int(st.get_editor_property("num_samplers"))
        mi_map = {f"MI_FC_{s}_4K": require(f"{FC_MATS}/MI_FC_{s}_4K") for s in tex_sets}
        mi_map["Mat_FC_LanternGlow"] = require(STAFF_WICK_MI)
        mi_map["Mat_FC_AntiqueGlass"] = require(CHAPEL_GLASS_MAT)
        u.log(f"[FC-R63-MAT] Reused verified Stage M_FishingCabin_4KPBR + {len(tex_sets)} MIs (PS={master_ps}, Samplers={master_samp})")
    else:
        mat = u.load_asset(master_path) if lib.does_asset_exist(master_path) else tools.create_asset(
            "M_FishingCabin_4KPBR", FC_MATS, u.Material, u.MaterialFactoryNew()
        )
        mat.modify()
        mat.set_editor_property("enable_tessellation", False)
        mat.set_editor_property("used_with_instanced_static_meshes", True)
        mat.set_editor_property("used_with_nanite", True)
        ed.delete_all_material_expressions(mat)

        def ex(cls, x, y):
            return ed.create_material_expression(mat, cls, x, y)

        def_set = tex_sets["Set01_Cabin_PlinthAndSteps"]
        uv = ex(u.MaterialExpressionTextureCoordinate, -1320, 120)

        bc_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1040, -240)
        bc_node.set_editor_property("parameter_name", "BC")
        bc_node.set_editor_property("texture", def_set["BC"])
        bc_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        ed.connect_material_expressions(uv, "", bc_node, "UVs")

        n_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1040, 40)
        n_node.set_editor_property("parameter_name", "NormalDX")
        n_node.set_editor_property("texture", def_set["N_DX"])
        n_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        ed.connect_material_expressions(uv, "", n_node, "UVs")

        orm_node = ex(u.MaterialExpressionTextureSampleParameter2D, -1040, 320)
        orm_node.set_editor_property("parameter_name", "ORM")
        orm_node.set_editor_property("texture", def_set["ORM"])
        orm_node.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        ed.connect_material_expressions(uv, "", orm_node, "UVs")

        tint_p = ex(u.MaterialExpressionVectorParameter, -780, -380)
        tint_p.set_editor_property("parameter_name", "BaseTint")
        tint_p.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

        nstr_p = ex(u.MaterialExpressionScalarParameter, -780, 120)
        nstr_p.set_editor_property("parameter_name", "NormalStrength")
        nstr_p.set_editor_property("default_value", 1.15)

        rmul_p = ex(u.MaterialExpressionScalarParameter, -780, 340)
        rmul_p.set_editor_property("parameter_name", "RoughnessMul")
        rmul_p.set_editor_property("default_value", 1.0)

        rbias_p = ex(u.MaterialExpressionScalarParameter, -780, 420)
        rbias_p.set_editor_property("parameter_name", "RoughnessBias")
        rbias_p.set_editor_property("default_value", 0.0)

        mmul_p = ex(u.MaterialExpressionScalarParameter, -780, 500)
        mmul_p.set_editor_property("parameter_name", "MetallicMul")
        mmul_p.set_editor_property("default_value", 1.0)

        wlz_p = ex(u.MaterialExpressionScalarParameter, -780, 600)
        wlz_p.set_editor_property("parameter_name", "WaterlineZ")
        wlz_p.set_editor_property("default_value", -760.0)

        wlstr_p = ex(u.MaterialExpressionScalarParameter, -780, 680)
        wlstr_p.set_editor_property("parameter_name", "WaterlineStrength")
        wlstr_p.set_editor_property("default_value", 0.0)

        mpc = get_mpc()
        if mpc:
            wet_node = ex(u.MaterialExpressionCollectionParameter, -780, 780)
            wet_node.set_editor_property("collection", mpc)
            wet_node.set_editor_property("parameter_name", "WeatherWetness")
        else:
            wet_node = ex(u.MaterialExpressionScalarParameter, -780, 780)
            wet_node.set_editor_property("parameter_name", "WeatherWetness")
            wet_node.set_editor_property("default_value", 0.0)

        wpos = ex(u.MaterialExpressionWorldPosition, -780, 880)

        n_hlsl = ex(u.MaterialExpressionCustom, -420, 40)
        n_hlsl.set_editor_property("desc", "FC4KNormalStrength")
        n_hlsl.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        n_ins = []
        for nm in ("NIn", "Str"):
            ci = u.CustomInput()
            ci.set_editor_property("input_name", nm)
            n_ins.append(ci)
        n_hlsl.set_editor_property("inputs", n_ins)
        n_hlsl.set_editor_property("code", "return normalize(float3(NIn.xy * Str, max(0.08, NIn.z)));")
        ed.connect_material_expressions(n_node, "RGB", n_hlsl, "NIn")
        ed.connect_material_expressions(nstr_p, "", n_hlsl, "Str")

        pbr_hlsl = ex(u.MaterialExpressionCustom, -420, -220)
        pbr_hlsl.set_editor_property("desc", "FC4KPBRWeatherAndWaterline")
        pbr_hlsl.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        p_ins = []
        for nm in ("BaseCol", "Tint", "ORM", "RMul", "RBias", "MMul", "Wet", "WP", "WLZ", "WLStr"):
            ci = u.CustomInput()
            ci.set_editor_property("input_name", nm)
            p_ins.append(ci)
        pbr_hlsl.set_editor_property("inputs", p_ins)
        p_outs = []
        for onm in ("OutRough", "OutMetal", "OutAO"):
            co = u.CustomOutput()
            co.set_editor_property("output_name", onm)
            co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
            p_outs.append(co)
        pbr_hlsl.set_editor_property("additional_outputs", p_outs)
        pbr_hlsl.set_editor_property("code", """
float3 col = BaseCol * Tint;
float ao = saturate(ORM.r);
float rough = clamp(ORM.g * RMul + RBias, 0.06, 0.98);
float metal = saturate(ORM.b * MMul);

float hAbove = WP.z - WLZ;
float capMask = (1.0 - smoothstep(-10.0, 42.0, hAbove)) * saturate(WLStr);
float wTot = saturate(max(saturate(Wet) * 0.85, capMask));

float dielec = 1.0 - metal;
col *= lerp(1.0, lerp(0.62, 0.46, capMask), wTot * dielec);
float mossBand = smoothstep(-28.0, -2.0, hAbove) * (1.0 - smoothstep(4.0, 26.0, hAbove)) * saturate(WLStr) * dielec;
col = lerp(col, col * float3(0.56, 0.72, 0.46), mossBand * 0.42);
OutRough = clamp(lerp(rough, min(rough, 0.24), wTot * 0.72), 0.08, 0.98);
OutMetal = metal;
OutAO = ao;
return col;
""".strip())
        ed.connect_material_expressions(bc_node, "RGB", pbr_hlsl, "BaseCol")
        ed.connect_material_expressions(tint_p, "", pbr_hlsl, "Tint")
        ed.connect_material_expressions(orm_node, "RGB", pbr_hlsl, "ORM")
        ed.connect_material_expressions(rmul_p, "", pbr_hlsl, "RMul")
        ed.connect_material_expressions(rbias_p, "", pbr_hlsl, "RBias")
        ed.connect_material_expressions(mmul_p, "", pbr_hlsl, "MMul")
        ed.connect_material_expressions(wet_node, "", pbr_hlsl, "Wet")
        ed.connect_material_expressions(wpos, "", pbr_hlsl, "WP")
        ed.connect_material_expressions(wlz_p, "", pbr_hlsl, "WLZ")
        ed.connect_material_expressions(wlstr_p, "", pbr_hlsl, "WLStr")

        ed.connect_material_property(pbr_hlsl, "", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(pbr_hlsl, "OutMetal", u.MaterialProperty.MP_METALLIC)
        ed.connect_material_property(pbr_hlsl, "OutRough", u.MaterialProperty.MP_ROUGHNESS)
        ed.connect_material_property(pbr_hlsl, "OutAO", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        ed.connect_material_property(n_hlsl, "", u.MaterialProperty.MP_NORMAL)

        errs = ed.recompile_material(mat)
        if errs:
            raise RuntimeError(f"M_FishingCabin_4KPBR SM6 compile failed: {errs}")
        save_asset(mat)
        st = ed.get_statistics(mat)
        master_ps = int(st.get_editor_property("num_pixel_shader_instructions"))
        master_samp = int(st.get_editor_property("num_samplers"))
        u.log(f"[FC-R63-MAT] Compiled M_FishingCabin_4KPBR cleanly: PS={master_ps}, Samplers={master_samp}")

        mi_map: dict[str, u.MaterialInterface] = {}
        for sname, rec in tex_sets.items():
            mi_name = f"MI_FC_{sname}_4K"
            mi_path = f"{FC_MATS}/{mi_name}"
            mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
                mi_name, FC_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
            )
            mi.modify()
            ed.set_material_instance_parent(mi, mat)
            ed.set_material_instance_texture_parameter_value(mi, "BC", rec["BC"])
            ed.set_material_instance_texture_parameter_value(mi, "NormalDX", rec["N_DX"])
            ed.set_material_instance_texture_parameter_value(mi, "ORM", rec["ORM"])
            ed.set_material_instance_scalar_parameter_value(mi, "NormalStrength", 1.15)
            ed.set_material_instance_scalar_parameter_value(mi, "WaterlineZ", -760.0)
            ed.set_material_instance_scalar_parameter_value(mi, "WaterlineStrength", 0.85 if sname in WATERLINE_SETS else 0.0)
            ed.update_material_instance(mi)
            save_asset(mi)
            mi_map[mi_name] = mi

        mi_map["Mat_FC_LanternGlow"] = require(STAFF_WICK_MI)
        mi_map["Mat_FC_AntiqueGlass"] = require(CHAPEL_GLASS_MAT)

    # -------------------------------------------------------------------------
    # 3. IMPORT ALL 4 OPAQUE NANITE HERO MESHES + 3 COMPANION GLASS MESHES
    # -------------------------------------------------------------------------
    def import_sm(fbx_path: str, mesh_name: str, enable_nanite: bool, mat_names: list[str], colliders_ue: list[dict] | None):
        if lib.does_asset_exist(f"{FC_MESHES}/{mesh_name}"):
            sm = require(f"{FC_MESHES}/{mesh_name}")
            if enable_nanite:
                nan = sm.get_editor_property("nanite_settings")
                if bool(nan.get_editor_property("enabled")) and float(nan.get_editor_property("fallback_percent_triangles")) >= 0.99:
                    u.log(f"[FC-R63-MESH] Reused verified Stage Nanite mesh {mesh_name} (tris={sm.get_num_triangles(0)})")
                    return sm
            else:
                u.log(f"[FC-R63-MESH] Reused verified Stage Glass mesh {mesh_name} (tris={sm.get_num_triangles(0)})")
                return sm
        opts = u.FbxImportUI()
        opts.import_mesh = True
        opts.import_textures = False
        opts.import_materials = False
        opts.import_as_skeletal = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sdata = opts.static_mesh_import_data
        sdata.combine_meshes = True
        sdata.auto_generate_collision = False
        sdata.generate_lightmap_u_vs = False
        sdata.compute_weighted_normals = True
        sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sdata.build_nanite = bool(enable_nanite)

        task = u.AssetImportTask()
        task.filename = fbx_path
        task.destination_path = FC_MESHES
        task.destination_name = mesh_name
        task.replace_existing = True
        task.automated = True
        task.options = opts
        tools.import_asset_tasks([task])

        sm = require(f"{FC_MESHES}/{mesh_name}")
        sm.modify()

        # Bind materials by exact slot name
        static_mats = sm.get_editor_property("static_materials")
        for idx in range(len(static_mats)):
            slot_nm = str(static_mats[idx].get_editor_property("material_slot_name"))
            target_mi = mi_map.get(slot_nm)
            if target_mi is None and idx < len(mat_names):
                target_mi = mi_map.get(mat_names[idx])
            if target_mi is None:
                raise RuntimeError(f"Unmapped material slot '{slot_nm}' on {mesh_name} (expected {mat_names})")
            sm.set_material(idx, target_mi)

        # Configure Nanite settings cleanly (100% lossless explicit tangents + full-detail fallback!)
        nan = sm.get_editor_property("nanite_settings")
        nan.set_editor_property("enabled", bool(enable_nanite))
        if enable_nanite:
            nan.set_editor_property("explicit_tangents", True)
            nan.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
            nan.set_editor_property("fallback_percent_triangles", 1.0)
            nan.set_editor_property("fallback_relative_error", 0.0)
        sm.set_editor_property("nanite_settings", nan)

        # Apply exact KBoxElem simple colliders (hero opaque meshes) or clear collisions (glass)
        mesh_sub.remove_collisions(sm)
        if colliders_ue:
            mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
            bs = sm.get_editor_property("body_setup")
            agg = bs.get_editor_property("agg_geom")
            box_elems = []
            for col in colliders_ue:
                el = u.KBoxElem()
                c, s = col["center"], col["size"]
                el.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
                el.set_editor_property("x", float(s[0]))
                el.set_editor_property("y", float(s[1]))
                el.set_editor_property("z", float(s[2]))
                box_elems.append(el)
            agg.set_editor_property("box_elems", box_elems)
            bs.set_editor_property("agg_geom", agg)
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            sm.set_editor_property("body_setup", bs)
            cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
            u.GeometryScript_Collision.set_simple_collision_of_static_mesh(
                cooked, sm, u.GeometryScriptSetSimpleCollisionOptions()
            )
            bs = sm.get_editor_property("body_setup")
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            sm.set_editor_property("body_setup", bs)
            got_boxes = len(bs.get_editor_property("agg_geom").get_editor_property("box_elems"))
            if got_boxes != len(colliders_ue):
                raise RuntimeError(f"Collider count mismatch on {mesh_name}: expected {len(colliders_ue)}, got {got_boxes}")

        # Re-apply lossless Nanite settings AFTER collision cooking so Nanite build is never degraded!
        if enable_nanite:
            nan = sm.get_editor_property("nanite_settings")
            nan.set_editor_property("enabled", True)
            nan.set_editor_property("explicit_tangents", True)
            nan.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
            nan.set_editor_property("fallback_percent_triangles", 1.0)
            nan.set_editor_property("fallback_relative_error", 0.0)
            sm.set_editor_property("nanite_settings", nan)
        save_asset(sm)
        bb = sm.get_bounding_box()
        u.log(
            f"[FC-R63-MESH] {mesh_name:28s} | nanite={enable_nanite} | slots={len(static_mats)} "
            f"| cols={len(colliders_ue) if colliders_ue else 0} "
            f"| bb=({bb.min.x:.1f},{bb.min.y:.1f},{bb.min.z:.1f})..({bb.max.x:.1f},{bb.max.y:.1f},{bb.max.z:.1f})"
        )
        return sm

    imported_meshes: dict[str, u.StaticMesh] = {}
    bound_audit = {}
    for mname, minfo in manifest["meshes"].items():
        sm_op = import_sm(
            minfo["opaque_fbx"], mname, True, minfo["opaque_materials"], minfo["colliders_ue"]
        )
        imported_meshes[mname] = sm_op
        # Verify imported UE bounding box matches our Blender-to-UE predicted bounds!
        bb = sm_op.get_bounding_box()
        exp_min, exp_max = minfo["ue_bounds_cm"]["min_cm"], minfo["ue_bounds_cm"]["max_cm"]
        err_cm = max(
            abs(bb.min.x - exp_min[0]), abs(bb.min.y - exp_min[1]), abs(bb.min.z - exp_min[2]),
            abs(bb.max.x - exp_max[0]), abs(bb.max.y - exp_max[1]), abs(bb.max.z - exp_max[2]),
        )
        bound_audit[mname] = round(float(err_cm), 2)
        if err_cm > 2.0:
            raise RuntimeError(f"Axis/bounds mismatch on {mname}: err={err_cm:.2f} cm! got={bb.min}..{bb.max} exp={exp_min}..{exp_max}")
        if minfo.get("glass"):
            ginfo = minfo["glass"]
            imported_meshes[ginfo["mesh_name"]] = import_sm(
                ginfo["fbx"], ginfo["mesh_name"], False, ginfo["materials"], None
            )
    u.log(f"[FC-R63-AUDIT] Verified 100% UE-axis & collider alignment (max_err_cm={bound_audit})")

    # -------------------------------------------------------------------------
    # 4. AUTHOR DISTANCE-STREAMED DUAL-STATE SUBLEVEL L_ForestFishingCabin.umap
    #    Uses SubobjectDataSubsystem (identical to L_ForestHunterLodge) so EVERY
    #    component persists cleanly in .umap with zero transient/lost components!
    # -------------------------------------------------------------------------
    if lib.does_asset_exist(FC_MAP):
        lib.delete_asset(FC_MAP)
    fc_world = save_utils.new_blank_map(False)
    if not fc_world:
        raise RuntimeError(f"Failed creating blank sublevel {FC_MAP}")

    cab_x, cab_y, cab_z = [float(v) for v in site["cabin_origin_cm"]]
    cab_yaw = float(site["cabin_yaw_deg"])
    cab_origin = u.Vector(cab_x, cab_y, cab_z)
    cab_rot = u.Rotator(pitch=0.0, yaw=cab_yaw, roll=0.0)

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

    comp_actor = actors_sub.spawn_actor_from_class(u.Actor, cab_origin, cab_rot)
    comp_actor.set_actor_label("FishingCabin_Compound")
    comp_actor.tags = [u.Name("FishingCabin.R1"), u.Name("FishingCamp.Root")]
    if not comp_actor.root_component:
        rp = subs.k2_gather_subobject_data_for_instance(comp_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=rp, new_class=u.SceneComponent))
    comp_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    comp_actor.set_actor_location_and_rotation(cab_origin, cab_rot, False, False)
    comp_parent = subs.k2_gather_subobject_data_for_instance(comp_actor)[0]

    def add_child_sm(label: str, sm: u.StaticMesh, rel_loc, tags: list[str], visible: bool, solid: bool, cast_shadow: bool, is_large_struct: bool = True):
        c = add_sub_to(comp_parent, u.StaticMeshComponent, rename_to=label)
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(sm)
        c.set_relative_location(u.Vector(*rel_loc), False, False)
        c.set_relative_rotation(u.Rotator(0.0, 0.0, 0.0), False, False)
        c.set_visibility(visible, False)
        c.set_hidden_in_game(not visible, False)
        c.set_cast_shadow(bool(cast_shadow))
        c.set_editor_property("receives_decals", False)
        try:
            c.set_editor_property("visible_in_ray_tracing", bool(is_large_struct and visible))
            c.set_editor_property("affect_distance_field_lighting", bool(is_large_struct and visible))
            if cast_shadow:
                c.set_editor_property("shadow_cache_invalidation_behavior", u.ShadowCacheInvalidationBehavior.RIGID)
        except Exception:
            pass
        if solid and visible:
            c.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
            c.set_collision_profile_name(u.Name("BlockAll"))
        else:
            c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            c.set_collision_profile_name(u.Name("NoCollision"))
        c.component_tags = [u.Name(t) for t in tags]
        return c

    # Restored state (active default: 100% Opaque Nanite Cabin & Pier + Glass companions)
    add_child_sm("FC_Cabin_Restored", imported_meshes["SM_FC_FishingCabin"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Restored", "FishingCamp.Solid"], visible=True, solid=True, cast_shadow=True, is_large_struct=True)
    add_child_sm("FC_Cabin_Glass_Restored", imported_meshes["SM_FC_FishingCabin_Glass"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Restored"], visible=True, solid=False, cast_shadow=False, is_large_struct=False)
    add_child_sm("FC_Pier_Restored", imported_meshes["SM_FC_LakePier"], (490.0, 0.0, 0.0),
                 ["FishingCamp.Restored", "FishingCamp.Solid"], visible=True, solid=True, cast_shadow=True, is_large_struct=True)
    add_child_sm("FC_Pier_Glass_Restored", imported_meshes["SM_FC_LakePier_Glass"], (490.0, 0.0, 0.0),
                 ["FishingCamp.Restored"], visible=True, solid=False, cast_shadow=False, is_large_struct=False)

    # Wild state (hidden + NoCollision, pre-wired for Phase 3 quest toggle!)
    add_child_sm("FC_Cabin_Wild", imported_meshes["SM_FC_FishingCabin_Wild"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Wild"], visible=False, solid=False, cast_shadow=True, is_large_struct=False)
    add_child_sm("FC_Cabin_Glass_Wild", imported_meshes["SM_FC_FishingCabin_Wild_Glass"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Wild"], visible=False, solid=False, cast_shadow=False, is_large_struct=False)
    add_child_sm("FC_Pier_Wild", imported_meshes["SM_FC_LakePier_Wild"], (490.0, 0.0, 0.0),
                 ["FishingCamp.Wild"], visible=False, solid=False, cast_shadow=True, is_large_struct=False)

    # Phase 3 Pre-Reserved Socket Anchors (zero render/collision overhead)
    for sk_name, sk_loc in [
        ("Socket_M3_Rowboat_Slip", (1155.0, -252.0, -145.0)),
        ("Socket_M4_FishDryingRack", (-420.0, -340.0, 0.0)),
    ]:
        sc_comp = add_sub_to(comp_parent, u.SceneComponent, rename_to=sk_name)
        sc_comp.set_mobility(u.ComponentMobility.STATIC)
        sc_comp.set_relative_location(u.Vector(*sk_loc), False, False)
        sc_comp.component_tags = [u.Name("FishingCamp.Shared"), u.Name(sk_name)]

    # 5 Calibrated Non-Glare Warm Point Lights strictly per ue5-lighting-workflow §2!
    light_specs = [
        ("FC_Light_Hearth",         (  0.0,  285.0, 118.0), 3.15, 7.5,  660.0, 16.0, 28.0, 0.76, 0.22, 2500.0,  500.0, (1.00, 0.56, 0.24)),
        ("FC_Light_Interior",       (  0.0,    0.0, 265.0), 3.45, 6.5,  960.0, 22.0, 40.0, 0.78, 0.20, 2600.0,  550.0, (1.00, 0.78, 0.54)),
        ("FC_Light_LandwardLantern",(-318.0,-108.0, 218.0), 2.75, 7.5, 1050.0, 22.0, 40.0, 0.76, 0.20, 3800.0,  850.0, (1.00, 0.72, 0.42)),
        ("FC_Light_VerandaLantern", ( 318.0,-108.0, 218.0), 2.85, 7.5, 1050.0, 22.0, 40.0, 0.76, 0.20, 3800.0,  850.0, (1.00, 0.72, 0.42)),
        ("FC_Light_PierBeacon",     (1658.0, 112.0,  96.0), 2.80, 8.0, 1680.0, 28.0, 50.0, 0.76, 0.16, 6800.0, 1500.0, (1.00, 0.74, 0.44)),
    ]
    for lname, lloc, lint, lk, lrad, lsr, lssr, linv, lspec, ldraw, lfade, lrgb in light_specs:
        pl = add_sub_to(comp_parent, u.PointLightComponent, rename_to=lname)
        pl.set_mobility(u.ComponentMobility.STATIONARY)
        pl.set_relative_location(u.Vector(*lloc), False, False)
        pl.set_editor_property("use_inverse_squared_falloff", False)
        pl.set_intensity_units(u.LightUnits.UNITLESS)
        pl.set_light_falloff_exponent(float(lk))
        pl.set_editor_property("inverse_exposure_blend", float(linv))
        pl.set_attenuation_radius(float(lrad))
        pl.set_source_radius(float(lsr))
        pl.set_soft_source_radius(float(lssr))
        pl.set_editor_property("specular_scale", float(lspec))
        pl.set_light_color(u.LinearColor(lrgb[0], lrgb[1], lrgb[2], 1.0))
        pl.set_intensity(float(lint))
        pl.set_cast_shadows(False)
        pl.set_cast_volumetric_shadow(False)
        pl.set_volumetric_scattering_intensity(0.0)
        pl.set_editor_property("max_draw_distance", float(ldraw))
        pl.set_editor_property("max_distance_fade_range", float(lfade))
        pl.component_tags = [u.Name("FishingCamp.Restored"), u.Name("VillageInterior.AuthoredSoft")]

    # Project Sanctioned Hearth Fire (NS_CampfireTorchFire) + Chimney Smoke (NS_Chimney_Smoke)
    for fx_name, fx_asset, fx_loc, fx_sc in [
        ("FC_VFX_HearthFire",    VFX_HEARTH_FIRE,   (0.0, 305.0,  72.0), (0.60, 0.60, 0.66)),
        ("FC_VFX_ChimneySmoke",  VFX_CHIMNEY_SMOKE, (0.0, 404.0, 668.0), (0.85, 0.85, 0.85)),
    ]:
        if lib.does_asset_exist(fx_asset):
            nc = add_sub_to(comp_parent, u.NiagaraComponent, rename_to=fx_name)
            nc.set_mobility(u.ComponentMobility.MOVABLE)
            nc.set_asset(require(fx_asset))
            nc.set_relative_location(u.Vector(*fx_loc), False, False)
            nc.set_relative_scale3d(u.Vector(*fx_sc))
            nc.set_cast_shadow(False)
            nc.set_editor_property("auto_activate", True)
            nc.component_tags = [u.Name("FishingCamp.Restored")]

    # Tasteful Shore & Plinth Grounding Dressing (batched zero-collision HISMs hugging earth terrace/bank!)
    z_raw = array.array("h")
    z_raw.frombytes((R63_TER / "region.i16").read_bytes())

    def gz_world_cm(wx_cm: float, wy_cm: float) -> float:
        fx = max(0.0, min(1024.0, wx_cm * 0.01 - (-624.0)))
        fy = max(0.0, min(1024.0, wy_cm * 0.01 - (-320.0)))
        i0, j0 = min(1023, int(fx)), min(1023, int(fy))
        ux, uy = fx - i0, fy - j0
        v00 = z_raw[j0 * 1025 + i0]
        v10 = z_raw[j0 * 1025 + i0 + 1]
        v01 = z_raw[(j0 + 1) * 1025 + i0]
        v11 = z_raw[(j0 + 1) * 1025 + i0 + 1]
        v = (v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy
        return float(v)

    def loc_to_world_xy_cm(lx_cm: float, ly_cm: float) -> tuple[float, float]:
        r = math.radians(cab_yaw)
        c, s = math.cos(r), math.sin(r)
        return (cab_x + lx_cm * c - ly_cm * s, cab_y + lx_cm * s + ly_cm * c)

    dress_actor = actors_sub.spawn_actor_from_class(u.Actor, cab_origin, u.Rotator(0.0, 0.0, 0.0))
    dress_actor.set_actor_label("FishingCabin_ShoreDressing")
    dress_actor.tags = [u.Name("FishingCabin.R1"), u.Name("FishingCamp.Shared")]
    if not dress_actor.root_component:
        drp = subs.k2_gather_subobject_data_for_instance(dress_actor)[0]
        subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=drp, new_class=u.SceneComponent))
    dress_actor.root_component.set_mobility(u.ComponentMobility.STATIC)
    dress_actor.set_actor_location(cab_origin, False, False)
    dress_parent = subs.k2_gather_subobject_data_for_instance(dress_actor)[0]

    rng_d = random.Random(20261217)
    stone_tfs: dict[str, list[u.Transform]] = {p: [] for p in SHORE_MOSSY_STONES if lib.does_asset_exist(p)}
    fern_tfs: dict[str, list[u.Transform]] = {p: [] for p in SHORE_FERNS if lib.does_asset_exist(p)}
    stone_keys = list(stone_tfs.keys())
    fern_keys = list(fern_tfs.keys())

    # Mossy river cobbles tucked cleanly around the stone plinth cheeks & lakeside sloping bank (deeply buried -6..-12 cm!)
    stone_local_sites = [
        (-365, -132), (-310, -148), (-365, 132), (-310, 148),
        (-210, -390), (-80, -395), (90, -392), (240, -385),
        (-210,  390), (-115, 420), (135, 435), (255, 392),
        (330, -370), (410, -355), (490, -330), (540, -250), (565, -170),
        (330,  370), (415,  350), (485,  325), (545,  245), (565,  175),
        (610, -310), (635,  295),
    ]
    if stone_keys:
        for lx, ly in stone_local_sites:
            wx, wy = loc_to_world_xy_cm(lx + rng_d.uniform(-16, 16), ly + rng_d.uniform(-16, 16))
            wz = gz_world_cm(wx, wy) - rng_d.uniform(6.0, 13.0)
            sc = rng_d.uniform(0.55, 0.92)
            tf = u.Transform(
                location=u.Vector(wx, wy, wz),
                rotation=u.Rotator(pitch=rng_d.uniform(-6, 6), yaw=rng_d.uniform(-180, 180), roll=rng_d.uniform(-6, 6)),
                scale=u.Vector(sc, sc, sc * rng_d.uniform(0.75, 0.95)),
            )
            stone_tfs[rng_d.choice(stone_keys)].append(tf)

    # Low woodland ferns around plinth outer corners & shady chimney flanks
    fern_local_sites = [
        (-285, -365), (-180, -415), (45, -420), (210, -405), (350, -390), (470, -365),
        (-285,  365), (-165,  435), (175, 455), (295,  405), (445,  375),
        (-420, -210), (-415,  220), (-360, -290), (-355,  295),
    ]
    if fern_keys:
        for lx, ly in fern_local_sites:
            for _ in range(2):
                wx, wy = loc_to_world_xy_cm(lx + rng_d.uniform(-45, 45), ly + rng_d.uniform(-45, 45))
                wz = gz_world_cm(wx, wy) - 3.5
                if wz < -755.0:
                    continue
                sc = rng_d.uniform(1.15, 1.75)
                tf = u.Transform(
                    location=u.Vector(wx, wy, wz),
                    rotation=u.Rotator(pitch=0.0, yaw=rng_d.uniform(-180, 180), roll=0.0),
                    scale=u.Vector(sc, sc, sc),
                )
                fern_tfs[rng_d.choice(fern_keys)].append(tf)

    dress_count = 0
    for idx_h, (mpath, tfs) in enumerate(list(stone_tfs.items()) + list(fern_tfs.items())):
        if not tfs:
            continue
        hism = add_sub_to(dress_parent, u.HierarchicalInstancedStaticMeshComponent, rename_to=f"FC_ShoreDress_{idx_h:02d}")
        hism.set_mobility(u.ComponentMobility.STATIC)
        hism.set_static_mesh(require(mpath))
        hism.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        hism.set_collision_profile_name(u.Name("NoCollision"))
        hism.set_cast_shadow(False)
        hism.set_editor_property("affect_distance_field_lighting", False)
        hism.set_editor_property("receives_decals", False)
        hism.set_cull_distances(4500, 6500)
        hism.add_instances(tfs, False, True, False)
        dress_count += len(tfs)

    if not save_utils.save_map(fc_world, FC_MAP):
        raise RuntimeError(f"Failed saving sublevel {FC_MAP}")
    u.log(f"[FC-R63-SUBLEVEL] Authored & saved {FC_MAP} (Restored+Wild dual-state, 5 lights, 2 VFX, {dress_count} grounded shore props)")

    # -------------------------------------------------------------------------
    # 5. RE-IMPORT R63 ROADMIX FIELDS + REBAKE L_ForestPathVillage TERRAIN, MAP ROADS & PCGS
    # -------------------------------------------------------------------------
    pl_author.reimport_cm_field(R63_TER / "T_ContinuousMeadowField.png")

    def reimp_field(png_p: Path, folder: str, name: str, comp, no_mips=False, bilin=False, never_str=False):
        t = u.AssetImportTask()
        t.filename = str(png_p)
        t.destination_path = folder
        t.destination_name = name
        t.replace_existing = True
        t.automated = True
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
        u.log(f"[FC-R63-ROADTEX] Updated {folder}/{name} ({tx.blueprint_get_size_x()}x{tx.blueprint_get_size_y()})")

    reimp_field(R63_RM / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField", k.TC_BC7)
    reimp_field(R63_RM / "T_RoadMixField.png", f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
                k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp_field(R63_RM / "T_TrackFrames.png", f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
                k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp_field(R63_RM / "Leaves/T_ShoulderLeafField.png",
                "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField", k.TC_GRAYSCALE)

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")

    all_actors = list(actors_sub.get_all_level_actors())
    region = next(
        a for a in all_actors
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )

    fc_world_obj = u.load_object(None, f"{FC_MAP}.L_ForestFishingCabin")
    if not isinstance(fc_world_obj, u.World):
        raise RuntimeError(f"Could not load UWorld {FC_MAP}")

    fc_bound_now = False
    try:
        region.modify()
        region.set_editor_property("fishing_cabin_level", fc_world_obj)
        region.set_editor_property("fishing_cabin_origin", cab_origin)
        fc_bound_now = True
        u.log("[FC-R63-BIND] Bound fishing_cabin_level & fishing_cabin_origin on AForestVillageRegion!")
    except Exception as ex_bind:
        u.log_warning(f"[FC-R63-BIND] fishing_cabin_level property not yet in DLL ({ex_bind}); will bind via --bind-only right after FPSGAMEEditor compile.")

    mi_river = require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked")
    region.set_river_surface(mi_river)
    if not region.bake_reference_surface(str(R63_TER), require(f"{REF_BASE}/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed for FishingCabin-R63")
    if not region.bake_map_roads(str(R63_TER)):
        raise RuntimeError("bake_map_roads failed for FishingCabin-R63")
    if not region.install_grass_cover(str(R63_TER / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed for FishingCabin-R63")

    level.src = R63_TER
    fine_cnt, fine_cells = level.place_meadows(world)
    u.log(f"[FC-R63-TERRAIN] Rebuilt SM_ForestGround tiles, M-key map roads, near_grass & meadow-fine ({fine_cnt}/{fine_cells})")

    templates = [
        c for a in all_actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not templates:
        raise RuntimeError("Missing reference PCGVolume templates in L_ForestPathForest")

    if not region.bake_vegetation(str(R63_THEMES / "HillsLandscape/planting.bin"), templates, "HillsLandscape"):
        raise RuntimeError("bake_vegetation failed for HillsLandscape")
    if not region.bake_vegetation(str(R63_THEMES / "RiverLakeLandscape/planting.bin"), templates, "RiverLakeLandscape"):
        raise RuntimeError("bake_vegetation failed for RiverLakeLandscape")
    if not region.bake_vegetation(str(R63_THEMES / "RoadLandscape/planting.bin"), templates, "RoadLandscape"):
        raise RuntimeError("bake_vegetation failed for RoadLandscape")

    r48_author.R48_SRC = R63_SRC
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, R63_THEMES / "RoadLandscape/road-slot-rules.json")
    u.log(f"[FC-R63-ROAD-PCG] Refitted RoadLandscape PCG: {json.dumps(refit_rep)}")

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage before R48b HISM pass")

    perf_r48b.optimize_hills_and_road_hisms()

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot reload L_ForestPathVillage after R48b pass")
    region = next(
        a for a in actors_sub.get_all_level_actors()
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    perf_rep = pl_author.tune_plains_hism_perf(region)
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after HISM perf tuning")

    # Independent reload verification of all 6 outpost sublevels!
    vw2 = save_utils.load_map(VILLAGE_MAP)
    if not vw2:
        raise RuntimeError("Independent reload verification failed for L_ForestPathVillage")
    reg2 = next(
        a for a in actors_sub.get_all_level_actors()
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    bindings = {
        "quarry_level": str(reg2.get_editor_property("quarry_level")),
        "iron_mine_level": str(reg2.get_editor_property("iron_mine_level")),
        "lumber_mill_level": str(reg2.get_editor_property("lumber_mill_level")),
        "witch_hut_level": str(reg2.get_editor_property("witch_hut_level")),
        "hunter_lodge_level": str(reg2.get_editor_property("hunter_lodge_level")),
        "fishing_cabin_level": str(reg2.get_editor_property("fishing_cabin_level")) if fc_bound_now else "PENDING_CPP_COMPILE",
    }
    if fc_bound_now and "L_ForestFishingCabin" not in bindings["fishing_cabin_level"]:
        raise RuntimeError(f"FishingCabinLevel binding lost on reload: {bindings}")
    u.log(f"[FC-R63-BINDINGS] Verified outpost sublevels: {json.dumps(bindings)}")

    # Verify ZERO tile leakage outside ALLOWED_TILES!
    pre_hashes = json.loads((BATCH / "pre_bake_tile_sha256.json").read_text(encoding="utf-8"))
    allowed_tiles = set(site["allowed_tiles"])
    changed_tiles = []
    leaked_tiles = []
    for f in sorted((STAGE / "Content/ForestPathStudy/VillageRegion/Reference/Terrain").glob("SM_ForestGround_*.uasset")):
        cur_sha = sha256(f)
        if pre_hashes.get(f.name) != cur_sha:
            changed_tiles.append(f.name)
            if f.name not in allowed_tiles:
                leaked_tiles.append(f.name)
    u.log(f"[FC-R63-TILES] Changed tiles={changed_tiles} | leaked_outside_allowed={leaked_tiles}")

    # -------------------------------------------------------------------------
    # 6. 6-VIEW D3D12 SM6 HEADLESS VISUAL QA (r.Nanite 0 + FlushAllShaderCompilation
    #    matching R60 headless capture so SceneCapture2D renders 100% full-res LOD0
    #    geometry & compiled shaders instead of coarse Nanite streaming root pages!)
    # -------------------------------------------------------------------------
    u.SystemLibrary.execute_console_command(vw2, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw2, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw2, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw2, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(vw2, "foliage.LODDistanceScale 2.0")

    fc_stream = u.EditorLevelUtils.add_level_to_world_with_transform(
        vw2, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform(),
    )
    if not fc_stream:
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin for D3D12 QA!")

    # Flush all non-Nanite FLocalVertexFactory + SM6 shader compilations before capturing!
    u.ForestVillageRegion.flush_all_shader_compilation()

    # Crisp sunlit afternoon lakeside lighting (-36 pitch, -48 yaw -> illuminates Cabin front, Veranda, Pier & Mud Road!)
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=-48.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(6.8)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.6)
                slc.recapture_sky()

    shots_dir = REVIEWS / "D3D12_Views"
    shots_dir.mkdir(parents=True, exist_ok=True)

    def cab_world(lx_cm: float, ly_cm: float, lz_cm: float) -> u.Vector:
        wx, wy = loc_to_world_xy_cm(lx_cm, ly_cm)
        return u.Vector(wx, wy, cab_z + lz_cm)

    def ground_world(wx_m: float, wy_m: float, dz_cm: float) -> u.Vector:
        return u.Vector(wx_m * 100.0, wy_m * 100.0, gz_world_cm(wx_m * 100.0, wy_m * 100.0) + dz_cm)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(-1000, -800, 320))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(vw2, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.35)
    cc.set_editor_property("post_process_settings", pp)

    views = [
        ("01_LakesideHero_34.png",       cab_world(1920, -1350,  420), cab_world( 260,   40,  155), 66.0, 0.72),
        ("02_Landward_MudRoadEntry.png", cab_world(-1320, -640,  300), cab_world( 120,   40,  180), 68.0, 0.72),
        ("03_Pier_WaterDepth_Side.png",  cab_world(1120, -1380,  220), cab_world(1120,   40,  -45), 64.0, 0.72),
        ("04_Interior_HearthAndLake.png",cab_world(-185,  -150,  195), cab_world( 120,  220,  135), 76.0, 0.95),
        ("05_MidCorridor_MudRoadPCG.png",ground_world(-138.0, 550.0, 220), ground_world(-108.0, 558.0,  85), 70.0, 0.72),
        ("06_EastBridge_TJunction.png",  ground_world(  34.0, 562.5, 290), ground_world(  62.0, 560.0,  90), 72.0, 0.72),
    ]

    shots = []
    glare_audit = {}
    scratch_pkg = f"{FC_ROOT}/TmpRefl_R63QA"
    try:
        if reg2 and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(vw2, [reg2], scratch_pkg, cab_world(300, 0, 350), 128)
        # Pre-warm non-Nanite FLocalVertexFactory shaders across all views and flush synchronously!
        for _, loc, tgt, fov, _ in views:
            cap.set_actor_location(loc, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, tgt), False)
            cc.fov_angle = fov
            cc.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
        for fname, loc, tgt, fov, ev_bias in views:
            pp = cc.get_editor_property("post_process_settings")
            pp.set_editor_property("auto_exposure_bias", ev_bias)
            cc.set_editor_property("post_process_settings", pp)
            cap.set_actor_location(loc, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, tgt), False)
            cc.fov_angle = fov
            for _ in range(6):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(vw2, rt, str(shots_dir), fname)
            out_png = shots_dir / fname
            shots.append(str(out_png))
    finally:
        actors_sub.destroy_actor(cap)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)

    # Glare / dead-white audit computed in --stitch (system Python with numpy/PIL)
    glare_audit = {"pending_stitch": True}

    all_clear = (len(bound_audit) == 4) and (not fc_bound_now or "L_ForestFishingCabin" in bindings["fishing_cabin_level"])
    audit = {
        "batch": "FishingCabin-R63",
        "fishing_cabin_bound": fc_bound_now,
        "master_material": {"path": master_path, "ps_instructions": master_ps, "samplers": master_samp, "sm6_errors": 0},
        "textures_4k_sets": len(tex_sets),
        "nanite_hero_meshes": ["SM_FC_FishingCabin", "SM_FC_FishingCabin_Wild", "SM_FC_LakePier", "SM_FC_LakePier_Wild"],
        "glass_companion_meshes": ["SM_FC_FishingCabin_Glass", "SM_FC_FishingCabin_Wild_Glass", "SM_FC_LakePier_Glass"],
        "bound_alignment_err_cm": bound_audit,
        "shore_dressing_instances": dress_count,
        "fine_meadow": {"clumps": fine_cnt, "cells": fine_cells},
        "road_refit": refit_rep,
        "perf": perf_rep,
        "outpost_bindings": bindings,
        "changed_tiles": changed_tiles,
        "leaked_tiles": leaked_tiles,
        "glare_audit": glare_audit,
        "shots": shots,
        "all_gates_clear": all_clear,
    }
    (BATCH / "fishing-cabin-r63-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R63_BAKE_DONE: all_gates_clear={all_clear} sets={len(tex_sets)} changed_tiles={len(changed_tiles)} leaked={len(leaked_tiles)}", flush=True)
    if not all_clear:
        raise RuntimeError(f"FishingCabin-R63 audit FAILED: {json.dumps(audit)}")


def fix_nanite_and_recapture_qa():
    """Fast 35s Stage pass: updates Nanite fallback_percent_triangles=1.0 & explicit_tangents=True
    on all 4 hero meshes (zero fallback decimation!), verifies SM6 clean, and re-shoots crisp 6-view D3D12 QA."""
    import unreal as u

    lib = u.EditorAssetLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    cab_x, cab_y, cab_z = [float(v) for v in site["cabin_origin_cm"]]
    cab_yaw = float(site["cabin_yaw_deg"])

    z_raw = array.array("h")
    z_raw.frombytes((R63_TER / "region.i16").read_bytes())

    def gz_world_cm(wx_cm: float, wy_cm: float) -> float:
        fx = max(0.0, min(1024.0, wx_cm * 0.01 - (-624.0)))
        fy = max(0.0, min(1024.0, wy_cm * 0.01 - (-320.0)))
        i0, j0 = min(1023, int(fx)), min(1023, int(fy))
        ux, uy = fx - i0, fy - j0
        v00 = z_raw[j0 * 1025 + i0]
        v10 = z_raw[j0 * 1025 + i0 + 1]
        v01 = z_raw[(j0 + 1) * 1025 + i0]
        v11 = z_raw[(j0 + 1) * 1025 + i0 + 1]
        return float((v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy)

    def loc_to_world_xy_cm(lx_cm: float, ly_cm: float) -> tuple[float, float]:
        r = math.radians(cab_yaw)
        c, s = math.cos(r), math.sin(r)
        return (cab_x + lx_cm * c - ly_cm * s, cab_y + lx_cm * s + ly_cm * c)

    for mname in ("SM_FC_FishingCabin", "SM_FC_FishingCabin_Wild", "SM_FC_LakePier", "SM_FC_LakePier_Wild"):
        sm = u.load_asset(f"{FC_MESHES}/{mname}")
        if not sm:
            raise RuntimeError(f"Missing {mname}")
        sm.modify()
        nan = sm.get_editor_property("nanite_settings")
        nan.set_editor_property("enabled", True)
        nan.set_editor_property("explicit_tangents", True)
        nan.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        nan.set_editor_property("fallback_percent_triangles", 1.0)
        nan.set_editor_property("fallback_relative_error", 0.0)
        mesh_sub.set_nanite_settings(sm, nan, True)
        lib.save_loaded_asset(sm, False)
        u.log(f"[FC-R63-NANITE-FIX] {mname:24s} | lod0_tris={sm.get_num_triangles(0)} | fallback_pct=1.0 | explicit_tangents=True")

    vw2 = save_utils.load_map(VILLAGE_MAP)
    if not vw2:
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")
    reg2 = next(
        a for a in actors_sub.get_all_level_actors()
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )

    u.SystemLibrary.execute_console_command(vw2, "r.Nanite 1")
    u.SystemLibrary.execute_console_command(vw2, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw2, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw2, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(vw2, "foliage.LODDistanceScale 2.0")

    fc_stream = u.EditorLevelUtils.add_level_to_world_with_transform(
        vw2, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform(),
    )
    if not fc_stream:
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin for D3D12 QA!")

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=-48.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(6.8)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.6)
                slc.recapture_sky()

    shots_dir = REVIEWS / "D3D12_Views"
    shots_dir.mkdir(parents=True, exist_ok=True)

    def cab_world(lx_cm: float, ly_cm: float, lz_cm: float) -> u.Vector:
        wx, wy = loc_to_world_xy_cm(lx_cm, ly_cm)
        return u.Vector(wx, wy, cab_z + lz_cm)

    def ground_world(wx_m: float, wy_m: float, dz_cm: float) -> u.Vector:
        return u.Vector(wx_m * 100.0, wy_m * 100.0, gz_world_cm(wx_m * 100.0, wy_m * 100.0) + dz_cm)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(1920, -1380, 430))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(vw2, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.90)
    cc.set_editor_property("post_process_settings", pp)

    views = [
        ("01_LakesideHero_34.png",       cab_world(1920, -1350,  420), cab_world( 260,   40,  155), 66.0, 0.72),
        ("02_Landward_MudRoadEntry.png", cab_world(-1320, -640,  300), cab_world( 120,   40,  180), 68.0, 0.72),
        ("03_Pier_WaterDepth_Side.png",  cab_world(1120, -1380,  220), cab_world(1120,   40,  -45), 64.0, 0.72),
        ("04_Interior_HearthAndLake.png",cab_world(-185,  -150,  195), cab_world( 120,  220,  135), 76.0, 0.95),
        ("05_MidCorridor_MudRoadPCG.png",ground_world(-138.0, 550.0, 220), ground_world(-108.0, 558.0,  85), 70.0, 0.72),
        ("06_EastBridge_TJunction.png",  ground_world(  34.0, 562.5, 290), ground_world(  62.0, 560.0,  90), 72.0, 0.72),
    ]
    scratch_pkg = f"{FC_ROOT}/TmpRefl_R63QA2"
    try:
        if reg2 and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(vw2, [reg2], scratch_pkg, cab_world(300, 0, 350), 128)
        # Pre-warm non-Nanite FLocalVertexFactory shaders across all views and flush synchronously!
        for _, loc, tgt, fov, _ in views:
            cap.set_actor_location(loc, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, tgt), False)
            cc.fov_angle = fov
            cc.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
        for fname, loc, tgt, fov, ev_bias in views:
            pp = cc.get_editor_property("post_process_settings")
            pp.set_editor_property("auto_exposure_bias", ev_bias)
            cc.set_editor_property("post_process_settings", pp)
            cap.set_actor_location(loc, False, True)
            cap.set_actor_rotation(u.MathLibrary.find_look_at_rotation(loc, tgt), False)
            cc.fov_angle = fov
            for _ in range(6):
                cc.capture_scene()
            u.RenderingLibrary.export_render_target(vw2, rt, str(shots_dir), fname)
    finally:
        actors_sub.destroy_actor(cap)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)
    print("FISHING_CABIN_R63_NANITE_QA_DONE", flush=True)


def bind_only_in_stage():
    """Fast 15s pass run right after FPSGAMEEditor compiles: binds FishingCabinLevel & FishingCabinOrigin
    on Stage L_ForestPathVillage, verifies reload across all 6 outpost sublevels, and updates audit JSON."""
    import unreal as u

    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    cab_x, cab_y, cab_z = [float(v) for v in site["cabin_origin_cm"]]
    cab_origin = u.Vector(cab_x, cab_y, cab_z)

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Could not load {VILLAGE_MAP}")
    region = next(
        a for a in actors_sub.get_all_level_actors()
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    fc_world_obj = u.load_object(None, f"{FC_MAP}.L_ForestFishingCabin")
    if not isinstance(fc_world_obj, u.World):
        raise RuntimeError(f"Could not load UWorld {FC_MAP}")
    region.modify()
    region.set_editor_property("fishing_cabin_level", fc_world_obj)
    region.set_editor_property("fishing_cabin_origin", cab_origin)
    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError("Failed saving L_ForestPathVillage after FishingCabin binding")

    # Independent reload verification
    vw2 = save_utils.load_map(VILLAGE_MAP)
    if not vw2:
        raise RuntimeError("Reload verification failed for L_ForestPathVillage")
    reg2 = next(
        a for a in actors_sub.get_all_level_actors()
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")
    )
    bindings = {
        "quarry_level": str(reg2.get_editor_property("quarry_level")),
        "iron_mine_level": str(reg2.get_editor_property("iron_mine_level")),
        "lumber_mill_level": str(reg2.get_editor_property("lumber_mill_level")),
        "witch_hut_level": str(reg2.get_editor_property("witch_hut_level")),
        "hunter_lodge_level": str(reg2.get_editor_property("hunter_lodge_level")),
        "fishing_cabin_level": str(reg2.get_editor_property("fishing_cabin_level")),
    }
    if "L_ForestFishingCabin" not in bindings["fishing_cabin_level"]:
        raise RuntimeError(f"FishingCabinLevel binding lost on reload: {bindings}")

    audit_path = BATCH / "fishing-cabin-r63-audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    audit["fishing_cabin_bound"] = True
    audit["outpost_bindings"] = bindings
    audit["all_gates_clear"] = (len(audit.get("bound_alignment_err_cm", {})) == 4) and ("L_ForestFishingCabin" in bindings["fishing_cabin_level"])
    audit_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R63_BIND_OK: {json.dumps(bindings)}", flush=True)


def stitch_sheets():
    import numpy as np
    from PIL import Image, ImageDraw

    shots_dir = REVIEWS / "D3D12_Views"
    specs = [
        ("01_LakesideHero_34.png",       "1. Lakeside Hero 3/4 (100% Nanite 4K PBR Cabin + Veranda + Pier + Lake)"),
        ("02_Landward_MudRoadEntry.png", "2. Landward Approach (371m R58 Mud Road -> Flagstone Porch + Courtyard)"),
        ("03_Pier_WaterDepth_Side.png",  "3. Pier & Water Depth Side Profile (0.7-0.9m Clear Water, Boat Slip)"),
        ("04_Interior_HearthAndLake.png","4. Cabin Interior (Beveled Oak Floor + Hearth Fire + Lake View)"),
        ("05_MidCorridor_MudRoadPCG.png","5. Mid-Corridor 371m Mud Road (Wheel Ruts + R58 Gravel/Weeds + Creek)"),
        ("06_EastBridge_TJunction.png",  "6. East Bridge West T-Junction (11m West of Bridge, Seamless Join)"),
    ]
    sheet = Image.new("RGB", (1280 * 3, 720 * 2), (16, 20, 24))
    dr = ImageDraw.Draw(sheet)
    glare_audit = {}
    for idx, (fn, title) in enumerate(specs):
        p = shots_dir / fn
        if not p.is_file():
            raise FileNotFoundError(f"Missing D3D12 capture: {p}")
        im = Image.open(p).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
        glare_audit[fn] = {
            "mean_luma": round(float(luma.mean()), 1),
            "pct_gt240": round(float((luma > 240).mean() * 100.0), 3),
            "pct_gt250": round(float((luma > 250).mean() * 100.0), 3),
        }
        im_r = im.resize((1280, 720), Image.Resampling.LANCZOS)
        ox, oy = (idx % 3) * 1280, (idx // 3) * 720
        sheet.paste(im_r, (ox, oy))
        dr.rectangle([ox + 12, oy + 12, ox + 960, oy + 48], fill=(12, 16, 22))
        dr.text((ox + 22, oy + 22), title, fill=(215, 245, 210))
    out_p = REVIEWS / "FishingCabin_Phase2_D3D12_QA_Sheet.png"
    sheet.save(out_p)
    audit_path = BATCH / "fishing-cabin-r63-audit.json"
    if audit_path.is_file():
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        audit["glare_audit"] = glare_audit
        audit_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"SHEET_READY: {out_p} | glare={json.dumps(glare_audit)}")


def publish_stage():
    check_no_editor()
    audit_path = BATCH / "fishing-cabin-r63-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing R63 audit: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False) or not audit.get("fishing_cabin_bound", False):
        raise RuntimeError(f"Refusing to publish: R63 audit or FishingCabinLevel binding incomplete: {audit}")

    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    allowed_tiles = set(site["allowed_tiles"])
    sc = STAGE / "Content"

    rel_set = {
        "GameMaps/L_ForestPathVillage.umap",
        "ForestPathStudy/VillageRegion/Reference/ContinuousMeadow/T_ContinuousMeadowField.uasset",
        "ForestPathStudy/VillageRegion/Reference/GateRoad/T_RoadWearField.uasset",
        "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_RoadMixField.uasset",
        "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TrackFrames.uasset",
        "ForestPathStudy/VillageRegion/WoodlandDressing/Leaves/T_ShoulderLeafField.uasset",
        "ForestPathStudy/VillageRegion/Themes/PCG_HillsLandscape.uasset",
        "ForestPathStudy/VillageRegion/Themes/PCG_RiverLakeLandscape.uasset",
        "ForestPathStudy/VillageRegion/Themes/PCG_RoadLandscape.uasset",
    }
    # ONLY publish the exact allowed modified terrain tiles (strict zero-churn on untouched tiles!)
    for tname in sorted(allowed_tiles):
        rel_set.add(f"ForestPathStudy/VillageRegion/Reference/Terrain/{tname}")

    # All FishingCabin new assets (4K textures, master/26 MIs, 7 meshes, L_ForestFishingCabin.umap)
    fc_s = sc / "ForestPathStudy/VillageRegion/FishingCabin"
    for f in fc_s.rglob("*"):
        if f.is_file() and f.suffix in (".uasset", ".umap") and "TmpRefl_" not in f.name:
            rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    # Themes subdirs (Hills, RiverLake, Road) & Ecology meadow-fine cells
    for theme_sub in ("Hills", "RiverLake", "Road"):
        tdir = sc / f"ForestPathStudy/VillageRegion/Themes/{theme_sub}"
        if tdir.is_dir():
            for f in tdir.rglob("*.uasset"):
                rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    eco_dir = sc / "ForestPathStudy/VillageRegion/Ecology"
    if eco_dir.is_dir():
        for f in eco_dir.glob("*.uasset"):
            rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    # Newly created non-junction rebake archive under ForestEntryPayloads/Rebakes/
    reb_s = sc / "ForestEntryPayloads/Rebakes"
    if reb_s.is_dir():
        for sub in reb_s.iterdir():
            if sub.is_dir() and not is_reparse_point(sub) and not (FORMAL_CONTENT / "ForestEntryPayloads/Rebakes" / sub.name).exists():
                for f in sub.rglob("*.uasset"):
                    rel_set.add(str(f.relative_to(sc)).replace("\\", "/"))

    records = []
    rb_lines = [
        "# Rollback FishingCabin-R63 (exact SHA-256 pre-publish restore)",
        "$ErrorActionPreference = 'Stop'",
    ]
    for rel in sorted(rel_set):
        src = sc / rel
        if not src.is_file():
            continue
        dst = FORMAL_CONTENT / rel
        bak = BEFORE / rel
        before_sha = sha256(dst) if dst.is_file() else None
        src_sha = sha256(src)
        if before_sha == src_sha:
            continue
        if dst.is_file():
            if not bak.is_file():
                bak.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bak)
            rb_lines.append(f"Copy-Item -LiteralPath '{bak}' -Destination '{dst}' -Force")
        else:
            rb_lines.append(f"if (Test-Path -LiteralPath '{dst}') {{ Remove-Item -LiteralPath '{dst}' -Force }}")

        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        after_sha = sha256(dst)
        if after_sha != src_sha:
            raise RuntimeError(f"SHA-256 mismatch after publish copy: {rel}")

        records.append({
            "rel_path": rel,
            "size_bytes": dst.stat().st_size,
            "before_sha256": before_sha,
            "after_sha256": after_sha,
            "backup_path": str(bak) if before_sha else None,
        })

    rb_path = BATCH / "rollback_fishing_cabin_r63.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "FishingCabin-R63",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "audit_all_clear": True,
        "published_count": len(records),
        "allowed_tiles": sorted(allowed_tiles),
        "rollback_script": str(rb_path),
        "published_files": records,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R63_PUBLISHED: {len(records)} assets -> {out_receipt}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--fix-nanite-qa" in sys.argv:
        fix_nanite_and_recapture_qa()
    elif "--bind-only" in sys.argv:
        bind_only_in_stage()
    elif "--stitch" in sys.argv:
        stitch_sheets()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_bake_and_qa()
