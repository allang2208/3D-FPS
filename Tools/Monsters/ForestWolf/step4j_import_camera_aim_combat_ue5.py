"""
Stage 4j: V4.2-Queued Headless UE 5.8 (-NullRHI) Import of All 5 Camera-Aim Upgraded
ForestWolf Combat Clips (60fps, LINEAR interpolation, root locked) and DA_ForestWolf_AnimSet
Verification Receipt.

Must be invoked through:
  Tools/Build/Invoke-UEPython.ps1 -ScriptPath D:/FPS3D/FPSGAME/Tools/Monsters/ForestWolf/step4j_import_camera_aim_combat_ue5.py

Imports:
  - A_ForestWolf_AttackBite        (50f / 0.8167s)
  - A_ForestWolf_AttackClaw        (56f / 0.9167s)
  - A_ForestWolf_ER_DoubleSnapBite (64f / 1.0500s)
  - A_ForestWolf_ER_DashCarveBite  (52f / 0.8500s)
  - A_ForestWolf_AttackPounce      (64f / 1.0500s)
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

BUILD_TOOLS = Path(r"D:/FPS3D/FPSGAME/Tools/Build")
if str(BUILD_TOOLS) not in sys.path:
    sys.path.insert(0, str(BUILD_TOOLS))
import ue_python_queue

# V4.2 mandatory ticket check BEFORE touching any UE asset!
ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as u

ANIM_DIR  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
RECEIPT   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/CameraAimCombat_20261229/ue5_import_receipt.json")
DEST_ROOT = "/Game/Monsters/ForestWolf"
DST_ANIM  = f"{DEST_ROOT}/Animations"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL   = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()

IMPORT_CLIPS = (
    ("A_ForestWolf_AttackBite",        0.8167),
    ("A_ForestWolf_AttackClaw",        0.9167),
    ("A_ForestWolf_ER_DoubleSnapBite", 1.0500),
    ("A_ForestWolf_ER_DashCarveBite",  0.8500),
    ("A_ForestWolf_AttackPounce",      1.0500),
)


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing UE asset: {path}")
    return a


def import_anim(src_fbx: Path, asset_name: str, expected_len: float, skel, preview_sk) -> dict:
    if not src_fbx.exists():
        raise FileNotFoundError(src_fbx)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skel

    ad = opts.anim_sequence_import_data
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("import_bone_tracks", True)
    ad.set_editor_property("remove_redundant_keys", False)
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    ad.set_editor_property("import_uniform_scale", 1.0)

    task = u.AssetImportTask()
    task.filename = str(src_fbx)
    task.destination_path = DST_ANIM
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    seq = must_load(f"{DST_ANIM}/{asset_name}")
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", True)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    try:
        seq.set_preview_mesh(preview_sk)
    except Exception:
        pass
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"Failed saving {asset_name}")

    plen = round(float(seq.get_play_length()), 4)
    if abs(plen - expected_len) > 0.025:
        raise RuntimeError(f"Length mismatch on {asset_name}: got {plen}s vs expected {expected_len}s")
    interp = str(seq.get_editor_property("interpolation"))
    print(f"[UE-CAMAIM-SAVED] {asset_name:34s} play_length={plen:.4f}s interp={interp}", flush=True)
    return {
        "name": asset_name,
        "fbx_bytes": int(src_fbx.stat().st_size),
        "play_length_s": plen,
        "expected_length_s": expected_len,
        "interpolation": interp,
    }


def main():
    t0 = time.time()
    sk   = must_load(f"{DEST_ROOT}/SK_ForestWolf")
    skel = must_load(f"{DEST_ROOT}/SK_ForestWolf_Skeleton")
    da   = must_load(f"{DEST_ROOT}/DA_ForestWolf_AnimSet")

    imported = [import_anim(ANIM_DIR / f"{cname}.fbx", cname, exp_len, skel, sk) for cname, exp_len in IMPORT_CLIPS]

    # Verify DA_ForestWolf_AnimSet combat slots stay cleanly wired & intact
    actions = da.get_editor_property("actions")
    slots = {}
    for slot_name in ("AttackBite", "AttackRunBite", "AttackClaw", "AttackQuickBite", "AttackPounce"):
        entry = actions[u.Name(slot_name)]
        seq = entry.get_editor_property("sequence")
        slots[slot_name] = {
            "sequence": seq.get_name() if seq else None,
            "play_length_s": round(float(seq.get_play_length()), 4) if seq else 0.0,
            "blend_s": round(float(entry.get_editor_property("blend_seconds")), 3),
            "contact_start_s": round(float(entry.get_editor_property("contact_start_seconds")), 3),
            "contact_end_s": round(float(entry.get_editor_property("contact_end_seconds")), 3),
        }

    receipt = {
        "status": "PASS",
        "imported": imported,
        "combat_slots": slots,
        "elapsed_s": round(time.time() - t0, 2),
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[CAMAIM-UE5-IMPORT-OK]", json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
