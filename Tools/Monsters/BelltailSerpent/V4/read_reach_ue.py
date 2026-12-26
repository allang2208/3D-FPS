"""Read the five shipped combat clips without modifying assets or starting play."""
import json
import os
from pathlib import Path

import unreal as ue


def read_tracks():
    root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    data = Path(os.environ.get("FPSGAME_DATA", (root / "Content").resolve().parent))
    out = data / "ArtProduction/BelltailSerpent/Closeout_V4_J_20261226/inputs"
    dest = "/Game/Monsters/BelltailSerpent"
    opts = ue.AnimPoseEvaluationOptions()
    opts.optional_skeletal_mesh = ue.load_asset(dest + "/SK_BelltailSerpent")
    opts.incorporate_root_motion_into_pose = False
    ext = ue.AnimPoseExtensions
    space = ue.AnimPoseSpaces.WORLD
    # V2 LOD0 bind coordinates in UE mesh space. Each tooth is rigid on head.
    points = {
        "left": ("head", (8.1615, 276.5534, 12.1151)),
        "right": ("head", (-8.4043, 276.5604, 12.1246)),
        "upper": ("head", (0, 290.5508, 31.0163)),
        "lower": ("jaw", (0, 278.5232, -11.3716)),
        "pivot": ("head", None),
        "hammer": ("tail_hammer", None),
        "tip": ("tail_hammer_tip", None),
    }
    windows = {
        "FangBite": [(29, 34)], "CoilLunge": [(42, 49), (57, 60)],
        "TailHammerSweep": [(37, 50), (62, 65)],
        "TailSlamDoubleBite": [(79, 82), (105, 113), (145, 153)],
        "SonicShriek": [(34, 77)],
    }
    result = {}
    for clip, ranges in windows.items():
        seq = ue.load_asset(dest + "/Animations/A_Belltail_" + clip)
        frames = result[clip] = {}
        for start, end in ranges:
            for frame in range(start, end + 1):
                pose = ext.get_anim_pose_at_time(seq, frame / 60., opts)
                row = frames[frame] = {}
                for name, (bone, xyz) in points.items():
                    transform = ext.get_bone_pose(pose, bone, space)
                    p = transform.translation
                    if xyz is not None:
                        ref = ext.get_ref_bone_pose(pose, bone, space)
                        p = transform.transform_location(ref.inverse_transform_location(ue.Vector(*xyz)))
                    row[name] = [round(x, 3) for x in (p.y, -p.x, p.z)]
    out.mkdir(parents=True, exist_ok=True)
    (out / "ue_tracks.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("Belltail: read", sum(map(len, result.values())), "frames.", result["FangBite"][33])


read_tracks()
