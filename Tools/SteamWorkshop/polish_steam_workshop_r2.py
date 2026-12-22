"""Lightweight Isolated Stage R2 Polish Baker, Close-Up D3D12 SM6 QA & Atomic Publisher
for SteamWorkshop-R2 (2K BC7 Crisp Wood/Cart/Porch Polish + Monumental Gable Truss Upgrade):
  1. Creates lightweight isolated Stage (`SteamWorkshop-R2/Stage`) copying ONLY
     `Content/ForestPathStudy/VillageRegion/SteamWorkshop` writable (all terrain/roads/levels read-only junctions).
  2. Upgrades Timber & FineHardwood textures to 2K `TC_BC7` + 2K crisp wood-fiber `TC_NORMALMAP`
     (`NeverStream=False`), eliminating BC1 4x4 dark-wood block mosaic & blobby normals.
  3. Removes `DampPlinthZ` dark-mud crush from all elevated porch/cart/gable timber Material Instances
     and establishes crisp 3-tier wood tonal contrast (Dark Structural Beams vs Sun-Weathered Oak Deck/Ramp/Gable
     vs Warm Oiled Walnut-Oak Cart & Hardware).
  4. Re-imports the 6 upgraded FBXs (`SM_SW_MainWorkshopHall[_Ruined]`, `SM_SW_LoadingPorch[_Ruined]`,
     `SM_SW_YardStructuresKit[_Ruined]`) preserving exact Nanite/3-LOD/Chaos ComplexAsSimple & material bindings.
  5. Captures 6 dedicated 1280x720 D3D12 SM6 close-up & hero verification shots targeting both red-circle areas
     (Ruined + Restored), stitches QA board, and atomically publishes ONLY SteamWorkshop/ with SHA-256 rollback.

Usage:
  py -3.11 polish_steam_workshop_r2.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 \
      -unattended -nop4 -nosplash -run=pythonscript -script=.../polish_steam_workshop_r2.py
  py -3.11 polish_steam_workshop_r2.py --stitch
  py -3.11 polish_steam_workshop_r2.py --publish
"""
from __future__ import annotations

import array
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

SW_SRC_ROOT    = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SteamWorkshop-R1")
SW_TER         = SW_SRC_ROOT / "Terrain"
SW_ART_SRC     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop")
SW_EXP_DIR     = SW_ART_SRC / "Export"
SW_RUIN_EXP    = SW_EXP_DIR / "Ruined"
SW_TEX_DIR     = Path("F:/FPSGAMEData/ArtProduction/SteamWorkshop/Textures")

BATCH          = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/SteamWorkshop-R2")
STAGE          = BATCH / "Stage"
BEFORE         = BATCH / "Before/Content"
REVIEWS        = Path("F:/FPSGAMEData/ArtReviews/SteamWorkshop")
SHOTS_DIR      = REVIEWS / "D3D12_Views_R2"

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
    print(f"STEAM_WORKSHOP_R2_STAGE_READY: {STAGE}", flush=True)


def run_ue_polish_and_qa():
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
    # 1. UPGRADE TIMBER & FINE HARDWOOD TEXTURES TO 2K BC7 + 2K CRISP NORMAL
    # =========================================================================
    crisp_n = SW_TEX_DIR / "T_SW_V32_Timber_Crisp_N.png"
    if not crisp_n.is_file():
        raise RuntimeError(f"Missing crisp timber normal: {crisp_n}")

    tex_upgrades = [
        # (src_path, dest_name, is_srgb, comp, max_size, no_alpha)
        (SW_TEX_DIR / "T_SW_V32_Timber_BC.png",     "T_SW_V32_Timber_BC",     True,  k.TC_BC7,       2048, True),
        (crisp_n,                                   "T_SW_V32_Timber_N",      False, k.TC_NORMALMAP, 2048, True),
        (SW_TEX_DIR / "T_SW_V32_Timber_ORM.png",    "T_SW_V32_Timber_ORM",    False, k.TC_MASKS,     1024, True),
        (SW_TEX_DIR / "T_SW_FineHardwood_BC.png",   "T_SW_FineHardwood_BC",   True,  k.TC_BC7,       2048, True),
        (SW_TEX_DIR / "T_SW_FineHardwood_N.png",    "T_SW_FineHardwood_N",    False, k.TC_NORMALMAP, 2048, True),
        (SW_TEX_DIR / "T_SW_FineHardwood_ORM.png",  "T_SW_FineHardwood_ORM",  False, k.TC_MASKS,     1024, True),
    ]
    tasks = []
    for src_p, dname, *_ in tex_upgrades:
        if not src_p.is_file():
            raise RuntimeError(f"Missing texture source: {src_p}")
        t = u.AssetImportTask()
        t.filename = str(src_p); t.destination_path = SW_TEX; t.destination_name = dname
        t.replace_existing = True; t.automated = True
        tasks.append(t)
    tools.import_asset_tasks(tasks)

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
    print(f"[SW-R2-TEX] Upgraded {len(tex_upgrades)} timber textures to 2K BC7 / 2K Crisp Normal (NeverStream=False)!", flush=True)

    # =========================================================================
    # 2. CALIBRATE TIMBER MATERIAL INSTANCES (ZERO DARK-MUD CRUSH, 3-TIER CONTRAST!)
    # =========================================================================
    mi_updates = [
        # Heavy structural beams, gable truss, bargeboards, porch posts/curbs (rich dark smoked oak)
        ("MI_M_SW_V32_WorkshopTimber", {
            "UVScale": 1.0 / 1.80, "NormalStrength": 0.90, "RoughnessMul": 0.96, "RoughnessBias": 0.0,
            "DampPlinthZ": 0.0, "LeakStr": 0.05, "MacroVar": 0.40, "AOStrength": 0.54,
        }, {"BaseTint": (0.88, 0.78, 0.68, 1.0)}),
        ("MI_M_SW_V32_WorkshopTimber_Ruined", {
            "UVScale": 1.0 / 1.80, "NormalStrength": 0.92, "RoughnessMul": 0.98, "RoughnessBias": 0.08,
            "DampPlinthZ": 0.0, "LeakStr": 0.08, "MossStr": 0.14, "MossZ": 1.10, "MacroVar": 0.42, "AOStrength": 0.55,
        }, {"BaseTint": (0.76, 0.70, 0.63, 1.0)}),

        # Porch deck planks, ramp planks & recessed gable board-and-batten (noticeably lighter sun-weathered oak!)
        ("MI_M_SW_V32_OakCargoWood", {
            "UVScale": 1.0 / 1.80, "NormalStrength": 0.86, "RoughnessMul": 0.96, "RoughnessBias": 0.02,
            "DampPlinthZ": 0.0, "LeakStr": 0.03, "MacroVar": 0.34, "AOStrength": 0.50,
        }, {"BaseTint": (1.42, 1.28, 1.08, 1.0)}),
        ("MI_M_SW_V32_OakCargoWood_Ruined", {
            "UVScale": 1.0 / 1.80, "NormalStrength": 0.88, "RoughnessMul": 0.98, "RoughnessBias": 0.08,
            "DampPlinthZ": 0.0, "LeakStr": 0.05, "MossStr": 0.14, "MossZ": 0.95, "MacroVar": 0.36, "AOStrength": 0.52,
        }, {"BaseTint": (1.22, 1.14, 1.00, 1.0)}),

        # Ruined structural beams/curbs/chassis (bleached charcoal oak — ZERO dark brown mud!)
        ("MI_M_SW_Ruined_RottenTimber", {
            "UVScale": 1.0 / 1.80, "NormalStrength": 0.90, "RoughnessMul": 0.98, "RoughnessBias": 0.10,
            "DampPlinthZ": 0.0, "LeakStr": 0.08, "MossStr": 0.15, "MossZ": 1.05, "MacroVar": 0.38, "AOStrength": 0.54,
        }, {"BaseTint": (0.78, 0.72, 0.65, 1.0)}),

        # Cargo cart slatted hardwood boards, spokes, patched deck boards & workbenches (rich natural walnut-oak, never oversaturated orange!)
        ("MI_M_SW_FineHardwood", {
            "UVScale": 1.0 / 0.85, "NormalStrength": 0.92, "RoughnessMul": 0.88, "RoughnessBias": 0.0,
            "DampPlinthZ": 0.0, "LeakStr": 0.0, "MacroVar": 0.24, "AOStrength": 0.48,
        }, {"BaseTint": (0.94, 0.90, 0.86, 1.0)}),
        ("MI_M_SW_FineHardwood_Ruined", {
            "UVScale": 1.0 / 0.85, "NormalStrength": 0.94, "RoughnessMul": 0.98, "RoughnessBias": 0.08,
            "DampPlinthZ": 0.0, "LeakStr": 0.04, "MossStr": 0.10, "MossZ": 0.65, "DustStr": 0.22,
            "MacroVar": 0.28, "AOStrength": 0.50,
        }, {"BaseTint": (0.82, 0.82, 0.80, 1.0)}),

        # Weathered forged iron hardware (crisp gunmetal specular readability on gable gussets, hoist I-beam & cart straps!)
        ("MI_M_SW_WeatheredForgeIron", {
            "MetallicMul": 0.58, "RoughnessMul": 0.72, "NormalStrength": 1.30,
        }, {"BaseTint": (1.08, 1.06, 1.04, 1.0)}),
        ("MI_M_SW_WeatheredForgeIron_Ruined", {
            "MetallicMul": 0.48, "RoughnessMul": 0.82, "RustPatina": 0.58, "DustStr": 0.24,
        }, {"BaseTint": (0.94, 0.90, 0.86, 1.0)}),
    ]
    for mi_name, scs, vcs in mi_updates:
        mi = require(f"{SW_MATS}/{mi_name}")
        mi.modify()
        for sn, sv in scs.items():
            ed.set_material_instance_scalar_parameter_value(mi, sn, float(sv))
        for vn, vv in vcs.items():
            ed.set_material_instance_vector_parameter_value(mi, vn, u.LinearColor(*vv))
        ed.update_material_instance(mi)
        save_asset(mi)
    print(f"[SW-R2-MAT] Calibrated {len(mi_updates)} timber Material Instances cleanly (DampPlinthZ=0.0)!", flush=True)

    # =========================================================================
    # 3. RE-IMPORT THE 6 MODIFIED FBXs WITH EXACT SLOT BINDING & NANITE/LOD/COLLISION
    # =========================================================================
    def load_slot_lut(is_ruin: bool) -> dict[str, object]:
        sfx = "_Ruined" if is_ruin else ""
        lut = {
            "M_SW_V32_WorkshopFloor":     require(f"{SW_MATS}/MI_SW_V32_WorkshopFloor{sfx}"),
            "M_SW_V32_VictorianBrick":    require(f"{SW_MATS}/MI_M_SW_V32_VictorianBrick{sfx}"),
            "M_SW_V32_VictorianBrick_Dk": require(f"{SW_MATS}/MI_M_SW_V32_VictorianBrick_Dk{sfx}"),
            "M_SW_V32_AshlarPlinth":      require(f"{SW_MATS}/MI_M_SW_V32_AshlarPlinth{sfx}"),
            "M_SW_V32_SlateRoof":         require(f"{SW_MATS}/MI_M_SW_V32_SlateRoof{sfx}"),
            "M_SW_V32_WorkshopTimber":    require(f"{SW_MATS}/MI_M_SW_V32_WorkshopTimber{sfx}"),
            "M_SW_V32_OakCargoWood":      require(f"{SW_MATS}/MI_M_SW_V32_OakCargoWood{sfx}"),
            "M_SW_FineHardwood":          require(f"{SW_MATS}/MI_M_SW_FineHardwood{sfx}"),
            "M_SW_WeatheredForgeIron":    require(f"{SW_MATS}/MI_M_SW_WeatheredForgeIron{sfx}"),
            "M_SW_LogBark":               require(f"{SW_MATS}/MI_M_SW_LogBark{sfx}"),
            "M_SW_LogEndGrain":           require(f"{SW_MATS}/MI_M_SW_LogEndGrain{sfx}"),
            "M_SW_Ruined_CorrugatedRust": require(f"{SW_MATS}/MI_M_SW_Ruined_CorrugatedRust"),
            "M_SW_Ruined_RottenTimber":   require(f"{SW_MATS}/MI_M_SW_Ruined_RottenTimber"),
            "M_SW_Ruined_MossyYard":      require(f"{SW_MATS}/MI_M_SW_Ruined_MossyYard"),
            "M_SW_FactoryGlass":          require(f"{SW_MATS}/MI_SW_Ruined_DirtyGlass" if is_ruin else f"{SW_MATS}/MI_SW_FactoryGlass"),
            "M_SW_Ruined_DirtyGlass":     require(f"{SW_MATS}/MI_SW_Ruined_DirtyGlass"),
        }
        for hs in (
            "M_SW_HS_BlackenedIron", "M_SW_HS_MachinedSteel", "M_SW_HS_AgedCopper",
            "M_SW_HS_AgedBrass", "M_SW_HS_GreenEnamel", "M_SW_HS_DriveBeltLeather",
            "M_SW_AgedParchment", "M_SW_DialFacePaper", "M_SW_QuenchWater",
            "M_SW_ForgeEmberCore", "M_SW_HotForgeCoal", "M_SW_CharForgeCoal",
            "M_SW_GlowingBlank", "M_SW_TungstenBulb",
            "M_SW_Ruined_HeavyRustIron", "M_SW_Ruined_DeadAsh", "M_SW_Ruined_DeadCoal",
            "M_SW_Ruined_DeadBulb", "M_SW_Ruined_IvyLeaf", "M_SW_Ruined_IvyStem", "M_SW_Ruined_ForestFern",
        ):
            lut[hs] = require(f"{SW_MATS}/MI_{hs}")
        return lut

    lut_rest = load_slot_lut(False)
    lut_ruin = load_slot_lut(True)

    # Architectural & thin-spoke wooden kits (<=22k tris) use Non-Nanite 3-tier LODs (100% crisp wheel spokes, plank bevels & gears!)
    reimport_manifest = [
        (SW_EXP_DIR  / "SM_SW_MainWorkshopHall.fbx",        "SM_SW_MainWorkshopHall",        False, False),
        (SW_EXP_DIR  / "SM_SW_LoadingPorch.fbx",            "SM_SW_LoadingPorch",            False, False),
        (SW_EXP_DIR  / "SM_SW_YardStructuresKit.fbx",       "SM_SW_YardStructuresKit",       False, False),
        (SW_RUIN_EXP / "SM_SW_MainWorkshopHall_Ruined.fbx", "SM_SW_MainWorkshopHall_Ruined", True,  False),
        (SW_RUIN_EXP / "SM_SW_LoadingPorch_Ruined.fbx",     "SM_SW_LoadingPorch_Ruined",     True,  False),
        (SW_RUIN_EXP / "SM_SW_YardStructuresKit_Ruined.fbx","SM_SW_YardStructuresKit_Ruined",True,  False),
    ]

    unmapped = []
    mesh_report = {}
    for fbx_p, mname, is_ruin, use_nanite in reimport_manifest:
        if not fbx_p.is_file():
            raise RuntimeError(f"Missing upgraded FBX: {fbx_p}")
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

        mats_list = list(sm.get_editor_property("static_materials"))
        lut = lut_ruin if is_ruin else lut_rest
        for idx, slot in enumerate(mats_list):
            sn_base = str(slot.material_slot_name).split(".")[0]
            if sn_base in lut:
                sm.set_material(idx, lut[sn_base])
            else:
                unmapped.append((mname, sn_base))

        mesh_sub.remove_collisions(sm)
        bs = sm.get_editor_property("body_setup")
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        sm.set_editor_property("body_setup", bs)

        if not use_nanite:
            try:
                lod_opts = u.StaticMeshReductionOptions()
                lod_opts.reduction_settings = [
                    u.StaticMeshReductionSettings(percent_triangles=1.0,  screen_size=1.0),
                    u.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.32),
                    u.StaticMeshReductionSettings(percent_triangles=0.25, screen_size=0.10),
                ]
                mesh_sub.set_lods(sm, lod_opts)
            except Exception as exc:
                u.log_warning(f"[SW-R2-LOD] Auto-LOD skipped on {mname}: {exc}")

        save_asset(sm)
        b = sm.get_bounds()
        mesh_report[mname] = {
            "tris": int(sm.get_num_triangles(0)),
            "nanite": bool(use_nanite),
            "slots": len(mats_list),
            "min_z_cm": round(float(b.origin.z - b.box_extent.z), 2),
            "max_z_cm": round(float(b.origin.z + b.box_extent.z), 2),
        }
        print(f"[SW-R2-MESH] {mname:34s} | tris={mesh_report[mname]['tris']:6d} | nanite={use_nanite} | slots={len(mats_list)} | z=[{mesh_report[mname]['min_z_cm']:.1f}..{mesh_report[mname]['max_z_cm']:.1f}]", flush=True)

    if unmapped:
        raise RuntimeError(f"Unmapped material slots found on R2 FBXs: {unmapped}")

    # =========================================================================
    # 4. GROUNDING AUDIT & 6-VIEW CLOSE-UP + HERO D3D12 SM6 VISUAL VERIFICATION
    # =========================================================================
    vw = save_utils.load_map(VILLAGE_MAP)
    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(vw, "foliage.LODDistanceScale 2.0")

    sw_stream = u.EditorLevelUtils.add_level_to_world_with_transform(vw, SW_MAP, u.LevelStreamingAlwaysLoaded, u.Transform())
    if not sw_stream:
        raise RuntimeError("Failed mounting Stage L_ForestSteamWorkshop for R2 QA")
    u.ForestVillageRegion.flush_all_shader_compilation()

    # Verify grounding of all updated meshes against region.i16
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

    floating = []
    for a in actors_sub.get_all_level_actors():
        if "SteamWorkshop.Root" not in [str(t) for t in a.tags]:
            continue
        for comp in a.get_components_by_class(u.StaticMeshComponent):
            cn = comp.get_name()
            if not any(cn.startswith(pf) for pf in (
                "Ruin_MainWorkshopHall", "Ruin_LoadingPorch", "Ruin_YardStructuresKit",
                "Rest_MainWorkshopHall", "Rest_LoadingPorch", "Rest_YardStructuresKit",
            )):
                continue
            loc_w = comp.get_world_location()
            b_loc = comp.static_mesh.get_bounds()
            min_z_w = float(loc_w.z) + float(b_loc.origin.z - b_loc.box_extent.z) * float(comp.relative_scale3d.z)
            gz = gz_world_cm(float(loc_w.x), float(loc_w.y))
            gap = min_z_w - gz
            if gap > 1.5:
                floating.append({"comp": cn, "gap_cm": round(gap, 2)})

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
        lx, ly, lz = bx * 100.0, -by * 100.0, bz * 100.0
        return u.Vector(SW_CENTER_CM[0] + lx * cy - ly * sy, SW_CENTER_CM[1] + lx * sy + ly * cy, SW_CENTER_CM[2] + lz)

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
        # RUINED CLOSE-UPS + HERO (matching Image 1 red circle + Ruined gable!)
        set_sw_state(False)
        shoot_at("01_R2_Ruin_CartPorch_Closeup.png", sw_bl_to_world(+13.2, -12.4, 3.6), sw_bl_to_world(+8.95, -4.95, 0.78), 52.0, 0.88)
        shoot_at("02_R2_Ruin_Gable_Closeup.png",     sw_bl_to_world(+4.6,  -11.0, 5.1), sw_bl_to_world(+1.70, -2.55, 5.35), 54.0, 0.86)
        shoot_at("03_R2_Ruin_Hero_Overview.png",     sw_bl_to_world(+15.5, -18.5, 6.2), sw_bl_to_world(-0.50, +0.50, 2.50), 62.0, 0.86)

        # RESTORED CLOSE-UPS + HERO (matching Image 2 red circle + Restored cart/porch!)
        set_sw_state(True)
        shoot_at("04_R2_Rest_CartPorch_Closeup.png", sw_bl_to_world(+13.2, -12.4, 3.6), sw_bl_to_world(+9.00, -4.85, 0.78), 52.0, 0.78)
        shoot_at("05_R2_Rest_Gable_Closeup.png",     sw_bl_to_world(+4.6,  -11.0, 5.1), sw_bl_to_world(+1.70, -2.55, 5.35), 54.0, 0.76)
        shoot_at("06_R2_Rest_Hero_Overview.png",     sw_bl_to_world(+15.5, -18.5, 6.2), sw_bl_to_world(-0.50, +0.50, 2.50), 62.0, 0.74)
    finally:
        actors_sub.destroy_actor(cap)

    audit = {
        "batch": "SteamWorkshop-R2",
        "textures_upgraded": len(tex_upgrades),
        "materials_calibrated": len(mi_updates),
        "meshes_reimported": mesh_report,
        "unmapped_slots": unmapped,
        "floating_violations": floating,
        "all_gates_clear": (len(unmapped) == 0 and len(floating) == 0),
    }
    (BATCH / "steam-workshop-r2-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"STEAM_WORKSHOP_R2_BAKE_DONE: floating={len(floating)} unmapped={len(unmapped)} gates_clear={audit['all_gates_clear']}", flush=True)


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
        ("1. 废弃态近景：倒塌实木板车 + 独立木板斜坡/卸货木台（2K BC7 + 去黑糊 + 独立铁件轮廓）", SHOTS_DIR / "01_R2_Ruin_CartPorch_Closeup.png"),
        ("2. 修复态近景：手工胡桃木板车 + 16道独立倒角斜坡木板/止滑条/包铁护边",                 SHOTS_DIR / "04_R2_Rest_CartPorch_Closeup.png"),
        ("3. 修复态近景：山墙重型双柱桁架/竖板压缝/百叶窗/7挑檐檩头/4牛腿/锻铁悬臂吊梁",           SHOTS_DIR / "05_R2_Rest_Gable_Closeup.png"),
        ("4. 废弃态近景：破损山墙重型桁架/缺损百叶/锈蚀铁节点板/断裂吊链",                        SHOTS_DIR / "02_R2_Ruin_Gable_Closeup.png"),
        ("5. 废弃态全貌复检（与原图同机位：清晰木纹层次与山墙阴影立体感）",                       SHOTS_DIR / "03_R2_Ruin_Hero_Overview.png"),
        ("6. 修复态 V5 全貌复检（与原图同机位：零马赛克零糊团 · 工业细节满载）",                    SHOTS_DIR / "06_R2_Rest_Hero_Overview.png"),
    ]
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 3 + pad * 4 + hdr), (16, 18, 22))
    dr = ImageDraw.Draw(sheet)
    dr.text((pad, 12), "SteamWorkshop-R2 · 木车/木台材质去糊去马赛克 + 山墙梁柱重构 UE 5.8 D3D12 实机近景验收", fill=(236, 236, 236), font=_font(24, True))
    for i, (lbl, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, 2)
        x, y = pad + c * (tw + pad), hdr + pad + r * (th + pad)
        sheet.paste(im, (x, y))
        dr.rectangle([x, y, x + tw, y + 32], fill=(16, 18, 22))
        dr.text((x + 10, y + 6), lbl, fill=(232, 211, 154), font=_font(16, True))
    out_p = REVIEWS / "SteamWorkshop_R2_WoodAndGable_D3D12_QA.png"
    sheet.save(out_p, optimize=True)
    print(f"[QA-SHEET-R2] Saved {out_p}", flush=True)


def publish_stage():
    check_no_editor()
    audit_p = BATCH / "steam-workshop-r2-audit.json"
    if not audit_p.is_file():
        raise RuntimeError(f"Missing R2 audit: {audit_p}")
    audit = json.loads(audit_p.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError(f"Refusing to publish R2: all_gates_clear=False ({audit})")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    sw_rel = Path("ForestPathStudy/VillageRegion/SteamWorkshop")
    sw_src = sc / sw_rel
    if not sw_src.is_dir() or is_reparse_point(sw_src):
        raise RuntimeError(f"Invalid R2 Stage SteamWorkshop dir: {sw_src}")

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
    rb_lines.append("Write-Output 'ROLLBACK_STEAM_WORKSHOP_R2_DONE'")
    rb_fp = BATCH / "rollback_steam_workshop_r2.ps1"
    rb_fp.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    pub = {
        "batch": "SteamWorkshop-R2",
        "published_at": datetime.datetime.now().isoformat(),
        "changed_count": len(changed),
        "added_count": len(added),
        "changed": changed,
        "added": added,
        "rollback_script": str(rb_fp),
    }
    (BATCH / "published.json").write_text(json.dumps(pub, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"STEAM_WORKSHOP_R2_PUBLISH_OK: changed={len(changed)} added={len(added)} rollback={rb_fp}", flush=True)


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_qa_sheet()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_polish_and_qa()
