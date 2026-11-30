"""Install HorseJumpR54 Bascule A_Warhorse_HurdleJump into UE5 with takeoff & landing hoofstep notifies."""
import gzip
import json
import os
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_hoofsteps import AUDIO, HORSES, LIB, bind_contacts, save


def main():
    batch = Path(os.environ.get(
        "HORSE_JUMP_R54_DIR",
        r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseJumpR54-20261128"
    ))
    data_path = batch / "bascule_jump_r54.json.gz"
    with gzip.open(data_path, "rt", encoding="utf-8") as stream:
        motion = json.load(stream)

    package = HORSES + "/Animations/A_Warhorse_HurdleJump"
    clip = ue.load_asset(package)
    mesh = ue.load_asset(HORSES + "/SK_StableWarhorse")
    if not isinstance(clip, ue.AnimSequence) or clip.get_editor_property("skeleton") != mesh.skeleton:
        raise RuntimeError("Missing Warhorse A_Warhorse_HurdleJump or skeleton")

    pose = mesh.skeleton.get_reference_pose()
    api = ue.AnimPoseExtensions
    model = clip.get_editor_property("data_model_interface")
    data = motion["bones"]
    skeleton_bones = {str(name) for name in api.get_bone_names(pose)}
    if not data.keys() <= skeleton_bones:
        raise RuntimeError("A_Warhorse_HurdleJump source and resident horse bones differ")

    world = {b: api.get_bone_pose(pose, b, ue.AnimPoseSpaces.WORLD) for b in data}
    keys = {}
    for name, values in data.items():
        rest = api.get_bone_pose(pose, name, ue.AnimPoseSpaces.LOCAL)
        parent = world.get(values["parent"])
        basis = parent.rotation if parent is not None else ue.Quat(0, 0, 0, 1)
        undo = basis.inversed()
        right = basis * rest.rotation
        turns = [undo * ue.Quat(*q) * right for q in values["rotation"]]
        positions = [rest.translation] * len(turns)
        if "translation_cm" in values:
            positions = [
                rest.translation + basis.unrotate_vector(ue.Vector(*p)) / parent.scale3d
                for p in values["translation_cm"]
            ]
        keys[name] = (positions, turns, [rest.scale3d] * len(turns))

    controller = clip.get_editor_property("controller")
    controller.open_bracket(f"Install {motion['source']} into A_Warhorse_HurdleJump", False)
    try:
        controller.set_frame_rate(ue.FrameRate(numerator=int(motion["rate"]), denominator=1), False)
        controller.set_number_of_frames(ue.FrameNumber(value=int(motion["frames"])), False)
        for name, (positions, rotations, scales) in keys.items():
            if not model.is_valid_bone_track_name(name) and not controller.add_bone_curve(name, False):
                raise RuntimeError("Failed to create track " + name)
            if not controller.set_bone_track_keys(name, positions, rotations, scales, False):
                raise RuntimeError("Failed to write track " + name)
    finally:
        controller.close_bracket(False)

    expected = float(motion["frames"]) / float(motion["rate"])
    if abs(clip.get_play_length() - expected) > 0.0005:
        raise RuntimeError(f"Duration mismatch on A_Warhorse_HurdleJump: got {clip.get_play_length()}, expected {expected}")

    clip.set_editor_property("rate_scale", float(motion["rate_scale"]))

    # Bind staggered takeoff hind push-off (f7.6, f8.3) + staggered forehoof & hindhoof landing contacts (f29.4, f30.8, f31.6, f32.8)
    waves = [ue.load_asset(AUDIO + f"/SW_Hoof_Canter_{i:02}") for i in range(1, 5)]
    if all(waves):
        bind_contacts(
            clip,
            waves,
            float(motion["frames"]),
            [
                (7.5,  "toe_R",    0.92, False),
                (8.2,  "toe_L",    1.00, False),
                (29.6, "finger_R", 1.05, False),
                (31.0, "finger_L", 1.12, False),
                (32.0, "toe_R",    0.88, False),
                (33.2, "toe_L",    0.94, False),
            ],
            None,
            None,
        )

    LIB.set_metadata_tag(clip, "StableJumpFit", motion["source"])
    LIB.set_metadata_tag(clip, "StableHorseMotion", motion["source"])
    save(clip)

    receipt = dict(
        package=package,
        motion=motion["source"],
        frames=motion["frames"],
        rate=motion["rate"],
        duration_s=round(expected, 4),
        push_frame=motion["push_frame"],
        apex_frame=motion["apex_frame"],
        contact_frame=motion["contact_frame"],
        dynamic_end_frame=motion["dynamic_end_frame"],
        notifies_bound=6,
    )
    (batch / "ue_jump_install_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    ue.log("HORSE_JUMP_R54_INSTALLED " + json.dumps(receipt))


if __name__ == "__main__":
    main()
