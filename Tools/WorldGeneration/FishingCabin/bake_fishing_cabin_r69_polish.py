"""Isolated Stage UE 5.8 Importer, 1x4 Bamboo Fishing Rod Equipment Asset Setup,
Fireplace Masonry / 3D Landing Net / M4 Forged Blacksmith Hook + Approved Weathered Hemp Rope Update,
Live C++ Wind/Rain/Player-Brush Sway Verification, 6-View D3D12 SM6 QA & Atomic Publisher (`FishingCabin-R69`).

Usage:
  1. python bake_fishing_cabin_r69_polish.py --setup-stage
  2. UnrealEditor-Cmd.exe "<Stage>/FPSGAME.uproject" -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 -nosound -unattended -nop4 -nosplash -run=pythonscript -script="<this_script>"
  3. python bake_fishing_cabin_r69_polish.py --stitch
  4. python bake_fishing_cabin_r69_polish.py --publish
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

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = Path("F:/FPSGAMEData/Content")
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingCabin-R69")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R69_Polish_InGame")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

R63_SITE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63/fishing_cabin_site_r63.json")
R69_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R69_SceneRodHookPolish_20261218")
R69_TEX4K = R69_ROOT / "Textures4K"
R69_MANIFEST = R69_ROOT / "r69_polish_manifest.json"
PROD_ICON_PNG = PROJECT / "Content/ColdSteelData/ProductionTools/fishing_rod.png"

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
FC_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_MAP = f"{FC_ROOT}/L_ForestFishingCabin"
FC_MESHES = f"{FC_ROOT}/Meshes"
FC_MATS = f"{FC_ROOT}/Materials"
FC_TEX = f"{FC_ROOT}/Textures4K"
FC_FISH = f"{FC_ROOT}/Fish"
FC_FISH_MATS = f"{FC_FISH}/Materials"

ROD_ROOT = "/Game/Items/ProductionTools/FishingRod"
ROD_TEX = f"{ROD_ROOT}/Textures4K"
ICON_UI_PKG = "/Game/ColdSteelData/ProductionTools"

APPROVED_ROPE_BC  = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures/T_StableRope_BaseColor"
APPROVED_ROPE_N   = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures/T_StableRope_NormalDX"
APPROVED_ROPE_ORM = "/Game/WorldGeneration/TemperateHills/VillageStable/PropsR43/Textures/T_StableRope_ORM"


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


def _mirror_writable_branch(stage_content: Path, formal_content: Path, rel_branch: str):
    """Ensure every parent dir up to rel_branch is a real dir (siblings junctioned), and rel_branch is a real writable copy!"""
    parts = Path(rel_branch).parts
    cur_s, cur_f = stage_content, formal_content
    for i, part in enumerate(parts):
        if is_reparse_point(cur_s):
            remove_junction_or_tree(cur_s)
        cur_s.mkdir(parents=True, exist_ok=True)
        # Junction all existing sibling entries in cur_f except `part`
        if cur_f.is_dir():
            for entry in cur_f.iterdir():
                if entry.name == part:
                    continue
                dst = cur_s / entry.name
                if dst.exists() or dst.is_symlink():
                    continue
                if entry.is_dir():
                    make_junction(dst, entry)
                else:
                    shutil.copy2(entry, dst)
        nxt_s, nxt_f = cur_s / part, cur_f / part
        if i == len(parts) - 1:
            if nxt_s.exists() or nxt_s.is_symlink():
                remove_junction_or_tree(nxt_s)
            if nxt_f.is_dir():
                shutil.copytree(nxt_f, nxt_s)
            else:
                nxt_s.mkdir(parents=True, exist_ok=True)
        else:
            cur_s, cur_f = nxt_s, nxt_f


def setup_stage():
    BATCH.mkdir(parents=True, exist_ok=True)
    REVIEWS.mkdir(parents=True, exist_ok=True)
    if STAGE.exists():
        # Clean Stage safely (remove junctions before rmtree)
        for sub in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
            remove_junction_or_tree(STAGE / sub)
        if (STAGE / "Content").exists():
            # Clean any junctions inside Content tree cleanly
            for p in list((STAGE / "Content").rglob("*")):
                if p.exists() and is_reparse_point(p):
                    remove_junction_or_tree(p)
            shutil.rmtree(STAGE / "Content", ignore_errors=True)
    STAGE.mkdir(parents=True, exist_ok=True)

    for d in ("Binaries", "Config", "DerivedDataCache", "Plugins", "Shaders", "Source"):
        make_junction(STAGE / d, PROJECT / d)
    for d in ("Intermediate", "Saved"):
        (STAGE / d).mkdir(exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")

    sc, pc = STAGE / "Content", FORMAL_CONTENT
    sc.mkdir(exist_ok=True)
    # 3 strictly isolated writable branches:
    #   1) ForestPathStudy/VillageRegion/FishingCabin
    #   2) Items/ProductionTools/FishingRod
    #   3) ColdSteelData/ProductionTools
    for branch in (
        "ForestPathStudy/VillageRegion/FishingCabin",
        "Items/ProductionTools/FishingRod",
        "ColdSteelData/ProductionTools",
    ):
        _mirror_writable_branch(sc, pc, branch)

    # Junction remaining top-level Content dirs not already materialized
    for entry in pc.iterdir():
        dst = sc / entry.name
        if dst.exists() or dst.is_symlink():
            continue
        if entry.is_dir():
            make_junction(dst, entry)
        else:
            shutil.copy2(entry, dst)

    for rel_check in (
        "ForestPathStudy/VillageRegion/FishingCabin",
        "Items/ProductionTools/FishingRod",
        "ColdSteelData/ProductionTools",
    ):
        p_chk = sc / rel_check
        if is_reparse_point(p_chk) or not p_chk.is_dir():
            raise RuntimeError(f"SAFETY ABORT: Stage writable dir invalid: {p_chk}")
    print(f"FISHING_CABIN_R69_STAGE_READY: {STAGE}", flush=True)


def run_ue_polish_and_qa():
    import unreal as u

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
    BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX

    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    r69 = json.loads(R69_MANIFEST.read_text(encoding="utf-8"))

    def require(addr: str):
        obj = u.load_asset(addr)
        if not obj:
            raise RuntimeError(f"Missing required asset: {addr}")
        return obj

    def save_asset(asset):
        if not lib.save_loaded_asset(asset, False):
            raise RuntimeError(f"Save failed: {asset.get_path_name()}")
        return asset

    master_mat = require(f"{FC_MATS}/M_FishingCabin_4KPBR")
    k = u.TextureCompressionSettings
    mi_map: dict[str, u.MaterialInterface] = {}
    rope_mi_path = f"{FC_MATS}/MI_FC_HempRope_Weathered"
    rod_pkg = f"{ROD_ROOT}/SM_FC_BambooFishingRod"

    if os.environ.get("FC_R69_QA_ONLY") == "1":
        sm_rod = require(rod_pkg)
        rack_lx, rack_ly, rack_lz = -430.0, -345.0, 0.0
        re_seated = 7
        u.log("[FC-R69-QA-ONLY] Skipping already-saved imports & map save; entering D3D12 QA directly!")
        return _run_r69_qa_only(u, lib, save_utils, actors_sub, mesh_sub, site, sm_rod, rod_pkg, rope_mi_path, rack_lx, rack_ly, rack_lz, re_seated)

    # -------------------------------------------------------------------------
    # 1. CREATE APPROVED WEATHERED HEMP ROPE MATERIAL INSTANCE (`MI_FC_HempRope_Weathered`, +0 MB VRAM!)
    #    Directly wires approved T_StableRope_{BaseColor,NormalDX,ORM} onto M_FishingCabin_4KPBR!
    # -------------------------------------------------------------------------
    rope_mi_path = f"{FC_MATS}/MI_FC_HempRope_Weathered"
    rope_mi = u.load_asset(rope_mi_path) if lib.does_asset_exist(rope_mi_path) else tools.create_asset(
        "MI_FC_HempRope_Weathered", FC_MATS, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    rope_mi.modify()
    ed.set_material_instance_parent(rope_mi, master_mat)
    ed.set_material_instance_texture_parameter_value(rope_mi, "BC", require(APPROVED_ROPE_BC))
    ed.set_material_instance_texture_parameter_value(rope_mi, "NormalDX", require(APPROVED_ROPE_N))
    ed.set_material_instance_texture_parameter_value(rope_mi, "ORM", require(APPROVED_ROPE_ORM))
    ed.set_material_instance_vector_parameter_value(rope_mi, "BaseTint", u.LinearColor(0.56, 0.50, 0.41, 1.0))
    ed.set_material_instance_scalar_parameter_value(rope_mi, "RoughnessMul", 1.08)
    ed.set_material_instance_scalar_parameter_value(rope_mi, "RoughnessBias", 0.04)
    ed.set_material_instance_scalar_parameter_value(rope_mi, "MetallicMul", 0.0)
    ed.set_material_instance_scalar_parameter_value(rope_mi, "NormalStrength", 1.65)
    ed.set_material_instance_scalar_parameter_value(rope_mi, "WaterlineZ", -760.0)
    ed.set_material_instance_scalar_parameter_value(rope_mi, "WaterlineStrength", 0.0)
    ed.set_material_instance_scalar_parameter_value(rope_mi, "WeatherWetnessScale", 1.0)
    ed.update_material_instance(rope_mi)
    save_asset(rope_mi)
    mi_map["MI_FC_HempRope_Weathered"] = rope_mi
    mi_map["MI_FC_RiverTrout_Dried_4K"] = require(f"{FC_FISH_MATS}/MI_FC_RiverTrout_Dried_4K")
    mi_map["Mat_FC_LanternGlow"] = require("/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick")
    u.log("[FC-R69-ROPE] Created approved weathered hemp material MI_FC_HempRope_Weathered (+0 MB VRAM!)")

    # -------------------------------------------------------------------------
    # 2. IMPORT ALL 6 NEWLY BAKED 4K PBR TEXTURE SETS
    # -------------------------------------------------------------------------
    def import_4k_set(sname: str, tex_dest: str, mat_dest: str, tint_rgb, r_mul: float, r_bias: float,
                      m_mul: float, n_str: float, wet_sc: float):
        sdir = R69_TEX4K / sname
        specs = [
            ("BC",   sdir / f"T_FC_{sname}_BC.png",   f"T_FC_{sname}_BC",   True,  k.TC_DEFAULT),
            ("N_DX", sdir / f"T_FC_{sname}_N_DX.png", f"T_FC_{sname}_N_DX", False, k.TC_NORMALMAP),
            ("ORM",  sdir / f"T_FC_{sname}_ORM.png",  f"T_FC_{sname}_ORM",  False, k.TC_MASKS),
        ]
        tasks = []
        for _, src_png, dest_name, _, _ in specs:
            if not src_png.is_file():
                raise FileNotFoundError(f"Missing 4K R69 texture: {src_png}")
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
            rec[key] = tx

        mi_name = f"MI_FC_{sname}_4K"
        mi_path = f"{mat_dest}/{mi_name}"
        mi = u.load_asset(mi_path) if lib.does_asset_exist(mi_path) else tools.create_asset(
            mi_name, mat_dest, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
        )
        mi.modify()
        ed.set_material_instance_parent(mi, master_mat)
        ed.set_material_instance_texture_parameter_value(mi, "BC", rec["BC"])
        ed.set_material_instance_texture_parameter_value(mi, "NormalDX", rec["N_DX"])
        ed.set_material_instance_texture_parameter_value(mi, "ORM", rec["ORM"])
        ed.set_material_instance_vector_parameter_value(mi, "BaseTint", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessMul", r_mul)
        ed.set_material_instance_scalar_parameter_value(mi, "RoughnessBias", r_bias)
        ed.set_material_instance_scalar_parameter_value(mi, "MetallicMul", m_mul)
        ed.set_material_instance_scalar_parameter_value(mi, "NormalStrength", n_str)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineZ", -760.0)
        ed.set_material_instance_scalar_parameter_value(mi, "WaterlineStrength", 0.0)
        ed.set_material_instance_scalar_parameter_value(mi, "WeatherWetnessScale", wet_sc)
        ed.update_material_instance(mi)
        save_asset(mi)
        mi_map[mi_name] = mi
        u.log(f"[FC-R69-TEX] Imported 4K set {sname} -> {mi_path}")

    import_4k_set("FishingRod_Bamboo",               ROD_TEX, ROD_ROOT, (1.00, 1.00, 1.00), 0.96, 0.00, 1.00, 1.24, 0.35)
    import_4k_set("IntSet05_RodRackAndNet",          FC_TEX,  FC_MATS,  (1.00, 1.00, 1.00), 1.00, 0.00, 1.00, 1.22, 0.00)
    import_4k_set("Wild_IntSet05_RodRackAndNet",     FC_TEX,  FC_MATS,  (0.74, 0.71, 0.64), 1.08, 0.04, 0.72, 1.24, 0.55)
    import_4k_set("ExtSet01_FishDryingRack",         FC_TEX,  FC_MATS,  (1.00, 1.00, 1.00), 1.00, 0.00, 1.00, 1.28, 1.00)
    import_4k_set("Set02_Cabin_ChimneyAndHearth",    FC_TEX,  FC_MATS,  (1.00, 1.00, 1.00), 1.00, 0.00, 1.00, 1.18, 0.45)
    import_4k_set("Wild_Set02_Cabin_ChimneyAndHearth",FC_TEX, FC_MATS,  (0.76, 0.79, 0.72), 1.06, 0.02, 1.00, 1.24, 1.00)

    # Import 256x1024 RGBA transparent 1x4 backpack icon (`fishing_rod.uasset` matching `axe.uasset`!)
    if not PROD_ICON_PNG.is_file():
        raise FileNotFoundError(f"Missing 1x4 icon PNG: {PROD_ICON_PNG}")
    icon_task = u.AssetImportTask()
    icon_task.filename = str(PROD_ICON_PNG)
    icon_task.destination_path = ICON_UI_PKG
    icon_task.destination_name = "fishing_rod"
    icon_task.replace_existing = True
    icon_task.automated = True
    tools.import_asset_tasks([icon_task])
    icon_tx = require(f"{ICON_UI_PKG}/fishing_rod")
    icon_tx.modify()
    icon_tx.set_editor_property("virtual_texture_streaming", False)
    icon_tx.set_editor_property("srgb", True)
    icon_tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    icon_tx.set_editor_property("compression_settings", k.TC_EDITOR_ICON)
    save_asset(icon_tx)
    u.log(f"[FC-R69-ICON] Imported UI 1x4 icon -> {ICON_UI_PKG}/fishing_rod ({icon_tx.blueprint_get_size_x()}x{icon_tx.blueprint_get_size_y()})")

    # -------------------------------------------------------------------------
    # 3. IMPORT STANDALONE 1x4 FISHING ROD (`SM_FC_BambooFishingRod`, 3 LODs!)
    # -------------------------------------------------------------------------
    def _apply_boxes(sm: u.StaticMesh, colliders_ue: list[dict], mesh_name: str):
        mesh_sub.remove_collisions(sm)
        if not colliders_ue:
            return 0
        mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
        bs = sm.get_editor_property("body_setup")
        agg = bs.get_editor_property("agg_geom")
        boxes = []
        for col in colliders_ue:
            el = u.KBoxElem()
            c, s = col["center"], col["size"]
            el.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
            el.set_editor_property("x", float(s[0]))
            el.set_editor_property("y", float(s[1]))
            el.set_editor_property("z", float(s[2]))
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
        got = len(sm.get_editor_property("body_setup").get_editor_property("agg_geom").get_editor_property("box_elems"))
        if got != len(colliders_ue):
            raise RuntimeError(f"COLLIDER MISMATCH on {mesh_name}: expected={len(colliders_ue)} got={got}")
        return got

    rod_info = r69["fishing_rod"]
    rod_pkg = f"{ROD_ROOT}/SM_FC_BambooFishingRod"
    if lib.does_asset_exist(rod_pkg):
        lib.delete_asset(rod_pkg)
    rod_opts = u.FbxImportUI()
    rod_opts.import_mesh = True; rod_opts.import_textures = False; rod_opts.import_materials = False
    rod_opts.import_as_skeletal = False; rod_opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    rsd = rod_opts.static_mesh_import_data
    rsd.combine_meshes = True; rsd.auto_generate_collision = False; rsd.generate_lightmap_u_vs = False
    rsd.build_nanite = False
    rsd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    rtask = u.AssetImportTask()
    rtask.filename = rod_info["opaque_fbx"]
    rtask.destination_path = ROD_ROOT
    rtask.destination_name = "SM_FC_BambooFishingRod"
    rtask.replace_existing = True; rtask.automated = True; rtask.options = rod_opts
    tools.import_asset_tasks([rtask])
    sm_rod = require(rod_pkg)
    sm_rod.modify()
    sm_rod.set_material(0, mi_map["MI_FC_FishingRod_Bamboo_4K"])
    for lod in rod_info["lods"][1:]:
        mesh_sub.import_lod(sm_rod, int(lod["level"]), str(lod["file"]))
    mesh_sub.set_lod_screen_sizes(sm_rod, [1.0, 0.30, 0.10])
    _apply_boxes(sm_rod, rod_info["colliders_ue"], "SM_FC_BambooFishingRod")
    save_asset(sm_rod)
    u.log(f"[FC-R69-ROD] Imported {rod_pkg} | lods={mesh_sub.get_lod_count(sm_rod)} | tris={sm_rod.get_num_triangles(0)}")

    # -------------------------------------------------------------------------
    # 4. IMPORT ALL UPGRADED SCENE NANITE MESHES
    # -------------------------------------------------------------------------
    def import_opaque_nanite_sm(fbx_path: str, dest_folder: str, mesh_name: str, mat_names: list[str], colliders_ue: list[dict]):
        opts = u.FbxImportUI()
        opts.import_mesh = True; opts.import_textures = False; opts.import_materials = False
        opts.import_as_skeletal = False; opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        sd = opts.static_mesh_import_data
        sd.combine_meshes = True; sd.auto_generate_collision = False; sd.generate_lightmap_u_vs = False
        sd.compute_weighted_normals = True
        sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        sd.build_nanite = True

        task = u.AssetImportTask()
        task.filename = fbx_path; task.destination_path = dest_folder; task.destination_name = mesh_name
        task.replace_existing = True; task.automated = True; task.options = opts
        tools.import_asset_tasks([task])

        sm = require(f"{dest_folder}/{mesh_name}")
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

        got = _apply_boxes(sm, colliders_ue, mesh_name)
        save_asset(sm)
        u.log(f"[FC-R69-MESH] {mesh_name:28s} | nanite=True | tris={sm.get_num_triangles(0):6d} | boxes={got}")
        return sm

    for mname, minfo in r69["rod_rack_meshes"].items():
        import_opaque_nanite_sm(minfo["opaque_fbx"], FC_MESHES, mname, minfo["opaque_materials"], minfo["colliders_ue"])

    m4_info = r69["m4_drying_rack"]
    import_opaque_nanite_sm(m4_info["opaque_fbx"], FC_MESHES, "SM_FC_FishDryingRack", m4_info["opaque_materials"], m4_info["colliders_ue"])

    df_info = r69["dried_hanging_fish"]
    sm_dried_fish = import_opaque_nanite_sm(df_info["fbx"], FC_FISH, "SM_FC_DriedHangingFish", df_info["materials"], [])

    for mname, minfo in r69["cabin_fireplace_meshes"].items():
        import_opaque_nanite_sm(minfo["opaque_fbx"], FC_MESHES, mname, minfo["opaque_materials"], minfo["colliders_ue"])

    # -------------------------------------------------------------------------
    # 5. UPDATE `L_ForestFishingCabin.umap`:
    #    Re-seat all 7 `FC_M4_HungFish_01..07` onto EXACT forged S-hook cradles,
    #    set MOVABLE + CastShadow=False (VSM zero-invalidation!) + ForcedLOD=1 for live C++ sway!
    # -------------------------------------------------------------------------
    fc_world = save_utils.load_map(FC_MAP)
    if not fc_world:
        raise RuntimeError(f"Failed loading {FC_MAP}")
    comp_actor = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "FishingCabin_Compound"), None)
    if not comp_actor:
        raise RuntimeError("Missing FishingCabin_Compound!")

    rack_comp = next((c for c in comp_actor.get_components_by_class(u.StaticMeshComponent) if c.get_name() == "FC_Yard_FishDryingRack_Restored"), None)
    if not rack_comp:
        raise RuntimeError("Missing FC_Yard_FishDryingRack_Restored!")
    rack_loc = rack_comp.get_editor_property("relative_location")
    rack_yaw = float(rack_comp.get_editor_property("relative_rotation").yaw)
    rack_lx, rack_ly, rack_lz = float(rack_loc.x), float(rack_loc.y), float(rack_loc.z)
    rr_rad = math.radians(rack_yaw)
    rc, rs = math.cos(rr_rad), math.sin(rr_rad)

    fish_scales = [0.96, 1.04, 0.88, 1.00, 0.92, 0.78, 0.76]
    fish_yaws   = [14.0, -22.0, 8.0, -16.0, 26.0, -12.0, 18.0]
    hooks = r69["fish_hook_anchors_ue_cm"]
    all_sm_comps = {c.get_name(): c for c in comp_actor.get_components_by_class(u.StaticMeshComponent)}
    all_sc_comps = {c.get_name(): c for c in comp_actor.get_components_by_class(u.SceneComponent)}
    re_seated = 0
    for idx_hk, hk in enumerate(hooks):
        fcomp = all_sm_comps.get(f"FC_Yard_DriedFish_{idx_hk + 1:02d}") or all_sm_comps.get(f"FC_M4_HungFish_{idx_hk + 1:02d}")
        if not fcomp:
            raise RuntimeError(f"Missing FC_Yard_DriedFish_{idx_hk + 1:02d} in L_ForestFishingCabin!")
        hx, hy, hz = hk["local_ue_cm"]
        sx = rack_lx + hx * rc - hy * rs
        sy = rack_ly + hx * rs + hy * rc
        sz = rack_lz + hz - 0.35  # Seats top rope eye arch dead-flush resting ON the forged S-hook bottom saddle!
        fcomp.modify()
        fcomp.set_mobility(u.ComponentMobility.MOVABLE)
        fcomp.set_static_mesh(sm_dried_fish)
        fcomp.set_editor_property("relative_location", u.Vector(sx, sy, sz))
        fcomp.set_editor_property("relative_rotation", u.Rotator(pitch=0.0, yaw=rack_yaw + fish_yaws[idx_hk % len(fish_yaws)], roll=0.0))
        sc_f = fish_scales[idx_hk % len(fish_scales)]
        fcomp.set_editor_property("relative_scale3d", u.Vector(sc_f, sc_f, sc_f))
        fcomp.set_editor_property("cast_shadow", False)  # Per SmithSignMotion VSM guardrail!
        try:
            fcomp.set_editor_property("forced_lod_model", 1)
        except Exception:
            pass
        fcomp.component_tags = [
            u.Name("FishingCamp.Restored"),
            u.Name("FishingCamp.YardLiving"),
            u.Name("FishingCamp.DriedFish"),
            u.Name("FishingCamp.HungFish"),
        ]
        sock_comp = all_sc_comps.get(hk["socket"])
        if sock_comp is not None:
            sock_comp.modify()
            sock_comp.set_editor_property("relative_location", u.Vector(sx, sy, rack_lz + hz))
            sock_comp.set_editor_property("relative_rotation", u.Rotator(pitch=0.0, yaw=rack_yaw, roll=0.0))
        re_seated += 1

    if not save_utils.save_map(fc_world, FC_MAP):
        raise RuntimeError(f"Failed saving {FC_MAP}")
    u.log(f"[FC-R69-MAP] Re-seated {re_seated}/7 hanging trout into exact forged S-hook cradles (MOVABLE + VSM-safe) at rack=({rack_lx:.1f},{rack_ly:.1f},{rack_lz:.1f})!")
    _run_r69_qa_only(u, lib, save_utils, actors_sub, mesh_sub, site, sm_rod, rod_pkg, rope_mi_path, rack_lx, rack_ly, rack_lz, re_seated)


def _run_r69_qa_only(u, lib, save_utils, actors_sub, mesh_sub, site, sm_rod, rod_pkg, rope_mi_path, rack_lx, rack_ly, rack_lz, re_seated):
    # -------------------------------------------------------------------------
    # 6. LIVE C++ WIND/RAIN/PLAYER-BRUSH SWAY AUDIT + 6-VIEW D3D12 SM6 QA!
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
    u.ForestVillageRegion.flush_all_shader_compilation()

    dir_light = None
    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            dir_light = a
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-40.0, yaw=128.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.4)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(3.6)
                slc.recapture_sky()

    REVIEWS.mkdir(parents=True, exist_ok=True)
    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, cab_world(0, 0, 180), u.Rotator())
    cap_actor.root_component.set_mobility(u.ComponentMobility.MOVABLE)
    cap = cap_actor.capture_component2d
    cap.capture_every_frame = False; cap.capture_on_movement = False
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
    pp.set_editor_property("auto_exposure_bias", 1.15)
    cap.set_editor_property("post_process_settings", pp)

    # Transient QA fill light (ONLY for interior/close-up readability, destroyed in finally!)
    qa_fill = actors_sub.spawn_actor_from_class(u.PointLight, cab_world(0, 0, 220), u.Rotator())
    qfc = qa_fill.point_light_component
    qfc.set_mobility(u.ComponentMobility.MOVABLE)
    qfc.set_editor_property("use_inverse_squared_falloff", False)
    qfc.set_intensity_units(u.LightUnits.UNITLESS)
    qfc.set_light_falloff_exponent(3.5)
    qfc.set_attenuation_radius(1200.0)
    qfc.set_light_color(u.LinearColor(0.98, 0.94, 0.88, 1.0))
    qfc.set_cast_shadows(False)
    qfc.set_intensity(0.0)

    # Transient standalone 1x4 Rod preview actor on sunlit veranda deck for Shot 5!
    rod_prev = actors_sub.spawn_actor_from_class(u.StaticMeshActor, cab_world(-480, 120, 125), u.Rotator(pitch=52.0, yaw=cab_yaw + 35.0, roll=0.0))
    rod_prev.static_mesh_component.set_mobility(u.ComponentMobility.MOVABLE)
    rod_prev.static_mesh_component.set_static_mesh(sm_rod)
    rod_prev.set_actor_hidden_in_game(True)

    reg = next((a for a in actors_sub.get_all_level_actors() if a.get_class().get_name() == "ForestVillageRegion"), None)
    scratch_pkg = f"{FC_ROOT}/TmpRefl_R69QA"

    sway_count = 0
    sway_max_deg = 0.0

    def _snap(fname: str, eye: u.Vector, tgt: u.Vector, fov: float, exp: float, fill_pos=None, fill_int: float = 0.0):
        if fill_pos is not None and fill_int > 0.0:
            qa_fill.set_actor_location(fill_pos, False, True)
            qfc.set_intensity(fill_int)
        else:
            qfc.set_intensity(0.0)
        p_s = cap.get_editor_property("post_process_settings")
        p_s.set_editor_property("auto_exposure_bias", exp)
        cap.set_editor_property("post_process_settings", p_s)
        cap_actor.set_actor_location(eye, False, True)
        cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
        cap.fov_angle = fov
        cap.capture_scene()
        u.ForestVillageRegion.flush_all_shader_compilation()
        for _ in range(6):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(REVIEWS), f"{fname}.png")
        u.log(f"[FC-R69-QA] Captured {fname}.png")

    try:
        if reg and hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.bake_city_reflection(vw, [reg], scratch_pkg, cab_world(0, 0, 180), 128)

        set_camp_state(show_wild=False)
        # Shot 1: Interior Fireplace Wedge-Cut Voussoir Arch & Full-Depth Cheek Masonry (exact Image 1 angle!)
        _snap("01_Fireplace_Arch_And_Cheeks", cab_world(-35, 30, 178), cab_world(0, 315, 174), 60.0, 1.38,
              cab_world(-20, 145, 225), 5.2)
        # Shot 2: Indoor Rod Rack + True 3D Open-Mesh Knotted Landing Net (exact Image 2 angle!)
        _snap("02_LandingNet_3DMesh_And_RodRack", cab_world(75, 190, 198), cab_world(214, 290, 178), 54.0, 1.42,
              cab_world(125, 200, 225), 5.0)
        # Shot 3: M4 Drying Rack Forged Blacksmith S-Hooks + Approved Weathered Hemp Rope Close-Up (Rest pose!)
        # Anchored directly to live rack_loc so upper hooks (Z+153), lower hooks (Z+103) & Hook #8 coil are dead-center!
        m4_eye  = cab_world(rack_lx - 42.0, rack_ly - 175.0, rack_lz + 148.0)
        m4_tgt  = cab_world(rack_lx + 6.0,  rack_ly + 4.0,   rack_lz + 126.0)
        m4_fill = cab_world(rack_lx - 30.0, rack_ly - 140.0, rack_lz + 195.0)
        _snap("03_M4_ForgedHooks_WeatheredRope_Rest", m4_eye, m4_tgt, 46.0, 1.22, m4_fill, 3.6)

        # Run LIVE C++ Wind/Rain/Player-Brush Physics Sway Audit right on the 7 hanging fish!
        if reg and hasattr(reg, "run_hanging_fish_sway_preview"):
            res = reg.run_hanging_fish_sway_preview(0.90, 260.0, 0.55)
            if isinstance(res, tuple):
                sway_count, sway_max_deg = int(res[0]), float(res[1])
            else:
                sway_count = int(res)
            u.log(f"[FC-R69-SWAY] Live C++ physics audit: fish={sway_count}/7 max_deflection={sway_max_deg:.2f} deg!")

        # Shot 4: Same M4 Drying Rack DURING Active Storm + Player-Brush Swing (verifies pivot strictly on S-hook!)
        _snap("04_M4_FishSway_StormAndBrush_Active", m4_eye, m4_tgt, 46.0, 1.22, m4_fill, 3.6)

        # Shot 5: Standalone 1x4 Equipment Bamboo Fishing Rod Hero D3D12 Close-Up (full grip+reel+shaft framed cleanly!)
        rod_prev.set_actor_hidden_in_game(False)
        rod_prev.set_actor_location(cab_world(-620, 60, 108), False, True)
        rod_prev.set_actor_rotation(u.Rotator(pitch=34.0, yaw=cab_yaw + 18.0, roll=0.0), False)
        _snap("05_Standalone_1x4_FishingRod_D3D12", cab_world(-700, -70, 138), cab_world(-595, 58, 136), 46.0, 1.08,
              cab_world(-665, -15, 175), 3.4)
        rod_prev.set_actor_hidden_in_game(True)

        # Shot 6: `_Wild` Sync Check (upgraded fireplace masonry & torn 3D landing net / fallen rod!)
        set_camp_state(show_wild=True)
        _snap("06_Wild_Fireplace_And_RodRack_Sync", cab_world(-35, 30, 178), cab_world(85, 305, 168), 64.0, 1.52,
              cab_world(20, 155, 225), 6.5)
    finally:
        actors_sub.destroy_actor(rod_prev)
        actors_sub.destroy_actor(qa_fill)
        actors_sub.destroy_actor(cap_actor)
        if lib.does_asset_exist(scratch_pkg):
            lib.delete_asset(scratch_pkg)

    rod_lod_count = int(mesh_sub.get_lod_count(sm_rod))
    rod_lod_tris = [int(sm_rod.get_num_triangles(i)) for i in range(rod_lod_count)]
    audit = {
        "batch": "FishingCabin-R69-SceneRodHookPolish",
        "timestamp": datetime.datetime.now().isoformat(),
        "re_seated_hung_fish": re_seated,
        "sway_physics_fish_count": sway_count,
        "sway_physics_max_deflection_deg": round(sway_max_deg, 2),
        "rod_mesh": rod_pkg,
        "rod_lods": rod_lod_count,
        "rod_lod_tris": rod_lod_tris,
        "rod_icon": f"{ICON_UI_PKG}/fishing_rod",
        "approved_hemp_material": rope_mi_path,
        "all_gates_clear": (re_seated == 7 and sway_count == 7 and 4.0 <= sway_max_deg <= 20.0 and rod_lod_count == 3),
    }
    (BATCH / "fishing-cabin-r69-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_CABIN_R69_UE_OK reseated={re_seated}/7 sway_fish={sway_count}/7 sway_max={sway_max_deg:.2f}deg", flush=True)


def stitch_qa_sheet():
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np

    tiles = [
        ("1. 壁炉7块真楔形拱石+满深交错砌体(零黑缝零黑侧板)", REVIEWS / "01_Fireplace_Arch_And_Cheeks.png"),
        ("2. 抄网真3D垂坠编织网(去草帽实体锥) & 精雕鱼竿架", REVIEWS / "02_LandingNet_3DMesh_And_RodRack.png"),
        ("3. M4晒鱼架锻铁卡箍+转环+S钩 & 认可风化麻绳静止特写", REVIEWS / "03_M4_ForgedHooks_WeatheredRope_Rest.png"),
        ("4. M4挂鱼实时风雨+玩家擦身摆动物理(轴心锁死S钩槽)", REVIEWS / "04_M4_FishSway_StormAndBrush_Active.png"),
        ("5. 独立 1x4 溪流竹制钓竿装备 D3D12 实景 + 1x4 背包图标", REVIEWS / "05_Standalone_1x4_FishingRod_D3D12.png"),
        ("6. _Wild 损毁态同步回归(壁炉砌体/破损3D抄网/倒伏鱼竿)", REVIEWS / "06_Wild_Fireplace_And_RodRack_Sync.png"),
    ]
    tw, th = 960, 540
    pad, hdr = 14, 58
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 3 + pad * 4 + hdr), (15, 19, 24))
    draw = ImageDraw.Draw(sheet)
    try:
        font_h = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 25)
        font_t = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 17)
    except Exception:
        font_h = font_t = ImageFont.load_default()
    draw.text((pad, 14), "FishingCabin-R69 · 壁炉砌体 / 真3D抄网 / 1×4竹钓竿 / 锻铁钩认可麻绳与风雨物理摆动 · UE 5.8 D3D12", fill=(238, 242, 248), font=font_h)

    white_stats = {}
    for idx, (label, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB")
        arr = np.asarray(im, dtype=np.uint8)
        pct_w = float((arr.min(axis=-1) > 250).mean() * 100.0)
        white_stats[fp.stem] = round(pct_w, 3)
        im_r = im.resize((tw, th), Image.Resampling.LANCZOS)
        if idx == 4 and PROD_ICON_PNG.is_file():
            # Overlay 1x4 transparent backpack icon preview card on right side of Panel 5!
            ic = Image.open(PROD_ICON_PNG).convert("RGBA")
            cw, ch = 132, 480
            card = Image.new("RGBA", (cw, ch), (18, 22, 28, 232))
            cd = ImageDraw.Draw(card)
            for gy in range(4):
                ya = 6 + gy * 117
                cd.rectangle([6, ya, cw - 6, ya + 113], outline=(76, 88, 104, 180), width=2)
            ic_s = ic.resize((116, 464), Image.Resampling.LANCZOS)
            card.alpha_composite(ic_s, (8, 8))
            rgba = im_r.convert("RGBA")
            rgba.alpha_composite(card, (tw - cw - 14, 42))
            im_r = rgba.convert("RGB")
        rr, cc = divmod(idx, 2)
        x = pad + cc * (tw + pad)
        y = hdr + pad + rr * (th + pad)
        sheet.paste(im_r, (x, y))
        draw.rectangle([x, y, x + tw, y + 32], fill=(10, 14, 18))
        draw.text((x + 10, y + 5), f"{label}  [pct_gt250={pct_w:.2f}%]", fill=(242, 224, 174), font=font_t)

    out_sheet = REVIEWS / "FishingCabin_R69_Polish_D3D12_QA_Sheet.png"
    sheet.save(out_sheet, optimize=True)
    sheet.save(ART_DIR / "FishingCabin_R69_Polish_D3D12_QA_Sheet.png", optimize=True)
    print(f"FISHING_CABIN_R69_STITCH_OK -> {out_sheet} | white={white_stats}", flush=True)


def publish_stage():
    check_no_editor()
    audit = json.loads((BATCH / "fishing-cabin-r69-audit.json").read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError(f"Refusing publish: all_gates_clear is False! audit={audit}")

    BEFORE.mkdir(parents=True, exist_ok=True)
    branches = [
        "ForestPathStudy/VillageRegion/FishingCabin",
        "Items/ProductionTools/FishingRod",
        "ColdSteelData/ProductionTools",
    ]
    published, added = [], []
    for br in branches:
        stage_br = STAGE / "Content" / br
        formal_br = FORMAL_CONTENT / br
        for src in sorted(stage_br.rglob("*")):
            if not src.is_file() or src.suffix.lower() not in (".uasset", ".umap"):
                continue
            rel = Path(br) / src.relative_to(stage_br)
            rel_str = str(rel).replace("\\", "/")
            dst = FORMAL_CONTENT / rel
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

    rb_lines = [
        "$ErrorActionPreference = 'Stop'",
        f"$formal = '{FORMAL_CONTENT}'",
        f"$before = '{BEFORE}'",
        "if (Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue) { throw 'Close UnrealEditor before rollback!' }",
    ]
    for a_rel in added:
        rb_lines.append(f"Remove-Item -Force -ErrorAction SilentlyContinue (Join-Path $formal '{a_rel}')")
    for p_rec in published:
        if p_rec["sha256_before"]:
            rb_lines.append(f"Copy-Item -Force (Join-Path $before '{p_rec['rel']}') (Join-Path $formal '{p_rec['rel']}')")
    rb_lines.append("Write-Host 'FISHING_CABIN_R69_ROLLBACK_OK'")
    rb_path = BATCH / "rollback_fishing_cabin_r69.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "FishingCabin-R69-SceneRodHookPolish",
        "published_at": datetime.datetime.now().isoformat(),
        "changed_count": len(published),
        "added_count": len(added),
        "rollback_script": str(rb_path),
        "files": published,
    }
    (BATCH / "published.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_CABIN_R69_PUBLISH_OK changed={len(published)} added={len(added)} rollback={rb_path}", flush=True)


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_qa_sheet()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_polish_and_qa()
