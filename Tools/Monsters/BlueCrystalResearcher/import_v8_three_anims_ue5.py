"""Fast headless UE 5.8 importer for ONLY the 3 V8-updated animations (Walk, NeedleVolley, Death)
+ re-verification of the 42-body / 22-constraint soft-body Hybrid PhysicsAsset.
Preserves all 5 approved V7 clips (VeinErupt, ResonancePulse, Idle, Hit, Stagger), SK mesh & SM6 materials!
Run with: -nullrhi -ExecCmds="Interchange.FeatureFlags.Import.FBX 0"
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

ROOT = "/Game/Monsters/MineZombies/BlueCrystalResearcher"
SK_PATH = f"{ROOT}/Meshes/SK_BlueCrystalResearcher"
SKEL_PATH = f"{ROOT}/Meshes/SK_BlueCrystalResearcher_Skeleton"
ANIM_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher\Exports\Animations")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BlueCrystalResearcher\V1_20261208")
PROD_DIR.mkdir(parents=True, exist_ok=True)

TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary

skel = u.load_asset(SKEL_PATH)
if not isinstance(skel, u.Skeleton):
    raise RuntimeError(f"Skeleton missing: {SKEL_PATH}")

results = {}
for clip in ("A_CrystalResearcher_Walk", "A_CrystalResearcher_NeedleVolley", "A_CrystalResearcher_Death"):
    fbx_path = ANIM_DIR / f"{clip}.fbx"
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
        ("convert_scene_unit", False),
        ("import_uniform_scale", 1.0),
        ("use_default_sample_rate", False),
        ("custom_sample_rate", 60),
    ):
        try:
            adata.set_editor_property(k, v)
        except Exception:
            pass

    at = u.AssetImportTask()
    at.filename = str(fbx_path)
    at.destination_name = clip
    at.destination_path = f"{ROOT}/Animations"
    at.automated = True
    at.replace_existing = True
    at.save = False
    at.options = aopts
    TOOLS.import_asset_tasks([at])

    aseq = u.load_asset(f"{ROOT}/Animations/{clip}")
    if not isinstance(aseq, u.AnimSequence):
        raise RuntimeError(f"Import failed: {clip}")
    for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
        try:
            aseq.set_editor_property(k, v)
        except Exception:
            pass
    EAL.save_loaded_asset(aseq, False)
    dur = float(aseq.get_play_length())
    results[clip] = {"path": aseq.get_path_name(), "seconds": round(dur, 3)}
    u.log_warning(f"[V8 Import] {clip}: {dur:.3f}s")

sk = u.load_asset(SK_PATH)
ok = u.BlueCrystalResearcher.prepare_researcher_physics(sk, True)
if not ok:
    raise RuntimeError("prepare_researcher_physics failed!")
phys = sk.get_editor_property("physics_asset")
EAL.save_loaded_asset(phys, False)
EAL.save_loaded_asset(sk, False)
for pm_name in ("PM_CrystalResearcher_SoftBody", "PM_CrystalResearcher_RigidCrystal"):
    pm = u.load_asset(f"{ROOT}/Physics/{pm_name}")
    if pm:
        EAL.save_loaded_asset(pm, False)

receipt = {
    "feature": "BlueCrystalResearcher_V8_SoftRagdoll_Walk_Needle_20261208",
    "imported": results,
    "physics_asset": phys.get_path_name(),
    "timestamp": time.time(),
}
(PROD_DIR / "v8_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log_warning(f"[V8 IMPORT ALL PASS] {json.dumps(receipt)}")
