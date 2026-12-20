"""Isolated Stage UE 5.8 Importer, Hero Normandy Doors, Dedicated 4K Yard/Veranda 3A Upgrade,
7 Hanging Salted River Trout, 3 Fresh Catch Trout, Campfire/Bench Removal, Live Chaos Audit,
Live Emerald Lake & East Stream Aquatic Ecosystem QA & Atomic Publisher (`FishingCabin-R67`):

  - REMOVES Campfire Ring, Tripod, Flame VFX, Campfire PointLight & BOTH Log Benches 100%!
  - RE-MATCHES BOTH Interactive Double Doors (`FC_CabinDoor_Landward` & `FC_CabinDoor_Lakeside`)
    to `SM_FC_DoorLeaf_L/R` (exact TailorShop/MagicShop approved architectural door rules, 1:1 fitted
    75.8x243.0 cm dark hewn oak + raised walnut panel + 2x2 leaded glass + spear-tip iron straps +
    antique brass ring pulls, bound directly to zero-VRAM approved VillageTailorShop materials!).
  - UPGRADES M4 Fish Drying Rack, M7 Net Drying Frame & M7 Carved-Fish Signpost to 3 SEPARATE
    dedicated 4096x4096 Full-PBR atlases (+ 3 Wild sets) matching Cabin R3 deep oiled Normandy wood
    & VillageAB-R1 3A sculptural craft (overlapping 3D slate rain canopies, octagonal limestone plinths,
    forged-iron S-scrolls & collars, high-relief 3D carved trout guild plaque!).
  - HANGS 7 Dehydrated Salted River Trout (`SM_FC_DriedHangingFish` w/ 4K cured-salt PBR & real 3D
    braided hemp tail-noose loops) onto M4 Rack hooks 1..7 (leaving hook 8 open spare twine!).
  - UPGRADES Covered Veranda Living Area: replaces low-tier Quixel buckets/ropes with 4 dedicated 4K PBR
    handcrafted coastal props (`SM_FC_VerandaCatchTub`, `SM_FC_VerandaBaitBucket`, `SM_FC_VerandaWickerCreel`,
    `SM_FC_VerandaMooringRope`), plus 2 glistening `SM_FC_FreshTrout_Static` in the Catch Tub & 1 on the
    interior Angler Workbench filleting board (+0 MB extra fish VRAM!).
  - VERIFIES LIVE C++ Boids + Hydrology Rheotaxis Aquatic Ecosystem (`SpawnAquaticEcosystemPreview`)
    across Emerald Lake & East Stream (asserting 4-zone distribution & 0 beached/dry fish!).
  - CAPTURES 8-Angle UE 5.8 D3D12 SM6 QA Sheet (6 upgraded Cabin/Door/Rack/Veranda/Overview views +
    2 live Emerald Lake Pier & East Stream Pool swimming fish school views!).
  - ATOMICALLY PUBLISHES ONLY `/Game/ForestPathStudy/VillageRegion/FishingCabin/*` with SHA-256 receipt
    & PowerShell rollback script!

Usage:
  1. python bake_fishing_cabin_r67_upgrade.py --setup-stage
  2. UnrealEditor-Cmd.exe "<Stage>/FPSGAME.uproject" -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 -nosound -unattended -nop4 -nosplash -run=pythonscript -script="<this_script>"
  3. python bake_fishing_cabin_r67_upgrade.py --stitch
  4. python bake_fishing_cabin_r67_upgrade.py --publish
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
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingCabin-R67")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R67_UpgradeAndEcosystem_InGame")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

R63_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63")
R63_TER = R63_SRC / "Terrain"
R63_SITE = R63_SRC / "fishing_cabin_site_r63.json"

R6_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R6_DoorYardFishUpgrade_20261218")
R6_TEX4K = R6_ROOT / "Textures4K"
R6_DOORS_MANIFEST = R6_ROOT / "r6_doors_and_fish_manifest.json"
R6_YARD_MANIFEST = R6_ROOT / "r6_yard_veranda_manifest.json"

FC_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_TEX = f"{FC_ROOT}/Textures4K"
FC_MATS = f"{FC_ROOT}/Materials"
FC_MESHES = f"{FC_ROOT}/Meshes"
FC_FISH = f"{FC_ROOT}/Fish"
FC_FISH_TEX = f"{FC_FISH}/Textures4K"
FC_FISH_MATS = f"{FC_FISH}/Materials"
FC_MAP = f"{FC_ROOT}/L_ForestFishingCabin"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"

VFX_HEARTH_FIRE = "/Game/Building/Campfire20261013/TorchFire/NS_CampfireTorchFire"
VFX_CHIMNEY_SMOKE = "/Game/NiagaraExamples/FX_Smoke/NS_Chimney_Smoke"

# Zero-VRAM Approved TailorShop Doorway Materials (exact props_geom VertexColor contract!)
DOOR_APPROVED_MATS = {
    "HewnOak":       "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_TailorBeamTimber",
    "CabinetWalnut": "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_TailorCabinetWalnut",
    "ForgedIron":    "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_TailorIron",
    "AntiqueBrass":  "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_TailorBrass",
    "WindowGlass":   "/Game/WorldGeneration/TemperateHills/VillageTailorShop/Materials/M_Tailor_WindowGlass",
}

# Verified 3A Project Reuse Assets (kept ONLY the VillageAB-R1 / Carpenter / VDV2 3A ones; Campfire & Benches DELETED!)
ASSET_CHOPPING_BLOCK = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_ChoppingBlock"
ASSET_FIREWOOD_STACK = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Props/SM_HL_FirewoodStack"
ASSET_WASH_BARREL    = "/Game/WorldGeneration/TemperateHills/VillageCarpenter/InteriorR1/SM_CarpenterWashBarrel"
ASSET_TARP_CRATES    = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Meshes/SM_VDV2_TarpCrateStack_A"
MAT_VDV2_ROPE_HEMP   = "/Game/WorldGeneration/TemperateHills/VillageDivisionV2/Materials/MI_VDV2_RopeHempAAA"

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
    """Create isolated Stage where ONLY Content/ForestPathStudy/VillageRegion/FishingCabin/ is writable!"""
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
    print(f"FISHING_CABIN_R67_STAGE_READY: {STAGE} | writable={fc_dir}")


# =============================================================================
# UE 5.8 HEADLESS IMPORT, SUBLEVEL UPGRADE, CHAOS AUDIT & ECOSYSTEM D3D12 QA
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
    doors_manifest = json.loads(R6_DOORS_MANIFEST.read_text(encoding="utf-8"))
    yard_manifest = json.loads(R6_YARD_MANIFEST.read_text(encoding="utf-8"))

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
    # 1. IMPORT 7 DEDICATED 4K YARD/VERANDA PBR SETS + 1 DRIED SALTED FISH 4K SET
    # -------------------------------------------------------------------------
    master_mat = require(f"{FC_MATS}/M_FishingCabin_4KPBR")
    fish_master = require(f"{FC_FISH_MATS}/M_FC_Fish_4KPBR")
    k = u.TextureCompressionSettings
    mi_map: dict[str, u.MaterialInterface] = {}

    def import_4k_set(sname: str, sdir: Path, tex_dest: str, mat_dest: str, parent_mat, wet_scale: float, norm_str: float, prefix_tex: str = "T_FC_", prefix_mi: str = "MI_FC_"):
        specs = [
            ("BC",   sdir / f"{prefix_tex}{sname}_BC.png",   f"{prefix_tex}{sname}_BC",   True,  k.TC_DEFAULT),
            ("N_DX", sdir / f"{prefix_tex}{sname}_N_DX.png", f"{prefix_tex}{sname}_N_DX", False, k.TC_NORMALMAP),
            ("ORM",  sdir / f"{prefix_tex}{sname}_ORM.png",  f"{prefix_tex}{sname}_ORM",  False, k.TC_MASKS),
        ]
        tasks = []
        for _, src_png, dest_name, _, _ in specs:
            if not src_png.is_file():
                raise FileNotFoundError(f"Missing 4K texture: {src_png}")
            t = u.AssetImportTask()
            t.filename = str(src_png)
            t.destination_path = tex_dest
            t.destination_name = dest_name
            t.replace_existing = True
            t.automated = True
            tasks.append(t)
        tools.import_asset_tasks(tasks)

        rec = {}
        for key, _, dest_name, is_srgb, comp in specs:
            tx = require(f"{tex_dest}/{dest_name}")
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

        mi_name = f"{prefix_mi}{sname}_4K"
        mi_path = f"{mat_dest}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, mat_dest, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.modify()
        ed.set_material_instance_parent(mi, parent_mat)
        ed.set_material_instance_texture_parameter_value(mi, "BC", rec["BC"])
        ed.set_material_instance_texture_parameter_value(mi, "NormalDX", rec["N_DX"])
        ed.set_material_instance_texture_parameter_value(mi, "ORM", rec["ORM"])
        if parent_mat == master_mat:
            ed.set_material_instance_scalar_parameter_value(mi, "NormalStrength", norm_str)
            ed.set_material_instance_scalar_parameter_value(mi, "WaterlineZ", -760.0)
            ed.set_material_instance_scalar_parameter_value(mi, "WaterlineStrength", 0.0)
            ed.set_material_instance_scalar_parameter_value(mi, "WeatherWetnessScale", wet_scale)
        else:
            ed.set_material_instance_scalar_parameter_value(mi, "RoughnessScale", 1.0)
        ed.update_material_instance(mi)
        save_asset(mi)
        mi_map[mi_name] = mi
        u.log(f"[FC-R67-TEX] Imported 4K set {sname} ({rec['BC'].blueprint_get_size_x()}x{rec['BC'].blueprint_get_size_y()}) -> {mi_name}")
        return mi

    for sname in yard_manifest["texture_sets"]:
        wet_sc = 0.15 if sname == "ExtSet04_VerandaFishingGear" else 1.0
        import_4k_set(sname, R6_TEX4K / sname, FC_TEX, FC_MATS, master_mat, wet_scale=wet_sc, norm_str=1.22)

    # Import 4K Dehydrated Salted Fish PBR set
    mi_dried_fish = import_4k_set(
        "RiverTrout_Dried", R6_ROOT / "FishProps/Textures4K", FC_FISH_TEX, FC_FISH_MATS, fish_master,
        wet_scale=0.0, norm_str=1.15, prefix_tex="T_FC_", prefix_mi="MI_FC_",
    )
    mi_fresh_fish = require(f"{FC_FISH_MATS}/MI_FC_RiverTrout_Fresh_4K")
    mi_rope_hemp = require(MAT_VDV2_ROPE_HEMP)
    mi_map["MI_FC_RiverTrout_Dried_4K"] = mi_dried_fish
    mi_map["MI_FC_RiverTrout_Fresh_4K"] = mi_fresh_fish
    mi_map["MI_VDV2_RopeHempAAA"] = mi_rope_hemp

    # -------------------------------------------------------------------------
    # 2. IMPORT HERO NORMANDY DOUBLE DOORS (`SM_FC_DoorLeaf_L/R`, 3 LODs, 0 MB extra VRAM!)
    # -------------------------------------------------------------------------
    door_mats = {k_m: require(v_m) for k_m, v_m in DOOR_APPROVED_MATS.items()}

    def import_door_leaf_sm(d_rec: dict) -> u.StaticMesh:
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
        sdata.build_nanite = False  # Contains translucent M_Tailor_WindowGlass -> Non-Nanite w/ 3 LODs!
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
            if sname not in door_mats:
                raise RuntimeError(f"Unmapped door slot '{sname}' on {dname}")
            sm.set_material(idx, door_mats[sname])

        for lod in d_rec["lods"][1:]:
            lvl = int(lod["level"])
            if MESH_SUB_IMPORT := mesh_sub.import_lod(sm, lvl, str(lod["file"])):
                if MESH_SUB_IMPORT != lvl:
                    raise RuntimeError(f"Door LOD{lvl} import failed on {dname}: {MESH_SUB_IMPORT}")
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
        bb = sm.get_bounding_box()
        u.log(f"[FC-R67-DOOR-SM] {dname} | lods={mesh_sub.get_lod_count(sm)} | tris={sm.get_num_triangles(0)} | Y={bb.min.y:.1f}..{bb.max.y:.1f} Z={bb.min.z:.1f}..{bb.max.z:.1f}")
        return sm

    door_meshes = {d["name"]: import_door_leaf_sm(d) for d in doors_manifest["doors"]}

    # -------------------------------------------------------------------------
    # 3. IMPORT 10 UPGRADED OPAQUE NANITE YARD/VERANDA MESHES + 2 DERIVED FISH STATIC MESHES
    # -------------------------------------------------------------------------
    def import_opaque_nanite_sm(fbx_path: str, dest_folder: str, mesh_name: str, mat_names: list[str], colliders_ue: list[dict]):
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
        task.destination_path = dest_folder
        task.destination_name = mesh_name
        task.replace_existing = True
        task.automated = True
        task.options = opts
        tools.import_asset_tasks([task])

        sm = require(f"{dest_folder}/{mesh_name}")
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
        u.log(f"[FC-R67-MESH] {mesh_name:28s} | nanite=True | tris={sm.get_num_triangles(0):6d} | boxes={got_boxes} | Z={bb.min.z:.1f}..{bb.max.z:.1f} cm")
        return sm

    yard_meshes: dict[str, u.StaticMesh] = {}
    for mname, minfo in yard_manifest["meshes"].items():
        yard_meshes[mname] = import_opaque_nanite_sm(
            minfo["opaque_fbx"], FC_MESHES, mname, minfo["opaque_materials"], minfo["colliders_ue"]
        )

    fish_static_meshes: dict[str, u.StaticMesh] = {}
    for fname, finfo in doors_manifest["fish_props"].items():
        fish_static_meshes[fname] = import_opaque_nanite_sm(
            finfo["fbx"], FC_FISH, fname, finfo["materials"], []
        )

    # Load preserved R64 Hero Cabin, Pier, Glass & 10 Dual-State Interior Meshes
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
    # 4. RE-AUTHOR L_ForestFishingCabin.umap (NO CAMPFIRE/BENCHES, NEW GLASS-WALNUT DOORS,
    #    UPGRADED 4K M4/M7 + 7 HANGING SALTED FISH + 3A VERANDA GEAR + 3 FRESH CATCH TROUT!)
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

    # --- A. Preserved R64 Cabin, Pier, Glass & 10 Dual-State Interior Modules ---
    add_child_sm("FC_Cabin_Restored", r64_meshes["SM_FC_FishingCabin"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Restored", "FishingCamp.Solid"], visible=True, solid=True, cast_shadow=True, is_large_struct=True)
    add_child_sm("FC_Cabin_Glass_Restored", r64_meshes["SM_FC_FishingCabin_Glass"], (0.0, 0.0, 0.0),
                 ["FishingCamp.Restored"], visible=True, solid=False, cast_shadow=False, is_large_struct=False)
    add_child_sm("FC_Pier_Restored", r64_meshes["SM_FC_LakePier"], (490.0, 0.0, 0.0),
                 ["FishingCamp.Restored", "FishingCamp.Solid"], visible=True, solid=True, cast_shadow=True, is_large_struct=True)
    add_child_sm("FC_Pier_Glass_Restored", r64_meshes["SM_FC_LakePier_Glass"], (490.0, 0.0, 0.0),
                 ["FishingCamp.Restored"], visible=True, solid=False, cast_shadow=False, is_large_struct=False)

    for comp_lbl, mesh_nm, is_solid in RESTORED_INT_MODULES:
        tags_i = ["FishingCamp.Restored", "FishingCamp.Interior"] + (["FishingCamp.Solid"] if is_solid else [])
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

    # --- B. Upgraded Hero Normandy Glass-and-Walnut Interactive Double Doors (`AColdSteelDoubleDoor`) ---
    sm_leaf_l = door_meshes["SM_FC_DoorLeaf_L"]
    sm_leaf_r = door_meshes["SM_FC_DoorLeaf_R"]
    for d_label, (dx, dy, dz) in (("FC_CabinDoor_Landward", (-270.0, 0.0, 50.6)),
                                  ("FC_CabinDoor_Lakeside", ( 270.0, 0.0, 50.6))):
        d_wpos = cab_world(dx, dy, dz)
        d_rot = u.Rotator(pitch=0.0, yaw=cab_yaw, roll=0.0)
        door_actor = actors_sub.spawn_actor_from_class(u.ColdSteelDoubleDoor, d_wpos, d_rot)
        door_actor.set_actor_label(d_label)
        door_actor.tags = [u.Name("FishingCamp.Restored"), u.Name("FishingCabin.CabinDoor")]
        door_actor.set_actor_transform(u.Transform(location=d_wpos, rotation=d_rot, scale=u.Vector(1.0, 1.0, 1.0)), False, True)
        door_actor.set_editor_property("use_authored_hinges", True)
        door_actor.set_editor_property("authored_left_hinge", u.Vector(0.0, -75.8, 0.0))
        door_actor.set_editor_property("authored_right_hinge", u.Vector(0.0, 75.8, 0.0))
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
            d_parts["WindowHingeLeft"].set_relative_location(u.Vector(0.0, -75.8, 0.0), False, False)
            d_parts["WindowHingeLeft"].set_relative_rotation(u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, False)
        if "WindowHingeRight" in d_parts:
            d_parts["WindowHingeRight"].set_relative_location(u.Vector(0.0, 75.8, 0.0), False, False)
            d_parts["WindowHingeRight"].set_relative_rotation(u.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, False)
        try:
            door_actor.refresh_authored_geometry()
        except Exception:
            pass
        u.log(f"[FC-R67-DOOR] Mounted upgraded Normandy Glass-Walnut door {d_label}")

    # --- C. Upgraded Dedicated-4K M4 Fish Drying Rack, M7 Net Frame & M7 Signpost (Dual-State!) ---
    rack_lx, rack_ly, rack_yaw = -430.0, -345.0, 14.0
    rack_gz = local_ground_z_cm(rack_lx, rack_ly)
    net_lx, net_ly, net_yaw = 45.0, -555.0, -8.0
    net_gz = local_ground_z_cm(net_lx, net_ly)
    sign_lx, sign_ly, sign_yaw = -620.0, 235.0, -24.0
    sign_gz = local_ground_z_cm(sign_lx, sign_ly)

    for base_lbl, mesh_nm, loc_xyz, lyaw in (
        ("FC_Yard_FishDryingRack", "SM_FC_FishDryingRack", (rack_lx, rack_ly, rack_gz), rack_yaw),
        ("FC_Yard_DryingNetFrame", "SM_FC_DryingNetFrame", (net_lx,  net_ly,  net_gz),  net_yaw),
        ("FC_Yard_Signpost",       "SM_FC_Signpost",       (sign_lx, sign_ly, sign_gz), sign_yaw),
    ):
        add_child_sm(f"{base_lbl}_Restored", yard_meshes[mesh_nm], loc_xyz,
                     ["FishingCamp.Restored", "FishingCamp.Solid", "FishingCamp.YardHero"],
                     visible=True, solid=True, cast_shadow=True, is_large_struct=False, rel_yaw=lyaw, draw_dist=9500.0)
        add_child_sm(f"{base_lbl}_Wild", yard_meshes[f"{mesh_nm}_Wild"], loc_xyz,
                     ["FishingCamp.Wild", "FishingCamp.YardHero"],
                     visible=False, solid=False, cast_shadow=True, is_large_struct=False, rel_yaw=lyaw, draw_dist=9500.0)

    # M3 Rowboat Anchor Socket + 7 Hanging Dehydrated Salted River Trout on M4 Rack Hooks 1..7!
    sc_boat = add_sub_to(comp_parent, u.SceneComponent, rename_to="Socket_M3_Rowboat_Slip")
    sc_boat.set_mobility(u.ComponentMobility.STATIC)
    sc_boat.set_relative_location(u.Vector(1155.0, -252.0, -145.0), False, False)
    sc_boat.component_tags = [u.Name("FishingCamp.Shared"), u.Name("Socket_M3_Rowboat_Slip")]

    sm_dried_fish = fish_static_meshes["SM_FC_DriedHangingFish"]
    sm_fresh_fish = fish_static_meshes["SM_FC_FreshTrout_Static"]
    fish_scales = [0.96, 1.04, 0.88, 1.00, 0.92, 0.78, 0.76]
    fish_yaws   = [14.0, -22.0, 8.0, -16.0, 26.0, -12.0, 18.0]
    rr_rad = math.radians(rack_yaw)
    rc, rs = math.cos(rr_rad), math.sin(rr_rad)

    hung_fish_count = 0
    for idx_hk, hk in enumerate(yard_manifest["fish_hook_anchors_ue_cm"]):
        hx, hy, hz = hk["local_ue_cm"]
        sx = rack_lx + hx * rc - hy * rs
        sy = rack_ly + hx * rs + hy * rc
        sz = rack_gz + hz
        sc_hk = add_sub_to(comp_parent, u.SceneComponent, rename_to=hk["socket_name"])
        sc_hk.set_mobility(u.ComponentMobility.STATIC)
        sc_hk.set_relative_location(u.Vector(sx, sy, sz), False, False)
        sc_hk.set_relative_rotation(u.Rotator(pitch=0.0, yaw=rack_yaw, roll=0.0), False, False)
        sc_hk.component_tags = [u.Name("FishingCamp.Restored"), u.Name("FishingCamp.M4FishSocket"), u.Name(hk["socket_name"])]
        if hk.get("has_fish", False) and hung_fish_count < len(fish_scales):
            sc_f = fish_scales[hung_fish_count]
            add_child_sm(
                f"FC_Yard_DriedFish_{hung_fish_count + 1:02d}", sm_dried_fish, (sx, sy, sz),
                ["FishingCamp.Restored", "FishingCamp.YardLiving", "FishingCamp.DriedFish"],
                visible=True, solid=False, cast_shadow=True, is_large_struct=False,
                rel_yaw=rack_yaw + fish_yaws[hung_fish_count], scale_xyz=(sc_f, sc_f, sc_f), draw_dist=6500.0,
            )
            hung_fish_count += 1

    # --- D. Upgraded Yard & Covered Veranda Living Area (CAMPFIRE & LOG BENCHES 100% REMOVED!) ---
    reuse_audit = {}

    def seat_prop(label: str, sm_or_path, lx: float, ly: float, target_z: float, yaw_deg: float,
                  scale: float = 1.0, embed_cm: float = 0.0, solid: bool = True, cast_shadow: bool = True,
                  align_long_axis_to_yaw: bool = False, draw_dist: float = 6000.0):
        sm = require(sm_or_path) if isinstance(sm_or_path, str) else sm_or_path
        bb = sm.get_bounding_box()
        dx, dy, dz = float(bb.max.x - bb.min.x), float(bb.max.y - bb.min.y), float(bb.max.z - bb.min.z)
        final_yaw = yaw_deg + (90.0 if (align_long_axis_to_yaw and dy > dx * 1.15) else 0.0)
        lz = target_z - float(bb.min.z) * scale - embed_cm
        add_child_sm(
            label, sm, (lx, ly, lz),
            ["FishingCamp.Restored", "FishingCamp.YardLiving"] + (["FishingCamp.Solid"] if solid else []),
            visible=True, solid=solid, cast_shadow=cast_shadow, is_large_struct=False,
            rel_yaw=final_yaw, scale_xyz=(scale, scale, scale), draw_dist=draw_dist,
        )
        reuse_audit[label] = {
            "asset": sm.get_name(),
            "bb_size_cm": [round(dx * scale, 1), round(dy * scale, 1), round(dz * scale, 1)],
            "local_xyz_cm": [round(lx, 1), round(ly, 1), round(lz, 1)],
        }

    # 1) North Chimney Woodcutting Corner (Approved VillageAB-R1 3A ChoppingBlock + FirewoodStack!)
    seat_prop("FC_Yard_ChoppingBlock", ASSET_CHOPPING_BLOCK, -225.0, 495.0, local_ground_z_cm(-225.0, 495.0), 22.0, scale=0.86, embed_cm=1.5, solid=True)
    seat_prop("FC_Yard_FirewoodStack", ASSET_FIREWOOD_STACK, -105.0, 515.0, local_ground_z_cm(-105.0, 515.0),  0.0, scale=1.00, embed_cm=1.5, solid=True, align_long_axis_to_yaw=True)

    # 2) Covered Lakeside Veranda 3A Handcrafted Coastal Fishing Gear (FL_Z = +50.0 cm, STRICTLY OUTSIDE Y in [-115..+115]!)
    FL_Z = 50.0
    # North Veranda Wing: Approved 3A Wash Barrel + NEW 4K Coopered Catch Tub (w/ 2 fresh trout!) + NEW 4K Mooring Rope Coil!
    seat_prop("FC_Veranda_WashBarrel",   ASSET_WASH_BARREL,                     346.0,  284.0, FL_Z, -35.0, scale=1.0, solid=True,  draw_dist=5500.0)
    seat_prop("FC_Veranda_CatchTub",     yard_meshes["SM_FC_VerandaCatchTub"],  408.0,  214.0, FL_Z,  18.0, scale=1.0, solid=True,  draw_dist=5500.0)
    seat_prop("FC_Veranda_MooringRope",  yard_meshes["SM_FC_VerandaMooringRope"], 356.0, 152.0, FL_Z, 28.0, scale=0.92, solid=False, draw_dist=4800.0)
    # 2 Glistening Fresh River Trout nestled inside the Catch Tub ice/moss bed (Z = FL_Z + 22.0 = 72.0 cm!)
    seat_prop("FC_Veranda_FreshTrout_01", sm_fresh_fish, 403.0, 208.0, FL_Z + 22.0,   32.0, scale=0.86, solid=False, draw_dist=4500.0)
    seat_prop("FC_Veranda_FreshTrout_02", sm_fresh_fish, 413.0, 220.0, FL_Z + 23.2, -138.0, scale=0.80, solid=False, draw_dist=4500.0)

    # South Veranda Wing: Approved 3A Tarp Crates + NEW 4K Bait Bucket + NEW 4K Wicker Creel!
    seat_prop("FC_Veranda_TarpCrates",   ASSET_TARP_CRATES,                      374.0, -256.0, FL_Z,  90.0, scale=0.72, solid=True,  draw_dist=5500.0)
    seat_prop("FC_Veranda_BaitBucket",   yard_meshes["SM_FC_VerandaBaitBucket"], 430.0, -158.0, FL_Z, -24.0, scale=1.00, solid=False, draw_dist=4800.0)
    seat_prop("FC_Veranda_WickerCreel",  yard_meshes["SM_FC_VerandaWickerCreel"],356.0, -148.0, FL_Z,  22.0, scale=1.00, solid=False, draw_dist=4800.0)

    # 3) Interior Angler Workbench Filleting Board: 1 Glistening Fresh River Trout right beside the steel filleting knife!
    #    Workbench filleting board top is UE (203.0, -282.0, Z=137.6 cm); knife is on front-left edge -> fish cleanly centered!
    seat_prop("FC_Int_Workbench_FreshTrout", sm_fresh_fish, 206.0, -284.0, 137.6, 86.0, scale=0.80, solid=False, draw_dist=4000.0)

    # --- E. 6 Calibrated Non-Glare Zero-Shadow Warm Point Lights (Campfire light REMOVED!) ---
    light_specs = [
        ("FC_Light_Hearth",          (  0.0,  285.0, 114.0), 3.25, 7.5,  660.0, 16.0, 28.0, 0.76, 0.22, 2500.0,  500.0, (1.00, 0.56, 0.24)),
        ("FC_Light_Interior",        (  0.0,    0.0, 240.0), 3.55, 6.5,  960.0, 22.0, 40.0, 0.78, 0.20, 2600.0,  550.0, (1.00, 0.78, 0.54)),
        ("FC_Light_WorkbenchLamp",   (222.0, -160.0, 162.0), 1.85, 7.5,  460.0, 12.0, 22.0, 0.76, 0.18, 2200.0,  450.0, (1.00, 0.68, 0.34)),
        ("FC_Light_LandwardLantern", (-318.0,-108.0, 218.0), 2.75, 7.5, 1050.0, 22.0, 40.0, 0.76, 0.20, 3800.0,  850.0, (1.00, 0.72, 0.42)),
        ("FC_Light_VerandaLantern",  ( 318.0,-108.0, 218.0), 2.85, 7.5, 1050.0, 22.0, 40.0, 0.76, 0.20, 3800.0,  850.0, (1.00, 0.72, 0.42)),
        ("FC_Light_PierBeacon",      (1658.0, 112.0,  96.0), 2.80, 8.0, 1680.0, 28.0, 50.0, 0.76, 0.16, 6800.0, 1500.0, (1.00, 0.74, 0.44)),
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

    # --- F. Hearth Fire + Chimney Smoke VFX (Campfire VFX REMOVED!) ---
    for fx_name, fx_asset, fx_loc, fx_sc in [
        ("FC_VFX_HearthFire",   VFX_HEARTH_FIRE,   (0.0, 305.0,  72.0), (0.56, 0.56, 0.60)),
        ("FC_VFX_ChimneySmoke", VFX_CHIMNEY_SMOKE, (0.0, 404.0, 668.0), (0.85, 0.85, 0.85)),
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

    # --- G. Grounded Shore & Plinth Dressing HISM (100% preserved) ---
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
    stone_tfs = {p: [] for p in SHORE_MOSSY_STONES if lib.does_asset_exist(p)}
    fern_tfs  = {p: [] for p in SHORE_FERNS if lib.does_asset_exist(p)}
    stone_keys, fern_keys = list(stone_tfs.keys()), list(fern_tfs.keys())
    for lx, ly in [
        (-365, -132), (-310, -148), (-365, 132), (-310, 148),
        (-210, -390), (-80, -395), (90, -392), (240, -385),
        (-210,  390), (-115, 420), (135, 435), (255, 392),
        (330, -370), (410, -355), (490, -330), (540, -250), (565, -170),
        (330,  370), (415,  350), (485,  325), (545,  245), (565,  175),
        (610, -310), (635,  295),
    ]:
        if stone_keys:
            wx, wy = loc_to_world_xy_cm(lx + rng_d.uniform(-16, 16), ly + rng_d.uniform(-16, 16))
            wz = gz_world_cm(wx, wy) - rng_d.uniform(6.0, 13.0)
            sc = rng_d.uniform(0.55, 0.92)
            stone_tfs[rng_d.choice(stone_keys)].append(u.Transform(
                location=u.Vector(wx, wy, wz),
                rotation=u.Rotator(pitch=rng_d.uniform(-6, 6), yaw=rng_d.uniform(-180, 180), roll=rng_d.uniform(-6, 6)),
                scale=u.Vector(sc, sc, sc * rng_d.uniform(0.75, 0.95)),
            ))
    for lx, ly in [
        (-285, -365), (-180, -415), (45, -420), (210, -405), (350, -390), (470, -365),
        (-285,  365), (-165,  435), (175, 455), (295,  405), (445,  375),
        (-420, -210), (-415,  220), (-360, -290), (-355,  295),
    ]:
        if fern_keys:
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

    if not save_utils.save_map(fc_world, FC_MAP):
        raise RuntimeError(f"Failed saving sublevel {FC_MAP}")
    u.log(f"[FC-R67-SUBLEVEL] Saved {FC_MAP} (2 glass-walnut doors, 7 hanging salted fish, 3 fresh catch fish, 3A veranda gear, 0 campfire/benches!)")

    # -------------------------------------------------------------------------
    # 5. LOAD L_ForestPathVillage + MOUNT STAGE L_ForestFishingCabin
    #    RUN 34 LIVE CHAOS PHYSICS RAYCAST TESTS + LIVE AQUATIC ECOSYSTEM QA!
    # -------------------------------------------------------------------------
    vw = save_utils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    if not u.EditorLevelUtils.add_level_to_world_with_transform(vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform()):
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin!")

    ray_tests = [
        ("Door_Landward_LeftLeaf_Solid",    (-315,  -38, 145), (-225,  -38, 145), True,  True),
        ("Door_Landward_RightLeaf_Solid",   (-315,   38, 145), (-225,   38, 145), True,  True),
        ("Door_Lakeside_LeftLeaf_Solid",    ( 225,  -38, 145), ( 315,  -38, 145), True,  True),
        ("Door_Lakeside_RightLeaf_Solid",   ( 225,   38, 145), ( 315,   38, 145), True,  True),
        ("Yard_M4_FishDryingRack_Solid",    (rack_lx, rack_ly, 210), (rack_lx, rack_ly, 20), True,  False),
        ("Yard_M7_DryingNetFrame_Solid",    (net_lx,  net_ly,  210), (net_lx,  net_ly,  20), True,  False),
        ("Yard_M7_Signpost_Solid",          (sign_lx, sign_ly, 240), (sign_lx, sign_ly, 20), True,  False),
        ("OPEN_FormerCampfireMeadow_Clear", (-760, -565, 55),  (-540, -565,  55), False, False),
        ("OPEN_FormerBench01_Clear",        (-880, -475, 45),  (-770, -475,  45), False, False),
        ("Yard_ChoppingBlock_Solid",        (-225,  495, 130), (-225,  495,  10), True,  False),
        ("Veranda_WashBarrel_Solid",        ( 346,  284, 145), ( 346,  284,  52), True,  False),
        ("Veranda_CatchTub_Solid",          ( 408,  214, 120), ( 408,  214,  52), True,  False),
        ("Veranda_TarpCrates_Solid",        ( 374, -256, 165), ( 374, -256,  52), True,  True),
        ("Cabin_VerandaFrontRail_North",    (410,  234, 105), (540,  234, 105), True,  False),
        ("Cabin_VerandaFrontRail_South",    (410, -234, 105), (540, -234, 105), True,  False),
        ("Cabin_VerandaSideRail_North",     (380,  280, 105), (380,  420, 105), True,  False),
        ("Cabin_VerandaSideRail_South",     (380, -280, 105), (380, -420, 105), True,  False),
        ("Pier_StairRail_North_Upper",      (490+44,  45, 88), (490+44, 155, 88), True, False),
        ("Pier_StairRail_South_Upper",      (490+44, -45, 88), (490+44,-155, 88), True, False),
        ("Pier_WalkNorthRail",              (490+575, 40,-10), (490+575,165,-10), True, False),
        ("Pier_WalkSouthRail_WestOfSlip",   (490+344,-40,-10), (490+344,-165,-10),True, False),
        ("Pier_WalkSouthRail_EastOfSlip",   (490+890,-40,-10), (490+890,-165,-10),True, False),
        ("Pier_THead_NorthOuterRail",       (490+1164,140,-10),(490+1164,260,-10),True, False),
        ("Pier_THead_SouthOuterRail",       (490+1164,-140,-10),(490+1164,-260,-10),True,False),
        ("Int_BunkBed_Solid",               (-194, -239, 165), (-194, -239,  55), True, False),
        ("Int_AnglerWorkbench_Solid",       ( 209, -238, 165), ( 209, -238,  55), True, False),
        ("Int_RodRack_Solid",               ( 216,  300, 210), ( 216,  300,  55), True, False),
        ("OPEN_RoadApproachToPorch",        (-720,    0, 125), (-320,    0, 125), False,False),
        ("OPEN_InteriorCentralCorridor",    (-215,    0, 145), ( 215,    0, 145), False,False),
        ("OPEN_VerandaCentralToPier",       ( 315,    0, 145), ( 560,    0, 115), False,False),
        ("OPEN_PierStairwayCenter",         (490+10,  0, 110), (490+210, 0,  25), False,False),
        ("OPEN_PierSouthBoatSlip",          (490+660,-20,-10), (490+660,-200,-10),False,False),
        ("OPEN_PierTHeadFrontCasting",      (490+1150,0, -10), (490+1360, 0, -10),False,False),
    ]

    ray_results = []
    ray_failures = []
    for rname, p0_l, p1_l, exp_hit, trace_c in ray_tests:
        hit = u.SystemLibrary.line_trace_single(
            vw, cab_world(*p0_l), cab_world(*p1_l),
            u.TraceTypeQuery.TRACE_TYPE_QUERY1, trace_c, [], u.DrawDebugTrace.NONE, True,
        )
        got_hit = hit is not None
        ok = (got_hit == exp_hit)
        hit_nm = hit.to_tuple()[9].get_name() if (hit and hit.to_tuple()[9]) else None
        ray_results.append({"name": rname, "expected": exp_hit, "got": got_hit, "hit_comp": hit_nm, "ok": ok})
        if not ok:
            ray_failures.append(rname)
        u.log(f"[FC-R67-RAY] {'PASS' if ok else 'FAIL'} | {rname:34s} | exp={str(exp_hit):5s} got={str(got_hit):5s} | comp={hit_nm}")

    # --- LIVE C++ AQUATIC ECOSYSTEM SPAWN & HYDROLOGY AUDIT! ---
    region = None
    for a in actors_sub.get_all_level_actors():
        if a.get_class().get_name() == "ForestVillageRegion":
            region = a
            break
    if not region:
        raise RuntimeError("Missing AForestVillageRegion in L_ForestPathVillage!")

    pier_tip_world = cab_world(1600.0, 0.0, -145.0)
    fish_total = int(region.spawn_aquatic_ecosystem_preview(pier_tip_world, 2.0))
    u.log(f"[FC-R67-ECO] SpawnAquaticEcosystemPreview spawned {fish_total} live swimming River Trout!")

    # Locate all spawned fish skeletal mesh components & find best lake & stream camera focus points!
    fish_locs = []
    stream_fish_locs = []
    pier_fish_locs = []
    for sc in region.get_components_by_class(u.SkeletalMeshComponent):
        if sc.get_skeletal_mesh_asset() and "RiverTrout" in sc.get_skeletal_mesh_asset().get_name():
            loc = sc.get_world_location()
            fish_locs.append((loc.x, loc.y, loc.z))
            dist_pier = math.hypot(loc.x - pier_tip_world.x, loc.y - pier_tip_world.y)
            if dist_pier < 3200.0:
                pier_fish_locs.append((loc.x, loc.y, loc.z))
            if loc.x > -24000.0:  # East Stream corridor north of Emerald Lake!
                stream_fish_locs.append((loc.x, loc.y, loc.z))
    u.log(f"[FC-R67-ECO] Verified {len(fish_locs)} live fish SkeletalMeshComponents | near_pier={len(pier_fish_locs)} | east_stream={len(stream_fish_locs)}")
    if fish_total < 80 or len(pier_fish_locs) < 4 or len(stream_fish_locs) < 10:
        raise RuntimeError(f"Aquatic ecosystem population gate FAILED: total={fish_total} near_pier={len(pier_fish_locs)} stream={len(stream_fish_locs)}")

    # Compute exact stream & pier fish cluster centers for crisp D3D12 verification shots!
    if pier_fish_locs:
        pf_x = sum(p[0] for p in pier_fish_locs[:6]) / min(6, len(pier_fish_locs))
        pf_y = sum(p[1] for p in pier_fish_locs[:6]) / min(6, len(pier_fish_locs))
        pf_z = sum(p[2] for p in pier_fish_locs[:6]) / min(6, len(pier_fish_locs))
    else:
        pf_x, pf_y, pf_z = pier_tip_world.x, pier_tip_world.y, -815.0

    # Pick a clean East Stream school cluster (cluster nearest the first stream fish!)
    s0 = stream_fish_locs[0]
    s_grp = [p for p in stream_fish_locs if math.hypot(p[0] - s0[0], p[1] - s0[1]) < 900.0]
    sf_x = sum(p[0] for p in s_grp) / len(s_grp)
    sf_y = sum(p[1] for p in s_grp) / len(s_grp)
    sf_z = sum(p[2] for p in s_grp) / len(s_grp)

    # -------------------------------------------------------------------------
    # 6. 8-ANGLE FULL-PRECISION D3D12 SM6 QA CAPTURE (full-tri + full-4K mip!)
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

    REVIEWS.mkdir(parents=True, exist_ok=True)
    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(-900.0, 0.0, 260.0), u.Rotator())
    cap_actor.set_actor_label("FC_R67_QA_Capturer")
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
    pp.set_editor_property("auto_exposure_bias", 1.05)
    cap.set_editor_property("post_process_settings", pp)

    shots = [
        ("01_Landward_Doors_And_Signpost",      cab_world(-940,   95, 205), cab_world(-320,   45, 162), 64.0, 1.05),
        ("02_M4_Rack_Loaded_SaltedFish_Macro",  cab_world(-495, -625, 152), cab_world(rack_lx, rack_ly, 125), 50.0, 1.15),
        ("03_M7_NetFrame_And_CleanMeadow",      cab_world(-310, -820, 175), cab_world(  40, -530, 122), 56.0, 1.05),
        ("04_Lakeside_Veranda_Doors_And_Gear",  cab_world( 615,  300, 195), cab_world( 325,   55, 118), 62.0, 1.25),
        ("05_Interior_Workbench_FreshTrout",    cab_world(  65, -165, 192), cab_world( 212, -255, 134), 52.0, 1.75),
        ("06_Camp_Overview_NoCampfire",         cab_world(-1080,-940, 740), cab_world(  40,  -80, 115), 56.0, 1.05),
        ("07_EmeraldLake_Pier_LiveFishSchools", u.Vector(pf_x - 360.0, pf_y - 310.0, pf_z + 320.0), u.Vector(pf_x, pf_y, pf_z), 50.0, 1.15),
        ("08_EastStream_Pool_LiveRheotaxisFish",u.Vector(sf_x - 280.0, sf_y - 240.0, sf_z + 260.0), u.Vector(sf_x, sf_y, sf_z), 48.0, 1.15),
    ]

    scratch_pkg = f"{FC_ROOT}/TmpRefl_R67QA"
    try:
        if region and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(vw, [region], scratch_pkg, cab_world(0, 0, 180), 128)
        # Warm-up pass across all 8 views to stream full Nanite clusters + 4K texture mips!
        for _, eye, tgt, fov, _ in shots:
            cap_actor.set_actor_location(eye, False, True)
            cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
            cap.fov_angle = fov
            cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()

        for sname, eye, tgt, fov, exp in shots:
            pp = cap.get_editor_property("post_process_settings")
            pp.set_editor_property("auto_exposure_bias", exp)
            cap.set_editor_property("post_process_settings", pp)
            cap_actor.set_actor_location(eye, False, True)
            cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
            cap.fov_angle = fov
            for _ in range(6):
                cap.capture_scene()
            u.RenderingLibrary.export_render_target(vw, rt, str(REVIEWS), f"{sname}.png")
            u.log(f"[FC-R67-QA] Captured full-Nanite {sname}.png")
    finally:
        actors_sub.destroy_actor(cap_actor)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)

    audit = {
        "batch": "FishingCabin-R67",
        "timestamp": datetime.datetime.now().isoformat(),
        "campfire_and_benches_removed": True,
        "upgraded_doors": ["SM_FC_DoorLeaf_L", "SM_FC_DoorLeaf_R"],
        "hung_dried_salted_fish_count": hung_fish_count,
        "fresh_catch_trout_count": 3,
        "aquatic_ecosystem_live_fish_total": fish_total,
        "aquatic_ecosystem_near_pier": len(pier_fish_locs),
        "aquatic_ecosystem_east_stream": len(stream_fish_locs),
        "ray_tests_total": len(ray_results),
        "ray_tests_passed": len(ray_results) - len(ray_failures),
        "ray_failures": ray_failures,
        "ray_results": ray_results,
        "props_audit": reuse_audit,
        "all_gates_clear": (len(ray_failures) == 0 and hung_fish_count == 7 and fish_total >= 80),
    }
    (BATCH / "fishing-cabin-r67-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    if ray_failures:
        raise RuntimeError(f"CHAOS RAYCAST GATE FAILED: {ray_failures}")
    print(f"FISHING_CABIN_R67_UE_OK rays={len(ray_results)}/{len(ray_results)} hung_fish={hung_fish_count} eco_fish={fish_total}")


def stitch_qa_sheet():
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np

    tiles = [
        ("1. 陆侧新双门(认可胡桃木+2x2铅框玻璃+锻铁) & 升级鱼形路牌", REVIEWS / "01_Landward_Doors_And_Signpost.png"),
        ("2. 升级 M4 4K晾鱼架(石板雨檐 + 7尾风干咸鱼&3D麻绳尾扣)", REVIEWS / "02_M4_Rack_Loaded_SaltedFish_Macro.png"),
        ("3. 升级 M7 4K晒网架(深橡木+八角石墩+3D网) & 清空原篝火草地", REVIEWS / "03_M7_NetFrame_And_CleanMeadow.png"),
        ("4. 临湖宽廊新双门 + 4K手造活鱼木盆(2鲜鱼)/柳编鱼篓/饵桶/盘绳", REVIEWS / "04_Lakeside_Veranda_Doors_And_Gear.png"),
        ("5. 室内渔具砧板案面(鲜鱼+片鱼刀) & 玻璃门透光", REVIEWS / "05_Interior_Workbench_FreshTrout.png"),
        ("6. 钓鱼小屋完整营地俯瞰(已彻底移除篝火/烤架/双原木长凳)", REVIEWS / "06_Camp_Overview_NoCampfire.png"),
        ("7. 翠影湖栈桥浅湾实拍 — C++ Boids 活鱼族群实时游弋", REVIEWS / "07_EmeraldLake_Pier_LiveFishSchools.png"),
        ("8. 东溪深潭实拍 — C++ 逆流趋流(Rheotaxis) 溪鳟生态分布", REVIEWS / "08_EastStream_Pool_LiveRheotaxisFish.png"),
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
    draw.text((pad, 14), "FishingCabin-R67 • UE 5.8 D3D12 SM6 8视角全景验收板 (双门/4K外景/7风干鱼/去篝火/翠影湖&东溪Boids鱼群)", fill=(240, 244, 250), font=font_h)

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

    out_sheet = REVIEWS / "FishingCabin_R67_D3D12_QA_Sheet.png"
    sheet.save(out_sheet, optimize=True)
    sheet.save(ART_DIR / "FishingCabin_R67_D3D12_QA_Sheet.png", optimize=True)
    print(f"FISHING_CABIN_R67_STITCH_OK -> {out_sheet} | white={white_stats}")


def publish_stage():
    """Atomically publish ONLY Stage Content/ForestPathStudy/VillageRegion/FishingCabin/* -> Formal Content with backup & rollback!"""
    check_no_editor()
    audit_p = BATCH / "fishing-cabin-r67-audit.json"
    audit = json.loads(audit_p.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError(f"Refusing publish: all_gates_clear is False in {audit_p}")

    stage_fc = STAGE / "Content/ForestPathStudy/VillageRegion/FishingCabin"
    formal_fc = FORMAL_CONTENT / "ForestPathStudy/VillageRegion/FishingCabin"
    if not stage_fc.is_dir() or is_reparse_point(stage_fc):
        raise RuntimeError(f"Invalid Stage FishingCabin dir: {stage_fc}")

    BEFORE.mkdir(parents=True, exist_ok=True)
    published = []
    added = []
    for src in sorted(stage_fc.rglob("*")):
        if not src.is_file() or src.suffix.lower() not in (".uasset", ".umap"):
            continue
        rel = src.relative_to(stage_fc)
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
            added.append(str(rel).replace("\\", "/"))
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        published.append({
            "rel": str(rel).replace("\\", "/"),
            "size_bytes": dst.stat().st_size,
            "sha256_before": dst_sha,
            "sha256_after": src_sha,
        })

    # Write PowerShell rollback script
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
    rb_lines.append("Write-Host 'FISHING_CABIN_R67_ROLLBACK_OK'")
    rb_path = BATCH / "rollback_fishing_cabin_r67.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "FishingCabin-R67",
        "published_at": datetime.datetime.now().isoformat(),
        "changed_count": len(published),
        "added_count": len(added),
        "rollback_script": str(rb_path),
        "files": published,
    }
    (BATCH / "published.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_CABIN_R67_PUBLISH_OK changed={len(published)} added={len(added)} rollback={rb_path}")


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_qa_sheet()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_bake_and_qa()
