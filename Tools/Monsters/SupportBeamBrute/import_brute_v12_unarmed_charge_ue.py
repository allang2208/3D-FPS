"""UE 5.8 Headless Importer for SupportBeamBrute (矿井搬运工) V12 UnarmedCharge (Option A V3).

Imports A_SupportBeamBrute_UnarmedCharge.fbx (2.15s @ 60fps: [0.00..0.50s] Windup + [0.50..1.50s] 2x0.50s
grounded open-stride sprint loop with 0.0 deg seam + [1.50..2.15s] Right-Shoulder Gore-Ram & Skid-Brake).
"""
from __future__ import annotations

import hashlib
import json
import shutil
import time
from pathlib import Path

import unreal as u

SRC_WINNER = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Exports\Animations_V12_AB"
    r"\A_SupportBeamBrute_UnarmedCharge_OptionA_V11Sprint_RefinedRhino.fbx"
)
FORMAL_FBX = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\SupportBeamBrute\Exports\Animations"
    r"\A_SupportBeamBrute_UnarmedCharge.fbx"
)
DEST_ROOT = "/Game/Monsters/SupportBeamBrute"
RECEIPT_PATH = Path(
    r"F:\FPSGAMEData\ArtProduction\SupportBeamBrute\V12_UnarmedCharge_20261206\v12_unarmed_charge_import_receipt.json"
)
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def save_asset(asset, retries: int = 6) -> None:
    for i in range(retries):
        if EAL.save_loaded_asset(asset, only_if_is_dirty=False):
            return
        if i + 1 < retries:
            time.sleep(1.5)
    raise RuntimeError(f"Failed saving {asset.get_path_name()}")


def main() -> None:
    if not SRC_WINNER.exists():
        raise RuntimeError(f"Missing winner FBX: {SRC_WINNER}")
    # Back up prior formal FBX before replacing
    backup_dir = RECEIPT_PATH.parent / "Before"
    backup_dir.mkdir(parents=True, exist_ok=True)
    if FORMAL_FBX.exists():
        shutil.copy2(FORMAL_FBX, backup_dir / "A_SupportBeamBrute_UnarmedCharge_before.fbx")
    shutil.copy2(SRC_WINNER, FORMAL_FBX)

    sk = u.load_asset(f"{DEST_ROOT}/Meshes/SK_SupportBeamBrute")
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError("Missing SK_SupportBeamBrute")
    skel = sk.get_editor_property("skeleton")

    clip_name = "A_SupportBeamBrute_UnarmedCharge"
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
    at.filename = str(FORMAL_FBX)
    at.destination_name = clip_name
    at.destination_path = f"{DEST_ROOT}/Animations"
    at.automated = True
    at.replace_existing = True
    at.save = False
    at.options = aopts
    TOOLS.import_asset_tasks([at])

    aseq = u.load_asset(f"{DEST_ROOT}/Animations/{clip_name}")
    if not isinstance(aseq, u.AnimSequence) or aseq.get_editor_property("skeleton") != skel:
        raise RuntimeError(f"{clip_name} import or skeleton mismatch")
    try:
        aseq.get_editor_property("platform_target_frame_rate").set_editor_property("default", u.FrameRate(60, 1))
    except Exception:
        pass
    save_asset(aseq)

    receipt = {
        "feature": "SupportBeamBrute_V12_UnarmedCharge_OptionAV3_20261206",
        "display_name": "矿井搬运工",
        "selected_variant": "OptionA_V3_GroundedOpenStride_RefinedRhino",
        "fbx_path": str(FORMAL_FBX),
        "fbx_sha256": sha256_file(FORMAL_FBX),
        "fbx_bytes": FORMAL_FBX.stat().st_size,
        "ue_asset": aseq.get_path_name(),
        "skeleton": skel.get_path_name(),
        "play_length_s": round(float(aseq.get_play_length()), 3),
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"V12_UNARMED_CHARGE_IMPORT_OK: {json.dumps(receipt, ensure_ascii=False)}", flush=True)


if __name__ == "__main__":
    main()
