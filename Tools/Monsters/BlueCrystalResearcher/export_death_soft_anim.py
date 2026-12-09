"""Export ONLY A_CrystalResearcher_Death.fbx (preserving all 7 approved V7 Colab FBX animations!)."""
from __future__ import annotations

import sys
from pathlib import Path

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import author_researcher_anims as ara


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ara.MASTER_BLEND))
    arm_obj = bpy.data.objects["SK_BlueCrystalResearcher_Armature"]
    rest_foot_l = arm_obj.pose.bones["foot_l"].bone.head_local.copy()
    rest_foot_r = arm_obj.pose.bones["foot_r"].bone.head_local.copy()
    out_fbx = ara.build_death(arm_obj, rest_foot_l, rest_foot_r)
    print(f"[DEATH V8] Exported ONLY soft-body death FBX -> {out_fbx} ({out_fbx.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
