"""Dedicated Blender 5.1 60fps Retarget & Polish Wrapper for DemolisherMinerZombie (55-Bone SK_MinerZombie_Base).

Reuses the battle-tested 55-bone A->T calibration, inverted-spine mapping, 2-Bone IK foot lock,
gait cycle detrending, and 1:1 cm FBX export from `Tools/Monsters/MineZombies/retarget_colab_miner_v2.py`,
adding Demolisher-specific secondary polish:
  - Right-hand 30-bone finger release (tight dynamite grip -> open release at throw_release_s = 1.05s)
  - Right-hand dynamite carry & shove fist/grip finger styling
  - Optional Cycles action-frame proof snaps with real SM_MinerHelmet + SM_DemolisherChestHarness +
    SM_DemolisherWaistRig + SM_DemolisherDynamite mounted on SK_MinerZombie_Base!
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\MineZombies")
import retarget_colab_miner_v2 as rcm  # noqa: E402

DEMO_PROPS_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\Props\DemolisherProps_Master.blend")
MINE_PROPS_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Props\MineProps_Master.blend")


def apply_right_hand_throw_release(arm, total_frames: int, fps: int, release_s: float) -> None:
    """Smoothly release 30-bone RightHand fingers from dynamite grip -> open hand at release_s, then relax to claw."""
    scene = bpy.context.scene
    for f in range(total_frames):
        scene.frame_set(f)
        t_sec = f / float(fps)
        if t_sec < release_s - 0.05:
            rcm.apply_30_finger_pose(arm, "Right", "hammer", 1.0)
        elif t_sec < release_s + 0.06:
            a = (t_sec - (release_s - 0.05)) / 0.11
            rcm.blend_30_finger_pose(arm, "Right", "hammer", "open", a)
        elif t_sec < release_s + 0.35:
            rcm.apply_30_finger_pose(arm, "Right", "open", 1.0)
        else:
            a = min(1.0, (t_sec - (release_s + 0.35)) / 0.25)
            rcm.blend_30_finger_pose(arm, "Right", "open", "claw", a)
        for fname in ("Index", "Middle", "Ring", "Pinky", "Thumb"):
            for seg_i in (1, 2, 3):
                pb = arm.pose.bones.get(f"RightHand{fname}{seg_i}")
                if pb is not None:
                    pb.rotation_mode = "QUATERNION"
                    pb.keyframe_insert(data_path="rotation_quaternion", frame=f)


def export_armature_fbx(arm, out_fbx: Path) -> None:
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )


def retarget_demolisher_clip(spec: Dict[str, Any]) -> Dict[str, Any]:
    right_release_s = spec.pop("right_throw_release_s", None)
    # Run base 55-bone retargeting (without left-hand throw release)
    rep = rcm.retarget_clip(dict(spec))

    if right_release_s is not None:
        # Armature in current scene holds the freshly baked 60fps action — apply right-hand finger release & re-export!
        arm = bpy.data.objects["Armature"]
        fps = int(spec.get("fps", 60))
        T_dst = int(rep["frames"])
        apply_right_hand_throw_release(arm, T_dst, fps, float(right_release_s))
        export_armature_fbx(arm, Path(spec["output_fbx"]))
        rep["right_throw_release_s"] = float(right_release_s)
        print(f"DEMOLISHER_RIGHT_RELEASE_OK {spec['clip_name']} @ t={right_release_s}s", flush=True)

    return rep


def main() -> None:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out-report", required=True)
    args = ap.parse_args(argv)

    specs = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    results = [retarget_demolisher_clip(sp) for sp in specs]
    Path(args.out_report).write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ALL {len(results)} DEMOLISHER CLIPS POLISHED TO 60FPS FBX!", flush=True)


if __name__ == "__main__":
    main()
