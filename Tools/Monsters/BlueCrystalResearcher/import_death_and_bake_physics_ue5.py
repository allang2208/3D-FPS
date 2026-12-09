"""Fast headless UE 5.8 updater:
1) Re-imports ONLY A_CrystalResearcher_Death.fbx (preserving all 7 approved V7 Colab clips untouched!)
2) Runs ABlueCrystalResearcher::PrepareResearcherPhysics(sk, True) -> saves 42-body / 22-constraint soft PhysicsAsset + PMs!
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
DEATH_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalResearcher\Exports\Animations\A_CrystalResearcher_Death.fbx")
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BlueCrystalResearcher\V1_20261208")
PROD_DIR.mkdir(parents=True, exist_ok=True)

TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary

# 1) Import ONLY A_CrystalResearcher_Death.fbx
skel = u.load_asset(SKEL_PATH)
if not isinstance(skel, u.Skeleton):
    raise RuntimeError(f"Skeleton missing: {SKEL_PATH}")
if not DEATH_FBX.exists():
    raise RuntimeError(f"Death FBX missing: {DEATH_FBX}")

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
at.filename = str(DEATH_FBX)
at.destination_name = "A_CrystalResearcher_Death"
at.destination_path = f"{ROOT}/Animations"
at.automated = True
at.replace_existing = True
at.save = False
at.options = aopts
TOOLS.import_asset_tasks([at])

aseq = u.load_asset(f"{ROOT}/Animations/A_CrystalResearcher_Death")
if not isinstance(aseq, u.AnimSequence):
    raise RuntimeError("A_CrystalResearcher_Death import failed!")
for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
    try:
        aseq.set_editor_property(k, v)
    except Exception:
        pass
EAL.save_loaded_asset(aseq, False)
dur = float(aseq.get_play_length())
u.log_warning(f"[V8 DeathAnim] Re-imported A_CrystalResearcher_Death ({dur:.3f}s)")

# 2) Rebake 42-body / 22-constraint anatomically aligned soft-body + 19 rigid crystal PhysicsAsset
sk = u.load_asset(SK_PATH)
if not isinstance(sk, u.SkeletalMesh):
    raise RuntimeError("Missing SK_BlueCrystalResearcher")
ok = u.BlueCrystalResearcher.prepare_researcher_physics(sk, True)
if not ok:
    raise RuntimeError("prepare_researcher_physics returned False!")

phys = sk.get_editor_property("physics_asset")
EAL.save_loaded_asset(phys, only_if_is_dirty=False)
EAL.save_loaded_asset(sk, only_if_is_dirty=False)

pm_soft = u.load_asset(f"{ROOT}/Physics/PM_CrystalResearcher_SoftBody")
pm_rigid = u.load_asset(f"{ROOT}/Physics/PM_CrystalResearcher_RigidCrystal")
EAL.save_loaded_asset(pm_soft, only_if_is_dirty=False)
EAL.save_loaded_asset(pm_rigid, only_if_is_dirty=False)

receipt = {
    "feature": "BlueCrystalResearcher_V8_SoftRagdoll_20261208",
    "death_anim_seconds": round(dur, 3),
    "physics_asset": phys.get_path_name(),
    "soft_restitution": round(float(pm_soft.get_editor_property("restitution")), 3),
    "rigid_restitution": round(float(pm_rigid.get_editor_property("restitution")), 3),
    "timestamp": time.time(),
}
(PROD_DIR / "v8_soft_ragdoll_bake_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log_warning(f"[V8 BAKE PASS] {json.dumps(receipt)}")
