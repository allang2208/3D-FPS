"""Stage 4g: Import the 3 new Elden-Ring-Inspired Wolf Combat Kit AnimSequences into UE 5.8 (-NullRHI)
and map DA_ForestWolf_AnimSet active melee slots to them while PRESERVING ALL legacy melee assets untouched!
  - Preserved untouched in /Game/Monsters/ForestWolf/Animations/:
      A_ForestWolf_AttackBite, A_ForestWolf_AttackRunBite, A_ForestWolf_AttackClaw
  - Newly imported & bound as active combat slots in DA_ForestWolf_AnimSet:
      AttackBite    -> A_ForestWolf_ER_DoubleSnapBite (1.283s, 2-hit 0.40..0.56 & 0.70..0.88)
      AttackClaw    -> A_ForestWolf_ER_RearSlamStrike (1.183s, contact 0.45..0.66)
      AttackRunBite -> A_ForestWolf_ER_DashCarveBite  (0.950s, contact 0.22..0.44)
      AttackPounce  -> A_ForestWolf_AttackPounce      (1.283s, pass-through V2.1 kept active!)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

ANIM_DIR  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
RECEIPT   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage4_UE5/stage4g_er_combat_kit_receipt.json")
DEST_ROOT = "/Game/Monsters/ForestWolf"
DST_ANIM  = f"{DEST_ROOT}/Animations"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL   = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing UE asset: {path}")
    return a


def import_anim(src_fbx: Path, asset_name: str, skel, preview_sk) -> dict:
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
    try:
        seq.set_preview_mesh(preview_sk)
    except Exception:
        pass
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"Failed saving {asset_name}")
    plen = round(float(seq.get_play_length()), 3)
    print(f"[UE-ER-SAVED] {asset_name:34s} play_length={plen:.3f}s", flush=True)
    return {"name": asset_name, "play_length_s": plen}


def main():
    t0 = time.time()
    sk   = must_load(f"{DEST_ROOT}/SK_ForestWolf")
    skel = must_load(f"{DEST_ROOT}/SK_ForestWolf_Skeleton")
    da   = must_load(f"{DEST_ROOT}/DA_ForestWolf_AnimSet")

    # 1) Verify legacy melee assets are 100% preserved intact (zero deletion!)
    legacy_preserved = {}
    for lname in ("A_ForestWolf_AttackBite", "A_ForestWolf_AttackRunBite", "A_ForestWolf_AttackClaw"):
        exists = EAL.does_asset_exist(f"{DST_ANIM}/{lname}")
        if not exists:
            raise RuntimeError(f"Legacy asset unexpectedly missing: {lname}")
        legacy_preserved[lname] = True

    # 2) Import the 3 new Elden Ring combat kit AnimSequences!
    imported = []
    for cname in ("A_ForestWolf_ER_DoubleSnapBite", "A_ForestWolf_ER_RearSlamStrike", "A_ForestWolf_ER_DashCarveBite"):
        imported.append(import_anim(ANIM_DIR / f"{cname}.fbx", cname, skel, sk))

    # 3) Bind active melee slots in DA_ForestWolf_AnimSet to the new Elden Ring AnimSequences!
    non_melee = (
        "WalkTurnLeft", "WalkTurnRight", "RunTurnLeft", "RunTurnRight",
        "TurnInPlaceLeft", "TurnInPlaceRight", "IdleAlert", "Howl",
        "AttackPounce", "HitFront", "HitLeft", "HitRight", "StunLoop", "Death",
    )
    clip_map = {u.Name(k): must_load(f"{DST_ANIM}/A_ForestWolf_{k}") for k in non_melee}
    clip_map[u.Name("AttackBite")]    = must_load(f"{DST_ANIM}/A_ForestWolf_ER_DoubleSnapBite")
    clip_map[u.Name("AttackRunBite")] = must_load(f"{DST_ANIM}/A_ForestWolf_ER_DashCarveBite")
    clip_map[u.Name("AttackClaw")]    = must_load(f"{DST_ANIM}/A_ForestWolf_ER_RearSlamStrike")

    if not u.ForestWolfMonster.configure_forest_wolf_batch2_actions(da, clip_map):
        raise RuntimeError("configure_forest_wolf_batch2_actions failed!")
    da.set_editor_property("full_turn_yaw_rate", 200.0)
    if not EAL.save_loaded_asset(da, False):
        raise RuntimeError("Failed saving DA_ForestWolf_AnimSet")

    actions = da.get_editor_property("actions")
    verified = {}
    for key in ("AttackBite", "AttackRunBite", "AttackClaw", "AttackPounce"):
        e = actions[u.Name(key)]
        seq = e.get_editor_property("sequence")
        verified[key] = {
            "sequence": seq.get_name() if seq else "NONE",
            "play_length_s": round(float(seq.get_play_length()), 3) if seq else 0.0,
            "blend_s": round(float(e.get_editor_property("blend_seconds")), 3),
            "contact": [
                round(float(e.get_editor_property("contact_start_seconds")), 3),
                round(float(e.get_editor_property("contact_end_seconds")), 3),
            ],
        }

    receipt = {
        "monster": "ForestWolf",
        "stage": "Stage 4g: Fluid Elden Ring Combat Kit Replacement (Legacy Melee Preserved Intact)",
        "legacy_preserved": legacy_preserved,
        "imported": imported,
        "actions_verified": verified,
        "elapsed_s": round(time.time() - t0, 2),
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE] STAGE4G_ER_KIT=PASS elapsed={receipt['elapsed_s']}s", flush=True)


if __name__ == "__main__":
    main()
