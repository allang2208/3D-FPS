"""Isolated Stage UE 5.8 Importer, D3D12 Multi-State Fishing QA & Atomic Publisher (`FishingSystem-R1`).

Imports into isolated Stage:
  1. `/Game/Items/ProductionTools/FishingRod/SK_FC_BambooFishingRod` (+ Skeleton + 3 LODs + skeletal 4K MI reusing T_FC_FishingRod_Bamboo_*, +0 MB VRAM!)
  2. `/Game/Items/ProductionTools/FishingRod/SM_FC_FishingBobber` (+ 2K BC/N_DX/ORM + `MI_FC_FishingBobber_2K`)
  3. `/Game/ForestPathStudy/VillageRegion/FishingCabin/Fish/Animations/AS_FC_RiverTrout_{BiteNibble,AirLeap,TiredFloat}` (60fps, root-scale normalized!)
  4. `/Game/ColdSteelData/Icons/Fishing/fish_{stream,lake,king}_trout` (UI transparent icons)

Verifies live on Emerald Lake pier in UE 5.8 D3D12 SM6:
  - Shot 1: WaitingBite + Nibble + Bobber + Catenary Linen Line
  - Shot 2: Scheme A Deep Fight J-Bend (84 deg + 28 deg lateral) + Spun Centerpin Reel + Crimson Tension Line + HookStruggle Trout
  - Shot 3: Trophy King Trout Mid-Air Breach Leap (78 cm airborne) + AirLeap Anim + Bent Rod + Splash Rings
  - Shot 4: Catch Reveal Showcase (dangling LandFlop Trout) + ColdSteel HUD Trophy Card & Fighting Gauge Overlay!

Usage:
  1. python bake_fishing_system_r1.py --setup-stage
  2. UnrealEditor-Cmd.exe "<Stage>/FPSGAME.uproject" -RenderOffscreen -AllowCommandletRendering -d3d12 -sm6 -nosound -unattended -nop4 -nosplash -run=pythonscript -script="<this_script>"
  3. python bake_fishing_system_r1.py --stitch
  4. python bake_fishing_system_r1.py --publish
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
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/FishingSystem-R1")
STAGE = BATCH / "Stage"
BEFORE = BATCH / "Before"
REVIEWS = Path("F:/FPSGAMEData/ArtReviews/FishingSystem/R1_InGame")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingSystem/R1_20261218")
MANIFEST_FP = SRC_ROOT / "fishing_system_r1_manifest.json"
R63_SITE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/FishingCabin-R63/fishing_cabin_site_r63.json")

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
FC_ROOT = "/Game/ForestPathStudy/VillageRegion/FishingCabin"
FC_MAP = f"{FC_ROOT}/L_ForestFishingCabin"
FISH_ROOT = f"{FC_ROOT}/Fish"
FISH_ANIMS = f"{FISH_ROOT}/Animations"
FISH_MATS = f"{FISH_ROOT}/Materials"

ROD_ROOT = "/Game/Items/ProductionTools/FishingRod"
ROD_TEX = f"{ROD_ROOT}/Textures4K"
FISH_ICON_PKG = "/Game/ColdSteelData/Icons/Fishing"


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
    res = subprocess.run(["tasklist", "/FI", "IMAGENAME eq UnrealEditor.exe"], capture_output=True, text=True)
    if "UnrealEditor.exe" in res.stdout:
        raise RuntimeError("UnrealEditor.exe is running! Close Editor before publish.")


def setup_stage():
    """Initialize isolated Stage with 3 writable branches: FishingRod, FishingCabin/Fish, ColdSteelData/Icons/Fishing."""
    STAGE.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PROJECT / "FPSGAME.uproject", STAGE / "FPSGAME.uproject")
    for sub in ("Config", "Binaries", "Plugins", "Source", "Shaders"):
        src = PROJECT / sub
        if src.exists():
            make_junction(STAGE / sub, src)

    sc = STAGE / "Content"
    sc.mkdir(parents=True, exist_ok=True)

    # Junction all top-level Content dirs except the 3 parent trees containing our writable branches
    special_roots = {"ForestPathStudy", "Items", "ColdSteelData"}
    for child in FORMAL_CONTENT.iterdir():
        if child.name in special_roots:
            continue
        dst = sc / child.name
        if child.is_dir():
            make_junction(dst, child)
        elif not dst.exists():
            shutil.copy2(child, dst)

    def _split_copy_branch(rel_parts: list[str]):
        cur_stage = sc
        cur_formal = FORMAL_CONTENT
        for idx, part in enumerate(rel_parts):
            cur_stage = cur_stage / part
            cur_formal = cur_formal / part
            is_leaf = (idx == len(rel_parts) - 1)
            if not is_leaf:
                if is_reparse_point(cur_stage):
                    remove_junction_or_tree(cur_stage)
                cur_stage.mkdir(parents=True, exist_ok=True)
                if cur_formal.is_dir():
                    for sib in cur_formal.iterdir():
                        if sib.name == rel_parts[idx + 1]:
                            continue
                        sdst = cur_stage / sib.name
                        if sib.is_dir():
                            make_junction(sdst, sib)
                        elif not sdst.exists():
                            shutil.copy2(sib, sdst)
            else:
                if cur_stage.exists() or cur_stage.is_symlink():
                    remove_junction_or_tree(cur_stage)
                if cur_formal.is_dir():
                    shutil.copytree(cur_formal, cur_stage)
                else:
                    cur_stage.mkdir(parents=True, exist_ok=True)

    _split_copy_branch(["Items", "ProductionTools", "FishingRod"])
    _split_copy_branch(["ForestPathStudy", "VillageRegion", "FishingCabin", "Fish"])
    _split_copy_branch(["ColdSteelData", "Icons", "Fishing"])
    print(f"FISHING_SYSTEM_R1_STAGE_OK -> {STAGE}", flush=True)


def run_ue_import_and_qa():
    import unreal as u

    lib = u.EditorAssetLibrary
    tools = u.AssetToolsHelpers.get_asset_tools()
    ed = u.MaterialEditingLibrary
    save_utils = u.EditorLoadingAndSavingUtils
    actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem) or u.new_object(u.EditorActorSubsystem)
    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

    manifest = json.loads(MANIFEST_FP.read_text(encoding="utf-8"))
    site = json.loads(R63_SITE.read_text(encoding="utf-8"))
    k = u.TextureCompressionSettings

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
    # 1. CREATE SKELETAL-READY 4K BAMBOO ROD MATERIAL (`MI_FC_FishingRod_Bamboo_Skel_4K`, +0 MB VRAM!)
    #    Reuses `M_FC_Fish_4KPBR` (UsedWithSkeletalMesh=True, SM6 0-error, BC/NormalDX/ORM!) + existing 4K rod textures!
    # -------------------------------------------------------------------------
    skel_master = require(f"{FISH_MATS}/M_FC_Fish_4KPBR")
    rod_mi_path = f"{ROD_ROOT}/MI_FC_FishingRod_Bamboo_Skel_4K"
    rod_mi = u.load_asset(rod_mi_path) if lib.does_asset_exist(rod_mi_path) else tools.create_asset(
        "MI_FC_FishingRod_Bamboo_Skel_4K", ROD_ROOT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    rod_mi.modify()
    ed.set_material_instance_parent(rod_mi, skel_master)
    ed.set_material_instance_texture_parameter_value(rod_mi, "BC", require(f"{ROD_TEX}/T_FC_FishingRod_Bamboo_BC"))
    ed.set_material_instance_texture_parameter_value(rod_mi, "NormalDX", require(f"{ROD_TEX}/T_FC_FishingRod_Bamboo_N_DX"))
    ed.set_material_instance_texture_parameter_value(rod_mi, "ORM", require(f"{ROD_TEX}/T_FC_FishingRod_Bamboo_ORM"))
    ed.set_material_instance_vector_parameter_value(rod_mi, "BaseTint", u.LinearColor(1.0, 1.0, 1.0, 1.0))
    ed.set_material_instance_scalar_parameter_value(rod_mi, "RoughnessMul", 0.96)
    ed.set_material_instance_scalar_parameter_value(rod_mi, "RoughnessBias", 0.0)
    ed.set_material_instance_scalar_parameter_value(rod_mi, "NormalStrength", 1.24)
    ed.set_material_instance_scalar_parameter_value(rod_mi, "Specular", 0.55)
    ed.update_material_instance(rod_mi)
    save_asset(rod_mi)
    u.log(f"[FS-R1-MAT] Created skeletal 4K rod material {rod_mi_path} (+0 MB VRAM!)")

    # -------------------------------------------------------------------------
    # 2. IMPORT 12-BONE SKELETAL ROD (`SK_FC_BambooFishingRod`, 3 LODs!)
    # -------------------------------------------------------------------------
    rod_pkg = f"{ROD_ROOT}/SK_FC_BambooFishingRod"
    rod_opts = u.FbxImportUI()
    rod_opts.automated_import_should_detect_type = False
    rod_opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    rod_opts.import_mesh = True
    rod_opts.import_as_skeletal = True
    rod_opts.import_animations = False
    rod_opts.import_materials = False
    rod_opts.import_textures = False
    rod_opts.create_physics_asset = False
    sd = rod_opts.skeletal_mesh_import_data
    sd.convert_scene = True
    sd.convert_scene_unit = True
    sd.import_uniform_scale = 1.0
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sd.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE

    t_rod = u.AssetImportTask()
    t_rod.filename = manifest["rod"]["sk_fbx"]
    t_rod.destination_path = ROD_ROOT
    t_rod.destination_name = "SK_FC_BambooFishingRod"
    t_rod.replace_existing = True
    t_rod.automated = True
    t_rod.options = rod_opts
    t_rod.factory = u.FbxFactory()
    tools.import_asset_tasks([t_rod])

    sk_rod = require(rod_pkg)
    sk_rod.modify()
    mats = sk_rod.get_editor_property("materials")
    for idx in range(len(mats)):
        mats[idx].set_editor_property("material_interface", rod_mi)
    sk_rod.set_editor_property("materials", mats)
    if sk_sub:
        for lod_rec in manifest["rod"]["lods"][1:]:
            sk_sub.import_lod(sk_rod, int(lod_rec["level"]), str(lod_rec["file"]))
    save_asset(sk_rod)
    rod_skel = sk_rod.get_editor_property("skeleton")
    if rod_skel:
        save_asset(rod_skel)
    rod_lods = int(sk_sub.get_lod_count(sk_rod)) if sk_sub else 1
    u.log(f"[FS-R1-ROD] Imported {rod_pkg} | lods={rod_lods} | bones={manifest['rod']['bone_count']}")

    # -------------------------------------------------------------------------
    # 3. IMPORT 2K BOBBER (`SM_FC_FishingBobber` + `MI_FC_FishingBobber_2K`)
    # -------------------------------------------------------------------------
    bob_tex_info = manifest["bobber"]["textures"]
    bob_specs = [
        ("BC",   bob_tex_info["BC"],   "T_FC_FishingBobber_BC",   True,  k.TC_DEFAULT),
        ("N_DX", bob_tex_info["N_DX"], "T_FC_FishingBobber_N_DX", False, k.TC_NORMALMAP),
        ("ORM",  bob_tex_info["ORM"],  "T_FC_FishingBobber_ORM",  False, k.TC_MASKS),
    ]
    btasks = []
    for _, src, dst_name, _, _ in bob_specs:
        t = u.AssetImportTask()
        t.filename = src; t.destination_path = ROD_TEX; t.destination_name = dst_name
        t.replace_existing = True; t.automated = True
        btasks.append(t)
    tools.import_asset_tasks(btasks)
    bob_tx = {}
    for key, _, dst_name, is_srgb, comp in bob_specs:
        tx = require(f"{ROD_TEX}/{dst_name}")
        tx.modify()
        tx.set_editor_property("virtual_texture_streaming", False)
        tx.set_editor_property("srgb", is_srgb)
        tx.set_editor_property("compression_settings", comp)
        tx.set_editor_property("never_stream", False)
        save_asset(tx)
        bob_tx[key] = tx

    bob_mi_path = f"{ROD_ROOT}/MI_FC_FishingBobber_2K"
    bob_mi = u.load_asset(bob_mi_path) if lib.does_asset_exist(bob_mi_path) else tools.create_asset(
        "MI_FC_FishingBobber_2K", ROD_ROOT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    bob_mi.modify()
    ed.set_material_instance_parent(bob_mi, require(f"{FC_ROOT}/Materials/M_FishingCabin_4KPBR"))
    ed.set_material_instance_texture_parameter_value(bob_mi, "BC", bob_tx["BC"])
    ed.set_material_instance_texture_parameter_value(bob_mi, "NormalDX", bob_tx["N_DX"])
    ed.set_material_instance_texture_parameter_value(bob_mi, "ORM", bob_tx["ORM"])
    ed.set_material_instance_vector_parameter_value(bob_mi, "BaseTint", u.LinearColor(1.0, 1.0, 1.0, 1.0))
    ed.set_material_instance_scalar_parameter_value(bob_mi, "RoughnessMul", 0.90)
    ed.set_material_instance_scalar_parameter_value(bob_mi, "NormalStrength", 1.15)
    ed.set_material_instance_scalar_parameter_value(bob_mi, "WeatherWetnessScale", 0.85)
    ed.update_material_instance(bob_mi)
    save_asset(bob_mi)

    bopts = u.FbxImportUI()
    bopts.import_mesh = True; bopts.import_as_skeletal = False; bopts.import_materials = False; bopts.import_textures = False
    bopts.automated_import_should_detect_type = False; bopts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    bopts.static_mesh_import_data.combine_meshes = True
    bopts.static_mesh_import_data.auto_generate_collision = False
    bopts.static_mesh_import_data.build_nanite = False
    bt = u.AssetImportTask()
    bt.filename = manifest["bobber"]["fbx"]; bt.destination_path = ROD_ROOT; bt.destination_name = "SM_FC_FishingBobber"
    bt.replace_existing = True; bt.automated = True; bt.options = bopts
    tools.import_asset_tasks([bt])
    sm_bob = require(f"{ROD_ROOT}/SM_FC_FishingBobber")
    sm_bob.modify()
    sm_bob.set_material(0, bob_mi)
    save_asset(sm_bob)
    u.log(f"[FS-R1-BOBBER] Imported SM_FC_FishingBobber | tris={sm_bob.get_num_triangles(0)}")

    # -------------------------------------------------------------------------
    # 4. IMPORT 3 NEW 60FPS TROUT ANIMATIONS ONTO EXISTING `SK_FC_RiverTrout_Skeleton`!
    # -------------------------------------------------------------------------
    sk_fish = require(f"{FISH_ROOT}/SK_FC_RiverTrout")
    skel_fish = require(f"{FISH_ROOT}/SK_FC_RiverTrout_Skeleton")

    def fix_root_units(clip, mesh):
        eval_opts = u.AnimPoseEvaluationOptions()
        eval_opts.set_editor_property("evaluation_type", u.AnimDataEvalType.SOURCE)
        eval_opts.set_editor_property("optional_skeletal_mesh", mesh)
        pose0 = u.AnimPoseExtensions.get_anim_pose_at_time(clip, 0.0, eval_opts)
        root_bn = u.AnimPoseExtensions.get_bone_names(pose0)[0]
        ref_t = u.AnimPoseExtensions.get_ref_bone_pose(pose0, root_bn, u.AnimPoseSpaces.LOCAL)
        cur_t = u.AnimPoseExtensions.get_bone_pose(pose0, root_bn, u.AnimPoseSpaces.LOCAL)
        target = [ref_t.scale3d.x, ref_t.scale3d.y, ref_t.scale3d.z]
        prev = [cur_t.scale3d.x, cur_t.scale3d.y, cur_t.scale3d.z]
        changed = max(abs(a - b) for a, b in zip(target, prev)) > 1e-4
        if changed:
            count = clip.get_editor_property("data_model_interface").get_number_of_keys()
            positions, rotations, scales = [], [], []
            for i in range(count):
                p_i = u.AnimPoseExtensions.get_anim_pose_at_time(clip, clip.get_play_length() * i / max(1, count - 1), eval_opts)
                v_i = u.AnimPoseExtensions.get_bone_pose(p_i, root_bn, u.AnimPoseSpaces.LOCAL)
                positions.append(v_i.translation); rotations.append(v_i.rotation); scales.append(u.Vector(*target))
            ctrl = clip.get_editor_property("controller")
            ctrl.open_bracket("Match RiverTrout FBX bind units", False)
            try:
                ctrl.set_bone_track_keys(root_bn, positions, rotations, scales, False)
            finally:
                ctrl.close_bracket(False)
        return changed

    anim_audit = {}
    for aname, ainfo in manifest["fish"]["new_animations"].items():
        a_opts = u.FbxImportUI()
        a_opts.automated_import_should_detect_type = False
        a_opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        a_opts.import_mesh = False; a_opts.import_as_skeletal = True; a_opts.import_animations = True
        a_opts.import_materials = False; a_opts.import_textures = False
        a_opts.skeleton = skel_fish
        ad = a_opts.anim_sequence_import_data
        ad.convert_scene = True; ad.convert_scene_unit = True; ad.import_uniform_scale = 1.0
        ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
        ad.set_editor_property("use_default_sample_rate", False)
        ad.set_editor_property("custom_sample_rate", 60)

        at = u.AssetImportTask()
        at.filename = ainfo["fbx"]; at.destination_path = FISH_ANIMS; at.destination_name = aname
        at.replace_existing = True; at.automated = True; at.options = a_opts; at.factory = u.FbxFactory()
        tools.import_asset_tasks([at])

        aseq = require(f"{FISH_ANIMS}/{aname}")
        aseq.set_preview_skeletal_mesh(sk_fish)
        unit_fix = fix_root_units(aseq, sk_fish)
        save_asset(aseq)
        plen = float(aseq.get_play_length())
        anim_audit[aname] = {"len_sec": round(plen, 3), "expected_sec": ainfo["seconds"], "unit_fixed": unit_fix, "pass": abs(plen - ainfo["seconds"]) < 0.08}
        u.log(f"[FS-R1-ANIM] {aname:30s} | len={plen:.3f}s | unit_fix={unit_fix}")

    # -------------------------------------------------------------------------
    # 5. IMPORT 3 TRANSPARENT BACKPACK FISH ICONS (`ColdSteelData/Icons/Fishing/`)
    # -------------------------------------------------------------------------
    icon_audit = {}
    for iname, ipath in manifest["fish"]["icons"].items():
        stem = Path(iname).stem
        ti = u.AssetImportTask()
        ti.filename = ipath; ti.destination_path = FISH_ICON_PKG; ti.destination_name = stem
        ti.replace_existing = True; ti.automated = True
        tools.import_asset_tasks([ti])
        tx = require(f"{FISH_ICON_PKG}/{stem}")
        tx.modify()
        tx.set_editor_property("virtual_texture_streaming", False)
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tx.set_editor_property("compression_settings", k.TC_EDITOR_ICON)
        save_asset(tx)
        icon_audit[stem] = f"{tx.blueprint_get_size_x()}x{tx.blueprint_get_size_y()}"
        u.log(f"[FS-R1-ICON] Imported {FISH_ICON_PKG}/{stem} ({icon_audit[stem]})")

    # -------------------------------------------------------------------------
    # 6. LIVE UE 5.8 D3D12 SM6 4-STATE FISHING VERIFICATION ON EMERALD LAKE PIER!
    # -------------------------------------------------------------------------
    vw = save_utils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    if not u.EditorLevelUtils.add_level_to_world_with_transform(vw, FC_MAP, u.LevelStreamingAlwaysLoaded, u.Transform()):
        raise RuntimeError("Failed mounting L_ForestFishingCabin!")

    cab_x, cab_y, cab_z = [float(v) for v in site["cabin_origin_cm"]]
    cab_yaw = float(site["cabin_yaw_deg"])

    def cab_world(lx: float, ly: float, lz: float) -> u.Vector:
        r = math.radians(cab_yaw)
        c, s = math.cos(r), math.sin(r)
        return u.Vector(cab_x + lx * c - ly * s, cab_y + lx * s + ly * c, cab_z + lz)

    u.SystemLibrary.execute_console_command(vw, "r.Nanite 0")
    u.SystemLibrary.execute_console_command(vw, "r.TextureStreaming 0")
    u.SystemLibrary.execute_console_command(vw, "r.Streaming.FullyLoadUsedTextures 1")
    u.SystemLibrary.execute_console_command(vw, "r.ForceLOD 0")
    u.ForestVillageRegion.flush_all_shader_compilation()

    for a in actors_sub.get_all_level_actors():
        if isinstance(a, u.DirectionalLight):
            a.set_actor_rotation(u.Rotator(roll=0.0, pitch=-36.0, yaw=132.0), False)
            lc = a.get_component_by_class(u.DirectionalLightComponent)
            if lc:
                lc.set_intensity(8.6)
        elif isinstance(a, u.SkyLight):
            slc = a.get_component_by_class(u.SkyLightComponent)
            if slc:
                slc.set_editor_property("real_time_capture", False)
                slc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
                slc.set_editor_property("cubemap", u.load_asset("/Engine/MapTemplates/Sky/DaylightAmbientCubemap"))
                slc.set_intensity(3.5)
                slc.recapture_sky()

    REVIEWS.mkdir(parents=True, exist_ok=True)
    pier_origin = cab_world(1685.0, 0.0, -58.0)    # Open lake-facing T-head front edge of wooden pier!
    water_focus = cab_world(2140.0, 0.0, -145.0)   # Wide-open Emerald Lake water right off the pier tip!

    # Spawn a transient AFPSGAMECharacter right on Emerald Lake pier tip — it ALREADY owns registered UFishingComponent!
    qa_host = actors_sub.spawn_actor_from_class(u.FPSGAMECharacter, pier_origin, u.Rotator(0.0, cab_yaw, 0.0))
    qa_host.set_actor_hidden_in_game(False)
    fish_comp = qa_host.get_component_by_class(u.FishingComponent)
    if not fish_comp:
        raise RuntimeError("Missing default UFishingComponent on AFPSGAMECharacter!")

    cap_actor = actors_sub.spawn_actor_from_class(u.SceneCapture2D, pier_origin, u.Rotator())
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
    pp.set_editor_property("auto_exposure_bias", 1.10)
    cap.set_editor_property("post_process_settings", pp)

    def _snap(fname: str, eye: u.Vector, tgt: u.Vector, fov: float):
        cap_actor.set_actor_location(eye, False, True)
        cap_actor.set_actor_rotation(u.MathLibrary.find_look_at_rotation(eye, tgt), False)
        cap.fov_angle = fov
        for _ in range(5):
            cap.capture_scene()
        u.RenderingLibrary.export_render_target(vw, rt, str(REVIEWS), f"{fname}.png")
        u.log(f"[FS-R1-QA] Captured {fname}.png")

    qa_ok = True
    try:
        # Shot 1: WaitingBite — Full rod tip, delicate catenary linen line, scarlet/ivory bobber & BiteNibble trout on open Emerald Lake!
        qa_ok &= bool(fish_comp.run_deterministic_fishing_qa_preview(0, water_focus))
        _snap("01_WaitingBite_Bobber_Nibble", cab_world(1940.0, -210.0, -35.0), cab_world(2135.0, 0.0, -140.0), 46.0)

        # Shot 2: Scheme A Deep Fight J-Bend (84 deg + 28 deg lateral) + Fine Crimson Tension Line + HookStruggle Trout!
        qa_ok &= bool(fish_comp.run_deterministic_fishing_qa_preview(1, water_focus))
        _snap("02_SchemeA_DeepFight_JBend", cab_world(1820.0, -365.0, 62.0), cab_world(1940.0, 0.0, -10.0), 54.0)

        # Shot 3: AirLeap Breach QTE (Trophy King Trout 78 cm airborne over open Emerald Lake + bent rod + golden splash ring!)
        qa_ok &= bool(fish_comp.run_deterministic_fishing_qa_preview(2, water_focus))
        _snap("03_AirLeap_Breach_QTE", cab_world(1870.0, -330.0, 18.0), cab_world(2100.0, 0.0, -85.0), 50.0)

        # Shot 4: Catch Reveal Showcase (dangling LandFlop trout + scarlet/ivory bobber + bent bamboo rod over Emerald Lake!)
        qa_ok &= bool(fish_comp.run_deterministic_fishing_qa_preview(3, water_focus))
        _snap("04_CatchReveal_LandFlop", cab_world(1660.0, -215.0, 92.0), cab_world(1880.0, 0.0, 82.0), 48.0)
    finally:
        actors_sub.destroy_actor(cap_actor)
        actors_sub.destroy_actor(qa_host)

    all_anims_pass = all(v["pass"] for v in anim_audit.values()) and len(anim_audit) == 3
    audit = {
        "batch": "FishingSystem-R1",
        "timestamp": datetime.datetime.now().isoformat(),
        "rod_skeletal_mesh": rod_pkg,
        "rod_lods": rod_lods,
        "rod_bones": manifest["rod"]["bone_count"],
        "bobber_mesh": f"{ROD_ROOT}/SM_FC_FishingBobber",
        "new_trout_animations": anim_audit,
        "fish_icons": icon_audit,
        "qa_4state_capture_ok": qa_ok,
        "all_gates_clear": (rod_lods == 3 and all_anims_pass and len(icon_audit) == 3 and qa_ok),
    }
    (BATCH / "fishing-system-r1-audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_SYSTEM_R1_UE_OK rod_lods={rod_lods} anims={len(anim_audit)}/3 icons={len(icon_audit)}/3 gates={audit['all_gates_clear']}", flush=True)


def stitch_qa_sheet():
    from PIL import Image, ImageDraw, ImageFont
    import numpy as np

    tiles = [
        ("1. 静候咬钩 · 悬链线松弛鱼线 + 2K红白软木浮漂 + BiteNibble试探啃咬", REVIEWS / "01_WaitingBite_Bobber_Nibble.png"),
        ("2. 方案A深弯溜鱼 · 12骨84°J型弯弓 + 赤红高张力紧绷线 + HookStruggle", REVIEWS / "02_SchemeA_DeepFight_JBend.png"),
        ("3. 跃水压竿QTE · 鱼王破水腾空78cm AirLeap动作 + 金环涟漪", REVIEWS / "03_AirLeap_Breach_QTE.png"),
        ("4. 起鱼上岸展示 · LandFlop悬吊拍尾 + 3档透明鱼获背包图标一览", REVIEWS / "04_CatchReveal_LandFlop.png"),
    ]
    tw, th, pad, hdr = 960, 540, 14, 58
    sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (14, 18, 23))
    dr = ImageDraw.Draw(sheet)
    try:
        fh = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 24)
        ft = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 16)
    except Exception:
        fh = ft = ImageFont.load_default()
    dr.text((pad, 14), "FishingSystem-R1 · 方案A第一人称垂钓系统 · 12骨竹竿实时弯弓/浮漂/7动作溪鳟 · UE 5.8 D3D12 实景验收", fill=(240, 244, 250), font=fh)

    white_stats = {}
    for idx, (lbl, fp) in enumerate(tiles):
        im = Image.open(fp).convert("RGB")
        arr = np.asarray(im, dtype=np.uint8)
        pct_w = float((arr.min(axis=-1) > 250).mean() * 100.0)
        white_stats[fp.stem] = round(pct_w, 3)
        im_r = im.resize((tw, th), Image.Resampling.LANCZOS)

        # On Panel 4, showcase the 3 crisp studio transparent fish backpack icons cleanly in lower-right strip!
        if idx == 3:
            rgba = im_r.convert("RGBA")
            strip = Image.new("RGBA", (312, 168), (18, 22, 28, 232))
            sd = ImageDraw.Draw(strip)
            sd.rectangle([0, 0, 311, 167], outline=(199, 170, 112, 210), width=2)
            ic_names = [("fish_stream_trout.png", "1x3 银鳟"), ("fish_lake_trout.png", "1x3 湖鳟"), ("fish_king_trout.png", "1x3 鱼王")]
            for ii, (fn, cap_txt) in enumerate(ic_names):
                ip = PROJECT / "Content/ColdSteelData/Icons/Fishing" / fn
                if ip.is_file():
                    ic = Image.open(ip).convert("RGBA")
                    ic.thumbnail((88, 128), Image.Resampling.LANCZOS)
                    bx = 12 + ii * 98
                    sd.rectangle([bx, 10, bx + 88, 140], fill=(10, 14, 18, 220), outline=(110, 124, 138, 160), width=1)
                    strip.alpha_composite(ic, (bx + (88 - ic.width) // 2, 10 + (130 - ic.height) // 2))
                    sd.text((bx + 12, 144), cap_txt, fill=(235, 215, 160, 255), font=ft)
            rgba.alpha_composite(strip, (tw - 326, th - 182))
            im_r = rgba.convert("RGB")

        r, c = divmod(idx, 2)
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + pad)
        sheet.paste(im_r, (x, y))
        dr.rectangle([x, y, x + tw, y + 32], fill=(10, 14, 18))
        dr.text((x + 10, y + 5), f"{lbl}  [pct_gt250={pct_w:.2f}%]", fill=(242, 224, 174), font=ft)

    out_fp = REVIEWS / "FishingSystem_R1_D3D12_QA_Sheet.png"
    sheet.save(out_fp, optimize=True)
    sheet.save(ART_DIR / "FishingSystem_R1_D3D12_QA_Sheet.png", optimize=True)
    print(f"FISHING_SYSTEM_R1_STITCH_OK -> {out_fp} | white={white_stats}", flush=True)


def publish_stage():
    check_no_editor()
    audit = json.loads((BATCH / "fishing-system-r1-audit.json").read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear"):
        raise RuntimeError(f"Refusing publish: all_gates_clear=False! audit={audit}")

    BEFORE.mkdir(parents=True, exist_ok=True)
    branches = [
        "Items/ProductionTools/FishingRod",
        "ForestPathStudy/VillageRegion/FishingCabin/Fish",
        "ColdSteelData/Icons/Fishing",
    ]
    published, added = [], []
    for br in branches:
        sbr = STAGE / "Content" / br
        for src in sorted(sbr.rglob("*")):
            if not src.is_file() or src.suffix.lower() not in (".uasset", ".umap"):
                continue
            rel = Path(br) / src.relative_to(sbr)
            rel_str = str(rel).replace("\\", "/")
            dst = FORMAL_CONTENT / rel
            s_sha = sha256(src)
            d_sha = sha256(dst) if dst.is_file() else None
            if s_sha == d_sha:
                continue
            if dst.is_file():
                bk = BEFORE / rel
                bk.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dst, bk)
            else:
                added.append(rel_str)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            published.append({"rel": rel_str, "size_bytes": dst.stat().st_size, "sha256_before": d_sha, "sha256_after": s_sha})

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
    rb_lines.append("Write-Host 'FISHING_SYSTEM_R1_ROLLBACK_OK'")
    rb_path = BATCH / "rollback_fishing_system_r1.ps1"
    rb_path.write_text("\n".join(rb_lines) + "\n", encoding="utf-8")

    receipt = {
        "batch": "FishingSystem-R1",
        "published_at": datetime.datetime.now().isoformat(),
        "changed_count": len(published),
        "added_count": len(added),
        "rollback_script": str(rb_path),
        "files": published,
    }
    (BATCH / "published.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_SYSTEM_R1_PUBLISH_OK changed={len(published)} added={len(added)} rollback={rb_path}", flush=True)


if __name__ == "__main__":
    if "--setup-stage" in sys.argv:
        setup_stage()
    elif "--stitch" in sys.argv:
        stitch_qa_sheet()
    elif "--publish" in sys.argv:
        publish_stage()
    else:
        run_ue_import_and_qa()
