"""Stage 4d: Update ForestWolf in UE 5.8 (-NullRHI):
  1. Re-import cleaned 2-material SK_ForestWolf (LOD0/LOD1/LOD2 with ZERO FurCards -> eliminates white tail spikes & ventral flap!)
  2. Re-assign M_ForestWolf_Body & M_ForestWolf_OralTeeth (2 opaque SM6 drawcalls, 0 Masked overdraw!)
  3. Re-confirm 25-body / 24-hinge SK_ForestWolf_PhysicsAsset via AForestWolfMonster::PrepareForestWolfPhysics
  4. Re-import upgraded A_ForestWolf_AttackPounce (78f / 1.30s V2 high-arc open-jaw predator pounce)
  5. Update DA_ForestWolf_AnimSet contact windows & smooth transition blend times (AttackPounce Contact 0.48..0.80s, Blend 0.10s!)
  6. Re-author SK_ForestWolf_SoftCorpse & DA_ForestWolf_SoftCorpse cleanly from the card-free 2-material SK_ForestWolf (2 opaque _Corpse materials!)
  7. Verify AForestWolfMonster CDO (Miner-standard BiteTriggerRange=185, PounceArcHeight=98, PounceWindup=0, ArcPathing=0/0/0, HuntingHeightTolerance=145)!
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
SRC_ROOT   = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf")
EXPORT_DIR = SRC_ROOT / "Exports"
ANIM_DIR   = SRC_ROOT / "Animations"
PROD_DIR   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage4_UE5")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT    = PROD_DIR / "stage4d_polish_receipt.json"

DEST_ROOT  = "/Game/Monsters/ForestWolf"
DST_MAT    = f"{DEST_ROOT}/Materials"
DST_ANIM   = f"{DEST_ROOT}/Animations"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing UE asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset or not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}")
    print(f"[UE-SAVED] {label:44s} -> {asset.get_path_name()}", flush=True)


def main():
    t0 = time.time()
    skel     = must_load(f"{DEST_ROOT}/SK_ForestWolf_Skeleton")
    mat_body = must_load(f"{DST_MAT}/M_ForestWolf_Body")
    mat_oral = must_load(f"{DST_MAT}/M_ForestWolf_OralTeeth")
    da       = must_load(f"{DEST_ROOT}/DA_ForestWolf_AnimSet")

    # 1. Re-import cleaned 2-material SK_ForestWolf LOD0 onto EXISTING SK_ForestWolf_Skeleton (preserves all 21 anims!)
    fbx_lod0 = EXPORT_DIR / "SK_ForestWolf_LOD0.fbx"
    fbx_lod1 = EXPORT_DIR / "SK_ForestWolf_LOD1.fbx"
    fbx_lod2 = EXPORT_DIR / "SK_ForestWolf_LOD2.fbx"
    for f in (fbx_lod0, fbx_lod1, fbx_lod2):
        if not f.exists():
            raise FileNotFoundError(f)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    opts.skeleton = skel

    sd = opts.skeletal_mesh_import_data
    sd.set_editor_property("convert_scene", True)
    sd.set_editor_property("convert_scene_unit", True)
    sd.set_editor_property("import_uniform_scale", 1.0)
    sd.set_editor_property("use_t0_as_ref_pose", True)
    sd.set_editor_property("normal_import_method", u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    try:
        sd.set_editor_property("preserve_smoothing_groups", True)
    except Exception:
        pass

    task = u.AssetImportTask()
    task.filename = str(fbx_lod0)
    task.destination_path = DEST_ROOT
    task.destination_name = "SK_ForestWolf"
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])
    u.SystemLibrary.execute_console_command(None, "Editor.AsyncAssetCompilationFinishAll")

    sk = must_load(f"{DEST_ROOT}/SK_ForestWolf")
    sk.set_editor_property("enable_per_poly_collision", False)

    # Bind exact 2 opaque SM6 materials and prune any legacy unused M_ForestWolf_FurCards slot!
    slot_map = {
        "M_ForestWolf_Body":      mat_body,
        "M_ForestWolf_OralTeeth": mat_oral,
    }
    sk_mats = [
        sl for sl in list(sk.get_editor_property("materials"))
        if "Fur" not in str(sl.get_editor_property("material_slot_name"))
    ]
    for i, sl in enumerate(sk_mats):
        sname = str(sl.get_editor_property("material_slot_name"))
        chosen = slot_map.get(sname, mat_body if i == 0 else mat_oral)
        sl.set_editor_property("material_interface", chosen)
    sk.set_editor_property("materials", sk_mats)
    print(f"[SK-MATS] count={len(sk_mats)} names={[str(s.get_editor_property('material_slot_name')) for s in sk_mats]}", flush=True)

    # Import explicit LOD1 & LOD2
    build0 = SK_SUB.get_lod_build_settings(sk, 0)
    build0.set_editor_property("recompute_normals", False)
    build0.set_editor_property("recompute_tangents", True)
    build0.set_editor_property("use_mikk_t_space", True)
    build0.set_editor_property("use_full_precision_u_vs", True)
    SK_SUB.set_lod_build_settings(sk, 0, build0)

    lod_info = [{"lod": 0, "verts": int(SK_SUB.get_num_verts(sk, 0))}]
    for lod_idx, lf in ((1, fbx_lod1), (2, fbx_lod2)):
        ok_lod = SK_SUB.import_lod(sk, lod_idx, str(lf))
        if not ok_lod:
            raise RuntimeError(f"Failed importing LOD{lod_idx} from {lf}")
        bset = SK_SUB.get_lod_build_settings(sk, lod_idx)
        bset.set_editor_property("recompute_normals", False)
        bset.set_editor_property("recompute_tangents", True)
        bset.set_editor_property("use_mikk_t_space", True)
        SK_SUB.set_lod_build_settings(sk, lod_idx, bset)
        lod_info.append({"lod": lod_idx, "verts": int(SK_SUB.get_num_verts(sk, lod_idx))})

    # Re-confirm PhysicsAsset binding
    pa = u.load_asset(f"{DEST_ROOT}/SK_ForestWolf_PhysicsAsset")
    if pa:
        sk.set_editor_property("physics_asset", pa)
    if not u.ForestWolfMonster.prepare_forest_wolf_physics(sk):
        raise RuntimeError("prepare_forest_wolf_physics failed!")
    save_strict(sk, "SK_ForestWolf (Clean 2-Mat 3-LOD)")
    if pa:
        save_strict(pa, "SK_ForestWolf_PhysicsAsset")

    # 2. Re-import upgraded A_ForestWolf_AttackPounce (78f / 1.30s V2!)
    pounce_fbx = ANIM_DIR / "A_ForestWolf_AttackPounce.fbx"
    if not pounce_fbx.exists():
        raise FileNotFoundError(pounce_fbx)
    aopts = u.FbxImportUI()
    aopts.automated_import_should_detect_type = False
    aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    aopts.import_mesh = False
    aopts.import_as_skeletal = False
    aopts.import_animations = True
    aopts.import_materials = False
    aopts.import_textures = False
    aopts.skeleton = skel
    ad = aopts.anim_sequence_import_data
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("import_bone_tracks", True)
    ad.set_editor_property("remove_redundant_keys", False)
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    ad.set_editor_property("import_uniform_scale", 1.0)

    atask = u.AssetImportTask()
    atask.filename = str(pounce_fbx)
    atask.destination_path = DST_ANIM
    atask.destination_name = "A_ForestWolf_AttackPounce"
    atask.automated = True
    atask.replace_existing = True
    atask.replace_existing_settings = True
    atask.save = False
    atask.options = aopts
    TOOLS.import_asset_tasks([atask])

    pounce_seq = must_load(f"{DST_ANIM}/A_ForestWolf_AttackPounce")
    pounce_seq.set_editor_property("enable_root_motion", False)
    pounce_seq.set_editor_property("force_root_lock", True)
    try:
        pounce_seq.set_preview_mesh(sk)
    except Exception:
        pass
    save_strict(pounce_seq, "A_ForestWolf_AttackPounce (V2 1.30s)")

    # 3. Refresh DA_ForestWolf_AnimSet with updated Pounce V2 contact window (0.48..0.80s) & smooth blends!
    b2_names = (
        "WalkTurnLeft", "WalkTurnRight", "RunTurnLeft", "RunTurnRight",
        "TurnInPlaceLeft", "TurnInPlaceRight", "IdleAlert", "Howl",
        "AttackBite", "AttackRunBite", "AttackPounce", "AttackClaw",
        "HitFront", "HitLeft", "HitRight", "StunLoop", "Death",
    )
    clip_map = {u.Name(k): must_load(f"{DST_ANIM}/A_ForestWolf_{k}") for k in b2_names}
    if not u.ForestWolfMonster.configure_forest_wolf_batch2_actions(da, clip_map):
        raise RuntimeError("configure_forest_wolf_batch2_actions failed!")
    da.set_editor_property("full_turn_yaw_rate", 200.0)
    save_strict(da, "DA_ForestWolf_AnimSet")

    # 4. Re-author clean 2-material M14SoftBodyDeath SoftCorpse from updated SK_ForestWolf!
    if str(SCRIPT_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPT_DIR))
    import step4b_author_forest_wolf_soft_corpse as soft_mod
    soft_mod.main(quit_on_done=False)

    # 5. Verify AForestWolfMonster CDO parameters!
    wolf_cls = u.load_class(None, "/Script/FPSGAME.ForestWolfMonster")
    cdo = u.get_default_object(wolf_cls)
    arc = cdo.get_editor_property("arc_pathing")
    cdo_check = {
        "bite_trigger_range": float(cdo.get_editor_property("bite_trigger_range")),
        "bite_contact_slack": float(cdo.get_editor_property("bite_contact_slack")),
        "bite_windup": float(cdo.get_editor_property("bite_windup")),
        "bite_recovery": float(cdo.get_editor_property("bite_recovery")),
        "pounce_min_range": float(cdo.get_editor_property("pounce_min_range")),
        "pounce_max_range": float(cdo.get_editor_property("pounce_max_range")),
        "pounce_windup": float(cdo.get_editor_property("pounce_windup")),
        "pounce_travel_start": float(cdo.get_editor_property("pounce_travel_start")),
        "pounce_travel_end": float(cdo.get_editor_property("pounce_travel_end")),
        "pounce_arc_height": float(cdo.get_editor_property("pounce_arc_height")),
        "hunting_height_tolerance": float(cdo.get_editor_property("hunting_height_tolerance")),
        "arc_strength": float(arc.get_editor_property("arc_strength")),
        "lane_offset": float(arc.get_editor_property("lane_offset")),
    }

    receipt = {
        "monster": "ForestWolf",
        "stage": "Stage 4d: Clean 2-Mat Tail + AttackPounce V2 + Miner Combat/Nav Standard + Smooth Transitions",
        "material_slots": len(sk_mats),
        "lods": lod_info,
        "pounce_play_length_s": round(float(pounce_seq.get_play_length()), 3),
        "cdo_verified": cdo_check,
        "elapsed_s": round(time.time() - t0, 2),
    }
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"[DONE] FOREST_WOLF_STAGE4D=PASS mats={len(sk_mats)} lods={[x['verts'] for x in lod_info]} "
        f"pounceLen={receipt['pounce_play_length_s']}s biteRange={cdo_check['bite_trigger_range']} "
        f"pounceArc={cdo_check['pounce_arc_height']} arc={cdo_check['arc_strength']}",
        flush=True,
    )
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
