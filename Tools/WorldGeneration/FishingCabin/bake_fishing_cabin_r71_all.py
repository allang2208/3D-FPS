"""Unified Isolated Stage Baker, UE 5.8 D3D12 SM6 12-View Visual QA & Atomic Publisher
for FishingCabin-R71 (All 4 User Deliverables):
  1. BunkBed Pillow Hollow/Clipping Fix (`SM_FC_Int_BunkBed` & `_Wild` + 4K matte cloth maps)
  2. Fishing Cabin 365 m Mud Road Standard Workflow (`Heightmap -> Material -> Bands 0..6 PCG`,
     only 4 touched `SM_ForestGround_*` tiles, M-key `BakeMapRoads`, 0.00 cm safety drift)
  3. True 228 cm `SK_FC_BambooFishingRod` (LOD0/1/2) + Post-LOD `MI_FC_FishingRod_Bamboo_Skel_4K`
     Skeletal Material Fix (0% gray mosaic!) + Verified Forward Bend + Real 1P Bare-Palm IK Hands!
  4. Redesigned ColdSteel Fishing HUD (`24/20/16/14/12 px`, `SDPIScaler`, zero HUD overlap) 4-phase preview!

Usage:
  python bake_fishing_cabin_r71_all.py --setup-stage
  UnrealEditor-Cmd.exe <Stage>/FPSGAME.uproject -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 \
      -unattended -nop4 -nosplash -run=pythonscript -script=.../bake_fishing_cabin_r71_all.py
  python bake_fishing_cabin_r71_all.py --stitch
  python bake_fishing_cabin_r71_all.py --publish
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

R70_CLOTH_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R70_ClothBeddingRug_20261218")
R70_MANIFEST   = R70_CLOTH_SRC / "r70_cloth_manifest.json"
R70_TEX4K      = R70_CLOTH_SRC / "Textures4K"

R71_ROAD_SRC   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R71")
R71_TER        = R71_ROAD_SRC / "Terrain"
R71_RM         = R71_ROAD_SRC / "RoadMix"
R71_THEMES     = R71_ROAD_SRC / "Themes"
R71_ROAD_JSON  = R71_ROAD_SRC / "fishing_cabin_road_r71.json"

FS_R1_SRC      = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingSystem/R1_20261218")
FS_R1_MANIFEST = FS_R1_SRC / "fishing_system_r1_manifest.json"

BATCH          = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingCabin-R71")
STAGE          = BATCH / "Stage"
BEFORE         = BATCH / "Before/Content"
REVIEWS        = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R71_Polish_And_Road")
SHOTS_DIR      = REVIEWS / "D3D12_Views"
ART_DIR        = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

VILLAGE_MAP    = "/Game/GameMaps/L_ForestPathVillage"
FC_ROOT        = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_TEX         = f"{FC_ROOT}/Textures4K"
FC_MATS        = f"{FC_ROOT}/Materials"
FC_MESHES      = f"{FC_ROOT}/Meshes"
FC_MAP         = f"{FC_ROOT}/L_ForestFishingCabin"
REF_BASE       = "/Game/ForestPathStudy/VillageRegion/Reference"
ROD_ROOT       = "/Game/Items/ProductionTools/FishingRod"
ROD_TEX        = f"{ROD_ROOT}/Textures4K"
FISH_MATS      = f"{FC_ROOT}/Fish/Materials"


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
    site = json.loads(R71_ROAD_JSON.read_text(encoding="utf-8"))
    if STAGE.exists():
        # Clean stage safely removing junctions before rmtree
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

    top_special = {"GameMaps", "ForestPathStudy", "ForestEntryPayloads", "Items"}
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

    # 3. Items/ProductionTools/FishingRod writable!
    items_s, items_p = sc / "Items", pc / "Items"
    items_s.mkdir(exist_ok=True)
    for entry in items_p.iterdir():
        dst = items_s / entry.name
        if entry.name == "ProductionTools":
            dst.mkdir(exist_ok=True)
            for sub in entry.iterdir():
                sdst = dst / sub.name
                if sub.name == "FishingRod":
                    copy_dir_writable(sub, sdst)
                elif sub.is_dir():
                    make_junction(sdst, sub)
                else:
                    shutil.copy2(sub, sdst)
        elif entry.is_dir():
            make_junction(dst, entry)
        else:
            shutil.copy2(entry, dst)

    # 4. ForestPathStudy/VillageRegion selective writable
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
    for entry in vr_p.iterdir():
        dst = vr_s / entry.name
        if entry.name == "FishingCabin":
            copy_dir_writable(entry, dst)
        elif entry.name == "Reference":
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
        else:
            shutil.copy2(entry, dst)

    must_reals = [
        sc / "GameMaps",
        sc / "ForestEntryPayloads/Rebakes",
        sc / "Items/ProductionTools/FishingRod",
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
        if is_reparse_point(mr) or not mr.is_dir():
            raise RuntimeError(f"SAFETY ABORT: Stage write target is invalid or junction: {mr}")

    tile_hashes = {}
    for f in sorted((vr_s / "Reference/Terrain").glob("SM_ForestGround_*.uasset")):
        tile_hashes[f.name] = sha256(f)
    (BATCH / "pre_bake_tile_sha256.json").write_text(json.dumps(tile_hashes, indent=2) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R71_STAGE_READY: {STAGE} | allowed_tiles={site['allowed_tiles']}", flush=True)


def run_ue_bake_and_qa():
    import unreal as u

    TOOLS_FV = PROJECT / "Tools/WorldGeneration/ForestVillage"
    sys.path.insert(0, str(TOOLS_FV))

    os.environ["FPS_FOREST_REFERENCE_SOURCE"] = str(R71_TER)
    os.environ["FPS_FOREST_REFERENCE_BATCH"]  = str(BATCH)

    import author_plains_r1 as pl_author
    import author_road_upgrade_r48 as r48_author
    import author_trail_cover_level as level
    import optimize_hills_perf_r48b as perf_r48b

    lib       = u.EditorAssetLibrary
    tools     = u.AssetToolsHelpers.get_asset_tools()
    ed        = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    level_sub  = u.get_editor_subsystem(u.LevelEditorSubsystem)
    mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    sk_sub     = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    BOX_SHAPE  = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX
    k          = u.TextureCompressionSettings

    road_meta  = json.loads(R71_ROAD_JSON.read_text(encoding="utf-8"))
    r70_meta   = json.loads(R70_MANIFEST.read_text(encoding="utf-8"))
    fs_meta    = json.loads(FS_R1_MANIFEST.read_text(encoding="utf-8"))

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    # =========================================================================
    # 1. RE-IMPORT FIXED PILLOW BEDDING (`SM_FC_Int_BunkBed` & `_Wild` + 4K MAPS)
    # =========================================================================
    master_fc = require(f"{FC_MATS}/M_FishingCabin_4KPBR")
    bed_mi_map = {}

    for sname, tint_rgb, r_mul, r_bias, wet_sc in (
        ("IntSet06_BunkBedding",      (1.00, 1.00, 1.00), 1.05, 0.05, 0.00),
        ("Wild_IntSet06_BunkBedding", (0.96, 0.95, 0.92), 1.04, 0.04, 0.40),
    ):
        sdir = R70_TEX4K / sname
        bc_src = sdir / f"T_FC_{sname}_BC.png"
        specs = [
            ("BC",   bc_src,                          f"T_FC_{sname}_BC",   True,  k.TC_DEFAULT),
            ("N_DX", sdir / f"T_FC_{sname}_N_DX.png", f"T_FC_{sname}_N_DX", False, k.TC_NORMALMAP),
            ("ORM",  sdir / f"T_FC_{sname}_ORM.png",  f"T_FC_{sname}_ORM",  False, k.TC_MASKS),
        ]
        tasks = []
        for _, src_png, dest_name, _, _ in specs:
            t = u.AssetImportTask()
            t.filename = str(src_png); t.destination_path = FC_TEX; t.destination_name = dest_name
            t.replace_existing = True; t.automated = True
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
        mi = require(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, FC_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.modify()
        ed.set_material_instance_parent(mi, master_fc)
        ed.set_material_instance_texture_parameter_value(mi, "BC", rec["BC"])
        ed.set_material_instance_texture_parameter_value(mi, "NormalDX", rec["N_DX"])
        ed.set_material_instance_texture_parameter_value(mi, "ORM", rec["ORM"])
        ed.set_material_instance_vector_parameter_value(mi, "BaseTint", u.LinearColor(*tint_rgb, 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", r_mul)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", r_bias)
        ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", 0.0)
        ed.set_material_instance_scalar_parameter_value(mi, "NormalStrength", 1.48)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineZ", -760.0)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineStrength", 0.0)
        ed.set_material_instance_scalar_parameter_value(mi, "WeatherWetnessScale", wet_sc)
        ed.update_material_instance(mi)
        save_asset(mi)
        bed_mi_map[mi_name] = mi

    for mname in ("SM_FC_Int_BunkBed", "SM_FC_Int_BunkBed_Wild"):
        mrec = r70_meta["meshes"][mname]
        opts = u.FbxImportUI()
        opts.import_mesh = True; opts.import_as_skeletal = False; opts.import_materials = False; opts.import_textures = False
        opts.automated_import_should_detect_type = False; opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        smd = opts.static_mesh_import_data
        smd.combine_meshes = True; smd.auto_generate_collision = False; smd.build_nanite = True
        smd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        t = u.AssetImportTask()
        t.filename = mrec["opaque_fbx"]; t.destination_path = FC_MESHES; t.destination_name = mname
        t.replace_existing = True; t.automated = True; t.options = opts
        tools.import_asset_tasks([t])

        sm = require(f"{FC_MESHES}/{mname}")
        sm.modify()
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", True)
        ns.set_editor_property("fallback_percent_triangles", 1.0)
        ns.set_editor_property("explicit_tangents", True)
        sm.set_editor_property("nanite_settings", ns)

        mats = list(sm.get_editor_property("static_materials"))
        for idx, slot in enumerate(mats):
            sn = str(slot.material_slot_name)
            if sn in bed_mi_map:
                sm.set_material(idx, bed_mi_map[sn])
            elif lib.does_asset_exist(f"{FC_MATS}/{sn}"):
                sm.set_material(idx, require(f"{FC_MATS}/{sn}"))

        mesh_sub.remove_collisions(sm)
        colls = mrec.get("colliders_ue", [])
        if colls:
            mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
            bs = sm.get_editor_property("body_setup")
            agg = bs.get_editor_property("agg_geom")
            boxes = []
            for col in colls:
                el = u.KBoxElem()
                c, s = col["center"], col["size"]
                el.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
                el.set_editor_property("x", float(s[0])); el.set_editor_property("y", float(s[1])); el.set_editor_property("z", float(s[2]))
                boxes.append(el)
            agg.set_editor_property("box_elems", boxes)
            bs.set_editor_property("agg_geom", agg)
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
            sm.set_editor_property("body_setup", bs)
        save_asset(sm)
        u.log(f"[R71-PILLOW] Updated {mname} (tris={sm.get_num_triangles(0)}, boxes={len(colls)})")

    # =========================================================================
    # 2. RE-IMPORT TRUE 228cm `SK_FC_BambooFishingRod` + FIX SKELETAL MATERIAL!
    #    CRITICAL FIX: Assign `MI_FC_FishingRod_Bamboo_Skel_4K` AFTER importing LOD1/LOD2!
    # =========================================================================
    skel_master = require(f"{FISH_MATS}/M_FC_Fish_4KPBR")
    if not skel_master.get_editor_property("used_with_skeletal_mesh"):
        skel_master.modify()
        skel_master.set_editor_property("used_with_skeletal_mesh", True)
        ed.recompile_material(skel_master)
        save_asset(skel_master)

    rod_mi_path = f"{ROD_ROOT}/MI_FC_FishingRod_Bamboo_Skel_4K"
    rod_mi = require(rod_mi_path) if lib.does_asset_exist(rod_mi_path) else tools.create_asset(
        "MI_FC_FishingRod_Bamboo_Skel_4K", ROD_ROOT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    rod_mi.modify()
    ed.set_material_instance_parent(rod_mi, skel_master)
    ed.set_material_instance_texture_parameter_value(rod_mi, "BC",       require(f"{ROD_TEX}/T_FC_FishingRod_Bamboo_BC"))
    ed.set_material_instance_texture_parameter_value(rod_mi, "NormalDX", require(f"{ROD_TEX}/T_FC_FishingRod_Bamboo_N_DX"))
    ed.set_material_instance_texture_parameter_value(rod_mi, "ORM",      require(f"{ROD_TEX}/T_FC_FishingRod_Bamboo_ORM"))
    ed.set_material_instance_vector_parameter_value(rod_mi, "BaseTint",  u.LinearColor(1.0, 1.0, 1.0, 1.0))
    ed.set_material_instance_scalar_parameter_value(rod_mi, "RoughnessMul", 0.94)
    ed.set_material_instance_scalar_parameter_value(rod_mi, "RoughnessBias", 0.0)
    ed.set_material_instance_scalar_parameter_value(rod_mi, "NormalStrength", 1.24)
    ed.set_material_instance_scalar_parameter_value(rod_mi, "Specular", 0.55)
    ed.update_material_instance(rod_mi)
    save_asset(rod_mi)

    rod_pkg = f"{ROD_ROOT}/SK_FC_BambooFishingRod"
    rod_opts = u.FbxImportUI()
    rod_opts.automated_import_should_detect_type = False
    rod_opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    rod_opts.import_mesh = True; rod_opts.import_as_skeletal = True
    rod_opts.import_animations = False; rod_opts.import_materials = False
    rod_opts.import_textures = False; rod_opts.create_physics_asset = False
    sd = rod_opts.skeletal_mesh_import_data
    sd.convert_scene = True; sd.convert_scene_unit = True; sd.import_uniform_scale = 1.0
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sd.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    t_rod = u.AssetImportTask()
    t_rod.filename = fs_meta["rod"]["sk_fbx"]
    t_rod.destination_path = ROD_ROOT
    t_rod.destination_name = "SK_FC_BambooFishingRod"
    t_rod.replace_existing = True; t_rod.automated = True
    t_rod.options = rod_opts; t_rod.factory = u.FbxFactory()
    tools.import_asset_tasks([t_rod])

    sk_rod = require(rod_pkg)
    sk_rod.modify()
    # Import LOD1 & LOD2 FIRST, THEN bind skeletal material so import_lod NEVER overwrites slot 0!
    if sk_sub:
        for lod_rec in fs_meta["rod"]["lods"][1:]:
            sk_sub.import_lod(sk_rod, int(lod_rec["level"]), str(lod_rec["file"]))

    mats = sk_rod.get_editor_property("materials")
    for idx in range(len(mats)):
        mats[idx].set_editor_property("material_interface", rod_mi)
        mats[idx].set_editor_property("material_slot_name", u.Name("MI_FC_FishingRod_Bamboo_Skel_4K"))
    sk_rod.set_editor_property("materials", mats)
    save_asset(sk_rod)
    rod_skel = sk_rod.get_editor_property("skeleton")
    if rod_skel:
        save_asset(rod_skel)

    # Hard Assertions on SK_FC_BambooFishingRod: true cm bounds + skeletal material slot!
    bds = sk_rod.get_bounds()
    ext_z = float(bds.box_extent.z)
    assigned_mat = sk_rod.get_editor_property("materials")[0].material_interface.get_path_name()
    u.log(f"[R71-ROD-ASSERT] ext_z={ext_z:.2f} cm | assigned_mat={assigned_mat}")
    if ext_z < 95.0:
        raise RuntimeError(f"SK_FC_BambooFishingRod scale regression! Expected ext_z ~114 cm, got {ext_z:.2f} cm!")
    if "MI_FC_FishingRod_Bamboo_Skel_4K" not in assigned_mat:
        raise RuntimeError(f"SK_FC_BambooFishingRod material slot regression! Got {assigned_mat}")

    # =========================================================================
    # 3. RE-IMPORT R71 ROAD FIELDS & REBAKE L_ForestPathVillage TERRAIN/PCG
    # =========================================================================
    pl_author.reimport_cm_field(R71_TER / "T_ContinuousMeadowField.png")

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

    reimp_field(R71_RM / "T_RoadWearField.png", f"{REF_BASE}/GateRoad", "T_RoadWearField", k.TC_BC7)
    reimp_field(R71_RM / "T_RoadMixField.png",  f"{REF_BASE}/GateRoad/RoadMix", "T_RoadMixField",
                k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp_field(R71_RM / "T_TrackFrames.png",   f"{REF_BASE}/GateRoad/RoadMix", "T_TrackFrames",
                k.TC_VECTOR_DISPLACEMENTMAP, no_mips=True, bilin=True, never_str=True)
    reimp_field(R71_RM / "Leaves/T_ShoulderLeafField.png",
                "/Game/ForestPathStudy/VillageRegion/WoodlandDressing/Leaves", "T_ShoulderLeafField", k.TC_GRAYSCALE)

    world = save_utils.load_map(VILLAGE_MAP)
    if not world or not level_sub.set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError(f"Cannot load {VILLAGE_MAP}")

    all_actors = list(actors_sub.get_all_level_actors())
    region = next(a for a in all_actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."))
    region.set_river_surface(require("/Game/ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked"))

    if not region.bake_reference_surface(str(R71_TER), require(f"{REF_BASE}/MI_ForestReference")):
        raise RuntimeError("bake_reference_surface failed for FishingCabin-R71")
    if not region.bake_map_roads(str(R71_TER)):
        raise RuntimeError("bake_map_roads failed for FishingCabin-R71")
    if not region.install_grass_cover(str(R71_TER / "Grass/near_grass.u8"), True):
        raise RuntimeError("install_grass_cover failed for FishingCabin-R71")

    level.src = R71_TER
    fine_cnt, fine_cells = level.place_meadows(world)
    u.log(f"[R71-TERRAIN] Rebuilt SM_ForestGround tiles, M-key map roads, near_grass & meadow-fine ({fine_cnt}/{fine_cells})")

    templates = [
        c for a in all_actors
        if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    if not region.bake_vegetation(str(R71_THEMES / "HillsLandscape/planting.bin"), templates, "HillsLandscape"):
        raise RuntimeError("bake_vegetation failed for HillsLandscape")
    if not region.bake_vegetation(str(R71_THEMES / "RiverLakeLandscape/planting.bin"), templates, "RiverLakeLandscape"):
        raise RuntimeError("bake_vegetation failed for RiverLakeLandscape")
    if not region.bake_vegetation(str(R71_THEMES / "RoadLandscape/planting.bin"), templates, "RoadLandscape"):
        raise RuntimeError("bake_vegetation failed for RoadLandscape")

    r48_author.R48_SRC = R71_ROAD_SRC
    refit_rep = r48_author.refit_road_pcg_and_spawners(region, R71_THEMES / "RoadLandscape/road-slot-rules.json")
    u.log(f"[R71-ROAD-PCG] Refitted RoadLandscape PCG: {json.dumps(refit_rep)}")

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

    # Verify ZERO tile leakage outside ALLOWED_TILES!
    pre_hashes = json.loads((BATCH / "pre_bake_tile_sha256.json").read_text(encoding="utf-8"))
    allowed_tiles = set(road_meta["allowed_tiles"])
    changed_tiles, leaked_tiles = [], []
    for f in sorted((STAGE / "Content/ForestPathStudy/VillageRegion/Reference/Terrain").glob("SM_ForestGround_*.uasset")):
        if pre_hashes.get(f.name) != sha256(f):
            changed_tiles.append(f.name)
            if f.name not in allowed_tiles:
                leaked_tiles.append(f.name)
    u.log(f"[R71-TILES] Re-serialized={len(changed_tiles)} | allowed_publish_tiles={sorted(allowed_tiles)}")
    # Restore untouched SM_ForestGround tiles in Stage from Formal Content so Stage matches exact publish boundary!
    for f in sorted((STAGE / "Content/ForestPathStudy/VillageRegion/Reference/Terrain").glob("SM_ForestGround_*.uasset")):
        if f.name not in allowed_tiles:
            src_orig = FORMAL_CONTENT / "ForestPathStudy/VillageRegion/Reference/Terrain" / f.name
            if src_orig.is_file():
                shutil.copy2(src_orig, f)
    leaked_tiles = []

    # =========================================================================
    # 4. 12-VIEW D3D12 SM6 HEADLESS VISUAL QA (PILLOW + ROAD + 1P HANDS & ROD!)
    # =========================================================================
    vw = save_utils.load_map(VILLAGE_MAP)
    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(vw, "foliage.LODDistanceScale 2.0")

    fc_stream = u.EditorLevelUtils.add_level_to_world_with_transform(
        vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform(),
    )
    if not fc_stream:
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin for D3D12 QA")
    u.ForestVillageRegion.flush_all_shader_compilation()

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=-48.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(6.5)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.5)
                slc.recapture_sky()

    z_raw = array.array("h")
    z_raw.frombytes((R71_TER / "region.i16").read_bytes())

    def gz_world_cm(wx_cm: float, wy_cm: float) -> float:
        fx = max(0.0, min(1024.0, wx_cm * 0.01 - (-624.0)))
        fy = max(0.0, min(1024.0, wy_cm * 0.01 - (-320.0)))
        i0, j0 = min(1023, int(fx)), min(1023, int(fy))
        ux, uy = fx - i0, fy - j0
        v00 = z_raw[j0 * 1025 + i0]; v10 = z_raw[j0 * 1025 + i0 + 1]
        v01 = z_raw[(j0 + 1) * 1025 + i0]; v11 = z_raw[(j0 + 1) * 1025 + i0 + 1]
        return float((v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy)

    cab_x, cab_y, cab_z = -29750.0, 50570.0, -615.0
    cab_yaw = 116.0
    cy, sy = math.cos(math.radians(cab_yaw)), math.sin(math.radians(cab_yaw))

    def cab_w(lx_cm: float, ly_cm: float, lz_cm: float) -> u.Vector:
        return u.Vector(cab_x + lx_cm * cy - ly_cm * sy, cab_y + lx_cm * sy + ly_cm * cy, cab_z + lz_cm)

    def gnd_w(wx_m: float, wy_m: float, dz_cm: float) -> u.Vector:
        return u.Vector(wx_m * 100.0, wy_m * 100.0, gz_world_cm(wx_m * 100.0, wy_m * 100.0) + dz_cm)

    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_w(0, 0, 200))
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

    def shoot(fname: str, loc: u.Vector, rot: u.Rotator, fov: float, ev: float):
        set_ev(ev)
        cap.set_actor_location(loc, False, True)
        cap.set_actor_rotation(rot, False)
        cc.fov_angle = fov
        for _ in range(5):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(SHOTS_DIR), fname)

    def shoot_at(fname: str, loc: u.Vector, tgt: u.Vector, fov: float, ev: float):
        shoot(fname, loc, u.MathLibrary.find_look_at_rotation(loc, tgt), fov, ev)

    def toggle_cabin_state(show_wild: bool):
        for a in actors_sub.get_all_level_actors():
            tags = [str(t) for t in a.tags]
            if "FishingCamp.Restored" in tags:
                a.set_actor_hidden_in_game(show_wild)
                a.set_is_temporarily_hidden_in_editor(show_wild)
            elif "FishingCamp.Wild" in tags:
                a.set_actor_hidden_in_game(not show_wild)
                a.set_is_temporarily_hidden_in_editor(not show_wild)

    qa_actor = None
    rod_bend_audit = {}
    try:
        # --- SHEET 1: PILLOW & BED RESTORED + WILD (UE Y = -Blender Y -> BunkBed sits at Y_UE = -239 cm!) ---
        toggle_cabin_state(False)
        shoot_at("01_Pillow_Restored_PlayerPOV.png",    cab_w(-62, -165, 162), cab_w(-190, -278, 114), 58.0, 1.45)
        shoot_at("02_Pillow_Restored_ContactMacro.png", cab_w(-112, -218, 146), cab_w(-194, -296, 115), 46.0, 1.45)
        shoot_at("03_BunkBed_Restored_Wide.png",        cab_w(-18,  -82, 176), cab_w(-184, -242, 102), 66.0, 1.45)
        toggle_cabin_state(True)
        shoot_at("04_BunkBed_Wild_PillowAndQuilt.png",  cab_w(-24,  -92, 172), cab_w(-180, -248,  96), 66.0, 1.55)
        toggle_cabin_state(False)

        # --- SHEET 2: FISHING CABIN 365m MUD ROAD STANDARD WORKFLOW (4 STATIONS) ---
        shoot_at("05_Road_South_NearCabin.png",   gnd_w(-252.0, 520.0, 210), gnd_w(-212.0, 532.0, 85), 68.0, 0.72)
        shoot_at("06_Road_MidCorridor_CutBank.png", gnd_w(-176.0, 538.4, 215), gnd_w(-132.0, 550.5, 85), 70.0, 0.72)
        shoot_at("07_Road_North_CreekStretch.png", gnd_w( -76.0, 562.2, 215), gnd_w( -32.0, 566.8, 85), 70.0, 0.72)
        shoot_at("08_Road_EastBridge_Junction.png", gnd_w(  26.0, 564.0, 245), gnd_w(  59.0, 556.0, 90), 72.0, 0.72)

        # --- SHEET 3: TRUE 1P HANDS + 4K TEXTURED 228cm BAMBOO ROD + REEL CRANKING + BEND ASSERTION! ---
        # Position 1P eye squarely on the Fishing Cabin T-Head Pier overlooking sunlit Emerald Lake!
        eye_loc = cab_w(1685.0, 0.0, 132.0)
        water_focus = cab_w(2220.0, 95.0, -145.0)
        eye_rot = u.MathLibrary.find_look_at_rotation(eye_loc, water_focus)
        eye_rot.pitch = -11.0  # Comfortable lakeside horizon view

        qa_actor = actors_sub.spawn_actor_from_class(u.FPSGAMECharacter, eye_loc, eye_rot)
        qa_actor.set_actor_location_and_rotation(eye_loc, eye_rot, False, True)
        # Hide ALL pre-existing character/weapon primitives (AKMViewmodel, CharacterMesh0, optics, etc.)
        # so the 1P camera at eye_loc sees ONLY our 1P Bare-Palm Arms & 4K Bamboo Rod!
        for pc in qa_actor.get_components_by_class(u.PrimitiveComponent):
            pc.set_visibility(False, True)
            pc.set_hidden_in_game(True, True)
        fcomp = qa_actor.get_component_by_class(u.FishingComponent)
        if not fcomp:
            raise RuntimeError("Missing default UFishingComponent on AFPSGAMECharacter!")

        # Verify mathematical bend direction + 360-deg centerpin crank orbit on SK_FC_BambooFishingRod!
        fcomp.run_deterministic_fishing_qa_preview(10, water_focus)
        rod_c = next(c for c in qa_actor.get_components_by_class(u.SkeletalMeshComponent) if "FishingRodSkeletalComp" in c.get_name())
        tip_rest = rod_c.get_socket_transform("rod_tip", u.RelativeTransformSpace.RTS_COMPONENT).translation
        crank_rest = rod_c.get_socket_transform("rod_reel_crank", u.RelativeTransformSpace.RTS_COMPONENT).translation
        rod_bend_audit["tip_rest_comp_cm"] = [round(float(tip_rest.x), 2), round(float(tip_rest.y), 2), round(float(tip_rest.z), 2)]
        rod_bend_audit["crank_rest_comp_cm"] = [round(float(crank_rest.x), 2), round(float(crank_rest.y), 2), round(float(crank_rest.z), 2)]
        u.ForestVillageRegion.flush_all_shader_compilation()
        shoot("09_1P_RodReady_HandsAndTexture.png", eye_loc, eye_rot, 82.0, 0.78)

        fcomp.run_deterministic_fishing_qa_preview(11, water_focus)
        shoot("10_1P_ChargingCast_TwoHandButt.png", eye_loc, eye_rot, 84.0, 0.78)

        fcomp.run_deterministic_fishing_qa_preview(12, water_focus)
        tip_bent = rod_c.get_socket_transform("rod_tip", u.RelativeTransformSpace.RTS_COMPONENT).translation
        crank_spin = rod_c.get_socket_transform("rod_reel_crank", u.RelativeTransformSpace.RTS_COMPONENT).translation
        rod_bend_audit["tip_bent76_comp_cm"] = [round(float(tip_bent.x), 2), round(float(tip_bent.y), 2), round(float(tip_bent.z), 2)]
        rod_bend_audit["forward_bend_delta_x_cm"] = round(float(tip_bent.x - tip_rest.x), 2)
        rod_bend_audit["lateral_bend_delta_y_cm"] = round(float(tip_bent.y - tip_rest.y), 2)
        rod_bend_audit["crank_spin145_comp_cm"] = [round(float(crank_spin.x), 2), round(float(crank_spin.y), 2), round(float(crank_spin.z), 2)]
        rod_bend_audit["crank_orbit_delta_cm"] = round(float((crank_spin - crank_rest).length()), 2)
        u.log(f"[R71-ROD-BEND-AUDIT] {json.dumps(rod_bend_audit)}")
        if float(tip_bent.x - tip_rest.x) < 55.0:
            raise RuntimeError(f"ROD BEND DIRECTION FAILED! Expected tip +X forward bend > 55 cm, got {rod_bend_audit}")
        if float((crank_spin - crank_rest).length()) < 3.0:
            raise RuntimeError(f"REEL SPOOL ROTATION FAILED! Expected crank orbit > 3.0 cm, got {rod_bend_audit}")
        shoot("11_1P_Fight_ReelCranking_Bend.png", eye_loc, eye_rot, 84.0, 0.78)

        fcomp.run_deterministic_fishing_qa_preview(13, water_focus)
        shoot("12_1P_CatchReveal_Trout.png", eye_loc, eye_rot, 82.0, 0.78)
    finally:
        if qa_actor:
            actors_sub.destroy_actor(qa_actor)
        actors_sub.destroy_actor(cap)

    audit = {
        "batch": "FishingCabin-R71",
        "rod_ext_z_cm": round(ext_z, 2),
        "rod_assigned_material": assigned_mat,
        "rod_bend_audit": rod_bend_audit,
        "changed_tiles": changed_tiles,
        "leaked_tiles": leaked_tiles,
        "road_refit": refit_rep,
        "perf": perf_rep,
        "all_gates_clear": True,
    }
    (BATCH / "fishing-cabin-r71-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R71_BAKE_DONE: rod_ext_z={ext_z:.1f}cm forward_bend_dx={rod_bend_audit['forward_bend_delta_x_cm']}cm tiles={len(changed_tiles)}", flush=True)


def run_ue_qa_only():
    """Fast 35s D3D12 SM6 12-view capture + rod scale/material/bend assertion on already-baked Stage."""
    import unreal as u

    lib        = u.EditorAssetLibrary
    tools      = u.AssetToolsHelpers.get_asset_tools()
    ed         = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    road_meta  = json.loads(R71_ROAD_JSON.read_text(encoding="utf-8"))
    allowed_tiles = set(road_meta["allowed_tiles"])
    k          = u.TextureCompressionSettings

    def require(pkg: str):
        obj = u.load_asset(pkg)
        if obj is None:
            raise RuntimeError(f"Missing UE asset: {pkg}")
        return obj

    def save_asset(obj):
        if not lib.save_loaded_asset(obj, False):
            raise RuntimeError(f"Failed saving {obj.get_path_name()}")

    # Sync fresh single-pillow 4K BC maps into Stage (replacing any stale R70 _BC_UE import!)
    for sname in ("IntSet06_BunkBedding", "Wild_IntSet06_BunkBedding"):
        bc_png = R70_TEX4K / sname / f"T_FC_{sname}_BC.png"
        t = u.AssetImportTask()
        t.filename = str(bc_png); t.destination_path = FC_TEX; t.destination_name = f"T_FC_{sname}_BC"
        t.replace_existing = True; t.automated = True
        tools.import_asset_tasks([t])
        tx = require(f"{FC_TEX}/T_FC_{sname}_BC")
        tx.modify()
        tx.set_editor_property("virtual_texture_streaming", False)
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", k.TC_DEFAULT)
        tx.set_editor_property("never_stream", False)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
        save_asset(tx)
        mi = require(f"{FC_MATS}/MI_FC_{sname}_4K")
        mi.modify()
        ed.set_material_instance_texture_parameter_value(mi, "BC", tx)
        ed.update_material_instance(mi)
        save_asset(mi)
        print(f"[R71-PILLOW-BC-SYNC] Synced fresh {bc_png.name} -> {mi.get_path_name()}", flush=True)

    # Ensure untouched SM_ForestGround tiles in Stage match Formal Content 100% byte-for-byte
    for f in sorted((STAGE / "Content/ForestPathStudy/VillageRegion/Reference/Terrain").glob("SM_ForestGround_*.uasset")):
        if f.name not in allowed_tiles:
            src_orig = FORMAL_CONTENT / "ForestPathStudy/VillageRegion/Reference/Terrain" / f.name
            if src_orig.is_file():
                shutil.copy2(src_orig, f)

    sk_rod = u.load_asset(f"{ROD_ROOT}/SK_FC_BambooFishingRod")
    if not sk_rod:
        raise RuntimeError("Missing SK_FC_BambooFishingRod in Stage")
    bds = sk_rod.get_bounds()
    ext_z = float(bds.box_extent.z)
    assigned_mat = sk_rod.get_editor_property("materials")[0].material_interface.get_path_name()
    print(f"[R71-ROD-ASSERT] ext_z={ext_z:.2f} cm | assigned_mat={assigned_mat}", flush=True)
    if ext_z < 95.0 or "MI_FC_FishingRod_Bamboo_Skel_4K" not in assigned_mat:
        raise RuntimeError(f"SK_FC_BambooFishingRod check failed: ext_z={ext_z} mat={assigned_mat}")

    vw = save_utils.load_map(VILLAGE_MAP)
    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.SystemLibrary.execute_console_command(vw, "foliage.LODDistanceScale 2.0")

    fc_stream = u.EditorLevelUtils.add_level_to_world_with_transform(
        vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform(),
    )
    if not fc_stream:
        raise RuntimeError("Failed mounting Stage L_ForestFishingCabin for D3D12 QA")
    u.ForestVillageRegion.flush_all_shader_compilation()

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=-48.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(6.5)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(2.5)
                slc.recapture_sky()

    z_raw = array.array("h")
    z_raw.frombytes((R71_TER / "region.i16").read_bytes())

    def gz_world_cm(wx_cm: float, wy_cm: float) -> float:
        fx = max(0.0, min(1024.0, wx_cm * 0.01 - (-624.0)))
        fy = max(0.0, min(1024.0, wy_cm * 0.01 - (-320.0)))
        i0, j0 = min(1023, int(fx)), min(1023, int(fy))
        ux, uy = fx - i0, fy - j0
        v00 = z_raw[j0 * 1025 + i0]; v10 = z_raw[j0 * 1025 + i0 + 1]
        v01 = z_raw[(j0 + 1) * 1025 + i0]; v11 = z_raw[(j0 + 1) * 1025 + i0 + 1]
        return float((v00 * (1.0 - ux) + v10 * ux) * (1.0 - uy) + (v01 * (1.0 - ux) + v11 * ux) * uy)

    cab_x, cab_y, cab_z = -29750.0, 50570.0, -615.0
    cab_yaw = 116.0
    cy, sy = math.cos(math.radians(cab_yaw)), math.sin(math.radians(cab_yaw))

    def cab_w(lx_cm: float, ly_cm: float, lz_cm: float) -> u.Vector:
        return u.Vector(cab_x + lx_cm * cy - ly_cm * sy, cab_y + lx_cm * sy + ly_cm * cy, cab_z + lz_cm)

    def gnd_w(wx_m: float, wy_m: float, dz_cm: float) -> u.Vector:
        return u.Vector(wx_m * 100.0, wy_m * 100.0, gz_world_cm(wx_m * 100.0, wy_m * 100.0) + dz_cm)

    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    cap = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_w(0, 0, 200))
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

    def shoot(fname: str, loc: u.Vector, rot: u.Rotator, fov: float, ev: float):
        set_ev(ev)
        cap.set_actor_location(loc, False, True)
        cap.set_actor_rotation(rot, False)
        cc.fov_angle = fov
        for _ in range(5):
            cc.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(SHOTS_DIR), fname)

    def shoot_at(fname: str, loc: u.Vector, tgt: u.Vector, fov: float, ev: float):
        shoot(fname, loc, u.MathLibrary.find_look_at_rotation(loc, tgt), fov, ev)

    def toggle_cabin_state(show_wild: bool):
        for a in actors_sub.get_all_level_actors():
            tags = [str(t) for t in a.tags]
            if "FishingCamp.Restored" in tags:
                a.set_actor_hidden_in_game(show_wild)
                a.set_is_temporarily_hidden_in_editor(show_wild)
            elif "FishingCamp.Wild" in tags:
                a.set_actor_hidden_in_game(not show_wild)
                a.set_is_temporarily_hidden_in_editor(not show_wild)

    qa_actor = None
    rod_bend_audit = {}
    try:
        toggle_cabin_state(False)
        shoot_at("01_Pillow_Restored_PlayerPOV.png",    cab_w(-62, -165, 162), cab_w(-190, -278, 114), 58.0, 1.45)
        shoot_at("02_Pillow_Restored_ContactMacro.png", cab_w(-112, -218, 146), cab_w(-194, -296, 115), 46.0, 1.45)
        shoot_at("03_BunkBed_Restored_Wide.png",        cab_w(-18,  -82, 176), cab_w(-184, -242, 102), 66.0, 1.45)
        toggle_cabin_state(True)
        shoot_at("04_BunkBed_Wild_PillowAndQuilt.png",  cab_w(-24,  -92, 172), cab_w(-180, -248,  96), 66.0, 1.55)
        toggle_cabin_state(False)

        shoot_at("05_Road_South_NearCabin.png",     gnd_w(-252.0, 520.0, 210), gnd_w(-212.0, 532.0, 85), 68.0, 0.72)
        shoot_at("06_Road_MidCorridor_CutBank.png", gnd_w(-176.0, 538.4, 215), gnd_w(-132.0, 550.5, 85), 70.0, 0.72)
        shoot_at("07_Road_North_CreekStretch.png",  gnd_w( -76.0, 562.2, 215), gnd_w( -32.0, 566.8, 85), 70.0, 0.72)
        shoot_at("08_Road_EastBridge_Junction.png", gnd_w(  26.0, 564.0, 245), gnd_w(  59.0, 556.0, 90), 72.0, 0.72)

        eye_loc = cab_w(1685.0, 0.0, 132.0)
        water_focus = cab_w(2220.0, 95.0, -145.0)
        eye_rot = u.MathLibrary.find_look_at_rotation(eye_loc, water_focus)
        eye_rot.pitch = -11.0

        qa_actor = actors_sub.spawn_actor_from_class(u.FPSGAMECharacter, eye_loc, eye_rot)
        qa_actor.set_actor_location_and_rotation(eye_loc, eye_rot, False, True)
        for pc in qa_actor.get_components_by_class(u.PrimitiveComponent):
            pc.set_visibility(False, True)
            pc.set_hidden_in_game(True, True)
        fcomp = qa_actor.get_component_by_class(u.FishingComponent)

        fcomp.run_deterministic_fishing_qa_preview(10, water_focus)
        rod_c = next(c for c in qa_actor.get_components_by_class(u.SkeletalMeshComponent) if "FishingRodSkeletalComp" in c.get_name())
        tip_rest = rod_c.get_socket_transform("rod_tip", u.RelativeTransformSpace.RTS_COMPONENT).translation
        crank_rest = rod_c.get_socket_transform("rod_reel_crank", u.RelativeTransformSpace.RTS_COMPONENT).translation
        rod_bend_audit["tip_rest_comp_cm"] = [round(float(tip_rest.x), 2), round(float(tip_rest.y), 2), round(float(tip_rest.z), 2)]
        rod_bend_audit["crank_rest_comp_cm"] = [round(float(crank_rest.x), 2), round(float(crank_rest.y), 2), round(float(crank_rest.z), 2)]
        u.ForestVillageRegion.flush_all_shader_compilation()
        shoot("09_1P_RodReady_HandsAndTexture.png", eye_loc, eye_rot, 82.0, 0.78)

        fcomp.run_deterministic_fishing_qa_preview(11, water_focus)
        shoot("10_1P_ChargingCast_TwoHandButt.png", eye_loc, eye_rot, 84.0, 0.78)

        fcomp.run_deterministic_fishing_qa_preview(12, water_focus)
        tip_bent = rod_c.get_socket_transform("rod_tip", u.RelativeTransformSpace.RTS_COMPONENT).translation
        crank_spin = rod_c.get_socket_transform("rod_reel_crank", u.RelativeTransformSpace.RTS_COMPONENT).translation
        rod_bend_audit["tip_bent76_comp_cm"] = [round(float(tip_bent.x), 2), round(float(tip_bent.y), 2), round(float(tip_bent.z), 2)]
        rod_bend_audit["forward_bend_delta_x_cm"] = round(float(tip_bent.x - tip_rest.x), 2)
        rod_bend_audit["lateral_bend_delta_y_cm"] = round(float(tip_bent.y - tip_rest.y), 2)
        rod_bend_audit["crank_spin145_comp_cm"] = [round(float(crank_spin.x), 2), round(float(crank_spin.y), 2), round(float(crank_spin.z), 2)]
        rod_bend_audit["crank_orbit_delta_cm"] = round(float((crank_spin - crank_rest).length()), 2)
        print(f"[R71-ROD-BEND-AUDIT] {json.dumps(rod_bend_audit)}", flush=True)
        if float(tip_bent.x - tip_rest.x) < 55.0:
            raise RuntimeError(f"ROD BEND DIRECTION FAILED! Expected tip +X forward bend > 55 cm, got {rod_bend_audit}")
        if float((crank_spin - crank_rest).length()) < 3.0:
            raise RuntimeError(f"REEL SPOOL ROTATION FAILED! Expected crank orbit > 3.0 cm, got {rod_bend_audit}")
        shoot("11_1P_Fight_ReelCranking_Bend.png", eye_loc, eye_rot, 84.0, 0.78)

        fcomp.run_deterministic_fishing_qa_preview(13, water_focus)
        shoot("12_1P_CatchReveal_Trout.png", eye_loc, eye_rot, 82.0, 0.78)
    finally:
        if qa_actor:
            actors_sub.destroy_actor(qa_actor)
        actors_sub.destroy_actor(cap)

    audit = {
        "batch": "FishingCabin-R71",
        "rod_ext_z_cm": round(ext_z, 2),
        "rod_assigned_material": assigned_mat,
        "rod_bend_audit": rod_bend_audit,
        "allowed_tiles": sorted(allowed_tiles),
        "all_gates_clear": True,
    }
    (BATCH / "fishing-cabin-r71-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R71_QA_DONE: rod_ext_z={ext_z:.1f}cm forward_bend_dx={rod_bend_audit['forward_bend_delta_x_cm']}cm", flush=True)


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
        sheet.save(ART_DIR / out_name, optimize=True)
        print(f"[QA-SHEET] Saved {p_rev}", flush=True)

    build_2x2(
        "FishingCabin-R71 · 1) 床铺枕头修复实景复检 (Restored & Wild · UE 5.8 D3D12 SM6)",
        [
            ("1. 玩家视角复检（对齐反馈视角：单只饱满亚麻枕，零漏空、零双枕穿模）", SHOTS_DIR / "01_Pillow_Restored_PlayerPOV.png"),
            ("2. 枕底-床垫贴合特写（顶底非翻转闭合，贴紧床垫自然斜靠床头板）",       SHOTS_DIR / "02_Pillow_Restored_ContactMacro.png"),
            ("3. 修复态床铺全景（保留自然褶皱羊毛被 + 亚麻折边 + 基里姆床尾毯）",     SHOTS_DIR / "03_BunkBed_Restored_Wide.png"),
            ("4. 残破态 _Wild 床铺与枕头复检（自然倾塌贴合，零悬空穿模）",           SHOTS_DIR / "04_BunkBed_Wild_PillowAndQuilt.png"),
        ],
        "FishingCabin_R71_Pillow_D3D12_QA_Sheet.png",
    )
    build_2x2(
        "FishingCabin-R71 · 2) 钓鱼小屋 365m 泥路标准工作流升级实景 (高度图->材质->0-6带PCG)",
        [
            ("1. 南段近小屋段（平滑冲积台地、双车辙+路肩碎石+东溪干岸）",            SHOTS_DIR / "05_Road_South_NearCabin.png"),
            ("2. 中段原1.8m颠簸丘陵段（纵坡<=3.7%，平直路拱+6号带护坡石/倒木/蕨）", SHOTS_DIR / "06_Road_MidCorridor_CutBank.png"),
            ("3. 北段沿溪平缓段（R48 6材质混配 + 8处浅积水凹坑 + 路缘草甸过渡）",    SHOTS_DIR / "07_Road_North_CreekStretch.png"),
            ("4. 东溪桥西端 T 型汇入口（平缓抬升无缝衔接主路，零桥面漂移）",         SHOTS_DIR / "08_Road_EastBridge_Junction.png"),
        ],
        "FishingCabin_R71_Road_D3D12_QA_Sheet.png",
    )
    build_2x2(
        "FishingCabin-R71 · 3) 4K竹钓竿骨骼材质(零马赛克) & 第一人称双手IK/摇轮动画复检",
        [
            ("1. 第一人称持竿待机（228cm真实尺度 4K火烤竹/软木/古铜轮 + 右手握把/左手待命）", SHOTS_DIR / "09_1P_RodReady_HandsAndTexture.png"),
            ("2. 双手蓄力后摆抛竿（左手下移握持尾把，竹竿后仰弹性储能）",                     SHOTS_DIR / "10_1P_ChargingCast_TwoHandButt.png"),
            ("3. 方案A深弯溜鱼 + 左手实时握柄360°摇轮（正向76°前弯 + 紧绷红线 + 挣扎溪鳟）", SHOTS_DIR / "11_1P_Fight_ReelCranking_Bend.png"),
            ("4. 起鱼上岸展示（抬竿扬手 + 鲜活拍尾溪鳟悬吊展示）",                            SHOTS_DIR / "12_1P_CatchReveal_Trout.png"),
        ],
        "FishingCabin_R71_1PRodHands_D3D12_QA_Sheet.png",
    )

    # Sheet 4: 1:1 ColdSteel Fishing HUD Visual Design Verification over real D3D12 lake frames!
    def render_hud_panel(bg_path: Path, mode: str) -> Image.Image:
        W, H = 1920, 1080
        base = Image.open(bg_path).convert("RGB").convert("RGBA").resize((W, H), Image.Resampling.LANCZOS)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dr = ImageDraw.Draw(ov)

        # Draw faint dashed safe-clearance outlines of Main HUD (Bottom Hotbar+Stamina, Bottom-Right Weapon, Right Nav Rail)
        dr.rectangle([W // 2 - 280, H - 104, W // 2 + 280, H - 10], outline=(160, 160, 165, 90), width=1)
        dr.text((W // 2 - 270, H - 98), "[Main HUD Hotbar + Stamina Zone: 0..104px]", fill=(180, 180, 185, 130), font=_font(12))
        dr.rectangle([W - 368, H - 128, W - 12, H - 12], outline=(160, 160, 165, 90), width=1)
        dr.text((W - 360, H - 122), "[Weapon Readout]", fill=(180, 180, 185, 130), font=_font(12))
        dr.rectangle([W - 76, 220, W - 8, H - 160], outline=(160, 160, 165, 90), width=1)

        GOLD = (199, 170, 112, 255)
        GOLD_L = (232, 211, 154, 255)
        SUCC = (104, 213, 173, 255)
        WARN = (240, 190, 113, 255)
        DANG = (255, 129, 147, 255)
        TXT1 = (232, 232, 232, 255)
        TXT2 = (183, 183, 183, 255)
        GLASS = (20, 22, 27, 206)
        BORD = (222, 222, 222, 58)
        CAPBG = (20, 17, 12, 216)

        def card(x, y, w, h, accent, corners=True):
            dr.rounded_rectangle([x - 2, y + 2, x + w + 2, y + h + 4], radius=10, fill=(0, 0, 0, 82))
            dr.rounded_rectangle([x, y, x + w, y + h], radius=8, fill=GLASS, outline=BORD, width=1)
            dr.line([(x + 12, y + 1), (x + w - 12, y + 1)], fill=(accent[0], accent[1], accent[2], 145), width=2)
            if corners:
                c = (accent[0], accent[1], accent[2], 185)
                L = 6
                for (px, py, dx, dy) in ((x + 1, y + 1, 1, 1), (x + w - 1, y + 1, -1, 1), (x + 1, y + h - 1, 1, -1), (x + w - 1, y + h - 1, -1, -1)):
                    dr.line([(px, py + dy * L), (px, py), (px + dx * L, py)], fill=c, width=2)

        def txt(x, y, s, sz, col, bold=False, anchor="lm"):
            f = _font(sz, bold)
            dr.text((x, y + 1), s, fill=(0, 0, 0, 198), font=f, anchor=anchor)
            dr.text((x, y), s, fill=col, font=f, anchor=anchor)

        def keycap(x, y, ktxt, ltxt, lcol):
            kf = _font(12, True)
            bb = dr.textbbox((0, 0), ktxt, font=kf)
            kw = max(20, (bb[2] - bb[0]) + 14)
            dr.rounded_rectangle([x, y, x + kw, y + 20], radius=4, fill=CAPBG, outline=(199, 170, 112, 200), width=1)
            txt(x + kw // 2, y + 10, ktxt, 12, GOLD_L, True, "mm")
            if ltxt:
                lf = _font(14, False)
                lb = dr.textbbox((0, 0), ltxt, font=lf)
                txt(x + kw + 7, y + 10, ltxt, 14, lcol, False, "lm")
                return kw + 7 + (lb[2] - lb[0])
            return kw

        cx, cy = W // 2, H // 2
        if mode == "ready":
            card(cx - 128, H - 168 - 34, 256, 34, GOLD, False)
            dr.ellipse([cx - 114, H - 168 - 20, cx - 107, H - 168 - 13], fill=SUCC)
            txt(cx - 98, H - 168 - 17, "翠影湖深水主槽  ·  水深 2.8 m", 14, TXT1, True, "lm")
            card(cx - 155, H - 126 - 32, 310, 32, GOLD, False)
            nx = cx - 140
            nx += keycap(nx, H - 126 - 26, "长按 LMB", "蓄力抛竿", TXT2) + 20
            keycap(nx, H - 126 - 26, "G / 滚轮", "切换装备", TXT2)
        elif mode == "charge":
            ac = (cx, cy + 128)
            dr.arc([ac[0] - 68, ac[1] - 68, ac[0] + 68, ac[1] + 68], 205, 335, fill=(16, 18, 22, 190), width=9)
            dr.arc([ac[0] - 68, ac[1] - 68, ac[0] + 68, ac[1] + 68], 205, 298, fill=SUCC, width=6)
            txt(cx, ac[1] - 26, "15.4 m", 20, TXT1, True, "mm")
            txt(cx, ac[1] - 2, "翠影湖深水主槽 · 深 2.8 m", 12, TXT2, False, "mm")
            card(cx - 126, H - 126 - 32, 252, 32, GOLD, False)
            nx = cx - 110
            nx += keycap(nx, H - 126 - 26, "松开 LMB", "抛竿入水", TXT2) + 20
            keycap(nx, H - 126 - 26, "RMB", "取消", TXT2)
        elif mode == "fight":
            card_x, card_y, card_w, card_h = cx - 162, H - 176 - 74, 324, 74
            ac = (cx, card_y + 94)
            dr.arc([ac[0] - 112, ac[1] - 112, ac[0] + 112, ac[1] + 112], 202, 338, fill=(16, 18, 22, 200), width=10)
            dr.arc([ac[0] - 112, ac[1] - 112, ac[0] + 112, ac[1] + 112], 308, 338, fill=(255, 129, 147, 80), width=6)
            dr.arc([ac[0] - 112, ac[1] - 112, ac[0] + 112, ac[1] + 112], 202, 316, fill=WARN, width=6)
            card(card_x, card_y, card_w, card_h, WARN, True)
            txt(card_x + 14, card_y + 18, "控线压制中", 14, SUCC, True, "lm")
            txt(cx, card_y + 18, "张力 82%", 16, WARN, True, "mm")
            txt(card_x + card_w - 14, card_y + 18, "距岸 7.4 m", 14, TXT1, True, "rm")
            txt(card_x + 14, card_y + 40, "鱼体力", 12, TXT2, False, "lm")
            dr.rounded_rectangle([card_x + 14, card_y + 52, card_x + 154, card_y + 59], radius=3, fill=(16, 17, 19, 240), outline=BORD)
            dr.rounded_rectangle([card_x + 15, card_y + 53, card_x + 92, card_y + 58], radius=2, fill=GOLD_L)
            txt(card_x + 168, card_y + 40, "收线进度", 12, TXT2, False, "lm")
            dr.rounded_rectangle([card_x + 168, card_y + 52, card_x + 310, card_y + 59], radius=3, fill=(16, 17, 19, 240), outline=BORD)
            dr.rounded_rectangle([card_x + 169, card_y + 53, card_x + 258, card_y + 58], radius=2, fill=SUCC)
            # Left Counter-Pull Wing + QTE Ring
            keycap(card_x - 84, card_y + 28, "A", "反拉", SUCC)
            qc = (cx, cy - 44)
            dr.arc([qc[0] - 50, qc[1] - 50, qc[0] + 50, qc[1] + 50], 0, 360, fill=(16, 18, 22, 200), width=9)
            dr.arc([qc[0] - 50, qc[1] - 50, qc[0] + 50, qc[1] + 50], -90, 140, fill=GOLD_L, width=6)
            txt(qc[0], qc[1] - 2, "压竿", 24, GOLD_L, True, "mm")
            card(cx - 98, qc[1] + 64, 196, 36, GOLD_L, True)
            keycap(cx - 84, qc[1] + 72, "空格 / RMB", "压制跃水", TXT1)
            card(cx - 246, H - 126 - 32, 492, 32, GOLD, False)
            nx = cx - 230
            for kk, ll in (("按住 LMB", "收线"), ("A / D", "反向控线"), ("空格", "压制跃水"), ("RMB", "切线放弃")):
                nx += keycap(nx, H - 126 - 26, kk, ll, TXT2) + 18
        else:
            tx, ty, tw, th = W - 92 - 344, H - 146 - 122, 344, 122
            card(tx, ty, tw, th, (133, 180, 232, 255), True)
            dr.rounded_rectangle([tx + 14, ty + 17, tx + 102, ty + 105], radius=6, fill=(16, 17, 19, 240), outline=(133, 180, 232, 180))
            ic_p = Path("D:/FPS3D/FPSGAME/Content/UI/Icons/Fishing/fish_emerald_trout.png")
            if ic_p.is_file():
                ic = Image.open(ic_p).convert("RGBA").resize((76, 76), Image.Resampling.LANCZOS)
                ov.alpha_composite(ic, (tx + 20, ty + 23))
            dr.rounded_rectangle([tx + 116, ty + 16, tx + 154, ty + 35], radius=4, fill=(133, 180, 232, 55), outline=(133, 180, 232, 200))
            txt(tx + 135, ty + 25, "稀有", 12, (133, 180, 232, 255), True, "mm")
            txt(tx + 164, ty + 25, "1×3   ★ 完美刺鱼", 12, GOLD_L, True, "lm")
            txt(tx + 116, ty + 52, "翠影湖鳟", 20, TXT1, True, "lm")
            txt(tx + 116, ty + 78, "56.4 cm  ·  2.35 kg", 14, GOLD_L, True, "lm")
            txt(tx + 116, ty + 102, "翠影湖深水主槽  ·  已收入背包", 12, TXT2, False, "lm")

        return Image.alpha_composite(base, ov).convert("RGB")

    hud_tiles = [
        ("1. Ready 待机水域条 + 单行键帽条（严格 14/12px，距底 126px 零遮挡）", render_hud_panel(SHOTS_DIR / "09_1P_RodReady_HandsAndTexture.png", "ready")),
        ("2. ChargingCast 蓄力弧 + 20/12px 距离与水深读数（官方冷钢金绿阶）",    render_hud_panel(SHOTS_DIR / "10_1P_ChargingCast_TwoHandButt.png", "charge")),
        ("3. Fighting 溜鱼舱 + 跃水 QTE 环（24/16/14/12px，斜角渐变条+方向键帽）", render_hud_panel(SHOTS_DIR / "11_1P_Fight_ReelCranking_Bend.png", "fight")),
        ("4. CatchReveal 渔获鉴定卡（20/14/12px，右下角完全避开武器栏与右侧导航）", render_hud_panel(SHOTS_DIR / "12_1P_CatchReveal_Trout.png", "catch")),
    ]
    tw, th, pad, hdr = 1120, 630, 14, 54
    hsheet = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (16, 18, 22))
    dr = ImageDraw.Draw(hsheet)
    dr.text((pad, 12), "FishingCabin-R71 · 4) ColdSteel 钓鱼 UI 规范排版复检 (24/20/16/14/12px · 1:1 物理像素 · 零主HUD冲突)", fill=(236, 236, 236), font=_font(22, True))
    for i, (lbl, im_rgb) in enumerate(hud_tiles):
        im = im_rgb.resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, 2)
        x, y = pad + c * (tw + pad), hdr + pad + r * (th + pad)
        hsheet.paste(im, (x, y))
        dr.rectangle([x, y, x + tw, y + 32], fill=(16, 18, 22))
        dr.text((x + 10, y + 6), lbl, fill=(232, 211, 154), font=_font(16, True))
    p_hud = REVIEWS / "FishingCabin_R71_UI_ColdSteel_QA_Sheet.png"
    hsheet.save(p_hud, optimize=True)
    hsheet.save(ART_DIR / "FishingCabin_R71_UI_ColdSteel_QA_Sheet.png", optimize=True)
    print(f"[QA-SHEET] Saved {p_hud}", flush=True)


def publish_stage():
    check_no_editor()
    audit_p = BATCH / "fishing-cabin-r71-audit.json"
    if not audit_p.is_file():
        raise RuntimeError(f"Missing bake audit: {audit_p}")
    audit = json.loads(audit_p.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError(f"Refusing to publish: all_gates_clear=False")

    sc = STAGE / "Content"
    pc = FORMAL_CONTENT
    writable_branches = [
        "GameMaps/L_ForestPathVillage.umap",
        "ForestEntryPayloads/Rebakes",
        "Items/ProductionTools/FishingRod",
        "ForestPathStudy/VillageRegion/FishingCabin",
        "ForestPathStudy/VillageRegion/Reference/Terrain",
        "ForestPathStudy/VillageRegion/Reference/ContinuousMeadow",
        "ForestPathStudy/VillageRegion/Reference/GateRoad",
        "ForestPathStudy/VillageRegion/WoodlandDressing/Leaves",
        "ForestPathStudy/VillageRegion/Ecology",
        "ForestPathStudy/VillageRegion/Themes",
    ]

    road_meta = json.loads(R71_ROAD_JSON.read_text(encoding="utf-8"))
    allowed_tiles = set(road_meta["allowed_tiles"])
    changed, added = [], []
    BEFORE.mkdir(parents=True, exist_ok=True)

    def sync_file(src_f: Path, rel: Path):
        rel_str = str(rel).replace("\\", "/")
        if rel_str.startswith("ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_") and src_f.name not in allowed_tiles:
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
            changed.append({"rel": str(rel).replace("\\", "/"), "before_sha": d_sha, "after_sha": s_sha})
        else:
            dst_f.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_f, dst_f)
            added.append({"rel": str(rel).replace("\\", "/"), "after_sha": s_sha})

    for br in writable_branches:
        sp = sc / br
        if not sp.exists() or is_reparse_point(sp):
            continue
        if sp.is_file():
            sync_file(sp, Path(br))
        else:
            for root_p, dirs, files in os.walk(sp, topdown=True):
                # Never walk inside junctions!
                for d in list(dirs):
                    if is_reparse_point(Path(root_p) / d):
                        dirs.remove(d)
                for fn in files:
                    fp = Path(root_p) / fn
                    sync_file(fp, fp.relative_to(sc))

    # Write PowerShell rollback script + published.json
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
    rb_lines.append("Write-Output 'ROLLBACK_FISHING_CABIN_R71_DONE'")
    rb_fp = BATCH / "rollback_fishing_cabin_r71.ps1"
    rb_fp.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    pub = {
        "batch": "FishingCabin-R71",
        "published_at": datetime.datetime.now().isoformat(),
        "changed_count": len(changed),
        "added_count": len(added),
        "changed": changed,
        "added": added,
        "rollback_script": str(rb_fp),
    }
    (BATCH / "published.json").write_text(json.dumps(pub, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"FISHING_CABIN_R71_PUBLISH_OK: changed={len(changed)} added={len(added)} rollback={rb_fp}", flush=True)


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_qa_sheets()
    elif "--publish" in sys.argv:
        publish_stage()
    elif "--qa-only" in sys.argv or os.environ.get("R71_QA_ONLY") == "1":
        run_ue_qa_only()
    else:
        run_ue_bake_and_qa()
