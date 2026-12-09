"""Author 60fps Researcher-style Hybrid Death Animation (`A_Anna_Death`) for Boss 「侵蚀骑士·Анна」 (`SK_BlueCrystalKnight`):
  - Stage 1 (0.00..0.36s, f=0..22): Violent crystal-overload fracture stagger & knee buckle (pelvis drops -16 cm,
    chest arches back/sideways with resonant shudder, helmet jerks, right hand releases sword grip, boots 100% grounded!)
    -> hands off cleanly at t=0.36s into live Chaos Soft-Body Armored Ragdoll + 22 Rigid Crystal Detonation!
  - Stage 2 (0.36..1.833s, f=22..110): Full scripted knees-first limp armored collapse onto floor (pelvis -> Z=18.5 cm,
    curled spine, splayed arms/legs, zero floor penetration) serving as seamless fallback when ragdoll budget is full
    or for late-join clients snapping to final corpse pose.

Output:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalKnight/MotionsDeath/
    - A_Anna_Death_60fps.json   (110 frames = 1.833s @ 60fps, EVEN frame count, 342 bones)
    - A_Anna_Death_telemetry.json
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation as R

sys.path.insert(0, str(Path(__file__).parent))
from author_judgment_thrust_v1 import (
    AnnaKnightRig,
    fk,
    mix_rot,
    pack,
    rigid,
    rot,
    smootherstep,
    smoothstep,
    to_local,
    unit,
)

KAITLIN_INPUT_PATH = Path(
    r"D:\FPS3D\FPSGAME\SourceAssets\HighlandThirdPerson20261106\Inputs\Kaitlin-LongGrip.json"
)
OUT_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight\MotionsDeath"
)
OUT_DIR.mkdir(parents=True, exist_ok=True)
OUT_JSON = OUT_DIR / "A_Anna_Death_60fps.json"
OUT_TELEM = OUT_DIR / "A_Anna_Death_telemetry.json"

FPS = 60
N_FRAMES = 110  # 1.8333s @ 60fps (EVEN frame count for UE 5.8 safety!)
T_RAGDOLL_HANDOFF = 0.36  # f=22: Live Chaos Soft-Body Ragdoll + 22 Rigid Crystal Detonation handoff!


def _rot_xyz(rx_deg: float, ry_deg: float, rz_deg: float) -> np.ndarray:
    """World-space extrinsic XYZ Euler rotation matrix (UE rig frame: +X=left, +Y=fwd, +Z=up)."""
    return R.from_euler("xyz", [rx_deg, ry_deg, rz_deg], degrees=True).as_matrix()


def _pulse(x: float, center: float, rise: float, fall: float) -> float:
    if x < center:
        return smootherstep(center - rise, center, x)
    return 1.0 - smootherstep(center, center + fall, x)


def _apply_world_delta_chain(
    pose: list[np.ndarray],
    local: list[np.ndarray],
    rig: AnnaKnightRig,
    bone_name: str,
    delta_r: np.ndarray,
    delta_pos: np.ndarray | None = None,
):
    idx = rig.ids.get(bone_name)
    if idx is None:
        return
    p = pose[idx][:3, 3].copy()
    if delta_pos is not None:
        p = p + delta_pos
    pose[idx] = rigid(p, delta_r @ rot(pose[idx]))
    rig.propagate_children(pose, local, {idx})


def _open_fingers(local: list[np.ndarray], rig: AnnaKnightRig, side: str, relax_alpha: float):
    """Blend wrapped sword-grip fingers smoothly toward slack limp dead-hand pose."""
    if relax_alpha <= 1e-4:
        return
    for idx, w in rig.finger_bones[side]:
        r_ref = rot(rig.ref_local[idx])
        r_cur = rot(local[idx])
        # Slack dead hand keeps ~35% natural gentle curl rather than stiff flat board
        r_limp = mix_rot(r_ref, r_cur, 0.35)
        local[idx][:3, :3] = mix_rot(r_cur, r_limp, min(1.0, relax_alpha * (0.85 + 0.15 * w)))


def main():
    data = json.loads(KAITLIN_INPUT_PATH.read_text(encoding="utf-8"))
    rig = AnnaKnightRig(data)
    rig.reset_state()

    n_bones = len(rig.names)
    tracks: dict[str, list[list[float]]] = {name: [] for name in rig.names}

    pel_idx = rig.ids["pelvis"]
    head_idx = rig.ids["head"]
    fl_idx = rig.ids["foot_l"]
    fr_idx = rig.ids["foot_r"]
    hr_idx = rig.ids["hand_r"]
    hl_idx = rig.ids["hand_l"]

    pelvis_rest_z = float(rig.ready[pel_idx][2, 3])
    foot_l_rest = rig.ready[fl_idx].copy()
    foot_r_rest = rig.ready[fr_idx].copy()

    min_foot_z = 999.0
    key_samples: dict[str, dict] = {}
    sample_frames = {0, 12, 22, 36, 52, 72, 92, N_FRAMES}

    for f in range(N_FRAMES + 1):
        sec = f / float(FPS)

        # Stage envelopes (matching Researcher A_CrystalResearcher_Death rhythm adapted for heavy plate knight!):
        #   conv:   0.00..0.36s crystal overload chest-arch & resonant tremor
        #   buckle: 0.06..0.44s rapid knee unlock & pelvis sink (ready for Chaos handoff @ 0.36s!)
        #   k_drop: 0.34..0.78s knees-first collapse onto stone floor
        #   sprawl: 0.68..1.38s sideways-backward armored torso slump onto hip & shoulder
        #   settle: 1.32..1.72s heavy plate micro-settle breath
        conv = _pulse(sec, 0.24, 0.20, 0.24)
        buckle = smootherstep(0.04, 0.40, sec)
        k_drop = smootherstep(0.32, 0.78, sec)
        sp_pel = smootherstep(0.68, 1.36, sec)
        sp_spn = smootherstep(0.74, 1.44, sec)
        sp_hd = smootherstep(0.80, 1.52, sec)
        sp_arm = smootherstep(0.72, 1.46, sec)
        thud = _pulse(sec, 1.38, 0.10, 0.22)

        # High-frequency crystal-fracture overload shudder peaking right at 0.22..0.36s!
        jitter_env = _pulse(sec, 0.28, 0.16, 0.14)
        jitter = math.sin(sec * 76.0) * jitter_env

        # Start from Anna's clean combat-ready pose
        local = [m.copy() for m in rig.ready_local]
        # Relax sword grip fingers progressively as overload breaks her grasp
        _open_fingers(local, rig, "r", smootherstep(0.10, 0.42, sec))
        _open_fingers(local, rig, "l", smootherstep(0.08, 0.38, sec))
        pose = fk(local, rig.parents)

        # 1) Pelvis world path:
        #    - By t=0.36s (handoff): pelvis drops -15.5 cm & shifts -7 cm back (knees clearly buckling, feet 100% planted!)
        #    - By t=0.78s (knees hit floor): pelvis Z ~ 49 cm
        #    - By t=1.36s (full armored sprawl): pelvis rests cleanly at Z = 19.0 cm (zero floor sink!)
        pz_handoff = -15.5
        pz_knee = -(pelvis_rest_z - 49.0) - pz_handoff
        pz_flat = -(pelvis_rest_z - 19.0) - (pz_handoff + pz_knee)
        pz = pz_handoff * buckle + pz_knee * k_drop + pz_flat * sp_pel - 1.4 * thud
        py = -7.0 * buckle - 16.0 * k_drop - 30.0 * sp_pel  # -Y = backward topple
        px = -2.5 * conv - 5.0 * k_drop - 18.0 * sp_pel + 1.2 * jitter  # leans slightly right (-X)

        # Pelvis world rotation: overload tilt -> knee-drop forward/side tilt -> collapsed sideways-back supine sprawl!
        pel_rx = -8.0 * conv - 14.0 * k_drop - 58.0 * sp_pel   # pitch backward (supine-diagonal)
        pel_ry = -5.0 * conv - 12.0 * k_drop - 36.0 * sp_pel   # roll onto right/back hip
        pel_rz = -9.0 * conv + 12.0 * k_drop + 26.0 * sp_pel   # organic yaw twist
        _apply_world_delta_chain(pose, local, rig, "pelvis", _rot_xyz(pel_rx, pel_ry, pel_rz), np.array([px, py, pz]))

        # 2) Supple 3-segment Armored Spine + Neck + Helmet:
        #    - 0.00..0.36s: dramatic backward chest arch & head throw-back from sapphire crystal burst!
        #    - 0.36..1.52s: progressive limp curl & slumped helmet resting sideways on stone floor
        _apply_world_delta_chain(
            pose, local, rig, "spine_01",
            _rot_xyz(-5.0 * conv + 10.0 * k_drop - 4.0 * sp_spn, -3.0 * conv - 6.0 * sp_spn, -4.0 * conv + 5.0 * sp_spn),
        )
        _apply_world_delta_chain(
            pose, local, rig, "spine_02",
            _rot_xyz(-7.0 * conv + 12.0 * k_drop - 3.0 * sp_spn, -4.0 * conv - 8.0 * sp_spn + 2.2 * jitter, -4.0 * conv + 6.0 * sp_spn),
        )
        _apply_world_delta_chain(
            pose, local, rig, "spine_03",
            _rot_xyz(-8.0 * conv + 12.0 * k_drop - 2.0 * sp_spn, -5.0 * conv - 8.0 * sp_spn + 2.8 * jitter, -3.0 * conv + 5.0 * sp_spn),
        )
        _apply_world_delta_chain(
            pose, local, rig, "neck_01",
            _rot_xyz(-9.0 * conv + 10.0 * k_drop + 8.0 * sp_hd, 6.0 * conv - 10.0 * sp_hd + 3.5 * jitter, 5.0 * conv + 8.0 * sp_hd),
        )
        _apply_world_delta_chain(
            pose, local, rig, "head",
            _rot_xyz(-12.0 * conv + 12.0 * k_drop + 12.0 * sp_hd, 10.0 * conv - 14.0 * sp_hd + 4.5 * jitter, 8.0 * conv + 12.0 * sp_hd),
        )

        # 3) Arms: overload recoil outward (releasing sword!) -> limp heavy fall draping cleanly onto floor!
        #    Right arm (releases greatsword outward-right at t=0.15..0.36s, then drapes flat beside torso)
        _apply_world_delta_chain(
            pose, local, rig, "upperarm_r",
            _rot_xyz(-18.0 * conv + 22.0 * k_drop + 16.0 * sp_arm, -26.0 * conv - 18.0 * k_drop - 22.0 * sp_arm, -22.0 * conv - 28.0 * sp_arm),
        )
        _apply_world_delta_chain(
            pose, local, rig, "lowerarm_r",
            _rot_xyz(10.0 * conv - 20.0 * sp_arm, -8.0 * conv - 12.0 * sp_arm, -16.0 * conv - 24.0 * sp_arm),
        )
        #    Left arm (crystal-corrupted arm recoils sharply left-back in overload, then slumps across chest/floor)
        _apply_world_delta_chain(
            pose, local, rig, "upperarm_l",
            _rot_xyz(-22.0 * conv + 18.0 * k_drop + 20.0 * sp_arm, 28.0 * conv + 16.0 * k_drop + 14.0 * sp_arm, 24.0 * conv + 30.0 * sp_arm),
        )
        _apply_world_delta_chain(
            pose, local, rig, "lowerarm_l",
            _rot_xyz(12.0 * conv - 18.0 * sp_arm, 10.0 * conv + 10.0 * sp_arm, 18.0 * conv + 22.0 * sp_arm),
        )

        # 4) Legs:
        #    - 0.00..0.44s: EXACT grounded foot IK (both armored boots stay flush on floor while knees buckle deep!)
        #    - 0.44..1.83s: Smoothly relax feet off vertical stance into natural folded-sprawl ground rest!
        if sec <= 0.44:
            fl_t = foot_l_rest.copy()
            fr_t = foot_r_rest.copy()
            fl_t[:3, 3] += np.array([2.5 * buckle, -2.0 * buckle, 0.0])
            fr_t[:3, 3] += np.array([-3.0 * buckle, 2.5 * buckle, 0.0])
            rig.solve_legs(pose, pose, local, {"l": fl_t, "r": fr_t})
        else:
            # Anchor feet at knee-collapse rest -> then let legs drape outward & slightly bent along the floor!
            u_sp = smootherstep(0.44, 1.38, sec)
            fl_t = foot_l_rest.copy()
            fr_t = foot_r_rest.copy()
            fl_t[:3, 3] += np.array([2.5 + 16.0 * u_sp, -2.0 + 28.0 * u_sp, 1.5 * u_sp])
            fr_t[:3, 3] += np.array([-3.0 - 14.0 * u_sp, 2.5 + 18.0 * u_sp, 2.2 * u_sp])
            fl_t[:3, :3] = _rot_xyz(24.0 * u_sp, 28.0 * u_sp, 18.0 * u_sp) @ fl_t[:3, :3]
            fr_t[:3, :3] = _rot_xyz(32.0 * u_sp, -24.0 * u_sp, -22.0 * u_sp) @ fr_t[:3, :3]
            rig.solve_legs(pose, pose, local, {"l": fl_t, "r": fr_t})

        # Floor safety clamp: ensure neither foot nor head ever sinks below ground plane!
        fz_l = float(pose[fl_idx][2, 3])
        fz_r = float(pose[fr_idx][2, 3])
        hz = float(pose[head_idx][2, 3])
        pz_cur = float(pose[pel_idx][2, 3])
        lift_z = max(0.0, 7.6 - min(fz_l, fz_r), 14.0 - hz, 16.0 - pz_cur)
        if lift_z > 0.01:
            pose[pel_idx][2, 3] += lift_z
            rig.propagate_children(pose, local, {pel_idx})
            fz_l = float(pose[fl_idx][2, 3])
            fz_r = float(pose[fr_idx][2, 3])

        min_foot_z = min(min_foot_z, fz_l, fz_r)

        # Convert world pose back to local transforms and pack all 342 bones
        final_local = to_local(pose, rig.parents)
        for bi, bname in enumerate(rig.names):
            tracks[bname].append(pack(final_local[bi]))

        if f in sample_frames:
            key_samples[f"f{f:03d}_t{sec:.2f}s"] = {
                "pelvis": [round(float(v), 1) for v in pose[pel_idx][:3, 3]],
                "head_z": round(float(pose[head_idx][2, 3]), 1),
                "foot_l_z": round(fz_l, 2),
                "foot_r_z": round(fz_r, 2),
                "hand_r": [round(float(v), 1) for v in pose[hr_idx][:3, 3]],
                "hand_l": [round(float(v), 1) for v in pose[hl_idx][:3, 3]],
            }

    payload = {
        "asset_name": "A_Anna_Death",
        "fps": FPS,
        "num_frames": N_FRAMES,
        "duration_sec": round(N_FRAMES / float(FPS), 4),
        "events_sec": {
            "OverloadCrack": 0.08,
            "RagdollHandoff": T_RAGDOLL_HANDOFF,
            "KneesFloor": 0.78,
            "TorsoRest": 1.38,
        },
        "tracks": tracks,
    }
    OUT_JSON.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")

    telem = {
        "asset_name": "A_Anna_Death",
        "fps": FPS,
        "num_frames": N_FRAMES,
        "duration_sec": round(N_FRAMES / float(FPS), 4),
        "ragdoll_handoff_sec": T_RAGDOLL_HANDOFF,
        "min_foot_z_cm": round(min_foot_z, 3),
        "key_samples": key_samples,
    }
    OUT_TELEM.write_text(json.dumps(telem, indent=2), encoding="utf-8")
    print("=== A_Anna_Death TELEMETRY ===")
    print(json.dumps(telem, indent=2))
    print(f"[SAVED] {OUT_JSON} ({OUT_JSON.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
