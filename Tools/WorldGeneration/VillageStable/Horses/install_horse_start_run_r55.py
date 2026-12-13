"""Install HorseStartRunR55 (A_Warhorse_RunStart + refined A_Warhorse_Canter) into UE5 with hoofstep notifies."""
import gzip
import json
import os
import sys
from pathlib import Path

import unreal as ue

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_hoofsteps import AUDIO, GAITS, HORSES, LIB, bind_contacts, save


def write_motion_to_clip(clip, mesh, motion):
    pose = mesh.skeleton.get_reference_pose()
    api = ue.AnimPoseExtensions
    model = clip.get_editor_property("data_model_interface")
    data = motion["bones"]
    skeleton_bones = {str(name) for name in api.get_bone_names(pose)}
    if not data.keys() <= skeleton_bones:
        raise RuntimeError(f"{clip.get_name()} source and resident horse bones differ")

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
    controller.open_bracket(f"Install {motion['source']} into {clip.get_name()}", False)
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
        raise RuntimeError(f"Duration mismatch on {clip.get_name()}: got {clip.get_play_length()}, expected {expected}")

    clip.set_editor_property("rate_scale", float(motion["rate_scale"]))
    return expected


def main():
    batch = Path(
        os.environ.get(
            "HORSE_START_RUN_R55_DIR",
            r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseStartRunR55-20261209",
        )
    )
    mesh = ue.load_asset(HORSES + "/SK_StableWarhorse")
    waves = [ue.load_asset(AUDIO + f"/SW_Hoof_Canter_{i:02}") for i in range(1, 5)]
    if not mesh or not all(waves):
        raise RuntimeError("Missing SK_StableWarhorse or SW_Hoof_Canter_01..04")

    # 1. Install refined A_Warhorse_Canter (R55)
    canter_pkg = HORSES + "/Animations/A_Warhorse_Canter"
    canter_clip = ue.load_asset(canter_pkg)
    if not isinstance(canter_clip, ue.AnimSequence) or canter_clip.get_editor_property("skeleton") != mesh.skeleton:
        raise RuntimeError("Missing Warhorse A_Warhorse_Canter or skeleton mismatch")
    with gzip.open(batch / "coastal_gallop_r55.json.gz", "rt", encoding="utf-8") as f:
        canter_motion = json.load(f)
    canter_len = write_motion_to_clip(canter_clip, mesh, canter_motion)
    period, _, contacts = GAITS["Canter"]
    bind_contacts(canter_clip, waves, period, contacts, canter_motion["contacts"], None)
    LIB.set_metadata_tag(canter_clip, "StableHoofPhases", json.dumps(canter_motion["contacts"]))
    LIB.set_metadata_tag(canter_clip, "StableCanterFit", canter_motion["source"])
    LIB.set_metadata_tag(canter_clip, "StableHorseMotion", canter_motion["source"])
    save(canter_clip)

    # 2. Create or update A_Warhorse_RunStart (R55)
    rs_pkg = HORSES + "/Animations/A_Warhorse_RunStart"
    if not LIB.does_asset_exist(rs_pkg):
        if not LIB.duplicate_asset(canter_pkg, rs_pkg):
            raise RuntimeError("Failed to duplicate A_Warhorse_Canter -> A_Warhorse_RunStart")
    rs_clip = ue.load_asset(rs_pkg)
    if not isinstance(rs_clip, ue.AnimSequence) or rs_clip.get_editor_property("skeleton") != mesh.skeleton:
        raise RuntimeError("Missing Warhorse A_Warhorse_RunStart or skeleton mismatch")
    with gzip.open(batch / "run_start_r55.json.gz", "rt", encoding="utf-8") as f:
        rs_motion = json.load(f)
    rs_len = write_motion_to_clip(rs_clip, mesh, rs_motion)
    rs_contacts = [
        (0, "toe_R", 0.85, False),
        (0, "toe_L", 0.95, False),
        (0, "finger_R", 0.92, False),
        (0, "finger_L", 1.00, False),
    ]
    bind_contacts(rs_clip, waves, float(rs_motion["frames"]), rs_contacts, rs_motion["contacts"], None)
    LIB.set_metadata_tag(rs_clip, "StableHoofPhases", json.dumps(rs_motion["contacts"]))
    LIB.set_metadata_tag(rs_clip, "StableRunStartFit", rs_motion["source"])
    LIB.set_metadata_tag(rs_clip, "StableHorseMotion", rs_motion["source"])
    LIB.set_metadata_tag(rs_clip, "StableRunStartHandoffPhase", str(rs_motion["handoff_canter_phase"]))
    save(rs_clip)

    receipt = dict(
        Canter=dict(
            package=canter_pkg,
            motion=canter_motion["source"],
            frames=canter_motion["frames"],
            rate=canter_motion["rate"],
            raw_period_s=round(canter_len, 4),
            rate_scale=round(float(canter_motion["rate_scale"]), 4),
            stride_m=round(float(canter_motion["stride_m"]), 3),
            contact_phases=canter_motion["contacts"],
        ),
        RunStart=dict(
            package=rs_pkg,
            motion=rs_motion["source"],
            frames=rs_motion["frames"],
            rate=rs_motion["rate"],
            duration_s=round(rs_len, 4),
            rate_scale=round(float(rs_motion["rate_scale"]), 4),
            handoff_canter_phase=rs_motion["handoff_canter_phase"],
            seam_max_deg=rs_motion["seam_max_deg"],
            contact_phases=rs_motion["contacts"],
        ),
    )
    (batch / "ue_install_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    ue.log("HORSE_START_RUN_R55_INSTALLED " + json.dumps(receipt))


if __name__ == "__main__":
    main()
