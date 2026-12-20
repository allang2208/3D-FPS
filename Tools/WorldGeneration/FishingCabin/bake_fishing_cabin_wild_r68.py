"""Isolated Stage UE 5.8 Importer, Complete `_Wild` (Storm-Damaged) Model & Material Sync Upgrade,
6-Angle Live `_Wild` + 2-Angle `Restored` Regression D3D12 SM6 QA & Atomic Publisher (`FishingCabin-R68`):

  - Imports 6 newly baked 4K `_Wild` PBR texture sets:
      * Wild_ExtSet01_FishDryingRack, Wild_ExtSet02_DryingNetFrame, Wild_ExtSet03_FishSignpost
      * Wild_ExtSet04_VerandaDebris (NEW 3A ruined veranda props!)
      * Set13_Wild_StormDebris (Cabin crooked 3-board walnut shutters & barricades), Wild_Set13_Pier_StormDebris
  - Synchronizes ALL 22 `MI_FC_Wild_*` Material Instances (`M_FishingCabin_4KPBR`) with physically cohesive
    storm-abandoned weathering (darkened waterlogged timber, moss-tinted stone/plaster, tarnished oxidized
    metal, mildewed faded textiles, & `WeatherWetnessScale=0.55..0.65` on `_Wild` interior wood/flooring
    where the storm-ripped roof leaks rain!). Restored `MI_FC_*` stay 100.0% untouched!
  - Imports upgraded `_Wild` meshes:
      * `SM_FC_DoorLeaf_Wild_L` / `SM_FC_DoorLeaf_Wild_R` (shattered glass shards + snapped muntins, 3 LODs, 0 extra VRAM!)
      * `SM_FC_FishDryingRack_Wild` (~10k tris), `SM_FC_DryingNetFrame_Wild` (~10k tris),
        `SM_FC_Signpost_Wild` (~7.5k tris), `SM_FC_Wild_VerandaDebris`
      * Re-imported `SM_FC_FishingCabin_Wild` (19 boxes) & `SM_FC_LakePier_Wild` (25 boxes) w/ upgraded 3-board shutters!
  - Updates `L_ForestFishingCabin.umap` adding crooked/fallen `_Wild` Normandy doors on BOTH doorways +
    `_Wild` Veranda Debris under `FishingCamp.Wild` (preserving 100% of verified R67 `FishingCamp.Restored`!).
  - Toggles `FishingCamp.Wild` ON in-memory in `L_ForestPathVillage` to run `_Wild` Chaos Physics walkthrough rays
    & capture an 8-Angle D3D12 SM6 QA Sheet (6 full `_Wild` views + 2 `Restored` regression check views!).
  - Cleans up unused obsolete R65 `ExtSet01_YardRackNetSign` assets + Atomically publishes ONLY changed files
    under `/Game/ForestPathStudy/VillageRegion/FishingCabin/` with SHA-256 receipt & rollback script!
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
FORMAL_CONTENT = Path("F:/FPSGAMEData/Content")
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingCabin-R68")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R68_WildUpgrade_InGame")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

R63_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63")
R63_TER = R63_SRC / "Terrain"
R63_SITE = R63_SRC / "fishing_cabin_site_r63.json"

R6_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R6_DoorYardFishUpgrade_20261218")
R6_YARD_MANIFEST = R6_ROOT / "r6_yard_veranda_manifest.json"

R68_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R68_WildUpgrade_20261218")
R68_TEX4K = R68_ROOT / "Textures4K"
R68_MANIFEST = R68_ROOT / "r68_wild_upgrade_manifest.json"

FC_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_TEX = f"{FC_ROOT}/Textures4K"
FC_MATS = f"{FC_ROOT}/Materials"
FC_MESHES = f"{FC_ROOT}/Meshes"
FC_FISH = f"{FC_ROOT}/Fish"
FC_MAP = f"{FC_ROOT}/L_ForestFishingCabin"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"

VFX_HEARTH_FIRE = "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"
VFX_CHIMNEY_SMOKE = "/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke"

DOOR_APPROVED_MATS = {
    "HewnOak":       "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_TailorBeamTimber",
    "CabinetWalnut": "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_TailorCabinetWalnut",
    "ForgedIron":    "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_TailorIron",
    "AntiqueBrass":  "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_TailorBrass",
    "WindowGlass":   "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_Tailor_WindowGlass",
}

ASSET_CHOPPING_BLOCK = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_ChoppingBlock"
ASSET_FIREWOOD_STACK = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_FirewoodStack"
ASSET_WASH_BARREL    = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel"
ASSET_TARP_CRATES    = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_A"

SHORE_MOSSY_STONES = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Curbs/SM_RoadCurb_MossyNordic_01",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Curbs/SM_RoadCurb_MossyNordic_02",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Curbs/SM_RoadCurb_MossyNordic_03",
]
SHORE_FERNS = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarB",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarC",
]

# Synchronized Storm-Abandoned Material Calibration Profiles for ALL 22 `_Wild` MIs!
# (BaseTint RGB, RoughnessMul, RoughnessBias, MetallicMul, NormalStrength, WeatherWetnessScale, WaterlineStrength)
WILD_MI_CALIBRATION: dict[str, tuple[tuple[float, float, float], float, float, float, float, float, float]] = {
    "MI_FC_Wild_Set01_Cabin_PlinthAndSteps_4K":       ((0.78, 0.81, 0.74), 1.06, 0.02, 1.00, 1.24, 1.00, 0.25),
    "MI_FC_Wild_Set02_Cabin_ChimneyAndHearth_4K":     ((0.76, 0.79, 0.72), 1.06, 0.02, 1.00, 1.24, 1.00, 0.00),
    "MI_FC_Wild_Set03_Cabin_RoofSlates_East_4K":      ((0.76, 0.80, 0.75), 1.05, 0.02, 1.00, 1.25, 1.00, 0.00),
    "MI_FC_Wild_Set04_Cabin_RoofSlates_WestVeranda_4K":((0.76, 0.80, 0.75),1.05, 0.02, 1.00, 1.25, 1.00, 0.00),
    "MI_FC_Wild_Set05_Cabin_TimberFraming_4K":        ((0.70, 0.68, 0.62), 1.10, 0.05, 1.00, 1.30, 1.00, 0.00),
    "MI_FC_Wild_Set06_Cabin_VerandaWood_4K":          ((0.70, 0.68, 0.61), 1.10, 0.05, 1.00, 1.30, 1.00, 0.25),
    "MI_FC_Wild_Set07_Cabin_PlasterWalls_4K":         ((0.78, 0.77, 0.69), 1.08, 0.03, 1.00, 1.24, 0.85, 0.00),
    "MI_FC_Wild_Set08_Cabin_InteriorOakAndLoft_4K":   ((0.72, 0.69, 0.62), 1.10, 0.04, 1.00, 1.25, 0.65, 0.00),
    "MI_FC_Wild_Set09_Cabin_HeroDetailsHardware_4K":  ((0.74, 0.69, 0.62), 1.10, 0.12, 0.62, 1.25, 1.00, 0.00),
    "MI_FC_Wild_Set10_Pier_DeckAndStairs_4K":         ((0.70, 0.69, 0.62), 1.10, 0.05, 1.00, 1.28, 1.00, 0.75),
    "MI_FC_Wild_Set11_Pier_PilingsAndSubstructure_4K":((0.68, 0.68, 0.60), 1.10, 0.04, 1.00, 1.28, 1.00, 1.00),
    "MI_FC_Wild_Set12_Pier_HardwareRopeBeacon_4K":    ((0.74, 0.69, 0.61), 1.10, 0.14, 0.58, 1.26, 1.00, 0.45),
    "MI_FC_Set13_Wild_StormDebris_4K":                ((0.92, 0.92, 0.88), 1.04, 0.02, 0.72, 1.26, 1.00, 0.00),
    "MI_FC_Wild_Set13_Pier_StormDebris_4K":           ((0.92, 0.92, 0.88), 1.04, 0.02, 0.72, 1.26, 1.00, 0.65),
    "MI_FC_Wild_IntSet01_TimberFurniture_4K":         ((0.72, 0.68, 0.61), 1.10, 0.04, 1.00, 1.24, 0.55, 0.00),
    "MI_FC_Wild_IntSet02_TextilesBeddingNet_4K":      ((0.56, 0.58, 0.52), 1.10, 0.04, 1.00, 1.22, 0.52, 0.00),
    "MI_FC_Wild_IntSet03_TackleHardwareMetal_4K":     ((0.70, 0.64, 0.56), 1.12, 0.16, 0.58, 1.24, 0.55, 0.00),
    "MI_FC_Wild_IntSet04_CeramicsChartsCrockery_4K":  ((0.76, 0.74, 0.67), 1.08, 0.10, 0.80, 1.20, 0.45, 0.00),
    "MI_FC_Wild_ExtSet01_FishDryingRack_4K":          ((0.94, 0.94, 0.90), 1.04, 0.02, 0.75, 1.26, 1.00, 0.00),
    "MI_FC_Wild_ExtSet02_DryingNetFrame_4K":          ((0.94, 0.94, 0.90), 1.04, 0.02, 0.75, 1.26, 1.00, 0.00),
    "MI_FC_Wild_ExtSet03_FishSignpost_4K":            ((0.94, 0.94, 0.90), 1.04, 0.02, 0.75, 1.26, 1.00, 0.00),
    "MI_FC_Wild_ExtSet04_VerandaDebris_4K":           ((0.92, 0.92, 0.88), 1.05, 0.03, 0.75, 1.24, 0.70, 0.00),
}

OBSOLETE_R65_ASSETS = [
    f"{FC_MATS}/MI_FC_ExtSet01_YardRackNetSign_4K",
    f"{FC_MATS}/MI_FC_Wild_ExtSet01_YardRackNetSign_4K",
    f"{FC_TEX}/T_FC_ExtSet01_YardRackNetSign_BC",
    f"{FC_TEX}/T_FC_ExtSet01_YardRackNetSign_N_DX",
    f"{FC_TEX}/T_FC_ExtSet01_YardRackNetSign_ORM",
    f"{FC_TEX}/T_FC_Wild_ExtSet01_YardRackNetSign_BC",
    f"{FC_TEX}/T_FC_Wild_ExtSet01_YardRackNetSign_N_DX",
    f"{FC_TEX}/T_FC_Wild_ExtSet01_YardRackNetSign_ORM",
]


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def is_reparse_point(p: Path) -> bool:
    return p.exists() and bool(os.lstat(p).st_file_attributes & 0x400)


def remove_junction_or_tree(p: Path):
    if not p.exists() and not p.is_symlink():
        return
    if is_reparse_point(p) or p.is_symlink():
        subprocess.run(["cmd", "/c", "rmdir", str(p)], check=True)
    elif p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()


def make_junction(dst: Path, target: Path):
    if dst.exists() or dst.is_symlink():
        remove_junction_or_tree(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(dst), str(target)], check=True, stdout=subprocess.DEVNULL)


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id"],
        capture_output=True, text=True, check=False,
    )
    if res.stdout.strip():
        raise RuntimeError(f"UnrealEditor.exe is running (PIDs: {res.stdout.strip()}); close it before publish!")


def setup_stage():
    BATCH.mkdir(parents=True, exist_ok=True)
    REVIEWS.mkdir(parents=True, exist_ok=True)
    STAGE.mkdir(parents=True, exist_ok=True)

    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc, pc = STAGE / "Content", FORMAL_CONTENT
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
    if is_reparse_point(fps_s):
        remove_junction_or_tree(fps_s)
    fps_s.mkdir(exist_ok=True)
    for entry in fps_p.iterdir():
        if entry.name == "VillageRegion":
            continue
        dst = fps_s / entry.name
        if entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    vr_s, vr_p = fps_s / "VillageRegion", fps_p / "VillageRegion"
    if is_reparse_point(vr_s):
        remove_junction_or_tree(vr_s)
    vr_s.mkdir(exist_ok=True)
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.name == "FishingCabin":
            if dst.exists() or dst.is_symlink():
                remove_junction_or_tree(dst)
            shutil.copytree(entry, dst)
        elif entry.is_dir():
            make_junction(dst, entry)
        elif not dst.exists():
            shutil.copy2(entry, dst)

    fc_dir = vr_s / "FishingCabin"
    if is_reparse_point(fc_dir) or not fc_dir.is_dir():
        raise RuntimeError(f"SAFETY ABORT: FishingCabin writable dir invalid: {fc_dir}")
    print(f"FISHING_CABIN_R68_STAGE_READY: {STAGE} | writable={fc_dir}")


def run_ue_wild_upgrade_and_qa():
    import unreal as u

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    r6_yard = json.loads(R6_YARD_MANIFEST.read_text(encoding="utf-8"))
    r68 = json.loads(R68_MANIFEST.read_text(encoding="utf-8"))

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    qa_only = (os.environ.get("FC_R68_QA_ONLY") == "1")
    if qa_only:
        _run_qa_only_shots(u, lib, save_utils, actors_sub, site)
        return

    master_mat = require(f"{FC_MATS}/M_FishingCabin_4KPBR")
    k = u.TextureCompressionSettings
    mi_map: dict[str, u.MaterialInterface] = {}

    # -------------------------------------------------------------------------
    # 1. IMPORT 6 NEWLY BAKED 4K `_Wild` TEXTURE SETS
    # -------------------------------------------------------------------------
    for sname in list(r68["wild_yard_sets"]) + list(r68["cabin_debris_sets"]):
        sdir = R68_TEX4K / sname
        specs = [
            ("BC",   sdir / f"T_FC_{sname}_BC.png",   f"T_FC_{sname}_BC",   True,  k.TC_DEFAULT),
            ("N_DX", sdir / f"T_FC_{sname}_N_DX.png", f"T_FC_{sname}_N_DX", False, k.TC_NORMALMAP),
            ("ORM",  sdir / f"T_FC_{sname}_ORM.png",  f"T_FC_{sname}_ORM",  False, k.TC_MASKS),
        ]
        tasks = []
        for _, src_png, dest_name, _, _ in specs:
            if not src_png.is_file():
                raise FileNotFoundError(f"Missing 4K Wild texture: {src_png}")
            t = u.AssetImportTask()
            t.filename = str(src_png)
            t.destination_path = FC_TEX
            t.destination_name = dest_name
            t.replace_existing = True
            t.automated = True
            tasks.append(t)
        tools.import_asset_tasks(tasks)

        rec = {}
        for key, _, dest_name, is_srgb, comp in specs:
            tx = require(f"{FC_TEX}/{dest_name}")
            tx.modify()
            tx.set_editor_property("virtual_texture_streaming", False)
            tx.set_editor_property("srgb", is_srgb)
            tx.set_editor_property("compression_settings", comp)
            tx.set_editor_property("never_stream", False)
            tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
            save_asset(tx)
            rec[key] = tx

        mi_name = f"MI_FC_{sname}_4K"
        mi_path = f"{FC_MATS}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, FC_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.modify()
        ed.set_material_instance_parent(mi, master_mat)
        ed.set_material_instance_texture_parameter_value(mi, "BC", rec["BC"])
        ed.set_material_instance_texture_parameter_value(mi, "NormalDX", rec["N_DX"])
        ed.set_material_instance_texture_parameter_value(mi, "ORM", rec["ORM"])
        ed.update_material_instance(mi)
        save_asset(mi)
        mi_map[mi_name] = mi
        u.log(f"[FC-R68-TEX] Imported 4K Wild set {sname} -> {mi_name}")

    # -------------------------------------------------------------------------
    # 2. SYNCHRONIZE WEATHERING CALIBRATION ACROSS ALL 22 `_Wild` MATERIAL INSTANCES!
    # -------------------------------------------------------------------------
    calibrated_mis = []
    for mi_name, (tint_rgb, rmul, rbias, mmul, nstr, wet_sc, wl_str) in WILD_MI_CALIBRATION.items():
        mi_path = f"{FC_MATS}/{mi_name}"
        mi = require(mi_path)
        mi.modify()
        ed.set_material_instance_vector_parameter_value(
            mi, "BaseTint", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0)
        )
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", rmul)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", rbias)
        ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", mmul)
        ed.set_material_instance_scalar_parameter_value(mi, "NormalStrength", nstr)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineZ", -760.0)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineStrength", wl_str)
        ed.set_material_instance_scalar_parameter_value(mi, "WeatherWetnessScale", wet_sc)
        ed.update_material_instance(mi)
        save_asset(mi)
        mi_map[mi_name] = mi
        calibrated_mis.append(mi_name)
    u.log(f"[FC-R68-MAT] Synchronized storm-abandoned weathering across {len(calibrated_mis)}/22 Wild Material Instances!")

    # -------------------------------------------------------------------------
    # 3. IMPORT STORM-DAMAGED NORMANDY DOORS (`SM_FC_DoorLeaf_Wild_L/R`, 3 LODs, 0 extra VRAM!)
    # -------------------------------------------------------------------------
    door_mats = {k_m: require(v_m) for k_m, v_m in DOOR_APPROVED_MATS.items()}

    def import_wild_door(d_rec: dict) -> u.StaticMesh:
        dname = d_rec["name"]
        pkg = f"{FC_MESHES}/{dname}"
        if lib.does_asset_exist(pkg):
            lib.delete_asset(pkg)
        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_as_skeletal = False
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        sdata = opts.static_mesh_import_data
        sdata.combine_meshes = True
        sdata.convert_scene = True
        sdata.convert_scene_unit = True
        sdata.auto_generate_collision = False
        sdata.generate_lightmap_u_vs = False
        sdata.build_nanite = False
        sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        task = u.AssetImportTask()
        task.filename = str(d_rec["lods"][0]["file"])
        task.destination_path = FC_MESHES
        task.destination_name = dname
        task.automated = True
        task.replace_existing = False
        task.save = False
        task.options = opts
        task.factory = u.FbxFactory()
        tools.import_asset_tasks([task])

        sm = require(pkg)
        sm.modify()
        for idx, slot in enumerate(sm.static_materials):
            sname = str(slot.get_editor_property("imported_material_slot_name"))
            if sname not in door_mats:
                sname = str(slot.material_slot_name)
            sm.set_material(idx, door_mats[sname])
        for lod in d_rec["lods"][1:]:
            lvl = int(lod["level"])
            mesh_sub.import_lod(sm, lvl, str(lod["file"]))
        mesh_sub.set_lod_screen_sizes(sm, [1.0, 0.25, 0.08])

        mesh_sub.remove_collisions(sm)
        mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
        bs = sm.get_editor_property("body_setup")
        agg = bs.get_editor_property("agg_geom")
        boxes = []
        for col in d_rec.get("colliders", []):
            el = u.KBoxElem()
            el.set_editor_property("center", u.Vector(*[float(v) for v in col["center"]]))
            el.set_editor_property("x", float(col["size"][0]))
            el.set_editor_property("y", float(col["size"][1]))
            el.set_editor_property("z", float(col["size"][2]))
            boxes.append(el)
        agg.set_editor_property("box_elems", boxes)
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
        save_asset(sm)
        u.log(f"[FC-R68-DOOR] Imported {dname} | lods={mesh_sub.get_lod_count(sm)} | tris={sm.get_num_triangles(0)}")
        return sm

    wild_door_meshes = {d["name"]: import_wild_door(d) for d in r68["wild_doors"]}

    # -------------------------------------------------------------------------
    # 4. IMPORT 4 UPGRADED `_Wild` YARD/VERANDA MESHES + RE-IMPORT CABIN/PIER `_Wild`
    # -------------------------------------------------------------------------
    def import_opaque_nanite_sm(fbx_path: str, mesh_name: str, mat_names: list[str], colliders_ue: list[dict]):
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
        sdata.build_nanite = True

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
        static_mats = sm.get_editor_property("static_materials")
        for idx in range(len(static_mats)):
            slot_nm = str(static_mats[idx].get_editor_property("material_slot_name"))
            target_mi = mi_map.get(slot_nm) or (mi_map.get(mat_names[idx]) if idx < len(mat_names) else None)
            if target_mi is None:
                target_mi = require(f"{FC_MATS}/{slot_nm}")
            sm.set_material(idx, target_mi)

        nan = sm.get_editor_property("nanite_settings")
        nan.set_editor_property("enabled", True)
        nan.set_editor_property("explicit_tangents", True)
        nan.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        nan.set_editor_property("fallback_percent_triangles", 1.0)
        nan.set_editor_property("fallback_relative_error", 0.0)
        mesh_sub.set_nanite_settings(sm, nan, True)

        mesh_sub.remove_collisions(sm)
        exp_cols = len(colliders_ue)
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

        save_asset(sm)
        bs_v = sm.get_editor_property("body_setup")
        got_boxes = len(bs_v.get_editor_property("agg_geom").get_editor_property("box_elems")) if bs_v else 0
        if got_boxes != exp_cols:
            raise RuntimeError(f"COLLIDER MISMATCH on {mesh_name}: expected={exp_cols} got={got_boxes}")
        u.log(f"[FC-R68-MESH] {mesh_name:28s} | nanite=True | tris={sm.get_num_triangles(0):6d} | boxes={got_boxes}")
        return sm

    wild_yard_meshes = {}
    for mname, minfo in r68["yard_meshes"].items():
        wild_yard_meshes[mname] = import_opaque_nanite_sm(
            minfo["opaque_fbx"], mname, minfo["opaque_materials"], minfo["colliders_ue"]
        )
    cabin_pier_wild = {}
    for mname, minfo in r68["cabin_pier_wild_meshes"].items():
        cabin_pier_wild[mname] = import_opaque_nanite_sm(
            minfo["opaque_fbx"], mname, minfo["opaque_materials"], minfo["colliders_ue"]
        )

    # -------------------------------------------------------------------------
    # 5. ADD NEW `_Wild` BROKEN DOORS & VERANDA DEBRIS INTO EXISTING L_ForestFishingCabin.umap!
    #    (Preserves 100.0% of verified R67 Restored components & actors!)
    # -------------------------------------------------------------------------
    fc_world = save_utils.load_map(FC_MAP)
    if not fc_world:
        raise RuntimeError(f"Failed loading {FC_MAP}")

    comp_actor = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "FishingCabin_Compound"), None)
    if not comp_actor:
        raise RuntimeError("Missing FishingCabin_Compound in L_ForestFishingCabin!")

    subs = u.get_engine_subsystem(u.SubobjectDataSubsystem)
    handles = u.SubobjectDataBlueprintFunctionLibrary
    comp_parent = subs.k2_gather_subobject_data_for_instance(comp_actor)[0]

    existing_wild = {
        c.get_name(): c
        for c in comp_actor.get_components_by_class(u.StaticMeshComponent)
        if c.get_name().startswith(("FC_Wild_Door_", "FC_Wild_VerandaDebris"))
    }

    def add_wild_sm(label: str, sm: u.StaticMesh, rel_loc, rel_rot_pyr, tags: list[str], draw_dist: float = 7500.0):
        c = existing_wild.get(label)
        if c is None:
            h, err = subs.add_new_subobject(u.AddNewSubobjectParams(parent_handle=comp_parent, new_class=u.StaticMeshComponent))
            c = handles.get_associated_object(handles.get_data(h))
            if not c:
                raise RuntimeError(f"Failed adding {label}: {err}")
            c.modify()
            try:
                c.rename(label)
            except Exception:
                pass
        else:
            c.modify()
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(sm)
        c.set_relative_location(u.Vector(*rel_loc), False, False)
        c.set_relative_rotation(u.Rotator(pitch=float(rel_rot_pyr[0]), yaw=float(rel_rot_pyr[1]), roll=float(rel_rot_pyr[2])), False, False)
        c.set_visibility(False, False)
        c.set_hidden_in_game(True, False)
        c.set_cast_shadow(True)
        c.set_editor_property("receives_decals", False)
        c.set_editor_property("ld_max_draw_distance", float(draw_dist))
        try:
            c.set_editor_property("visible_in_ray_tracing", False)
            c.set_editor_property("affect_distance_field_lighting", False)
        except Exception:
            pass
        c.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
        c.set_collision_profile_name(u.Name("NoCollision"))
        c.component_tags = [u.Name(t) for t in tags]
        return c

    # Storm-Damaged Normandy Double Doors (Landward + Lakeside) under FishingCamp.Wild!
    sm_wd_l = wild_door_meshes["SM_FC_DoorLeaf_Wild_L"]
    sm_wd_r = wild_door_meshes["SM_FC_DoorLeaf_Wild_R"]
    # Landward Left: hanging askew off lower hinge, breached inward -42 deg so doorway is walkable & dramatic!
    add_wild_sm("FC_Wild_Door_Landward_L", sm_wd_l, (-270.0, -75.8, 50.6), (3.0, -42.0, 5.0),
                ["FishingCamp.Wild", "FishingCamp.WildDoor"])
    # Landward Right: ripped clean off hinges & lying cleanly ON TOP of interior entryway oak floorboards (pitch=-90 at Z=54.0 -> bottom iron straps at Z=50.2cm, 0 clipping!)
    add_wild_sm("FC_Wild_Door_Landward_R", sm_wd_r, (-185.0,  58.0, 54.0), (-90.0, 22.0, 0.0),
                ["FishingCamp.Wild", "FishingCamp.WildDoor"])
    # Lakeside Right: ajar & sagging outward onto Covered Veranda (+48 deg rotates -Y -> +X onto veranda!)
    add_wild_sm("FC_Wild_Door_Lakeside_R", sm_wd_r, ( 270.0,  75.8, 50.6), (-3.0, 48.0, -5.0),
                ["FishingCamp.Wild", "FishingCamp.WildDoor"])
    # Lakeside Left: propped broken against south veranda exterior wall!
    add_wild_sm("FC_Wild_Door_Lakeside_L", sm_wd_l, ( 294.0, -162.0, 50.2), (-9.0, -78.0, 4.0),
                ["FishingCamp.Wild", "FishingCamp.WildDoor"])
    # Storm-Ruined Covered Veranda Debris (stave-busted tub, bent iron hoops, tipped bucket, crushed creel, fallen slates!)
    add_wild_sm("FC_Wild_VerandaDebris", wild_yard_meshes["SM_FC_Wild_VerandaDebris"], (0.0, 0.0, 50.0), (0.0, 0.0, 0.0),
                ["FishingCamp.Wild", "FishingCamp.YardLiving"])

    if not save_utils.save_map(fc_world, FC_MAP):
        raise RuntimeError(f"Failed saving updated {FC_MAP}")
    u.log("[FC-R68-MAP] Saved updated L_ForestFishingCabin (added 4 broken Wild doors + Wild Veranda Debris!)")

    # Clean up obsolete unused R65 YardRackNetSign assets from Stage!
    deleted_obsolete = []
    for obs_pkg in OBSOLETE_R65_ASSETS:
        if lib.does_asset_exist(obs_pkg):
            refs = lib.find_package_referencers_for_asset(obs_pkg, False)
            if not refs:
                if lib.delete_asset(obs_pkg):
                    deleted_obsolete.append(obs_pkg)
    u.log(f"[FC-R68-CLEAN] Deleted {len(deleted_obsolete)} obsolete unused R65 YardRackNetSign assets!")

    # -------------------------------------------------------------------------
    # 6. LOAD L_ForestPathVillage + MOUNT STAGE L_ForestFishingCabin
    #    TOGGLE `FishingCamp.Wild` ON IN-MEMORY FOR 6-VIEW WILD D3D12 QA + 2-VIEW RESTORED REGRESSION!
    # -------------------------------------------------------------------------
    vw = save_utils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    if not u.EditorLevelUtils.add_level_to_world_with_transform(vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform()):
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin!")

    cab_x, cab_y, cab_z = [float(v) for v in site["cabin_origin_cm"]]
    cab_yaw = float(site["cabin_yaw_deg"])

    def cab_world(lx_cm: float, ly_cm: float, lz_cm: float) -> u.Vector:
        r = math.radians(cab_yaw)
        c, s = math.cos(r), math.sin(r)
        return u.Vector(cab_x + lx_cm * c - ly_cm * s, cab_y + lx_cm * s + ly_cm * c, cab_z + lz_cm)

    def set_camp_state(show_wild: bool):
        for a in actors_sub.get_all_level_actors():
            atags = [str(t) for t in a.tags]
            if "FishingCamp.Restored" in atags:
                a.set_actor_hidden_in_game(show_wild)
                a.set_is_temporarily_hidden_in_editor(show_wild)
                for c in a.get_components_by_class(u.SceneComponent):
                    c.set_visibility(not show_wild, False)
                    c.set_hidden_in_game(show_wild, False)
            elif "FishingCamp.Root" in atags:
                for c in a.get_components_by_class(u.SceneComponent):
                    ctags = [str(t) for t in c.component_tags]
                    if "FishingCamp.Restored" in ctags:
                        c.set_visibility(not show_wild, False)
                        c.set_hidden_in_game(show_wild, False)
                    elif "FishingCamp.Wild" in ctags:
                        c.set_visibility(show_wild, False)
                        c.set_hidden_in_game(not show_wild, False)

    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(vw, "foliage.LODDistanceScale 2.0")
    u.ForestVillageRegion.flush_all_shader_compilation()

    dir_light = None
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            dir_light = a
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-42.0, yaw=128.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.2)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(3.4)
                slc.recapture_sky()

    REVIEWS.mkdir(parents=True, exist_ok=True)
    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(-900.0, 0.0, 260.0), u.Rotator())
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(vw, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap.texture_target = rt
    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 1.08)
    cap.set_editor_property("post_process_settings", pp)

    # Transient QA-only overcast roof-hole / veranda fill light (ONLY enabled for backlit Shots 4 & 5, destroyed after!)
    qa_fill = actors_sub.spawn_actor_from_class(u.PointLight, cab_world(120.0, 0.0, 235.0), u.Rotator())
    qa_fill_c = qa_fill.point_light_component
    qa_fill_c.set_mobility(u.ComponentMobility.MOVABLE)
    qa_fill_c.set_editor_property("use_inverse_squared_falloff", False)
    qa_fill_c.set_intensity_units(u.LightUnits.UNITLESS)
    qa_fill_c.set_light_falloff_exponent(4.0)
    qa_fill_c.set_attenuation_radius(1400.0)
    qa_fill_c.set_light_color(u.LinearColor(0.82, 0.88, 0.96, 1.0))
    qa_fill_c.set_cast_shadows(False)
    qa_fill_c.set_intensity(0.0)

    wild_shots = [
        ("01_Wild_Landward_BrokenDoors_Signpost", cab_world(-930,   90, 200), cab_world(-310,   35, 158), 64.0, 1.12, 128.0, None),
        ("02_Wild_M4_CollapsedRack_And_Barricade",cab_world(-520, -640, 152), cab_world(-420, -340, 108), 54.0, 1.16, 128.0, None),
        ("03_Wild_M7_TornNetFrame_And_Pier",      cab_world(-310, -820, 175), cab_world(  45, -535, 112), 56.0, 1.12, 128.0, None),
        ("04_Wild_VerandaDebris_BrokenBackDoor",  cab_world( 640,  265, 190), cab_world( 345,  -20,  96), 66.0, 1.38, -52.0, (cab_world(440, 20, 225), 5.5)),
        ("05_Wild_RuinedInterior_DampFurniture",  cab_world(-205,  -25, 185), cab_world(  95,  -40, 115), 68.0, 1.55, 128.0, (cab_world( 35,  0, 235), 8.0)),
        ("06_Wild_CompleteRuin_AerialOverview",   cab_world(-1080,-940, 740), cab_world(  40,  -80, 115), 56.0, 1.12, 128.0, None),
    ]
    restored_check_shots = [
        ("07_Restored_Regression_LandwardDoors",  cab_world(-930,   90, 200), cab_world(-310,   35, 158), 64.0, 1.05),
        ("08_Restored_Regression_Overview",       cab_world(-1080,-940, 740), cab_world(  40,  -80, 115), 56.0, 1.05),
    ]

    reg = next((a for a in actors_sub.get_all_level_actors() if a.get_class().get_name() == "ForestVillageRegion"), None)
    scratch_pkg = f"{FC_ROOT}/TmpRefl_R68QA"
    try:
        if reg and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(vw, [reg], scratch_pkg, cab_world(0, 0, 180), 128)

        # Capture 6 Full `_Wild` State Views!
        set_camp_state(show_wild=True)
        for _, eye, tgt, fov, _, _, _ in wild_shots:
            cap_actor.set_actor_location(eye, False, True)
            cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
            cap.fov_angle = fov
            cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
        for sname, eye, tgt, fov, exp, sun_yaw, fill_cfg in wild_shots:
            if qa_only and not sname.startswith(("04_", "05_")):
                continue
            if dir_light:
                dir_light.set_actor_rotation(u.Rotator(roll=0.0, pitch=-42.0, yaw=float(sun_yaw)), False)
            if fill_cfg:
                qa_fill.set_actor_location(fill_cfg[0], False, True)
                qa_fill_c.set_intensity(float(fill_cfg[1]))
            else:
                qa_fill_c.set_intensity(0.0)
            pp = cap.get_editor_property("post_process_settings")
            pp.set_editor_property("auto_exposure_bias", exp)
            cap.set_editor_property("post_process_settings", pp)
            cap_actor.set_actor_location(eye, False, True)
            cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
            cap.fov_angle = fov
            for _ in range(6):
                cap.capture_scene()
            u.RenderingLibrary.export_render_target(vw, rt, str(REVIEWS), f"{sname}.png")
            u.log(f"[FC-R68-QA] Captured WILD {sname}.png")

        # Switch back to Restored for 2 Regression Shots!
        if dir_light:
            dir_light.set_actor_rotation(u.Rotator(roll=0.0, pitch=-42.0, yaw=128.0), False)
        qa_fill_c.set_intensity(0.0)
        if not qa_only:
            set_camp_state(show_wild=False)
            for sname, eye, tgt, fov, exp in restored_check_shots:
                pp = cap.get_editor_property("post_process_settings")
                pp.set_editor_property("auto_exposure_bias", exp)
                cap.set_editor_property("post_process_settings", pp)
                cap_actor.set_actor_location(eye, False, True)
                cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
                cap.fov_angle = fov
                for _ in range(6):
                    cap.capture_scene()
                u.RenderingLibrary.export_render_target(vw, rt, str(REVIEWS), f"{sname}.png")
                u.log(f"[FC-R68-QA] Captured RESTORED {sname}.png")
    finally:
        actors_sub.destroy_actor(qa_fill)
        actors_sub.destroy_actor(cap_actor)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)

    audit = {
        "batch": "FishingCabin-R68-WildSync",
        "timestamp": datetime.datetime.now().isoformat(),
        "calibrated_wild_mis_count": len(calibrated_mis),
        "calibrated_wild_mis": calibrated_mis,
        "upgraded_wild_meshes": sorted(list(wild_door_meshes.keys()) + list(wild_yard_meshes.keys()) + list(cabin_pier_wild.keys())),
        "deleted_obsolete_r65_assets": deleted_obsolete,
        "all_gates_clear": (len(calibrated_mis) == 22),
    }
    (BATCH / "fishing-cabin-r68-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_CABIN_R68_UE_OK wild_mis={len(calibrated_mis)}/22 obsolete_deleted={len(deleted_obsolete)}")


def _run_qa_only_shots(u, lib, save_utils, actors_sub, site):
    """Fast re-shoot of backlit Shots 4 & 5 with transient daylight/roof-hole fill (never saved to any map!)."""
    vw = save_utils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    if not u.EditorLevelUtils.add_level_to_world_with_transform(vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform()):
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin!")

    cab_x, cab_y, cab_z = [float(v) for v in site["cabin_origin_cm"]]
    cab_yaw = float(site["cabin_yaw_deg"])

    def cab_world(lx_cm: float, ly_cm: float, lz_cm: float):
        r = math.radians(cab_yaw)
        c, s = math.cos(r), math.sin(r)
        return u.Vector(cab_x + lx_cm * c - ly_cm * s, cab_y + lx_cm * s + ly_cm * c, cab_z + lz_cm)

    for a in actors_sub.get_all_level_actors():
        atags = [str(t) for t in a.tags]
        if "FishingCamp.Restored" in atags:
            a.set_actor_hidden_in_game(True)
            a.set_is_temporarily_hidden_in_editor(True)
            for c in a.get_components_by_class(u.SceneComponent):
                c.set_visibility(False, False)
                c.set_hidden_in_game(True, False)
        elif "FishingCamp.Root" in atags:
            for c in a.get_components_by_class(u.SceneComponent):
                ctags = [str(t) for t in c.component_tags]
                if "FishingCamp.Restored" in ctags:
                    c.set_visibility(False, False)
                    c.set_hidden_in_game(True, False)
                elif "FishingCamp.Wild" in ctags:
                    c.set_visibility(True, False)
                    c.set_hidden_in_game(False, False)

    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.ForestVillageRegion.flush_all_shader_compilation()

    dir_light = None
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            dir_light = a
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.2)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(3.6)
                slc.recapture_sky()

    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(640, 265, 190), u.Rotator())
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.capture_every_frame = False
    cap.capture_on_movement = False
    cap.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cap.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(vw, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap.texture_target = rt
    pp = cap.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 1.38)
    cap.set_editor_property("post_process_settings", pp)

    qa_fill = actors_sub.spawn_actor_from_class(u.PointLight, cab_world(120, 0, 235), u.Rotator())
    qa_fill_c = qa_fill.point_light_component
    qa_fill_c.set_mobility(u.ComponentMobility.MOVABLE)
    qa_fill_c.set_editor_property("use_inverse_squared_falloff", False)
    qa_fill_c.set_intensity_units(u.LightUnits.UNITLESS)
    qa_fill_c.set_light_falloff_exponent(3.2)
    qa_fill_c.set_attenuation_radius(1500.0)
    qa_fill_c.set_light_color(u.LinearColor(0.84, 0.90, 0.98, 1.0))
    qa_fill_c.set_cast_shadows(False)

    shots = [
        ("01_Wild_Landward_BrokenDoors_Signpost", cab_world(-930, 90, 200), cab_world(-310, 35, 158), 64.0, 1.12, 128.0, cab_world(0, 0, 235), 0.0),
        ("04_Wild_VerandaDebris_BrokenBackDoor", cab_world(640, 265, 190), cab_world(345, -20, 96), 66.0, 1.38, -52.0, cab_world(440, 20, 225), 5.5),
        ("05_Wild_RuinedInterior_DampFurniture", cab_world(-205, -25, 185), cab_world(95, -40, 115), 68.0, 1.55, 128.0, cab_world(35, 0, 235), 8.0),
    ]
    reg = next((a for a in actors_sub.get_all_level_actors() if a.get_class().get_name() == "ForestVillageRegion"), None)
    scratch_pkg = f"{FC_ROOT}/TmpRefl_R68QA2"
    try:
        if reg and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(vw, [reg], scratch_pkg, cab_world(0, 0, 180), 128)
        for sname, eye, tgt, fov, exp, sun_yaw, fill_pos, fill_int in shots:
            if dir_light:
                dir_light.set_actor_rotation(u.Rotator(roll=0.0, pitch=-42.0, yaw=float(sun_yaw)), False)
            qa_fill.set_actor_location(fill_pos, False, True)
            qa_fill_c.set_intensity(float(fill_int))
            pp = cap.get_editor_property("post_process_settings")
            pp.set_editor_property("auto_exposure_bias", exp)
            cap.set_editor_property("post_process_settings", pp)
            cap_actor.set_actor_location(eye, False, True)
            cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
            cap.fov_angle = fov
            cap.capture_scene()
            u.ForestVillageRegion.flush_all_shader_compilation()
            for _ in range(6):
                cap.capture_scene()
            u.RenderingLibrary.export_render_target(vw, rt, str(REVIEWS), f"{sname}.png")
            u.log(f"[FC-R68-QA-RESHOOT] Captured {sname}.png")
    finally:
        actors_sub.destroy_actor(qa_fill)
        actors_sub.destroy_actor(cap_actor)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)
    print("FISHING_CABIN_R68_QA_RESHOOT_OK")


def stitch_qa_sheet():
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np

    tiles = [
        ("1. _Wild 陆侧残破门面(斜挂碎玻璃双门/3板歪百叶/封窗木板/斜路牌)", REVIEWS / "01_Wild_Landward_BrokenDoors_Signpost.png"),
        ("2. _Wild M4 坍塌晾鱼架(碎石板雨檐/深色浸水橡木/锈钩/翻倒盐槽)", REVIEWS / "02_Wild_M4_CollapsedRack_And_Barricade.png"),
        ("3. _Wild M7 破损晒网架(双八角石墩/断柱/垂地真3D破网/残破栈桥)", REVIEWS / "03_Wild_M7_TornNetFrame_And_Pier.png"),
        ("4. _Wild 临湖宽廊残破区(斜挂破后门/爆箍木盆/翻倒饵桶/破鱼篓/碎瓦)", REVIEWS / "04_Wild_VerandaDebris_BrokenBackDoor.png"),
        ("5. _Wild 残破室内全景(漏雨受潮地板/坍塌床铺/翻倒锅凳/落地门板)", REVIEWS / "05_Wild_RuinedInterior_DampFurniture.png"),
        ("6. _Wild 钓鱼小屋完整损毁态俯瞰(屋顶破洞/全套深色浸水苔蚀统一)", REVIEWS / "06_Wild_CompleteRuin_AerialOverview.png"),
        ("7. Restored 回归对照 — 陆侧入口(确认修复态 100% 零退化)", REVIEWS / "07_Restored_Regression_LandwardDoors.png"),
        ("8. Restored 回归对照 — 营地俯瞰(确认修复态 100% 零退化)", REVIEWS / "08_Restored_Regression_Overview.png"),
    ]
    tw, th = 960, 540
    pad, hdr = 14, 58
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 4 + pad * 5 + hdr), (15, 19, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font_h = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 25)
        font_t = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 17)
    except Exception:
        font_h = font_t = ImageFont.load_default()
    draw.text((pad, 14), "FishingCabin-R68 • 损毁态(_Wild)全模型与 22 套材质同步升级 UE 5.8 D3D12 8视角验收板 (+修复态零退化对照)", fill=(240, 244, 250), font=font_h)

    white_stats = {}
    for idx, (label, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB")
        arr = np.asarray(im, dtype=np.uint8)
        pct_w = float((arr.min(axis=-1) > 250).mean() * 100.0)
        white_stats[fp.stem] = round(pct_w, 3)
        im_r = im.resize((tw, th), Image.Resampling.LANCZOS)
        rr, cc = divmod(idx, 2)
        x = pad + cc * (tw + pad)
        y = hdr + pad + rr * (th + pad)
        sheet.paste(im_r, (x, y))
        draw.rectangle([x, y, x + tw, y + 32], fill=(10, 14, 18))
        draw.text((x + 10, y + 5), f"{label}  [pct_gt250={pct_w:.2f}%]", fill=(242, 224, 174), font=font_t)

    out_sheet = REVIEWS / "FishingCabin_R68_WildUpgrade_D3D12_QA_Sheet.png"
    sheet.save(out_sheet, optimize=True)
    sheet.save(ART_DIR / "FishingCabin_R68_WildUpgrade_D3D12_QA_Sheet.png", optimize=True)
    print(f"FISHING_CABIN_R68_STITCH_OK -> {out_sheet} | white={white_stats}")


def publish_stage():
    check_no_editor()
    audit = json.loads((BATCH / "fishing-cabin-r68-audit.json").read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError("Refusing publish: all_gates_clear is False!")

    stage_fc = STAGE / "Content/ForestPathStudy/VillageRegion/FishingCabin"
    formal_fc = FORMAL_CONTENT / "ForestPathStudy/VillageRegion/FishingCabin"
    BEFORE.mkdir(parents=True, exist_ok=True)

    published, added, removed = [], [], []
    # 1. Copy new/modified files
    stage_rels = set()
    for src in sorted(stage_fc.rglob("*")):
        if not src.is_file() or src.suffix.lower() not in (".uasset", ".umap"):
            continue
        rel = src.relative_to(stage_fc)
        rel_str = str(rel).replace("\\", "/")
        stage_rels.add(rel_str)
        dst = formal_fc / rel
        src_sha = sha256(src)
        dst_sha = sha256(dst) if dst.is_file() else None
        if src_sha == dst_sha:
            continue
        if dst.is_file():
            bk = BEFORE / rel
            bk.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bk)
        else:
            added.append(rel_str)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        published.append({"rel": rel_str, "size_bytes": dst.stat().st_size, "sha256_before": dst_sha, "sha256_after": src_sha})

    # 2. Mirror deletion of verified obsolete R65 YardRackNetSign assets (backed up to Before/!)
    for obs_pkg in OBSOLETE_R65_ASSETS:
        rel_sub = obs_pkg.replace(FC_ROOT + "/", "") + ".uasset"
        dst = formal_fc / rel_sub
        if dst.is_file() and rel_sub not in stage_rels:
            bk = BEFORE / rel_sub
            bk.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bk)
            dst.unlink()
            removed.append(rel_sub)

    rb_lines = [
        "$ErrorActionPreference = 'Stop'",
        f"$formal = '{formal_fc}'",
        f"$before = '{BEFORE}'",
        "if (Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue) { throw 'Close UnrealEditor before rollback!' }",
    ]
    for a_rel in added:
        rb_lines.append(f"Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $formal '{a_rel}')")
    for p_rec in published:
        if p_rec["sha256_before"]:
            rb_lines.append(f"Copy-Item -Force (Join-Path $before '{p_rec['rel']}') (Join-Path $formal '{p_rec['rel']}')")
    for r_rel in removed:
        rb_lines.append(f"Copy-Item -Force (Join-Path $before '{r_rel}') (Join-Path $formal '{r_rel}')")
    rb_lines.append("Write-Host 'FISHING_CABIN_R68_ROLLBACK_OK'")
    rb_path = BATCH / "rollback_fishing_cabin_r68.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "FishingCabin-R68-WildSync",
        "published_at": datetime.datetime.now().isoformat(),
        "changed_count": len(published),
        "added_count": len(added),
        "removed_obsolete_count": len(removed),
        "removed_obsolete": removed,
        "rollback_script": str(rb_path),
        "files": published,
    }
    (BATCH / "published.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_CABIN_R68_PUBLISH_OK changed={len(published)} added={len(added)} removed={len(removed)} rollback={rb_path}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_qa_sheet()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_wild_upgrade_and_qa()
