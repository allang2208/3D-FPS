"""FishingCabin-R80: Extract exact approved 1P weapon right-hand grips (`Kukri`, `RuneSword`, `AKM_MW19`)
directly from UE 5.8 AnimSequences + render side-by-side D3D12 visual comparison holding `SK_FC_BambooFishingRod`!
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

WORK_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingSystem/R80_ApprovedDonorGrip_20261220")
REV_DIR = Path("F:/FPSGAMEData/ArtReviews/HillsForestPath/FishingCabin-R80")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

CLIPS = {
    "kukri": "/Game/Weapons/Kukri20261020/Animations/A_Kukri_Idle",
    "runesword": "/Game/Weapons/AzureRunesword20260913/A_RuneSword_Idle",
    "akm_mw19": "/Game/Weapons/AKM_MW19_R1/AKM/Animations/A_AKM_MW19_idle",
}

RIGHT_BONES = [
    "clavicle_r", "upperarm_r", "lowerarm_r", "lowerarm_twist_01_r", "lowerarm_twist_02_r", "hand_r",
    "pinky_metacarpal_r", "pinky_01_r", "pinky_02_r", "pinky_03_r",
    "ring_metacarpal_r", "ring_01_r", "ring_02_r", "ring_03_r",
    "middle_metacarpal_r", "middle_01_r", "middle_02_r", "middle_03_r",
    "index_metacarpal_r", "index_01_r", "index_02_r", "index_03_r",
    "thumb_01_r", "thumb_02_r", "thumb_03_r",
]


def xf_to_dict(t):
    q = t.rotation
    p = t.translation
    s = t.scale3d
    return {
        "q": [float(q.x), float(q.y), float(q.z), float(q.w)],
        "p": [float(p.x), float(p.y), float(p.z)],
        "s": [float(s.x), float(s.y), float(s.z)],
    }


def run_ue():
    import unreal as u

    WORK_DIR.mkdir(parents=True, exist_ok=True)
    REV_DIR.mkdir(parents=True, exist_ok=True)

    out = {}
    for key, path in CLIPS.items():
        seq = u.load_asset(path)
        if not seq:
            u.log(f"[R80] MISSING clip {key}: {path}")
            continue
        skel = seq.get_skeleton()
        eval_opts = u.AnimPoseEvaluationOptions()
        eval_opts.set_editor_property("evaluation_type", u.AnimDataEvalType.RAW)
        pose = u.AnimPoseExtensions.get_anim_pose_at_time(seq, 0.0, eval_opts)
        all_names = [str(n) for n in u.AnimPoseExtensions.get_bone_names(pose)]
        local_map, world_map, ref_local_map = {}, {}, {}
        for bn in RIGHT_BONES + ["WPN_root", "Blade_Base", "Blade_Tip", "weapon", "tag_weapon", "tag_torso", "hand_l"]:
            if bn in all_names:
                local_map[bn] = xf_to_dict(u.AnimPoseExtensions.get_bone_pose(pose, bn, u.AnimPoseSpaces.LOCAL))
                world_map[bn] = xf_to_dict(u.AnimPoseExtensions.get_bone_pose(pose, bn, u.AnimPoseSpaces.WORLD))
                ref_local_map[bn] = xf_to_dict(u.AnimPoseExtensions.get_ref_bone_pose(pose, bn, u.AnimPoseSpaces.LOCAL))
        out[key] = {
            "clip": path,
            "skeleton": skel.get_path_name() if skel else "",
            "bone_count": len(all_names),
            "sample_bones": [n for n in all_names if any(k in n.lower() for k in ("wpn", "blade", "weapon", "hand_r", "thumb"))][:20],
            "local": local_map,
            "world": world_map,
            "ref_local": ref_local_map,
        }
        u.log(f"[R80] Extracted {key}: skel={out[key]['skeleton']} | matched={len(local_map)} | wpn_bones={[n for n in local_map if n in ('WPN_root','Blade_Base','Blade_Tip','weapon')]}")

    # Also inspect Kukri & RuneSword static meshes to confirm exact weapon blade axis in WPN_root!
    for mkey, mpath in [
        ("sm_kukri", "/Game/Weapons/Kukri20261020/Meshes/SM_Kukri"),
        ("sm_hatchet", "/Game/Weapons/Kukri20261020/Meshes/SM_TacticalHatchet"),
    ]:
        sm = u.load_asset(mpath)
        if sm:
            bb = sm.get_bounding_box()
            out[mkey] = {"min": [bb.min.x, bb.min.y, bb.min.z], "max": [bb.max.x, bb.max.y, bb.max.z]}
            u.log(f"[R80] Mesh {mkey}: min={out[mkey]['min']} max={out[mkey]['max']}")

    out_path = WORK_DIR / "approved_donors_r80.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    u.log(f"[R80-EXTRACTED] Saved {out_path}")


if __name__ == "__main__":
    run_ue()
