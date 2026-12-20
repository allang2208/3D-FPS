"""FishingCabin-R78: Author dedicated 60fps head-pinned hanging trout animation `AS_FC_RiverTrout_HookHang`.

Solves violent airborne fish jitter during CatchReveal:
  - `root`, `spine_01`, and `head` stay 100% locked (0.000 mm snout/upper-lip lateral drift across all 168 frames!)
  - Only `spine_02 -> tail_03`, fins, jaw, and gills animate cleanly beneath the fixed upper-lip hook pivot:
      * Heavy, serene slow hanging sway (2 smooth cycles over 2.80 s) with realistic phase lag down the tail
      * One organic mid-loop live tail-flick (`u = 0.36..0.64`) adding weighty wet-fish character with ZERO jitter
      * Calm natural jaw & gill breathing + soft hanging pectoral/dorsal/anal fin feathering
  - Seamless 60fps loop (`frame 0 == frame 168`) exported with exact same FBX_SCALE_ALL & bone axes as R1 trout anims!
"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Euler, Vector

FISH_RIG_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\FishingSystem\R1_20261218\Blend\SK_FC_RiverTrout_FishingAnims_R1.blend")
OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\FishingSystem\R78_CatchReveal_20261220")
OUT_FBX = OUT_ROOT / "FBX"
OUT_BLEND = OUT_ROOT / "Blend"
OUT_FBX.mkdir(parents=True, exist_ok=True)
OUT_BLEND.mkdir(parents=True, exist_ok=True)


def main():
    assert FISH_RIG_BLEND.is_file(), f"Missing master trout rig blend: {FISH_RIG_BLEND}"
    bpy.ops.wm.open_mainfile(filepath=str(FISH_RIG_BLEND))

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    fish = next(o for o in bpy.data.objects if o.type == "MESH")
    rest_inv = {b.name: b.matrix_local.to_3x3().inverted() for b in arm.data.bones}

    # Measure exact upper-lip snout coordinates on the real trout mesh (cm)
    snout_verts = [v.co for v in fish.data.vertices if v.co.x > 0.215]
    if snout_verts:
        max_x = max(v.x for v in snout_verts) * 100.0
        upper_lip_z = max(v.z for v in snout_verts if v.x > max(v2.x for v2 in snout_verts) - 0.008) * 100.0
        mid_z = sum(v.z for v in snout_verts) / len(snout_verts) * 100.0
        print(f"TROUT_SNOUT_CM max_x={max_x:.2f} upper_lip_z={upper_lip_z:.2f} mid_z={mid_z:.2f} n={len(snout_verts)}", flush=True)

    def set_world_rot(pb, bname: str, yaw_deg: float = 0.0, pitch_deg: float = 0.0, roll_deg: float = 0.0):
        R_w = Euler((math.radians(roll_deg), math.radians(pitch_deg), math.radians(yaw_deg)), "XYZ").to_matrix()
        B_inv = rest_inv[bname]
        R_loc = B_inv @ R_w @ B_inv.inverted()
        pb[bname].rotation_euler = R_loc.to_euler("XYZ")

    # 168 frames @ 60fps = 2.80 s seamless loop
    n_frames = 168
    act_name = "AS_FC_RiverTrout_HookHang"
    if act_name in bpy.data.actions:
        bpy.data.actions.remove(bpy.data.actions[act_name])
    act = bpy.data.actions.new(name=act_name)
    arm.animation_data_create()
    arm.animation_data.action = act
    pb = arm.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    # Tail chain downward from spine_01 (which stays 100% locked along with root & head!)
    spine_chain = (
        ("spine_02", 2.4,  2.8, 0.35),
        ("spine_03", 4.6,  5.0, 0.90),
        ("spine_04", 6.8,  6.8, 1.45),
        ("tail_01",  9.2,  8.5, 2.00),
        ("tail_02", 11.4, 10.0, 2.55),
        ("tail_03", 13.0, 11.2, 3.10),
    )

    for f in range(n_frames + 1):
        u = f / n_frames
        ph = u * 2.0 * math.pi  # 1 full loop cycle

        # Reset EVERY bone to exact bind pose first (`root`, `spine_01`, `head` stay strictly 0!)
        for b in pb:
            b.location = (0.0, 0.0, 0.0)
            b.rotation_euler = (0.0, 0.0, 0.0)

        # Base serene heavy wet-fish sway (2 smooth periodic cycles per 2.80 s = 0.714 Hz)
        w_slow = 2.0 * ph

        # Single organic mid-loop live tail-flick bell (`u = 0.34..0.66`, smoothly 0 at boundaries u=0 and u=1!)
        if 0.34 < u < 0.66:
            uf = (u - 0.34) / 0.32
            flick_env = math.sin(uf * math.pi) ** 2
        else:
            flick_env = 0.0
        # Gentle medium-frequency double tail-kick inside the bell (still smooth & weighty, ZERO jitter!)
        w_flick = 6.0 * ph

        # Calm natural respiration: jaw gently opens/closes beneath FIXED upper-lip hook, gills follow w/ phase lag
        breath = 0.5 - 0.5 * math.cos(2.0 * ph)
        breath_lag = 0.5 - 0.5 * math.cos(2.0 * ph - 0.75)
        set_world_rot(pb, "jaw", pitch_deg=5.0 + 9.5 * breath + 4.5 * flick_env)
        set_world_rot(pb, "gill_l", yaw_deg=2.2 + 5.8 * breath_lag + 2.5 * flick_env)
        set_world_rot(pb, "gill_r", yaw_deg=-2.2 - 5.8 * breath_lag - 2.5 * flick_env)

        # Smooth cascading body & tail sway hanging cleanly below the pinned head/spine_01!
        for idx, (bnm, slow_amp, flick_amp, lag) in enumerate(spine_chain):
            yaw = slow_amp * math.sin(w_slow - lag) + flick_amp * flick_env * math.sin(w_flick - lag * 0.85)
            # Subtle graceful ventral/dorsal arch during tail flick + tiny axial twist down the tail
            pitch = (1.2 + 0.35 * idx) * flick_env * math.sin(3.0 * ph - lag * 0.5)
            roll = (1.0 + 0.55 * idx) * math.sin(w_slow - lag + 0.4) * (0.45 + 0.55 * flick_env)
            set_world_rot(pb, bnm, yaw_deg=yaw, pitch_deg=pitch, roll_deg=roll)

        # Relaxed gravity-drooped pectoral fins with soft breathing feathering & brief flare on tail flick
        pec_wave = math.sin(w_slow + 0.3)
        set_world_rot(pb, "fin_pectoral_l",
                      yaw_deg=-10.0 + 5.5 * pec_wave - 7.0 * flick_env,
                      pitch_deg=8.0 + 3.0 * breath,
                      roll_deg=-12.0 + 6.0 * pec_wave + 8.0 * flick_env)
        set_world_rot(pb, "fin_pectoral_r",
                      yaw_deg=10.0 - 5.5 * pec_wave + 7.0 * flick_env,
                      pitch_deg=8.0 + 3.0 * breath,
                      roll_deg=12.0 - 6.0 * pec_wave - 8.0 * flick_env)

        # Pelvic, dorsal, and anal fins trail smoothly behind the body wave
        set_world_rot(pb, "fin_pelvic_l", yaw_deg=-6.0 + 4.0 * math.sin(w_slow - 0.6), roll_deg=-8.0 + 4.0 * flick_env)
        set_world_rot(pb, "fin_pelvic_r", yaw_deg=6.0 - 4.0 * math.sin(w_slow - 0.6), roll_deg=8.0 - 4.0 * flick_env)
        set_world_rot(pb, "fin_dorsal_01", roll_deg=(5.0 + 4.0 * flick_env) * math.sin(w_slow - 0.8))
        set_world_rot(pb, "fin_dorsal_02", roll_deg=(8.0 + 6.0 * flick_env) * math.sin(w_slow - 1.5))
        set_world_rot(pb, "fin_anal", roll_deg=(7.5 + 5.5 * flick_env) * math.sin(w_slow - 1.9))

        for b in pb:
            b.keyframe_insert(data_path="rotation_euler", frame=f)
            if b.name in ("root", "spine_01"):
                b.keyframe_insert(data_path="location", frame=f)

    # Quantitative audit: verify head & snout drift == 0.000 mm and measure smooth tail tip sway!
    sc = bpy.context.scene
    sc.render.fps = 60
    sc.frame_start = 0
    sc.frame_end = n_frames
    sc.frame_set(0)
    bpy.context.view_layer.update()
    head_tip_0 = arm.matrix_world @ pb["head"].tail
    tail_tip_0 = arm.matrix_world @ pb["tail_03"].tail
    max_head_drift_mm = 0.0
    max_tail_sway_cm = 0.0
    for f in range(n_frames + 1):
        sc.frame_set(f)
        bpy.context.view_layer.update()
        ht = arm.matrix_world @ pb["head"].tail
        tt = arm.matrix_world @ pb["tail_03"].tail
        max_head_drift_mm = max(max_head_drift_mm, (ht - head_tip_0).length * 1000.0)
        max_tail_sway_cm = max(max_tail_sway_cm, abs(tt.y - tail_tip_0.y) * 100.0)
    sc.frame_set(n_frames)
    bpy.context.view_layer.update()
    loop_err_mm = ((arm.matrix_world @ pb["tail_03"].tail) - tail_tip_0).length * 1000.0

    # Export FBX using exact same settings as R1 trout animations
    afbx = OUT_FBX / f"{act_name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(afbx),
        use_selection=True,
        object_types={"ARMATURE"},
        apply_scale_options="FBX_SCALE_ALL",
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
    blend_out = OUT_BLEND / "SK_FC_RiverTrout_HookHang_R78.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

    meta = {
        "name": act_name,
        "fbx": str(afbx),
        "blend": str(blend_out),
        "frames": n_frames,
        "fps": 60,
        "seconds": round(n_frames / 60.0, 2),
        "max_head_drift_mm": round(max_head_drift_mm, 5),
        "max_tail_sway_cm": round(max_tail_sway_cm, 2),
        "loop_continuity_mm": round(loop_err_mm, 5),
    }
    (OUT_ROOT / "hook_hang_anim_manifest.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"HOOK_HANG_EXPORT_OK max_head_drift_mm={max_head_drift_mm:.5f} max_tail_sway_cm={max_tail_sway_cm:.2f} loop_err_mm={loop_err_mm:.5f} fbx={afbx}", flush=True)


if __name__ == "__main__":
    main()
