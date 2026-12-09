"""Blender 5.1 60fps Underground Climb-Out Animation (`A_OreSpider_Emerge`) for `ABlueCrystalOreSpider`.

Built directly on top of the approved V12.2 Spider Leg IK system (`SpiderAnimator` in `author_ore_spider_anims.py`):
  - Exact 1-DOF zero-twist knee/elbow hinge IK (`KneeTwist ~ 0.04 deg`)
  - Strictly level zero-roll grounded soles & front palms (`SoleRoll = 0.00 deg`, `MinSoleZ = 0.00 cm`)
  - Carapace BVH anti-clipping pushout on ThrowArm_L/R
  - Seamless final frame handoff (`IDLE_DROP_Z = -14.5 cm`, all 8 feet at rest stance Z=0) directly into `A_OreSpider_Idle` / `Walk`!

Choreography (141 frames = 2.35s @ 60fps, synced 1:1 with `AForemanSummonSmokeVFX` coal-smoke fissure):
  0.00-0.30s (f0-18)  : Deep subterranean tremor hidden inside coal-smoke pit (Body Z = -146 cm, 8 legs tucked)
  0.30-0.95s (f18-57) : Front miner arms (Leg_L1 -> Leg_R1) claw violently onto Z=0 pit rim, followed by L2/R2 hooking flanks
                        as heavy crystal carapace heaves upward (-146 -> -64 cm) with alternating hauling roll!
  0.95-1.68s (f57-101): Alternating tetrapod rear legs (L3 -> R3 -> L4 -> R4) pump high inverted-V spider knees out of the pit
                        and stomp firmly onto Z=0, hoisting carapace clear (-64 -> -8 cm overshoot -> -14.5 cm settle)!
  1.68-2.35s (f101-141): Heavy dust shake-off shudder, predatory ThrowArm threat flare, smooth settle into exact Idle frame 0!

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python-exit-code 1 ^
      --python D:/FPS3D/FPSGAME/Tools/Monsters/BlueCrystalOreSpider/author_ore_spider_emerge.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

_SPIDER_DIR = str(Path(__file__).resolve().parent)
if _SPIDER_DIR not in sys.path:
    sys.path.insert(0, _SPIDER_DIR)

from author_ore_spider_anims import (
    FPS,
    LEGS,
    MASTER_BLEND,
    OUT_ANIM_DIR,
    SpiderAnimator,
    clamp,
    damped_ring,
    ease_in_out_cubic,
    ease_out_back,
    ease_out_cubic,
    ease_out_expo,
    smoothstep,
)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    mesh_obj = next((o for o in bpy.data.objects if o.type == "MESH" and "BlueCrystalOreSpider" in o.name), None)
    an = SpiderAnimator(arm, mesh_obj)

    TOTAL_FRAMES = 141  # 2.35 s @ 60fps
    IDLE_DROP_Z = -14.5
    rest_hand_l = an.rest_head["ThrowArm_L_Hand"].copy()
    rest_hand_r = an.rest_head["ThrowArm_R_Hand"].copy()

    # Staggered tetrapod emergence schedule: (leg_name, emerge_start_u, plant_u, reach_fwd_y, rim_lift_z)
    EMERGE_LEG_PLAN = [
        ("Leg_L1", 0.14, 0.30,  -8.0, 18.0),  # Front left miner arm claws out FIRST!
        ("Leg_R1", 0.20, 0.36,  -8.0, 18.0),  # Front right miner arm grabs rim!
        ("Leg_L2", 0.28, 0.45,  -5.0, 20.0),  # Mid-front left hooks flank!
        ("Leg_R2", 0.34, 0.51,  -5.0, 20.0),  # Mid-front right hooks flank!
        ("Leg_L3", 0.43, 0.60,  -2.0, 22.0),  # Mid-rear left high-arch spider knee!
        ("Leg_R3", 0.49, 0.66,  -2.0, 22.0),  # Mid-rear right high-arch spider knee!
        ("Leg_L4", 0.56, 0.72,   2.0, 20.0),  # Rear left heaves boulder clear!
        ("Leg_R4", 0.62, 0.77,   2.0, 20.0),  # Rear right plants last!
    ]

    def anim_emerge(f: int, t: float, u: float):
        # 1. Body_Core vertical climb from submerged smoke pit (-102 cm -> -48 cm -> -8 cm overshoot -> -14.5 cm Idle)
        #    Synchronized closely with front/rear leg plants so ALL 8 legs stay strictly inside 0.55..0.95 IK stretch!
        if u < 0.14:
            shudder = math.sin(u * math.tau * 20.0) * 1.8
            z_off = -102.0 + 18.0 * smoothstep(0.0, 0.14, u) + shudder
            y_off = 10.0
            pitch = 14.0
            roll = math.sin(u * math.tau * 16.0) * 2.5
            yaw = 0.0
        elif u < 0.48:
            p = (u - 0.14) / 0.34
            ep = ease_in_out_cubic(p)
            haul_roll = math.sin(p * math.tau * 2.0) * 7.5 * (1.0 - 0.3 * p)
            z_off = -84.0 + 48.0 * ep + abs(math.sin(p * math.tau * 2.0)) * 3.5
            y_off = 10.0 - 7.0 * ep
            pitch = 14.0 + 9.0 * math.sin(p * math.pi) - 5.0 * ep
            roll = haul_roll
            yaw = math.sin(p * math.tau * 2.0 + 0.4) * 5.5
        elif u < 0.80:
            p = (u - 0.48) / 0.32
            ep = ease_out_cubic(p)
            overshoot = 5.5 * math.sin(clamp((p - 0.55) / 0.45) * math.pi)
            z_off = -36.0 + (IDLE_DROP_Z + 36.0) * ep + overshoot
            y_off = 3.0 - 3.0 * ep
            pitch = 9.0 * (1.0 - ep) - 5.0 * math.sin(p * math.pi) + 2.8 * ep
            roll = math.sin(p * math.tau * 1.5) * 4.5 * (1.0 - ep)
            yaw = math.sin(p * math.tau * 1.5) * 4.0 * (1.0 - ep)
        else:
            p = (u - 0.80) / 0.20
            settle = smoothstep(0.0, 1.0, p)
            ring = damped_ring(p * 0.52, decay=5.5, freq_hz=7.5) * (1.0 - settle)
            z_off = IDLE_DROP_Z - 3.2 * math.sin(clamp(p / 0.35) * math.pi) * (1.0 - settle) + 1.2 * ring
            y_off = 0.0
            pitch = 2.8 - 3.5 * math.sin(clamp(p / 0.55) * math.pi) * (1.0 - settle)
            roll = 6.5 * ring
            yaw = 4.5 * ring

        end_blend = smoothstep(0.90, 1.0, u)
        z_final = z_off * (1.0 - end_blend) + IDLE_DROP_Z * end_blend
        y_final = y_off * (1.0 - end_blend)
        pitch_f = pitch * (1.0 - end_blend) + 2.8 * end_blend
        roll_f  = roll  * (1.0 - end_blend)
        yaw_f   = yaw   * (1.0 - end_blend)

        body_w = an.set_body_core(Vector((0.0, y_final, z_final)), (pitch_f, roll_f, yaw_f))

        # 2. All 8 Spider Legs driven via V12.2 Zero-Twist Exact-Floor IK (strictly <= 0.94 stretch!)
        for lname, t_start, t_plant, reach_y, lift_z in EMERGE_LEG_PLAN:
            rest_f = an.rest_head[f"{lname}_Foot"].copy()
            rad_xy = an.leg_rad_xy[lname]
            rest_floor_z = an.exact_foot_z_for_pitch(lname, 0.0, 0.0)
            b_hip = f"{lname}_Hip"
            hip_w = (body_w @ an.rest_rel[b_hip]).translation
            max_leg_len = (an.rest_len[b_hip] + an.rest_len[f"{lname}_Knee"]) * 0.92

            # Tucked underground position relative to current hip (guarantees natural bent knee even deep in pit!)
            tucked = Vector((
                rest_f.x * 0.72,
                rest_f.y * 0.76 + y_final,
                hip_w.z - 22.0,
            ))

            if u < t_start:
                an.solve_leg_ik(lname, body_w, tucked, keep_foot_level=False, foot_pitch_deg=-16.0)
            elif u < t_plant:
                sw = (u - t_start) / max(1e-4, t_plant - t_start)
                sw_e = ease_in_out_cubic(sw)
                arc = math.sin(sw * math.pi)
                # Rim grab pulls slightly inward while body is still rising so knee stays generously bent!
                in_k = clamp((-z_final - 15.0) / 85.0)
                target_rim = Vector((
                    rest_f.x * (1.0 - 0.18 * in_k),
                    rest_f.y * (1.0 - 0.10 * in_k) + reach_y * (1.0 - 0.35 * sw_e),
                    rest_floor_z,
                ))
                pos = tucked.lerp(target_rim, sw_e)
                pos.z += lift_z * (arc ** 0.85)
                # Clamp reach strictly inside 0.92x limb length so ZERO straight-stick hyper-extension occurs!
                to_p = pos - hip_w
                if to_p.length > max_leg_len:
                    pos = hip_w + to_p.normalized() * max_leg_len
                keep_lvl = sw > 0.68
                fpitch = -14.0 * (1.0 - sw_e) + 8.0 * arc
                pole_ex = Vector((rad_xy.x * 0.14, rad_xy.y * 0.14, 0.60 * arc + 0.25))
                an.solve_leg_ik(lname, body_w, pos, keep_foot_level=keep_lvl, foot_pitch_deg=fpitch, pole_extra=pole_ex)
            else:
                post = clamp((u - t_plant) / 0.20)
                # Smoothly walk foot outward from initial close rim grab to exact Idle rest stance as body finishes rising!
                re_step = smoothstep(0.66, 0.88, u)
                step_arc = math.sin(clamp((u - 0.66) / 0.22) * math.pi) if (0.66 < u < 0.88) else 0.0
                in_k = clamp((-z_final - 15.0) / 85.0)
                rim_pos = Vector((rest_f.x * (1.0 - 0.16 * in_k), rest_f.y * (1.0 - 0.08 * in_k) + reach_y * 0.65, rest_floor_z))
                pos = rim_pos.lerp(Vector((rest_f.x, rest_f.y, rest_floor_z)), re_step)
                pos.z = an.exact_foot_z_for_pitch(lname, 0.0, step_arc * 9.0)
                slap_pitch = 6.0 * (1.0 - smoothstep(0.0, 0.18, post))
                if step_arc <= 0.01:
                    pos.z = an.exact_foot_z_for_pitch(lname, slap_pitch, 0.0)
                to_p = pos - hip_w
                if to_p.length > max_leg_len:
                    # Slide horizontally inward along floor rather than lifting off Z=0!
                    dz = pos.z - hip_w.z
                    horiz_max = math.sqrt(max(16.0, max_leg_len * max_leg_len - dz * dz))
                    hvec = Vector((pos.x - hip_w.x, pos.y - hip_w.y, 0.0))
                    if hvec.length > horiz_max:
                        hvec = hvec.normalized() * horiz_max
                        pos.x = hip_w.x + hvec.x
                        pos.y = hip_w.y + hvec.y
                pole_ex = Vector((rad_xy.x * 0.12, rad_xy.y * 0.12, 0.32))
                an.solve_leg_ik(lname, body_w, pos, keep_foot_level=True, foot_pitch_deg=slap_pitch, pole_extra=pole_ex)

        # 3. Overhand ThrowArms: emerge folded beside carapace -> flare wide in threat roar -> settle to Idle!
        threat = smoothstep(0.68, 0.82, u) * (1.0 - smoothstep(0.86, 0.98, u))
        emerge_arm = smoothstep(0.24, 0.62, u)
        # Keep hand targets cleanly outside carapace BVH
        l_tgt = rest_hand_l + Vector((
            (6.5 + 16.0 * threat) * emerge_arm + 4.0 * (1.0 - emerge_arm),
            -5.0 * emerge_arm - 10.0 * threat,
            z_final * (1.0 - emerge_arm) + 8.0 * emerge_arm + 22.0 * threat,
        ))
        r_tgt = rest_hand_r + Vector((
            (-6.5 - 16.0 * threat) * emerge_arm - 4.0 * (1.0 - emerge_arm),
            -4.5 * emerge_arm - 10.0 * threat,
            z_final * (1.0 - emerge_arm) + 6.5 * emerge_arm + 22.0 * threat,
        ))
        an.solve_throw_arm_ik("ThrowArm_L", body_w, l_tgt, (-16.0 - 22.0 * threat, 14.0 * threat, 14.0 + 18.0 * threat))
        an.solve_throw_arm_ik("ThrowArm_R", body_w, r_tgt, (-18.0 - 22.0 * threat, -14.0 * threat, -14.0 - 18.0 * threat))

        an.set_clutch_arms_twitch(u, amp=1.35 * (1.0 - 0.5 * end_blend), spasmodic=True)
        an.set_head_euler(
            (4.5 - 12.0 * threat) * emerge_arm + 10.0 * (1.0 - emerge_arm),
            math.sin(u * math.tau * 3.0) * 6.0 * (1.0 - end_blend),
            math.sin(u * math.tau * 2.0) * 9.0 * (1.0 - end_blend),
        )

    an.bake_and_export(
        "A_OreSpider_Emerge",
        TOTAL_FRAMES,
        anim_emerge,
        ("Body_Core", "Leg_L1_Foot", "Leg_R1_Foot", "Leg_L4_Foot"),
    )

    out_fbx = OUT_ANIM_DIR / "A_OreSpider_Emerge.fbx"
    receipt = {
        "anim": "A_OreSpider_Emerge",
        "fbx": str(out_fbx),
        "frames": TOTAL_FRAMES,
        "seconds": round(TOTAL_FRAMES / float(FPS), 3),
        "stats": an.clip_velocity_stats.get("A_OreSpider_Emerge", {}),
        "max_leg_stretch": round(an.qa_max_leg_stretch, 4),
    }
    print("[ORESPIDER EMERGE COMPLETE]", json.dumps(receipt, ensure_ascii=False))


if __name__ == "__main__":
    main()
