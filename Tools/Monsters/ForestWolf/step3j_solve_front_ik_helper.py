"""System-Python SciPy helper for ApexWolf V7: solves exact 5-link zero-twist canine front-leg
ground-contact IK (clavicle->upperarm->forearm->hand->front_toe) on top of the live 3D studio chest!"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as R

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from canine_quadruped_solver import (
    GEOM_JSON,
    WolfRigModel,
    build_c1_hermite_paw_trajectory,
    periodic_keys_curve,
    solve_canine_limb,
)


def solve_front_legs(in_npz: Path, out_npz: Path, out_metrics_json: Path, turn_sign: float):
    rig_model = WolfRigModel(GEOM_JSON)
    d = np.load(in_npz)
    ch_pos_m = d["chest_pos_m"]
    ch_rot_q = d["chest_rot_q"]
    cl_l_m   = d["cl_l_pos_m"]
    cl_r_m   = d["cl_r_pos_m"]
    n_out = len(ch_pos_m)
    fps = 60.0
    sub = 2
    n_sub = n_out * sub
    t_sub = np.arange(n_sub) / float(n_sub)
    period_s = n_out / fps
    speed_mps = 4.35
    stride_m = speed_mps * period_s

    def upsample_vec(arr: np.ndarray) -> np.ndarray:
        idx = np.arange(n_sub) / float(sub)
        i0 = np.floor(idx).astype(int) % n_out
        i1 = (i0 + 1) % n_out
        a = (idx - np.floor(idx))[:, None]
        return arr[i0] * (1.0 - a) + arr[i1] * a

    q_cont = ch_rot_q.copy()
    for i in range(1, n_out):
        if np.dot(q_cont[i], q_cont[i - 1]) < 0.0:
            q_cont[i] *= -1.0
    q_sub = upsample_vec(q_cont)
    q_sub /= np.linalg.norm(q_sub, axis=1, keepdims=True)

    w_pos_sub = {
        "chest":      upsample_vec(ch_pos_m),
        "clavicle_l": upsample_vec(cl_l_m),
        "clavicle_r": upsample_vec(cl_r_m),
    }
    w_delta_sub = {"chest": R.from_quat(q_sub)}

    front_specs = {
        # V8 authentic rotary-gallop lead/trail stagger (0.14 = ~5 frames -> zero symmetrical twin-stick hang in front view!)
        # Calibrated reach (+0.24/+0.26 center, 0.22 duty, +0.065 front ext) stays strictly inside sculpted brisket envelope!
        "FR": dict(plant=0.64, duty=0.22, f_center=+0.24, lift=0.195, side="r"),
        "FL": dict(plant=0.78, duty=0.22, f_center=+0.26, lift=0.205, side="l"),
    }
    out_arrays = {}
    front_metrics = {}
    for pk, sp in front_specs.items():
        sg = rig_model.paw_geom[pk]
        half_len = 0.44 * sg["sole_len"]
        duty_i = sp["duty"]
        stance_span = stride_m * duty_i
        is_left = (sp["side"] == "l")
        turn_scale = (1.0 - 0.05 * turn_sign) if is_left else (1.0 + 0.05 * turn_sign)
        f_front = sp["f_center"] + 0.5 * stance_span * turn_scale
        f_back  = sp["f_center"] - 0.5 * stance_span * turn_scale
        u = (t_sub - sp["plant"]) % 1.0

        contact_u, contact_f, ground_contact, flat_stance, breakover = build_c1_hermite_paw_trajectory(
            u, duty_i, f_front, f_back, lift_m=sp["lift"],
            half_len=half_len, front=True, k_land=0.76, lift_peak_sw=0.42,
            swing_back_ext_m=0.085,
            swing_front_ext_m=0.065,
            swing_back_sw=0.17,
            swing_front_sw=0.83,
        )

        sole_pitch_deg = periodic_keys_curve(u, [
            (0.00, 0.0), (0.04, 0.0), (0.15, 0.0), (0.22, -18.0),
            (0.35, -42.0), (0.52, -52.0), (0.76, -14.0), (0.93, 0.0),
        ], sigma=0.65 * sub)
        joint_target_deg = periodic_keys_curve(u, [
            (0.00, +20.0), (0.08, +28.0), (0.17, +12.0), (0.28, -28.0),
            (0.48, -80.0), (0.68, -40.0), (0.86, +10.0), (0.94, +18.0),
        ], sigma=0.75 * sub)

        knee_f = contact_f - 0.065 * ground_contact + 0.036 * (1.0 - ground_contact)
        knee_u = contact_u + 0.098
        tgt_contact = np.column_stack([contact_u, contact_f])
        tgt_knee = np.column_stack([
            gaussian_filter1d(knee_u, 0.85 * sub, mode="wrap"),
            gaussian_filter1d(knee_f, 0.85 * sub, mode="wrap"),
        ])

        bw, _, met = solve_canine_limb(
            rig_model, pk, w_pos_sub, w_delta_sub, tgt_knee, tgt_contact,
            ground_contact=ground_contact, flat_stance=flat_stance, breakover=breakover,
            sole_pitch_target_rad=np.deg2rad(sole_pitch_deg), mode="apex_gallop",
            joint_target_deg=joint_target_deg, stifle_target_deg=None,
            sub_factor=sub, max_nfev=280,
        )
        front_metrics[pk] = met
        for bn, rot in bw.items():
            out_arrays[bn] = rot.as_quat()[::sub].astype(np.float64)
        # Export per-frame gait phase u (downsampled) so Blender can apply smooth single-tracking coronal adduction!
        out_arrays[f"u_{sp['side']}"] = u[::sub].astype(np.float64)

    np.savez_compressed(str(out_npz), **out_arrays)
    out_metrics_json.write_text(json.dumps(front_metrics, indent=2), encoding="utf-8")


if __name__ == "__main__":
    solve_front_legs(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), float(sys.argv[4]))
