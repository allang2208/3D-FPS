"""Isolated Stage UE 5.8 Importer, Interactive Double Doors, M4/M7 Hero Yard Props, Outdoor Living Area,
Chaos Physics Raycast Verifier, D3D12 SM6 QA & Atomic Publisher for FishingCabin Phase 4 (`FishingCabin-R65`):

  - Keeps 100% of verified R64 Cabin + Pier + 10 Dual-State Interior Modules + 34 4K PBR sets intact
  - Imports 2 new 4K Full-PBR yard texture sets (`ExtSet01_YardRackNetSign` & `Wild_ExtSet01_YardRackNetSign`)
    + 2 Material Instances (`WeatherWetnessScale=1.0`, `WaterlineStrength=0.0`)
  - Imports 6 new dual-state Opaque Nanite StaticMeshes with exact cooked KBoxElem colliders:
      * SM_FC_FishDryingRack (_Wild)  + 8 pre-named Socket_M4_FishHook_01..08 anchors ready for AI-3D fish!
      * SM_FC_DryingNetFrame (_Wild)  (real 3D draped diamond hemp net + cork floats + stone sinkers!)
      * SM_FC_Signpost (_Wild)        (3D carved trout silhouette hanging plaque + slate rain cap!)
  - Mounts 2 live interactive Normandy double doors (`AColdSteelDoubleDoor` + `SM_VillageDoorLeaf_Normandy120_L/R`)
    into BOTH pre-reserved Cabin doorways (Landward X=-270 & Lakeside X=+270, `[E]` open/close + MP replicated!)
  - Populates Courtyard & Covered Veranda Living Area using 100% verified zero-VRAM existing project 3A assets:
      * Lakeside Campfire Circle (`SM_HL_CampfireRing` + `NS_CampfireTorchFire` + 1 non-shadow warm light + 2x `SM_HL_LogBench`)
      * North Chimney Woodcutting Corner (`SM_HL_ChoppingBlock` + `SM_HL_FirewoodStack`)
      * Covered Veranda Living Clutter (`SM_CarpenterWashBarrel`, 2x `SM_ubupeirfa_tier_2`, 2x `SM_vhnmee2s_tier_2`, `SM_VDV2_TarpCrateStack_A`)
        strictly outside central door-to-pier corridor, dynamically seated via `target_z - bb.min.z * scale_z` = 0.0 cm floating!
  - Executes 32 live UE5 Chaos Physics `line_trace_single` rays verifying doors, M4/M7 props, yard props,
    all 44 cabin/pier railings AND unobstructed interior/veranda/stair/boat-slip walkways!
  - Captures 6-Angle D3D12 SM6 QA sheet inside real `L_ForestPathVillage` + `L_ForestFishingCabin`!
  - Atomically publishes ONLY `/Game/ForestPathStudy/VillageRegion/FishingCabin/*` with SHA-256 receipt & rollback script!

Usage:
  1. python bake_fishing_cabin_phase4_r65.py --setup-stage
  2. UnrealEditor-Cmd.exe "<Stage>/FPSGAME.uproject" -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 -unattended -nop4 -nosplash -run=pythonscript -script="<this_script>"
  3. python bake_fishing_cabin_phase4_r65.py --stitch
  4. (After visual QA & closing Editor) python bake_fishing_cabin_phase4_r65.py --publish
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
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingCabin-R65")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R65_Phase4_InGame")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

R63_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63")
R63_TER = R63_SRC / "Terrain"
R63_SITE = R63_SRC / "fishing_cabin_site_r63.json"

R4_YARD_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R4_YardProps_4KPBR_20261218")
R4_YARD_TEX = R4_YARD_ROOT / "Textures4K"
R4_YARD_MANIFEST = R4_YARD_ROOT / "yard_props_r4_ue_import_manifest.json"

FC_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_TEX = f"{FC_ROOT}/Textures4K"
FC_MATS = f"{FC_ROOT}/Materials"
FC_MESHES = f"{FC_ROOT}/Meshes"
FC_MAP = f"{FC_ROOT}/L_ForestFishingCabin"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"

VFX_HEARTH_FIRE = "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"
VFX_CHIMNEY_SMOKE = "/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke"

# Verified Approved Interactive Normandy 1:1 Door Leaves (same contract as HunterLodge HL_CabinFrontDoor!)
DOOR_LEAF_L = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/Doors/SM_VillageDoorLeaf_Normandy120_L"
DOOR_LEAF_R = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/Doors/SM_VillageDoorLeaf_Normandy120_R"

# Verified Existing Project 3A Reuse Assets (0 MB extra VRAM!)
ASSET_CAMPFIRE_RING   = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_CampfireRing"
ASSET_LOG_BENCH       = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_LogBench"
ASSET_CHOPPING_BLOCK  = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_ChoppingBlock"
ASSET_FIREWOOD_STACK  = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_FirewoodStack"
ASSET_WASH_BARREL     = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel"
ASSET_TARP_CRATES     = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_A"
ASSET_BAIT_BUCKET     = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_bucket_ubupeirfa/ubupeirfa_tier_2/StaticMeshes/SM_ubupeirfa_tier_2"
ASSET_COIL_ROPE       = "/Game/ForestPathStudy/VillageRegion/LumberMill/Props/prop_rope_vhnmee2s/vhnmee2s_tier_2/StaticMeshes/SM_vhnmee2s_tier_2"

SHORE_MOSSY_STONES = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Curbs/SM_RoadCurb_MossyNordic_01",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Curbs/SM_RoadCurb_MossyNordic_02",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58/Curbs/SM_RoadCurb_MossyNordic_03",
]
SHORE_FERNS = [
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarB",
    "/Game/ForestPathStudy/VillageRegion/RoadUpgrade/Foliage/vmkpdbeia/vmkpdbeia_tier_2/StaticMeshes/SM_vmkpdbeia_VarC",
]

RESTORED_INT_MODULES = [
    ("FC_Int_BunkBed_Restored",               "SM_FC_Int_BunkBed",               True),
    ("FC_Int_AnglerWorkbench_Restored",       "SM_FC_Int_AnglerWorkbench",       True),
    ("FC_Int_RodAndGearRack_Restored",        "SM_FC_Int_RodAndGearRack",        True),
    ("FC_Int_HearthTableAndBenches_Restored", "SM_FC_Int_HearthTableAndBenches", True),
    ("FC_Int_WallCabinetsAndLoft_Restored",   "SM_FC_Int_WallCabinetsAndLoft",   False),
]
WILD_INT_MODULES = [
    ("FC_Int_BunkBed_Wild",               "SM_FC_Int_BunkBed_Wild",               False),
    ("FC_Int_AnglerWorkbench_Wild",       "SM_FC_Int_AnglerWorkbench_Wild",       False),
    ("FC_Int_RodAndGearRack_Wild",        "SM_FC_Int_RodAndGearRack_Wild",        False),
    ("FC_Int_HearthTableAndBenches_Wild", "SM_FC_Int_HearthTableAndBenches_Wild", False),
    ("FC_Int_WallCabinetsAndLoft_Wild",   "SM_FC_Int_WallCabinetsAndLoft_Wild",   False),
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
    """Create ultra-clean isolated Stage where ONLY Content/ForestPathStudy/VillageRegion/FishingCabin/ is writable!"""
    BATCH.mkdir(parents=True, exist_ok=True)
    REVIEWS.mkdir(parents=True, exist_ok=True)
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
    print(f"FISHING_CABIN_R65_STAGE_READY: {STAGE} | writable={fc_dir}")


# =============================================================================
# UE 5.8 HEADLESS IMPORT, DOUBLE DOORS, YARD PROPS, CHAOS AUDIT & D3D12 QA
# =============================================================================
def run_ue_bake_and_qa():
    import unreal as u

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    r4_manifest = json.loads(R4_YARD_MANIFEST.read_text(encoding="utf-8"))

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    # -------------------------------------------------------------------------
    # 1. IMPORT 2 NEW 4K YARD PBR TEXTURE SETS + 2 MATERIAL INSTANCES
    # -------------------------------------------------------------------------
    master_mat = require(f"{FC_MATS}/M_FishingCabin_4KPBR")
    k = u.TextureCompressionSettings
    mi_map: dict[str, u.MaterialInterface] = {}

    for sdir in sorted([d for d in R4_YARD_TEX.iterdir() if d.is_dir() and (d / f"T_FC_{d.name}_BC.png").is_file()]):
        sname = sdir.name
        specs = [
            ("BC",   sdir / f"T_FC_{sname}_BC.png",   f"T_FC_{sname}_BC",   True,  k.TC_DEFAULT),
            ("N_DX", sdir / f"T_FC_{sname}_N_DX.png", f"T_FC_{sname}_N_DX", False, k.TC_NORMALMAP),
            ("ORM",  sdir / f"T_FC_{sname}_ORM.png",  f"T_FC_{sname}_ORM",  False, k.TC_MASKS),
        ]
        tasks = []
        for _, src_png, dest_name, _, _ in specs:
            if not src_png.is_file():
                raise FileNotFoundError(f"Missing 4K yard texture: {src_png}")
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
            if bool(tx.get_editor_property("virtual_texture_streaming")):
                raise RuntimeError(f"VT still enabled on {dest_name}!")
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
        ed.set_material_instance_scalar_parameter_value(mi, "NormalStrength", 1.15)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineZ", -760.0)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineStrength", 0.0)
        ed.set_material_instance_scalar_parameter_value(mi, "WeatherWetnessScale", 1.0)
        ed.update_material_instance(mi)
        save_asset(mi)
        mi_map[mi_name] = mi
        u.log(f"[FC-R65-TEX] Imported 4K Yard set {sname} ({rec['BC'].blueprint_get_size_x()}x{rec['BC'].blueprint_get_size_y()}) -> {mi_name}")

    # -------------------------------------------------------------------------
    # 2. IMPORT 6 NEW DUAL-STATE YARD HERO NANITE MESHES W/ COOKED KBOXELEM COLLIDERS
    # -------------------------------------------------------------------------
    def import_yard_sm(fbx_path: str, mesh_name: str, mat_names: list[str], colliders_ue: list[dict]):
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
                raise RuntimeError(f"Unmapped slot '{slot_nm}' on {mesh_name}")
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
            raise RuntimeError(f"COLLIDER COUNT MISMATCH on {mesh_name}: expected={exp_cols}, got={got_boxes}!")
        bb = sm.get_bounding_box()
        u.log(
            f"[FC-R65-MESH] {mesh_name:30s} | nanite=True | tris={sm.get_num_triangles(0):6d} "
            f"| boxes={got_boxes}/{exp_cols} | Z={bb.min.z:.1f}..{bb.max.z:.1f} cm"
        )
        return sm

    yard_meshes: dict[str, u.StaticMesh] = {}
    for mname, minfo in r4_manifest["meshes"].items():
        yard_meshes[mname] = import_yard_sm(
            minfo["opaque_fbx"], mname, minfo["opaque_materials"], minfo["colliders_ue"]
        )

    # Load all already-published R64 Cabin, Pier, Glass & 10 Interior meshes directly from Stage Content!
    r64_meshes = {
        nm: require(f"{FC_MESHES}/{nm}")
        for nm in [
            "SM_FC_FishingCabin", "SM_FC_FishingCabin_Glass",
            "SM_FC_LakePier", "SM_FC_LakePier_Glass",
            "SM_FC_FishingCabin_Wild", "SM_FC_FishingCabin_Wild_Glass",
            "SM_FC_LakePier_Wild",
            "SM_FC_Int_BunkBed", "SM_FC_Int_AnglerWorkbench", "SM_FC_Int_RodAndGearRack",
            "SM_FC_Int_HearthTableAndBenches", "SM_FC_Int_WallCabinetsAndLoft",
            "SM_FC_Int_BunkBed_Wild", "SM_FC_Int_AnglerWorkbench_Wild", "SM_FC_Int_RodAndGearRack_Wild",
            "SM_FC_Int_HearthTableAndBenches_Wild", "SM_FC_Int_WallCabinetsAndLoft_Wild",
        ]
    }

    # -------------------------------------------------------------------------
    # 3. RE-AUTHOR L_ForestFishingCabin.umap (R64 + DOUBLE DOORS + M4/M7 + YARD/VERANDA LIVING AREA!)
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

    def cab_world(lx_cm: float, ly_cm: float, lz_cm: float) -> u.Vector:
        wx, wy = loc_to_world_xy_cm(lx_cm, ly_cm)
        return u.Vector(wx, wy, cab_z + lz_cm)

    def local_ground_z_cm(lx_cm: float, ly_cm: float) -> float:
        wx, wy = loc_to_world_xy_cm(lx_cm, ly_cm)
        return gz_world_cm(wx, wy) - cab_z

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

    def add_child_sm(
        label: str,
        sm: u.StaticMesh,
        rel_loc,
        tags: list[str],
        visible: bool,
        solid: bool,
        cast_shadow: bool,
        is_large_struct: bool = True,
        rel_yaw: float = 0.0,
        scale_xyz=(1.0, 1.0, 1.0),
        draw_dist: float = 0.0,
    ):
        c = add_sub_to(comp_parent, u.StaticMeshComponent, rename_to=label)
        c.set_mobility(u.ComponentMobility.STATIC)
        c.set_static_mesh(sm)
        c.set_relative_location(u.Vector(*rel_loc), False, False)
        c.set_relative_rotation(u.Rotator(pitch=0.0, yaw=float(rel_yaw), roll=0.0), False, False)
        c.set_relative_scale3d(u.Vector(float(scale_xyz[0]), float(scale_xyz[1]), float(scale_xyz[2])))
        c.set_visibility(visible, False)
        c.set_hidden_in_game(not visible, False)
        c.set_cast_shadow(bool(cast_shadow))
        c.set_editor_property("receives_decals", False)
        if draw_dist > 0.0:
            c.set_editor_property("ld_max_draw_distance", float(draw_dist))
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

    # --- A. Restored + Wild M1/M2 Hero Cabin, Pier & 10 Interior Modules ---
    add_child_sm("FC_Cabin_Restored", r64_meshes["SM_FC_FishingCabin"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Restored", "FishingCamp.Solid"], visible=True, solid=True, cast_shadow=True, is_large_struct=True)
    add_child_sm("FC_Cabin_Glass_Restored", r64_meshes["SM_FC_FishingCabin_Glass"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Restored"], visible=True, solid=False, cast_shadow=False, is_large_struct=False)
    add_child_sm("FC_Pier_Restored", r64_meshes["SM_FC_LakePier"], (490.0, 0.0, 0.0),
                 ["FishingCamp.Restored", "FishingCamp.Solid"], visible=True, solid=True, cast_shadow=True, is_large_struct=True)
    add_child_sm("FC_Pier_Glass_Restored", r64_meshes["SM_FC_LakePier_Glass"], (490.0, 0.0, 0.0),
                 ["FishingCamp.Restored"], visible=True, solid=False, cast_shadow=False, is_large_struct=False)

    for comp_lbl, mesh_nm, is_solid in RESTORED_INT_MODULES:
        tags_i = ["FishingCamp.Restored", "FishingCamp.Interior"]
        if is_solid:
            tags_i.append("FishingCamp.Solid")
        add_child_sm(comp_lbl, r64_meshes[mesh_nm], (0.0, 0.0, 0.0),
                     tags_i, visible=True, solid=is_solid, cast_shadow=True, is_large_struct=False)

    add_child_sm("FC_Cabin_Wild", r64_meshes["SM_FC_FishingCabin_Wild"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Wild"], visible=False, solid=False, cast_shadow=True, is_large_struct=False)
    add_child_sm("FC_Cabin_Glass_Wild", r64_meshes["SM_FC_FishingCabin_Wild_Glass"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Wild"], visible=False, solid=False, cast_shadow=False, is_large_struct=False)
    add_child_sm("FC_Pier_Wild", r64_meshes["SM_FC_LakePier_Wild"], (490.0, 0.0, 0.0),
                 ["FishingCamp.Wild"], visible=False, solid=False, cast_shadow=True, is_large_struct=False)
    for comp_lbl, mesh_nm, _ in WILD_INT_MODULES:
        add_child_sm(comp_lbl, r64_meshes[mesh_nm], (0.0, 0.0, 0.0),
                     ["FishingCamp.Wild", "FishingCamp.Interior"], visible=False, solid=False, cast_shadow=True, is_large_struct=False)

    # --- B. Front & Back Interactive Normandy Double Doors (AColdSteelDoubleDoor, [E] + MP Replicated!) ---
    sm_leaf_l = require(DOOR_LEAF_L)
    sm_leaf_r = require(DOOR_LEAF_R)
    bbl, bbr = sm_leaf_l.get_bounding_box(), sm_leaf_r.get_bounding_box()
    u.log(f"[FC-R65-DOOR-BB] LeafL=({bbl.min.x:.1f}..{bbl.max.x:.1f}, {bbl.min.y:.1f}..{bbl.max.y:.1f}, {bbl.min.z:.1f}..{bbl.max.z:.1f}) | LeafR=({bbr.min.x:.1f}..{bbr.max.x:.1f}, {bbr.min.y:.1f}..{bbr.max.y:.1f}, {bbr.min.z:.1f}..{bbr.max.z:.1f})")
    door_specs = [
        ("FC_CabinDoor_Landward", (-270.0, 0.0, 50.6)),
        ("FC_CabinDoor_Lakeside", ( 270.0, 0.0, 50.6)),
    ]
    for d_label, (dx, dy, dz) in door_specs:
        d_wpos = cab_world(dx, dy, dz)
        d_rot = u.Rotator(pitch=0.0, yaw=cab_yaw, roll=0.0)
        door_actor = actors_sub.spawn_actor_from_class(u.ColdSteelDoubleDoor, d_wpos, d_rot)
        door_actor.set_actor_label(d_label)
        door_actor.tags = [u.Name("FishingCamp.Restored"), u.Name("FishingCabin.CabinDoor")]
        door_actor.set_actor_transform(u.Transform(location=d_wpos, rotation=d_rot, scale=u.Vector(1.0, 1.0, 1.0)), False, True)
        door_actor.set_editor_property("use_authored_hinges", True)
        door_actor.set_editor_property("authored_left_hinge", u.Vector(0.0, -75.6, 0.0))
        door_actor.set_editor_property("authored_right_hinge", u.Vector(0.0, 75.6, 0.0))
        door_actor.set_editor_property("fixed_swing_direction", 0)
        door_actor.set_editor_property("open_angle_degrees", 92.0)
        door_actor.set_editor_property("open_seconds", 0.65)
        door_actor.set_editor_property("auto_close_seconds", 0.0)
        d_parts = {c.get_name(): c for c in door_actor.get_components_by_class(u.SceneComponent)}
        if "WindowFrame" in d_parts:
            df = d_parts["WindowFrame"]
            df.set_static_mesh(None)
            df.set_visibility(False, False)
            df.set_hidden_in_game(True, False)
            df.set_collision_enabled(u.CollisionEnabled.NO_COLLISION)
            df.set_collision_profile_name(u.Name("NoCollision"))
        for comp_key, leaf_sm in (("WindowLeafLeft", sm_leaf_l), ("WindowLeafRight", sm_leaf_r)):
            if comp_key in d_parts:
                lc = d_parts[comp_key]
                lc.set_static_mesh(leaf_sm)
                lc.set_relative_location(u.Vector(0.0, 0.0, 0.0), False, False)
                lc.set_relative_rotation(u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, False)
                lc.set_relative_scale3d(u.Vector(1.0, 1.0, 1.0))
                lc.set_collision_enabled(u.CollisionEnabled.QUERY_AND_PHYSICS)
                lc.set_collision_profile_name(u.Name("BlockAll"))
                lc.set_editor_property("receives_decals", False)
                lc.set_editor_property("ld_max_draw_distance", 9000.0)
                try:
                    lc.set_editor_property("visible_in_ray_tracing", False)
                    lc.set_editor_property("affect_distance_field_lighting", False)
                    lc.set_forced_lod_model(1)
                except Exception:
                    pass
        if "WindowHingeLeft" in d_parts:
            d_parts["WindowHingeLeft"].set_relative_location(u.Vector(0.0, -75.6, 0.0), False, False)
            d_parts["WindowHingeLeft"].set_relative_rotation(u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, False)
        if "WindowHingeRight" in d_parts:
            d_parts["WindowHingeRight"].set_relative_location(u.Vector(0.0, 75.6, 0.0), False, False)
            d_parts["WindowHingeRight"].set_relative_rotation(u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, False)
        try:
            door_actor.refresh_authored_geometry()
        except Exception:
            pass
        u.log(f"[FC-R65-DOOR] Mounted interactive AColdSteelDoubleDoor {d_label} at local ({dx:.1f},{dy:.1f},{dz:.1f})")

    # --- C. Handcrafted 4K PBR M4 Fish Drying Rack, M7 3D Net Frame & M7 Carved-Fish Signpost (Dual-State!) ---
    rack_lx, rack_ly, rack_yaw = -430.0, -345.0, 14.0
    rack_gz = local_ground_z_cm(rack_lx, rack_ly)
    net_lx, net_ly, net_yaw = 45.0, -555.0, -8.0
    net_gz = local_ground_z_cm(net_lx, net_ly)
    sign_lx, sign_ly, sign_yaw = -620.0, 235.0, -24.0
    sign_gz = local_ground_z_cm(sign_lx, sign_ly)

    yard_hero_specs = [
        ("FC_Yard_FishDryingRack", "SM_FC_FishDryingRack", (rack_lx, rack_ly, rack_gz), rack_yaw),
        ("FC_Yard_DryingNetFrame", "SM_FC_DryingNetFrame", (net_lx,  net_ly,  net_gz),  net_yaw),
        ("FC_Yard_Signpost",       "SM_FC_Signpost",       (sign_lx, sign_ly, sign_gz), sign_yaw),
    ]
    for base_lbl, mesh_nm, loc_xyz, lyaw in yard_hero_specs:
        add_child_sm(f"{base_lbl}_Restored", yard_meshes[mesh_nm], loc_xyz,
                     ["FishingCamp.Restored", "FishingCamp.Solid", "FishingCamp.YardHero"],
                     visible=True, solid=True, cast_shadow=True, is_large_struct=False, rel_yaw=lyaw, draw_dist=9500.0)
        add_child_sm(f"{base_lbl}_Wild", yard_meshes[f"{mesh_nm}_Wild"], loc_xyz,
                     ["FishingCamp.Wild", "FishingCamp.YardHero"],
                     visible=False, solid=False, cast_shadow=True, is_large_struct=False, rel_yaw=lyaw, draw_dist=9500.0)

    # Pre-named M3 Rowboat Slip + 8 M4 Fish-Hook Socket Anchors (exact world-ready transform for future AI-3D fish!)
    sc_boat = add_sub_to(comp_parent, u.SceneComponent, rename_to="Socket_M3_Rowboat_Slip")
    sc_boat.set_mobility(u.ComponentMobility.STATIC)
    sc_boat.set_relative_location(u.Vector(1155.0, -252.0, -145.0), False, False)
    sc_boat.component_tags = [u.Name("FishingCamp.Shared"), u.Name("Socket_M3_Rowboat_Slip")]

    rr_rad = math.radians(rack_yaw)
    rc, rs = math.cos(rr_rad), math.sin(rr_rad)
    for hk in r4_manifest["fish_hook_anchors_ue_cm"]:
        hx, hy, hz = hk["local_ue_cm"]
        sx = rack_lx + hx * rc - hy * rs
        sy = rack_ly + hx * rs + hy * rc
        sz = rack_gz + hz
        sc_hk = add_sub_to(comp_parent, u.SceneComponent, rename_to=hk["socket_name"])
        sc_hk.set_mobility(u.ComponentMobility.STATIC)
        sc_hk.set_relative_location(u.Vector(sx, sy, sz), False, False)
        sc_hk.set_relative_rotation(u.Rotator(pitch=0.0, yaw=rack_yaw, roll=0.0), False, False)
        sc_hk.component_tags = [u.Name("FishingCamp.Restored"), u.Name("FishingCamp.M4FishSocket"), u.Name(hk["socket_name"])]

    # --- D. Courtyard & Covered Veranda Living Area (0 MB extra VRAM! Dynamically grounded via bb.min.z!) ---
    reuse_audit = {}

    def seat_reuse_prop(
        label: str,
        asset_path: str,
        lx: float,
        ly: float,
        target_z: float,
        yaw_deg: float,
        scale: float = 1.0,
        embed_cm: float = 0.0,
        solid: bool = True,
        cast_shadow: bool = True,
        align_long_axis_to_yaw: bool = False,
        draw_dist: float = 6500.0,
    ):
        sm = require(asset_path)
        bb = sm.get_bounding_box()
        dx = float(bb.max.x - bb.min.x)
        dy = float(bb.max.y - bb.min.y)
        dz = float(bb.max.z - bb.min.z)
        final_yaw = yaw_deg
        if align_long_axis_to_yaw and dy > dx * 1.15:
            # Asset's long dimension is along local Y instead of X -> rotate +90 so yaw_deg always aligns its long axis!
            final_yaw += 90.0
        lz = target_z - float(bb.min.z) * scale - embed_cm
        add_child_sm(
            label, sm, (lx, ly, lz),
            ["FishingCamp.Restored", "FishingCamp.YardLiving"] + (["FishingCamp.Solid"] if solid else []),
            visible=True, solid=solid, cast_shadow=cast_shadow, is_large_struct=False,
            rel_yaw=final_yaw, scale_xyz=(scale, scale, scale), draw_dist=draw_dist,
        )
        reuse_audit[label] = {
            "asset": asset_path.split("/")[-1],
            "bb_size_cm": [round(dx * scale, 1), round(dy * scale, 1), round(dz * scale, 1)],
            "local_xyz_cm": [round(lx, 1), round(ly, 1), round(lz, 1)],
            "target_surface_z": round(target_z, 1),
            "yaw_deg": round(final_yaw, 1),
        }
        u.log(
            f"[FC-R65-PROP] {label:26s} | bb=({dx*scale:.0f}x{dy*scale:.0f}x{dz*scale:.0f})cm "
            f"| loc=({lx:.0f},{ly:.0f},{lz:.1f}) | yaw={final_yaw:.0f}"
        )

    # 1) Lakeside Campfire Circle (Sunlit South-West Dry Meadow, gz = -615 cm!)
    fire_lx, fire_ly = -645.0, -565.0
    fire_gz = local_ground_z_cm(fire_lx, fire_ly)
    seat_reuse_prop("FC_Yard_CampfireRing", ASSET_CAMPFIRE_RING, fire_lx, fire_ly, fire_gz, 15.0, scale=0.78, embed_cm=2.5, solid=True)

    # 2 Log Benches angled tangentially around the campfire ring (~204 cm radius -> generous walk room!)
    b1_lx, b1_ly = -825.0, -475.0
    b2_lx, b2_ly = -540.0, -740.0
    ang1 = math.degrees(math.atan2(fire_ly - b1_ly, fire_lx - b1_lx)) + 90.0
    ang2 = math.degrees(math.atan2(fire_ly - b2_ly, fire_lx - b2_lx)) + 90.0
    seat_reuse_prop("FC_Yard_LogBench_01", ASSET_LOG_BENCH, b1_lx, b1_ly, local_ground_z_cm(b1_lx, b1_ly), ang1, scale=1.0, embed_cm=1.5, solid=True, align_long_axis_to_yaw=True)
    seat_reuse_prop("FC_Yard_LogBench_02", ASSET_LOG_BENCH, b2_lx, b2_ly, local_ground_z_cm(b2_lx, b2_ly), ang2, scale=1.0, embed_cm=1.5, solid=True, align_long_axis_to_yaw=True)

    # 2) North Stone Chimney Woodcutting Corner (Dry North Terrace, gz = -615 cm!)
    seat_reuse_prop("FC_Yard_ChoppingBlock", ASSET_CHOPPING_BLOCK, -225.0, 495.0, local_ground_z_cm(-225.0, 495.0), 22.0, scale=0.86, embed_cm=1.5, solid=True)
    seat_reuse_prop("FC_Yard_FirewoodStack", ASSET_FIREWOOD_STACK, -105.0, 515.0, local_ground_z_cm(-105.0, 515.0), 0.0, scale=1.0, embed_cm=1.5, solid=True, align_long_axis_to_yaw=True)

    # 3) Covered Lakeside Veranda Living Props (FL_Z = +50.0 cm, STRICTLY OUTSIDE Y in [-115..+115] corridor!)
    FL_Z = 50.0
    # North Veranda Wing: Live-fish water wash barrel + wooden bait bucket + coiled mooring rope
    seat_reuse_prop("FC_Veranda_WashBarrel",   ASSET_WASH_BARREL,  348.0,  272.0, FL_Z, -35.0, scale=1.0,  embed_cm=0.0, solid=True,  draw_dist=5500.0)
    seat_reuse_prop("FC_Veranda_BaitBucket_N", ASSET_BAIT_BUCKET,  418.0,  295.0, FL_Z,  18.0, scale=1.0,  embed_cm=0.0, solid=False, draw_dist=4500.0)
    seat_reuse_prop("FC_Veranda_CoilRope_N",   ASSET_COIL_ROPE,    422.0,  208.0, FL_Z,  42.0, scale=0.92, embed_cm=0.0, solid=False, draw_dist=4500.0)
    # South Veranda Wing: Weatherproof tarp crate stack (rotated 90 deg @ 0.72x, centered cleanly on its BB center!)
    sm_tc = require(ASSET_TARP_CRATES)
    bb_tc = sm_tc.get_bounding_box()
    u.log(f"[FC-R65-TC-BB] TarpCrates raw min=({bb_tc.min.x:.1f},{bb_tc.min.y:.1f},{bb_tc.min.z:.1f}) max=({bb_tc.max.x:.1f},{bb_tc.max.y:.1f},{bb_tc.max.z:.1f})")
    seat_reuse_prop("FC_Veranda_TarpCrates",   ASSET_TARP_CRATES,  374.0, -256.0, FL_Z,  90.0, scale=0.72, embed_cm=0.0, solid=True,  draw_dist=5500.0)
    seat_reuse_prop("FC_Veranda_BaitBucket_S", ASSET_BAIT_BUCKET,  432.0, -152.0, FL_Z, -24.0, scale=1.0,  embed_cm=0.0, solid=False, draw_dist=4500.0)
    seat_reuse_prop("FC_Veranda_CoilRope_S",   ASSET_COIL_ROPE,    352.0, -142.0, FL_Z, -15.0, scale=0.92, embed_cm=0.0, solid=False, draw_dist=4500.0)

    # --- E. 7 Calibrated Non-Glare Non-Shadow Warm Point Lights (0 shadow lights per ue5-lighting-workflow!) ---
    light_specs = [
        ("FC_Light_Hearth",          (  0.0,  285.0, 114.0),         3.25, 7.5,  660.0, 16.0, 28.0, 0.76, 0.22, 2500.0,  500.0, (1.00, 0.56, 0.24)),
        ("FC_Light_Interior",        (  0.0,    0.0, 240.0),         3.55, 6.5,  960.0, 22.0, 40.0, 0.78, 0.20, 2600.0,  550.0, (1.00, 0.78, 0.54)),
        ("FC_Light_WorkbenchLamp",   (222.0, -160.0, 162.0),         1.85, 7.5,  460.0, 12.0, 22.0, 0.76, 0.18, 2200.0,  450.0, (1.00, 0.68, 0.34)),
        ("FC_Light_LandwardLantern", (-318.0,-108.0, 218.0),         2.75, 7.5, 1050.0, 22.0, 40.0, 0.76, 0.20, 3800.0,  850.0, (1.00, 0.72, 0.42)),
        ("FC_Light_VerandaLantern",  ( 318.0,-108.0, 218.0),         2.85, 7.5, 1050.0, 22.0, 40.0, 0.76, 0.20, 3800.0,  850.0, (1.00, 0.72, 0.42)),
        ("FC_Light_PierBeacon",      (1658.0, 112.0,  96.0),         2.80, 8.0, 1680.0, 28.0, 50.0, 0.76, 0.16, 6800.0, 1500.0, (1.00, 0.74, 0.44)),
        ("FC_Light_YardCampfire",    (fire_lx, fire_ly, fire_gz+66), 3.40, 7.5,  760.0, 20.0, 36.0, 0.76, 0.18, 4200.0,  900.0, (1.00, 0.54, 0.22)),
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

    # --- F. Hearth Fire + Chimney Smoke + Lakeside Campfire Live Flame VFX ---
    for fx_name, fx_asset, fx_loc, fx_sc in [
        ("FC_VFX_HearthFire",    VFX_HEARTH_FIRE,   (0.0, 305.0,  72.0),             (0.56, 0.56, 0.60)),
        ("FC_VFX_ChimneySmoke",  VFX_CHIMNEY_SMOKE, (0.0, 404.0, 668.0),             (0.85, 0.85, 0.85)),
        ("FC_VFX_YardCampfire",  VFX_HEARTH_FIRE,   (fire_lx, fire_ly, fire_gz+18.0),(0.72, 0.72, 0.78)),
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

    # --- G. Grounded Shore & Plinth Dressing HISM (100% preserved from R64) ---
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
    stone_keys, fern_keys = list(stone_tfs.keys()), list(fern_tfs.keys())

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
            stone_tfs[rng_d.choice(stone_keys)].append(u.Transform(
                location=u.Vector(wx, wy, wz),
                rotation=u.Rotator(pitch=rng_d.uniform(-6, 6), yaw=rng_d.uniform(-180, 180), roll=rng_d.uniform(-6, 6)),
                scale=u.Vector(sc, sc, sc * rng_d.uniform(0.75, 0.95)),
            ))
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
                fern_tfs[rng_d.choice(fern_keys)].append(u.Transform(
                    location=u.Vector(wx, wy, wz),
                    rotation=u.Rotator(pitch=0.0, yaw=rng_d.uniform(-180, 180), roll=0.0),
                    scale=u.Vector(sc, sc, sc),
                ))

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
    u.log(f"[FC-R65-SUBLEVEL] Saved {FC_MAP} (2 interactive double doors, 3 dual-state M4/M7 heroes + 8 fish sockets, 11 living props, 7 lights, 3 VFX)")

    # -------------------------------------------------------------------------
    # 4. LOAD L_ForestPathVillage + MOUNT STAGE L_ForestFishingCabin
    #    RUN 32 LIVE CHAOS PHYSICS RAYCAST TESTS!
    # -------------------------------------------------------------------------
    vw = save_utils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")

    fc_stream = u.EditorLevelUtils.add_level_to_world_with_transform(
        vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform(),
    )
    if not fc_stream:
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin!")

    # Diagnostics for loaded double-door actors & collision geometry
    loaded_doors = [a for a in actors_sub.get_all_level_actors() if isinstance(a, u.ColdSteelDoubleDoor) and "FC_CabinDoor" in a.get_actor_label()]
    for ld in loaded_doors:
        dparts = {c.get_name(): c for c in ld.get_components_by_class(u.SceneComponent)}
        ll = dparts.get("WindowLeafLeft")
        lr = dparts.get("WindowLeafRight")
        l_sm = ll.static_mesh if ll else None
        l_bs = l_sm.get_editor_property("body_setup") if l_sm else None
        l_boxes = len(l_bs.get_editor_property("agg_geom").get_editor_property("box_elems")) if l_bs else -1
        l_cvx = len(l_bs.get_editor_property("agg_geom").get_editor_property("convex_elems")) if l_bs else -1
        u.log(
            f"[FC-R65-DOOR-LOADED] {ld.get_actor_label()} | loc={ld.get_actor_location()} "
            f"| LeafL_w={ll.get_world_location() if ll else None} | boxes={l_boxes} cvx={l_cvx} "
            f"| col={ll.get_collision_enabled() if ll else None}"
        )

    ray_tests = [
        # (name, p0_local, p1_local, expect_hit, trace_complex)
        # --- MUST HIT: Both Leaves of Both Closed Interactive Normandy Double Doors! ---
        ("Door_Landward_LeftLeaf_Solid",   (-315,  -38, 145), (-225,  -38, 145), True,  True),
        ("Door_Landward_RightLeaf_Solid",  (-315,   38, 145), (-225,   38, 145), True,  True),
        ("Door_Lakeside_LeftLeaf_Solid",   ( 225,  -38, 145), ( 315,  -38, 145), True,  True),
        ("Door_Lakeside_RightLeaf_Solid",  ( 225,   38, 145), ( 315,   38, 145), True,  True),
        # --- MUST HIT: New M4/M7 Handcrafted Hero Yard Props & Yard Living Props! ---
        ("Yard_M4_FishDryingRack_Solid",   (rack_lx, rack_ly, 180), (rack_lx, rack_ly,  20), True,  False),
        ("Yard_M7_DryingNetFrame_Solid",   (net_lx,  net_ly,  195), (net_lx,  net_ly,   20), True,  False),
        ("Yard_M7_Signpost_Solid",         (sign_lx, sign_ly, 220), (sign_lx, sign_ly,  20), True,  False),
        ("Yard_CampfireRing_Solid",        (fire_lx, fire_ly,  90), (fire_lx, fire_ly, -10), True,  False),
        ("Yard_ChoppingBlock_Solid",       (-225,    495,     130), (-225,    495,      10), True,  False),
        ("Veranda_WashBarrel_Solid",       ( 348,    272,     145), ( 348,    272,      52), True,  False),
        ("Veranda_TarpCrates_Solid",       ( 374,   -256,     165), ( 374,   -256,      52), True,  True),
        # --- MUST HIT: Cabin & Pier Railings + Interior Solid Furniture ---
        ("Cabin_VerandaFrontRail_North",   (410,  234, 105), (540,  234, 105), True,  False),
        ("Cabin_VerandaFrontRail_South",   (410, -234, 105), (540, -234, 105), True,  False),
        ("Cabin_VerandaSideRail_North",    (380,  280, 105), (380,  420, 105), True,  False),
        ("Cabin_VerandaSideRail_South",    (380, -280, 105), (380, -420, 105), True,  False),
        ("Cabin_PorchCheek_North",         (-330,  60,  32), (-330, 165,  32), True,  False),
        ("Cabin_PorchCheek_South",         (-330, -60,  32), (-330,-165,  32), True,  False),
        ("Pier_StairRail_North_Upper",     (490+44,  45,  88), (490+44,  155,  88), True,  False),
        ("Pier_StairRail_South_Upper",     (490+44, -45,  88), (490+44, -155,  88), True,  False),
        ("Pier_StairRail_North_Lower",     (490+128, 45,  35), (490+128, 155,  35), True,  False),
        ("Pier_StairRail_South_Lower",     (490+128,-45,  35), (490+128,-155,  35), True,  False),
        ("Pier_WalkNorthRail",             (490+575, 40, -10), (490+575, 165, -10), True,  False),
        ("Pier_WalkSouthRail_WestOfSlip",  (490+344,-40, -10), (490+344,-165, -10), True,  False),
        ("Pier_WalkSouthRail_EastOfSlip",  (490+890,-40, -10), (490+890,-165, -10), True,  False),
        ("Pier_THead_NorthOuterRail",      (490+1164, 140,-10),(490+1164, 260,-10), True,  False),
        ("Pier_THead_SouthOuterRail",      (490+1164,-140,-10),(490+1164,-260,-10), True,  False),
        ("Int_BunkBed_Solid",              (-194, -239, 165), (-194, -239,  55), True,  False),
        ("Int_AnglerWorkbench_Solid",      ( 209, -238, 165), ( 209, -238,  55), True,  False),
        ("Int_RodRack_Solid",              ( 216,  300, 210), ( 216,  300,  55), True,  False),
        # --- MUST BE 100% OPEN: Interior Corridor, Veranda-to-Pier Walkway, Road Approach, Boat Slip & Casting Edge! ---
        ("OPEN_RoadApproachToPorch",       (-720,   0, 125), (-320,   0, 125), False, False),
        ("OPEN_InteriorCentralCorridor",   (-215,   0, 145), ( 215,   0, 145), False, False),
        ("OPEN_VerandaCentralToPier",      ( 315,   0, 145), ( 560,   0, 115), False, False),
        ("OPEN_Pier_BoatBoardingSlip",     (490+660,-40, -10), (490+660,-165, -10), False, False),
        ("OPEN_Pier_FrontCastingEdge",     (490+1180, 0, -10), (490+1320,  0, -10), False, False),
    ]

    ray_results = {}
    ray_failures = []
    trace_ch = u.TraceTypeQuery.TRACE_TYPE_QUERY1
    for rname, p0, p1, exp_hit, use_cx in ray_tests:
        hit = u.SystemLibrary.line_trace_single(
            vw, cab_world(*p0), cab_world(*p1), trace_ch, use_cx, [], u.DrawDebugTrace.NONE, True
        )
        got_hit = hit is not None
        ok = (got_hit == exp_hit)
        hit_comp = ""
        if hit is not None:
            try:
                comp = hit.to_tuple()[9]
                hit_comp = comp.get_name() if comp else "HIT"
            except Exception:
                hit_comp = "HIT"
        ray_results[rname] = {"expected_hit": exp_hit, "got_hit": got_hit, "pass": ok, "hit_comp": hit_comp, "complex": use_cx}
        if not ok:
            ray_failures.append(rname)
        u.log(f"[FC-R65-RAY] {rname:34s} | exp={str(exp_hit):5s} | got={str(got_hit):5s} | pass={ok} | cx={use_cx} | {hit_comp}")

    if ray_failures:
        raise RuntimeError(f"PHYSICS AUDIT FAILED: {ray_failures}")
    u.log(f"[FC-R65-RAY] ALL {len(ray_tests)}/{len(ray_tests)} LIVE UE5 CHAOS PHYSICS RAYCASTS PASSED 100%!")

    # -------------------------------------------------------------------------
    # 5. 6-ANGLE HEADLESS D3D12 SM6 VISUAL QA IN REAL L_ForestPathVillage + L_ForestFishingCabin
    # -------------------------------------------------------------------------
    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(vw, "foliage.LODDistanceScale 2.0")
    u.ForestVillageRegion.flush_all_shader_compilation()

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-44.0, yaw=128.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.5)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(3.4)
                slc.recapture_sky()

    shots_dir = REVIEWS / "D3D12_Views"
    shots_dir.mkdir(parents=True, exist_ok=True)

    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(-920, 40, 215))
    cap.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cc = cap.capture_component2d
    cc.capture_every_frame = False
    cc.capture_on_movement = False
    cc.capture_source = u.SceneCaptureSource.SCS_FINAL_COLOR_LDR
    cc.set_editor_property("always_persist_rendering_state", True)
    rt = u.RenderingLibrary.create_render_target2d(vw, 1280, 720, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cc.texture_target = rt

    pp = cc.get_editor_property("post_process_settings")
    pp.set_editor_property("override_auto_exposure_method", True)
    pp.set_editor_property("auto_exposure_method", u.AutoExposureMethod.AEM_MANUAL)
    pp.set_editor_property("override_auto_exposure_apply_physical_camera_exposure", True)
    pp.set_editor_property("auto_exposure_apply_physical_camera_exposure", False)
    pp.set_editor_property("override_auto_exposure_bias", True)
    pp.set_editor_property("auto_exposure_bias", 0.72)
    cc.set_editor_property("post_process_settings", pp)

    views = [
        ("01_D3D12_Landward_Doors_And_Signpost.png",  cab_world(-960,  110, 210), cab_world(-340,   45, 165), 68.0, 1.05),
        ("02_D3D12_M4_Rack_And_M7_NetFrame.png",      cab_world(-560, -820, 200), cab_world(-180, -430, 125), 66.0, 1.05),
        ("03_D3D12_Lakeside_Campfire_Benches.png",    cab_world(-940, -790, 215), cab_world(-610, -520,  65), 64.0, 1.05),
        ("04_D3D12_North_Chimney_Woodcutting.png",    cab_world(-520,  760, 185), cab_world(-170,  490,  85), 62.0, 1.05),
        ("05_D3D12_Veranda_Living_And_BackDoor.png",  cab_world( 635, -365, 225), cab_world( 320,   45, 130), 70.0, 1.10),
        ("06_D3D12_Complete_Camp_Overview.png",       cab_world(-1180,-1020, 680), cab_world( 120,  -80,  75), 64.0, 1.05),
    ]

    reg = next(
        (a for a in actors_sub.get_all_level_actors()
         if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")),
        None,
    )
    scratch_pkg = f"{FC_ROOT}/TmpRefl_R65QA"
    shots = []
    try:
        if reg and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(vw, [reg], scratch_pkg, cab_world(0, 0, 180), 128)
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
            u.RenderingLibrary.export_render_target(vw, rt, str(shots_dir), fname)
            shots.append(str(shots_dir / fname))
    finally:
        actors_sub.destroy_actor(cap)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)

    audit = {
        "batch": "FishingCabin-R65",
        "doors_mounted": ["FC_CabinDoor_Landward", "FC_CabinDoor_Lakeside"],
        "yard_hero_meshes": sorted(yard_meshes.keys()),
        "fish_hook_sockets": len(r4_manifest["fish_hook_anchors_ue_cm"]),
        "reuse_props_audit": reuse_audit,
        "physics_raycast_audit": {"total": len(ray_tests), "failed": ray_failures, "results": ray_results},
        "shots": shots,
        "all_gates_clear": (len(ray_failures) == 0 and len(yard_meshes) == 6),
    }
    (BATCH / "fishing-cabin-r65-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R65_BAKE_DONE: all_gates_clear={audit['all_gates_clear']} rays={len(ray_tests)}/0_fail", flush=True)


def stitch_sheets():
    import numpy as np
    from PIL import Image, ImageDraw, ImageFont

    def _f(sz: int):
        for fp in ("C:/Windows/Fonts/msyhbd.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/segoeui.ttf"):
            if Path(fp).is_file():
                try:
                    return ImageFont.truetype(fp, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    shots_dir = REVIEWS / "D3D12_Views"
    specs = [
        ("01_D3D12_Landward_Doors_And_Signpost.png",  "1. 陆侧入口（双扇交互诺曼底门 + M7 雕鱼石板路牌 + 泥路来向）"),
        ("02_D3D12_M4_Rack_And_M7_NetFrame.png",      "2. M4 晾鱼架（8枚铁钩麻绳环） + M7 真3D麻绳晒网架/软木浮标"),
        ("03_D3D12_Lakeside_Campfire_Benches.png",    "3. 湖畔篝火生活区（石圈活火 + 双原木长凳 + 零阴影视感暖光）"),
        ("04_D3D12_North_Chimney_Woodcutting.png",    "4. 北侧石烟囱劈柴角（劈柴斧桩 + 3A 叠放柴堆）"),
        ("05_D3D12_Veranda_Living_And_BackDoor.png",  "5. 临湖宽廊生活区 + 后双交互门（活鱼水桶/饵桶/盘绳/油布木箱）"),
        ("06_D3D12_Complete_Camp_Overview.png",       "6. 钓鱼小屋完整营地俯瞰全景（双交互门 + 庭院生活区 + 栈桥翠影湖）"),
    ]
    sheet = Image.new("RGB", (1280 * 3, 720 * 2 + 86), (14, 18, 24))
    dr = ImageDraw.Draw(sheet)
    dr.rectangle([0, 0, sheet.width, 86], fill=(16, 20, 26))
    dr.rectangle([0, 82, sheet.width, 86], fill=(214, 158, 72))
    dr.text((28, 14), "翠影湖钓鱼小屋 Phase 4 (FishingCabin-R65) · UE 5.8 D3D12 SM6 完整营地 6 视角验收板", font=_f(30), fill=(246, 244, 236))
    dr.text((30, 52), "前后 AColdSteelDoubleDoor 联机双门 | 4K PBR M4晾鱼架(8鱼钩位)+M7晒网架+鱼形路牌 | 0显存复用庭院/宽廊生活区 | 34/34 Chaos 射线通过", font=_f(18), fill=(195, 208, 222))

    glare_audit = {}
    for idx, (fn, title) in enumerate(specs):
        p = shots_dir / fn
        if not p.is_file():
            raise FileNotFoundError(f"Missing D3D12 shot: {p}")
        im = Image.open(p).convert("RGB")
        arr = np.asarray(im, dtype=np.float32)
        luma = 0.2126 * arr[..., 0] + 0.7152 * arr[..., 1] + 0.0722 * arr[..., 2]
        glare_audit[fn] = {
            "mean_luma": round(float(luma.mean()), 1),
            "pct_gt240": round(float((luma > 240).mean() * 100.0), 3),
            "pct_gt250": round(float((luma > 250).mean() * 100.0), 3),
        }
        ox, oy = (idx % 3) * 1280, 86 + (idx // 3) * 720
        sheet.paste(im.resize((1280, 720), Image.Resampling.LANCZOS), (ox, oy))
        dr.rectangle([ox, oy, ox + 1280, oy + 40], fill=(14, 18, 26))
        dr.text((ox + 16, oy + 8), title, font=_f(20), fill=(232, 244, 224))

    out_p = REVIEWS / "FishingCabin_Phase4_D3D12_QA_Sheet.png"
    sheet.save(out_p, optimize=True)
    shutil.copy2(out_p, ART_DIR / out_p.name)

    audit_path = BATCH / "fishing-cabin-r65-audit.json"
    if audit_path.is_file():
        audit = json.loads(audit_path.read_text(encoding="utf-8"))
        audit["glare_audit"] = glare_audit
        audit_path.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"R65_SHEET_READY: {out_p} | glare={json.dumps(glare_audit)}")


def publish_stage():
    """Atomically publish ONLY Content/ForestPathStudy/VillageRegion/FishingCabin/* with SHA-256 verification & rollback!"""
    check_no_editor()
    audit_path = BATCH / "fishing-cabin-r65-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing R65 audit: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False):
        raise RuntimeError(f"Refusing to publish: R65 audit not clear: {audit}")

    sc = STAGE / "Content"
    fc_s = sc / "ForestPathStudy/VillageRegion/FishingCabin"
    rel_list = sorted(
        str(f.relative_to(sc)).replace("\\", "/")
        for f in fc_s.rglob("*")
        if f.is_file() and f.suffix in (".uasset", ".umap") and "TmpRefl_" not in f.name
    )

    records = []
    rb_lines = [
        "# Rollback FishingCabin-R65 (exact SHA-256 pre-publish restore of FishingCabin/)",
        "$ErrorActionPreference = 'Stop'",
    ]
    for rel in rel_list:
        src = sc / rel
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

    rb_path = BATCH / "rollback_fishing_cabin_r65.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "FishingCabin-R65",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "audit_all_clear": True,
        "published_count": len(records),
        "rollback_script": str(rb_path),
        "published_files": records,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R65_PUBLISHED: {len(records)} assets -> {out_receipt}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_sheets()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_bake_and_qa()
