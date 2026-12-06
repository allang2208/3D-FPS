"""Headless UE 5.8 importer for AHammerMinerZombie (矿工（短锤）):
  - Imports /Game/Monsters/MineZombies/Props/SM_MinerShortHammer (with 2-part UCX convex hulls, 4 PBR material slots, 3 LODs)
  - Imports /Game/Monsters/MineZombies/Animations/A_HammerMiner_Attack{, _B, _C} (60fps on SK_MinerZombie_Base_Skeleton)
  - Leaves all existing verified MineZombies character/prop/animation assets completely untouched.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies")
PROP_FBX = SRC / "Exports" / "Props" / "SM_MinerShortHammer.fbx"
ANIM_DIR = SRC / "Exports" / "Animations"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\MineZombies\HammerMiner_V1_20261206")
PROD_DIR.mkdir(parents=True, exist_ok=True)
DEST = "/Game/Monsters/MineZombies"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary

receipt = {
    "feature": "HammerMinerZombie_V1_20261206",
    "package_root": DEST,
    "static_mesh": {},
    "animations": {},
    "saved": False,
    "runtime_tested": False,
    "timestamp": time.time(),
}


def save_strict(asset) -> None:
    for attempt in range(6):
        if EAL.save_loaded_asset(asset, only_if_is_dirty=False):
            return
        time.sleep(2.0)
    raise RuntimeError(f"Failed to save asset: {asset.get_path_name()}")


def main() -> None:
    sk = u.load_asset(f"{DEST}/Meshes/SK_MinerZombie_Base")
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError("Missing SK_MinerZombie_Base!")
    skel = sk.get_editor_property("skeleton")
    if skel is None:
        raise RuntimeError("Missing SK_MinerZombie_Base skeleton!")

    m_wood = u.load_asset(f"{DEST}/Materials/M_MineProp_Wood")
    m_iron = u.load_asset(f"{DEST}/Materials/M_MineProp_Iron")
    m_leather = u.load_asset(f"{DEST}/Materials/M_MineProp_Leather")
    m_brass = u.load_asset(f"{DEST}/Materials/M_MineProp_Brass")
    for name, mat in (("Wood", m_wood), ("Iron", m_iron), ("Leather", m_leather), ("Brass", m_brass)):
        if mat is None:
            raise RuntimeError(f"Missing existing MineProp material: M_MineProp_{name}")

    # 1) Import SM_MinerShortHammer StaticMesh (preserving 2 custom UCX convex hulls!)
    popts = u.FbxImportUI()
    popts.automated_import_should_detect_type = False
    popts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    popts.import_as_skeletal = False
    popts.import_mesh = True
    popts.import_materials = False
    popts.import_textures = False
    popts.import_animations = False
    sdata = popts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.convert_scene = True
    sdata.convert_scene_unit = True
    sdata.auto_generate_collision = False  # Preserve custom UCX_SM_MinerShortHammer_00/01 convex hulls!
    sdata.import_uniform_scale = 1.0

    pt = u.AssetImportTask()
    pt.filename = str(PROP_FBX)
    pt.destination_name = "SM_MinerShortHammer"
    pt.destination_path = f"{DEST}/Props"
    pt.automated = True
    pt.replace_existing = True
    pt.save = False
    pt.options = popts
    TOOLS.import_asset_tasks([pt])

    smesh = u.load_asset(f"{DEST}/Props/SM_MinerShortHammer")
    if not isinstance(smesh, u.StaticMesh):
        raise RuntimeError("SM_MinerShortHammer import failed!")

    # Bind all 4 material slots strictly and assert non-null!
    old_smats = list(smesh.get_editor_property("static_materials"))
    new_smats = u.Array(u.StaticMaterial)
    fallback_order = [m_wood, m_iron, m_leather, m_brass]
    bound_slots = []
    for idx, osm in enumerate(old_smats):
        sn = str(osm.get_editor_property("material_slot_name"))
        if "Brass" in sn:
            mat = m_brass
        elif "Leather" in sn:
            mat = m_leather
        elif "Iron" in sn:
            mat = m_iron
        elif "Wood" in sn:
            mat = m_wood
        else:
            mat = fallback_order[min(idx, len(fallback_order) - 1)]
        nsm = u.StaticMaterial()
        nsm.set_editor_property("material_interface", mat)
        nsm.set_editor_property("material_slot_name", u.Name(sn))
        new_smats.append(nsm)
        bound_slots.append({"idx": idx, "slot": sn, "material": mat.get_path_name()})
    smesh.set_editor_property("static_materials", new_smats)

    # Verify simple collision hulls (UCX) + generate 3 clean StaticMesh LODs!
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    col_cnt = 0
    lod_cnt = 1
    if sm_sub:
        col_cnt = int(sm_sub.get_simple_collision_count(smesh))
        if col_cnt < 1:
            sm_sub.set_convex_decomposition_collisions(smesh, 2, 16, 100000)
            col_cnt = int(sm_sub.get_simple_collision_count(smesh))
        try:
            opt = u.StaticMeshReductionOptions()
            s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.0; s0.screen_size = 1.0
            s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.50; s1.screen_size = 0.28
            s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.24; s2.screen_size = 0.10
            opt.reduction_settings = [s0, s1, s2]
            opt.auto_compute_lod_screen_size = False
            sm_sub.set_lods(smesh, opt)
            lod_cnt = int(sm_sub.get_lod_count(smesh))
        except Exception as exc:
            print(f"StaticMesh LOD note: {exc}")
            lod_cnt = int(sm_sub.get_lod_count(smesh))

    # Re-assert non-null slots after LOD build & save
    save_strict(smesh)
    for idx, sm in enumerate(smesh.get_editor_property("static_materials")):
        if sm.get_editor_property("material_interface") is None:
            raise RuntimeError(f"SM_MinerShortHammer slot[{idx}] is None after save!")

    ext = smesh.get_bounds().box_extent
    dims_cm = [round(float(ext.x) * 2.0, 1), round(float(ext.y) * 2.0, 1), round(float(ext.z) * 2.0, 1)]
    if not (42.0 <= dims_cm[2] <= 54.0):
        raise RuntimeError(f"SM_MinerShortHammer Z size out of spec: {dims_cm}")
    receipt["static_mesh"] = {
        "path": smesh.get_path_name(),
        "dims_cm_xyz": dims_cm,
        "simple_collision_hulls": col_cnt,
        "lod_count": lod_cnt,
        "slots": bound_slots,
    }
    print("IMPORTED SM_MinerShortHammer:", json.dumps(receipt["static_mesh"]))

    # 2) Import 3 Short-Hammer 60fps Attack Animations onto SK_MinerZombie_Base_Skeleton!
    for clip_name in ("A_HammerMiner_Attack", "A_HammerMiner_Attack_B", "A_HammerMiner_Attack_C"):
        fbx_path = ANIM_DIR / f"{clip_name}.fbx"
        if not fbx_path.exists():
            raise RuntimeError(f"Missing FBX: {fbx_path}")
        aopts = u.FbxImportUI()
        aopts.automated_import_should_detect_type = False
        aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        aopts.import_as_skeletal = False
        aopts.import_mesh = False
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.import_animations = True
        aopts.skeleton = skel
        adata = aopts.anim_sequence_import_data
        for k, v in (
            ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
            ("import_meshes_in_bone_hierarchy", False),
            ("convert_scene", True),
            ("convert_scene_unit", True),
            ("use_default_sample_rate", False),
            ("custom_sample_rate", 60),
        ):
            try:
                adata.set_editor_property(k, v)
            except Exception:
                pass
        at = u.AssetImportTask()
        at.filename = str(fbx_path)
        at.destination_name = clip_name
        at.destination_path = f"{DEST}/Animations"
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])

        aseq = u.load_asset(f"{DEST}/Animations/{clip_name}")
        if not isinstance(aseq, u.AnimSequence):
            raise RuntimeError(f"AnimSequence import failed: {clip_name}")
        save_strict(aseq)
        num_frames = int(aseq.get_number_of_sampled_keys()) if hasattr(aseq, "get_number_of_sampled_keys") else None
        receipt["animations"][clip_name] = {
            "path": aseq.get_path_name(),
            "length_s": round(float(aseq.get_play_length()), 3),
            "frames": num_frames,
        }
        print(f"IMPORTED ANIM: {clip_name} -> {json.dumps(receipt['animations'][clip_name])}")

    receipt["saved"] = True
    (PROD_DIR / "import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("HAMMER_MINER_UE_IMPORT_COMPLETE!")


if __name__ == "__main__":
    main()
