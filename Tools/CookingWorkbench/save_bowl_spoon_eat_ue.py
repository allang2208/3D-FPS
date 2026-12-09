"""UE 5.8 Headless Saver & Kaitlin Retargeter — Bowl + Spoon Eating Animations (3P).

1. Saves /Game/Characters/JasonPlayer20261003/FoodNative20261010/Animations/J_Food_BowlSpoon_TwoHands
   with sync markers Contact, Release, NativeConsumeArm, NativeTwoHandConsume and ForceRootLock=True.
2. Retargets cleanly onto SKM_MHC_Kaitlin_BodyMesh using existing RTG_Jason_Kaitlin ->
   /Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_<sha10>_J_Food_BowlSpoon_TwoHands
   preserving exact sync markers & root-lock flags.
3. Registers "Consume.EatBowlSpoon" in BOTH top-level (Jason) and body_variants.kaitlin
   in Content/ColdSteelData/player_body.json.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unreal as u

ROOT = Path("D:/FPS3D/FPSGAME")
OUT = ROOT / "SourceAssets/ThirdPersonBowlSpoon20261209"
DEST_JASON = "/Game/Characters/JasonPlayer20261003/FoodNative20261010/Animations"
DEST_KAITLIN = "/Game/Characters/KaitlinPlayer20261023/Motion/Animations"
CLIP_NAME = "J_Food_BowlSpoon_TwoHands"
AUTHOR = "Tools/CookingWorkbench/author_bowl_spoon_eat_3p.py"
CONFIG_PATH = ROOT / "Content/ColdSteelData/player_body.json"
KAITLIN_WORK = ROOT / "SourceAssets/KaitlinPlayer20261023"

E = u.EditorAssetLibrary
AT = u.AssetToolsHelpers.get_asset_tools()


def finish_compression():
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    u.SystemLibrary.execute_console_command(world, "Editor.AsyncAssetCompilationFinishAll")


def main():
    payload = (OUT / "authored.json").read_bytes()
    data = json.loads(payload)
    c = data["clips"]["Consume.EatBowlSpoon"]
    frames = c["frames"]
    names = data["names"]

    jason_mesh = u.load_asset(data["mesh"])
    if not jason_mesh:
        raise RuntimeError(f"Cannot load Jason mesh: {data['mesh']}")

    # --- 1. Save Jason native 60fps AnimSequence ---
    jason_path = f"{DEST_JASON}/{CLIP_NAME}"
    clip = u.load_asset(jason_path) if E.does_asset_exist(jason_path) else None
    fresh = clip is None
    if fresh:
        factory = u.AnimSequenceFactory()
        factory.set_editor_property("target_skeleton", jason_mesh.skeleton)
        factory.set_editor_property("preview_skeletal_mesh", jason_mesh)
        clip = AT.create_asset(CLIP_NAME, DEST_JASON, u.AnimSequence, factory)

    clip.get_editor_property("platform_target_frame_rate").set_editor_property("default", u.FrameRate(c["rate"], 1))
    ctl = clip.get_editor_property("controller")
    ctl.open_bracket("Author native two-hand bowl + spoon eating animation", False)
    try:
        ctl.set_frame_rate(u.FrameRate(c["rate"], 1), False)
        ctl.set_number_of_frames(u.FrameNumber(len(frames) - 1), False)
        for j, bone in enumerate(names):
            if fresh:
                ctl.add_bone_curve(bone, False)
            keys = [f[j] for f in frames]
            ok = ctl.set_bone_track_keys(
                bone,
                [u.Vector(*t[:3]) for t in keys],
                [u.Quat(*t[3:7]) for t in keys],
                [u.Vector(*t[7:]) for t in keys],
                False,
            )
            if not ok:
                raise RuntimeError(f"Failed writing bone track: {bone}")
    finally:
        ctl.close_bracket(False)

    clip.set_preview_skeletal_mesh(jason_mesh)
    clip.set_editor_property("enable_root_motion", False)
    clip.set_editor_property("force_root_lock", True)
    clip.set_editor_property("root_motion_root_lock", u.RootMotionRootLock.REF_POSE)

    u.AnimationLibrary.remove_all_animation_sync_markers(clip)
    if fresh:
        u.AnimationLibrary.add_animation_notify_track(clip, "ConsumeTiming")
    play_len = clip.get_play_length()
    for marker, frac in [
        ("Contact", c["contact"]),
        ("Release", c["release"]),
        ("NativeConsumeArm", 0.0),
        ("NativeTwoHandConsume", 0.0),
    ]:
        u.AnimationLibrary.add_animation_sync_marker(clip, marker, frac * play_len, "ConsumeTiming")

    for tag, val in {
        "AuthoringScript": AUTHOR,
        "SourceAsset": c["source"],
        "SourceHash": hashlib.sha256(payload).hexdigest(),
        "SourceURL": data["source_url"],
        "MotionScope": data["scope"],
    }.items():
        E.set_metadata_tag(clip, tag, val)

    if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
        raise RuntimeError(f"finalize_authored_animation failed on {jason_path}")
    finish_compression()
    if not E.save_loaded_asset(clip, False):
        raise RuntimeError(f"save_loaded_asset failed on {jason_path}")
    jason_obj_path = clip.get_path_name()
    u.log(f"JASON_BOWL_SPOON_SAVED: {jason_obj_path} len={play_len:.3f}s")

    # --- 2. Retarget onto Kaitlin via existing RTG_Jason_Kaitlin ---
    native_receipt = json.loads((KAITLIN_WORK / "native_install_receipt.json").read_text(encoding="utf-8"))
    kaitlin_meshes = [p for p in native_receipt["skeletal_meshes"] if "/Body/SKM_MHC_Kaitlin_BodyMesh." in p]
    if len(kaitlin_meshes) != 1:
        raise RuntimeError(f"Expected 1 Kaitlin body mesh, got {kaitlin_meshes}")
    kaitlin_mesh = u.load_asset(kaitlin_meshes[0])
    retargeter = u.load_asset("/Game/Characters/KaitlinPlayer20261023/Motion/Rig/RTG_Jason_Kaitlin")
    if not (kaitlin_mesh and retargeter):
        raise RuntimeError("Missing Kaitlin mesh or RTG_Jason_Kaitlin")

    suffix = hashlib.sha256(jason_obj_path.encode()).hexdigest()[:10]
    prefix = f"K_{suffix}_"
    inputs = u.IKRetargetBatchOperationInputs()
    inputs.assets_to_retarget = [E.find_asset_data(jason_obj_path)]
    inputs.source_mesh = jason_mesh
    inputs.target_mesh = kaitlin_mesh
    inputs.ik_retarget_asset = retargeter
    inputs.prefix = prefix
    inputs.target_path = DEST_KAITLIN
    inputs.include_referenced_assets = False
    inputs.overwrite_existing_files = True
    results = u.IKRetargetBatchOperation.run_batch_retarget(inputs)
    finish_compression()

    outputs = [d.get_asset() for d in results if str(d.asset_class_path.asset_name) == "AnimSequence"]
    if len(outputs) != 1:
        raise RuntimeError(f"Expected 1 retargeted AnimSequence, got {len(outputs)}")
    k_clip = outputs[0]

    for prop in ("enable_root_motion", "force_root_lock", "root_motion_root_lock", "rate_scale"):
        val = clip.get_editor_property(prop)
        if k_clip.get_editor_property(prop) != val:
            k_clip.set_editor_property(prop, val)

    # Guarantee exact sync markers on Kaitlin clip!
    u.AnimationLibrary.remove_all_animation_sync_markers(k_clip)
    try:
        u.AnimationLibrary.add_animation_notify_track(k_clip, "ConsumeTiming")
    except Exception:
        pass
    k_len = k_clip.get_play_length()
    for marker, frac in [
        ("Contact", c["contact"]),
        ("Release", c["release"]),
        ("NativeConsumeArm", 0.0),
        ("NativeTwoHandConsume", 0.0),
    ]:
        u.AnimationLibrary.add_animation_sync_marker(k_clip, marker, frac * k_len, "ConsumeTiming")

    finish_compression()
    if not E.save_loaded_asset(k_clip, False):
        raise RuntimeError(f"save_loaded_asset failed on Kaitlin clip {k_clip.get_path_name()}")
    kaitlin_obj_path = k_clip.get_path_name()
    u.log(f"KAITLIN_BOWL_SPOON_SAVED: {kaitlin_obj_path} len={k_len:.3f}s")

    # --- 3. Register Consume.EatBowlSpoon in BOTH Jason & Kaitlin in player_body.json ---
    cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
    cfg["clips"]["Consume.EatBowlSpoon"] = jason_obj_path
    if "body_variants" in cfg and "kaitlin" in cfg["body_variants"]:
        cfg["body_variants"]["kaitlin"]["clips"]["Consume.EatBowlSpoon"] = kaitlin_obj_path
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    receipt = {
        "jason": jason_obj_path,
        "kaitlin": kaitlin_obj_path,
        "duration_s": round(play_len, 4),
        "markers": ["Contact", "Release", "NativeConsumeArm", "NativeTwoHandConsume"],
    }
    (OUT / "assets-saved.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    u.log(f"BOWL_SPOON_3P_SAVED_AND_REGISTERED: {json.dumps(receipt)}")


if __name__ == "__main__":
    main()
