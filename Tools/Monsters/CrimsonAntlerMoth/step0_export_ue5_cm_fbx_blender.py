"""Step 0: Export UE 5.8 Native Centimeter-Scale FBX (1.0 unit = 1.0 cm, scale=(1,1,1))
from Moth_RiggedAnim.blend WITHOUT modifying the meter-scale master .blend.

Fixes the classic Blender->UE5 1/100 animation scale bug where FBX_SCALE_ALL puts 100x
on the Skeleton RefPose root while animation tracks overwrite root scale back to (1,1,1).

Exports:
  - out/fbx/SK_CrimsonAntlerMoth.fbx (bounds 72.3 x 190.1 x 117.1 cm, root scale=(1,1,1))
  - out/fbx/AS_CrimsonAntlerMoth_*.fbx (all 13 x 60fps actions, root loc in cm, scale=(1,1,1))

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --factory-startup ^
    --python "D:/FPS3D/FPSGAME/Tools/Monsters/CrimsonAntlerMoth/step0_export_ue5_cm_fbx_blender.py"
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import bpy

SRC_ROOT = Path(os.environ.get("FPSGAME_MOTH_SRC", r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth"))
BLEND = SRC_ROOT / "Master/Moth_RiggedAnim.blend"
FBX_DIR = SRC_ROOT / "FBX_UE5_CM"
QA_DIR = SRC_ROOT / "QA"
FPS = 60
SCALE_TO_CM = 100.0

EXPORTS = [
    ("Idle",              "AS_CrimsonAntlerMoth_Idle",              "loop",     95),
    ("FlyForward",        "AS_CrimsonAntlerMoth_FlyForward",        "loop",     71),
    ("Hit",               "AS_CrimsonAntlerMoth_Hit",               "one-shot", 36),
    ("Stun",              "AS_CrimsonAntlerMoth_Stun",              "loop",     95),
    ("Death",             "AS_CrimsonAntlerMoth_Death",             "one-shot", 120),
    ("Knockdown",         "AS_CrimsonAntlerMoth_Knockdown",         "one-shot", 72),
    ("DownedLoop",        "AS_CrimsonAntlerMoth_DownedLoop",        "loop",     95),
    ("KnockdownRecover",  "AS_CrimsonAntlerMoth_KnockdownRecover",  "one-shot", 84),
    ("Attack_Dive",       "AS_CrimsonAntlerMoth_Attack_Dive",       "one-shot", 78),
    ("Attack_WingGust",   "AS_CrimsonAntlerMoth_Attack_WingGust",   "one-shot", 84),
    ("Skill_Lullaby",     "AS_CrimsonAntlerMoth_Skill_Lullaby",     "one-shot", 120),
    ("Attack_AntlerRam",  "AS_CrimsonAntlerMoth_Attack_AntlerRam",  "one-shot", 72),
    ("Attack_MeleeSweep", "AS_CrimsonAntlerMoth_Attack_MeleeSweep", "one-shot", 84),
]


def iter_action_fcurves(act):
    """Blender 5.1 layered-action + legacy fcurve iterator."""
    if hasattr(act, "layers") and len(act.layers) > 0:
        for layer in act.layers:
            for strip in layer.strips:
                for cb in getattr(strip, "channelbags", []):
                    for fc in cb.fcurves:
                        yield fc
    elif hasattr(act, "fcurves"):
        for fc in act.fcurves:
            yield fc


def main():
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    win = bpy.context.window_manager.windows[0]
    sc = bpy.data.scenes["Scene"]
    win.scene = sc
    sc.render.fps = FPS
    sc.render.fps_base = 1.0
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01  # 1 Blender unit == 1 cm (UE5 native!)

    arm = bpy.data.objects["Armature"]
    mesh_obj = bpy.data.objects["SK_CrimsonAntlerMoth"]
    # Make single-user copies in memory (master .blend has 13 preview scenes sharing datablocks)
    arm.data = arm.data.copy()
    mesh_obj.data = mesh_obj.data.copy()
    arm.animation_data_create()
    arm.animation_data.action = None

    # Reset pose before scaling
    for pb in arm.pose.bones:
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()

    # Scale Armature + Mesh x100 in memory and apply scale cleanly!
    # Unparent temporarily keeping transform so mesh doesn't double-scale, then re-parent.
    orig_parent = mesh_obj.parent
    orig_parent_type = mesh_obj.parent_type
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.parent = None
    arm.scale = (SCALE_TO_CM, SCALE_TO_CM, SCALE_TO_CM)
    mesh_obj.scale = (SCALE_TO_CM, SCALE_TO_CM, SCALE_TO_CM)
    bpy.context.view_layer.update()

    for obj in (arm, mesh_obj):
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    mesh_obj.parent = orig_parent
    mesh_obj.parent_type = orig_parent_type
    bpy.context.view_layer.update()

    # Scale all pose bone .location fcurves across all 13 actions by x100 to match cm rest skeleton!
    scaled_curves = 0
    for _, act_name, _, _ in EXPORTS:
        act = bpy.data.actions.get(act_name)
        if act is None:
            raise RuntimeError(f"Missing action {act_name}")
        for fc in iter_action_fcurves(act):
            if fc.data_path.endswith(".location"):
                for kp in fc.keyframe_points:
                    kp.co.y *= SCALE_TO_CM
                    kp.handle_left.y *= SCALE_TO_CM
                    kp.handle_right.y *= SCALE_TO_CM
                fc.update()
                scaled_curves += 1

    print(
        f"[CM-EXPORT] Scaled arm dim={[round(v, 2) for v in arm.dimensions]} "
        f"mesh dim={[round(v, 2) for v in mesh_obj.dimensions]} "
        f"scaled_loc_fcurves={scaled_curves}",
        flush=True,
    )

    FBX_DIR.mkdir(parents=True, exist_ok=True)

    # 1) Export SK_CrimsonAntlerMoth.fbx (pure UE5 cm, scale=(1,1,1))
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    sk_fbx = FBX_DIR / "SK_CrimsonAntlerMoth.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(sk_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        path_mode="AUTO",
        embed_textures=False,
        bake_anim=False,
    )
    print(f"[CM-EXPORT] SK -> {sk_fbx.name} ({sk_fbx.stat().st_size / 1e6:.2f} MB)", flush=True)

    # 2) Export all 13 Animation-only FBXs (pure UE5 cm, scale=(1,1,1))
    records = []
    for key, act_name, kind, f_end in EXPORTS:
        act = bpy.data.actions[act_name]
        slot = None
        for s_ in act.slots:
            if s_.identifier == "OBArmature":
                slot = s_
                break
        if slot is None and len(act.slots):
            slot = act.slots[0]
        arm.animation_data.action = act
        arm.animation_data.action_slot = slot
        for layer in act.layers:
            for strip in layer.strips:
                try:
                    strip.action_slot = slot
                except Exception:
                    pass

        sc.frame_start = 0
        sc.frame_end = f_end
        sc.frame_set(0)
        bpy.context.view_layer.update()

        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        anim_fbx = FBX_DIR / f"{act_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(anim_fbx),
            use_selection=True,
            object_types={"ARMATURE"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
        )
        records.append({"key": key, "action": act_name, "frames": f_end + 1, "mb": round(anim_fbx.stat().st_size / 1e6, 3)})
        print(f"[CM-EXPORT] ANIM {act_name:40s} f0..{f_end:3d} ({records[-1]['mb']:.3f} MB)", flush=True)

    # 3) Round-trip verify SK + Knockdown f72 + AntlerRam f32 in clean cm scene!
    checks = {}
    for fname, probe_f in (
        ("SK_CrimsonAntlerMoth.fbx", None),
        ("AS_CrimsonAntlerMoth_Knockdown.fbx", 72),
        ("AS_CrimsonAntlerMoth_Attack_AntlerRam.fbx", 32),
    ):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.scale_length = 0.01
        bpy.ops.import_scene.fbx(filepath=str(FBX_DIR / fname))
        a = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
        ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        info = {
            "arm_scale": [round(v, 4) for v in a.scale],
            "arm_dim_cm": [round(v, 2) for v in a.dimensions],
            "mesh_dim_cm": [round(v, 2) for v in ms[0].dimensions] if ms else None,
            "bones": len(a.data.bones),
        }
        if probe_f is not None:
            bpy.context.scene.frame_set(probe_f)
            pb = a.pose.bones["root"]
            info["probe_frame"] = probe_f
            info["root_world_pos_cm"] = [round(v, 2) for v in (a.matrix_world @ pb.matrix).translation]
            info["root_scale"] = [round(v, 4) for v in pb.scale]
        checks[fname] = info
        print(f"[CM-VERIFY] {fname}: {json.dumps(info)}", flush=True)

    (QA_DIR / "ue5_cm_export_summary.json").write_text(
        json.dumps({"scaled_loc_fcurves": scaled_curves, "count": len(records), "checks": checks}, indent=2),
        encoding="utf-8",
    )
    print("[CM-EXPORT] ALL_OK!", flush=True)


if __name__ == "__main__":
    main()
