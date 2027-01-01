"""Bake 5 standalone, zero-cross-reference UAnimSequence assets for Stablemaster Perkins
(SK_Stablemaster_Body_R8_Skeleton) from perkins_bow_anims.json.gz.

Output assets (all under DefaultGame.ini DirectoriesToAlwaysCook StablemasterHandsR8):
  /Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Animations/
    - A_Perkins_Bow_Carry
    - A_Perkins_Bow_Ready
    - A_Perkins_Bow_Draw
    - A_Perkins_Bow_Hold
    - A_Perkins_Bow_Release

MUST be launched through V4.2 queue:
  powershell -File D:/FPS3D/FPSGAME/Tools/Build/Invoke-UEPython.ps1 \
      -ScriptPath D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/Stablemaster/HandsR8/save_perkins_bow_anims_ue.py \
      -Options @("-NullRHI")
"""
import gzip
import hashlib
import json
import sys
from pathlib import Path

TOOLS_BUILD = Path(r"D:\FPS3D\FPSGAME\Tools\Build")
if str(TOOLS_BUILD) not in sys.path:
    sys.path.insert(0, str(TOOLS_BUILD))
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as u

SRC_GZ = Path(r"D:\FPS3D\FPSGAME\SourceAssets\HillsVillageStable\StablemasterHandsR8\perkins_bow_anims.json.gz")
RECEIPT_PATH = Path(r"D:\FPS3D\FPSGAME\SourceAssets\HillsVillageStable\StablemasterHandsR8\perkins_bow_ue_receipt.json")
DEST_DIR = "/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Animations"


def run():
    if not SRC_GZ.is_file():
        raise RuntimeError(f"Missing retargeted source data: {SRC_GZ}")

    digest = hashlib.sha256(SRC_GZ.read_bytes()).hexdigest()
    with gzip.open(SRC_GZ, "rt", encoding="utf-8") as f:
        data = json.load(f)

    mesh = u.load_asset(data["mesh"])
    if not mesh:
        raise RuntimeError(f"Failed to load Perkins skeletal mesh: {data['mesh']}")
    skeleton = mesh.skeleton
    if not skeleton:
        raise RuntimeError(f"Perkins skeletal mesh has no skeleton: {data['mesh']}")

    lib = u.EditorAssetLibrary
    asset_tools = u.AssetToolsHelpers.get_asset_tools()
    if not lib.does_directory_exist(DEST_DIR):
        lib.make_directory(DEST_DIR)

    factory = u.AnimSequenceFactory()
    factory.set_editor_property("target_skeleton", skeleton)
    factory.set_editor_property("preview_skeletal_mesh", mesh)

    bone_names = data["names"]
    receipt = {
        "complete": False,
        "independent_copy": True,
        "skeleton": skeleton.get_path_name(),
        "mesh": mesh.get_path_name(),
        "source_sha256": digest,
        "clips": {},
    }

    for role in ("Carry", "Ready", "Draw", "Hold", "Release"):
        clip_data = data["clips"][role]
        name = f"A_Perkins_Bow_{role}"
        asset_path = f"{DEST_DIR}/{name}"

        if lib.does_asset_exist(asset_path):
            clip = u.load_asset(asset_path)
            if not clip:
                raise RuntimeError(f"Failed to load existing asset: {asset_path}")
        else:
            clip = asset_tools.create_asset(name, DEST_DIR, u.AnimSequence, factory)
            if not clip:
                raise RuntimeError(f"Failed to create AnimSequence: {asset_path}")

        if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
            raise RuntimeError(f"Failed initial finalize on {name}")

        frames = clip_data["frames"]
        rate = int(clip_data["rate"])
        n_frames = len(frames)

        ctl = clip.get_editor_property("controller")
        ctl.open_bracket(f"Author standalone Perkins bow {role}", False)
        try:
            ctl.remove_all_bone_tracks(False)
            ctl.set_frame_rate(u.FrameRate(rate, 1), False)
            ctl.set_number_of_frames(u.FrameNumber(max(1, n_frames - 1)), False)
            for j, bname in enumerate(bone_names):
                ctl.add_bone_curve(bname, False)
                pos_keys = [u.Vector(f[j][0], f[j][1], f[j][2]) for f in frames]
                rot_keys = [u.Quat(f[j][3], f[j][4], f[j][5], f[j][6]) for f in frames]
                scl_keys = [u.Vector(f[j][7], f[j][8], f[j][9]) for f in frames]
                if not ctl.set_bone_track_keys(bname, pos_keys, rot_keys, scl_keys, False):
                    raise RuntimeError(f"Failed to set bone track keys for {bname} on {name}")
            if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
                raise RuntimeError(f"Failed populate finalize on {name}")
        finally:
            ctl.close_bracket(False)

        clip.set_preview_skeletal_mesh(mesh)
        clip.set_editor_property("enable_root_motion", False)
        clip.set_editor_property("force_root_lock", True)
        clip.set_editor_property("root_motion_root_lock", u.RootMotionRootLock.REF_POSE)

        # Write Perkins's own bow-contact curves (zero dependency on SparrowBow curves)
        times = [i / float(rate) for i in range(n_frames)]
        for curve_name, values in clip_data.get("float_curves", {}).items():
            if u.AnimationLibrary.does_curve_exist(clip, curve_name, u.RawCurveTrackTypes.RCT_FLOAT):
                u.AnimationLibrary.remove_curve(clip, curve_name, False)
            u.AnimationLibrary.add_curve(clip, curve_name)
            u.AnimationLibrary.add_float_curve_keys(clip, curve_name, times, [float(v) for v in values])

        lib.set_metadata_tag(clip, "PerkinsIndependentCopy", "true")
        lib.set_metadata_tag(clip, "AuthoringSHA256", digest)
        lib.set_metadata_tag(clip, "Role", role)

        if not u.WeaponAnimationAuthoring.finalize_authored_animation(clip):
            raise RuntimeError(f"Failed post-curve finalize on {name}")
        if not lib.save_loaded_asset(clip, False):
            raise RuntimeError(f"Failed to save asset: {asset_path}")

        # Verify readback immediately
        reloaded = u.load_asset(asset_path)
        if not reloaded or reloaded.get_skeleton() != skeleton:
            raise RuntimeError(f"Readback verification failed for {asset_path}")
        play_len = float(reloaded.get_play_length())
        receipt["clips"][role] = {
            "path": reloaded.get_path_name(),
            "frames": n_frames,
            "rate": rate,
            "play_length_sec": round(play_len, 4),
        }
        print(f"PERKINS_UE_ANIM_SAVED role={role} path={reloaded.get_path_name()} len={play_len:.3f}s frames={n_frames}", flush=True)

    receipt["complete"] = True
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PERKINS_UE_ANIMS_COMPLETE receipt={RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    run()
